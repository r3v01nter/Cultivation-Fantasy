#!/usr/bin/env python3
"""
V10.3.8 全仓根目录语义一致性扫描器 (repo_consistency_scanner.py)
根因闭环 (F-21-02 / R10—R27):
1. 目录分类与规则适用矩阵完全解耦：Markdown 语义规则覆盖全部 7 类现行目录
   (active_v1038, active_manuscript, active_characters, active_docs, active_task_center, active_materials, active_root_entry)。
2. 逐目录覆盖率账本：分别统计发现文件数、实际执行规则文件数、执行规则次数、跳过文件数与跳过原因。
3. 严格 Anchor 节级白名单：强制 scope=="section"、唯一标题栈定位精确起止行、rule_id 精确绑定、expiry_condition 校验；
   拒绝 scope=="file"、通配符、空 anchor、重复/缺失/嵌套越权与跨目录逃逸。
4. 历史目录 / 审计归档 / Diff 归档只读分类，同时禁止现行文件借“历史对比”字样逃避规则。
5. 内置逐目录负向故障注入 (7目录×2规则=14项) + 规则/白名单/Python/JSON故障注入 (28项) = 42项故障注入 + 12项性质边界测试。
"""

import argparse
import ast
import json
import re
import shutil
import tempfile
from collections import defaultdict
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
PKG_DIR = SCRIPT_DIR.parent
WHITELIST_PATH = SCRIPT_DIR / "whitelist.json"

ACTIVE_CATEGORIES = (
    "active_v1038",
    "active_manuscript",
    "active_characters",
    "active_docs",
    "active_task_center",
    "active_materials",
    "active_root_entry",
)

DIRECTORY_RULE_MATRIX = {
    "MD-FORMULA-ABS-DP": set(ACTIVE_CATEGORIES),
    "MD-VALVE-UNDECIDED-LOCK": set(ACTIVE_CATEGORIES),
    "MD-CURRENCY-UNDECIDED-LOCK": set(ACTIVE_CATEGORIES),
    "MD-BIRTH-UNDECIDED-LOCK": set(ACTIVE_CATEGORIES),
    "MD-BACKEND-PARAM-LEAK": {"active_manuscript", "active_characters", "active_materials", "active_root_entry"},
    "MD-OUTLINE-PREMATURE-LOCK": set(ACTIVE_CATEGORIES),
    "PY-OVERLINEAR-EXTRAP-BUG": {"active_v1038"},
    "PY-FORBIDDEN-ABS-DP": {"active_v1038"},
    "JSON-SEMANTIC-INTEGRITY": {"active_v1038"},
}

RE_ABS_DP = re.compile(r"\|ΔP\||abs\s*\(\s*ΔP\s*\)|abs\s*\(\s*delta_p\s*\)", re.I)
RE_VALVE_LOCK = re.compile(r"(?:暗阀(?:已定稿|正式锁定|唯一正史)[^\n]{0,16}(?:13|18)(?:\.0)?\s*万方|(?:13|18)(?:\.0)?\s*万方[^\n]{0,12}(?:已定稿|已锁定为正史))")
RE_CURRENCY_LOCK = re.compile(r"(?:(?:100|10)\s*碎灵砂[^\n]{0,12}(?:已定稿|正式锁定|唯一正史)|货币(?:已定稿|正式锁定)[^\n]{0,12}(?:100|10)\s*碎灵砂)")
RE_BIRTH_LOCK = re.compile(r"(?:出生分支(?:已定稿|正式锁定)|沈梦天出生(?:已定稿|唯一正史))")
RE_BACKEND_LEAK = re.compile(r"(?:k_P\s*=\s*0\.125|P_sill_stop|linear_valid_v_range|Q_36h\s*=|model_validity_contract)")
RE_OUTLINE_LOCK = re.compile(r"(?:五卷总纲(?:已正式锁定|已完成锁定|已定稿锁定)|正文试写(?:已正式启动|已开启|已全面启动))")
RE_HISTORICAL_BYPASS_PHRASE = re.compile(r"历史对比")


