#!/usr/bin/env python3
"""
V10.3.6 D-07 主模拟器 (d07_primary_sim.py)
严格修复 F-19-01 与 F-19-03：
1. 严格拆分 Q_nat (自然温泉泄流，上限 30.0 万方/年) 与 Q_overflow (储层满容封顶后的独立溢流/深层暗河分流)，
   严禁使用 q_nat += excess 混账！灾后第 8 年严格输出 Q_nat=15.0, Q_overflow=17.0, ΔV=+8.0, V_end=1000.0。
2. 模拟周期覆盖 Year -24 至 Year +15（灾后 0—15 年完整恢复曲线）。
3. 增加季节/月度离散敏感性模块 [研究假设｜敏感性研究，非正史]。
4. 建立年度压头 -> 36 时辰主潮涌量的显式因果耦合接口与 A—G 七级灾害判定。
"""

import json
from pathlib import Path

CONFIG_PATH = Path(__file__).resolve().parent / "d07_config.json"


def load_config():
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def compute_36h_inflow_from_annual(p_hot: float, cfg: dict) -> dict:
    """年度压头 -> 36 时辰主潮涌量显式因果接口 (F-19-03)"""
    ci = cfg["causal_interface_annual_to_36h"]
    base = ci["base_astronomical_tide_m3"]
    thresh = ci["pressure_amplification_threshold_lp"]
    coeff = ci["cold_surge_coeff_m3_per_lp"]
    neg_dp = max(0.0, thresh - p_hot)
    cold_surge = neg_dp * coeff
    total = base + cold_surge
    return {
        "p_hot": p_hot,
        "neg_dp": neg_dp,
        "base_tide_m3": base,
        "cold_surge_m3": cold_surge,
        "total_inflow_m3": total,
        "cold_backflow_triggered": neg_dp > 0.0,
    }


def simulate_annual_trajectory(cfg: dict, scheme_key: str, overrides: dict | None = None):
    """
    逐年状态递推模拟器 (Year -24 到 Year +15)。
    明确输出独立变量: q_in, q_ext, q_valve, q_nat, q_overflow, q_other, dv, v_start, v_end, p_end, spring_active.
    """
    aq = dict(cfg["aquifer_common"])
    sc = dict(cfg["dark_valve_schemes"][scheme_key])
    ov = overrides or {}

    q_in_base = ov.get("q_hot_in", aq["q_hot_in"])
    v_eq = aq["v_buf_eq"]
    v_max = ov.get("v_buf_max", aq["v_buf_max"])
    p_eq = aq["p_eq"]
    p_stop = ov.get("p_sill_stop", aq["p_sill_stop"])
    p_resume = ov.get("p_sill_resume", aq["p_sill_resume"])
    q_nat_max = ov.get("q_nat_max", aq["q_nat_max"])
    k_p = ov.get("k_p", sc["k_p"])
    q_valve_nom = ov.get("q_valve", sc["q_valve"])
    q_ext_over = ov.get("q_ext_over", aq["q_ext_over"])
    q_ext_rec = ov.get("q_ext_recovery", aq["q_ext_recovery"])
    q_other = ov.get("q_other", aq["q_other_baseline"])

    valve_start_yr = ov.get("valve_start_yr", -11)
    valve_stop_yr = ov.get("valve_stop_yr", 1)  # Year +1 起拆除
    over_stop_yr = ov.get("over_stop_yr", 1)    # Year +1 起转入限采
    rec_lift_yr = ov.get("rec_lift_yr", 999)    # 若提前解除限采

    v = v_eq
    p = p_eq
    spring_active = True
    records = {}

    for yr in range(-24, aq["post_disaster_years"] + 1):
        v_start = v
        p_start = p

        # 确定当年宗门抽采
        if yr == -24:
            q_ext = aq["q_ext_normal"]
        elif yr == -23:
            q_ext = aq["q_ext_warn_y1"]
        elif yr < over_stop_yr:
            q_ext = q_ext_over
        elif yr >= rec_lift_yr:
            q_ext = q_ext_over
        else:
            q_ext = q_ext_rec

        # 确定当年暗阀抽采
        q_valve = q_valve_nom if (valve_start_yr <= yr < valve_stop_yr) else 0.0

        # 自然温泉迟滞门槛判定 (基于年初压头 p_start)
        if spring_active and p_start <= p_stop:
            spring_active = False
        elif (not spring_active) and p_start >= p_resume:
            spring_active = True

        if spring_active and p_start > p_stop:
            q_nat = min(q_nat_max, q_nat_max * (p_start - p_stop) / (p_eq - p_stop))
        else:
            q_nat = 0.0

        # 严格限制 q_nat <= q_nat_max
        assert 0.0 <= q_nat <= q_nat_max + 1e-12, f"自然泄流越界: {q_nat}"

        q_in = q_in_base
        v_raw = v_start + q_in - (q_ext + q_valve + q_nat + q_other)

        # F-19-01 根因修复：储层封顶溢流单独记账为 q_overflow，严禁并入 q_nat！
        if v_raw > v_max:
            q_overflow = v_raw - v_max
            v_end = v_max
        elif v_raw < 0.0:
            q_overflow = 0.0
            v_end = 0.0
        else:
            q_overflow = 0.0
            v_end = v_raw

        dv = v_end - v_start
        # 逐年质量守恒严格断言 (非空仓边界下)
        if v_raw >= 0.0:
            balance = q_in - (q_ext + q_valve + q_nat + q_overflow + q_other)
            assert abs(dv - balance) < 1e-9, f"Year {yr} 质量守恒失败: dv={dv} vs balance={balance}"

        p_end = p_eq - k_p * (v_eq - v_end)
        in_linear_range = aq["linear_valid_v_range"][0] <= v_end <= aq["linear_valid_v_range"][1]

        records[yr] = {
            "yr": yr,
            "q_in": q_in,
            "q_ext": q_ext,
            "q_valve": q_valve,
            "q_nat": q_nat,
            "q_overflow": q_overflow,
            "q_other": q_other,
            "v_start": v_start,
            "v_end": v_end,
            "dv": dv,
            "p_start": p_start,
            "p_end": p_end,
            "dp": p_end - aq["p_cold"],
            "spring_active": spring_active,
            "in_linear_range": in_linear_range,
        }
        v, p = v_end, p_end

    return records


