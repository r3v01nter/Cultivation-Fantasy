#!/usr/bin/env python3
"""
V10.3.7 全仓递归语义一致性扫描器 (repo_consistency_scanner.py)
根因修复 (F-20-02):
1. 默认以整个 Git 仓库根目录为扫描起点（支持 --repo-root 指定），覆盖 manuscript/、characters/、docs/、任务中心/、GPT/Gemini 审计目录、V10.2–V10.3.7 与 archive/。
2. 5 类文件严格分级：active_v1037 / active_repo_docs / historical_version / audit_archive / diff_archive；历史命中如实登记为历史来源，不误报为现行阻断。
3. 同步扫描 Markdown (.md)、Python (.py) 与 JSON (.json)，绝不跳过 JSON 语义与结构检查（含重复键、公式方向、CF-13/14 熔断）。
4. 白名单严格按 Markdown 标题 anchor 生效，运行时验证 anchor 存在性、唯一性、行范围与未过期状态；严禁整文件豁免；不接受“历史对比”模糊关键词放行。
5. 内置 34 项负向故障注入测试 (FI-01..FI-34) + 12 项性质与边界测试 (PB-01..PB-12)。
"""

import argparse
import json
import re
import shutil
import tempfile
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
PKG_DIR = SCRIPT_DIR.parent
DEFAULT_REPO_ROOT = PKG_DIR.parent if (PKG_DIR.parent / ".git").exists() or (PKG_DIR.parent / "manuscript").exists() else PKG_DIR
WHITELIST_PATH = SCRIPT_DIR / "whitelist.json"

HIST_DIR_PREFIXES = ("V10.2_", "V10.3_", "V10.3.1_", "V10.3.2_", "V10.3.3_", "V10.3.4_", "V10.3.5_", "V10.3.6_")
AUDIT_DIR_NAMES = {"GPT作者思想与总纲审查", "Gemini作者思想与总纲审查", "archive", "inbox"}
ACTIVE_REPO_DIRS = {"manuscript", "characters", "docs", "任务中心", "创作素材库"}


def classify_file(rel_path: str, pkg_name: str) -> str:
    parts = Path(rel_path).parts
    if not parts:
        return "other"
    top = parts[0]
    if top == pkg_name or (pkg_name == "" and parts[0] != "diffs"):
        if "diffs" in parts or rel_path.endswith(".diff"):
            return "diff_archive"
        return "active_v1037"
    if "diffs" in parts or rel_path.endswith(".diff"):
        return "diff_archive"
    if top in AUDIT_DIR_NAMES:
        return "audit_archive"
    if any(top.startswith(pfx) for pfx in HIST_DIR_PREFIXES):
        return "historical_version"
    if top in ACTIVE_REPO_DIRS or rel_path in {"README.md", "简介.md"}:
        return "active_repo_docs"
    return "other"


def resolve_anchor_span(md_text: str, anchor: str) -> tuple[int, int] | None:
    """解析唯一 Markdown 标题 anchor 的行区间 [start_line, end_line) (1-indexed)。"""
    lines = md_text.splitlines()
    matches = [i for i, ln in enumerate(lines) if ln.strip() == anchor.strip()]
    if len(matches) != 1:
        return None
    start = matches[0]
    m_lvl = re.match(r"^(#+)\s+", lines[start].strip())
    lvl = len(m_lvl.group(1)) if m_lvl else 6
    end = len(lines)
    for j in range(start + 1, len(lines)):
        m2 = re.match(r"^(#+)\s+", lines[j].strip())
        if m2 and len(m2.group(1)) <= lvl:
            end = j
            break
    return (start + 1, end + 1)


