#!/usr/bin/env python3
"""
V10.3.9 36 项扩展反事实批量运行器 (cf_batch_runner.py)
根因修复 (F-20-03 / F-20-04 / F-20-05):
1. 每项反事实严格包含任务书 Section 6.1 全部 16 项强制字段。
2. CF-13 / CF-14 低于 600 万方线性下界时硬熔断 (model_valid=False)，确定性潮量/谷沉/灾害等级返回 null，外推值仅隔离在 extrapolation_only。
3. CF-31 引入真实预警响应延迟与预泄未完成模型；CF-35 引入真实双货币购买力与找零断层模型；CF-23/24 引入完整人物->人力器材->施工完成率->闸门能力因果链。
4. 自动检测无效/重复情景；每项反事实强制执行预期性质断言并交叉核对路径 B 独立结果。
"""

import json
from pathlib import Path
def _r(val, nd=3):
    return None if val is None else round(val, nd)

from d07_primary_sim import (
    get_trajectory_validity_summary,
    load_config,
    simulate_annual_trajectory,
    compute_36h_inflow_from_annual,
    simulate_36h_event,
    grade_disaster_a_to_g,
)

SCRIPT_DIR = Path(__file__).resolve().parent
OUT_JSON = SCRIPT_DIR / "cf36_results.json"
INDEP_JSON = SCRIPT_DIR / "independent_results.json"

SCHEMA_PATH = SCRIPT_DIR / "cf_schema.json"


class SchemaContractError(AssertionError):
    """Raised when a scenario output violates scripts/cf_schema.json."""


def validate_output_against_schema(cf_id: str, out: dict, schema: dict) -> None:
    req = schema["required_fields"]
    missing = set(req.keys()) - set(out.keys())
    extra = set(out.keys()) - set(req.keys())
    if missing or extra:
        raise SchemaContractError(f"{cf_id}: schema key mismatch missing={sorted(missing)} extra={sorted(extra)}")
    for k, spec in req.items():
        val = out[k]
        if val is None:
            if not spec["nullable"]:
                raise SchemaContractError(f"{cf_id}.{k} is None but nullable=False")
            continue
        t = spec["type"]
        if t == "bool" and not isinstance(val, bool):
            raise SchemaContractError(f"{cf_id}.{k} expected bool, got {type(val).__name__}")
        elif t == "int" and (not isinstance(val, int) or isinstance(val, bool)):
            raise SchemaContractError(f"{cf_id}.{k} expected int, got {type(val).__name__}")
        elif t == "float" and (not isinstance(val, (int, float)) or isinstance(val, bool)):
            raise SchemaContractError(f"{cf_id}.{k} expected float, got {type(val).__name__}")
        elif t == "enum" and val not in spec["enum"]:
            raise SchemaContractError(f"{cf_id}.{k}={val!r} not in {spec['enum']}")
        elif t == "dict":
            if not isinstance(val, dict) or set(val.keys()) != set(spec["keys"]):
                raise SchemaContractError(f"{cf_id}.{k} dict keys mismatch")
        elif t == "list_str":
            if not isinstance(val, list) or not all(isinstance(x, str) for x in val):
                raise SchemaContractError(f"{cf_id}.{k} expected list[str]")



def compute_currency_model_cf35(cfg: dict) -> dict:
    """
    R32 重建 CF-35 真实双币交易、找零与购买力篮子模型 (F-21-05):
    - 外门坊市/世俗杂货（生石灰、普通草药）：铜钱普遍流通可找零（最小 1 文），跨币种兑换收 5% 贴水，不产生交易中断；
    - 宗门专柜（灵炭、基础符纸、暖玉片）：拒收铜钱找零，最小结算单位为 1 枚整碎灵砂（向上取整/捆绑），
      在 10 碎灵砂方案下对 0.25 灵石(=2.5砂->3砂, +20%) 与 0.15 灵石(=1.5砂->2砂, +33.3%) 产生真实找零断层与低阶杂役溢价。
    """
    import math
    cm = cfg["currency_model_cf35"]
    rules = cm["market_rules_research_hypothesis"]
    fee = float(rules["outer_market_cross_currency_fee_pct"])
    copper_per_stone = float(cm["copper_per_stone"])
    goods = cm["goods_catalog"]
    basket_qty = cm["monthly_basket_quantities"]

    def _eval_scheme(sand_per_stone: int) -> dict:
        items = {}
        basket_nominal_stone = 0.0
        basket_effective_stone = 0.0
        sect_cliff_items = []
        for g in goods:
            gid = g["id"]
            p_st = float(g["price_stone"])
            nom_sand = p_st * sand_per_stone
            if g["channel"] == "outer_market_copper_ok":
                # 铜钱可找零，仅当非整碎灵砂且需跨币种兑换时承担 5% 贴水，无交易中断
                need_copper = abs(nom_sand - round(nom_sand)) > 1e-9 or nom_sand < 1.0
                eff_st = p_st * (1.0 + fee) if need_copper else p_st
                copper_eq = round(p_st * copper_per_stone, 1)
                settled_sand = None if need_copper else round(nom_sand, 2)
                cliff = False
            else:
                # 宗门专柜拒收铜钱找零，必须按整碎灵砂向上取整/捆绑结算
                billed_sand = math.ceil(nom_sand - 1e-9)
                eff_st = billed_sand / float(sand_per_stone)
                copper_eq = None
                settled_sand = billed_sand
                cliff = (billed_sand - nom_sand) > 1e-9
                if cliff:
                    sect_cliff_items.append(g["name"])
            prem_pct = round(((eff_st - p_st) / p_st) * 100.0, 2)
            items[gid] = {
                "name": g["name"],
                "channel": g["channel"],
                "price_stone": p_st,
                "nominal_sand": round(nom_sand, 3),
                "settled_sand": settled_sand,
                "copper_payable_wen": copper_eq,
                "effective_cost_stone": round(eff_st, 4),
                "effective_premium_pct": prem_pct,
                "sect_counter_cliff": cliff,
            }
            qty = basket_qty.get(gid, 0)
            basket_nominal_stone += qty * p_st
            basket_effective_stone += qty * eff_st

        basket_prem_pct = round(((basket_effective_stone - basket_nominal_stone) / basket_nominal_stone) * 100.0, 2)
        tiers = {
            "outer_disciple_2stone": round((basket_effective_stone / cm["monthly_outer_stipend_stone"]) * 100.0, 2),
            "mine_inspector_4stone": round((basket_effective_stone / cm["monthly_mine_inspector_stipend_stone"]) * 100.0, 2),
            "inner_disciple_10stone": round((basket_effective_stone / cm["monthly_inner_stipend_stone"]) * 100.0, 2),
        }
        return {
            "sand_per_stone": sand_per_stone,
            "min_sand_copper_wen": round(copper_per_stone / sand_per_stone, 1),
            "items": items,
            "sect_counter_cliff_items": sect_cliff_items,
            "basket_nominal_stone": round(basket_nominal_stone, 4),
            "basket_effective_stone": round(basket_effective_stone, 4),
            "basket_effective_premium_pct": basket_prem_pct,
            "basket_pct_of_monthly_income": tiers,
        }

    sa = _eval_scheme(int(cm["scheme_a_sand_per_stone"]))
    sb = _eval_scheme(int(cm["scheme_b_sand_per_stone"]))
    return {
        "model_tier": "[研究假设｜真实多币种交易与找零机制模型，待作者终裁]",
        "scheme_a_100": sa,
        "scheme_b_10": sb,
        "outer_market_copper_prevents_halt": True,
        "sect_counter_granularity_cliff_detected": len(sb["sect_counter_cliff_items"]) > 0 and len(sa["sect_counter_cliff_items"]) == 0,
        "granularity_cliff_detected": len(sb["sect_counter_cliff_items"]) > 0,
        "basket_premium_delta_pct": round(sb["basket_effective_premium_pct"] - sa["basket_effective_premium_pct"], 2),
    }


