#!/usr/bin/env python3
"""
V10.3.5 D-07 全链模拟器（唯一配置源驱动）
Python >= 3.9，无外部网络依赖，使用相对路径读取 scripts/d07_config.json。
覆盖：
1. 方案A (13万方/年)、方案B1 (18万方/年, k_P=0.125)、方案B2 (18万方/年, k_P=36/348) 独立连续时间序列；
2. 128.0 LP 停流门槛与 128.5 LP 复涌迟滞检验；
3. 36 时辰六组调蓄工况 (S1-S6)；
4. 热能耦合回归与参数敏感性分析 [研究假设]；
5. T-12 及 12 项扩展反事实情景批量复算；
6. 丁字四号单路径简化 Atkinson 通风估算与生石灰放热估算 [研究假设]。
"""

import json
import math
from pathlib import Path

CONFIG_PATH = Path(__file__).resolve().parent / "d07_config.json"


def load_config():
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def simulate_aquifer(
    cfg,
    q_valve: float,
    k_p: float,
    q_hot_in_scale: float = 1.0,
    q_ext_scale: float = 1.0,
    p_sill_stop_override: float = None,
    valve_start_yr: int = -11,
    valve_end_yr: int = 0,
    stop_over_ext_yr: int = 1,
):
    c = cfg["aquifer_common"]
    q_in = c["q_hot_in"] * q_hot_in_scale
    v_eq = c["v_buf_eq"]
    p_cold = c["p_cold"]
    p_eq = c["p_eq"]
    p_stop = p_sill_stop_override if p_sill_stop_override is not None else c["p_sill_stop"]
    p_resume = p_stop + 0.5
    q_nat_max = c["q_nat_max"]

    def calc_p(v):
        return p_eq - k_p * (v_eq - v)

    v_buf = v_eq
    spring_active = True
    records = {}

    for yr in range(-36, 11):
        p_start = calc_p(v_buf)
        # 128.0 LP 停流 / 128.5 LP 复涌迟滞逻辑（避免门槛附近高频抖动）
        if spring_active and p_start <= p_stop:
            spring_active = False
        elif (not spring_active) and p_start >= p_resume:
            spring_active = True

        if spring_active and p_start > p_stop:
            q_nat = q_nat_max * min(1.0, (p_start - p_stop) / max(1e-9, (p_eq - p_stop)))
        else:
            q_nat = 0.0

        if yr <= -24:
            q_ext = c["q_ext_normal"] * q_ext_scale
        elif yr == -23:
            q_ext = c["q_ext_warn_y1"] * q_ext_scale
        elif yr < stop_over_ext_yr:
            q_ext = c["q_ext_over"] * q_ext_scale
        else:
            q_ext = c["q_ext_recovery"] * q_ext_scale

        qv = q_valve if (valve_start_yr <= yr <= valve_end_yr) else 0.0

        dv = q_in - q_ext - qv - q_nat
        if v_buf + dv > v_eq:
            excess = (v_buf + dv) - v_eq
            q_nat += excess
            dv = v_eq - v_buf

        # 严格逐年质量守恒与物理边界断言
        residual = q_in - (q_ext + qv + q_nat) - dv
        assert abs(residual) < 1e-9, f"Year {yr} mass residual={residual}"
        v_end = v_buf + dv
        assert v_end >= c["v_buf_min_physical"], f"Year {yr} negative storage: {v_end}"
        p_end = calc_p(v_end)
        assert p_end > 0.0 and p_end <= p_eq + 1e-9, f"Year {yr} pressure out of physical bounds: {p_end}"

        records[yr] = {
            "yr": yr,
            "q_in": q_in,
            "q_ext": q_ext,
            "q_valve": qv,
            "q_nat": q_nat,
            "dv": dv,
            "v_end": v_end,
            "p_end": p_end,
            "dp_end": p_end - p_cold,
            "spring_active": spring_active,
        }
        v_buf = v_end

    return records


