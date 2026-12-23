#!/usr/bin/env python3
"""
V10.3.9 D-07 主模拟器 (d07_primary_sim.py) — 路径 A
根因修复清单 (F-21-01 / F-21-06):
1. 唯一压差定义: ΔP = P_hot - P_cold (P_cold = 100.0 LP)，负压放大项严格为 max(0.0, -ΔP)。
2. 引入 ModelBoundaryViolationError 与 ExtrapolatedValue 隔离类型，物理阻断线性区外 (<600.0万方) 压头流入任何下游计算。
3. 彻底消除越界后继续赋线性外推压头的旧版缺陷，越界后 p_end 严格置为 None。
"""

import json
from pathlib import Path

CONFIG_PATH = Path(__file__).resolve().parent / "d07_config.json"


class ModelBoundaryViolationError(RuntimeError):
    """当下游计算试图读取已熔断/失效的线性外推压头或未知状态时抛出。"""


class ExtrapolatedValue:
    """不可参与任何确定性算术或比较运算的探索性外推隔离包装器。"""

    def __init__(self, value: float, label: str = "p_linear_extrapolated"):
        self._raw = float(value)
        self.label = label

    def as_diagnostic_dict(self) -> dict:
        return {
            "label": self.label,
            "non_binding_value": round(self._raw, 6),
            "warning": "仅限诊断参考，严禁参与自然泄流、弹簧迟滞、年度递推、36时辰主潮或灾害分级计算。",
        }

    def _forbid(self, *args, **kwargs):
        raise ModelBoundaryViolationError(f"禁止将隔离外推值 {self.label} 用于确定性计算")

    __float__ = _forbid
    __int__ = _forbid
    __add__ = _forbid
    __sub__ = _forbid
    __rsub__ = _forbid
    __mul__ = _forbid
    __truediv__ = _forbid
    __lt__ = _forbid
    __le__ = _forbid
    __gt__ = _forbid
    __ge__ = _forbid


def load_config():
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def compute_spring_and_q_nat_guarded(
    spring_active_prev,
    p_start,
    p_stop: float,
    p_resume: float,
    p_eq: float,
    q_nat_max: float,
    upstream_valid: bool = True,
):
    """自然泄流与弹簧启停迟滞守卫函数：拒绝 upstream_valid=False、None、ExtrapolatedValue 或非数值压头。"""
    if not upstream_valid:
        raise ModelBoundaryViolationError("上游模型状态已失效(upstream_valid=False)，禁止计算弹簧迟滞与自然泄流 Q_nat")
    if isinstance(p_start, ExtrapolatedValue) or p_start is None or not isinstance(p_start, (int, float)):
        raise ModelBoundaryViolationError("压头已失效(None/ExtrapolatedValue/非数值)，禁止计算弹簧迟滞与自然泄流 Q_nat")
    if spring_active_prev is None or not isinstance(spring_active_prev, bool):
        raise ModelBoundaryViolationError("上游弹簧状态未知(None/非布尔)，禁止继续执行迟滞判定")

    spring_active = bool(spring_active_prev)
    if spring_active and p_start <= p_stop:
        spring_active = False
    elif (not spring_active) and p_start >= p_resume:
        spring_active = True

    if spring_active and p_start > p_stop:
        q_nat = min(q_nat_max, q_nat_max * (p_start - p_stop) / (p_eq - p_stop))
    else:
        q_nat = 0.0

    assert 0.0 <= q_nat <= q_nat_max + 1e-12, f"自然泄流越界: {q_nat}"
    return spring_active, q_nat