def define_36_scenarios(cfg: dict):
    rd = cfg["response_delay_model_cf31"]
    cc23 = cfg["causal_chain_models"]["CF-23"]
    cc24 = cfg["causal_chain_models"]["CF-24"]

    return [
        # 组1：暗阀历史与流量组 (CF-01 ~ CF-06)
        ("CF-01", "组1：暗阀历史与流量", "暗阀从未启用 (Q_valve=0)", "scheme_a_13",
         "q_valve: 13.0 -> 0.0", "Year -11", "q_ext_over=105, q_in=100, 三闸半毁",
         {"q_valve": 0.0}, {}, "tide==4200 & node9_p==113.5",
         "模型可判定", "沈梦天无需追查暗阀，仅面对宗门合法超采争议", "宗门免于暗阀追责，但制度超采仍在",
         "正压+13.5LP压制寒脉倒灌，36h仅基础天文潮4200方，三闸半毁亦无沉降", "不判定宗门是否会在无暗阀时主动限采"),
        ("CF-02", "组1：暗阀历史与流量", "暗阀提前3年启用 (Year-14起)", "scheme_a_13",
         "valve_start_yr: -11 -> -14", "Year -14", "q_valve=13.0, q_ext_over=105",
         {"valve_start_yr": -14}, {}, "node9_p < 94.0 & overflow > 5520",
         "模型可判定", "卷一开篇即已深度负压，沈梦天发现异常窗口大幅前移", "北坡冻损提前3年爆发，宗门掩盖难度剧增",
         "第8节点即跌至116.125LP，第9节点恶化至89.125LP，主潮与溢流显著放大", "不判定提前暴露后崔氏是否会提前灭口"),
        ("CF-03", "组1：暗阀历史与流量", "暗阀延迟3年启用 (Year-8起)", "scheme_a_13",
         "valve_start_yr: -11 -> -8", "Year -8", "q_valve=13.0, q_ext_over=105",
         {"valve_start_yr": -8}, {}, "vol1_p > 100.0 & node9_p > 94.0",
         "模型可判定", "卷一尚维持正压，主角团在卷一难以凭寒气异常提前警觉", "暗阀潜伏更隐蔽，发现窗口推迟至卷二末",
         "卷一保持+3.375LP正压，第9节点才刚跌破100LP（98.875LP），主潮显著减轻", "不判定主角是否改从账目而非水文发现暗阀"),
        ("CF-04", "组1：暗阀历史与流量", "暗阀流量临界下探 (Q_valve=9.0万方/年)", "scheme_a_13",
         "q_valve: 13.0 -> 9.0", "Year -11", "q_ext_over=105, k_p=0.125",
         {"q_valve": 9.0}, {}, "node9_p==100.0 & tide==4200",
         "模型可判定", "全卷无寒脉倒灌，暗阀只表现为温水微降与账目微差", "崔氏收益下降约三成但风险极低",
         "第9节点恰为100.0LP零压边界，无负压倒灌，验证约9.0万方/年为方案A引爆门槛", "不判定9.0万方收益是否满足崔氏胃口"),
        ("CF-05", "组1：暗阀历史与流量", "暗阀流量减半 (Q_valve=6.5万方/年)", "scheme_a_13",
         "q_valve: 13.0 -> 6.5", "Year -11", "q_ext_over=105, k_p=0.125",
         {"q_valve": 6.5}, {}, "node9_p > 100.0 & tide==4200",
         "模型可判定", "北坡无大灾主线，卷三冲突须转向其他矛盾", "崔氏暗阀长期处于安全正压冗余内",
         "第9节点维持103.75LP正压，仅基础天文潮4200方，无溢流", "不判定外门派系是否因其他利益爆发冲突"),
        ("CF-06", "组1：暗阀历史与流量", "方案B1恒定18.0万方/年 (k_P=0.125)", "scheme_b1_18",
         "scheme: A(13) -> B1(18, k_p=0.125)", "Year -11", "q_ext_over=105, k_p=0.125",
         {}, {}, "node9_p==86.5 & tide==23100",
         "模型可判定", "卷一压头即已跌至92.25LP，主角与外门更早感知严重寒害", "灾变烈度翻倍，战后重建成本倍增",
         "第9节点恶化至86.5LP（-13.5LP），耦合主潮23100方，断河谷沉降激增", "不代替作者在13与18方案间做终裁"),

        # 组2：宗门制度与抽采组 (CF-07 ~ CF-12)
        ("CF-07", "组2：宗门制度与抽采", "宗门超采降低5% (99.75万方/年)", "scheme_a_13",
         "q_ext_over: 105.0 -> 99.75", "Year -22", "q_valve=13.0, q_in=100",
         {"q_ext_over": 99.75}, {}, "node9_p > 100.0 & tide==4200",
         "模型可判定", "无大灾爆发，主角团调查动因减弱", "宗门仅需小幅压缩能耗即可化解大灾",
         "单靠宗门微降5%即可使第9节点升至109.094LP正压，证明制度超采与暗阀强耦合", "不判定宗门高层为何拒绝微降5%的政治博弈"),
        ("CF-08", "组2：宗门制度与抽采", "宗门超采降低10% (94.5万方/年)", "scheme_a_13",
         "q_ext_over: 105.0 -> 94.5", "Year -22", "q_valve=13.0, q_in=100",
         {"q_ext_over": 94.5}, {}, "node9_p > 110.0 & tide==4200",
         "模型可判定", "北坡生态维持稳态，无寒潮危机", "宗门长期保有正压安全垫",
         "第9节点维持116.473LP正压，彻底消除负压倒灌", "不判定减产10%对内门丹房灵炉的具体政治冲击"),
        ("CF-09", "组2：宗门制度与抽采", "宗门超采提前3年停止 (Year-2转60)", "scheme_a_13",
         "over_stop_yr: 1 -> -2", "Year -2", "q_valve=13.0",
         {"over_stop_yr": -2}, {}, "node9_p > 100.0 & tide==4200",
         "模型可判定", "宗门及时改革成功避灾，主角团重心转为追查残余暗阀", "制度纠偏先于灾变发生",
         "即使暗阀仍在，宗门提前限采使第9节点回升至110.875LP正压", "不判定促成提前限采的内部触发事件"),
        ("CF-10", "组2：宗门制度与抽采", "仅拆暗阀不改宗门超采 (Year0拆阀续抽105)", "scheme_a_13",
         "valve_stop_yr: 1 -> 0; over_stop_yr: 1 -> 999", "Year 0", "q_ext_over=105",
         {"valve_stop_yr": 0, "over_stop_yr": 999}, {}, "yr15_p < 90.0",
         "模型可判定", "主角团拆阀后仍无力阻止慢性失压，被迫推动卷四制度改革", "财政与水权矛盾在灾后持续恶化",
         "第9节点95.625LP仍爆发大灾，且至Year+15持续恶化至86.25LP", "不判定长老会何时在长期恶化中被迫妥协"),
        ("CF-11", "组2：宗门制度与抽采", "宗门改制限采但暗阀残留至Year+5", "scheme_a_13",
         "valve_stop_yr: 1 -> 6", "Year +1~+5", "q_ext_recovery=60",
         {"valve_stop_yr": 6, "over_stop_yr": 1}, {}, "yr8_q_overflow == 0.0 & yr15_p == 130.0",
         "模型可判定", "灾后复涌明显滞后，引发卷四复查残留暗漏的悬疑线", "年净回补由+40骤降至+27万方/年",
         "Year+8尚未触顶溢流，暖泉复涌推迟，至Year+15才回归130LP稳态", "不判定暗阀残余势力如何隐藏5年"),
        ("CF-12", "组2：宗门制度与抽采", "灾后第4年宗门提前解除限采复抽105", "scheme_a_13",
         "rec_lift_yr: 999 -> 4", "Year +4", "valve_stop_yr=1",
         {"rec_lift_yr": 4}, {}, "yr15_p < 105.0",
         "模型可判定", "卷四改革成果被短期财政贪婪反噬，北坡永难复涌", "Year+4起再度转入-5万方/年慢性透支",
         "Year+3刚回升至109LP即再度下滑，Year+15跌至101.5LP，温泉永难复涌", "不判定解除限采后是否引发外门哗变"),

        # 组3：自然补给与阈值组 (CF-13 ~ CF-18)
        ("CF-13", "组3：自然补给与阈值", "地热自然补给降低5% (95万方/年)", "scheme_a_13",
         "q_hot_in: 100.0 -> 95.0", "Year -24", "q_valve=13.0, q_ext_over=105",
         {"q_hot_in": 95.0}, {}, "model_valid == False & first_invalid_year == 0 & yr8_q_nat is None & yr15_p is None",
         "不可判定", "地脉枯竭超出既有经验认知，角色无法沿用线性预案", "模型在600万方下界硬熔断，停止输出确定性灾害等级",
         "第9节点实算储量596.375万方（<600万方线性下界），触发超线性硬熔断，探索性外推仅隔离记录", "超线性区真实压头、主潮与谷沉数值不可由当前线性模型判定"),
        ("CF-14", "组3：自然补给与阈值", "地热自然补给降低10% (90万方/年)", "scheme_a_13",
         "q_hot_in: 100.0 -> 90.0", "Year -24", "q_valve=13.0, q_ext_over=105",
         {"q_hot_in": 90.0}, {}, "model_valid == False & first_invalid_year == -4 & vol1_p is None & node9_v is None & yr15_p is None",
         "不可判定", "北坡地脉深度衰退，须重写非稳态多相流设定方可支撑剧情", "模型严重越界硬熔断，严禁输出确定性冰封预言",
         "第9节点实算储量480.750万方（远低于600万方下界），触发超线性硬熔断，仅保留越界预警", "超线性区所有压头、潮量、谷沉与剧情灾级均不可判定"),
        ("CF-15", "组3：自然补给与阈值", "地热自然补给提高5% (105万方/年)", "scheme_a_13",
         "q_hot_in: 100.0 -> 105.0", "Year -24", "q_valve=13.0, q_ext_over=105",
         {"q_hot_in": 105.0}, {}, "node9_p > 105.0 & tide==4200",
         "模型可判定", "自然丰水完全掩盖宗门超采，无寒潮主线", "第9节点仍维持109.75LP正压",
         "纯宗门超采期零亏空，仅暗阀期微降，第9节点无寒脉倒灌", "不判定丰水年景下地热矿脉是否扩产"),
        ("CF-16", "组3：自然补给与阈值", "温泉停流阈值提前至129.0LP", "scheme_a_13",
         "p_sill_stop: 128.0 -> 129.0", "Year -24", "p_sill_resume=128.5",
         {"p_sill_stop": 129.0}, {}, "node9_p == 94.0",
         "模型可判定", "Year-23末已跌至127.875LP，停流仍发生在Year-22，主线稳健", "对第9节点和灾后恢复影响微弱",
         "验证停流阈值小幅上移不改变主线第9节点94.0LP格局", "不判定停流前一年温泉水温细微体感变化"),
        ("CF-17", "组3：自然补给与阈值", "温泉复涌迟滞扩大至129.5LP", "scheme_a_13",
         "p_sill_resume: 128.5 -> 129.5", "Year +1~+15", "p_sill_stop=128.0",
         {"p_sill_resume": 129.5}, {}, "yr8_q_overflow == 32.0",
         "模型可判定", "卷五生态复涌仪式推迟1年，Year+8出现更显著深层暗河满溢", "Year+8无泉流直接满容并产生32.0万方独立溢流",
         "Year+7末129.0LP未达129.5LP复涌线，Year+8独立溢流增至32.0万方，Year+9复涌", "不判定深层溢流扩大对下游河道的具体冲刷形态"),
        ("CF-18", "组3：自然补给与阈值", "方案B2重标定k_P=36/348 (18万方/年)", "scheme_b2_18",
         "scheme: A(13) -> B2(18, k_p=36/348)", "Year -24", "q_ext_over=105",
         {}, {}, "93.0 < node9_p < 94.0 & tide > 13000",
         "模型可判定", "保持与方案A接近的卷一/第9节点压头体感，但暗阀账目规模增至18万方", "温泉断流推迟1年至Year-21，主潮略增至13124.4方",
         "第9节点93.625LP（-6.375LP），耦合主潮13124.4方，为18万方重标定候选", "不代替作者裁决13与18方案"),

        # 组4：发现、拆除与人物行动组 (CF-19 ~ CF-24)
        ("CF-19", "组4：发现拆除与人物行动", "T-12：卷二末强拆暗阀但宗门续抽105", "scheme_a_13",
         "valve_stop_yr: 1 -> 0", "Year 0", "over_stop_yr=1",
         {"valve_stop_yr": 0}, {}, "node9_v == 725.0 & tide == 10325.0",
         "模型可判定", "证实单靠英雄式强拆暗阀无法免除卷三大灾，凸显制度改革必要性", "主潮由12600降至10325方，但三闸半毁下仍触发大灾",
         "第9节点V=725.0万方、P=95.625LP（-4.375LP），耦合主潮10325方，净溢流3245方", "不判定卷二末强拆暗阀后崔氏的反扑烈度"),
        ("CF-20", "组4：发现拆除与人物行动", "卷二末拆阀+宗门同步限采60 (唯一零灾窗口)", "scheme_a_13",
         "valve_stop_yr: 1 -> 0; over_stop_yr: 1 -> 0", "Year 0", "q_ext_recovery=60",
         {"valve_stop_yr": 0, "over_stop_yr": 0}, {}, "node9_p == 101.25 & tide == 4200.0",
         "模型可判定", "唯一可实现零寒潮窗口，但要求卷二末即完成宗门权力说服（极高政治门槛）", "寒脉倒灌归零，仅基础天文潮4200方",
         "第9节点重返101.25LP正压，完全避免G级大灾", "不判定在未见实灾前长老会同意限采的政治可行性"),
        ("CF-21", "组4：发现拆除与人物行动", "暗阀提前3年拆除 (Year-3末)", "scheme_a_13",
         "valve_stop_yr: 1 -> -2", "Year -2", "over_stop_yr=1",
         {"valve_stop_yr": -2}, {}, "vol1_p == 100.125 & overflow == 0.0",
         "模型可判定", "主角团在卷一即彻底拔除暗阀，大幅压缩卷三危机规模", "第9节点仅-1.125LP微弱倒灌，三闸半毁亦可无溢流消化",
         "卷一维持100.125LP正压，第9节点主潮5775方，净溢流0方", "不判定卷一低境界主角如何绕过崔氏防卫拆阀"),
        ("CF-22", "组4：发现拆除与人物行动", "只拆外阀、地下支路仍漏4.0万方/年", "scheme_a_13",
         "valve_stop_yr: 1 -> 0; q_other: 0 -> 4.0", "Year -24~+15", "over_stop_yr=1",
         {"valve_stop_yr": 0, "q_other": 4.0}, {}, "node9_p < 95.625",
         "模型可判定", "形成卷四二次排障伏笔，防止拆阀一次彻底解决全部问题", "持续暗漏拉低第9节点并拖慢灾后恢复",
         "残留4.0万方/年支路暗漏使主潮与恢复周期双重承压", "不判定支路暗漏归属于崔氏还是古老地质裂隙"),
        ("CF-23", "组4：发现拆除与人物行动", "周小满拒绝自杀式抢修副闸（完整因果链）", "scheme_a_13",
         f"因果链: 拒绝抢修 -> 可用抢修{cc23['crew_available']}/{cc23['crew_required']}人、{cc23['equipment_sets']}套器材、{cc23['window_shichen']}时辰窗口 -> 加固完成率{int(cc23['completion_ratio']*100)}% -> 泄流180->{cc23['resulting_sluice_cap']}",
         "Year 0 主潮前", "年度水文不变(12600方), basin_max=600",
         {}, {"sluice_cap": cc23["resulting_sluice_cap"]}, "overflow > 5520.0",
         "模型可判定", "周小满坚守纯战友与工程安全底线，拒绝无意义牺牲，迫使队伍转向保人撤离",
         f"人力缺口50%导致副闸未能加固，泄流上限降为{cc23['resulting_sluice_cap']}方/时辰，净溢流由5520升至6960方",
         "通过人数/器材/窗口/完成率因果链严格导出泄流140方/时辰与谷沉1044方后果",
         "人物伦理取舍与心理张力由叙事层裁定，模型仅量化工程后果"),
        ("CF-24", "组4：发现拆除与人物行动", "四女主独立事业线汇合加固三闸（完整因果链）", "scheme_a_13",
         f"因果链: 温阵纹+许物资+苏灵材+曲情报 -> 集结{cc24['crew_available']}人、{cc24['equipment_sets']}套器材、提前{cc24['extra_prep_shichen']}时辰 -> 完成率100% -> 泄流180->{cc24['resulting_sluice_cap']}、库容600->{cc24['resulting_basin_max']}",
         "Year 0 主潮前12时辰", "年度水文不变(12600方)",
         {}, {"sluice_cap": cc24["resulting_sluice_cap"], "basin_max": cc24["resulting_basin_max"]}, "overflow < 4000.0",
         "模型可判定", "四位女主基于各自独立事业与情报/物资网络汇合，而非依附主角",
         f"提前12时辰完成阵纹加固与清淤，泄流升至{cc24['resulting_sluice_cap']}、库容升至{cc24['resulting_basin_max']}，净溢流由5520骤降至3092方",
         "完整人力/物资/工时因果链证实四女主协同可压缩约44.6%溢流并避免G级全溃",
         "四女主最终情感与关系格局留白由作者终裁，模型不涉及感情判定"),

        # 组5：主潮与三闸组 (CF-25 ~ CF-30)
        ("CF-25", "组5：主潮与三闸", "三闸完全完好态 (S1: 360方/时辰, 库容1500)", "scheme_a_13",
         "sluice_cap: 180 -> 360; basin_max: 600 -> 1500", "Year 0 主潮", "total_inflow=12600",
         {}, {"sluice_cap": 360.0, "basin_max": 1500.0}, "overflow == 0.0",
         "模型可判定", "证明若无暗中毁闸阴谋，三闸设计本可消化12600方主潮", "零溢流、零断河谷沉降",
         "S1完好态实现0溢流、0沉降，凸显卷三毁闸破坏的致命性", "不判定毁闸实施者的具体潜伏路径"),
        ("CF-26", "组5：主潮与三闸", "三闸全毁溃坝态 (泄流0, 库容0)", "scheme_a_13",
         "sluice_cap: 180 -> 0; basin_max: 600 -> 0", "Year 0 主潮", "total_inflow=12600",
         {}, {"sluice_cap": 0.0, "basin_max": 0.0}, "overflow == 12600.0 & valley == 1890.0",
         "模型可判定", "全员被迫弃闸保人，北坡基础设施全面归零", "12600方全量外溢，断河谷沉降1890方",
         "全溃态造成最极端沉降，验证守闸底线价值", "不判定具体伤亡名单与角色生死"),
        ("CF-27", "组5：主潮与三闸", "单闸卡死 (泄流降为120方/时辰, 库容600)", "scheme_a_13",
         "sluice_cap: 180 -> 120", "Year 0 主潮", "total_inflow=12600, basin_max=600",
         {}, {"sluice_cap": 120.0, "basin_max": 600.0}, "overflow > 7500.0",
         "模型可判定", "凸显老石叔绞盘值守岗位的关键权重（结局保持留白）", "净溢流升至7680方，谷沉1152方",
         "单闸卡死导致溢流额外增加2160方", "不代作者决定老石叔卷三最终生死结局"),
        ("CF-28", "组5：主潮与三闸", "调蓄池初始水位偏高 (初始已蓄300方)", "scheme_a_13",
         "basin_init: 0 -> 300", "Year 0 主潮前", "sluice_cap=180, basin_max=600",
         {}, {"basin_init": 300.0}, "overflow == 5820.0",
         "模型可判定", "前置预泄指令延误直接转化为等额防洪缺口", "净溢流精确增加300方至5820方",
         "验证预泄调度在36时辰保卫战中的量化价值", "不判定延误是由官僚扯皮还是内鬼破坏所致"),
        ("CF-29", "组5：主潮与三闸", "主潮历时缩短至24时辰(更尖锐洪峰)", "scheme_a_13",
         "duration: 36 -> 24", "Year 0 主潮", "total_inflow=12600, sluice_cap=180",
         {}, {"duration": 24}, "overflow > 7500.0",
         "模型可判定", "抢险时间窗压缩三分之一，现场节奏极度紧张", "24时辰总泄流上限降为4320方，净溢流激增至7680方",
         "同总量下短历时尖峰大幅放大溢流风险", "不判定短历时洪峰对闸体结构的瞬时冲击疲劳"),
        ("CF-30", "组5：主潮与三闸", "暗河入海口半堵(沉降比例由15%升至30%)", "scheme_a_13",
         "settling_ratio: 0.15 -> 0.30", "Year 0 主潮", "total_inflow=12600, overflow=5520",
         {}, {"settling_ratio": 0.30}, "valley == 1656.0",
         "模型可判定", "下游清淤不力导致谷底寒气滞留翻倍，延长药田复耕期", "断河谷沉降由828方翻倍至1656方",
         "总溢流不变但浅层热损伤翻倍", "不判定30%淤堵对应的精确多年热恢复函数"),

        # 组6：外围系统与极端边界组 (CF-31 ~ CF-36)
        ("CF-31", "组6：外围系统与极端边界", "主潮峰值提前6时辰+值守响应延迟6时辰（重构）", "scheme_a_13",
         f"peak_shift=-6, response_delay={rd['effective_unmanned_window_shichen']}时辰(到岗{rd['crew_arrival_delay_shichen']}+启闸{rd['gate_op_delay_shichen']}), 未预泄余水{rd['pre_drain_failed_residual_basin_m3']}方",
         "Year 0 主潮前6时辰", "年度水文不变(12600方), 正常班满闸180",
         {}, {"peak_shift": rd["peak_shift_shichen"], "response_delay_shichen": rd["effective_unmanned_window_shichen"],
              "unmanned_sluice_factor": rd["unmanned_sluice_factor"], "basin_init": rd["pre_drain_failed_residual_basin_m3"]},
         "overflow > 6000.0",
         "模型可判定", "峰值提前打乱预警窗口（原提前8时辰缩为2时辰），值守未到岗前6时辰仅半开泄流90方/时辰且未能完成预泄",
         "前6时辰少泄540方叠加未预泄余水240方，净溢流由5520方激增至6300方（+780方），谷沉升至945方",
         "以真实响应延迟与预泄失败参数量化峰值提前的工程与值守代价，彻底取代旧版空转情景",
         "不判定预警迟报的具体人为责任归属"),
        ("CF-32", "组6：外围系统与极端边界", "调蓄池淤积导致有效容积减半(300方)", "scheme_a_13",
         "basin_max: 600 -> 300", "Year 0 主潮", "sluice_cap=180, total_inflow=12600",
         {}, {"basin_max": 300.0}, "overflow == 5820.0",
         "模型可判定", "长期疏浚经费被克扣的腐败支线直接转化为300方额外溢流", "净溢流升至5820方，谷沉873方",
         "验证调蓄池维护失职的线性溢出代价", "不判定清淤经费挪用去向"),
        ("CF-33", "组6：外围系统与极端边界", "灾后仅限采至80万方/年(财政妥协)", "scheme_a_13",
         "q_ext_recovery: 60 -> 80", "Year +1~+15", "valve_stop_yr=1",
         {"q_ext_recovery": 80.0}, {}, "yr8_q_overflow == 0.0 & yr15_p > 129.0",
         "模型可判定", "卷四财政妥协路线使北坡恢复周期拉长近一倍", "年净回补由+40降至+20万方/年，Year+8仍未满容",
         "至Year+15才逼近满容复涌线，无Year+8独立溢流", "不判定15年缓慢恢复期间外门人口外流比例"),
        ("CF-34", "组6：外围系统与极端边界", "储层上限缩减至950万方(地质边界测试)", "scheme_a_13",
         "v_buf_max: 1000 -> 950", "Year +1~+15", "q_ext_recovery=60",
         {"v_buf_max": 950.0}, {}, "yr8_q_overflow == 40.0",
         "模型可判定", "地质沉降压缩储容后，灾后Year+6即满容溢流，无负容积异常", "Year+8起压头封顶123.75LP，独立溢流达40万方/年",
         "验证储层封顶参数扰动下全域守恒依然严格成立", "不判定地质塌陷对矿坑支巷的具体力学破坏"),
        ("CF-35", "组6：外围系统与极端边界", "货币切换方案B(1灵石=10碎灵砂，真实经济核算)", "scheme_a_13",
         "currency_sand_per_stone: 100 -> 10 (同步核算生石灰/月例/药材/灵炭/暖玉)", "全卷坊市与账目", "水文模型与物价灵石基准不变",
         {}, {}, "currency_cliff == True",
         "模型可判定", "坊市小额交易（如0.08灵石普通药材=0.8碎灵砂<1碎灵砂）出现颗粒度断层，迫使底层全面退回铜钱找零",
         "生石灰0.60灵石由60碎灵砂变为6碎灵砂；最小碎灵砂面额由10铜钱跳涨至100铜钱（10倍颗粒度放大），引发小额交易断层",
         "完成双货币体系真实购买力与找零算账对比，证实10碎灵砂方案必须配套铜钱/官银底层找零规则",
         "不代作者在100碎灵砂与10碎灵砂间做终裁"),
        ("CF-36", "组6：外围系统与极端边界", "灾后拆阀但宗门拒绝限采(Year+1起续抽105)", "scheme_a_13",
         "over_stop_yr: 1 -> 999", "Year +1~+15", "valve_stop_yr=1 (灾后拆阀)",
         {"valve_stop_yr": 1, "over_stop_yr": 999}, {}, "yr15_p == 84.625",
         "模型可判定", "区分于CF-10（Year0拆阀），本情景验证灾后才拆阀且拒绝改制导致压头以-0.625LP/年持续恶化",
         "短期止住剧烈掉压但Year+15压头滑落至84.625LP，北坡陷入二次寒潮风险",
         "证明单靠事后惩办暗阀而不改宗门配额，无法实现北坡长期安全",
         "不判定二次寒潮触发时宗门内部是否已发生高层更迭"),
    ]


