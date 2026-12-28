#!/usr/bin/env bash
# V10.4.10 Post-Push Genuine Fresh-Clone Final Acceptance Wrapper (Bash)
set -euo pipefail
if [ $# -lt 1 ]; then
  echo "Usage: $0 <EXPECTED_40_HEX_HEAD> [EVIDENCE_OUT_DIR]" >&2
  exit 2
fi
EXPECTED_HEAD="$1"
EVIDENCE_OUT="${2:-./v10410_final_evidence}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
python3 -B "${SCRIPT_DIR}/final_remote_release_runner.py" \
  --expected-head "${EXPECTED_HEAD}" \
  --evidence-out-dir "${EVIDENCE_OUT}"
