# V10.4.8 远端 GitHub 干净克隆与 Tree 一致性报告（关闭 V47-02 / V47-03 / V47-13）

- **推送前父提交锚点**：`87c1f101d82b38a874c0c41713790b7690da1645`。
- **双模式硬分离**：预推送本地自测使用 `--staging-prepush-only`，明确记录 `run_mode="STAGING_PREPUSH_LOCAL_ONLY"`、`remote_github_head_verified=false` 且 **`overall_pass=false`**；绝不在未验证远端 `origin/main` 时输出最终 PASS。
- **推送后远端干净克隆验收命令**：
  ```bash
  git clone https://github.com/r3v01nter/Cultivation-Fantasy.git clean_v1048 && cd clean_v1048
  git remote -v && git ls-remote origin refs/heads/main && git rev-parse HEAD && git status --porcelain
  git diff --numstat 87c1f101d82b38a874c0c41713790b7690da1645 HEAD
  python3 inbox/gemini/待交付/V10.4.8_真实生产状态与324轮逐轮终审包/scripts/verify_package_manifest.py --repo-root . --expected-head $(git rev-parse HEAD)
  ```
- **历史只读基线**：`evidence/historical_frozen_baselines.json` 同时固化 V10.4.5（92 文件）、V10.4.6（99 文件）与 V10.4.7（100 文件）全量 SHA-256。
