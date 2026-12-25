# 09｜真实 Final 运行证据、可复现命令与风险清单

## 1. 推送前诚实边界声明

- 本包当前处于**推送前暂存阶段（`STAGING_PREPUSH_LOCAL_ONLY`）**，尚未推送至 GitHub 远端 `r3v01nter/Cultivation-Fantasy`（`main`）。
- 因此，`evidence/verification_summary_v10410.json` 中以下字段严格保持为 `false` / `NOT_RUN_PREPUSH`：
  - `overall_pass: false`
  - `final_remote_release_pass: false`
  - `remote_github_head_verified: false`
  - `clean_clone_verified: false`
  - `github_api_tree_verified: false`
  - `github_api_tree_status: "NOT_RUN_PREPUSH"`
- 本地沙箱已通过 `scripts/final_remote_release_runner.py --allow-local-bare-dryrun` 完成本地裸仓新克隆演练（详见 `evidence/final_dryrun_evidence_v10410.json`），验证了新克隆创建、API Tree 全量比对与清理流程；但因非真实 GitHub 远端，该演练严格标记为 `LOCAL_BARE_DRYRUN_PASS_NOT_PRODUCTION_FINAL`（`overall_pass: false`）。

## 2. 推送后真实 GitHub 新克隆 Final 验收可复现命令

待本包经 Google Drive Outbox → GitHub Actions 同步至 `r3v01nter/Cultivation-Fantasy`（`main`）并获得新提交 40 位 SHA `<NEW_MAIN_SHA>` 后，在具备 GitHub 联网权限的环境执行以下任一命令即可产出真实 `FINAL_REMOTE_RELEASE_PASS` 证据：

### PowerShell（Windows）
```powershell
.\inbox\gemini\待交付\V10.4.10_远端终验门禁修复与作者基线澄清包\scripts\run_final_remote_release.ps1 -ExpectedHead <NEW_MAIN_SHA> -EvidenceOutDir .\v10410_final_evidence
```

### Bash（Linux / macOS）
```bash
bash ./inbox/gemini/待交付/V10.4.10_远端终验门禁修复与作者基线澄清包/scripts/run_final_remote_release.sh <NEW_MAIN_SHA> ./v10410_final_evidence
```

### Python 直接调用
```bash
python3 -B ./inbox/gemini/待交付/V10.4.10_远端终验门禁修复与作者基线澄清包/scripts/final_remote_release_runner.py \
  --expected-head <NEW_MAIN_SHA> \
  --evidence-out-dir ./v10410_final_evidence
```

## 3. 残余风险登记

1. **联网环境依赖**：若运行环境未配置私有仓库访问令牌（`GITHUB_TOKEN` / `GH_TOKEN`）或无法访问 `github.com` / `api.github.com`，独立驱动器会严格 Fail-Closed 输出 `status: "NOT_RUN"` 与 `overall_pass: false`，绝不降级放行。
2. **作者裁决未闭环**：25 项作者终裁单、`manuscript/01_80.md` 归属与四位女主跨版本主业冲突均需作者拍板，在此之前严禁锁定总纲或启动正文试写。