def simulate_monthly_sensitivity(cfg: dict, scheme_key: str, target_yr: int = -2):
    """月度离散敏感性模型 [研究假设｜敏感性研究，非正史]：追踪目标年 12 个月状态"""
    annual = simulate_annual_trajectory(cfg, scheme_key)
    prev = annual[target_yr - 1]
    aq = cfg["aquifer_common"]
    sc = cfg["dark_valve_schemes"][scheme_key]
    sw = cfg["seasonal_sensitivity_weights"]

    assert abs(sum(sw["q_in_monthly_weights"]) - 12.0) < 1e-9
    assert abs(sum(sw["q_ext_monthly_weights"]) - 12.0) < 1e-9

    v = prev["v_end"]
    months = []
    for m in range(12):
        q_in_m = (aq["q_hot_in"] / 12.0) * sw["q_in_monthly_weights"][m]
        q_ext_m = (aq["q_ext_over"] / 12.0) * sw["q_ext_monthly_weights"][m]
        q_val_m = (sc["q_valve"] / 12.0) * sw["q_valve_monthly_weights"][m]
        v_end = v + q_in_m - q_ext_m - q_val_m
        p_end = aq["p_eq"] - sc["k_p"] * (aq["v_buf_eq"] - v_end)
        months.append({
            "month": m + 1,
            "q_in": q_in_m,
            "q_ext": q_ext_m,
            "q_valve": q_val_m,
            "v_end": v_end,
            "p_end": p_end,
        })
        v = v_end

    # 年末月度累计必须精确回归年度模型年末容积
    assert abs(months[-1]["v_end"] - annual[target_yr]["v_end"]) < 1e-9
    return months


def build_36h_hydrograph(total_inflow_m3: float, duration: int = 36, peak_shift: int = 0):
    """
    构造 36 时辰单峰对称梯形/三角形分段过程线，严格按比例归一化至 total_inflow_m3。
    基准 12,600 方时均值 = 350 方/时辰，峰值 = 540 方/时辰。
    """
    raw = []
    peak_center = (duration - 1) / 2.0 + peak_shift
    for t in range(duration):
        dist = abs(t - peak_center)
        w = max(0.45, 1.0 - 0.55 * (dist / (duration / 2.0)))
        raw.append(w)
    s = sum(raw)
    flow = [total_inflow_m3 * (w / s) for w in raw]
    assert abs(sum(flow) - total_inflow_m3) < 1e-9
    return flow


