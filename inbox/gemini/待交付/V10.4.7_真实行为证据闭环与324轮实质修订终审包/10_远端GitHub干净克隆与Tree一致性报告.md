# V10.4.7 远端 GitHub 干净克隆与 Tree 一致性报告

## 1. 远端 HEAD 强制绑定机制（关闭 F-032）
- `scripts/git_tree_parity.py` 默认模式强制执行 `git ls-remote origin refs/heads/main`，要求 `local HEAD == origin/main == --expected-head`，缺少 `origin` 或任一不一致均直接 `EXIT 1`。
- **推送前本地实测边界**：本创作窗口按分工不执行 `git push`，因此推送前在本地沙箱运行验收时显式使用 `--allow-prepush-local-only`，并在 `evidence/verification_summary_v1047.json` 中如实标注 `remote_github_head_verified: false` 及推送前真实 GitHub 父提交 `56924b6e6fa1a2b0e9f316b3987c1e10874fb9b6`，绝不将本地临时提交冒充为远端 GitHub 提交。
- **推送后干净克隆验收命令**（入仓后在任意干净克隆环境执行）：
  `git clone https://github.com/r3v01nter/Cultivation-Fantasy.git && cd Cultivation-Fantasy && HEAD=$(git rev-parse HEAD) && python3 inbox/gemini/待交付/V10.4.7_真实行为证据闭环与324轮实质修订终审包/scripts/verify_package_manifest.py --repo-root . --expected-head "$HEAD"`

## 2. 行数统计口径说明（关闭 F-036）
- V10.4.6 中 `+14,699`（GitHub 网页界面展示值）与 `+9,506`（GitHub Compare API 返回值）的差异，源于 Compare API 对超长单行/大体积 JSON 差异补丁的截断或忽略统计。V10.4.7 统一以最终入仓提交的 `git diff --numstat` 与清单文件数/字节数为准，不混用网页展示口径。
