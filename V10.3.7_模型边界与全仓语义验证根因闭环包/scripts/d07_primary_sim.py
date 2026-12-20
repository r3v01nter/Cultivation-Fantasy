#!/usr/bin/env python3
"""
V10.3.7 D-07 主模拟器 (d07_primary_sim.py) — 路径 A
根因修复清单 (F-20-01 / F-20-03 / F-20-09):
1. 唯一压差定义: ΔP = P_hot - P_cold (P_cold = 100.0 LP)，负压放大项严格为 max(0.0, -ΔP) = max(0.0, 100.0 - P_hot)，严禁 abs(ΔP)。
2. 36 时辰基准过程线峰值实测为 475.38 方/时辰（修复 V10.3.6 注释中 540 方/时辰笔误）。
3. 严格拆分 Q_nat (自然温泉泄流，上限 30.0 万方/年) 与 Q_overflow (储层封顶独立溢流)。
4. 负储量边界 (v_raw < 0) 显式核算 available_storage / actual_extraction / unmet_demand / system_collapse，绝不跳过质量守恒断言。
5. 超线性区 (< 600 万方) 触发硬熔断 (model_valid = False)，阻止输出确定性主潮、谷沉与 A—G 灾害等级，仅在 extrapolation_only 中隔离探索性外推。
"""

import json
from pathlib import Path

CONFIG_PATH = Path(__file__).resolve().parent / "d07_config.json"


def load_config():
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def compute_36h_inflow_from_annual(p_hot: float, cfg: dict, in_linear_range: bool = True) -> dict:
    """年度压头 -> 36 时辰主潮涌量显式因果接口 (F-20-01 & F-20-03)"""
    ci = cfg["causal_interface_annual_to_36h"]
    base = ci["base_astronomical_tide_m3"]
    p_cold = cfg["aquifer_common"]["p_cold"]
    coeff = ci["cold_surge_coeff_m3_per_lp"]

    delta_p = p_hot - p_cold
    neg_dp = max(0.0, -delta_p)
    cold_surge = neg_dp * coeff
    total = base + cold_surge

    if not in_linear_range:
        return {
            "model_valid": False,
            "deterministic_prediction_blocked": True,
            "p_hot": p_hot,
            "delta_p": delta_p,
            "neg_dp": neg_dp,
            "base_tide_m3": base,
            "cold_surge_m3": None,
            "total_inflow_m3": None,
            "cold_backflow_triggered": None,
            "extrapolation_only": {
                "warning": "储层低于 600 万方线性有效下界，线性压头与主潮公式已熔断，以下仅为探索性外推参考，不得用于主线结论或角色决策。",
                "extrapolated_cold_surge_m3": round(cold_surge, 3),
                "extrapolated_total_inflow_m3": round(total, 3),
            },
        }

    return {
        "model_valid": True,
        "deterministic_prediction_blocked": False,
        "p_hot": p_hot,
        "delta_p": delta_p,
        "neg_dp": neg_dp,
        "base_tide_m3": base,
        "cold_surge_m3": cold_surge,
        "total_inflow_m3": total,
        "cold_backflow_triggered": neg_dp > 0.0,
        "extrapolation_only": None,
    }