def simulate_36h_event(
    total_inflow_m3: float,
    sluice_cap: float,
    basin_max: float,
    basin_init: float = 0.0,
    settling_ratio: float = 0.15,
    duration: int = 36,
    peak_shift: int = 0,
):
    """36 时辰逐时辰瞬态调蓄守恒模拟"""
    inflows = build_36h_hydrograph(total_inflow_m3, duration=duration, peak_shift=peak_shift)
    basin = basin_init
    tot_sluice = 0.0
    tot_overflow = 0.0
    hourly = []

    for h_idx, q_in in enumerate(inflows, start=1):
        avail = basin + q_in
        q_sluice = min(avail, sluice_cap)
        rem = avail - q_sluice
        if rem > basin_max:
            q_ov = rem - basin_max
            basin_next = basin_max
        else:
            q_ov = 0.0
            basin_next = rem

        # 逐时辰守恒与上限断言
        assert q_sluice <= sluice_cap + 1e-9
        assert basin_next <= basin_max + 1e-9
        assert abs((basin_next - basin) - (q_in - q_sluice - q_ov)) < 1e-9

        tot_sluice += q_sluice
        tot_overflow += q_ov
        hourly.append({
            "shichen": h_idx,
            "q_in": q_in,
            "q_sluice": q_sluice,
            "basin_end": basin_next,
            "q_overflow": q_ov,
        })
        basin = basin_next

    assert abs((basin_init + total_inflow_m3) - (tot_sluice + tot_overflow + basin)) < 1e-6
    valley_settle = tot_overflow * settling_ratio
    sea_out = tot_overflow * (1.0 - settling_ratio)
    return {
        "total_inflow_m3": total_inflow_m3,
        "peak_inflow_m3_per_h": max(inflows),
        "total_sluice_m3": tot_sluice,
        "basin_end_m3": basin,
        "total_overflow_m3": tot_overflow,
        "valley_settling_m3": valley_settle,
        "sea_outflow_m3": sea_out,
        "sluice_overloaded": tot_overflow > 0.0,
        "hourly": hourly,
    }


def grade_disaster_a_to_g(yr0_rec: dict, tide_coupling: dict, ev_36h: dict) -> dict:
    """Section 5.3 七维灾害判定 A—G（不再用单一 P>100 粗暴判定）"""
    a_backflow = yr0_rec["p_end"] < 100.0
    b_spring_dry = not yr0_rec["spring_active"]
    c_tide_triggered = ev_36h["total_inflow_m3"] > 0.0  # 外部天文潮汐总存在，但规模随负压耦合放大
    d_sluice_overload = ev_36h["sluice_overloaded"]
    e_severe_settling = ev_36h["valley_settling_m3"] >= 300.0
    f_thermal_damage = a_backflow and e_severe_settling
    g_major_disaster = a_backflow and d_sluice_overload and e_severe_settling
    return {
        "A_年度负压倒灌": a_backflow,
        "B_北坡温泉断流": b_spring_dry,
        "C_36时辰主潮涌入": c_tide_triggered,
        "D_三闸超载溢流": d_sluice_overload,
        "E_断河谷严重沉降": e_severe_settling,
        "F_核心盆地长期热损": f_thermal_damage,
        "G_剧情级大灾": g_major_disaster,
    }


