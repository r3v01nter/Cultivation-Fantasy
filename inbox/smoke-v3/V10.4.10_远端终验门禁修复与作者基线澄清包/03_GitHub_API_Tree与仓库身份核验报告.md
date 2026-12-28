# 03｜GitHub API Tree 强制校验与 Origin 仓库身份核验报告

## 1. P1-A：封闭 GitHub API Tree 可选绕过（V49-01）

- **原始漏洞**：V10.4.9 `scripts/verify_package_manifest.py` 存在 `(api_tree_p is None or github_api_tree_verified)` 分支，导致省略 `--github-api-tree-json` 时仍可能通过 Final 验收。`tests/v1049_before_repro_tests.py` 的 `BEFORE-V49-01` 已在冻结 V10.4.9 上复现该缺陷。
- **V10.4.10 根治方案**：
  - 删除可选跳过分支，在 `verify_github_api_tree()` 中建立 10 态显式状态机：`NOT_RUN_PREPUSH`、`MISSING_ARG`、`INPUT_UNAVAILABLE`、`INVALID_JSON`、`MISSING_TREE_ARRAY`、`TRUNCATED`、`EMPTY`、`INCOMPLETE_PATHS`、`SHA_OR_MODE_MISMATCH`、`COMMIT_SHA_MISMATCH`、`EXACT_MATCH`。
  - Final 模式仅当状态严格等于 `EXACT_MATCH` 时置 `github_api_tree_verified = True`，否则全部 Fail-Closed 并输出精确错误码。
  - 每次校验均记录输入文件 SHA-256、匹配文件数与 `commit_sha`。
- **负向验证**：`M07` 验证缺失参数返回 `FINAL_MISSING_API_TREE_ARG`；`M08` 验证 `truncated=true`、空 `tree`、错 SHA 分别返回 `API_TREE_TRUNCATED`、`API_TREE_EMPTY`、`API_TREE_SHA_OR_MODE_MISMATCH`。

## 2. P1-C：精确绑定 Origin 仓库身份（V49-03）

- **原始漏洞**：V10.4.9 仅判断 `"origin" in out_rem`，当 `origin` 指向任意其他仓库、fork 或本地裸仓时仍会放行 `ls-remote`。`BEFORE-V49-03` 已复现该漏洞。
- **V10.4.10 根治方案**：
  - `parse_origin_remotes()` 同时提取 `origin` 的 `(fetch)` 与 `(push)` URL，并保存 `git remote -v` 原始输出 SHA-256。
  - `normalize_github_repo_identity()` 使用严格正则仅接受标准 GitHub HTTPS（`https://github.com/<owner>/<repo>[.git]`）或 SSH（`git@github.com:<owner>/<repo>[.git]` / `ssh://git@github.com/<owner>/<repo>[.git]`），禁止子串匹配。
  - `validate_origin_identity()` 强制要求 `owner/repo` 精确匹配 `r3v01nter/Cultivation-Fantasy` 且 fetch 与 push 身份一致，拒绝 `ORIGIN_MISSING`、`ORIGIN_INVALID_URL`、`ORIGIN_OWNER_MISMATCH`、`ORIGIN_REPO_MISMATCH`、`ORIGIN_FETCH_PUSH_MISMATCH`。
  - 真实执行 `git ls-remote origin refs/heads/main`，验证返回唯一合法 40 位 commit SHA 且与 `clone HEAD`、`expected HEAD` 三方一致。
- **负向验证**：`M13`（其他 owner/fork）、`M14`（同 commit SHA 的本地裸仓）、`M15`（fetch/push 身份不一致）全部精确拒绝。
