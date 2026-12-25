#!/usr/bin/env bash
set -euo pipefail
if [ "$#" -lt 2 ]; then
  echo "Usage: $0 <EXPECTED_HEAD_SHA> <EVIDENCE_OUT_DIR>" >&2
  exit 2
fi
export GIT_TERMINAL_PROMPT=0
export PYTHONDONTWRITEBYTECODE=1
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
python3 -B "${SCRIPT_DIR}/final_remote_release_runner.py" --expected-head "$1" --evidence-out-dir "$2"
