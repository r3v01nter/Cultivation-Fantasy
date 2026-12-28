# V10.4.7 自突变攻击与负向 CLI 报告

## 1. 12 项真实全系统物理篡改攻击（关闭 F-031）
`tests/real_system_mutation_tests.py` 在隔离临时副本上逐一实施以下 12 项物理篡改，并调用真实验收入口验证全部返回非零退出码（原始记录见 `evidence/mutation_attack_log_v1047.json`）：
1. `M01_DELETE_DIFF`：删除 `diffs/rounds_stage_AB.diff` 中 1 条 Diff 块
2. `M02_MODIFY_DIFF_KEEP_HASH`：篡改 Diff 内容但保留快照旧哈希
3. `M03_BREAK_SHA_CHAIN`：破坏中间轮次 `before_sha256` 链条
4. `M04_SWAP_BEFORE_AFTER`：对调 `before_sha256` 与 `after_sha256`
5. `M05_TAUTOLOGICAL_PASS`：将 `validate_d07_physics` 篡改为恒真 `return True, 'OK'`
6. `M06_FAIL_OPEN_GET_TRUE`：将 `require_bool` 改为 fail-open `.get(..., True)`
7. `M07_POST_MAIN_DEF`：在 `if __name__ == "__main__":` 之后注入函数定义
8. `M08_TICK_AUTHOR_GATE`：篡改 `13_风险登记与作者终裁单.md` 勾选 1 项复选框
9. `M09_CORRUPT_CORE_RULE`：破坏 `character_causality_verifier.py` 核心红线字段
10. `M10_WRONG_REMOTE_HEAD`：传入不匹配的 40 位远端 HEAD
11. `M11_TAMPER_V1045_1BYTE`：篡改历史冻结 V10.4.5 目录 1 字节
12. `M12_UNLISTED_ROGUE_FILE`：向交付目录偷偷塞入清单外文件
