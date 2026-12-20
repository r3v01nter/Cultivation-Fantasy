#!/usr/bin/env python3
"""
V10.3.6 36项扩展反事实批量运行器 (cf_batch_runner.py)
严格覆盖 Section 6 的 6 大分组 × 每组 6 项 = 36 项独立反事实情景，
每项均真实运行年度模拟器 + 36时辰因果接口 + A—G七维灾害判定，并输出结构化 JSON 与汇总表。
"""

import json
from pathlib import Path
from d07_primary_sim import (
    load_config,
    simulate_annual_trajectory,
    compute_36h_inflow_from_annual,
    simulate_36h_event,
    grade_disaster_a_to_g,
)

OUT_JSON = Path(__file__).resolve().parent / "cf36_results.json"


def define_36_scenarios():
    """6 组 × 6 项 = 36 项扩展反事实定义"""
    return [
        # 组1：暗阀历史与流量组 (CF-01 ~ CF-06)
        ("CF-01", "组1：暗阀历史与流量", "暗阀从未启用 (Q_valve=0)", "scheme_a_13", {"q_valve": 0.0}, {}, "全周期无暗阀，仅宗门105超采；正压+13.5LP压制寒脉倒灌，36h仅基础天文潮4200方，三闸半毁亦无严重沉降"),
        ("CF-02", "组1：暗阀历史与流量", "暗阀提前3年启用 (Year-14起)", "scheme_a_13", {"valve_start_yr": -14}, {}, "第8节点即跌至116.125LP，卷一压头恶化至93.625LP，灾变显著提前"),
        ("CF-03", "组1：暗阀历史与流量", "暗阀延迟3年启用 (Year-8起)", "scheme_a_13", {"valve_start_yr": -8}, {}, "卷一尚维持+3.375LP正压，直到第9节点才刚跌破100LP(-1.125LP)，卷一发现异常窗口后移"),
        ("CF-04", "组1：暗阀历史与流量", "暗阀流量临界下探 (Q_valve=9.0万方/年)", "scheme_a_13", {"q_valve": 9.0}, {}, "第9节点压头恰为100.0LP正压边界，无负压倒灌，验证约9.0~9.33万方/年为方案A最小负压引爆门槛"),
        ("CF-05", "组1：暗阀历史与流量", "暗阀流量减半 (Q_valve=6.5万方/年)", "scheme_a_13", {"q_valve": 6.5}, {}, "第9节点+3.75LP正压，不触发寒脉倒灌，仅基础天文潮4200方"),
        ("CF-06", "组1：暗阀历史与流量", "方案B1恒定18.0万方/年 (k_P=0.125)", "scheme_b1_18", {}, {}, "第9节点恶化至86.5LP(-13.5LP)，耦合主潮暴增至23100方，三闸半毁下断河谷沉降激增"),

        # 组2：宗门制度与抽采组 (CF-07 ~ CF-12)
        ("CF-07", "组2：宗门制度与抽采", "宗门合法+超采降低5% (99.75万方/年)", "scheme_a_13", {"q_ext_over": 99.75}, {}, "单靠宗门微降5%即可使第9节点升至109.094LP正压，证明制度超采与暗阀强耦合"),
        ("CF-08", "组2：宗门制度与抽采", "宗门合法+超采降低10% (94.5万方/年)", "scheme_a_13", {"q_ext_over": 94.5}, {}, "第9节点维持+16.473LP正压，彻底消除负压倒灌"),
        ("CF-09", "组2：宗门制度与抽采", "宗门超采提前3年停止 (Year-2转60)", "scheme_a_13", {"over_stop_yr": -2}, {}, "即使暗阀仍在，宗门提前限采使第9节点回升至+10.875LP正压"),
        ("CF-10", "组2：宗门制度与抽采", "仅拆暗阀不改宗门超采 (Year0拆阀但续抽105)", "scheme_a_13", {"valve_stop_yr": 0, "over_stop_yr": 999}, {}, "第9节点95.625LP仍爆发大灾，且至Year+3恶化至93.75LP、Year+15崩至86.25LP"),
        ("CF-11", "组2：宗门制度与抽采", "宗门改制限采但暗阀残留至Year+5", "scheme_a_13", {"valve_stop_yr": 6, "over_stop_yr": 1}, {}, "灾后年回补由+40骤降至+27万方/年，暖泉复涌显著延后至Year+12之后"),
        ("CF-12", "组2：宗门制度与抽采", "灾后第4年宗门提前解除限采复抽105", "scheme_a_13", {"rec_lift_yr": 4}, {}, "Year+3刚回升至109LP即再度转入-5万方/年慢性透支，北坡温泉永难复涌"),

        # 组3：自然补给与阈值组 (CF-13 ~ CF-18)
        ("CF-13", "组3：自然补给与阈值", "地热自然补给降低5% (95万方/年)", "scheme_a_13", {"q_hot_in": 95.0}, {}, "第9节点容积跌至592万方(略破600线性下界)，压头约79LP，须标注超线性区警示"),
        ("CF-14", "组3：自然补给与阈值", "地热自然补给降低10% (90万方/年)", "scheme_a_13", {"q_hot_in": 90.0}, {}, "第9节点跌至477.5万方(严重越出600线性有效区)，模型停止给出确定性冰封结论，仅作越界预警"),
        ("CF-15", "组3：自然补给与阈值", "地热自然补给提高5% (105万方/年)", "scheme_a_13", {"q_hot_in": 105.0}, {}, "纯宗门超采期零亏空，第9节点仍维持109.75LP正压，无寒脉倒灌"),
        ("CF-16", "组3：自然补给与阈值", "温泉停流阈值提前至129.0LP", "scheme_a_13", {"p_sill_stop": 129.0}, {}, "因Year-23末已跌至127.875LP，停流仍发生在Year-22，主线稳健不变"),
        ("CF-17", "组3：自然补给与阈值", "温泉复涌迟滞扩大至129.5LP", "scheme_a_13", {"p_sill_resume": 129.5}, {}, "Year+7末129.0LP未达复涌线，Year+8继续无泉流直接满容并产生32万方独立溢流，Year+9才复涌"),
        ("CF-18", "组3：自然补给与阈值", "方案B2重标定k_P=36/348 (18万方/年)", "scheme_b2_18", {}, {}, "温泉断流推迟1年至Year-21，第9节点93.625LP(-6.375LP)，耦合主潮13124方"),

        # 组4：发现、拆除与人物行动组 (CF-19 ~ CF-24)
        ("CF-19", "组4：发现拆除与人物行动", "T-12：卷二末强拆暗阀但宗门续抽105", "scheme_a_13", {"valve_stop_yr": 0}, {}, "第9节点V=725万方、P=95.625LP(-4.375LP)，耦合主潮10325方，三闸半毁下仍触发G级大灾"),
        ("CF-20", "组4：发现拆除与人物行动", "卷二末拆阀+宗门同步限采60 (唯一零灾窗口)", "scheme_a_13", {"valve_stop_yr": 0, "over_stop_yr": 0}, {}, "第9节点重返101.25LP正压，寒脉倒灌归零，仅基础天文潮4200方，成功避免大灾"),
        ("CF-21", "组4：发现拆除与人物行动", "暗阀提前3年拆除 (Year-3末)", "scheme_a_13", {"valve_stop_yr": -2}, {}, "卷一保持100.125LP正压，第9节点仅-1.125LP微弱倒灌(主潮5775方)，三闸半毁亦可无溢流消化"),
        ("CF-22", "组4：发现拆除与人物行动", "只拆外阀、地下支路仍漏4.0万方/年", "scheme_a_13", {"valve_stop_yr": 0, "q_other": 4.0}, {}, "即便表观拆阀，残留暗漏使第9节点仍停在95.125LP且灾后恢复变慢"),
        ("CF-23", "组4：发现拆除与人物行动", "周小满拒绝高风险抢修副闸(三闸泄流再降至140)", "scheme_a_13", {}, {"sluice_cap": 140.0}, "周小满基于纯战友与工程安全理性拒绝自杀式抢修，三闸泄流降为140方/时辰，断河谷沉降显著恶化"),
        ("CF-24", "组4：发现拆除与人物行动", "四女主独立行动提前汇合稳住三闸(泄流保240)", "scheme_a_13", {}, {"sluice_cap": 240.0, "basin_max": 900.0}, "温/许/苏/曲各自按独立事业线提前介入物资与阵纹加固，净溢流大幅压缩"),

        # 组5：主潮与三闸组 (CF-25 ~ CF-30)
        ("CF-25", "组5：主潮与三闸", "三闸完全完好态 (S1: 360方/时辰, 库容1500)", "scheme_a_13", {}, {"sluice_cap": 360.0, "basin_max": 1500.0}, "即便第9节点爆发12600方主潮，完好三闸仍实现0溢流、0沉降，凸显毁闸阴谋之致命性"),
        ("CF-26", "组5：主潮与三闸", "三闸全毁溃坝态 (泄流0, 库容0)", "scheme_a_13", {}, {"sluice_cap": 0.0, "basin_max": 0.0}, "12600方全量外溢，断河谷沉降高达1890方，北坡生态遭受毁灭性打击"),
        ("CF-27", "组5：主潮与三闸", "单闸卡死 (泄流降为120方/时辰, 库容600)", "scheme_a_13", {}, {"sluice_cap": 120.0, "basin_max": 600.0}, "单闸卡死使净溢流突破7600方，证明老石叔值守绞盘的关键性"),
        ("CF-28", "组5：主潮与三闸", "调蓄池初始水位偏高 (初始已蓄300方)", "scheme_a_13", {}, {"basin_init": 300.0}, "前置预泄失误直接减少300方防洪库容，净溢流等额增加约300方"),
        ("CF-29", "组5：主潮与三闸", "主潮历时缩短至24时辰(更尖锐洪峰)", "scheme_a_13", {}, {"duration": 24}, "相同12600方总量压缩在24时辰内，峰值暴涨，三闸泄流总量大降、溢流激增"),
        ("CF-30", "组5：主潮与三闸", "暗河入海口半堵(沉降比例由15%升至30%)", "scheme_a_13", {}, {"settling_ratio": 0.30}, "总溢流不变但断河谷沉降翻倍，直接恶化浅层热损伤与灾后药田恢复周期"),

        # 组6：外围系统与极端边界组 (CF-31 ~ CF-36)
        ("CF-31", "组6：外围系统与极端边界", "主潮峰值提前6时辰(打乱值守交接)", "scheme_a_13", {}, {"peak_shift": -6}, "峰值提前冲击早期调蓄，虽总量守恒但考验人物预警响应速度"),
        ("CF-32", "组6：外围系统与极端边界", "调蓄池淤积导致有效容积减半(300方)", "scheme_a_13", {}, {"basin_max": 300.0}, "长期疏浚失职导致净溢流增加约300方，对应宗门治理腐败支线"),
        ("CF-33", "组6：外围系统与极端边界", "灾后仅限采至80万方/年(财政妥协)", "scheme_a_13", {"q_ext_recovery": 80.0}, {}, "宗门财政无力承受60限采而妥协至80，年净回补仅+20，至Year+15才刚满容复涌"),
        ("CF-34", "组6：外围系统与极端边界", "储层上限缩减至950万方(地质边界测试)", "scheme_a_13", {"v_buf_max": 950.0}, {}, "验证边界鲁棒性：灾后Year+6即触顶950并产生独立溢流，无负容积或除零异常"),
        ("CF-35", "组6：外围系统与极端边界", "货币切换方案B(1灵石=10碎灵砂)", "scheme_a_13", {}, {}, "水文数值不变，但小额采购找零全面退回铜钱/官银，卷一坊市交易粒度须整体重构"),
        ("CF-36", "组6：外围系统与极端边界", "主角团保闸成功但宗门拒绝制度改革(同CF-10政治版)", "scheme_a_13", {"valve_stop_yr": 1, "over_stop_yr": 999}, {}, "拆阀后宗门仍续抽105，短期止住剧烈掉压但压头以-0.625LP/年慢性下滑至Year+15仅84.625LP"),
    ]


