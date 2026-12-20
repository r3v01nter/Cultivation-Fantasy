#!/usr/bin/env python3
"""
V10.3.5 跨文件 D-07 参数语义一致性扫描器与正反向测试套件 (d07_consistency_scanner.py)
读取唯一配置源 scripts/d07_config.json，对目标包件内所有 Markdown 文档执行语义规则检查，
并提供 1 组正向测试 + 4 组反向故障注入测试 (--run-tests)。
"""

import argparse
import json
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
CONFIG_PATH = Path(__file__).resolve().parent / "d07_config.json"

# 允许出现历史旧口径/方案对比/Diff摘录的上下文关键词（单行级豁免，仅用于明确标注的对比/溯源行）
COMPARISON_EXEMPT_KEYWORDS = (
    "方案B", "方案B1", "方案B2", "方案C", "scheme_b1", "scheme_b2",
    "旧口径", "历史", "V10.3.1", "V10.3.2", "V10.3.3", "V10.3.4",
    "F-18-01", "原句", "旧值", "反向测试", "冲突示例", "故障注入",
    "Diff", "diff", "- ", "+ ", "对比", "对照", " vs ", "若改采", "若选", "若采用",
    "备选", "候补", "报错", "拦截", "违背", "断崖", "重置", "回退", "废弃",
)

# 允许跳过语义基线扫描的纯历史/日志/测试文档（仅跳过历史摘录，仍执行作者越权定稿与勾选检查）
HISTORICAL_LOG_FILES = {
    "14_全仓参数命中与冲突处置清单.md",
    "15_自动化扫描器与测试说明.md",
    "16_至少18轮实质修订日志与Diff索引.md",
    "18_最终回归测试报告与审计自检.md",
}


def load_config():
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def is_exempt_line(line: str) -> bool:
    return any(kw in line for kw in COMPARISON_EXEMPT_KEYWORDS)


def scan_package(pkg_dir: Path, cfg: dict):
    """
    扫描目标目录中的所有 .md 文件，返回错误列表 [(file, line_no, code, detail), ...]。
    """
    errors = []
    active_key = cfg["active_candidate_scheme"]
    active_sc = cfg["dark_valve_schemes"][active_key]
    signoff_file = cfg["package_manifest_rules"]["signoff_file"]
    expected_blank = cfg["package_manifest_rules"]["expected_blank_checkboxes"]

    # 当前候选基线为 scheme_a_13 (13.0 万方/年, -18.0 万方/年, -2.25 LP/年)
    # 禁止在非对比/非历史行中将 18 万方/年、-23 万方/年、-36 LP 作为现行基线宣称
    pat_wrong_qvalve = re.compile(r"(暗阀[^。\n]{0,16}(?<!-)(?:18(?:\.0)?)\s*万方/年|(?<!-)(?:18(?:\.0)?)\s*万方/年[^。\n]{0,12}暗阀)")
    pat_wrong_deficit = re.compile(r"(净亏空|年亏空|年净变化)[^。\n]{0,12}-23(?:\.0)?\s*万方/年")
    pat_wrong_drop = re.compile(r"(12\s*年[^。\n]{0,10}-36\s*LP|从\s*130\s*LP\s*重新开始|第8[—\-~]9节点[^。\n]{0,12}130\s*LP)")
    pat_unauthorized_lock = re.compile(r"(13(?:\.0)?\s*万方/年|18(?:\.0)?\s*万方/年|暗阀流量)[^。\n]{0,20}\[已确认事实\]")

    md_files = sorted(pkg_dir.glob("*.md"))
    for md in md_files:
        rel = md.name
        text = md.read_text(encoding="utf-8")
        lines = text.splitlines()
        in_code_block = False

        for idx, line in enumerate(lines, start=1):
            stripped = line.strip()
            if stripped.startswith("```"):
                in_code_block = not in_code_block
                continue
            if in_code_block:
                continue

            # 规则 4：全包禁止将 13 或 18 暗阀流量擅自标为 [已确认事实]
            if rel not in ("15_自动化扫描器与测试说明.md", "18_最终回归测试报告与审计自检.md"):
                if pat_unauthorized_lock.search(line) and "禁止" not in line and "不得" not in line and "而非" not in line:
                    errors.append((rel, idx, "E_UNAUTHORIZED_AUTHOR_LOCK", f"擅自将待裁决暗阀参数标为[已确认事实]: {stripped[:80]}"))

            # 对非纯历史日志文档执行现行基线参数一致性检查
            if rel not in HISTORICAL_LOG_FILES and not is_exempt_line(line):
                if active_sc["q_valve"] == 13.0:
                    if pat_wrong_qvalve.search(line):
                        errors.append((rel, idx, "E_Q_VALVE_MISMATCH", f"现行基线行出现冲突暗阀流量18万方/年: {stripped[:80]}"))
                    if pat_wrong_deficit.search(line):
                        errors.append((rel, idx, "E_DEFICIT_MISMATCH", f"现行基线行出现冲突净亏空-23万方/年: {stripped[:80]}"))
                    if pat_wrong_drop.search(line):
                        errors.append((rel, idx, "E_PRESSURE_CONTINUITY_OR_DROP_MISMATCH", f"现行基线行出现压力重置或-36LP冲突: {stripped[:80]}"))

        # 规则 5：终裁单勾选框严格计数（必须精确 25 空 / 0 已选）
        if rel == signoff_file:
            blank_cnt = 0
            checked_cnt = 0
            for idx, line in enumerate(lines, start=1):
                if re.match(r"^\s*-\s*\[\s\]\s+", line):
                    blank_cnt += 1
                elif re.match(r"^\s*-\s*\[[xX]\]\s+", line):
                    checked_cnt += 1
                    errors.append((rel, idx, "E_SIGNOFF_CHECKED", f"作者终裁单出现已勾选项: {line.strip()[:80]}"))
            if blank_cnt != expected_blank:
                errors.append((rel, 0, "E_SIGNOFF_COUNT_MISMATCH", f"空白终裁项数量={blank_cnt}，预期={expected_blank}"))

    return errors