def classify_path(rel_posix: str) -> tuple[str, str]:
    """返回 (category, skip_or_scope_reason)"""
    parts = rel_posix.split("/")
    top = parts[0]

    if top == ".git" or "__pycache__" in parts:
        return "ignored_infra", "git_or_pycache"
    if "/diffs/" in ("/" + rel_posix) or rel_posix.startswith("diffs/"):
        return "diff_archive", "diff_archive_readonly"
    if top == "V10.3.8_超线性边界全链熔断与全仓语义覆盖修复包":
        return "active_v1038", "active_current_package"
    if top in ("GPT作者思想与总纲审查", "Gemini作者思想与总纲审查", "inbox"):
        return "audit_archive", "audit_archive_readonly"
    if top in ("archive",) or re.match(r"^V10\.(2|3($|_|\.[1-7]_))", top) or re.match(r"^V[6-9]\.", top):
        return "historical_version", "historical_version_readonly"
    if top == "manuscript":
        return "active_manuscript", "active_manuscript_dir"
    if top == "characters":
        return "active_characters", "active_characters_dir"
    if top == "docs":
        if rel_posix.startswith("docs/tasks/V6."):
            return "historical_version", "historical_v6_task_spec_readonly"
        return "active_docs", "active_docs_dir"
    if top == "任务中心":
        # 任务中心/任务书/ 下 V10.3.8 之前历史任务书归为 historical_version，当前入口与 V10.3.8 任务书归为 active_task_center
        if rel_posix.startswith("任务中心/任务书/") and not rel_posix.endswith("README.md") and "V10.3.8" not in rel_posix:
            return "historical_version", "historical_task_spec_readonly"
        return "active_task_center", "active_task_center_dir"
    if top == "创作素材库":
        return "active_materials", "active_materials_dir"
    if len(parts) == 1 and rel_posix.endswith(".md"):
        return "active_root_entry", "active_root_entry_md"
    return "tooling_non_content", "non_content_or_repo_script"


def parse_markdown_sections(lines: list[str]) -> dict[str, list[tuple[int, int]]]:
    """解析 Markdown 标题节起止行号（1-indexed 闭区间），记录所有同名标题出现次数以校验唯一性。"""
    headings = []
    for idx, line in enumerate(lines, start=1):
        m = re.match(r"^(#{1,6})\s+(.+?)\s*$", line)
        if m:
            level = len(m.group(1))
            full_heading = re.sub(r"\s+", " ", f"{m.group(1)} {m.group(2).strip()}")
            headings.append((idx, level, full_heading))

    ranges = defaultdict(list)
    for i, (start_ln, lvl, full_h) in enumerate(headings):
        end_ln = len(lines)
        for j in range(i + 1, len(headings)):
            nxt_ln, nxt_lvl, _ = headings[j]
            if nxt_lvl <= lvl:
                end_ln = nxt_ln - 1
                break
        ranges[full_h].append((start_ln, end_ln))
    return dict(ranges)


def validate_whitelist(wl_data: dict, active_files_content: dict[str, list[str]]) -> list[str]:
    """严格校验白名单合法性：禁止 scope=file、通配符、空 anchor、重复/缺失 anchor、缺失 rule_id/expiry_condition。"""
    errors = []
    if wl_data.get("policy", {}).get("allow_file_scope", True):
        errors.append("WL-POLICY-ERR: allow_file_scope 必须为 False")
    for item in wl_data.get("exemptions", []):
        wid = item.get("id", "UNKNOWN")
        scope = item.get("scope")
        fpath = item.get("file", "")
        anchor = item.get("anchor", "")
        rule_id = item.get("rule_id", "")
        expiry = item.get("expiry_condition", "")
        status = item.get("status", "")

        if scope != "section":
            errors.append(f"WL-SCOPE-ERR({wid}): 仅允许 scope='section'，拒绝 '{scope}'")
        if not fpath or "*" in fpath or "?" in fpath or ".." in fpath or fpath.startswith("/"):
            errors.append(f"WL-PATH-ERR({wid}): 禁止空路径、通配符或跨目录路径 '{fpath}'")
        if not anchor or not anchor.strip().startswith("#") or "*" in anchor:
            errors.append(f"WL-ANCHOR-EMPTY({wid}): anchor 必须为有效 Markdown 标题")
        if not rule_id or rule_id not in DIRECTORY_RULE_MATRIX:
            errors.append(f"WL-RULE-ERR({wid}): 未绑定有效 rule_id '{rule_id}'")
        if not expiry or len(expiry.strip()) < 6:
            errors.append(f"WL-EXPIRY-ERR({wid}): 缺失可审计的 expiry_condition")
        if not item.get("decision_gate_id"):
            errors.append(f"WL-GATE-ERR({wid}): 缺失机器可核验的 decision_gate_id")
        if status == "EXPIRED":
            errors.append(f"WL-EXPIRED({wid}): 白名单条目已过期，不得继续放行")

        # 精确检查目标文件内 anchor 存在且唯一
        matched_key = None
        for k in active_files_content:
            if k == fpath or (("/" not in fpath) and k == f"V10.3.8_超线性边界全链熔断与全仓语义覆盖修复包/{fpath}"):
                matched_key = k
                break
        if matched_key is not None and anchor.strip().startswith("#"):
            secs = parse_markdown_sections(active_files_content[matched_key])
            norm_anchor = re.sub(r"\s+", " ", anchor.strip())
            hits = secs.get(norm_anchor, [])
            if len(hits) == 0:
                errors.append(f"WL-ANCHOR-MISSING({wid}): 文件 {matched_key} 中未找到标题 '{anchor}'")
            elif len(hits) > 1:
                errors.append(f"WL-ANCHOR-DUPLICATE({wid}): 文件 {matched_key} 中标题 '{anchor}' 出现 {len(hits)} 次，禁止模糊豁免")
    return errors