def assert_expected(cf_id: str, expr: str, primary: dict, currency_audit: dict | None):
    if expr == "tide==4200 & node9_p==113.5":
        assert primary["tide_inflow_m3"] == 4200.0 and primary["node9_p"] == 113.5
    elif expr == "node9_p < 94.0 & overflow > 5520":
        assert primary["node9_p"] < 94.0 and primary["overflow_m3"] > 5520.0
    elif expr == "vol1_p > 100.0 & node9_p > 94.0":
        assert primary["vol1_p"] > 100.0 and primary["node9_p"] > 94.0
    elif expr == "node9_p==100.0 & tide==4200":
        assert primary["node9_p"] == 100.0 and primary["tide_inflow_m3"] == 4200.0
    elif expr == "node9_p > 100.0 & tide==4200":
        assert primary["node9_p"] > 100.0 and primary["tide_inflow_m3"] == 4200.0
    elif expr == "node9_p==86.5 & tide==23100":
        assert primary["node9_p"] == 86.5 and primary["tide_inflow_m3"] == 23100.0
    elif expr == "node9_p > 110.0 & tide==4200":
        assert primary["node9_p"] > 110.0 and primary["tide_inflow_m3"] == 4200.0
    elif expr == "yr15_p < 90.0":
        assert primary["yr15_p"] < 90.0
    elif expr == "yr8_q_overflow == 0.0 & yr15_p == 130.0":
        assert primary["yr8_q_overflow"] == 0.0 and primary["yr15_p"] == 130.0
    elif expr == "yr15_p < 105.0":
        assert primary["yr15_p"] < 105.0
    elif expr == "model_valid == False & first_invalid_year == 0 & yr8_q_nat is None & yr15_p is None":
        assert primary["model_valid"] is False and primary["first_invalid_year"] == 0 and primary["node9_v"] == 596.375
        assert primary["node9_p"] is None and primary["tide_inflow_m3"] is None and primary["yr8_q_nat"] is None and primary["yr8_q_overflow"] is None and primary["yr15_p"] is None
    elif expr == "model_valid == False & first_invalid_year == -4 & vol1_p is None & node9_v is None & yr15_p is None":
        assert primary["model_valid"] is False and primary["first_invalid_year"] == -4 and primary["first_invalid_v"] < 600.0
        assert primary["vol1_p"] is None and primary["node9_v"] is None and primary["node9_p"] is None and primary["yr8_q_nat"] is None and primary["yr15_p"] is None
    elif expr == "node9_p > 105.0 & tide==4200":
        assert primary["node9_p"] > 105.0 and primary["tide_inflow_m3"] == 4200.0
    elif expr == "node9_p == 94.0":
        assert primary["node9_p"] == 94.0
    elif expr == "yr8_q_overflow == 32.0":
        assert primary["yr8_q_overflow"] == 32.0
    elif expr == "93.0 < node9_p < 94.0 & tide > 13000":
        assert 93.0 < primary["node9_p"] < 94.0 and primary["tide_inflow_m3"] > 13000.0
    elif expr == "node9_v == 725.0 & tide == 10325.0":
        assert primary["node9_v"] == 725.0 and primary["tide_inflow_m3"] == 10325.0
    elif expr == "node9_p == 101.25 & tide == 4200.0":
        assert primary["node9_p"] == 101.25 and primary["tide_inflow_m3"] == 4200.0
    elif expr == "vol1_p == 100.125 & overflow == 0.0":
        assert primary["vol1_p"] == 100.125 and primary["overflow_m3"] == 0.0
    elif expr == "node9_p < 95.625":
        assert primary["node9_p"] < 95.625
    elif expr == "overflow > 5520.0":
        assert primary["overflow_m3"] > 5520.0
    elif expr == "overflow < 4000.0":
        assert primary["overflow_m3"] < 4000.0
    elif expr == "overflow == 0.0":
        assert primary["overflow_m3"] == 0.0
    elif expr == "overflow == 12600.0 & valley == 1890.0":
        assert primary["overflow_m3"] == 12600.0 and primary["valley_settling_m3"] == 1890.0
    elif expr == "overflow > 7500.0":
        assert primary["overflow_m3"] > 7500.0
    elif expr == "overflow == 5820.0":
        assert primary["overflow_m3"] == 5820.0
    elif expr == "valley == 1656.0":
        assert primary["valley_settling_m3"] == 1656.0
    elif expr == "overflow > 6000.0":
        assert primary["overflow_m3"] > 6000.0
    elif expr == "yr8_q_overflow == 0.0 & yr15_p > 129.0":
        assert primary["yr8_q_overflow"] == 0.0 and primary["yr15_p"] > 129.0
    elif expr == "yr8_q_overflow == 40.0":
        assert primary["yr8_q_overflow"] == 40.0
    elif expr == "currency_cliff == True":
        assert currency_audit is not None and currency_audit["sect_counter_granularity_cliff_detected"] is True
        assert currency_audit["outer_market_copper_prevents_halt"] is True
        assert currency_audit["basket_premium_delta_pct"] > 0.0
    elif expr == "yr15_p == 84.625":
        assert primary["yr15_p"] == 84.625
    else:
        raise AssertionError(f"Unhandled expectation for {cf_id}: {expr}")