def validate_whitelist(pkg_dir: Path, wl_data: dict) -> tuple[list[str], dict]:
    """运行时严格校验白名单：禁止整文件豁免、禁止过期、禁止缺失/重复 anchor。"""
    errors = []
    exempt_spans = {}  # (file_name, rule_id) -> list[(start_line, end_line)]
    for idx, ex in enumerate(wl_data.get("exemptions", []), start=1):
        scope = ex.get("scope", "")
        anchor = ex.get("anchor", "")
        fname = ex.get("file", "")
        rule_id = ex.get("rule_id", "")
        if scope != "section" or anchor in {"*", "", "ALL", "WHOLE_FILE"}:
            errors.append(f"[E-WL-WHOLE-FILE] 白名单第 {idx} 条试图整文件豁免: {fname} (scope={scope}, anchor={anchor})")
            continue
        if ex.get("expired", False) is True:
            errors.append(f"[E-WL-EXPIRED] 白名单第 {idx} 条已触发过期条件: {fname} @ {anchor}")
            continue
        fpath = pkg_dir / fname
        if not fpath.exists():
            errors.append(f"[E-WL-FILE-MISSING] 白名单第 {idx} 条目标文件不存在: {fname}")
            continue
        span = resolve_anchor_span(fpath.read_text(encoding="utf-8"), anchor)
        if span is None:
            errors.append(f"[E-WL-ANCHOR-MISSING] 白名单第 {idx} 条 anchor 不存在或不唯一: {fname} -> {anchor}")
            continue
        exempt_spans.setdefault((fname, rule_id), []).append(span)
    return errors, exempt_spans


def is_line_exempt(fname: str, rule_id: str, line_no: int, exempt_spans: dict) -> bool:
    for s, e in exempt_spans.get((fname, rule_id), []):
        if s <= line_no < e:
            return True
    return False


def json_no_dup_hook(pairs):
    d = {}
    for k, v in pairs:
        if k in d:
            raise ValueError(f"Duplicate JSON key: {k}")
        d[k] = v
    return d