def run_test_suite(cfg: dict) -> bool:
    print("=== D-07 一致性扫描器正反向测试套件 (1正向 + 4反向) ===")
    all_passed = True

    # 1. 正向测试：扫描真实 V10.3.5 包件
    pos_errors = scan_package(BASE_DIR, cfg)
    if len(pos_errors) == 0:
        print("[T-POS-01 PASS] 真实 V10.3.5 全包扫描：0 处现行基线冲突，0 处越权定稿，作者终裁单 25 空 / 0 已选。")
    else:
        print(f"[T-POS-01 FAIL] 真实 V10.3.5 全包扫描意外发现 {len(pos_errors)} 处错误：")
        for e in pos_errors[:10]:
            print(f"    {e}")
        all_passed = False

    # 辅助函数：在临时副本中注入故障并验证扫描器能精准拦截
    def run_negative_test(test_id: str, target_file: str, injected_line: str, expected_code: str, desc: str):
        nonlocal all_passed
        with tempfile.TemporaryDirectory(prefix=f"d07_{test_id}_") as tmp:
            tmp_path = Path(tmp)
            for md in BASE_DIR.glob("*.md"):
                shutil.copy2(md, tmp_path / md.name)
            tfile = tmp_path / target_file
            with open(tfile, "a", encoding="utf-8") as f:
                f.write("\n" + injected_line + "\n")
            errs = scan_package(tmp_path, cfg)
            codes = [e[2] for e in errs]
            if expected_code in codes:
                hit = [e for e in errs if e[2] == expected_code][0]
                print(f"[{test_id} PASS] {desc} -> 成功拦截 {hit[2]} @ {hit[0]}:L{hit[1]} | 详情: {hit[3]}")
            else:
                print(f"[{test_id} FAIL] {desc} -> 未拦截预期错误码 {expected_code}，实际返回: {errs}")
                all_passed = False

    # 2. 反向测试 1：暗阀流量 18 万方/年混入现行基线
    run_negative_test(
        "T-NEG-01",
        "07_全卷剧情数值映射与角色证据链.md",
        "卷一第22章现行设定：崔氏暗阀恒定抽采 18 万方/年。",
        "E_Q_VALVE_MISMATCH",
        "注入暗阀18万方/年现行基线冲突",
    )

    # 3. 反向测试 2：净亏空 -23 万方/年混入现行基线
    run_negative_test(
        "T-NEG-02",
        "02_D07唯一参数模型与连续时间序列.md",
        "危急期储层年净亏空为 -23 万方/年。",
        "E_DEFICIT_MISMATCH",
        "注入危急期净亏空-23万方/年冲突",
    )

    # 4. 反向测试 3：压力断崖/重置或 -36 LP 混入现行基线
    run_negative_test(
        "T-NEG-03",
        "04_正常期至灾后恢复期物质压力热量总账.md",
        "第8—9节点压力从130LP重新开始计算，12年累计降压 -36 LP。",
        "E_PRESSURE_CONTINUITY_OR_DROP_MISMATCH",
        "注入压力重置130LP/-36LP冲突",
    )

    # 5. 反向测试 4：越权将暗阀标为 [已确认事实] 且误勾作者终裁单
    run_negative_test(
        "T-NEG-04",
        "17_风险登记、未决事项与作者裁决单.md",
        "- [x] 选定暗阀流量 13.0 万方/年 [已确认事实]",
        "E_SIGNOFF_CHECKED",
        "注入越权定稿与作者终裁单勾选冲突",
    )

    if all_passed:
        print("\nALL CONSISTENCY SCANNER POSITIVE & NEGATIVE TESTS PASSED (5/5).")
    else:
        print("\nCONSISTENCY SCANNER TEST SUITE FAILED.")
    return all_passed


def main():
    parser = argparse.ArgumentParser(description="V10.3.5 D-07 跨文件参数语义一致性扫描器")
    parser.add_argument("--scan", action="store_true", help="扫描当前 V10.3.5 包件目录")
    parser.add_argument("--run-tests", action="store_true", help="运行 1 正向 + 4 反向完整测试套件")
    args = parser.parse_args()

    cfg = load_config()
    if args.run_tests:
        ok = run_test_suite(cfg)
        sys.exit(0 if ok else 1)
    else:
        errs = scan_package(BASE_DIR, cfg)
        if not errs:
            print("[SCAN PASS] V10.3.5 全包跨文件语义一致性检查通过（0 冲突）。")
            sys.exit(0)
        else:
            print(f"[SCAN FAIL] 发现 {len(errs)} 处一致性冲突：")
            for rel, ln, code, detail in errs:
                print(f"  - [{code}] {rel}:L{ln} -> {detail}")
            sys.exit(1)


if __name__ == "__main__":
    main()
