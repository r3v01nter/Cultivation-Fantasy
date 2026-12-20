#!/usr/bin/env python3
"""
D-07 物质、连续跨节点压力、36时辰调蓄、热能耦合与矿坑通风核验脚本 (V10.3.4)
完全可移植（不依赖硬编码路径），全部核心守恒、状态方程与边界条件均含严格 assert 断言。
"""

import math


# ==============================================================================
# 1. 跨节点连续物质守恒与压力时间序列模型 (第6节点 -> 第7 -> 第8 -> 卷一 -> 第9 -> 灾后恢复)
# ==============================================================================
def run_continuous_aquifer_model():
    Q_HOT_IN = 100.0        # 万方/年 (恒定地热深层补给)
    V_BUF_EQ = 1000.0       # 万方 (正常丰沛期平衡储量)
    P_COLD = 100.0          # LP (北海寒渊基准静压)
    P_EQ = 130.0            # LP (正常丰沛期主脉静压, ΔP = +30.0 LP)
    P_SILL = 128.0          # LP (北坡自然温泉溢流门槛压强)
    Q_NAT_MAX = 30.0        # 万方/年 (P_hot = 130.0 LP 时的满额自然泄流)
    K_P = 0.125             # LP/万方 (1/8 LP/万方; 累计亏空 288 万方 -> 降压 36.0 LP -> 94.0 LP)

    def calc_p_hot(v_buf: float) -> float:
        return P_EQ - K_P * (V_BUF_EQ - v_buf)

    def calc_q_nat(p_hot: float) -> float:
        if p_hot <= P_SILL:
            return 0.0
        return Q_NAT_MAX * (p_hot - P_SILL) / (P_EQ - P_SILL)

    # 逐年模拟: offset = -36 (第6节点甲寅) 到 offset = +8 (灾后第8年)
    # 关键锚点:
    #   offset = -36: 第6节点 (甲寅[51])
    #   offset = -24: 第7节点 (丙寅[03], 首次预警起点)
    #   offset = -12: 第8节点 (戊寅[15], 崔氏暗阀建成)
    #   offset =  -2: 卷一开篇 (戊子[25])
    #   offset =  -1: 卷二冬至 (己丑[26])
    #   offset =   0: 第9节点 (庚寅[27], 卷三主潮爆发)
    v_buf = V_BUF_EQ
    records = []

    for yr in range(-36, 9):
        p_start = calc_p_hot(v_buf)
        q_nat = calc_q_nat(p_start)

        if yr <= -24:
            stage = "正常丰沛期(节点6-7)"
            q_ext, q_valve = 70.0, 0.0
        elif yr == -23:
            stage = "预警超采首年(破门槛)"
            q_ext, q_valve = 87.0, 0.0
        elif -22 <= yr <= -12:
            stage = "预警超采期(节点7-8)"
            q_ext, q_valve = 105.0, 0.0
        elif -11 <= yr <= 0:
            stage = "临界失压期(节点8-9)"
            q_ext, q_valve = 105.0, 13.0
        else:
            stage = "灾后限采恢复期"
            q_ext, q_valve = 60.0, 0.0

        # 若恢复期超过平衡储量，多余水量按自然溢流排出维持稳态
        dv = Q_HOT_IN - q_ext - q_valve - q_nat
        if v_buf + dv > V_BUF_EQ:
            excess = (v_buf + dv) - V_BUF_EQ
            q_nat += excess
            dv = V_BUF_EQ - v_buf

        # 严格逐年质量守恒断言
        residual = Q_HOT_IN - (q_ext + q_valve + q_nat) - dv
        assert abs(residual) < 1e-9, f"Year {yr} mass balance failed: {residual}"

        v_buf_end = v_buf + dv
        p_end = calc_p_hot(v_buf_end)
        dp_end = p_end - P_COLD

        records.append({
            "yr": yr,
            "stage": stage,
            "q_in": Q_HOT_IN,
            "q_ext": q_ext,
            "q_valve": q_valve,
            "q_nat": q_nat,
            "dv": dv,
            "v_end": v_buf_end,
            "p_end": p_end,
            "dp_end": dp_end,
        })
        v_buf = v_buf_end

    by_yr = {r["yr"]: r for r in records}

    # 连续性断言：每一年末储量严格等于下一年初储量（通过递推天然保证），并断言关键锚点精确值
    assert abs(by_yr[-24]["v_end"] - 1000.0) < 1e-9 and abs(by_yr[-24]["p_end"] - 130.0) < 1e-9
    assert abs(by_yr[-23]["v_end"] - 983.0) < 1e-9 and abs(by_yr[-23]["p_end"] - 127.875) < 1e-9
    assert by_yr[-22]["q_nat"] == 0.0, "破门槛后自然泄流必须归零"
    assert abs(by_yr[-12]["v_end"] - 928.0) < 1e-9 and abs(by_yr[-12]["p_end"] - 121.0) < 1e-9
    assert abs(by_yr[-2]["v_end"] - 748.0) < 1e-9 and abs(by_yr[-2]["p_end"] - 98.5) < 1e-9
    assert abs(by_yr[-1]["v_end"] - 730.0) < 1e-9 and abs(by_yr[-1]["p_end"] - 96.25) < 1e-9
    assert abs(by_yr[0]["v_end"] - 712.0) < 1e-9 and abs(by_yr[0]["p_end"] - 94.0) < 1e-9
    assert abs(by_yr[0]["dp_end"] - (-6.0)) < 1e-9
    assert by_yr[2]["dp_end"] > 0.0, "灾后第2年压差必须转正止住倒灌"

    # 反事实 T-12：若卷二(Year -1 末)提前拆除暗阀 (Year 0 时 q_valve = 0, q_ext = 105)
    v_t12 = by_yr[-1]["v_end"] + (100.0 - 105.0 - 0.0 - 0.0)
    p_t12 = calc_p_hot(v_t12)
    dp_t12 = p_t12 - P_COLD
    assert abs(v_t12 - 725.0) < 1e-9 and abs(p_t12 - 95.625) < 1e-9 and dp_t12 < 0.0

    return by_yr, (v_t12, p_t12, dp_t12)