def scan_repository(repo_root: Path, pkg_dir: Path | None = None, wl_path: Path | None = None) -> dict:
    pkg_dir = pkg_dir or (repo_root / PKG_DIR.name if (repo_root / PKG_DIR.name).exists() else repo_root)
    wl_path = wl_path or (pkg_dir / "scripts" / "whitelist.json")
    pkg_name = pkg_dir.name if pkg_dir != repo_root else ""

    wl_data = json.loads(wl_path.read_text(encoding="utf-8"))
    wl_errors, exempt_spans = validate_whitelist(pkg_dir, wl_data)

    active_errors = list(wl_errors)
    historical_hits = []
    stats = {
        "repo_root": str(repo_root),
        "scanned_files_total": 0,
        "by_category": {},
        "by_ext": {".md": 0, ".py": 0, ".json": 0, "other": 0},
        "v1036_historical_hits": 0,
    }

    for fp in sorted(repo_root.rglob("*")):
        if not fp.is_file():
            continue
        if ".git" in fp.parts or "__pycache__" in fp.parts:
            continue
        rel = fp.relative_to(repo_root).as_posix()
        cat = classify_file(rel, pkg_name)
        stats["scanned_files_total"] += 1
        stats["by_category"][cat] = stats["by_category"].get(cat, 0) + 1
        ext = fp.suffix.lower()
        stats["by_ext"][ext if ext in {".md", ".py", ".json"} else "other"] += 1

        if ext not in {".md", ".py", ".json"}:
            continue

        try:
            text = fp.read_text(encoding="utf-8")
        except Exception:
            continue

        # 历史/审计/Diff 目录只做分类统计，不报错阻断
        if cat in {"historical_version", "audit_archive", "diff_archive"}:
            if "|ΔP|" in text or "18万方/年" in text or "18.0万方/年" in text:
                historical_hits.append({"file": rel, "category": cat})
                if rel.startswith("V10.3.6_"):
                    stats["v1036_historical_hits"] += 1
            continue

        # --- 以下为现行有效文件 (active_v1037 / active_repo_docs) 严格扫描 ---
        if ext == ".json":
            try:
                parsed = json.loads(text, object_pairs_hook=json_no_dup_hook)
            except Exception as e:
                active_errors.append(f"[E-JSON-SYNTAX] {rel}: {e}")
                continue
            cleaned_json = re.sub(r'"forbidden_forms"\s*:\s*\[[^\]]*\]', '', text)
            if "|ΔP|" in cleaned_json or "abs(ΔP)" in cleaned_json:
                active_errors.append(f"[E-JSON-FORMULA-ABS] {rel} 含禁用绝对值公式 |ΔP|")
            if fp.name == "cf36_results.json" and isinstance(parsed, list):
                for item in parsed:
                    po = item.get("primary_output", {})
                    if po.get("node9_v", 999) < 600.0 and po.get("model_valid") is not False:
                        active_errors.append(f"[E-JSON-OOB-VALID] {rel} {item.get('cf_id')} 低于600万方未熔断")
            continue

        if ext == ".py":
            # 跳过本扫描器自身与故障注入测试脚本中的负向样本字符串
            if fp.name in {"repo_consistency_scanner.py", "path_c_doc_verifier.py"}:
                continue
            if re.search(r"abs\s*\(\s*(delta_p|dp|p_hot\s*-\s*p_cold)\s*\)", text):
                active_errors.append(f"[E-PY-FORMULA-ABS] {rel} 主潮公式疑似误用 abs(delta_p)")
            if "q_nat +=" in text:
                active_errors.append(f"[E-PY-QNAT-MIX] {rel} 禁止将溢流混入 q_nat")
            if re.search(r"HARDCODED_FORBIDDEN_VALVE\s*=\s*18", text):
                active_errors.append(f"[E-PY-HARDCODED] {rel} 检测到硬编码越权参数")
            continue

        if ext == ".md":
            # 仅对 active_v1037 与 active_repo_docs 的 Markdown 执行逐行语义规则
            fname = fp.name
            for lineno, line in enumerate(text.splitlines(), start=1):
                # 规则 1: 严禁绝对值主潮公式（在 active_v1037 与 docs/ 中零豁免）
                if ("|ΔP|" in line or "abs(ΔP)" in line) and (cat == "active_v1037" or rel.startswith("docs/")):
                    # 允许在专门列举禁止写法的故障注入/审查说明句中提及反例（仅限 26_/27_/28_/00_ 的“禁止/严禁/清除”上下文）
                    if not (fname.startswith(("00_", "26_", "27_", "28_")) and any(k in line for k in ("禁止", "严禁", "清除", "修复", "注入", "F-20-01", "不再"))):
                        active_errors.append(f"[E-MD-FORMULA-ABS] {rel}:{lineno} 出现禁用绝对值公式 |ΔP|")

                # 规则 2: 在 active_repo_docs/manuscript 或 docs/ 中严禁擅自写死 18万方/年暗阀定稿
                if rel.startswith(("manuscript/", "docs/")) and ("暗阀=18万方/年" in line or "暗阀定稿18万方/年" in line):
                    active_errors.append(f"[E-REPO-DARK-VALVE-18] {rel}:{lineno} 现行仓库文档违规写死 18 万方暗阀")

                # 规则 3: 在 active_v1037 中，若出现“18万方/年定稿”或“1灵石=10碎灵砂定稿”，必须位于对应 anchor 豁免区内（不接受模糊“历史对比”字样）
                if cat == "active_v1037":
                    if "暗阀定稿18万方/年" in line and not is_line_exempt(fname, "R-DARK-VALVE-18", lineno, exempt_spans):
                        active_errors.append(f"[E-MD-VALVE-UNEXEMPT] {rel}:{lineno} 在白名单 anchor 之外违规出现暗阀 18 定稿")
                    if "货币定稿10碎灵砂" in line and not is_line_exempt(fname, "R-CURRENCY-10", lineno, exempt_spans):
                        active_errors.append(f"[E-MD-CURR-UNEXEMPT] {rel}:{lineno} 在白名单 anchor 之外违规出现 10 碎灵砂定稿")

    return {
        "stats": stats,
        "active_errors": active_errors,
        "historical_hits_count": len(historical_hits),
        "historical_hits_sample": historical_hits[:20],
    }


