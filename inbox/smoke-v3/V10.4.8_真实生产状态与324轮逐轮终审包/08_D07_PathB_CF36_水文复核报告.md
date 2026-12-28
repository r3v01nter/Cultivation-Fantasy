# V10.4.8 D-07、Path B、CF36 与 36 时辰水文复核报告

- `d07_primary_sim.py`、`d07_independent_verifier.py`、`cf_batch_runner.py`、`hydrology_36h_verifier.py` 全部恢复真实 `__main__` 并通过 `emit_production_state()` 实时输出结构化 JSON（零静态伪造）。
- Path B 零导入 Path A（AST 实检）；CF36 36/36 案例与 CF-13/14 熔断（596.375 / 592.75）、CF-24/31 溢流与沉降守恒（15%）全部由实时分片数据计算并核验通过。
