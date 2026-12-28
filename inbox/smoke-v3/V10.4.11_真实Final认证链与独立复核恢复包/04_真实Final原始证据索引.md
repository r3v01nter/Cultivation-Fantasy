# 真实 Final 原始证据归档索引（V410-05 & V410-07）

## 1. 克隆外部归档机制（`--evidence-out-dir`）

- `final_remote_release_runner.py` 强制要求 `--evidence-out-dir` 位于新克隆工作树之外（位于克隆内部即抛出 `EVIDENCE_DIR_MUST_BE_OUTSIDE_CLONE`）。
- 每次 Final 运行向外部目录完整归档：
  1. `final_summary.json`（含 `clone_worktree_remained_clean_after_run` 复核）
  2. `raw_command_evidence.json`（含 `clone`、`rev-parse`、`remote -v`、`ls-remote`、`status --porcelain`、`ls-files --others`、`status --ignored` 及所有命令脱敏参数、rc、stdout/stderr 与 SHA-256）
  3. `github_commit_api.json`（生产 GitHub 运行时归档）
  4. `github_api_tree.json` 与 `github_api_envelope.json`
  5. `runner_attestation_proof.json`
  6. `final_evidence_manifest.json`（所有外部归档文件的 SHA-256 清单）

## 2. 本轮本地预演与推送后真实 Final 状态

- **本地裸仓库新克隆预演（已执行）**：归档至 `evidence/final_dryrun_evidence_v10411.json`，`verdict = LOCAL_BARE_DRYRUN_PASS_NOT_PRODUCTION_FINAL`，`archived_file_count = 6`，`clone_worktree_remained_clean_after_run = True`，`overall_pass = false`。
- **推送后真实 GitHub 私有仓库 Final（待执行）**：待本交付包通过 Google Drive Outbox -> GitHub Actions 同步至 `main` 后，使用新 `main` HEAD SHA 执行：
  - Windows：`scripts/run_final_remote_release.ps1 -ExpectedHead <NEW_MAIN_SHA> -EvidenceOutDir <EXTERNAL_DIR>`
  - Linux/macOS：`scripts/run_final_remote_release.sh <NEW_MAIN_SHA> <EXTERNAL_DIR>`