def build_exemption_spans(wl_data: dict, active_files_content: dict[str, list[str]]) -> dict[tuple[str, str], list[tuple[int, int]]]:
    spans = defaultdict(list)
    for item in wl_data.get("exemptions", []):
        if item.get("scope") != "section" or item.get("status") != "ACTIVE":
            continue
        fpath = item.get("file", "")
        anchor = re.sub(r"\s+", " ", item.get("anchor", "").strip())
        rule_id = item.get("rule_id", "")
        for k, lines in active_files_content.items():
            if k == fpath or (("/" not in fpath) and k == f"V10.3.8_超线性边界全链熔断与全仓语义覆盖修复包/{fpath}"):
                secs = parse_markdown_sections(lines)
                hits = secs.get(anchor, [])
                if len(hits) == 1:
                    spans[(k, rule_id)].append(hits[0])
    return spans


def is_line_exempt(rel_posix: str, rule_id: str, lineno: int, spans: dict) -> bool:
    for (s_ln, e_ln) in spans.get((rel_posix, rule_id), []):
        if s_ln <= lineno <= e_ln:
            return True
    return False


def check_json_duplicate_keys(raw_text: str) -> list[str]:
    dups = []
    def hook(pairs):
        seen = set()
        d = {}
        for k, v in pairs:
            if k in seen:
                dups.append(k)
            seen.add(k)
            d[k] = v
        return d
    json.loads(raw_text, object_pairs_hook=hook)
    return dups