def verify_three_schemes(cfg):
    out = {}
    for key, s in cfg["dark_valve_schemes"].items():
        rec = simulate_aquifer(cfg, s["q_valve"], s["k_p"])
        assert abs(rec[-24]["v_end"] - 1000.0) < 1e-9
        assert abs(rec[-12]["v_end"] - s["expected_node8_v"]) < 1e-9
        assert abs(rec[-12]["p_end"] - s["expected_node8_p"]) < 1e-6
        assert abs(rec[-2]["v_end"] - s["expected_vol1_v"]) < 1e-9
        assert abs(rec[-2]["p_end"] - s["expected_vol1_p"]) < 1e-6
        assert abs(rec[-1]["v_end"] - s["expected_vol2_v"]) < 1e-9
        assert abs(rec[-1]["p_end"] - s["expected_vol2_p"]) < 1e-6
        assert abs(rec[0]["v_end"] - s["expected_node9_v"]) < 1e-9
        assert abs(rec[0]["p_end"] - s["expected_node9_p"]) < 1e-6
        stop_yr = s["expected_spring_stop_yr"]
        assert rec[stop_yr]["q_nat"] == 0.0, f"Year {stop_yr} 自然泄流必须归零"

        # 对应方案的 T-12 反事实（卷二末 Year -1 拆除暗阀，故 valve_end_yr = -1）
        rec_t12 = simulate_aquifer(cfg, s["q_valve"], s["k_p"], valve_end_yr=-1)
        assert abs(rec_t12[0]["v_end"] - s["expected_t12_v"]) < 1e-9
        assert abs(rec_t12[0]["p_end"] - s["expected_t12_p"]) < 1e-6
        assert rec_t12[0]["dp_end"] < 0.0, f"{key} T-12 压差仍应为负"
        out[key] = (rec, rec_t12)
    return out


def run_extended_counterfactuals(cfg):
    active = cfg["dark_valve_schemes"][cfg["active_candidate_scheme"]]
    qv = active["q_valve"]
    kp = active["k_p"]

    cases = [
        ("CF-01_暗阀从未启用", dict(q_valve=0.0, k_p=kp)),
        ("CF-02_暗阀提前3年拆除(Year-3末)", dict(q_valve=qv, k_p=kp, valve_end_yr=-3)),
        ("CF-03_暗阀延迟3年仍未拆(至Year+3)", dict(q_valve=qv, k_p=kp, valve_end_yr=3)),
        ("CF-04_暗阀流量减半(6.5万方/年)", dict(q_valve=qv * 0.5, k_p=kp)),
        ("CF-05_宗门合法抽采降低10%", dict(q_valve=qv, k_p=kp, q_ext_scale=0.90)),
        ("CF-06_地热补给降低10%(90万方/年)", dict(q_valve=qv, k_p=kp, q_hot_in_scale=0.90)),
        ("CF-07_自然泄流门槛提前至129.0LP", dict(q_valve=qv, k_p=kp, p_sill_stop_override=129.0)),
        ("CF-08_卷二末拆阀但宗门继续超采至Year+3", dict(q_valve=qv, k_p=kp, valve_end_yr=-1, stop_over_ext_yr=4)),
        ("CF-09_卷二末暗阀与宗门超采同时停止", dict(q_valve=qv, k_p=kp, valve_end_yr=-1, stop_over_ext_yr=0)),
    ]
    results = []
    for name, kwargs in cases:
        r = simulate_aquifer(cfg, **kwargs)
        results.append((name, r[-2]["p_end"], r[0]["v_end"], r[0]["p_end"], r[0]["dp_end"], r[3]["p_end"]))
    return results


