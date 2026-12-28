# 05｜AST 攻击计数分离、动态导入边界与控制流契约修复报告

## 1. P1-E：彻底分离 AST 攻击数、总变异数与能力自测探针（V49-05）

- **原始漏洞**：V10.4.9 将 `mutation_json["passed_count"]`（14 项混合变异）直接写入 `ast_attacks_caught`，并将 `repo_consistency_scanner.py` 对合成字符串的自测探针与真实扫描混称。
- **V10.4.10 修复**：
  - `repo_consistency_scanner.py` 仅对生产脚本与文档实检结果输出 `prod_ast_static_findings_count`（拆分为 `prod_dynamic_exec_findings`、`prod_dunder_import_findings`、`prod_unicode_bidi_findings`，每条均含 `file`/`line`/`kind`），另将 3 项合成字符串能力自测独立输出为 `scanner_self_probe_passed_count` 与 `scanner_self_probe_details`。
  - `production_collectors.py` 仅统计 `category == "AST_TARGETED"` 的变异 ID 计入 `ast_targeted_mutations_caught`（当前为 **4**：`M01`–`M04`），另独立输出 `all_mutations_rejected_total`（当前为 **22**）。
  - `validate_repo_consistency_contract()` 强制断言 `ast_targeted_mutations_caught < all_mutations_rejected_total` 且 `metric_conflation_detected == False`，任何字段混填均触发 `RS_AST_METRIC_CONFLATION`（由 `M05`、`M06` 验证）。

## 2. P2-A：独立复核器动态导入全边界（V49-08）

- `inspect_independent_reviewer_imports()` 对 `tests/independent_round_reviewer.py` 执行完整 AST 扫描，覆盖：
  1. 常规 `ast.Import` / `ast.ImportFrom`；
  2. `__import__(...)`；
  3. `importlib.import_module(...)` / `importlib.__import__(...)`；
  4. `sys.path.insert` / `sys.path.append`；
  5. 文件路径动态加载器（`spec_from_file_location`、`run_path`、`SourceFileLoader`）；
  6. 显式披露的唯一共享依赖 `SHARED_DEPENDENCIES = ["v10410_common"]`。
- 任何指向主评估器/主门禁（`substantive_audit_evaluator`、`primary_round_tests`、`wired_production_gate`、`production_collectors`、`verify_package_manifest`）的静态或动态导入直接拒绝（`M02` -> `IA_FORBIDDEN_DYNAMIC_IMPORT`）；任何参数非常量、无法静态解析的动态导入标记 `UNKNOWN` 并 Fail-Closed（`M03` -> `IA_UNKNOWN_DYNAMIC_IMPORT`）。

## 3. P2-B：删除字符串代理式远端绑定指标（V49-09）

- 已彻底删除 V10.4.9 中 `"FINAL_REMOTE_RELEASE" in vpm_src and "remote_head" in vpm_src` 字符串代理实现。
- 替换为双轨真实证据：
  1. **运行时血缘**：`git_tree_summary` 直接记录 `expected_head`、`actual_head`、`origin_normalized_slug`、`ls_remote_raw_output`、`remote_head`、`github_api_tree.api_tree_commit_sha` 及实际比较结果。
  2. **AST 结构控制流契约**：`inspect_final_binding_ast()` 通过 AST 核验 `if run_mode == "FINAL_REMOTE_RELEASE"` 分支内确实存在 `remote_head`/`actual_head` 比较、`origin_identity_verified`、`repo_root_clean`、`clean_clone_verified` 与 `EXACT_MATCH` 检查，且不存在 `api_tree_p is None or github_api_tree_verified` 绕过分支；`M04` 删除比较分支后精确触发 `RC_FINAL_AST_CF`。
