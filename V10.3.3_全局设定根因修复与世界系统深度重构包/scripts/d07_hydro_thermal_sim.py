#!/usr/bin/env python3
"""
V10.3.3 D-07 Mass Balance, Time-Stepped 36-Shichen Reservoir-Routing,
Pressure State, Thermal State & Recovery, and Quicklime Reaction Simulator.
Reproducible background engineering engine for 《微尘立命,惊雷破天》.
"""
import json

def simulate_hydrograph(q_sluice_cap, v_basin_max, scale=1.0, backpressure_factor=1.0):
    """
    36 shichen intervals: t = 1..36 (庚寅冬月十四子时初 -> 冬月十六亥时末 / 冬月十七子时初)
    Symmetric trapezoid hydrograph (midpoint integration per shichen):
      t = 1..12:  150 + 25*(t - 0.5)  (mean 300, sum 3600)
      t = 13..24: 450.0               (mean 450, sum 5400)
      t = 25..36: 450 - 25*(t - 24.5) (mean 300, sum 3600)
      Total base V_in = 12,600.0 方 = 1.26 万方
    """
    eff_cap = q_sluice_cap * backpressure_factor
    v_basin = 0.0
    total_in = 0.0
    total_out = 0.0
    total_spill = 0.0
    max_basin = 0.0
    max_spill_rate = 0.0
    rows = []

    for t in range(1, 37):
        if t <= 12:
            q_in = (150.0 + 25.0 * (t - 0.5)) * scale
        elif t <= 24:
            q_in = 450.0 * scale
        else:
            q_in = (450.0 - 25.0 * (t - 24.5)) * scale

        v_avail = v_basin + q_in
        q_out = min(v_avail, eff_cap)
        v_rem = v_avail - q_out
        if v_rem <= v_basin_max:
            v_basin_new = v_rem
            q_spill = 0.0
        else:
            v_basin_new = v_basin_max
            q_spill = v_rem - v_basin_max

        # Verify conservation at every single shichen
        assert abs((v_basin + q_in) - (q_out + q_spill + v_basin_new)) < 1e-9

        total_in += q_in
        total_out += q_out
        total_spill += q_spill
        max_basin = max(max_basin, v_basin_new)
        max_spill_rate = max(max_spill_rate, q_spill)
        rows.append({
            "t": t,
            "q_in": round(q_in, 2),
            "q_out": round(q_out, 2),
            "v_basin": round(v_basin_new, 2),
            "q_spill": round(q_spill, 2),
        })
        v_basin = v_basin_new

    # Global mass closure check: total_in == total_out + total_spill + final_v_basin
    assert abs(total_in - (total_out + total_spill + v_basin)) < 1e-9
    sediment_valley = total_spill * 0.15
    sub_river_sea = total_spill * 0.85

    return {
        "eff_sluice_cap": round(eff_cap, 2),
        "v_basin_max": round(v_basin_max, 2),
        "total_in": round(total_in, 2),
        "total_out": round(total_out, 2),
        "final_v_basin": round(v_basin, 2),
        "max_v_basin": round(max_basin, 2),
        "total_spill": round(total_spill, 2),
        "max_spill_rate": round(max_spill_rate, 2),
        "sediment_valley_15pct": round(sediment_valley, 2),
        "sub_river_sea_85pct": round(sub_river_sea, 2),
        "rows": rows,
    }