def run_hydrograph_and_thermal(cfg):
    h = cfg["hydrograph_36_shichen"]
    flows = []
    for t in range(1, 37):
        if t <= 12:
            q = 150.0 + 25.0 * (t - 0.5)
        elif t <= 24:
            q = 450.0
        else:
            q = 450.0 - 25.0 * (t - 24.5)
        flows.append(q)
    assert abs(sum(flows) - h["total_inflow_m3"]) < 1e-9

    def route(cap, vmax, scale=1.0, bp=1.0):
        eff = cap * bp
        vb = tot_in = tot_out = tot_spill = peak = 0.0
        for q0 in flows:
            qi = q0 * scale
            avail = vb + qi
            qo = min(avail, eff)
            rem = avail - qo
            vb_new = min(rem, vmax)
            sp = max(0.0, rem - vmax)
            assert abs((vb + qi) - (qo + vb_new + sp)) < 1e-9
            tot_in += qi
            tot_out += qo
            tot_spill += sp
            vb = vb_new
            peak = max(peak, vb)
        assert abs(tot_in - (tot_out + vb + tot_spill)) < 1e-9
        return tot_in, tot_out, vb, peak, tot_spill, tot_spill * h["valley_settling_ratio"], tot_spill * h["sea_outflow_ratio"]

    s1 = route(h["design_sluice_cap"], h["design_basin_max"])
    s2 = route(h["degraded_sluice_cap"], h["degraded_basin_max"])
    assert s1[4] == 0.0
    assert abs(s2[4] - 5555.0) < 1e-9

    # 热能耦合回归 [研究假设]
    th = cfg["thermal_research_hypothesis"]
    h_geo_annual = th["h_dot_geo_per_shichen"] * th["shichen_per_year"]
    h_geo_unit = h_geo_annual / (cfg["aquifer_common"]["q_hot_in"] * 10_000.0)
    h_def = h["total_inflow_m3"] * th["alpha_cold_per_m3"] - 36.0 * th["h_dot_geo_per_shichen"]
    dt = -h_def / th["c_eff_lh_per_c"]
    assert abs(h_geo_unit - 4.383) < 1e-9
    assert abs(h_def - 14400.0) < 1e-9 and abs(dt - (-16.0)) < 1e-9

    th_out = []
    for sc in th["eta_ground_scenarios"]:
        h_rec = sc["dq_m3"] * h_geo_unit * sc["eta"]
        t_rec = h_def / h_rec
        assert 2.5 <= t_rec <= 5.5
        th_out.append((sc["name"], h_rec, t_rec))

    # 丁字四号单路径简化 Atkinson 估算 [研究假设，不代表三维流场分布]
    dp_stack = 1.20 * 9.81 * 30.0 * (6.0 / 283.0)
    a_shaft = math.pi * (1.33 / 2.0) ** 2
    q0 = math.sqrt(dp_stack / 1.55)
    r_damper = ((1.0 / 0.30 - 1.0) ** 2) * (1.20 / (2.0 * a_shaft ** 2))
    q1 = math.sqrt(dp_stack / (1.55 + r_damper))
    assert q1 < q0
    return s1, s2, h_geo_unit, h_def, dt, th_out, (dp_stack, q0, q1)


def main():
    cfg = load_config()
    print(f"=== V10.3.5 D-07 主模拟器 (唯一配置源: {CONFIG_PATH.name}, 当前推荐: {cfg['active_candidate_scheme']}) ===")
    schemes = verify_three_schemes(cfg)
    for key, (rec, t12) in schemes.items():
        s = cfg["dark_valve_schemes"][key]
        print(
            f"[{key:<12}] Q_valve={s['q_valve']:4.1f} k_P={s['k_p']:.6f} | "
            f"Node8={rec[-12]['p_end']:7.3f}LP | Vol1={rec[-2]['p_end']:6.3f}LP | "
            f"Node9={rec[0]['p_end']:6.3f}LP (ΔP={rec[0]['dp_end']:+6.3f}) | "
            f"T-12(Node9)={t12[0]['p_end']:6.3f}LP (ΔP={t12[0]['dp_end']:+6.3f})"
        )

    print("\n=== 方案A (13.0万方/年) 9项水文扩展反事实情景 (Year 0 / Year +3) ===")
    for name, p_v1, v0, p0, dp0, p3 in run_extended_counterfactuals(cfg):
        print(f"  {name:<30} | Vol1={p_v1:7.3f}LP | Node9: V={v0:6.1f}万方 P={p0:7.3f}LP (ΔP={dp0:+7.3f}) | Yr+3={p3:7.3f}LP")

    s1, s2, h_unit, h_def, dt, th_out, vent = run_hydrograph_and_thermal(cfg)
    print(f"\n=== 36时辰调蓄 & 热能耦合 [研究假设] & 单路径通风估算 [研究假设] ===")
    print(f"  S1 溢流={s1[4]:.1f}方 | S2 泄={s2[1]:.1f} 蓄={s2[2]:.1f} 溢={s2[4]:.1f} (谷={s2[5]:.2f}, 海={s2[6]:.2f})")
    print(f"  h_geo={h_unit:.3f} LH/方 | 缺口={h_def:.1f} LH | ΔT={dt:.1f}℃ | 恢复: " + ", ".join(f"{n}:{t:.2f}年" for n, _, t in th_out))
    print(f"  单路径简化Atkinson: ΔP={vent[0]:.2f}Pa, Q0={vent[1]:.2f}->Q1={vent[2]:.2f} m³/s (降{(1-vent[2]/vent[1])*100:.1f}%)")
    print("\nALL V10.3.5 D-07 SIMULATOR ASSERTIONS PASSED.")


if __name__ == "__main__":
    main()