# ==============================================================================
# 2. 36时辰梯形洪峰与六组调蓄工况 (S1-S6)
# ==============================================================================
def inflow_hydrograph(scale: float = 1.0):
    flows = []
    for t in range(1, 37):
        if t <= 12:
            q = 150.0 + 25.0 * (t - 0.5)
        elif t <= 24:
            q = 450.0
        else:
            q = 450.0 - 25.0 * (t - 24.5)
        flows.append(q * scale)
    return flows


def run_routing(q_cap: float, v_basin_max: float, scale: float = 1.0, backpressure_factor: float = 1.0):
    flows = inflow_hydrograph(scale)
    eff_cap = q_cap * backpressure_factor
    v_basin = 0.0
    tot_in = tot_out = tot_spill = peak_basin = 0.0

    for t, q_in in enumerate(flows, 1):
        v_avail = v_basin + q_in
        q_out = min(v_avail, eff_cap)
        rem = v_avail - q_out
        v_basin_new = min(rem, v_basin_max)
        q_spill = max(0.0, rem - v_basin_max)

        # 严格逐时辰守恒断言
        assert abs((v_basin + q_in) - (q_out + v_basin_new + q_spill)) < 1e-9
        assert q_out <= v_avail + 1e-9

        tot_in += q_in
        tot_out += q_out
        tot_spill += q_spill
        v_basin = v_basin_new
        peak_basin = max(peak_basin, v_basin)

    assert abs(tot_in - (tot_out + v_basin + tot_spill)) < 1e-9
    return {
        "eff_cap": eff_cap,
        "v_max": v_basin_max,
        "tot_in": tot_in,
        "tot_out": tot_out,
        "v_end": v_basin,
        "peak_basin": peak_basin,
        "spill": tot_spill,
        "valley": tot_spill * 0.15,
        "sea": tot_spill * 0.85,
    }


