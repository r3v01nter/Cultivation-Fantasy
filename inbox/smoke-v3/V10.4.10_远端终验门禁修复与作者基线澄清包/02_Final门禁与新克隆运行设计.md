# 02｜Final 门禁与独立新克隆运行设计

## 1. 四层解耦与独立新克隆驱动架构

V10.4.10 在 V10.4.9 四层采集架构基础上，新增第 5 层独立新克隆驱动器 `scripts/final_remote_release_runner.py`（配套外层脚本 `scripts/run_final_remote_release.ps1` 与 `scripts/run_final_remote_release.sh`）：

1. **创建隔离临时工作区**：`tempfile.mkdtemp(prefix="v10410_fresh_clone_")`，不复用任何原 staging 目录、环境变量或本地缓存。
2. **执行真实全新克隆**：`git clone --branch main --single-branch https://github.com/r3v01nter/Cultivation-Fantasy.git <clone_dir>`，完整记录命令、退出码、stdout/stderr 与起止 UTC 时间戳。
3. **验证克隆身份与全仓清洁**：在新克隆根目录执行 `git rev-parse --show-toplevel`、`git remote -v`、`git rev-parse HEAD`、`git ls-remote origin refs/heads/main` 与无路径限定 `git status --porcelain`。
4. **绑定提交级 GitHub API Tree**：拉取 `https://api.github.com/repos/r3v01nter/Cultivation-Fantasy/git/trees/<expected_head>?recursive=1`（或读取已鉴权落盘的 API Tree JSON 并校验 SHA-256 与 `truncated == false`）。
5. **在新克隆内部运行统一 Final 入口**：使用精简清洁环境变量，调用新克隆内的 `scripts/verify_package_manifest.py --final-remote-release --expected-head <SHA> --github-api-tree-json <path> --fresh-clone-proof-json <path>`。
6. **归档外部证据后清理临时克隆**：将 `fresh_clone_proof.json`、`github_api_tree_fetched.json`、`final_verify_stdout.json`、`final_verify_stderr.log` 归档至临时克隆之外的 `--evidence-out-dir`，随后清理临时克隆。

## 2. Final 模式硬性 Fail-Closed 条件

`verify_package_manifest.py` 仅当以下 7 项全部为真且非 `--allow-local-bare-dryrun` 时，才输出 `final_remote_release_pass: true` 与 `overall_pass: true`：

1. `run_mode == "FINAL_REMOTE_RELEASE"` 且提供了 40 位 `--expected-head`。
2. 5/5 基础检查与 12/12 实时生产校验器全部通过（0 错误）。
3. `repo_root_clean_verified == True`（仓库根目录无 tracked 修改且 0 个 untracked 文件）。
4. `origin_identity_verified == True`（`origin` fetch 与 push URL 规范化后均精确等于 `r3v01nter/Cultivation-Fantasy`）。
5. `remote_github_head_verified == True`（`git ls-remote origin refs/heads/main` 返回唯一 40 位 SHA 且等于 `clone HEAD` 与 `expected HEAD`）。
6. `github_api_tree_verified == True`（`github_api_tree_status == "EXACT_MATCH"`，严禁省略或跳过）。
7. `clean_clone_verified == True`（来自真实新克隆驱动器生成的 `fresh_clone_proof.json`，且 `is_real_github_remote == True`）。
