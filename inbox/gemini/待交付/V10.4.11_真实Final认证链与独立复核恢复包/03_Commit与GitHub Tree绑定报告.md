# Commit API 与 GitHub Tree 严格绑定报告（V410-06 & V410-10）

## 1. 两步式 Commit -> Tree API 可信绑定

1. **第一步（Commit API）**：`fetch_github_commit_and_tree()` 请求 `GET /repos/r3v01nter/Cultivation-Fantasy/commits/{expected_head}`，严格校验返回 `sha == expected_head`，读取权威 `commit.tree.sha` 并计算原始响应字节 SHA-256。
2. **第二步（Git Trees API）**：以权威 `tree.sha` 请求 `GET /repos/r3v01nter/Cultivation-Fantasy/git/trees/{tree_sha}?recursive=1`，生成含 `request_url`、`http_status=200`、`expected_commit_sha`、`expected_tree_sha`、`raw_response_sha256` 的来源封套。
3. **零缺省门禁**：`verify_github_api_tree()` 删除了 V10.4.10 中 `commit_sha` 缺失时跳过比较的逻辑，并强制要求 `"truncated" in data and data["truncated"] is False`（缺失字段返回 `MISSING_TRUNCATED_FLAG`，`true` 返回 `TRUNCATED`），缺失封套返回 `INVALID_API_ENVELOPE`，`tree.sha` 不匹配返回 `TREE_SHA_MISMATCH`。

## 2. 全仓库清洁与 Ignored 文件策略（V410-10）

- `collect_git_tree_state()` 对仓库根目录无过滤执行 `git status --porcelain`、`git ls-files --others --exclude-standard` 与 `git status --ignored --porcelain`。
- 新克隆白名单 `ALLOWED_FRESH_CLONE_IGNORED_PATTERNS` 默认为空；任何未获白名单豁免的 ignored 文件均计入 `disallowed_ignored_count` 并直接使 `repo_root_clean = false`（已由 `M06` 实测验证）。