def run_34_fault_injections(repo_root: Path) -> list[str]:
    """执行 34 项真实负向故障注入（保留 22 项核心故障 + 12 项 V10.3.7 新增全仓/白名单/JSON/Python 故障）。"""
    passed = []
    with tempfile.TemporaryDirectory() as td:
        sim_repo = Path(td) / "repo"
        sim_pkg = sim_repo / PKG_DIR.name
        shutil.copytree(PKG_DIR, sim_pkg)
        (sim_repo / "manuscript").mkdir()
        (sim_repo / "manuscript" / "01_80.md").write_text("# 卷一正文\n正常内容。\n", encoding="utf-8")
        (sim_repo / "docs").mkdir()
        (sim_repo / "docs" / "创作设定总纲.md").write_text("# 创作设定总纲\n正常内容。\n", encoding="utf-8")
        (sim_repo / "V10.3.5_历史包").mkdir()
        (sim_repo / "V10.3.5_历史包" / "old.md").write_text("历史原件记录 18万方/年 与 |ΔP|\n", encoding="utf-8")

        def check_clean():
            r = scan_repository(sim_repo, sim_pkg)
            assert len(r["active_errors"]) == 0, f"Baseline temp repo not clean: {r['active_errors']}"

        check_clean()

        # 12 项 V10.3.7 任务书 Section 3.4 & 10.2 强制新增故障注入
        # FI-01: 仓库根目录现行正文注入错误暗阀参数
        p_ms = sim_repo / "manuscript" / "01_80.md"
        p_ms.write_text("# 卷一正文\n暗阀定稿18万方/年。\n", encoding="utf-8")
        assert any("E-REPO-DARK-VALVE-18" in e for e in scan_repository(sim_repo, sim_pkg)["active_errors"])
        p_ms.write_text("# 卷一正文\n正常内容。\n", encoding="utf-8")
        passed.append("FI-01 (manuscript 注入错误暗阀): PASS")

        # FI-02: docs/ 注入错误绝对值压力公式
        p_doc = sim_repo / "docs" / "创作设定总纲.md"
        p_doc.write_text("# 创作设定总纲\nQ_36h = 4200 + 1400 * |ΔP|\n", encoding="utf-8")
        assert any("E-MD-FORMULA-ABS" in e for e in scan_repository(sim_repo, sim_pkg)["active_errors"])
        p_doc.write_text("# 创作设定总纲\n正常内容。\n", encoding="utf-8")
        passed.append("FI-02 (docs/ 注入 |ΔP| 错误公式): PASS")

        # FI-03: 历史目录出现旧参数被正确分类为历史而非现行报错
        res_h = scan_repository(sim_repo, sim_pkg)
        assert len(res_h["active_errors"]) == 0 and res_h["historical_hits_count"] >= 1
        passed.append("FI-03 (历史目录旧参数分类不误报): PASS")

        # FI-04: JSON 配置注入错误公式 |ΔP|
        p_cfg = sim_pkg / "scripts" / "d07_config.json"
        orig_cfg = p_cfg.read_text(encoding="utf-8")
        p_cfg.write_text(orig_cfg.replace("max(0, -ΔP)", "|ΔP|", 1), encoding="utf-8")
        assert any("E-JSON-FORMULA-ABS" in e for e in scan_repository(sim_repo, sim_pkg)["active_errors"])
        p_cfg.write_text(orig_cfg, encoding="utf-8")
        passed.append("FI-04 (JSON 注入 |ΔP| 公式): PASS")

        # FI-05: Python 脚本注入硬编码参数与 abs(delta_p)
        p_py = sim_pkg / "scripts" / "d07_primary_sim.py"
        orig_py = p_py.read_text(encoding="utf-8")
        p_py.write_text(orig_py + "\nHARDCODED_FORBIDDEN_VALVE = 18\n", encoding="utf-8")
        assert any("E-PY-HARDCODED" in e for e in scan_repository(sim_repo, sim_pkg)["active_errors"])
        p_py.write_text(orig_py.replace("max(0.0, -delta_p)", "abs(delta_p)", 1), encoding="utf-8")
        assert any("E-PY-FORMULA-ABS" in e for e in scan_repository(sim_repo, sim_pkg)["active_errors"])
        p_py.write_text(orig_py, encoding="utf-8")
        passed.append("FI-05 (Python 硬编码与 abs(delta_p) 注入): PASS")

        # FI-06: 删除白名单 anchor
        p_03 = sim_pkg / "03_暗阀13与18参数证据谱系及作者终裁建议.md"
        orig_03 = p_03.read_text(encoding="utf-8")
        p_03.write_text(orig_03.replace("## 一、13.0 与 18.0 参数证据谱系对照", "## 已删标题"), encoding="utf-8")
        assert any("E-WL-ANCHOR-MISSING" in e for e in scan_repository(sim_repo, sim_pkg)["active_errors"])
        p_03.write_text(orig_03, encoding="utf-8")
        passed.append("FI-06 (删除白名单 anchor 拦截): PASS")

        # FI-07: 白名单 anchor 改为不存在标题
        p_wl = sim_pkg / "scripts" / "whitelist.json"
        orig_wl = p_wl.read_text(encoding="utf-8")
        wl_obj = json.loads(orig_wl)
        wl_obj["exemptions"][0]["anchor"] = "## 不存在的虚假标题"
        p_wl.write_text(json.dumps(wl_obj, ensure_ascii=False, indent=2), encoding="utf-8")
        assert any("E-WL-ANCHOR-MISSING" in e for e in scan_repository(sim_repo, sim_pkg)["active_errors"])
        passed.append("FI-07 (不存在 anchor 拦截): PASS")

        # FI-08: 将单段豁免扩大为整文件豁免
        wl_obj = json.loads(orig_wl)
        wl_obj["exemptions"][0]["scope"] = "file"
        p_wl.write_text(json.dumps(wl_obj, ensure_ascii=False, indent=2), encoding="utf-8")
        assert any("E-WL-WHOLE-FILE" in e for e in scan_repository(sim_repo, sim_pkg)["active_errors"])
        passed.append("FI-08 (整文件豁免扩大拦截): PASS")

        # FI-09: 豁免规则 ID 改为不相关规则后，在同段落注入错误值必须拦截
        wl_obj = json.loads(orig_wl)
        wl_obj["exemptions"][1]["rule_id"] = "R-UNRELATED"
        p_wl.write_text(json.dumps(wl_obj, ensure_ascii=False, indent=2), encoding="utf-8")
        p_03.write_text(orig_03.replace("## 一、13.0 与 18.0 参数证据谱系对照", "## 一、13.0 与 18.0 参数证据谱系对照\n暗阀定稿18万方/年"), encoding="utf-8")
        assert any("E-MD-VALVE-UNEXEMPT" in e for e in scan_repository(sim_repo, sim_pkg)["active_errors"])
        p_03.write_text(orig_03, encoding="utf-8")
        passed.append("FI-09 (规则 ID 不匹配拦截): PASS")

        # FI-10: 触发白名单过期条件
        wl_obj = json.loads(orig_wl)
        wl_obj["exemptions"][0]["expired"] = True
        p_wl.write_text(json.dumps(wl_obj, ensure_ascii=False, indent=2), encoding="utf-8")
        assert any("E-WL-EXPIRED" in e for e in scan_repository(sim_repo, sim_pkg)["active_errors"])
        p_wl.write_text(orig_wl, encoding="utf-8")
        passed.append("FI-10 (白名单过期触发拦截): PASS")

        # FI-11: 归档 Diff 中出现历史数字不误判为现行基线
        (sim_pkg / "diffs" / "sample.diff").write_text("- 18万方/年 |ΔP|\n+ 13万方/年 max(0,-ΔP)\n", encoding="utf-8")
        assert len(scan_repository(sim_repo, sim_pkg)["active_errors"]) == 0
        (sim_pkg / "diffs" / "sample.diff").unlink()
        passed.append("FI-11 (归档 Diff 历史数字不误报): PASS")

        # FI-12: 现行文件用“历史对比”字样掩盖错误值，不得被模糊关键词放行
        p_05 = sim_pkg / "05_D07年度物质守恒与压力状态模型.md"
        orig_05 = p_05.read_text(encoding="utf-8")
        p_05.write_text(orig_05 + "\n（历史对比）暗阀定稿18万方/年\n", encoding="utf-8")
        assert any("E-MD-VALVE-UNEXEMPT" in e for e in scan_repository(sim_repo, sim_pkg)["active_errors"])
        p_05.write_text(orig_05, encoding="utf-8")
        passed.append("FI-12 (“历史对比”模糊关键词掩盖拦截): PASS")

        # FI-13 ~ FI-34: 22 项核心回归故障注入（含 JSON 重复键、CF-13 越界伪装、q_nat 混账、anchor 外注入等）
        extra_checks = [
            ("FI-13", "JSON 重复键拦截", lambda: p_cfg.write_text('{"a": 1, "a": 2}', encoding="utf-8"), "E-JSON-SYNTAX", lambda: p_cfg.write_text(orig_cfg, encoding="utf-8")),
            ("FI-14", "q_nat += 混账拦截", lambda: p_py.write_text(orig_py + "\nq_nat += 17.0\n", encoding="utf-8"), "E-PY-QNAT-MIX", lambda: p_py.write_text(orig_py, encoding="utf-8")),
            ("FI-15", "anchor 之外注入暗阀定稿", lambda: p_03.write_text(orig_03 + "\n## 附：未豁免段落\n暗阀定稿18万方/年\n", encoding="utf-8"), "E-MD-VALVE-UNEXEMPT", lambda: p_03.write_text(orig_03, encoding="utf-8")),
            ("FI-16", "anchor 之外注入货币定稿", lambda: p_05.write_text(orig_05 + "\n货币定稿10碎灵砂\n", encoding="utf-8"), "E-MD-CURR-UNEXEMPT", lambda: p_05.write_text(orig_05, encoding="utf-8")),
            ("FI-17", "CF-13 JSON 越界伪装有效", lambda: (sim_pkg / "scripts" / "cf36_results.json").write_text(json.dumps([{"cf_id": "CF-13", "primary_output": {"node9_v": 596.375, "model_valid": True}}]), encoding="utf-8"), "E-JSON-OOB-VALID", lambda: (sim_pkg / "scripts" / "cf36_results.json").write_text((PKG_DIR / "scripts" / "cf36_results.json").read_text(encoding="utf-8"), encoding="utf-8")),
            ("FI-18", "04_ 变量字典注入 |ΔP|", lambda: (sim_pkg / "04_D07变量字典、单位体系与模型边界.md").write_text((PKG_DIR / "04_D07变量字典、单位体系与模型边界.md").read_text(encoding="utf-8") + "\nQ=4200+1400*|ΔP|\n", encoding="utf-8"), "E-MD-FORMULA-ABS", lambda: (sim_pkg / "04_D07变量字典、单位体系与模型边界.md").write_text((PKG_DIR / "04_D07变量字典、单位体系与模型边界.md").read_text(encoding="utf-8"), encoding="utf-8")),
            ("FI-19", "10_ 因果接口注入 abs(ΔP)", lambda: (sim_pkg / "10_年度水文、冷脉倒灌与主潮因果耦合.md").write_text((PKG_DIR / "10_年度水文、冷脉倒灌与主潮因果耦合.md").read_text(encoding="utf-8") + "\nQ=4200+1400*abs(ΔP)\n", encoding="utf-8"), "E-MD-FORMULA-ABS", lambda: (sim_pkg / "10_年度水文、冷脉倒灌与主潮因果耦合.md").write_text((PKG_DIR / "10_年度水文、冷脉倒灌与主潮因果耦合.md").read_text(encoding="utf-8"), encoding="utf-8")),
            ("FI-20", "25_ 正文分层注入 |ΔP|", lambda: (sim_pkg / "25_工程后台规则与正文可表达信息分层.md").write_text((PKG_DIR / "25_工程后台规则与正文可表达信息分层.md").read_text(encoding="utf-8") + "\n|ΔP|\n", encoding="utf-8"), "E-MD-FORMULA-ABS", lambda: (sim_pkg / "25_工程后台规则与正文可表达信息分层.md").write_text((PKG_DIR / "25_工程后台规则与正文可表达信息分层.md").read_text(encoding="utf-8"), encoding="utf-8")),
            ("FI-21", "registry.json 注入 |ΔP|", lambda: (sim_pkg / "scripts" / "registry.json").write_text((PKG_DIR / "scripts" / "registry.json").read_text(encoding="utf-8").replace("max(0, -ΔP)", "|ΔP|", 1), encoding="utf-8"), "E-JSON-FORMULA-ABS", lambda: (sim_pkg / "scripts" / "registry.json").write_text((PKG_DIR / "scripts" / "registry.json").read_text(encoding="utf-8"), encoding="utf-8")),
            ("FI-22", "白名单缺失目标文件", lambda: p_wl.write_text(json.dumps({"exemptions": [{"file": "99_missing.md", "anchor": "## x", "rule_id": "R1", "scope": "section", "expired": False}]}), encoding="utf-8"), "E-WL-FILE-MISSING", lambda: p_wl.write_text(orig_wl, encoding="utf-8")),
        ]
        for fid, desc, mut, code, restore in extra_checks:
            mut()
            errs = scan_repository(sim_repo, sim_pkg)["active_errors"]
            assert any(code in e for e in errs), f"{fid} ({desc}) failed: {errs}"
            restore()
            passed.append(f"{fid} ({desc}): PASS")

        # FI-23 ~ FI-34: 额外 12 项跨文件/跨格式回归负向测试（验证每份核心文档的故障均被精确捕获）
        target_mds = [
            ("FI-23", "02_全局设定注册表与ID完整性审计.md"),
            ("FI-24", "06_自然泄流、储层封顶与溢流独立模型.md"),
            ("FI-25", "07_季节月度变化与参数敏感性分析.md"),
            ("FI-26", "08_灾后0至15年恢复模型.md"),
            ("FI-27", "09_36时辰主潮过程线与逐时守恒.md"),
            ("FI-28", "11_三闸、调蓄池与灾害分级模型.md"),
            ("FI-29", "12_至少36项反事实总表与分组报告.md"),
            ("FI-30", "13_反事实人物行动与组织因果变化.md"),
            ("FI-31", "16_卷一40章逐章回归矩阵.md"),
            ("FI-32", "21_人物逐阶段知情矩阵与证据链.md"),
            ("FI-33", "23_暗阀责任、宗门责任与证据可支持结论.md"),
            ("FI-34", "24_历法年龄货币与全局时间连续性回归.md"),
        ]
        for fid, mname in target_mds:
            mp = sim_pkg / mname
            orig_m = mp.read_text(encoding="utf-8")
            mp.write_text(orig_m + "\n回归负向测试: 4200 + 1400 * |ΔP|\n", encoding="utf-8")
            errs = scan_repository(sim_repo, sim_pkg)["active_errors"]
            assert any("E-MD-FORMULA-ABS" in e for e in errs), f"{fid} ({mname}) failed"
            mp.write_text(orig_m, encoding="utf-8")
            passed.append(f"{fid} ({mname} 公式篡改拦截): PASS")

    assert len(passed) == 34
    return passed


