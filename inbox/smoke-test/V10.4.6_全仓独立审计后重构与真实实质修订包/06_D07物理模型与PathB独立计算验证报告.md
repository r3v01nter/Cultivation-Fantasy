# V10.4.6 D-07 物理模型与 Path B 独立计算验证报告

## 1. 核心验证结果
- `scripts/d07_primary_sim.py` 已修复函数定义顺序（全部位于 `if __name__ == "__main__":` 之前），并在 `main()` 中显式接入 `run_v1039_boundary_regressions()` 边界回归测试。
- `scripts/d07_independent_verifier.py` 维持 Path B 独立数值核算，与 Path A 主模拟偏差严格控制在容差范围内。
- `validate_d07_physics` 与 `validate_d07_independent` 已全部接入 `wired_production_gate.py` 及总入口 `verify_package_manifest.py`，彻底关闭 `F-007` 与 `F-008`。

## 2. 边界说明
- 本报告中涉及的模拟参数若未获作者终裁签字，均归类为“可调整研究假设”，不影响作者对最终设定拍板的主权。