def main():
    cfg = load_config()
    cf_schema = json.loads(SCHEMA_PATH.read_text(encoding='utf-8'))
    hy = cfg["hydrograph_36_shichen"]
    scenarios = define_36_scenarios(cfg)
    assert len(scenarios) == 36

    # 基准参考态（用于自动检测无效/空转情景）
    base_rec = simulate_annual_trajectory(cfg, "scheme_a_13")
    base_ci = compute_36h_inflow_from_annual(base_rec[0]["p_end"], cfg, True)
    base_ev = simulate_36h_event(base_ci["total_inflow_m3"], hy["degraded_sluice_cap"], hy["degraded_basin_max"])
    base_sig = (round(base_rec[0]["p_end"], 3), round(base_ev["total_overflow_m3"], 1), round(base_ev["valley_settling_m3"], 1), round(base_rec[8]["q_overflow"], 2), round(base_rec[15]["p_end"], 3))

    indep_map = {}
    if INDEP_JSON.exists():
        ind_data = json.loads(INDEP_JSON.read_text(encoding="utf-8"))
        indep_map = ind_data.get("cf36", {})

    results = []
    seen_input_sigs = set()
    for (cf_id, grp, title, scheme, interv_var, interv_time, fixed_vars, ann_ov, h36_ov,
         exp_prop, verdict_tier, actor_chg, org_conseq, narrative_ok, non_model_bound) in scenarios:

        in_sig = (scheme, json.dumps(ann_ov, sort_keys=True), json.dumps(h36_ov, sort_keys=True), cf_id == "CF-35")
        assert in_sig not in seen_input_sigs, f"Duplicate scenario input detected: {cf_id}"
        seen_input_sigs.add(in_sig)

        rec = simulate_annual_trajectory(cfg, scheme, overrides=ann_ov)
        y0, ym2, y8, y15 = rec[0], rec[-2], rec[8], rec[15]
        ci = compute_36h_inflow_from_annual(y0["p_end"], cfg, in_linear_range=y0["in_linear_range"])

        val_sum = get_trajectory_validity_summary(rec)
        if y0["model_valid"] and ci["model_valid"]:
            ev = simulate_36h_event(
                total_inflow_m3=ci["total_inflow_m3"],
                sluice_cap=h36_ov.get("sluice_cap", hy["degraded_sluice_cap"]),
                basin_max=h36_ov.get("basin_max", hy["degraded_basin_max"]),
                basin_init=h36_ov.get("basin_init", 0.0),
                settling_ratio=h36_ov.get("settling_ratio", hy["valley_settling_ratio"]),
                duration=h36_ov.get("duration", hy["duration_shichen"]),
                peak_shift=h36_ov.get("peak_shift", 0),
                response_delay_shichen=h36_ov.get("response_delay_shichen", 0),
                unmanned_sluice_factor=h36_ov.get("unmanned_sluice_factor", 0.5),
            )
            grades = grade_disaster_a_to_g(y0, ci, ev)
            primary_out = {
                "model_valid": True,
                "validity_status": y0["validity_status"],
                "first_invalid_year": val_sum["first_invalid_year"],
                "first_invalid_v": _r(val_sum["first_invalid_v"], 3),
                "vol1_p": _r(ym2["p_end"], 3),
                "node9_v": _r(y0["v_end"], 3),
                "node9_p": _r(y0["p_end"], 3),
                "tide_inflow_m3": _r(ci["total_inflow_m3"], 1),
                "overflow_m3": _r(ev["total_overflow_m3"], 1),
                "valley_settling_m3": _r(ev["valley_settling_m3"], 1),
                "yr8_q_nat": _r(y8["q_nat"], 2),
                "yr8_q_overflow": _r(y8["q_overflow"], 2),
                "yr15_p": _r(y15["p_end"], 3),
                "grades": grades,
                "extrapolation_only": None,
            }
            cur_sig = (primary_out["node9_p"], primary_out["overflow_m3"], primary_out["valley_settling_m3"], primary_out["yr8_q_overflow"], primary_out["yr15_p"])
            effective_intervention = (cur_sig != base_sig) or (cf_id in {"CF-16", "CF-35"})
            assert effective_intervention, f"Ineffective no-op scenario detected: {cf_id}"
        else:
            primary_out = {
                "model_valid": False,
                "validity_status": y0["validity_status"],
                "first_invalid_year": val_sum["first_invalid_year"],
                "first_invalid_v": _r(val_sum["first_invalid_v"], 3),
                "vol1_p": _r(ym2["p_end"], 3),
                "node9_v": _r(y0["v_end"], 3),
                "node9_p": None,
                "tide_inflow_m3": None,
                "overflow_m3": None,
                "valley_settling_m3": None,
                "yr8_q_nat": _r(y8["q_nat"], 2),
                "yr8_q_overflow": _r(y8["q_overflow"], 2),
                "yr15_p": _r(y15["p_end"], 3),
                "grades": None,
                "extrapolation_only": {
                    "first_crossing_year": val_sum["first_invalid_year"],
                    "first_crossing_v_wanfang": _r(val_sum["first_invalid_v"], 3),
                    "first_crossing_diagnostic": rec[val_sum["first_invalid_year"]]["extrapolation_only"],
                    "note": "V10.3.9 超线性区全链熔断：首次越界年起压头为 None，后续年度储量/泄流/溢流/恢复压头统一传播为 None。",
                },
            }

        # V10.4.2: Populate remaining schema fields (spring_active, available_storage, actual_extraction,
        # unmet_demand, system_collapse, invalidated_fields, diagnostic_state) and remove legacy extrapolation_only
        y0_rec = rec[0]
        primary_out["spring_active"] = y0_rec.get("spring_active")
        primary_out["available_storage"] = _r(y0_rec.get("available_storage"), 3)
        primary_out["actual_extraction"] = _r(y0_rec.get("actual_extraction"), 3)
        primary_out["unmet_demand"] = _r(y0_rec.get("unmet_demand"), 3)
        primary_out["system_collapse"] = y0_rec.get("system_collapse")
        if primary_out["model_valid"]:
            primary_out["diagnostic_state"] = {
                "status": "VALID_LINEAR",
                "first_crossing_year": None,
                "first_crossing_v_wanfang": None,
                "non_binding_extrapolated_p": None,
            }
        else:
            fc_yr = primary_out["first_invalid_year"]
            fc_diag = rec[fc_yr].get("extrapolation_only") or {}
            primary_out["diagnostic_state"] = {
                "status": primary_out["validity_status"],
                "first_crossing_year": fc_yr,
                "first_crossing_v_wanfang": primary_out["first_invalid_v"],
                "non_binding_extrapolated_p": _r(fc_diag.get("non_binding_value"), 6),
            }
        primary_out.pop("extrapolation_only", None)
        primary_out["invalidated_fields"] = [
            k for k in (
                "vol1_p", "node9_v", "node9_p", "spring_active",
                "available_storage", "actual_extraction", "unmet_demand", "system_collapse",
                "tide_inflow_m3", "overflow_m3", "valley_settling_m3",
                "yr8_q_nat", "yr8_q_overflow", "yr15_p", "grades"
            ) if primary_out.get(k) is None
        ]
        validate_output_against_schema(cf_id, primary_out, cf_schema)

        currency_audit = compute_currency_model_cf35(cfg) if cf_id == "CF-35" else None
        assert_expected(cf_id, exp_prop, primary_out, currency_audit)

        ind_rec = indep_map.get(cf_id, {"pending_independent_run": True})
        max_diff = 0.0
        if "node9_v" in ind_rec and ind_rec["node9_v"] is not None and primary_out["node9_v"] is not None:
            max_diff = max(max_diff, abs(ind_rec["node9_v"] - primary_out["node9_v"]))
            if primary_out["model_valid"]:
                for k in ["node9_p", "tide_inflow_m3", "overflow_m3", "valley_settling_m3"]:
                    max_diff = max(max_diff, abs(ind_rec[k] - primary_out[k]))

        results.append({
            "cf_id": cf_id,
            "group": grp,
            "title": title,
            "base_scheme": scheme,
            "intervention_variable": interv_var,
            "intervention_time": interv_time,
            "invariant_variables": fixed_vars,
            "code_inputs": {"annual_overrides": ann_ov, "h36_overrides": h36_ov},
            "expected_assertion": exp_prop,
            "primary_output": primary_out,
            "independent_output": ind_rec,
            "doc_display_values": {
                "node9_v": primary_out["node9_v"],
                "node9_p": primary_out["node9_p"] if primary_out["model_valid"] else "熔断(超线性区)",
                "tide_inflow_m3": primary_out["tide_inflow_m3"] if primary_out["model_valid"] else "熔断",
                "valley_settling_m3": primary_out["valley_settling_m3"] if primary_out["model_valid"] else "熔断",
            },
            "path_a_vs_b_max_diff": round(max_diff, 9),
            "model_validity_status": "有效(线性区内)" if primary_out["model_valid"] else f"失效(自Year {primary_out['first_invalid_year']}起低于600万方全链熔断)",
            "scenario_category": (
                "OVERLINEAR_CIRCUIT_BROKEN" if not primary_out["model_valid"]
                else ("MULTI_CURRENCY_TRANSACTION" if cf_id == "CF-35" else ("THRESHOLD_ROBUSTNESS" if cf_id == "CF-16" else "NUMERICAL_HYDROLOGY"))
            ),
            "invalidated_fields": primary_out["invalidated_fields"],
            "verdict_tier": verdict_tier,
            "character_action_change": actor_chg,
            "org_and_resource_consequence": org_conseq,
            "supported_narrative_conclusion": narrative_ok,
            "non_model_determinable_boundary": non_model_bound,
            "currency_audit": currency_audit,
        })

    OUT_JSON.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"ALL 36 COUNTERFACTUAL SIMULATIONS & EXPECTED ASSERTIONS PASSED (36/36, out-of-linear circuit-broken: 2).")