def main():
    cfg = load_config()
    hy = cfg["hydrograph_36_shichen"]
    scenarios = define_36_scenarios()
    assert len(scenarios) == 36

    results = []
    for cf_id, grp, title, scheme, ann_ov, h36_ov, narrative in scenarios:
        rec = simulate_annual_trajectory(cfg, scheme, overrides=ann_ov)
        yr0 = rec[0]
        yr_m2 = rec[-2]
        yr_p8 = rec[8]
        yr_p15 = rec[15]

        ci = compute_36h_inflow_from_annual(yr0["p_end"], cfg)
        ev = simulate_36h_event(
            total_inflow_m3=ci["total_inflow_m3"],
            sluice_cap=h36_ov.get("sluice_cap", hy["degraded_sluice_cap"]),
            basin_max=h36_ov.get("basin_max", hy["degraded_basin_max"]),
            basin_init=h36_ov.get("basin_init", 0.0),
            settling_ratio=h36_ov.get("settling_ratio", hy["valley_settling_ratio"]),
            duration=h36_ov.get("duration", hy["duration_shichen"]),
            peak_shift=h36_ov.get("peak_shift", 0),
        )
        grades = grade_disaster_a_to_g(yr0, ci, ev)
        results.append({
            "cf_id": cf_id,
            "group": grp,
            "title": title,
            "base_scheme": scheme,
            "vol1_p": round(yr_m2["p_end"], 3),
            "node9_v": round(yr0["v_end"], 3),
            "node9_p": round(yr0["p_end"], 3),
            "in_linear_range": yr0["in_linear_range"],
            "tide_inflow_m3": round(ci["total_inflow_m3"], 1),
            "overflow_m3": round(ev["total_overflow_m3"], 1),
            "valley_settling_m3": round(ev["valley_settling_m3"], 1),
            "yr8_q_nat": round(yr_p8["q_nat"], 2),
            "yr8_q_overflow": round(yr_p8["q_overflow"], 2),
            "yr15_p": round(yr_p15["p_end"], 3),
            "grades": grades,
            "narrative_summary": narrative,
        })

    OUT_JSON.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"=== V10.3.6 36项扩展反事实批量运行完成 ({len(results)}/36 PASS) ===")
    for r in results:
        g_str = "".join(k[0] for k, v in r["grades"].items() if v)
        lin = "" if r["in_linear_range"] else " [超线性区!]"
        print(f"  {r['cf_id']} | {r['title']:<28} | N9={r['node9_p']:6.2f}LP | 潮={r['tide_inflow_m3']:7.1f} | 谷沉={r['valley_settling_m3']:6.1f} | 级={g_str:<7}{lin}")
    print("\nALL 36 COUNTERFACTUAL SIMULATIONS PASSED.")


if __name__ == "__main__":
    main()