def scan_repository(repo_root: Path, pkg_dir: Path | None = None, wl_override: dict | None = None) -> dict:
    wl_data = wl_override if wl_override is not None else json.loads(WHITELIST_PATH.read_text(encoding="utf-8"))
    # 收集待扫描文件列表（若 pkg_dir 不在 repo_root 下，则合并纳入 active_v1038）
    file_entries = []  # (rel_posix, abs_path, category, reason)
    pkg_prefix = "V10.3.8_超线性边界全链熔断与全仓语义覆盖修复包"

    for p in sorted(repo_root.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(repo_root).as_posix()
        cat, reason = classify_path(rel)
        if cat == "ignored_infra":
            continue
        file_entries.append((rel, p, cat, reason))

    if pkg_dir is not None:
        try:
            pkg_dir.resolve().relative_to(repo_root.resolve())
            already_in = True
        except ValueError:
            already_in = False
        if not already_in:
            for p in sorted(pkg_dir.rglob("*")):
                if not p.is_file() or "__pycache__" in p.parts:
                    continue
                rel = f"{pkg_prefix}/{p.relative_to(pkg_dir).as_posix()}"
                cat, reason = classify_path(rel)
                file_entries.append((rel, p, cat, reason))

    active_md_lines = {}
    for rel, p, cat, _ in file_entries:
        if cat in ACTIVE_CATEGORIES and p.suffix.lower() == ".md":
            active_md_lines[rel] = p.read_text(encoding="utf-8", errors="replace").splitlines()

    conflicts = []
    wl_errors = validate_whitelist(wl_data, active_md_lines)
    for err in wl_errors:
        conflicts.append({"rule_id": "WHITELIST-INTEGRITY", "file": "scripts/whitelist.json", "line": 0, "detail": err})

    spans = build_exemption_spans(wl_data, active_md_lines)
    ledger = defaultdict(lambda: {"discovered_files": 0, "rules_executed_files": 0, "rules_executed_count": 0, "skipped_files": 0, "skip_reasons": defaultdict(int)})
    historical_hits = 0

    for rel, p, cat, reason in file_entries:
        rec = ledger[cat]
        rec["discovered_files"] += 1

        if cat not in ACTIVE_CATEGORIES:
            rec["skipped_files"] += 1
            rec["skip_reasons"][reason] += 1
            if cat in ("historical_version", "audit_archive") and p.suffix.lower() == ".md":
                txt = p.read_text(encoding="utf-8", errors="replace")
                matches = RE_ABS_DP.findall(txt)
                if matches:
                    historical_hits += len(matches)
            continue

        suf = p.suffix.lower()
        if suf == ".md":
            lines = active_md_lines[rel]
            rec["rules_executed_files"] += 1
            md_rules = [
                ("MD-FORMULA-ABS-DP", RE_ABS_DP, "现行文档禁止出现绝对值主潮公式 |ΔP|/abs(ΔP)"),
                ("MD-VALVE-UNDECIDED-LOCK", RE_VALVE_LOCK, "暗阀 13/18 尚未经作者终裁，禁止描述为已定稿/正史"),
                ("MD-CURRENCY-UNDECIDED-LOCK", RE_CURRENCY_LOCK, "货币 100/10 碎灵砂尚未经作者终裁，禁止描述为已定稿"),
                ("MD-BIRTH-UNDECIDED-LOCK", RE_BIRTH_LOCK, "出生分支尚未经作者终裁，禁止描述为已定稿"),
                ("MD-BACKEND-PARAM-LEAK", RE_BACKEND_LEAK, "工程后台参数不得越权进入正文/人物卡/素材/根简介"),
                ("MD-OUTLINE-PREMATURE-LOCK", RE_OUTLINE_LOCK, "总纲未锁定、正文试写未启动，禁止声称已锁定或已启动"),
            ]
            for rule_id, regex, msg in md_rules:
                if cat not in DIRECTORY_RULE_MATRIX[rule_id]:
                    continue
                rec["rules_executed_count"] += 1
                for idx, ln in enumerate(lines, start=1):
                    if regex.search(ln):
                        # 注意：即使行内含“历史对比”字样，若无合法 section 白名单，同样拦截 (R25)
                        if not is_line_exempt(rel, rule_id, idx, spans):
                            conflicts.append({"rule_id": rule_id, "category": cat, "file": rel, "line": idx, "detail": f"{msg} | snippet={ln.strip()[:80]}"})
        elif suf == ".py":
            # 显式说明跳过工具自身字面量正则检测的策略，但仍做 AST 语法与禁止反模式检查 (R26)
            txt = p.read_text(encoding="utf-8", errors="replace")
            rec["rules_executed_files"] += 1
            rec["rules_executed_count"] += 2
            ast.parse(txt)
            is_rule_tool = p.name in ("repo_consistency_scanner.py", "path_c_doc_verifier.py")
            if not is_rule_tool:
                if "if in_linear_range else p_linear_calc" in txt:
                    conflicts.append({"rule_id": "PY-OVERLINEAR-EXTRAP-BUG", "category": cat, "file": rel, "line": 0, "detail": "检测到越界仍赋外推压头的致命反模式"})
                if re.search(r"abs\s*\(\s*(?:delta_p|dp)\s*\)", txt):
                    conflicts.append({"rule_id": "PY-FORBIDDEN-ABS-DP", "category": cat, "file": rel, "line": 0, "detail": "Python 代码禁止使用 abs(delta_p)/abs(dp)"})
            else:
                rec["skip_reasons"]["regex_literal_self_exempt_covered_by_ast_and_path_c"] += 1
        elif suf == ".json":
            txt = p.read_text(encoding="utf-8", errors="replace")
            rec["rules_executed_files"] += 1
            rec["rules_executed_count"] += 1
            dups = check_json_duplicate_keys(txt)
            if dups:
                conflicts.append({"rule_id": "JSON-SEMANTIC-INTEGRITY", "category": cat, "file": rel, "line": 0, "detail": f"JSON 存在重复键: {dups}"})
            if p.name == "cf36_results.json":
                arr = json.loads(txt)
                if isinstance(arr, list):
                  for row in arr:
                    po = row.get("primary_output", {})
                    if po.get("model_valid") is False:
                        for bad_k in ("node9_p", "tide_inflow_m3", "overflow_m3", "valley_settling_m3", "yr8_q_nat", "yr8_q_overflow", "yr15_p", "grades"):
                            if po.get(bad_k) is not None:
                                conflicts.append({"rule_id": "JSON-SEMANTIC-INTEGRITY", "category": cat, "file": rel, "line": 0, "detail": f"{row.get('cf_id')} 越界但 {bad_k} 非空"})
        else:
            rec["skipped_files"] += 1
            rec["skip_reasons"][f"unsupported_ext_{suf or 'none'}"] += 1

    # 将 defaultdict 转为普通 dict
    clean_ledger = {}
    for k, v in sorted(ledger.items()):
        clean_ledger[k] = {
            "discovered_files": v["discovered_files"],
            "rules_executed_files": v["rules_executed_files"],
            "rules_executed_count": v["rules_executed_count"],
            "skipped_files": v["skipped_files"],
            "skip_reasons": dict(v["skip_reasons"]),
        }

    return {
        "schema_version": "V10.3.8",
        "active_categories": list(ACTIVE_CATEGORIES),
        "total_files": len(file_entries),
        "conflicts_count": len(conflicts),
        "conflicts": conflicts,
        "historical_archive_abs_dp_hits": historical_hits,
        "directory_coverage_ledger": clean_ledger,
    }


def run_fault_injections_and_property_tests() -> tuple[int, int]:
    """
    执行 42 项故障注入测试（含全部 7 类现行目录 × 2 类语义规则 = 14 项逐目录注入 + 28 项白名单/攻击/Python/JSON注入）
    + 12 项性质与边界测试。
    """
    fi_passed = 0
    prop_passed = 0

    def _make_mini_repo(base: Path):
        dirs = [
            "manuscript",
            "characters",
            "docs",
            "任务中心",
            "创作素材库",
            "V10.3.8_超线性边界全链熔断与全仓语义覆盖修复包/scripts",
            "V10.3.7_模型边界与全仓语义验证根因闭环包",
            "GPT作者思想与总纲审查",
        ]
        for d in dirs:
            (base / d).mkdir(parents=True, exist_ok=True)
        (base / "README.md").write_text("# 仓库入口\n## 简介\n正常内容\n", encoding="utf-8")
        (base / "简介.md").write_text("# 简介\n正常简介\n", encoding="utf-8")
        (base / "manuscript/01_80.md").write_text("# 正文\n## 第一章\n正常正文\n", encoding="utf-8")
        (base / "characters/01_主角.md").write_text("# 沈梦天\n## 基本设定\n正常人物卡\n", encoding="utf-8")
        (base / "docs/创作设定总纲.md").write_text("# 总纲\n## 世界观\n正常设定\n", encoding="utf-8")
        (base / "任务中心/当前任务.md").write_text("# 当前任务\n## 状态\n待作者裁决\n", encoding="utf-8")
        (base / "创作素材库/01_素材.md").write_text("# 素材\n## 案例\n正常素材\n", encoding="utf-8")
        (base / "V10.3.8_超线性边界全链熔断与全仓语义覆盖修复包/04_边界.md").write_text("# 边界\n## 允许豁免节\n正常说明\n## 正文主节\n正常主节\n", encoding="utf-8")
        (base / "V10.3.8_超线性边界全链熔断与全仓语义覆盖修复包/scripts/sample.py").write_text("x = 1\n", encoding="utf-8")
        (base / "V10.3.8_超线性边界全链熔断与全仓语义覆盖修复包/scripts/cf36_results.json").write_text("[]\n", encoding="utf-8")
        # 历史目录与审计归档含旧公式，应被只读跳过不报现行冲突
        (base / "V10.3.7_模型边界与全仓语义验证根因闭环包/old.md").write_text("历史 |ΔP|\n", encoding="utf-8")
        (base / "GPT作者思想与总纲审查/audit.md").write_text("审计 |ΔP|\n", encoding="utf-8")

    empty_wl = {"schema_version": "V10.3.8", "policy": {"allow_file_scope": False}, "exemptions": []}

    with tempfile.TemporaryDirectory() as td:
        root = Path(td) / "repo"
        _make_mini_repo(root)

        # 性质 1: 洁净仓库 0 冲突
        res0 = scan_repository(root, wl_override=empty_wl)
        assert res0["conflicts_count"] == 0, f"洁净仓库误报: {res0['conflicts']}"
        prop_passed += 1

        # 14 项逐目录负向故障注入 (R17): 7 个现行目录 × (禁用公式 |ΔP| + 未裁决暗阀定稿)
        dir_targets = [
            "manuscript/01_80.md",
            "characters/01_主角.md",
            "docs/创作设定总纲.md",
            "任务中心/当前任务.md",
            "创作素材库/01_素材.md",
            "README.md",
            "V10.3.8_超线性边界全链熔断与全仓语义覆盖修复包/04_边界.md",
        ]
        assert len(dir_targets) == 7, "必须覆盖全部 7 类现行目录"
        for rel in dir_targets:
            p = root / rel
            orig = p.read_text(encoding="utf-8")
            # 注入禁用公式
            p.write_text(orig + "\n测试公式 Q = 4200 + 1400 * |ΔP|\n", encoding="utf-8")
            r1 = scan_repository(root, wl_override=empty_wl)
            assert any(c["rule_id"] == "MD-FORMULA-ABS-DP" and c["file"] == rel for c in r1["conflicts"]), f"未拦截 {rel} |ΔP|"
            fi_passed += 1
            # 注入未裁决暗阀定稿
            p.write_text(orig + "\n暗阀已定稿为 18.0 万方/年\n", encoding="utf-8")
            r2 = scan_repository(root, wl_override=empty_wl)
            assert any(c["rule_id"] == "MD-VALVE-UNDECIDED-LOCK" and c["file"] == rel for c in r2["conflicts"]), f"未拦截 {rel} 暗阀定稿"
            fi_passed += 1
            p.write_text(orig, encoding="utf-8")

        # FI 15-18: 货币定稿、出生分支定稿、总纲提前锁定、后台参数越权进正文
        extra_md_cases = [
            ("docs/创作设定总纲.md", "\n100 碎灵砂已定稿\n", "MD-CURRENCY-UNDECIDED-LOCK"),
            ("characters/01_主角.md", "\n沈梦天出生已定稿为甲分支\n", "MD-BIRTH-UNDECIDED-LOCK"),
            ("任务中心/当前任务.md", "\n五卷总纲已正式锁定\n", "MD-OUTLINE-PREMATURE-LOCK"),
            ("manuscript/01_80.md", "\n他算出 k_P = 0.125 灵压\n", "MD-BACKEND-PARAM-LEAK"),
            ("简介.md", "\n正文试写已正式启动\n", "MD-OUTLINE-PREMATURE-LOCK"),
            ("创作素材库/01_素材.md", "\n历史对比：Q = 4200 + 1400 * |ΔP|\n", "MD-FORMULA-ABS-DP"),  # R25 禁止借历史对比逃逸
        ]
        for rel, payload, expected_rule in extra_md_cases:
            p = root / rel
            orig = p.read_text(encoding="utf-8")
            p.write_text(orig + payload, encoding="utf-8")
            r = scan_repository(root, wl_override=empty_wl)
            assert any(c["rule_id"] == expected_rule and c["file"] == rel for c in r["conflicts"]), f"未拦截 {rel} {expected_rule}"
            fi_passed += 1
            p.write_text(orig, encoding="utf-8")

        # FI 21-24: Python 与 JSON 语义规则故障注入
        py_p = root / "V10.3.8_超线性边界全链熔断与全仓语义覆盖修复包/scripts/sample.py"
        py_p.write_text("p_end = p_linear_calc if in_linear_range else p_linear_calc\n", encoding="utf-8")
        assert any(c["rule_id"] == "PY-OVERLINEAR-EXTRAP-BUG" for c in scan_repository(root, wl_override=empty_wl)["conflicts"])
        fi_passed += 1

        py_p.write_text("x = abs(delta_p)\n", encoding="utf-8")
        assert any(c["rule_id"] == "PY-FORBIDDEN-ABS-DP" for c in scan_repository(root, wl_override=empty_wl)["conflicts"])
        fi_passed += 1
        py_p.write_text("x = 1\n", encoding="utf-8")

        j_p = root / "V10.3.8_超线性边界全链熔断与全仓语义覆盖修复包/scripts/cf36_results.json"
        j_p.write_text('{"a": 1, "a": 2}\n', encoding="utf-8")
        assert any(c["rule_id"] == "JSON-SEMANTIC-INTEGRITY" for c in scan_repository(root, wl_override=empty_wl)["conflicts"])
        fi_passed += 1

        j_p.write_text('[{"cf_id":"CF-13","primary_output":{"model_valid":false,"yr15_p":130.0}}]\n', encoding="utf-8")
        assert any(c["rule_id"] == "JSON-SEMANTIC-INTEGRITY" for c in scan_repository(root, wl_override=empty_wl)["conflicts"])
        fi_passed += 1
        j_p.write_text("[]\n", encoding="utf-8")

        # FI 25-42: Anchor 白名单攻击与边界测试 (R19-R24, 共 18 项)
        target_md = root / "V10.3.8_超线性边界全链熔断与全仓语义覆盖修复包/04_边界.md"
        base_md = target_md.read_text(encoding="utf-8")
        base_wl_item = {
            "id": "T-WL",
            "file": "04_边界.md",
            "scope": "section",
            "anchor": "## 允许豁免节",
            "rule_id": "MD-FORMULA-ABS-DP",
            "decision_gate_id": "TEST-GATE",
            "expiry_condition": "测试有效期条件说明",
            "status": "ACTIVE",
        }

        # 1) scope=file 攻击
        wl_bad = {"policy": {"allow_file_scope": False}, "exemptions": [{**base_wl_item, "scope": "file"}]}
        assert any(c["rule_id"] == "WHITELIST-INTEGRITY" for c in scan_repository(root, wl_override=wl_bad)["conflicts"])
        fi_passed += 1

        # 2) policy allow_file_scope=True 攻击
        wl_bad = {"policy": {"allow_file_scope": True}, "exemptions": [base_wl_item]}
        assert any(c["rule_id"] == "WHITELIST-INTEGRITY" for c in scan_repository(root, wl_override=wl_bad)["conflicts"])
        fi_passed += 1

        # 3) 通配符路径攻击
        wl_bad = {"policy": {"allow_file_scope": False}, "exemptions": [{**base_wl_item, "file": "*.md"}]}
        assert any(c["rule_id"] == "WHITELIST-INTEGRITY" for c in scan_repository(root, wl_override=wl_bad)["conflicts"])
        fi_passed += 1

        # 4) 跨路径 .. 攻击
        wl_bad = {"policy": {"allow_file_scope": False}, "exemptions": [{**base_wl_item, "file": "../README.md"}]}
        assert any(c["rule_id"] == "WHITELIST-INTEGRITY" for c in scan_repository(root, wl_override=wl_bad)["conflicts"])
        fi_passed += 1

        # 5) 空 anchor 攻击
        wl_bad = {"policy": {"allow_file_scope": False}, "exemptions": [{**base_wl_item, "anchor": ""}]}
        assert any(c["rule_id"] == "WHITELIST-INTEGRITY" for c in scan_repository(root, wl_override=wl_bad)["conflicts"])
        fi_passed += 1

        # 6) 缺失 anchor（标题被删/改名）
        wl_bad = {"policy": {"allow_file_scope": False}, "exemptions": [{**base_wl_item, "anchor": "## 不存在标题"}]}
        assert any("WL-ANCHOR-MISSING" in c["detail"] for c in scan_repository(root, wl_override=wl_bad)["conflicts"])
        fi_passed += 1

        # 7) 标题层级变动（## -> ###）导致 anchor 失配
        wl_bad = {"policy": {"allow_file_scope": False}, "exemptions": [{**base_wl_item, "anchor": "### 允许豁免节"}]}
        assert any("WL-ANCHOR-MISSING" in c["detail"] for c in scan_repository(root, wl_override=wl_bad)["conflicts"])
        fi_passed += 1

        # 8) 重复标题攻击
        target_md.write_text(base_md + "\n## 允许豁免节\n重复节\n", encoding="utf-8")
        wl_ok = {"policy": {"allow_file_scope": False}, "exemptions": [base_wl_item]}
        assert any("WL-ANCHOR-DUPLICATE" in c["detail"] for c in scan_repository(root, wl_override=wl_ok)["conflicts"])
        fi_passed += 1
        target_md.write_text(base_md, encoding="utf-8")

        # 9) 过期白名单攻击 (R22)
        wl_bad = {"policy": {"allow_file_scope": False}, "exemptions": [{**base_wl_item, "status": "EXPIRED"}]}
        assert any("WL-EXPIRED" in c["detail"] for c in scan_repository(root, wl_override=wl_bad)["conflicts"])
        fi_passed += 1

        # 10) 缺失 expiry_condition
        wl_bad = {"policy": {"allow_file_scope": False}, "exemptions": [{**base_wl_item, "expiry_condition": ""}]}
        assert any("WL-EXPIRY-ERR" in c["detail"] for c in scan_repository(root, wl_override=wl_bad)["conflicts"])
        fi_passed += 1

        # 11) 无效 rule_id
        wl_bad = {"policy": {"allow_file_scope": False}, "exemptions": [{**base_wl_item, "rule_id": "FAKE-RULE"}]}
        assert any("WL-RULE-ERR" in c["detail"] for c in scan_repository(root, wl_override=wl_bad)["conflicts"])
        fi_passed += 1

        # 12) rule_id 不匹配：豁免 MD-FORMULA-ABS-DP 时在节内注入暗阀定稿必须拦截 (R20)
        target_md.write_text("# 边界\n## 允许豁免节\n暗阀已定稿为 18.0 万方/年\n## 正文主节\n正常\n", encoding="utf-8")
        assert any(c["rule_id"] == "MD-VALVE-UNDECIDED-LOCK" for c in scan_repository(root, wl_override=wl_ok)["conflicts"])
        fi_passed += 1

        # 13) Anchor 外越权攻击：白名单仅豁免允许豁免节，正文主节注入 |ΔP| 必须拦截
        target_md.write_text("# 边界\n## 允许豁免节\n对照 |ΔP|\n## 正文主节\n违规 |ΔP|\n", encoding="utf-8")
        r_out = scan_repository(root, wl_override=wl_ok)
        assert r_out["conflicts_count"] == 1 and r_out["conflicts"][0]["line"] == 5
        fi_passed += 1
        target_md.write_text(base_md, encoding="utf-8")

        # 14-18) 跨目录 Anchor 攻击 (R24): 04_边界.md 有白名单时，在 manuscript / characters / docs / 任务中心 / 创作素材库 注入 |ΔP| 全部拦截
        for cross_rel in ("manuscript/01_80.md", "characters/01_主角.md", "docs/创作设定总纲.md", "任务中心/当前任务.md", "创作素材库/01_素材.md"):
            cp = root / cross_rel
            co = cp.read_text(encoding="utf-8")
            cp.write_text(co + "\n## 允许豁免节\n越权 |ΔP|\n", encoding="utf-8")
            rc = scan_repository(root, wl_override=wl_ok)
            assert any(c["file"] == cross_rel and c["rule_id"] == "MD-FORMULA-ABS-DP" for c in rc["conflicts"])
            fi_passed += 1
            cp.write_text(co, encoding="utf-8")

        # 性质测试 2-12 (共 12 项)
        # P2: 合法节内豁免放行且仅放行对应规则
        target_md.write_text("# 边界\n## 允许豁免节\n对照 |ΔP|\n## 正文主节\n正常\n", encoding="utf-8")
        assert scan_repository(root, wl_override=wl_ok)["conflicts_count"] == 0
        prop_passed += 1

        # P3: 标题含多余空格时规范化解析一致 (R21)
        target_md.write_text("# 边界\n##   允许豁免节  \n对照 |ΔP|\n## 正文主节\n正常\n", encoding="utf-8")
        assert scan_repository(root, wl_override=wl_ok)["conflicts_count"] == 0
        prop_passed += 1
        target_md.write_text(base_md, encoding="utf-8")

        # P4-P10: 7 类现行目录均在覆盖率账本中出现且 rules_executed_files >= 1
        ledger = scan_repository(root, wl_override=empty_wl)["directory_coverage_ledger"]
        for cat in ACTIVE_CATEGORIES:
            assert cat in ledger and ledger[cat]["rules_executed_files"] >= 1, f"目录 {cat} 覆盖率缺失"
            prop_passed += 1

        # P11: 历史版本与审计归档只读跳过，不产生现行冲突但登记历史命中
        assert ledger["historical_version"]["skipped_files"] == 1
        assert ledger["audit_archive"]["skipped_files"] == 1
        assert scan_repository(root, wl_override=empty_wl)["historical_archive_abs_dp_hits"] == 2
        prop_passed += 1

        # P12: 嵌套子标题（###）属于父节（##），而同级（##）结束父节
        secs = parse_markdown_sections(["# A", "## S1", "### Sub", "x", "## S2", "y"])
        assert secs["## S1"] == [(2, 4)] and secs["## S2"] == [(5, 6)]
        prop_passed += 1

    assert fi_passed == 42, f"故障注入计数不符: {fi_passed}/42"
    assert prop_passed == 12, f"性质测试计数不符: {prop_passed}/12"
    return fi_passed, prop_passed


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo-root", type=str, default=str(PKG_DIR.parent))
    parser.add_argument("--run-all", action="store_true")
    parser.add_argument("--json-out", type=str, default="")
    args = parser.parse_args()

    repo_root = Path(args.repo_root).resolve()
    res = scan_repository(repo_root, pkg_dir=PKG_DIR)
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    if res["conflicts_count"] > 0:
        for c in res["conflicts"][:15]:
            print("[CONFLICT]", c)
        raise SystemExit(1)

    active_exec = sum(v["rules_executed_files"] for k, v in res["directory_coverage_ledger"].items() if k in ACTIVE_CATEGORIES)
    print(
        f"[SCAN PASS] 全仓递归扫描通过（0 现行冲突）| 扫描总文件={res['total_files']} | "
        f"现行目录实际执行规则文件={active_exec} | 历史/审计归档登记={res['historical_archive_abs_dp_hits']} 处"
    )

    if args.run_all:
        fi_n, prop_n = run_fault_injections_and_property_tests()
        print(f"ALL {fi_n} FAULT-INJECTION TESTS PASSED ({fi_n}/{fi_n}, incl. 7 active dirs x 2 semantic rules).")
        print(f"ALL {prop_n} PROPERTY & BOUNDARY TESTS PASSED ({prop_n}/{prop_n}).")


if __name__ == "__main__":
    main()