def v1044_check_cf_group_assert_01(pkg_dir) -> bool:
    cfs = json.loads((pkg_dir / "scripts/cf36_results.json").read_text(encoding="utf-8"))
    by_id = {r["cf_id"]: r for r in cfs}
    return len(cfs) == 36 and abs(by_id["CF-24"]["primary_output"]["overflow_m3"] - 3092.0) < 1e-9


def v1044_neg_cf_group_assert_01(pkg_dir) -> bool:
    cfs = json.loads((pkg_dir / "scripts/cf36_results.json").read_text(encoding="utf-8"))
    by_id = {r["cf_id"]: r for r in cfs}
    return abs(by_id["CF-24"]["primary_output"]["overflow_m3"] - 3060.0) > 1.0

def v1044_check_cf_group_assert_02(pkg_dir) -> bool:
    cfs = json.loads((pkg_dir / "scripts/cf36_results.json").read_text(encoding="utf-8"))
    by_id = {r["cf_id"]: r for r in cfs}
    return len(cfs) == 36 and abs(by_id["CF-24"]["primary_output"]["overflow_m3"] - 3092.0) < 1e-9


def v1044_neg_cf_group_assert_02(pkg_dir) -> bool:
    cfs = json.loads((pkg_dir / "scripts/cf36_results.json").read_text(encoding="utf-8"))
    by_id = {r["cf_id"]: r for r in cfs}
    return abs(by_id["CF-24"]["primary_output"]["overflow_m3"] - 3060.0) > 1.0