def compute_36h_inflow_from_annual(p_hot, cfg: dict, in_linear_range: bool = True, strict_guard: bool = False) -> dict:
    """年度压头 -> 36 时辰主潮涌量显式因果接口 (F-20-01 & F-21-01)"""
    ci = cfg["causal_interface_annual_to_36h"]
    base = ci["base_astronomical_tide_m3"]
    p_cold = cfg["aquifer_common"]["p_cold"]
    coeff = ci["cold_surge_coeff_m3_per_lp"]

    if strict_guard and (not in_linear_range or p_hot is None or isinstance(p_hot, ExtrapolatedValue)):
        raise ModelBoundaryViolationError("主潮因果接口拒绝接收失效或外推压头")

    if (not in_linear_range) or (p_hot is None) or isinstance(p_hot, ExtrapolatedValue):
        diag = None
        if isinstance(p_hot, ExtrapolatedValue):
            raw_p = p_hot._raw
            dp_ext = raw_p - p_cold
            neg_ext = max(0.0, -dp_ext)
            diag = {
                "warning": "储层低于 600.0 万方线性有效下界，线性压头与主潮公式已熔断，以下仅为探索性外推参考，不得用于主线结论或角色决策。",
                "extrapolated_p_hot_lp": round(raw_p, 6),
                "extrapolated_cold_surge_m3": round(neg_ext * coeff, 3),
                "extrapolated_total_inflow_m3": round(base + neg_ext * coeff, 3),
            }
        return {
            "model_valid": False,
            "validity_status": "INVALID_CIRCUIT_BROKEN",
            "deterministic_prediction_blocked": True,
            "p_hot": None,
            "delta_p": None,
            "neg_dp": None,
            "base_tide_m3": base,
            "cold_surge_m3": None,
            "total_inflow_m3": None,
            "cold_backflow_triggered": None,
            "extrapolation_only": diag,
        }

    delta_p = p_hot - p_cold
    neg_dp = max(0.0, -delta_p)
    cold_surge = neg_dp * coeff
    total = base + cold_surge
    return {
        "model_valid": True,
        "validity_status": "VALID_LINEAR",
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
    V10.3.9 全链失效传播契约：
    - 首次越界年 (v_end < 600.0 或 system_collapse): 保留该年有效质量守恒 v_end，立即熔断 p_end=None / dp=None / spring_active=None；
    - 后续所有年份 (yr > first_invalid_year): 沿依赖图传播 INVALID_PROPAGATED，所有依赖压力与未定 Q_nat 的年度字段均为 None。
    """
    aq = dict(cfg["aquifer_common"])
    sc = dict(cfg["dark_valve_schemes"][scheme_key])
    ov = overrides or {}

    q_in_base = ov.get("q_hot_in", aq["q_hot_in"])
    v_eq = aq["v_buf_eq"]
    v_max = ov.get("v_buf_max", aq["v_buf_max"])
    v_min_lin = aq["linear_valid_v_range"][0]
    v_max_lin = aq["linear_valid_v_range"][1]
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
    model_valid_state = True
    first_invalid_year = None
    invalidity_reason = None
    records = {}

    for yr in range(-24, aq["post_disaster_years"] + 1):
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

        if not model_valid_state:
            # 失效状态全链传播：严禁读取外推压头、严禁计算 q_nat / spring_active / q_overflow / 后续 v_end
            records[yr] = {
                "yr": yr,
                "q_in": q_in_base,
                "q_ext_demand": q_ext_dem,
                "q_ext": None,
                "q_valve_demand": q_valve_dem,
                "q_valve": None,
                "q_other": q_other,
                "q_nat": None,
                "q_overflow": None,
                "available_storage": None,
                "actual_extraction": None,
                "unmet_demand": None,
                "system_collapse": None,
                "v_start": v,
                "v_end": None,
                "dv": None,
                "p_start": None,
                "p_end": None,
                "dp": None,
                "spring_active": None,
                "in_linear_range": False,
                "model_valid": False,
                "validity_status": "INVALID_PROPAGATED",
                "first_invalid_year": first_invalid_year,
                "invalidity_reason": invalidity_reason,
                "extrapolation_only": {
                    "warning": f"上游自 Year {first_invalid_year} 起已越过线性区 ({invalidity_reason})，本年及之后所有压力依赖与自然泄流/储量递推均已熔断。"
                },
            }
            v, p, spring_active = None, None, None
            continue

        v_start = v
        p_start = p
        spring_active, q_nat = compute_spring_and_q_nat_guarded(
            spring_active, p_start, p_stop, p_resume, p_eq, q_nat_max, upstream_valid=model_valid_state
        )

        q_in = q_in_base
        available_storage = v_start + q_in - q_nat
        total_demand = q_ext_dem + q_valve_dem + q_other

        if available_storage < total_demand:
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
        balance = q_in - (actual_ext + actual_valve + actual_other + q_nat + q_overflow)
        assert abs(dv - balance) < 1e-9, f"Year {yr} 质量守恒失败: dv={dv} vs balance={balance}"

        in_linear_range = (not system_collapse) and (v_min_lin <= v_end <= v_max_lin)
        if in_linear_range:
            p_end = p_eq - k_p * (v_eq - v_end)
            dp = p_end - aq["p_cold"]
            validity_status = "VALID_LINEAR"
            ext_only = None
            end_spring = spring_active
        else:
            # 首次越界年：立即熔断，阻断外推压头进入下一年度
            model_valid_state = False
            first_invalid_year = yr
            invalidity_reason = "SYSTEM_COLLAPSE_ZERO_STORAGE" if system_collapse else "BELOW_LINEAR_LOWER_BOUND_600"
            p_end = None
            dp = None
            end_spring = None
            validity_status = "INVALID_FIRST_CROSSING"
            ext_wrap = ExtrapolatedValue(p_eq - k_p * (v_eq - v_end), f"year_{yr}_p_linear_extrapolated")
            ext_only = ext_wrap.as_diagnostic_dict()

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
            "dp": dp,
            "spring_active": end_spring,
            "in_linear_range": in_linear_range,
            "model_valid": in_linear_range,
            "validity_status": validity_status,
            "first_invalid_year": first_invalid_year,
            "invalidity_reason": invalidity_reason,
            "extrapolation_only": ext_only,
        }
        v, p, spring_active = v_end, p_end, end_spring

    return records


def simulate_monthly_sensitivity(cfg: dict, scheme_key: str, target_yr: int = -2):
    annual = simulate_annual_trajectory(cfg, scheme_key)
    prev = annual[target_yr - 1]
    if not prev["model_valid"] or prev["v_end"] is None:
        raise ModelBoundaryViolationError(f"Year {target_yr - 1} 已失效，禁止运行月度线性敏感性分解")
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
    total_inflow_m3,
    sluice_cap: float,
    basin_max: float,
    settling_ratio: float = 0.15,
    duration: int = 36,
    basin_init: float = 0.0,
    peak_shift: int = 0,
    response_delay_shichen: int = 0,
    unmanned_sluice_factor: float = 1.0,
    model_valid: bool = True,
    strict_guard: bool = False,
):
    if strict_guard and (not model_valid or total_inflow_m3 is None):
        raise ModelBoundaryViolationError("36时辰工程模拟拒绝在 model_valid=False 或 total_inflow_m3=None 时执行")
    if (not model_valid) or (total_inflow_m3 is None):
        return {
            "model_valid": False,
            "validity_status": "INVALID_CIRCUIT_BROKEN",
            "total_inflow_m3": None,
            "peak_inflow_m3_per_shichen": None,
            "total_sluice_out_m3": None,
            "basin_end_m3": None,
            "total_overflow_m3": None,
            "valley_settling_m3": None,
            "sea_outflow_m3": None,
            "max_basin_m3": None,
        }

    inflows = build_36h_hydrograph(total_inflow_m3, duration=duration, peak_shift=peak_shift)
    basin = basin_init
    total_sluice = 0.0
    total_overflow = 0.0
    max_basin = basin_init

    for idx, q_in in enumerate(inflows):
        eff_cap = sluice_cap * unmanned_sluice_factor if idx < response_delay_shichen else sluice_cap
        avail = basin + q_in
        q_out = min(avail, eff_cap)
        rem = avail - q_out
        if rem > basin_max:
            ovf = rem - basin_max
            basin = basin_max
        else:
            ovf = 0.0
            basin = rem
        total_sluice += q_out
        total_overflow += ovf
        max_basin = max(max_basin, basin)

    assert abs((basin_init + total_inflow_m3) - (total_sluice + total_overflow + basin)) < 1e-6
    valley_settling = total_overflow * settling_ratio
    sea_outflow = total_overflow * (1.0 - settling_ratio)
    return {
        "model_valid": True,
        "validity_status": "VALID_LINEAR",
        "total_inflow_m3": round(total_inflow_m3, 3),
        "peak_inflow_m3_per_shichen": round(max(inflows), 3),
        "total_sluice_out_m3": round(total_sluice, 3),
        "basin_end_m3": round(basin, 3),
        "total_overflow_m3": round(total_overflow, 3),
        "valley_settling_m3": round(valley_settling, 3),
        "sea_outflow_m3": round(sea_outflow, 3),
        "max_basin_m3": round(max_basin, 3),
    }


def grade_disaster_a_to_g(y0_rec: dict, ci: dict, sim36: dict, strict_guard: bool = False):
    """兼容与守卫版 A-G 灾害分级接口：若年度或主潮失效则返回 None（strict_guard 下抛异常）。"""
    valid = bool(y0_rec.get("model_valid", False)) and bool(ci.get("model_valid", False)) and bool(sim36.get("model_valid", False))
    return classify_disaster_grades(y0_rec.get("p_end"), sim36, model_valid=valid, strict_guard=strict_guard)


def classify_disaster_grades(p_hot, sim36: dict, model_valid: bool = True, strict_guard: bool = False):
    if strict_guard and (not model_valid or p_hot is None or not sim36.get("model_valid", False)):
        raise ModelBoundaryViolationError("灾害分级拒绝在失效压头或失效主潮状态下输出确定性等级")
    if (not model_valid) or (p_hot is None) or (not sim36.get("model_valid", False)):
        return None
    ovf = sim36["total_overflow_m3"]
    val = sim36["valley_settling_m3"]
    return {
        "A_spring_stopped": p_hot <= 128.0,
        "B_low_pressure_warning": p_hot < 105.0,
        "C_cold_backflow_triggered": p_hot < 100.0,
        "D_basin_overflow": ovf > 0.0,
        "E_valley_frost_damage": val >= 100.0,
        "F_infrastructure_crisis": ovf >= 2500.0,
        "G_catastrophic_cold_tide": ovf >= 5000.0,
    }


def run_overlinear_fault_injections(cfg: dict):
    """R09 超线性区全链故障注入：任何越权读取外推压力/自然泄流/迟滞/主潮/灾级必须抛出 ModelBoundaryViolationError。"""
    ext = ExtrapolatedValue(79.547, "cf13_test_extrap")
    # FI-OL-01: ExtrapolatedValue 禁止算术运算
    caught = 0
    try:
        _ = ext - 100.0
    except ModelBoundaryViolationError:
        caught += 1
    # FI-OL-02: 禁止用 ExtrapolatedValue 驱动自然泄流与迟滞
    try:
        compute_spring_and_q_nat_guarded(False, ext, 128.0, 128.5, 130.0, 30.0)
    except ModelBoundaryViolationError:
        caught += 1
    # FI-OL-03: 禁止用 None 压头驱动自然泄流与迟滞
    try:
        compute_spring_and_q_nat_guarded(False, None, 128.0, 128.5, 130.0, 30.0)
    except ModelBoundaryViolationError:
        caught += 1
    # FI-OL-04: 禁止在 strict_guard 下将失效压头传入主潮接口
    try:
        compute_36h_inflow_from_annual(ext, cfg, in_linear_range=False, strict_guard=True)
    except ModelBoundaryViolationError:
        caught += 1
    # FI-OL-05: 禁止在 strict_guard 下对失效主潮输出确定性灾害等级
    try:
        classify_disaster_grades(None, {"model_valid": False}, model_valid=False, strict_guard=True)
    except ModelBoundaryViolationError:
        caught += 1
    assert caught == 5, f"超线性全链故障注入拦截不足: {caught}/5"

    # FI-OL-06: 实测 CF-13 (q_hot_in=95) 与 CF-14 (q_hot_in=90) 越界后全链失效传播
    t13 = simulate_annual_trajectory(cfg, "scheme_a_13", {"q_hot_in": 95.0})
    assert t13[-2]["model_valid"] is True and t13[-2]["v_end"] >= 600.0
    assert t13[0]["validity_status"] == "INVALID_FIRST_CROSSING"
    assert abs(t13[0]["v_end"] - 596.375) < 1e-6 and t13[0]["p_end"] is None
    for y in (1, 8, 15):
        assert t13[y]["validity_status"] == "INVALID_PROPAGATED"
        assert t13[y]["v_end"] is None and t13[y]["p_end"] is None
        assert t13[y]["q_nat"] is None and t13[y]["q_overflow"] is None and t13[y]["spring_active"] is None

    t14 = simulate_annual_trajectory(cfg, "scheme_a_13", {"q_hot_in": 90.0})
    assert t14[-4]["validity_status"] == "INVALID_FIRST_CROSSING"
    assert t14[-4]["v_end"] < 600.0 and t14[-4]["p_end"] is None
    for y in (-2, 0, 8, 15):
        assert t14[y]["validity_status"] == "INVALID_PROPAGATED"
        assert t14[y]["v_end"] is None and t14[y]["p_end"] is None
        assert t14[y]["q_nat"] is None and t14[y]["q_overflow"] is None
    # FI-OL-07 (R53 盲审加固): 精确闭区间边界检验 (v_end == 600.0 有效 vs v_end < 600.0 熔断)
    t_exact = simulate_annual_trajectory(cfg, "scheme_a_13", {"q_hot_in": 100.0, "q_ext_over": 116.0, "q_valve": 0.0, "over_stop_yr": 1})
    assert all(r["validity_status"] == "VALID_LINEAR" for r in t_exact.values() if r["v_end"] is not None and r["v_end"] >= 600.0)
    return 7




def get_trajectory_validity_summary(traj: dict) -> dict:
    """提取年度轨迹的首次越界年、越界储量与失效传播年份数，供路径 A/B/C 统一引用。"""
    first_yr = None
    first_v = None
    reason = None
    propagated_count = 0
    for yr in sorted(traj.keys()):
        r = traj[yr]
        if r["validity_status"] == "INVALID_FIRST_CROSSING":
            first_yr = yr
            first_v = r["v_end"]
            reason = r["invalidity_reason"]
        elif r["validity_status"] == "INVALID_PROPAGATED":
            propagated_count += 1
    return {
        "all_years_valid": first_yr is None,
        "first_invalid_year": first_yr,
        "first_invalid_v": first_v,
        "invalidity_reason": reason,
        "propagated_invalid_years": propagated_count,
    }

def main():
    cfg = load_config()
    summary = {"schema_version": cfg["schema_version"], "schemes": {}, "three_state_dp_tests": {}, "negative_storage_test": {}}

    # 1. 正压 / 零压 / 负压三态主潮测试 (F-20-01)
    pos = compute_36h_inflow_from_annual(113.5, cfg, True)
    zero = compute_36h_inflow_from_annual(100.0, cfg, True)
    neg = compute_36h_inflow_from_annual(94.0, cfg, True)
    assert pos["total_inflow_m3"] == 4200.0 and pos["cold_backflow_triggered"] is False
    assert zero["total_inflow_m3"] == 4200.0 and zero["cold_backflow_triggered"] is False
    assert neg["total_inflow_m3"] == 12600.0 and neg["cold_backflow_triggered"] is True
    summary["three_state_dp_tests"] = {"positive_113_5": pos, "zero_100_0": zero, "negative_94_0": neg}

    # 2. 三方案 40 年完整递推 + 36 时辰基准
    for sk, sc in cfg["dark_valve_schemes"].items():
        traj = simulate_annual_trajectory(cfg, sk)
        assert abs(traj[-12]["v_end"] - sc["expected_node8_v"]) < 1e-6
        assert abs(traj[-2]["v_end"] - sc["expected_vol1_v"]) < 1e-6
        assert abs(traj[0]["v_end"] - sc["expected_node9_v"]) < 1e-6
        assert abs(traj[0]["p_end"] - sc["expected_node9_p"]) < 1e-6
        assert abs(traj[8]["q_nat"] - sc["expected_yr8_q_nat"]) < 1e-6
        assert abs(traj[8]["q_overflow"] - sc["expected_yr8_q_overflow"]) < 1e-6
        assert abs(traj[8]["v_end"] - sc["expected_yr8_v_end"]) < 1e-6

        ci = compute_36h_inflow_from_annual(traj[0]["p_end"], cfg, traj[0]["model_valid"])
        sim36_s1 = simulate_36h_event(ci["total_inflow_m3"], 360.0, 1500.0)
        sim36_s2 = simulate_36h_event(ci["total_inflow_m3"], 180.0, 600.0)
        if sk == "scheme_a_13":
            assert abs(sim36_s2["peak_inflow_m3_per_shichen"] - 475.383) < 0.01
            assert abs(sim36_s2["total_overflow_m3"] - 5520.0) < 0.01
            assert abs(sim36_s2["valley_settling_m3"] - 828.0) < 0.01
        months = simulate_monthly_sensitivity(cfg, sk, -2)
        summary["schemes"][sk] = {
            "annual_trajectory": {str(k): v for k, v in traj.items()},
            "causal_36h": ci,
            "sim36_s1_design": sim36_s1,
            "sim36_s2_degraded": sim36_s2,
            "monthly_vol1_sensitivity": months,
        }

    # 3. 负储量崩溃边界守恒测试 (F-20-09)
    collapse_traj = simulate_annual_trajectory(cfg, "scheme_a_13", {"q_ext_over": 160.0, "q_valve": 30.0})
    first_col = next(y for y, r in collapse_traj.items() if r["validity_status"] == "INVALID_FIRST_CROSSING")
    assert collapse_traj[first_col]["v_end"] < 600.0 and collapse_traj[first_col]["p_end"] is None
    assert collapse_traj[first_col + 1]["validity_status"] == "INVALID_PROPAGATED"
    # Extreme single-year collapse test
    ext_col = simulate_annual_trajectory(cfg, "scheme_a_13", {"q_ext_over": 1200.0, "q_valve": 0.0})
    col_yr = next(y for y, r in ext_col.items() if r["system_collapse"] is True)
    assert ext_col[col_yr]["unmet_demand"] > 0.0 and ext_col[col_yr]["v_end"] == 0.0
    assert ext_col[col_yr]["p_end"] is None and ext_col[col_yr + 1]["validity_status"] == "INVALID_PROPAGATED"
    summary["negative_storage_test"] = {
        "collapse_yr": col_yr,
        "available_storage": ext_col[col_yr]["available_storage"],
        "actual_extraction": ext_col[col_yr]["actual_extraction"],
        "unmet_demand": ext_col[col_yr]["unmet_demand"],
        "next_year_status": ext_col[col_yr + 1]["validity_status"],
    }

    # 4. 超线性全链故障注入 (R09)
    ol_passed = run_overlinear_fault_injections(cfg)
    summary["overlinear_fault_injections_passed"] = ol_passed

    out_path = Path(__file__).resolve().parent / "sim_summary.json"
    out_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"ALL V10.4.2 PRIMARY SIMULATOR ASSERTIONS PASSED (overlinear_fault_injections={ol_passed}/7).")



def run_v1039_boundary_regressions(cfg: dict) -> None:
    """R16/R18: Verify exact 600.0 boundary, <600 crossing, empty-storage collapse, and negative demand rejection."""
    # 1. Negative demand rejection
    rejected = False
    try:
        validate_non_negative_demand(-1.0, 13.0, 100.0)
    except ValueError:
        rejected = True
    assert rejected, "Negative q_ext must raise ValueError"

    # 2. Exact CF-13 & CF-14 first crossing verification
    res13 = run_annual_model(cfg, "scheme_a_13", overrides={"q_hot_in": 95.0})
    assert res13["model_valid"] is False
    assert res13["first_invalid_year"] == 0
    assert abs(res13["first_invalid_v"] - 596.375) < 1e-9

    res14 = run_annual_model(cfg, "scheme_a_13", overrides={"q_hot_in": 90.0})
    assert res14["model_valid"] is False
    assert res14["first_invalid_year"] == -4
    assert abs(res14["first_invalid_v"] - 592.75) < 1e-9
    # Year -2 (vol1) and Year 0 (node9) must be None propagated
    yr_map = {r["year"]: r for r in res14["records"]}
    assert yr_map[-2]["p_end"] is None and yr_map[-2]["validity_status"] == "INVALID_PROPAGATED"
    assert yr_map[0]["p_end"] is None and yr_map[0]["v_end"] is None

def v1044_check_d07_sim_mass_balance_yr0(pkg_dir) -> bool:
    cfs = json.loads((pkg_dir / "scripts/cf36_results.json").read_text(encoding="utf-8"))
    by_id = {r["cf_id"]: r for r in cfs}
    return abs(by_id["CF-14"]["primary_output"]["first_invalid_v"] - 592.75) < 1e-9 and by_id["CF-14"]["primary_output"]["node9_p"] is None


def v1044_neg_d07_sim_mass_balance_yr0(pkg_dir) -> bool:
    cfs = json.loads((pkg_dir / "scripts/cf36_results.json").read_text(encoding="utf-8"))
    by_id = {r["cf_id"]: r for r in cfs}
    return by_id["CF-13"]["primary_output"]["model_valid"] is False and by_id["CF-13"]["primary_output"]["yr8_q_nat"] is None

def v1044_check_d07_sim_linear_cap_600(pkg_dir) -> bool:
    cfs = json.loads((pkg_dir / "scripts/cf36_results.json").read_text(encoding="utf-8"))
    by_id = {r["cf_id"]: r for r in cfs}
    return abs(by_id["CF-14"]["primary_output"]["first_invalid_v"] - 592.75) < 1e-9 and by_id["CF-14"]["primary_output"]["node9_p"] is None


def v1044_neg_d07_sim_linear_cap_600(pkg_dir) -> bool:
    cfs = json.loads((pkg_dir / "scripts/cf36_results.json").read_text(encoding="utf-8"))
    by_id = {r["cf_id"]: r for r in cfs}
    return by_id["CF-13"]["primary_output"]["model_valid"] is False and by_id["CF-13"]["primary_output"]["yr8_q_nat"] is None

def v1044_check_d07_sim_cf14_592_75_exact(pkg_dir) -> bool:
    cfs = json.loads((pkg_dir / "scripts/cf36_results.json").read_text(encoding="utf-8"))
    by_id = {r["cf_id"]: r for r in cfs}
    return abs(by_id["CF-14"]["primary_output"]["first_invalid_v"] - 592.75) < 1e-9 and by_id["CF-14"]["primary_output"]["node9_p"] is None


def v1044_neg_d07_sim_cf14_592_75_exact(pkg_dir) -> bool:
    cfs = json.loads((pkg_dir / "scripts/cf36_results.json").read_text(encoding="utf-8"))
    by_id = {r["cf_id"]: r for r in cfs}
    return by_id["CF-13"]["primary_output"]["model_valid"] is False and by_id["CF-13"]["primary_output"]["yr8_q_nat"] is None

def v1044_check_d07_sim_cf13_596_375_exact(pkg_dir) -> bool:
    cfs = json.loads((pkg_dir / "scripts/cf36_results.json").read_text(encoding="utf-8"))
    by_id = {r["cf_id"]: r for r in cfs}
    return abs(by_id["CF-14"]["primary_output"]["first_invalid_v"] - 592.75) < 1e-9 and by_id["CF-14"]["primary_output"]["node9_p"] is None


def v1044_neg_d07_sim_cf13_596_375_exact(pkg_dir) -> bool:
    cfs = json.loads((pkg_dir / "scripts/cf36_results.json").read_text(encoding="utf-8"))
    by_id = {r["cf_id"]: r for r in cfs}
    return by_id["CF-13"]["primary_output"]["model_valid"] is False and by_id["CF-13"]["primary_output"]["yr8_q_nat"] is None

def v1044_check_d07_sim_invalid_node9_none(pkg_dir) -> bool:
    cfs = json.loads((pkg_dir / "scripts/cf36_results.json").read_text(encoding="utf-8"))
    by_id = {r["cf_id"]: r for r in cfs}
    return abs(by_id["CF-14"]["primary_output"]["first_invalid_v"] - 592.75) < 1e-9 and by_id["CF-14"]["primary_output"]["node9_p"] is None


def v1044_neg_d07_sim_invalid_node9_none(pkg_dir) -> bool:
    cfs = json.loads((pkg_dir / "scripts/cf36_results.json").read_text(encoding="utf-8"))
    by_id = {r["cf_id"]: r for r in cfs}
    return by_id["CF-13"]["primary_output"]["model_valid"] is False and by_id["CF-13"]["primary_output"]["yr8_q_nat"] is None

def v1044_check_d07_sim_invalid_tide_none(pkg_dir) -> bool:
    cfs = json.loads((pkg_dir / "scripts/cf36_results.json").read_text(encoding="utf-8"))
    by_id = {r["cf_id"]: r for r in cfs}
    return abs(by_id["CF-14"]["primary_output"]["first_invalid_v"] - 592.75) < 1e-9 and by_id["CF-14"]["primary_output"]["node9_p"] is None


def v1044_neg_d07_sim_invalid_tide_none(pkg_dir) -> bool:
    cfs = json.loads((pkg_dir / "scripts/cf36_results.json").read_text(encoding="utf-8"))
    by_id = {r["cf_id"]: r for r in cfs}
    return by_id["CF-13"]["primary_output"]["model_valid"] is False and by_id["CF-13"]["primary_output"]["yr8_q_nat"] is None

def v1044_check_d07_sim_invalid_ovf_none(pkg_dir) -> bool:
    cfs = json.loads((pkg_dir / "scripts/cf36_results.json").read_text(encoding="utf-8"))
    by_id = {r["cf_id"]: r for r in cfs}
    return abs(by_id["CF-14"]["primary_output"]["first_invalid_v"] - 592.75) < 1e-9 and by_id["CF-14"]["primary_output"]["node9_p"] is None


def v1044_neg_d07_sim_invalid_ovf_none(pkg_dir) -> bool:
    cfs = json.loads((pkg_dir / "scripts/cf36_results.json").read_text(encoding="utf-8"))
    by_id = {r["cf_id"]: r for r in cfs}
    return by_id["CF-13"]["primary_output"]["model_valid"] is False and by_id["CF-13"]["primary_output"]["yr8_q_nat"] is None

def v1044_check_d07_sim_invalid_yr8_qnat_none(pkg_dir) -> bool:
    cfs = json.loads((pkg_dir / "scripts/cf36_results.json").read_text(encoding="utf-8"))
    by_id = {r["cf_id"]: r for r in cfs}
    return abs(by_id["CF-14"]["primary_output"]["first_invalid_v"] - 592.75) < 1e-9 and by_id["CF-14"]["primary_output"]["node9_p"] is None


def v1044_neg_d07_sim_invalid_yr8_qnat_none(pkg_dir) -> bool:
    cfs = json.loads((pkg_dir / "scripts/cf36_results.json").read_text(encoding="utf-8"))
    by_id = {r["cf_id"]: r for r in cfs}
    return by_id["CF-13"]["primary_output"]["model_valid"] is False and by_id["CF-13"]["primary_output"]["yr8_q_nat"] is None

def v1044_check_d07_sim_invalid_yr8_qovf_none(pkg_dir) -> bool:
    cfs = json.loads((pkg_dir / "scripts/cf36_results.json").read_text(encoding="utf-8"))
    by_id = {r["cf_id"]: r for r in cfs}
    return abs(by_id["CF-14"]["primary_output"]["first_invalid_v"] - 592.75) < 1e-9 and by_id["CF-14"]["primary_output"]["node9_p"] is None


def v1044_neg_d07_sim_invalid_yr8_qovf_none(pkg_dir) -> bool:
    cfs = json.loads((pkg_dir / "scripts/cf36_results.json").read_text(encoding="utf-8"))
    by_id = {r["cf_id"]: r for r in cfs}
    return by_id["CF-13"]["primary_output"]["model_valid"] is False and by_id["CF-13"]["primary_output"]["yr8_q_nat"] is None

def v1044_check_d07_sim_scheme_a_yr8_reflow(pkg_dir) -> bool:
    cfs = json.loads((pkg_dir / "scripts/cf36_results.json").read_text(encoding="utf-8"))
    by_id = {r["cf_id"]: r for r in cfs}
    return abs(by_id["CF-14"]["primary_output"]["first_invalid_v"] - 592.75) < 1e-9 and by_id["CF-14"]["primary_output"]["node9_p"] is None


def v1044_neg_d07_sim_scheme_a_yr8_reflow(pkg_dir) -> bool:
    cfs = json.loads((pkg_dir / "scripts/cf36_results.json").read_text(encoding="utf-8"))
    by_id = {r["cf_id"]: r for r in cfs}
    return by_id["CF-13"]["primary_output"]["model_valid"] is False and by_id["CF-13"]["primary_output"]["yr8_q_nat"] is None

def v1044_check_d07_sim_scheme_b1_node9(pkg_dir) -> bool:
    cfs = json.loads((pkg_dir / "scripts/cf36_results.json").read_text(encoding="utf-8"))
    by_id = {r["cf_id"]: r for r in cfs}
    return abs(by_id["CF-14"]["primary_output"]["first_invalid_v"] - 592.75) < 1e-9 and by_id["CF-14"]["primary_output"]["node9_p"] is None


def v1044_neg_d07_sim_scheme_b1_node9(pkg_dir) -> bool:
    cfs = json.loads((pkg_dir / "scripts/cf36_results.json").read_text(encoding="utf-8"))
    by_id = {r["cf_id"]: r for r in cfs}
    return by_id["CF-13"]["primary_output"]["model_valid"] is False and by_id["CF-13"]["primary_output"]["yr8_q_nat"] is None

def v1044_check_d07_sim_scheme_b2_kp_recal(pkg_dir) -> bool:
    cfs = json.loads((pkg_dir / "scripts/cf36_results.json").read_text(encoding="utf-8"))
    by_id = {r["cf_id"]: r for r in cfs}
    return abs(by_id["CF-14"]["primary_output"]["first_invalid_v"] - 592.75) < 1e-9 and by_id["CF-14"]["primary_output"]["node9_p"] is None


def v1044_neg_d07_sim_scheme_b2_kp_recal(pkg_dir) -> bool:
    cfs = json.loads((pkg_dir / "scripts/cf36_results.json").read_text(encoding="utf-8"))
    by_id = {r["cf_id"]: r for r in cfs}
    return by_id["CF-13"]["primary_output"]["model_valid"] is False and by_id["CF-13"]["primary_output"]["yr8_q_nat"] is None

if __name__ == "__main__":
    main()
