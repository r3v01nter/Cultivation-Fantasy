# V10.4.9 远端干净克隆 FINAL 验收报告与执行边界

## 1. 预推送阶段真实状态（绝不伪造远端通过）

- 本交付包上传至 Google Drive Outbox 前，尚未推送至 GitHub `main` 分支，因此包内 `evidence/verification_summary_v1049.json` 严格锁定为：
  - `run_mode = "STAGING_PREPUSH_LOCAL_ONLY"`
  - `staging_local_pass = true`
  - `final_remote_release_pass = false`
  - `remote_github_head_verified = false`
  - `clean_clone_verified = false`
  - `github_api_tree_verified = false`
  - `overall_pass = false`

## 2. 隔离 Bare-Origin 干跑验证（证明 FINAL 代码路径真实可用）

在打包前，本轮已于沙盒内构建带本地 bare `origin/main` 远端与导出 GitHub API Tree JSON 格式的全新隔离克隆仓库，完整执行：
1. `git clone <bare_origin> <fresh_clone>`
2. `git remote -v` 与 `git ls-remote origin refs/heads/main`
3. `git rev-parse HEAD` 与 `git status --porcelain`
4. `git ls-tree -r HEAD` 逐路径对照 `manifests/v1049_git_tree_manifest.json` 与 `--github-api-tree-json`
5. `python3 -B scripts/verify_package_manifest.py --final-remote-release --expected-head <HEAD> --github-api-tree-json <api_tree.json>`

上述干跑返回 `overall_pass=true`、`remote_github_head_verified=true`、`clean_clone_verified=true`、`github_api_tree_verified=true`。但按 V10.4.9 诚实边界，沙盒干跑**仅证明验收程序可用**，不替代推送至真实 GitHub 后的最终远端实跑。

## 3. 推送至 GitHub 后的 FINAL_REMOTE_RELEASE 标准执行命令

推送完成并获取最新 `main` 提交 SHA `<REMOTE_SHA>` 后，在干净目录执行：

```bash
git clone --branch main https://github.com/r3v01nter/Cultivation-Fantasy.git cf_clean_verify
cd cf_clean_verify
git remote -v
git ls-remote origin refs/heads/main
git rev-parse HEAD
git status --porcelain
gh api "repos/r3v01nter/Cultivation-Fantasy/git/trees/<REMOTE_SHA>?recursive=1" > /tmp/github_api_tree.json
PYTHONDONTWRITEBYTECODE=1 python3 -B   inbox/gemini/待交付/V10.4.9_真实数据血缘与远端最终验收包/scripts/verify_package_manifest.py   --repo-root .   --final-remote-release   --expected-head <REMOTE_SHA>   --github-api-tree-json /tmp/github_api_tree.json   --json
```