def main():
    cfg = load_config()
    print("=== V10.3.6 D-07 主模拟器 (独立自然泄流 + 独立储层溢流 + 0~15年恢复 + 36时辰因果接口) ===")
    for key, sc in cfg["dark_valve_schemes"].items():
        rec = simulate_annual_trajectory(cfg, key)
        assert abs(rec[-12]["v_end"] - sc["expected_node8_v"]) < 1e-6
        assert abs(rec[-12]["p_end"] - sc["expected_node8_p"]) < 1e-6
        assert abs(rec[-2]["v_end"] - sc["expected_vol1_v"]) < 1e-6
        assert abs(rec[-2]["p_end"] - sc["expected_vol1_p"]) < 1e-6
        assert abs(rec[0]["v_end"] - sc["expected_node9_v"]) < 1e-6
        assert abs(rec[0]["p_end"] - sc["expected_node9_p"]) < 1e-6
        assert abs(rec[8]["q_nat"] - sc["expected_yr8_q_nat"]) < 1e-6
        assert abs(rec[8]["q_overflow"] - sc["expected_yr8_q_overflow"]) < 1e-6
        assert abs(rec[8]["v_end"] - sc["expected_yr8_v_end"]) < 1e-6

        ci = compute_36h_inflow_from_annual(rec[0]["p_end"], cfg)
        hy = cfg["hydrograph_36_shichen"]
        ev_s2 = simulate_36h_event(ci["total_inflow_m3"], hy["degraded_sluice_cap"], hy["degraded_basin_max"])
        grades = grade_disaster_a_to_g(rec[0], ci, ev_s2)

        print(
            f"[{key:<12}] Node8={rec[-12]['p_end']:.3f}LP | Vol1={rec[-2]['p_end']:.3f}LP | "
            f"Node9={rec[0]['p_end']:.3f}LP (36h涌量={ci['total_inflow_m3']:.1f}方, S2溢={ev_s2['total_overflow_m3']:.1f}方, 谷沉={ev_s2['valley_settling_m3']:.1f}方, G大灾={grades['G_剧情级大灾']})"
        )
        print(
            f"               Yr+8分账: Q_in={rec[8]['q_in']:.1f}, Q_ext={rec[8]['q_ext']:.1f}, "
            f"Q_nat={rec[8]['q_nat']:.1f}(<=30), Q_overflow={rec[8]['q_overflow']:.1f}, "
            f"ΔV={rec[8]['dv']:+.1f}, V_end={rec[8]['v_end']:.1f} | Yr+15: V={rec[15]['v_end']:.1f}, Q_nat={rec[15]['q_nat']:.1f}, Q_ov={rec[15]['q_overflow']:.1f}"
        )

    # 校验月度敏感性模块与年度一致性
    m_a = simulate_monthly_sensitivity(cfg, "scheme_a_13", target_yr=-2)
    print(f"\n[月度敏感性校验 PASS] scheme_a_13 Year -2 12个月末容积={m_a[-1]['v_end']:.3f}万方, 最低月压头={min(x['p_end'] for x in m_a):.3f}LP")

    # 校验 S1 完好态与 S2 退化态基准
    hy = cfg["hydrograph_36_shichen"]
    s1 = simulate_36h_event(12600.0, hy["design_sluice_cap"], hy["design_basin_max"])
    s2 = simulate_36h_event(12600.0, hy["degraded_sluice_cap"], hy["degraded_basin_max"])
    assert s1["total_overflow_m3"] == 0.0
    print(f"[36时辰基准校验 PASS] S1完好溢流={s1['total_overflow_m3']:.1f}方 | S2战损: 峰={s2['peak_inflow_m3_per_h']:.2f}方/时辰, 泄={s2['total_sluice_m3']:.2f}, 蓄={s2['basin_end_m3']:.2f}, 溢={s2['total_overflow_m3']:.2f} (谷={s2['valley_settling_m3']:.2f}, 海={s2['sea_outflow_m3']:.2f})")

    summary = {}
    for key in cfg["dark_valve_schemes"]:
        r = simulate_annual_trajectory(cfg, key)
        summary[key] = {
            "node8_v": r[-12]["v_end"], "node8_p": r[-12]["p_end"],
            "vol1_v": r[-2]["v_end"], "vol1_p": r[-2]["p_end"],
            "node9_v": r[0]["v_end"], "node9_p": r[0]["p_end"],
            "yr7_v": r[7]["v_end"], "yr7_p": r[7]["p_end"],
            "yr8_q_nat": r[8]["q_nat"], "yr8_q_overflow": r[8]["q_overflow"], "yr8_v": r[8]["v_end"],
            "yr15_q_nat": r[15]["q_nat"], "yr15_q_overflow": r[15]["q_overflow"], "yr15_v": r[15]["v_end"],
        }
    (Path(__file__).resolve().parent / "sim_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("\nALL V10.3.6 PRIMARY SIMULATOR ASSERTIONS PASSED.")


if __name__ == "__main__":
    main()