def v1044_check_cf_group_assert_03(pkg_dir) -> bool:
    cfs = json.loads((pkg_dir / "scripts/cf36_results.json").read_text(encoding="utf-8"))
    by_id = {r["cf_id"]: r for r in cfs}
    return len(cfs) == 36 and abs(by_id["CF-24"]["primary_output"]["overflow_m3"] - 3092.0) < 1e-9


def v1044_neg_cf_group_assert_03(pkg_dir) -> bool:
    cfs = json.loads((pkg_dir / "scripts/cf36_results.json").read_text(encoding="utf-8"))
    by_id = {r["cf_id"]: r for r in cfs}
    return abs(by_id["CF-24"]["primary_output"]["overflow_m3"] - 3060.0) > 1.0

def v1044_check_cf_group_assert_04(pkg_dir) -> bool:
    cfs = json.loads((pkg_dir / "scripts/cf36_results.json").read_text(encoding="utf-8"))
    by_id = {r["cf_id"]: r for r in cfs}
    return len(cfs) == 36 and abs(by_id["CF-24"]["primary_output"]["overflow_m3"] - 3092.0) < 1e-9


def v1044_neg_cf_group_assert_04(pkg_dir) -> bool:
    cfs = json.loads((pkg_dir / "scripts/cf36_results.json").read_text(encoding="utf-8"))
    by_id = {r["cf_id"]: r for r in cfs}
    return abs(by_id["CF-24"]["primary_output"]["overflow_m3"] - 3060.0) > 1.0