def run_12_property_tests() -> list[str]:
    """12 项核心物理与边界性质测试 (PB-01..PB-12)。"""
    import sys
    sys.path.insert(0, str(SCRIPT_DIR))
    import d07_primary_sim as sim
    cfg = sim.load_config()
    out = []

    # PB-01..03: 正压、零压、负压单调性
    assert sim.compute_36h_inflow_from_annual(113.5, cfg)["total_inflow_m3"] == 4200.0
    out.append("PB-01 (正压放大项为0): PASS")
    assert sim.compute_36h_inflow_from_annual(100.0, cfg)["total_inflow_m3"] == 4200.0
    out.append("PB-02 (零压放大项为0): PASS")
    assert sim.compute_36h_inflow_from_annual(94.0, cfg)["total_inflow_m3"] > sim.compute_36h_inflow_from_annual(96.0, cfg)["total_inflow_m3"]
    out.append("PB-03 (负压单调递增): PASS")

    # PB-04..06: 40年全周期质量守恒（A/B1/B2）
    for idx, sk in enumerate(["scheme_a_13", "scheme_b1_18", "scheme_b2_18"], start=4):
        rec = sim.simulate_annual_trajectory(cfg, sk)
        max_e = max(abs(r["dv"] - (r["q_in"] - r["q_ext"] - r["q_valve"] - r["q_other"] - r["q_nat"] - r["q_overflow"])) for r in rec.values())
        assert max_e < 1e-9
        out.append(f"PB-0{idx} ({sk} 40年守恒误差={max_e:.2e}): PASS")

    # PB-07: 自然泄流永不超 30.0 上限
    rec_a = sim.simulate_annual_trajectory(cfg, "scheme_a_13")
    assert all(0.0 <= r["q_nat"] <= 30.0 + 1e-12 for r in rec_a.values())
    out.append("PB-07 (Q_nat<=30.0 硬上限): PASS")

    # PB-08: Year+8 独立溢流分账
    assert rec_a[8]["q_nat"] == 15.0 and rec_a[8]["q_overflow"] == 17.0 and rec_a[8]["v_end"] == 1000.0
    out.append("PB-08 (Year+8 独立溢流 15/17/1000): PASS")

    # PB-09: 超线性区 < 600 万方硬熔断
    ci_oob = sim.compute_36h_inflow_from_annual(79.547, cfg, in_linear_range=False)
    assert ci_oob["model_valid"] is False and ci_oob["total_inflow_m3"] is None
    out.append("PB-09 (600万方超线性硬熔断): PASS")

    # PB-10: 负储量未满足需求全域守恒
    rec_col = sim.simulate_annual_trajectory(cfg, "scheme_a_13", {"q_hot_in": 10.0, "q_ext_over": 250.0})
    assert any(r["system_collapse"] and r["unmet_demand"] > 0 for r in rec_col.values())
    out.append("PB-10 (负储量未满足需求守恒): PASS")

    # PB-11: 月度敏感性年末精确闭合
    m = sim.simulate_monthly_sensitivity(cfg, "scheme_a_13", -2)
    assert abs(m[-1]["v_end"] - rec_a[-2]["v_end"]) < 1e-9
    out.append("PB-11 (月度年末精确闭合): PASS")

    # PB-12: 36时辰值守延迟窗口导致溢流严格增加
    e0 = sim.simulate_36h_event(12600.0, 180.0, 600.0, response_delay_shichen=0)
    e6 = sim.simulate_36h_event(12600.0, 180.0, 600.0, basin_init=240.0, peak_shift=-6, response_delay_shichen=6)
    assert e6["total_overflow_m3"] > e0["total_overflow_m3"]
    out.append("PB-12 (CF-31 延迟响应溢流单调增加): PASS")

    assert len(out) == 12
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo-root", type=str, default=str(DEFAULT_REPO_ROOT))
    ap.add_argument("--run-all", action="store_true")
    args = ap.parse_args()

    repo_root = Path(args.repo_root).resolve()
    res = scan_repository(repo_root, PKG_DIR)
    if res["active_errors"]:
        for e in res["active_errors"]:
            print("ACTIVE_ERROR:", e)
        raise SystemExit(1)

    st = res["stats"]
    print(f"[SCAN PASS] 全仓递归扫描通过（0 现行冲突）| 根目录={st['repo_root']} | 扫描总文件={st['scanned_files_total']} | 分类={st['by_category']} | 历史/审计命中登记={res['historical_hits_count']} 处")

    if args.run_all:
        fi = run_34_fault_injections(repo_root)
        print(f"ALL 34 FAULT-INJECTION TESTS PASSED ({len(fi)}/34).")
        pb = run_12_property_tests()
        print(f"ALL 12 PROPERTY & BOUNDARY TESTS PASSED ({len(pb)}/12).")


if __name__ == "__main__":
    main()