# ==============================================================================
# 3. 热能收支与浅层岩体传导耦合恢复模型 [研究假设]
# ==============================================================================
def run_thermal_model():
    SHICHEN_PER_YEAR = 365.25 * 12.0   # 4383.0 时辰/年
    H_DOT_GEO = 1000.0                 # LH/时辰 (深层火脉稳态总热通量)
    H_ANNUAL_DEEP = H_DOT_GEO * SHICHEN_PER_YEAR  # 4,383,000 LH/年
    Q_HOT_IN_M3 = 1_000_000.0          # 100 万方/年
    H_ENTHALPY_GEO = H_ANNUAL_DEEP / Q_HOT_IN_M3  # 4.383 LH/方 (与 α_cold = 4.0 LH/方 同量级!)

    ALPHA_COLD = 4.0                   # LH/方
    V_TIDE = 12600.0                   # 方
    H_LOAD = V_TIDE * ALPHA_COLD       # 50,400 LH
    H_IN_36 = 36.0 * H_DOT_GEO         # 36,000 LH
    H_DEF = H_LOAD - H_IN_36           # 14,400 LH
    C_EFF = 900.0                      # LH/℃ (断河谷12里浅层活跃土岩热容等效参数)
    DELTA_T = -H_DEF / C_EFF           # -16.0 ℃

    assert abs(H_ENTHALPY_GEO - 4.383) < 1e-9
    assert abs(H_DEF - 14400.0) < 1e-9
    assert abs(DELTA_T - (-16.0)) < 1e-9

    # 灾后浅层回温耦合推导 [研究假设]:
    # 限采释放的深层年盈余热通量 H_surplus = ΔQ_surplus * H_ENTHALPY_GEO
    # 仅极小比例 η_ground (0.20%~0.25%) 经低导热覆盖岩层净传导回补浅层冻土带
    thermal_scenarios = [
        ("严格禁采(ΔQ=45万方/年, η=0.25%)", 450_000.0, 0.0025),
        ("基准限采(ΔQ=40万方/年, η=0.22%)", 400_000.0, 0.0022),
        ("部分复产(ΔQ=35万方/年, η=0.20%)", 350_000.0, 0.0020),
    ]
    results = []
    for name, dq, eta in thermal_scenarios:
        h_surplus = dq * H_ENTHALPY_GEO
        h_rec_yr = h_surplus * eta
        t_rec = H_DEF / h_rec_yr
        assert 2.5 <= t_rec <= 5.5, f"Thermal recovery out of 3-5 yr range: {t_rec}"
        results.append((name, h_surplus, h_rec_yr, t_rec))

    return H_ENTHALPY_GEO, H_DEF, DELTA_T, results


# ==============================================================================
# 4. 丁字四号矿坑 Atkinson 通风阻力估算 + 生石灰放热核验 [研究假设]
# ==============================================================================
def run_mine_ventilation_and_quicklime():
    # 4.1 简化矿坑烟囱拔风与 70% 风门节流模型 (Atkinson: ΔP = R * Q^2)
    rho = 1.20            # kg/m^3
    g = 9.81              # m/s^2
    H_shaft = 30.0        # 9 丈 ≈ 30 m
    T_amb = 283.0         # 10 ℃
    dT = 6.0              # 矿内比洞外暖 6 K
    dp_stack = rho * g * H_shaft * (dT / T_amb)  # ~7.49 Pa

    # 主平巷截面积 ~4.5 m^2，135丈竖井直径4尺(~1.33m, A_shaft ≈ 1.39 m^2)
    A_adit = 4.5
    A_shaft = math.pi * (1.33 / 2.0) ** 2
    R_adit = 0.65         # N·s^2/m^8 (主巷沿程+局部阻力系数估算)
    R_shaft_open = 0.90   # N·s^2/m^8 (敞开竖井阻力系数估算)
    Q_open = math.sqrt(dp_stack / (R_adit + R_shaft_open))
    v_adit_open = Q_open / A_adit

    # 70% 截面积遮挡 (剩余开度 30%): 局部节流阻力骤增 (1/0.3 - 1)^2 * (rho / (2 * A_shaft^2))
    zeta_damper = (1.0 / 0.30 - 1.0) ** 2  # ~5.44
    R_damper = zeta_damper * (rho / (2.0 * A_shaft ** 2))
    Q_throttled = math.sqrt(dp_stack / (R_adit + R_shaft_open + R_damper))
    v_adit_throttled = Q_throttled / A_adit
    exhaust_reduction_pct = (1.0 - Q_throttled / Q_open) * 100.0

    # 物理核验：节流风门降低总排风量（而非将70%气流强行转向），从而延长120-135丈(~50m)窄巷内气溶胶滞留时间
    zone_len = 50.0  # 15 丈 ≈ 50 m
    residence_open = zone_len / v_adit_open
    residence_throttled = zone_len / v_adit_throttled
    assert Q_throttled < Q_open, "节流风门必须降低竖井总排风量"
    assert residence_throttled > residence_open, "节流后气溶胶在120-135丈区间滞留时间必须显著延长"

    # 4.2 生石灰放热与汽化核验 (400 kg CaO + 60 kg H2O, 50% 水参与放热假设)
    m_water = 60.0
    m_cao = 400.0
    mol_water_total = (m_water * 1000.0) / 18.015
    mol_water_react = mol_water_total * 0.50
    Q_rel_MJ = mol_water_react * 65.2 / 1000.0  # 108.58 MJ
    # 剩余 30 kg 水由 15℃ 加热至 100℃ 并汽化: c=4.186 kJ/(kg·K), L_v=2260 kJ/kg
    Q_vap_MJ = 30.0 * (4.186 * 85.0 + 2260.0) / 1000.0  # 78.47 MJ
    assert Q_rel_MJ > Q_vap_MJ, "放热量必须高于剩余水分汽化所需热量"

    return {
        "dp_stack": dp_stack,
        "Q_open": Q_open,
        "v_open": v_adit_open,
        "Q_throttled": Q_throttled,
        "v_throttled": v_adit_throttled,
        "exhaust_reduction_pct": exhaust_reduction_pct,
        "res_open": residence_open,
        "res_throttled": residence_throttled,
        "Q_rel_MJ": Q_rel_MJ,
        "Q_vap_MJ": Q_vap_MJ,
    }