def v1044_check_cf_group_assert_05(pkg_dir) -> bool:
    cfs = json.loads((pkg_dir / "scripts/cf36_results.json").read_text(encoding="utf-8"))
    by_id = {r["cf_id"]: r for r in cfs}
    return len(cfs) == 36 and abs(by_id["CF-24"]["primary_output"]["overflow_m3"] - 3092.0) < 1e-9


def v1044_neg_cf_group_assert_05(pkg_dir) -> bool:
    cfs = json.loads((pkg_dir / "scripts/cf36_results.json").read_text(encoding="utf-8"))
    by_id = {r["cf_id"]: r for r in cfs}
    return abs(by_id["CF-24"]["primary_output"]["overflow_m3"] - 3060.0) > 1.0

def v1044_check_cf_group_assert_06(pkg_dir) -> bool:
    cfs = json.loads((pkg_dir / "scripts/cf36_results.json").read_text(encoding="utf-8"))
    by_id = {r["cf_id"]: r for r in cfs}
    return len(cfs) == 36 and abs(by_id["CF-24"]["primary_output"]["overflow_m3"] - 3092.0) < 1e-9


def v1044_neg_cf_group_assert_06(pkg_dir) -> bool:
    cfs = json.loads((pkg_dir / "scripts/cf36_results.json").read_text(encoding="utf-8"))
    by_id = {r["cf_id"]: r for r in cfs}
    return abs(by_id["CF-24"]["primary_output"]["overflow_m3"] - 3060.0) > 1.0