def simulate_annual_trajectory(cfg: dict, scheme_key: str, overrides: dict | None = None):
    """
    逐年状态递推模拟器 (Year -24 到 Year +15)。
    包含超线性熔断标记与负储量未满足需求严格守恒核算。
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
    valve_stop_yr = ov.get("valve_stop_yr", 1)
    over_stop_yr = ov.get("over_stop_yr", 1)
    rec_lift_yr = ov.get("rec_lift_yr", 999)

    v = v_eq
    p = p_eq
    spring_active = True
    records = {}

    for yr in range(-24, aq["post_disaster_years"] + 1):
        v_start = v
        p_start = p

        if yr == -24:
            q_ext_dem = aq["q_ext_normal"]
        elif yr == -23:
            q_ext_dem = aq["q_ext_warn_y1"]
        elif yr < over_stop_yr:
            q_ext_dem = q_ext_over
        elif yr >= rec_lift_yr:
            q_ext_dem = q_ext_over
        else:
            q_ext_dem = q_ext_rec

        q_valve_dem = q_valve_nom if (valve_start_yr <= yr < valve_stop_yr) else 0.0

        if spring_active and p_start <= p_stop:
            spring_active = False
        elif (not spring_active) and p_start >= p_resume:
            spring_active = True

        if spring_active and p_start > p_stop:
            q_nat = min(q_nat_max, q_nat_max * (p_start - p_stop) / (p_eq - p_stop))
        else:
            q_nat = 0.0

        assert 0.0 <= q_nat <= q_nat_max + 1e-12, f"自然泄流越界: {q_nat}"

        q_in = q_in_base
        available_storage = v_start + q_in - q_nat
        total_demand = q_ext_dem + q_valve_dem + q_other

        if available_storage < total_demand:
            # 负储量/超额需求边界：按可用储量比例截断实际抽采，未满足部分记入 unmet_demand，绝不跳过守恒检查
            system_collapse = True
            actual_total_draw = max(0.0, available_storage)
            ratio = actual_total_draw / total_demand if total_demand > 0 else 0.0
            actual_ext = q_ext_dem * ratio
            actual_valve = q_valve_dem * ratio
            actual_other = q_other * ratio
            unmet_demand = total_demand - actual_total_draw
            q_overflow = 0.0
            v_end = 0.0
        else:
            system_collapse = False
            actual_ext = q_ext_dem
            actual_valve = q_valve_dem
            actual_other = q_other
            unmet_demand = 0.0
            v_raw = available_storage - total_demand
            if v_raw > v_max:
                q_overflow = v_raw - v_max
                v_end = v_max
            else:
                q_overflow = 0.0
                v_end = v_raw

        dv = v_end - v_start
        # 全域（含系统崩溃边界）严格质量守恒断言
        balance = q_in - (actual_ext + actual_valve + actual_other + q_nat + q_overflow)
        assert abs(dv - balance) < 1e-9, f"Year {yr} 质量守恒失败: dv={dv} vs balance={balance}"

        in_linear_range = (
            (not system_collapse)
            and (aq["linear_valid_v_range"][0] <= v_end <= aq["linear_valid_v_range"][1])
        )
        p_linear_calc = p_eq - k_p * (v_eq - v_end)
        p_end = p_linear_calc if in_linear_range else p_linear_calc

        records[yr] = {
            "yr": yr,
            "q_in": q_in,
            "q_ext_demand": q_ext_dem,
            "q_ext": actual_ext,
            "q_valve_demand": q_valve_dem,
            "q_valve": actual_valve,
            "q_other": actual_other,
            "q_nat": q_nat,
            "q_overflow": q_overflow,
            "available_storage": available_storage,
            "actual_extraction": actual_ext + actual_valve + actual_other,
            "unmet_demand": unmet_demand,
            "system_collapse": system_collapse,
            "v_start": v_start,
            "v_end": v_end,
            "dv": dv,
            "p_start": p_start,
            "p_end": p_end,
            "dp": p_end - aq["p_cold"],
            "spring_active": spring_active,
            "in_linear_range": in_linear_range,
            "model_valid": in_linear_range,
        }
        v, p = v_end, p_end

    return records


def simulate_monthly_sensitivity(cfg: dict, scheme_key: str, target_yr: int = -2):
    """月度离散敏感性模型 [研究假设｜敏感性研究，非正史]：追踪目标年 12 个月状态并闭合至年末"""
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

    assert abs(months[-1]["v_end"] - annual[target_yr]["v_end"]) < 1e-9
    return months


def build_36h_hydrograph(total_inflow_m3: float, duration: int = 36, peak_shift: int = 0):
    """
    构造 36 时辰单峰对称分段过程线，严格按比例归一化至 total_inflow_m3。
    基准 12,600 方时均值 = 350.00 方/时辰，实测峰值 = 475.38 方/时辰（位于第 18–19 时辰）。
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
    response_delay_shichen: int = 0,
    unmanned_sluice_factor: float = 0.5,
):
    """
    36 时辰逐时辰瞬态调蓄守恒模拟。
    支持真实预警响应延迟变量：在 response_delay_shichen 时辰内因值守未到位/未完成预泄，
    实际闸门泄流上限按 sluice_cap * unmanned_sluice_factor 执行。
    """
    inflows = build_36h_hydrograph(total_inflow_m3, duration=duration, peak_shift=peak_shift)
    basin = basin_init
    tot_sluice = 0.0
    tot_overflow = 0.0
    hourly = []

    for h_idx, q_in in enumerate(inflows, start=1):
        eff_cap = sluice_cap * unmanned_sluice_factor if h_idx <= response_delay_shichen else sluice_cap
        avail = basin + q_in
        q_sluice = min(avail, eff_cap)
        rem = avail - q_sluice
        if rem > basin_max:
            q_ov = rem - basin_max
            basin_next = basin_max
        else:
            q_ov = 0.0
            basin_next = rem

        assert q_sluice <= eff_cap + 1e-9
        assert basin_next <= basin_max + 1e-9
        assert abs((basin_next - basin) - (q_in - q_sluice - q_ov)) < 1e-9

        tot_sluice += q_sluice
        tot_overflow += q_ov
        hourly.append({
            "shichen": h_idx,
            "q_in": q_in,
            "eff_sluice_cap": eff_cap,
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
        "peak_inflow_m3_per_shichen": max(inflows),
        "peak_shichen_index": inflows.index(max(inflows)) + 1,
        "total_sluice_m3": tot_sluice,
        "basin_end_m3": basin,
        "total_overflow_m3": tot_overflow,
        "valley_settling_m3": valley_settle,
        "sea_outflow_m3": sea_out,
        "response_delay_shichen": response_delay_shichen,
        "hourly": hourly,
    }


def grade_disaster_a_to_g(yr0: dict, ci: dict, ev: dict | None) -> dict | None:
    """A—G 七级灾害判定；超线性熔断时返回 None（禁止输出伪精确等级）"""
    if (not yr0.get("in_linear_range", True)) or (not ci.get("model_valid", True)) or ev is None:
        return None
    p = yr0["p_end"]
    ov = ev["total_overflow_m3"]
    vs = ev["valley_settling_m3"]
    return {
        "A_spring_stopped": not yr0["spring_active"],
        "B_low_pressure_warning": p < 110.0,
        "C_cold_backflow_triggered": ci["cold_backflow_triggered"],
        "D_basin_overflow": ov > 0.0,
        "E_valley_frost_damage": vs >= 200.0,
        "F_infrastructure_crisis": ov >= 2500.0,
        "G_catastrophic_cold_tide": ov >= 3500.0 and vs >= 500.0,
    }


def check_dimensional_units(cfg: dict):
    """R05: 全变量量纲与单位一致性断言"""
    u = cfg["units"]
    assert "万方" in u["volume"]
    assert "万方/年" in u["annual_flow"]
    assert "方/时辰" in u["peak_flow"]
    assert "LP" in u["pressure"]
    # 验证 k_p 量纲: LP / 万方，乘以 (v_eq - v_end) [万方] -> LP
    aq = cfg["aquifer_common"]
    sc_a = cfg["dark_valve_schemes"]["scheme_a_13"]
    p_check = aq["p_eq"] - sc_a["k_p"] * (aq["v_buf_eq"] - sc_a["expected_node9_v"])
    assert abs(p_check - sc_a["expected_node9_p"]) < 1e-9


def main():
    cfg = load_config()
    check_dimensional_units(cfg)

    # R04: 正压 / 零压 / 负压三类接口边界强制测试 (F-20-01)
    ci_pos = compute_36h_inflow_from_annual(113.5, cfg, in_linear_range=True)
    ci_zero = compute_36h_inflow_from_annual(100.0, cfg, in_linear_range=True)
    ci_neg = compute_36h_inflow_from_annual(94.0, cfg, in_linear_range=True)
    assert ci_pos["total_inflow_m3"] == 4200.0 and ci_pos["cold_surge_m3"] == 0.0
    assert ci_zero["total_inflow_m3"] == 4200.0 and ci_zero["cold_surge_m3"] == 0.0
    assert ci_neg["total_inflow_m3"] == 12600.0 and ci_neg["cold_surge_m3"] == 8400.0

    # R07: 超线性区熔断强制测试 (F-20-03)
    ci_oob = compute_36h_inflow_from_annual(79.547, cfg, in_linear_range=False)
    assert ci_oob["model_valid"] is False
    assert ci_oob["total_inflow_m3"] is None
    assert ci_oob["extrapolation_only"] is not None

    # R06: 负储量未满足需求守恒强制测试 (F-20-09)
    rec_collapse = simulate_annual_trajectory(cfg, "scheme_a_13", overrides={"q_hot_in": 10.0, "q_ext_over": 250.0})
    collapsed_years = [yr for yr, r in rec_collapse.items() if r["system_collapse"]]
    assert len(collapsed_years) > 0
    for yr in collapsed_years:
        r = rec_collapse[yr]
        assert r["unmet_demand"] > 0.0 and r["v_end"] == 0.0 and r["model_valid"] is False

    summary = {"schema_version": cfg["schema_version"], "schemes": {}, "hydrograph_benchmarks": {}}
    for sk in ["scheme_a_13", "scheme_b1_18", "scheme_b2_18"]:
        rec = simulate_annual_trajectory(cfg, sk)
        sc = cfg["dark_valve_schemes"][sk]
        assert abs(rec[-12]["v_end"] - sc["expected_node8_v"]) < 1e-6
        assert abs(rec[-2]["v_end"] - sc["expected_vol1_v"]) < 1e-6
        assert abs(rec[0]["v_end"] - sc["expected_node9_v"]) < 1e-6
        assert abs(rec[0]["p_end"] - sc["expected_node9_p"]) < 1e-6
        assert abs(rec[8]["q_nat"] - sc["expected_yr8_q_nat"]) < 1e-6
        assert abs(rec[8]["q_overflow"] - sc["expected_yr8_q_overflow"]) < 1e-6
        assert abs(rec[8]["v_end"] - sc["expected_yr8_v_end"]) < 1e-6

        months = simulate_monthly_sensitivity(cfg, sk, target_yr=-2)
        summary["schemes"][sk] = {
            "node8_v": rec[-12]["v_end"],
            "node8_p": rec[-12]["p_end"],
            "vol1_v": rec[-2]["v_end"],
            "vol1_p": rec[-2]["p_end"],
            "vol2_v": rec[-1]["v_end"],
            "vol2_p": rec[-1]["p_end"],
            "node9_v": rec[0]["v_end"],
            "node9_p": rec[0]["p_end"],
            "yr8_q_nat": rec[8]["q_nat"],
            "yr8_q_overflow": rec[8]["q_overflow"],
            "yr8_v_end": rec[8]["v_end"],
            "yr15_q_nat": rec[15]["q_nat"],
            "yr15_q_overflow": rec[15]["q_overflow"],
            "yr15_v_end": rec[15]["v_end"],
            "yr15_p": rec[15]["p_end"],
            "monthly_vol1_min_p": min(m["p_end"] for m in months),
            "monthly_vol1_end_v": months[-1]["v_end"],
            "annual_trajectory": {str(k): {kk: v for kk, v in vv.items()} for k, vv in rec.items()},
        }

    hy = cfg["hydrograph_36_shichen"]
    s1 = simulate_36h_event(hy["baseline_total_inflow_m3"], hy["design_sluice_cap"], hy["design_basin_max"])
    s2 = simulate_36h_event(hy["baseline_total_inflow_m3"], hy["degraded_sluice_cap"], hy["degraded_basin_max"])
    assert abs(s1["total_overflow_m3"] - 0.0) < 1e-6
    assert abs(s2["total_sluice_m3"] - 6480.0) < 1e-6
    assert abs(s2["basin_end_m3"] - 600.0) < 1e-6
    assert abs(s2["total_overflow_m3"] - 5520.0) < 1e-6
    assert abs(s2["valley_settling_m3"] - 828.0) < 1e-6
    assert abs(s2["sea_outflow_m3"] - 4692.0) < 1e-6
    assert abs(s2["peak_inflow_m3_per_shichen"] - 475.38314176245217) < 1e-6

    summary["hydrograph_benchmarks"] = {
        "S1_intact": {k: v for k, v in s1.items() if k != "hourly"},
        "S2_degraded": {k: v for k, v in s2.items() if k != "hourly"},
    }
    out_path = Path(__file__).resolve().parent / "sim_summary.json"
    out_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print("ALL V10.3.7 PRIMARY SIMULATOR ASSERTIONS PASSED.")


if __name__ == "__main__":
    main()
