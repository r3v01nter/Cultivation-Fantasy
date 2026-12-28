#!/usr/bin/env python3
"""V10.4.10 Git Tree Parity & GitHub API Tree Cross-Verifier."""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from evidence_writer import EvidenceRecorder
from production_collectors import collect_git_tree_state


def main() -> int:
    ap = argparse.ArgumentParser(description="V10.4.10 Git Tree Parity Verifier")
    ap.add_argument("--pkg-dir", default=str(SCRIPT_DIR.parent))
    ap.add_argument("--repo-root", required=True)
    ap.add_argument("--expected-head", default=None)
    ap.add_argument("--run-mode", default="STAGING_PREPUSH_LOCAL_ONLY", choices=["STAGING_PREPUSH_LOCAL_ONLY", "FINAL_REMOTE_RELEASE"])
    ap.add_argument("--github-api-tree-json", default=None)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    rec = EvidenceRecorder()
    api_p = pathlib.Path(args.github_api_tree_json).resolve() if args.github_api_tree_json else None
    data = collect_git_tree_state(
        pathlib.Path(args.pkg_dir).resolve(),
        pathlib.Path(args.repo_root).resolve(),
        args.expected_head,
        args.run_mode,
        rec,
        api_p,
    )
    ok = (
        data["actual_head_from_git_cmd"]
        and data["git_tree_exact_match"]
        and data["tracked_files_clean"]
        and (args.expected_head is None or data["actual_head"] == args.expected_head)
    )
    if args.run_mode == "FINAL_REMOTE_RELEASE":
        ok = ok and (data["remote_head"] is not None and data["remote_head"] == data["actual_head"])
        if api_p is not None:
            ok = ok and (data["github_api_tree_status"] == "VERIFIED")
    out = {k: v for k, v in data.items() if k != "entries"}
    out["passed"] = ok
    if args.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        print(f"Git Tree Parity: {'PASS' if ok else 'FAIL'} | status={data['tree_parity_status']} | head={data['actual_head']}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