def main():
    print("=== 1. NORMAL PERIOD & WARNING PERIOD MASS/PRESSURE BALANCE ===")
    q_hot_in = 100.0
    q_ext_norm = 70.0
    q_nat_drain = 30.0
    assert abs(q_hot_in - (q_ext_norm + q_nat_drain)) < 1e-9
    v_buf_eq = 1000.0
    p_cold = 100.0
    p_hot_eq = 130.0
    q_ext_over = 105.0
    q_valve = 18.0
    q_def = (q_ext_over + q_valve) - q_hot_in  # 23.0 万方/年
    years = 12
    cum_def = q_def * years  # 276.0 万方
    k_p = 36.0 / 276.0
    p_hot_9th = p_hot_eq - k_p * cum_def
    print(f"Normal: In={q_hot_in} = Ext({q_ext_norm}) + NatDrain({q_nat_drain}) -> DeltaV=0, P_hot={p_hot_eq} LP, dP=+{p_hot_eq-p_cold} LP")
    print(f"12y Over-extract: Ext({q_ext_over})+Valve({q_valve})-In({q_hot_in}) = {q_def} 万方/年 -> 12y cum={cum_def} 万方")
    print(f"k_P = {k_p:.6f} LP/万方 -> P_hot(9th) = {p_hot_9th:.2f} LP, dP = {p_hot_9th - p_cold:.2f} LP")

    print("\n=== 2. SIX STRESS-TEST HYDROGRAPH SCENARIOS ===")
    scenarios = {
        "S1_Design_Intact_3Sluice": simulate_hydrograph(360.0, 1500.0, scale=1.0),
        "S2_9thNode_Degraded_Silted": simulate_hydrograph(180.0, 600.0, scale=1.0),
        "S3_Peak_Overload_Plus20pct": simulate_hydrograph(360.0, 1500.0, scale=1.2),
        "S4_Single_Sluice_Jammed": simulate_hydrograph(240.0, 1500.0, scale=1.0),
        "S5_SubRiver_Backpressure_70pct": simulate_hydrograph(180.0, 600.0, scale=1.0, backpressure_factor=0.7),
        "S6_Degraded_Unsilted_Basin": simulate_hydrograph(180.0, 1500.0, scale=1.0),
    }
    for name, res in scenarios.items():
        print(f"{name}: Cap={res['eff_sluice_cap']}, BasinMax={res['v_basin_max']} | "
              f"In={res['total_in']}, Out={res['total_out']}, EndBasin={res['final_v_basin']}, "
              f"MaxBasin={res['max_v_basin']}, Spill={res['total_spill']} "
              f"(Valley15%={res['sediment_valley_15pct']}, Sea85%={res['sub_river_sea_85pct']})")

    print("\n--- S2 Sample Key Shichens (t=1,2,3,12,13,24,36) ---")
    for r in scenarios["S2_9thNode_Degraded_Silted"]["rows"]:
        if r["t"] in (1, 2, 3, 4, 12, 13, 24, 35, 36):
            print(f"  t={r['t']:2d}: q_in={r['q_in']:6.2f}, q_out={r['q_out']:6.2f}, v_basin={r['v_basin']:6.2f}, q_spill={r['q_spill']:6.2f}")

    print("\n=== 3. THERMAL STATE & 3-5 YEAR RECOVERY MODEL ===")
    v_in = 12600.0
    alpha_cold = 4.0  # LH/方
    h_load = v_in * alpha_cold  # 50,400 LH
    h_geo_rate = 1000.0  # LH/时辰
    h_in = h_geo_rate * 36  # 36,000 LH
    h_def = h_load - h_in  # 14,400 LH
    c_eff = 900.0  # LH/℃
    delta_t = -h_def / c_eff  # -16.0 ℃
    print(f"H_load={h_load:.0f} LH, H_in={h_in:.0f} LH, NetDeficit={h_def:.0f} LH, C_eff={c_eff} LH/C -> DeltaT={delta_t:.1f} C")
    for label, rec_rate in [("Strict_Moratorium_3yr", 4800.0), ("Baseline_4yr", 3600.0), ("Partial_Resume_5yr", 2880.0)]:
        yrs = h_def / rec_rate
        print(f"  {label}: NetSurplus={rec_rate:.0f} LH/yr -> Recovery={yrs:.2f} yrs")

    print("\n=== 4. QUICKLIME REACTION PHYSICS (NORTH SLOPE MINE) ===")
    # 800 斤 ≈ 400 kg CaO (in Jin ~ 0.5 kg), molar mass 56.08 g/mol -> 7,132.7 mol
    # DeltaH = -65.2 kJ/mol -> 465 MJ total if 100% reacted; with 120 斤 (60 kg) water:
    # Water is limiting reagent: 60,000 g / 18.015 = 3,330.6 mol H2O
    # Say 50% reacts chemically with CaO (1,665 mol -> 108.6 MJ), enough to boil remaining 30 kg water (~76 MJ needed)!
    m_cao_kg = 400.0
    m_h2o_kg = 60.0
    mol_h2o = (m_h2o_kg * 1000.0) / 18.015
    mol_react = mol_h2o * 0.50
    heat_mj = (mol_react * 65.2) / 1000.0
    boil_remaining_mj = (30.0 * (4.186 * 85.0 + 2260.0)) / 1000.0  # 15C -> 100C + vaporize
    print(f"CaO={m_cao_kg}kg, H2O={m_h2o_kg}kg -> 50% H2O reacts ({mol_react:.1f} mol) releases {heat_mj:.1f} MJ vs {boil_remaining_mj:.1f} MJ to vaporize remaining 30kg water -> Flash steam + Ca(OH)2 aerosol!")

if __name__ == "__main__":
    main()
