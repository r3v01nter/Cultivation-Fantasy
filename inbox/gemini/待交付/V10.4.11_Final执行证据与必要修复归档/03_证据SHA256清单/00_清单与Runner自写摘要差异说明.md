# SHA-256 清单与 Runner 自写摘要差异说明

本目录下三组清单均为对仓库外原始目录内全部文件的直接字节级 SHA-256 计算结果（与归档副本逐字节核对一致）：

- `run1_all_files_sha256.json` / `.txt`（12 个文件）
- `run2_all_files_sha256.json` / `.txt`（12 个文件）
- `supplemental_all_files_sha256.json` / `.txt`（6 个文件）

## 1. Runner 内置 `final_evidence_manifest.json` 与磁盘 `final_summary.json` 的 +29 字节差异

- 在 `scripts/final_remote_release_runner.py` 第 308–317 行中，runner 先将 `final_summary.json` 写入磁盘（不含 `archived_file_count` 字段），然后生成 `final_evidence_manifest.json`（收录当时目录内 8 个文件，含 `precheck_env.txt` 与 `precheck_ls_remote.txt`），随后再向 `final_summary.json` 追加 `"archived_file_count": 9` 并重新覆盖写入磁盘。
- 实测核对结果（均在 Windows 默认 CRLF 文本写入模式下精确匹配）：
  - Run 1：`final_summary.json` 清单记录 `4007` 字节（`82b9bda380be...`），落盘最终文件 `4036` 字节（`e44273d7771b...`），移除 `"archived_file_count": 9` 后按 CRLF 序列化与清单 SHA-256 **精确相等**（`exact_crlf_match=True`）。
  - Run 2：`final_summary.json` 清单记录 `2447` 字节（`10840579f99e...`），落盘最终文件 `2476` 字节（`d066e21300a8...`），移除 `"archived_file_count": 9` 后按 CRLF 序列化与清单 SHA-256 **精确相等**（`exact_crlf_match=True`）。
- 其余 7/8 文件在 Run 1 与 Run 2 的 `final_evidence_manifest.json` 中全部精确匹配。

## 2. `github_api_envelope.json` 的 `raw_response_sha256` 与磁盘 `github_api_tree.json`

- `github_api_envelope.json` 中的 `raw_response_sha256` 与 `commit_api_raw_sha256` 为 HTTP 响应原始字节流的 SHA-256；
- 磁盘上的 `github_api_tree.json` 与 `github_commit_api.json` 由 runner 以 `json.dumps(..., ensure_ascii=False, indent=2) + "\n"` 格式化写入，因此磁盘文件 SHA-256 与原始 HTTP 字节流哈希不同（属 runner 既有序列化设计，未修改原始文件）。

## 3. 外层封装日志

- `runner_stdout.txt`、`runner_stderr.txt`、`run_meta.txt` 由外层 PowerShell 封装脚本在 runner 进程退出后写入，不在 runner 内置 `final_evidence_manifest.json`（8 项）内，已全部纳入本目录 `run*_all_files_sha256.*`（12 项）核验。