def main():
    print("=== 1. D-07 跨节点连续物质与压力时间序列 (零重置校验) ===")
    by_yr, t12 = run_continuous_aquifer_model()
    for yr in [-36, -24, -23, -22, -12, -2, -1, 0, 1, 2, 7, 8]:
        r = by_yr[yr]
        print(
            f"Year {yr:+3d} | {r['stage']:<18} | Q_ext={r['q_ext']:5.1f} Q_val={r['q_valve']:4.1f} "
            f"Q_nat={r['q_nat']:4.1f} dV={r['dv']:+6.1f} | V_buf={r['v_end']:6.1f} 万方 | "
            f"P_hot={r['p_end']:7.3f} LP (ΔP={r['dp_end']:+7.3f})"
        )
    print(f"T-12 反事实(卷二末提前拆阀 -> Year 0): V_buf={t12[0]:.1f} 万方, P_hot={t12[1]:.3f} LP (ΔP={t12[2]:+.3f} < 0)")

    print("\n=== 2. 36时辰六组调蓄工况 (S1-S6) ===")
    scenarios = [
        ("S1_设计完好", 360.0, 1500.0, 1.0, 1.0),
        ("S2_卷三基准", 180.0, 600.0, 1.0, 1.0),
        ("S3_超峰+20%", 360.0, 1500.0, 1.2, 1.0),
        ("S4_单闸卡死", 240.0, 1500.0, 1.0, 1.0),
        ("S5_暗河受阻(有效上限×0.7近似)", 180.0, 600.0, 1.0, 0.7),
        ("S6_清淤未修闸", 180.0, 1500.0, 1.0, 1.0),
    ]
    for name, cap, vmax, sc, bp in scenarios:
        res = run_routing(cap, vmax, sc, bp)
        print(
            f"{name:<24} | cap={res['eff_cap']:5.1f} vmax={res['v_max']:6.1f} | "
            f"in={res['tot_in']:7.1f} out={res['tot_out']:7.1f} end={res['v_end']:6.1f} "
            f"spill={res['spill']:6.1f} (谷={res['valley']:6.2f}, 海={res['sea']:7.2f})"
        )

    print("\n=== 3. 热能收支与浅层传导耦合恢复 [研究假设] ===")
    h_ent, h_def, dt, th_res = run_thermal_model()
    print(f"深层等效焓密度 h_geo={h_ent:.3f} LH/方 | 36时辰净缺口={h_def:.1f} LH | 降温={dt:.1f}℃")
    for name, h_surp, h_rec, t_rec in th_res:
        print(f"  {name:<30} | 深层盈余={h_surp:10.1f} LH/年 | 浅层净回温={h_rec:6.1f} LH/年 | 恢复={t_rec:.2f} 年")

    print("\n=== 4. 丁字四号通风阻力估算与生石灰放热 [研究假设] ===")
    mv = run_mine_ventilation_and_quicklime()
    print(
        f"自然拔风压差 ΔP_stack={mv['dp_stack']:.2f} Pa | 敞开排风 Q0={mv['Q_open']:.2f} m³/s (v={mv['v_open']:.2f} m/s) "
        f"| 70%遮挡节流后 Q1={mv['Q_throttled']:.2f} m³/s (v={mv['v_throttled']:.2f} m/s, 排风降幅 {mv['exhaust_reduction_pct']:.1f}%)"
    )
    print(
        f"120-135丈(50m)气溶胶对流滞留时间: 敞开 {mv['res_open']:.1f}s -> 节流 {mv['res_throttled']:.1f}s | "
        f"生石灰50%水放热 {mv['Q_rel_MJ']:.2f} MJ > 剩余30kg水汽化需热 {mv['Q_vap_MJ']:.2f} MJ"
    )
    print("\nALL D-07 & VENTILATION ASSERTIONS PASSED.")


if __name__ == "__main__":
    main()
