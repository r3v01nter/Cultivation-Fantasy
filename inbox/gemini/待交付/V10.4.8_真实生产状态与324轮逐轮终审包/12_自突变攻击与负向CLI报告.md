# V10.4.8 自突变攻击与负向 CLI 报告（关闭 V47-07 / V47-08 / V47-09）

- `tests/real_system_mutation_tests.py` 对独立隔离拷贝的真实 V10.4.8 包实施 **14 项真实物理系统篡改（M01–M14）**，**14/14 全部运行完整统一入口 `verify_package_manifest.py`**（配备真实本地 bare `origin/main`）。
- 重点关闭项：**M10** 真实触发 `REMOTE_GITHUB_HEAD_MISMATCH`；**M11** 完整 92 文件 V10.4.5 单字节篡改触发 `V10.4.5_MODIFIED`；**M12** 清单外文件触发 `UNLISTED_EXTRA_FILE`；**M13** 完整 99 文件 V10.4.6 单字节篡改触发 `V10.4.6_MODIFIED`；**M14** 破坏共享库 `v1048_common.py` 被统一入口拒绝。完整攻击日志落盘于 `evidence/mutation_attack_log_v1048.json`。