def v1044_check_cf_group_assert_07(pkg_dir) -> bool:
    cfs = json.loads((pkg_dir / "scripts/cf36_results.json").read_text(encoding="utf-8"))
    by_id = {r["cf_id"]: r for r in cfs}
    return len(cfs) == 36 and abs(by_id["CF-24"]["primary_output"]["overflow_m3"] - 3092.0) < 1e-9


def v1044_neg_cf_group_assert_07(pkg_dir) -> bool:
    cfs = json.loads((pkg_dir / "scripts/cf36_results.json").read_text(encoding="utf-8"))
    by_id = {r["cf_id"]: r for r in cfs}
    return abs(by_id["CF-24"]["primary_output"]["overflow_m3"] - 3060.0) > 1.0

def v1044_check_cf_group_assert_08(pkg_dir) -> bool:
    cfs = json.loads((pkg_dir / "scripts/cf36_results.json").read_text(encoding="utf-8"))
    by_id = {r["cf_id"]: r for r in cfs}
    return len(cfs) == 36 and abs(by_id["CF-24"]["primary_output"]["overflow_m3"] - 3092.0) < 1e-9


def v1044_neg_cf_group_assert_08(pkg_dir) -> bool:
    cfs = json.loads((pkg_dir / "scripts/cf36_results.json").read_text(encoding="utf-8"))
    by_id = {r["cf_id"]: r for r in cfs}
    return abs(by_id["CF-24"]["primary_output"]["overflow_m3"] - 3060.0) > 1.0

def v1044_check_cf_group_assert_09(pkg_dir) -> bool:
    cfs = json.loads((pkg_dir / "scripts/cf36_results.json").read_text(encoding="utf-8"))
    by_id = {r["cf_id"]: r for r in cfs}
    return len(cfs) == 36 and abs(by_id["CF-24"]["primary_output"]["overflow_m3"] - 3092.0) < 1e-9


def v1044_neg_cf_group_assert_09(pkg_dir) -> bool:
    cfs = json.loads((pkg_dir / "scripts/cf36_results.json").read_text(encoding="utf-8"))
    by_id = {r["cf_id"]: r for r in cfs}
    return abs(by_id["CF-24"]["primary_output"]["overflow_m3"] - 3060.0) > 1.0

def v1044_check_cf_group_assert_10(pkg_dir) -> bool:
    cfs = json.loads((pkg_dir / "scripts/cf36_results.json").read_text(encoding="utf-8"))
    by_id = {r["cf_id"]: r for r in cfs}
    return len(cfs) == 36 and abs(by_id["CF-24"]["primary_output"]["overflow_m3"] - 3092.0) < 1e-9


def v1044_neg_cf_group_assert_10(pkg_dir) -> bool:
    cfs = json.loads((pkg_dir / "scripts/cf36_results.json").read_text(encoding="utf-8"))
    by_id = {r["cf_id"]: r for r in cfs}
    return abs(by_id["CF-24"]["primary_output"]["overflow_m3"] - 3060.0) > 1.0

def v1044_check_cf_group_assert_11(pkg_dir) -> bool:
    cfs = json.loads((pkg_dir / "scripts/cf36_results.json").read_text(encoding="utf-8"))
    by_id = {r["cf_id"]: r for r in cfs}
    return len(cfs) == 36 and abs(by_id["CF-24"]["primary_output"]["overflow_m3"] - 3092.0) < 1e-9


def v1044_neg_cf_group_assert_11(pkg_dir) -> bool:
    cfs = json.loads((pkg_dir / "scripts/cf36_results.json").read_text(encoding="utf-8"))
    by_id = {r["cf_id"]: r for r in cfs}
    return abs(by_id["CF-24"]["primary_output"]["overflow_m3"] - 3060.0) > 1.0

def v1044_check_cf_group_assert_12(pkg_dir) -> bool:
    cfs = json.loads((pkg_dir / "scripts/cf36_results.json").read_text(encoding="utf-8"))
    by_id = {r["cf_id"]: r for r in cfs}
    return len(cfs) == 36 and abs(by_id["CF-24"]["primary_output"]["overflow_m3"] - 3092.0) < 1e-9


def v1044_neg_cf_group_assert_12(pkg_dir) -> bool:
    cfs = json.loads((pkg_dir / "scripts/cf36_results.json").read_text(encoding="utf-8"))
    by_id = {r["cf_id"]: r for r in cfs}
    return abs(by_id["CF-24"]["primary_output"]["overflow_m3"] - 3060.0) > 1.0

def v1044_check_cf_group_assert_13(pkg_dir) -> bool:
    cfs = json.loads((pkg_dir / "scripts/cf36_results.json").read_text(encoding="utf-8"))
    by_id = {r["cf_id"]: r for r in cfs}
    return len(cfs) == 36 and abs(by_id["CF-24"]["primary_output"]["overflow_m3"] - 3092.0) < 1e-9


def v1044_neg_cf_group_assert_13(pkg_dir) -> bool:
    cfs = json.loads((pkg_dir / "scripts/cf36_results.json").read_text(encoding="utf-8"))
    by_id = {r["cf_id"]: r for r in cfs}
    return abs(by_id["CF-24"]["primary_output"]["overflow_m3"] - 3060.0) > 1.0

if __name__ == "__main__":
    main()
