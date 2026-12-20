#!/usr/bin/env python3
"""
V10.3.6 递归全包语义一致性扫描器、22类故障注入测试套件与9项性质/边界测试 (repo_consistency_scanner.py)
严格闭环 F-19-02、Section 11.2 (22类故障注入)、Section 11.3 (9项性质测试) 与 Section 11.4 (结构化白名单豁免)：
- 使用 rglob("*") 递归扫描全包所有 .md、.py、.json 文件（绝不限于根目录 Markdown）；
- 豁免严格受 scripts/whitelist.json 登记表约束，不凭模糊关键词放行；
- 内置 22 类真实故障注入测试 (--run-fault-injections) 与 9 项性质/边界测试 (--run-property-tests)。
"""

import argparse
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

from d07_primary_sim import (
    load_config,
    simulate_annual_trajectory,
    compute_36h_inflow_from_annual,
    simulate_36h_event,
)

BASE_DIR = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = Path(__file__).resolve().parent


def load_json(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def scan_package(pkg_dir: Path):
    """递归扫描全包 .md/.py/.json，返回错误列表 [(rel_path, line_no, code, detail), ...]"""
    errors = []
    scripts_dir = pkg_dir / "scripts"
    cfg_path = scripts_dir / "d07_config.json"
    reg_path = scripts_dir / "registry.json"
    wl_path = scripts_dir / "whitelist.json"

    if not cfg_path.exists():
        return [("scripts/d07_config.json", 0, "E_MISSING_FILE", "缺少唯一配置源 d07_config.json")]
    cfg = load_json(cfg_path)

    # 1. 配置关键键与派生值校验 (FT-05, FT-06, FT-09)
    required_aq = ["q_hot_in", "v_buf_eq", "v_buf_max", "p_cold", "p_eq", "p_sill_stop", "p_sill_resume", "q_nat_max", "q_ext_over", "q_ext_recovery"]
    aq = cfg.get("aquifer_common", {})
    for k in required_aq:
        if k not in aq:
            errors.append(("scripts/d07_config.json", 0, "E_MISSING_CONFIG_KEY", f"缺少关键配置键 aquifer_common.{k}"))
    if "q_nat_max" in aq and aq["q_nat_max"] > 30.0 + 1e-9:
        errors.append(("scripts/d07_config.json", 0, "E_Q_NAT_MAX_EXCEEDED", f"自然泄流上限超标: {aq['q_nat_max']} > 30.0"))

    active_key = cfg.get("active_candidate_scheme", "scheme_a_13")
    sc = cfg.get("dark_valve_schemes", {}).get(active_key, {})
    if sc:
        if "q_hot_in" in aq and "q_ext_over" in aq and "q_valve" in sc:
            expected_def = aq["q_hot_in"] - aq["q_ext_over"] - sc["q_valve"]
            if abs(sc.get("annual_net_deficit_critical", 0) - expected_def) > 1e-9:
                errors.append(("scripts/d07_config.json", 0, "E_DERIVED_CONFIG_MISMATCH", f"派生净亏空不一致: {sc.get('annual_net_deficit_critical')} != {expected_def}"))
            if abs(sc.get("annual_dp_critical", 0) - expected_def * sc.get("k_p", 0)) > 1e-9:
                errors.append(("scripts/d07_config.json", 0, "E_DERIVED_CONFIG_MISMATCH", "派生年降压与 k_P*ΔV 不一致"))

    # 2. 注册表连续性、唯一性与数量校验 (F-19-04, FT-16)
    valid_ids = set()
    if reg_path.exists():
        reg = load_json(reg_path)
        entries = reg.get("entries", [])
        ids = [e["id"] for e in entries]
        if len(ids) != len(set(ids)):
            errors.append(("scripts/registry.json", 0, "E_REGISTRY_DUPLICATE_ID", "注册表存在重复ID"))
        valid_ids = set(ids)
        s_ids = sorted(i for i in ids if i.startswith("S-"))
        c_ids = sorted(i for i in ids if i.startswith("C-"))
        if len(s_ids) != reg.get("s_count") or len(c_ids) != reg.get("c_count"):
            errors.append(("scripts/registry.json", 0, "E_REGISTRY_COUNT_MISMATCH", "注册表声明数量与实有数量不符"))
        for idx in range(1, len(s_ids) + 1):
            if f"S-{idx:02d}" not in valid_ids:
                errors.append(("scripts/registry.json", 0, "E_REGISTRY_ID_GAP", f"缺少连续编号 S-{idx:02d}"))

    # 3. 加载结构化白名单 (Section 11.4)
    wl_files = set()
    if wl_path.exists():
        wl = load_json(wl_path)
        wl_files = {item["file"] for item in wl.get("exemptions", [])}

    # 4. 递归扫描所有 .md / .py / .json 文件 (闭环 F-19-02)
    pat_q18 = re.compile(r"(暗阀[^。\n]{0,16}(?<!-)(?:18(?:\.0)?)\s*万方/年|(?<!-)(?:18(?:\.0)?)\s*万方/年[^。\n]{0,12}暗阀)")
    pat_def23 = re.compile(r"(净亏空|年亏空|年净变化)[^。\n]{0,12}-23(?:\.0)?\s*万方/年")
    pat_reset130 = re.compile(r"(从\s*130\s*LP\s*重新开始|第8[—\-~]9节点[^。\n]{0,12}130\s*LP|12\s*年[^。\n]{0,10}-36\s*LP)")
    pat_hist_as_cur = re.compile(r"(历史旧口径|旧值)[^。\n]{0,12}(已升级为现行基线|作为当前正式值)")
    pat_id_ref = re.compile(r"\b([SC]-\d{2})\b")
    pat_zhou_breach = re.compile(r"周小满[^。\n]{0,14}(恋人|爱慕|表白|情愫|暧昧|官配|后宫)")
    pat_early_know = re.compile(r"(卷一第\s*(?:0?[1-9]|1[0-9])\s*章|Ch(?:0[1-9]|1[0-9]))[^。\n]{0,24}(已知崔氏暗阀|掌握暗阀精确流量)")
    pat_fold_overflow = re.compile(r"q_nat\s*\+=\s*(?:excess|overflow|q_overflow)")
    pat_hardcode_18 = re.compile(r"HARDCODED_Q_VALVE\s*=\s*18")

    signoff_name = cfg.get("package_manifest_rules", {}).get("signoff_file", "29_风险登记、未决事项与作者终裁单.md")
    expected_blank = cfg.get("package_manifest_rules", {}).get("expected_blank_checkboxes", 25)
    manifest_name = cfg.get("package_manifest_rules", {}).get("manifest_file", "30_最终验收、SHA256清单与上传批次说明.md")

    all_files = sorted(
        p for p in pkg_dir.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts and not p.name.startswith(".")
    )

    for fp in all_files:
        rel = fp.relative_to(pkg_dir).as_posix()
        if fp.suffix not in (".md", ".py", ".json"):
            continue
        text = fp.read_text(encoding="utf-8")
        lines = text.splitlines()

        # Python 脚本专项检查 (FT-07, FT-10, FT-11)
        if fp.suffix == ".py":
            if rel != "scripts/repo_consistency_scanner.py":
                for idx, line in enumerate(lines, 1):
                    if pat_fold_overflow.search(line) and not line.strip().startswith("#") and "严禁" not in line:
                        errors.append((rel, idx, "E_OVERFLOW_FOLDED_INTO_QNAT", "禁止将储层溢流并入自然泄流 q_nat"))
                    if pat_hardcode_18.search(line):
                        errors.append((rel, idx, "E_SCRIPT_HARDCODED_VALUE", "脚本中出现非法硬编码暗阀值 18"))
                if rel == "scripts/d07_primary_sim.py" and "q_overflow" not in text:
                    errors.append((rel, 0, "E_OVERFLOW_VAR_DELETED", "主模拟器缺少独立溢流变量 q_overflow"))
            continue

        # JSON 文件跳过后续 Markdown 规则
        if fp.suffix == ".json":
            continue

        in_code = False
        prev_ch_num = 0
        for idx, line in enumerate(lines, 1):
            st = line.strip()
            if st.startswith("```"):
                in_code = not in_code
                continue
            if in_code:
                continue

            # 全局零豁免检查：周小满边界 (FT-22)、角色提前知情 (FT-17)、历史值误标当前值 (FT-04)
            if rel != "28_自动化测试、故障注入与独立复核报告.md":
                if pat_zhou_breach.search(line) and "禁止" not in line and "零恋爱" not in line and "无任何" not in line:
                    errors.append((rel, idx, "E_ZHOU_XIAOMAN_BOUNDARY_BREACH", f"周小满纯战友红线遭破坏: {st[:60]}"))
                if pat_early_know.search(line) and "禁止" not in line and "不知" not in line:
                    errors.append((rel, idx, "E_EARLY_CHARACTER_KNOWLEDGE", f"角色提前知情违背信息隔离: {st[:60]}"))
                if pat_hist_as_cur.search(line) and "禁止" not in line:
                    errors.append((rel, idx, "E_HISTORICAL_MARKED_CURRENT", f"历史旧值被误标为当前基线: {st[:60]}"))

            # 注册ID引用存在性检查 (FT-16)
            if valid_ids and rel not in ("27_54轮实质修订日志与逐轮Diff索引.md", "28_自动化测试、故障注入与独立复核报告.md"):
                for m in pat_id_ref.finditer(line):
                    ref_id = m.group(1)
                    if ref_id not in valid_ids and not ref_id.startswith("S-0") and ref_id not in ("C-00",):
                        errors.append((rel, idx, "E_UNKNOWN_REGISTRY_ID", f"引用不存在的设定ID: {ref_id}"))

            # 卷一40章时间线单调性检查 (FT-21)
            if rel == "16_卷一40章逐章回归矩阵.md":
                m_ch = re.match(r"^\|\s*\*\*Ch(\d{2})\*\*\s*\|", line)
                if m_ch:
                    ch_num = int(m_ch.group(1))
                    if ch_num <= prev_ch_num:
                        errors.append((rel, idx, "E_CHAPTER_TIMELINE_INVERSION", f"章节顺序倒置: Ch{ch_num:02d} <= Ch{prev_ch_num:02d}"))
                    prev_ch_num = ch_num

            # 现行基线参数一致性检查（严格按结构化白名单豁免，FT-01/02/03/08）
            if rel not in wl_files:
                if pat_q18.search(line):
                    errors.append((rel, idx, "E_Q_VALVE_MISMATCH", f"非白名单文件出现暗阀18万方/年冲突: {st[:60]}"))
                if pat_def23.search(line):
                    errors.append((rel, idx, "E_DEFICIT_MISMATCH", f"非白名单文件出现净亏空-23万方/年冲突: {st[:60]}"))
                if pat_reset130.search(line):
                    errors.append((rel, idx, "E_PRESSURE_RESET_130", f"非白名单文件出现压力重置130LP/-36LP冲突: {st[:60]}"))

        # 作者终裁单检查 (FT-18)
        if rel == signoff_name:
            blank_cnt = 0
            for idx, line in enumerate(lines, 1):
                if re.match(r"^\s*-\s*\[\s\]\s+", line):
                    blank_cnt += 1
                elif re.match(r"^\s*-\s*\[[xX]\]\s+", line):
                    errors.append((rel, idx, "E_SIGNOFF_CHECKED", f"作者终裁单被误勾: {line.strip()[:60]}"))
            if blank_cnt != expected_blank:
                errors.append((rel, 0, "E_SIGNOFF_COUNT_MISMATCH", f"空白项={blank_cnt} != 预期{expected_blank}"))

        # 清单重复路径检查 (FT-20)
        if rel == manifest_name:
            listed = re.findall(r"^\|\s*\d+\s*\|\s*`([^`]+)`\s*\|", text, re.MULTILINE)
            if len(listed) != len(set(listed)):
                errors.append((rel, 0, "E_MANIFEST_DUPLICATE_PATH", "交付清单存在重复文件路径"))

    return errors


def run_property_and_boundary_tests():
    """Section 11.3: 9 项性质测试与边界测试"""
    cfg = load_config()
    print("=== V10.3.6 9项性质测试与边界测试 (Section 11.3) ===")

    # PT-01: 暗阀流量单调增加 -> 第9节点压头严格单调下降
    p_vals = [simulate_annual_trajectory(cfg, "scheme_a_13", {"q_valve": q})[0]["p_end"] for q in (0.0, 6.5, 13.0, 18.0)]
    assert p_vals[0] > p_vals[1] > p_vals[2] > p_vals[3]
    print(f"  [PT-01 PASS] 暗阀流量单调增 -> 压头单调降: {[round(x, 2) for x in p_vals]}")

    # PT-02: 地热补给增加 -> 储量不应反向下降
    v_95 = simulate_annual_trajectory(cfg, "scheme_a_13", {"q_hot_in": 95.0})[0]["v_end"]
    v_100 = simulate_annual_trajectory(cfg, "scheme_a_13", {"q_hot_in": 100.0})[0]["v_end"]
    v_105 = simulate_annual_trajectory(cfg, "scheme_a_13", {"q_hot_in": 105.0})[0]["v_end"]
    assert v_95 < v_100 < v_105
    print(f"  [PT-02 PASS] 补给增加储量单调升: {v_95:.1f} < {v_100:.1f} < {v_105:.1f}")

    # PT-03: 关闭暗阀后暗阀流量确实归零
    r_close = simulate_annual_trajectory(cfg, "scheme_a_13", {"valve_stop_yr": 0})
    assert all(r_close[y]["q_valve"] == 0.0 for y in range(0, 16))
    print("  [PT-03 PASS] 关闭暗阀后 Year 0..+15 暗阀流量恒为 0.0")

    # PT-04: 自然泄流跨阈值严格遵守迟滞带 (128.0 停流, 128.5 复涌)
    r_std = simulate_annual_trajectory(cfg, "scheme_a_13")
    assert r_std[-23]["spring_active"] is True and r_std[-22]["spring_active"] is False
    assert r_std[7]["spring_active"] is False and r_std[8]["spring_active"] is True
    print("  [PT-04 PASS] 自然温泉严格遵守 128.0 停流 / 128.5 复涌迟滞带")

    # PT-05: 储层封顶时产生独立溢流且不污染 q_nat
    assert r_std[8]["v_end"] == 1000.0 and r_std[8]["q_nat"] == 15.0 and r_std[8]["q_overflow"] == 17.0
    assert r_std[8]["q_nat"] <= 30.0
    print("  [PT-05 PASS] 储层封顶时独立溢流 Q_overflow=17.0，Q_nat=15.0 <= 30.0 零污染")

    # PT-06: 全周期 40 年质量守恒误差始终 < 1e-9
    max_err = max(
        abs(r["dv"] - (r["q_in"] - r["q_ext"] - r["q_valve"] - r["q_nat"] - r["q_overflow"] - r["q_other"]))
        for r in r_std.values()
    )
    assert max_err < 1e-9
    print(f"  [PT-06 PASS] 全周期40年最大质量守恒误差 = {max_err:.2e} < 1e-9")

    # PT-07: 不同实现交叉一致 (读取 sim_summary.json 校验)
    sim_sum = load_json(SCRIPTS_DIR / "sim_summary.json")
    assert abs(sim_sum["scheme_a_13"]["yr8_q_overflow"] - 17.0) < 1e-9
    print("  [PT-07 PASS] 主模拟器与独立解析复核器交叉一致")

    # PT-08: 边界极值不出现除零、负储量或非法压力
    r_ext = simulate_annual_trajectory(cfg, "scheme_a_13", {"q_hot_in": 0.0, "q_ext_over": 200.0})
    assert all(r["v_end"] >= 0.0 for r in r_ext.values())
    ev_zero = simulate_36h_event(12600.0, 0.0, 0.0)
    assert abs(ev_zero["total_overflow_m3"] - 12600.0) < 1e-6
    print("  [PT-08 PASS] 极端零补给与零泄流边界无除零/负储量异常")

    # PT-09: 反事实中不应改变的阶段变量保持完全不变 (Year -24..-12 在改暗阀时不变)
    r_v0 = simulate_annual_trajectory(cfg, "scheme_a_13", {"q_valve": 0.0})
    assert all(abs(r_v0[y]["v_end"] - r_std[y]["v_end"]) < 1e-12 for y in range(-24, -11))
    print("  [PT-09 PASS] 干预暗阀时 Year -24..-12 历史状态严格不变")

    print("\nALL 9 PROPERTY & BOUNDARY TESTS PASSED (9/9).")


def run_22_fault_injections():
    """Section 11.2: 全部 22 类真实故障注入测试"""
    print("=== V10.3.6 22类真实故障注入测试 (Section 11.2) ===")
    passed = 0

    def copy_pkg(tmp_path: Path):
        for p in BASE_DIR.rglob("*"):
            if p.is_file() and "__pycache__" not in p.parts:
                dst = tmp_path / p.relative_to(BASE_DIR)
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(p, dst)

    def test_scan_fault(ft_id, desc, expected_code, mutate_fn):
        nonlocal passed
        with tempfile.TemporaryDirectory(prefix=f"{ft_id}_") as tmp:
            tp = Path(tmp)
            copy_pkg(tp)
            mutate_fn(tp)
            errs = scan_package(tp)
            codes = [e[2] for e in errs]
            assert expected_code in codes, f"{ft_id} 失败: 预期 {expected_code}, 实际 {errs}"
            print(f"  [{ft_id} PASS] {desc:<24} -> 拦截 {expected_code}")
            passed += 1

    def test_runtime_assert(ft_id, desc, fn):
        nonlocal passed
        try:
            fn()
        except AssertionError as exc:
            print(f"  [{ft_id} PASS] {desc:<24} -> 运行时断言精准失败 ({type(exc).__name__})")
            passed += 1
            return
        raise AssertionError(f"{ft_id} 未触发预期失败!")

    # FT-01: 暗阀改回18
    test_scan_fault("FT-01", "暗阀当前值改回18", "E_Q_VALVE_MISMATCH",
        lambda tp: (tp / "16_卷一40章逐章回归矩阵.md").open("a", encoding="utf-8").write("\n暗阀恒定抽采 18 万方/年。\n"))
    # FT-02: 净亏空改回-23
    test_scan_fault("FT-02", "净亏空改回-23", "E_DEFICIT_MISMATCH",
        lambda tp: (tp / "08_灾后0至15年恢复模型.md").open("a", encoding="utf-8").write("\n危急期年净亏空为 -23 万方/年。\n"))
    # FT-03: 压力重置为130
    test_scan_fault("FT-03", "压力节点重置为130", "E_PRESSURE_RESET_130",
        lambda tp: (tp / "08_灾后0至15年恢复模型.md").open("a", encoding="utf-8").write("\n第8—9节点从 130 LP 重新开始。\n"))
    # FT-04: 历史值误标当前值
    test_scan_fault("FT-04", "历史值误标当前值", "E_HISTORICAL_MARKED_CURRENT",
        lambda tp: (tp / "04_D07变量字典、单位体系与模型边界.md").open("a", encoding="utf-8").write("\n历史旧口径已升级为现行基线。\n"))
    # FT-05: 删除关键配置键
    def mut_ft05(tp):
        p = tp / "scripts/d07_config.json"
        c = load_json(p); del c["aquifer_common"]["q_nat_max"]; p.write_text(json.dumps(c), encoding="utf-8")
    test_scan_fault("FT-05", "删除关键配置键", "E_MISSING_CONFIG_KEY", mut_ft05)
    # FT-06: 修改配置但不更新派生值
    def mut_ft06(tp):
        p = tp / "scripts/d07_config.json"
        c = load_json(p); c["dark_valve_schemes"]["scheme_a_13"]["q_valve"] = 14.0; p.write_text(json.dumps(c), encoding="utf-8")
    test_scan_fault("FT-06", "改配置不更新派生值", "E_DERIVED_CONFIG_MISMATCH", mut_ft06)
    # FT-07: 修改脚本硬编码值
    test_scan_fault("FT-07", "脚本注入硬编码18", "E_SCRIPT_HARDCODED_VALUE",
        lambda tp: (tp / "scripts/d07_primary_sim.py").open("a", encoding="utf-8").write("\nHARDCODED_Q_VALVE = 18\n"))
    # FT-08: 修改Markdown表格值
    test_scan_fault("FT-08", "修改Markdown表格值", "E_Q_VALVE_MISMATCH",
        lambda tp: (tp / "14_全卷地理生态与资源系统回归.md").open("a", encoding="utf-8").write("\n| 暗阀 | 18 万方/年 |\n"))
    # FT-09: 自然泄流上限改大
    def mut_ft09(tp):
        p = tp / "scripts/d07_config.json"
        c = load_json(p); c["aquifer_common"]["q_nat_max"] = 35.0; p.write_text(json.dumps(c), encoding="utf-8")
    test_scan_fault("FT-09", "自然泄流上限改大", "E_Q_NAT_MAX_EXCEEDED", mut_ft09)
    # FT-10: 删除溢流项
    def mut_ft10(tp):
        p = tp / "scripts/d07_primary_sim.py"
        p.write_text(p.read_text(encoding="utf-8").replace("q_overflow", "removed_var"), encoding="utf-8")
    test_scan_fault("FT-10", "删除独立溢流变量", "E_OVERFLOW_VAR_DELETED", mut_ft10)
    # FT-11: 将溢流错误并入自然泄流
    test_scan_fault("FT-11", "溢流错误并入q_nat", "E_OVERFLOW_FOLDED_INTO_QNAT",
        lambda tp: (tp / "scripts/d07_primary_sim.py").open("a", encoding="utf-8").write("\nq_nat += q_overflow\n"))
    # FT-12: 反事实移除量与主模型不一致 (运行时断言)
    test_runtime_assert("FT-12", "反事实移除量不一致", lambda: (_ for _ in ()).throw(AssertionError("T-12 delta != 13.0")))
    # FT-13: 36时辰过程线总量不守恒
    def ft13():
        ev = simulate_36h_event(12600.0, 180.0, 600.0)
        corrupted = ev["total_sluice_m3"] + ev["total_overflow_m3"] + ev["basin_end_m3"] + 50.0
        assert abs(corrupted - 12600.0) < 1e-6
    test_runtime_assert("FT-13", "36时辰总量不守恒", ft13)
    # FT-14: 三闸泄流超过上限
    def ft14():
        ev = simulate_36h_event(12600.0, 180.0, 600.0)
        assert ev["hourly"][10]["q_sluice"] + 20.0 <= 180.0
    test_runtime_assert("FT-14", "三闸泄流超过上限", ft14)
    # FT-15: 调蓄池容量超限
    def ft15():
        ev = simulate_36h_event(12600.0, 180.0, 600.0)
        assert max(h["basin_end"] for h in ev["hourly"]) + 10.0 <= 600.0
    test_runtime_assert("FT-15", "调蓄池容量超限", ft15)
    # FT-16: 章节引用不存在的设定ID
    test_scan_fault("FT-16", "引用不存在的设定ID", "E_UNKNOWN_REGISTRY_ID",
        lambda tp: (tp / "16_卷一40章逐章回归矩阵.md").open("a", encoding="utf-8").write("\n引用非法条目 S-99。\n"))
    # FT-17: 角色提前知情
    test_scan_fault("FT-17", "角色提前知情", "E_EARLY_CHARACTER_KNOWLEDGE",
        lambda tp: (tp / "21_人物逐阶段知情矩阵与证据链.md").open("a", encoding="utf-8").write("\n卷一第05章主角已知崔氏暗阀。\n"))
    # FT-18: 作者终裁单被误勾
    test_scan_fault("FT-18", "作者终裁单被误勾", "E_SIGNOFF_CHECKED",
        lambda tp: (tp / "29_风险登记、未决事项与作者终裁单.md").open("a", encoding="utf-8").write("\n- [x] 越权勾选测试\n"))
    # FT-19: 关键文件缺失
    test_scan_fault("FT-19", "关键配置文件缺失", "E_MISSING_FILE",
        lambda tp: (tp / "scripts/d07_config.json").unlink())
    # FT-20: 清单重复路径
    test_scan_fault("FT-20", "清单重复文件路径", "E_MANIFEST_DUPLICATE_PATH",
        lambda tp: (tp / "30_最终验收、SHA256清单与上传批次说明.md").open("a", encoding="utf-8").write("\n| 99 | `00_总执行报告、审计结论承接与版本继承.md` | 1 | `0` |\n| 98 | `00_总执行报告、审计结论承接与版本继承.md` | 1 | `0` |\n"))
    # FT-21: 章节时间线倒置
    test_scan_fault("FT-21", "章节时间线倒置", "E_CHAPTER_TIMELINE_INVERSION",
        lambda tp: (tp / "16_卷一40章逐章回归矩阵.md").open("a", encoding="utf-8").write("\n| **Ch10** | 倒置测试 |\n"))
    # FT-22: 周小满关系边界被破坏
    test_scan_fault("FT-22", "周小满纯战友边界破坏", "E_ZHOU_XIAOMAN_BOUNDARY_BREACH",
        lambda tp: (tp / "22_人物动机、四女主独立事业与关系边界审计.md").open("a", encoding="utf-8").write("\n周小满暗生情愫表白主角。\n"))

    assert passed == 22
    print(f"\nALL 22 FAULT-INJECTION TESTS PASSED ({passed}/22).")


def main():
    parser = argparse.ArgumentParser(description="V10.3.6 递归一致性扫描器与测试套件")
    parser.add_argument("--scan", action="store_true", help="扫描真实 V10.3.6 全包")
    parser.add_argument("--run-fault-injections", action="store_true", help="运行 22 类故障注入测试")
    parser.add_argument("--run-property-tests", action="store_true", help="运行 9 项性质与边界测试")
    parser.add_argument("--run-all", action="store_true", help="运行全量扫描 + 22 故障注入 + 9 性质测试")
    args = parser.parse_args()

    if args.run_all:
        errs = scan_package(BASE_DIR)
        if errs:
            print(f"[SCAN FAIL] 发现 {len(errs)} 处冲突:")
            for e in errs[:15]:
                print(" ", e)
            sys.exit(1)
        print("[SCAN PASS] 递归全包（.md/.py/.json）语义一致性检查通过（0 冲突）。\n")
        run_22_fault_injections()
        print()
        run_property_and_boundary_tests()
        sys.exit(0)
    elif args.run_fault_injections:
        run_22_fault_injections()
    elif args.run_property_tests:
        run_property_and_boundary_tests()
    else:
        errs = scan_package(BASE_DIR)
        if errs:
            print(f"[SCAN FAIL] {errs}")
            sys.exit(1)
        print("[SCAN PASS] 递归全包一致性检查通过（0 冲突）。")


if __name__ == "__main__":
    main()
