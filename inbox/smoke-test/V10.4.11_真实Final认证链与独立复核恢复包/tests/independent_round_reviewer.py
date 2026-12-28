#!/usr/bin/env python3
"""V10.4.11 Independent 324-Round Historical Reviewer (V410-04).
Restores real execution of the frozen read-only V10.4.9 independent_round_reviewer.py
against V10.4.9's read-only diffs/ & snapshots (324 rounds, 309 chain edges, double-hash, 17 root-cause clusters).
Fail-Closed: if the historical V10.4.9 reviewer or any diff shard is missing or fails,
returns status=UNKNOWN/NOT_RUN and all_passed=False (NEVER degrades to manifest-only check).
"""
import argparse
import hashlib
import json
import os
import pathlib
import subprocess
import sys
from datetime import datetime, timezone

VERSION = "V10.4.11"
SHARED_DEPENDENCIES = ["v10411_common"]
V1049_DIR_NAME = "V10.4.9_真实数据血缘与远端最终验收包"


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def run_historical_324_independent_review(history_root: pathlib.Path) -> dict:
    started = _utc_now()
    v49_dir = history_root / V1049_DIR_NAME
    v49_reviewer = v49_dir / "tests" / "independent_round_reviewer.py"

    if not v49_dir.is_dir() or not v49_reviewer.is_file():
        return {
            "schema_version": VERSION,
            "status": "NOT_RUN_MISSING_HISTORICAL_REVIEWER",
            "historical_source_dir": str(v49_dir),
            "verified_rounds": 0,
            "chain_edges_verified": 0,
            "double_hash_verified": 0,
            "candidate_guard_rules": 0,
            "offline_replay_rounds": 0,
            "deduplicated_root_cause_clusters": 0,
            "all_passed": False,
            "errors": [f"HISTORICAL_V1049_REVIEWER_MISSING:{v49_reviewer}"],
        }

    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONUTF8"] = "1"
    cmd = [sys.executable, "-B", str(v49_reviewer), "--pkg-dir", str(v49_dir), "--json"]
    proc = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=180)
    finished = _utc_now()

    if proc.returncode != 0:
        return {
            "schema_version": VERSION,
            "status": "EXECUTED_FAILED",
            "returncode": proc.returncode,
            "started_utc": started,
            "finished_utc": finished,
            "stdout_sha256": hashlib.sha256(proc.stdout.encode("utf-8")).hexdigest(),
            "stderr_excerpt": proc.stderr[:1000],
            "verified_rounds": 0,
            "chain_edges_verified": 0,
            "double_hash_verified": 0,
            "all_passed": False,
            "errors": [f"HISTORICAL_REVIEWER_NONZERO_RC:{proc.returncode}"],
        }

    try:
        parsed = json.loads(proc.stdout)
    except Exception as exc:
        return {
            "schema_version": VERSION,
            "status": "UNKNOWN_INVALID_JSON",
            "returncode": proc.returncode,
            "all_passed": False,
            "errors": [f"INVALID_JSON_FROM_V1049_REVIEWER:{exc}"],
        }

    v_rounds = int(parsed.get("verified_rounds", 0))
    c_edges = int(parsed.get("chain_edges_verified", 0))
    c_expected = int(parsed.get("chain_edges_expected", 0))
    d_hash = int(parsed.get("double_hash_verified", 0))
    diff_sha = int(parsed.get("diff_sha_verified", 0))
    stages = int(parsed.get("stages_verified", 0))
    cand_rules = int(parsed.get("candidate_guard_rules", 0))
    clusters = int(parsed.get("deduplicated_root_cause_clusters", 0))
    sub_passed = bool(parsed.get("all_passed"))
    errs = list(parsed.get("errors", []))

    passed = (
        sub_passed
        and v_rounds == 324
        and c_edges == 309
        and c_edges == c_expected
        and d_hash == 324
        and diff_sha == 324
        and stages == 12
        and cand_rules == 324
        and clusters == 17
        and len(errs) == 0
    )

    return {
        "schema_version": VERSION,
        "status": "EXECUTED_PASS" if passed else "EXECUTED_FAILED",
        "historical_source_package": V1049_DIR_NAME,
        "historical_reviewer_relpath": f"{V1049_DIR_NAME}/tests/independent_round_reviewer.py",
        "historical_reviewer_sha256": hashlib.sha256(v49_reviewer.read_bytes()).hexdigest(),
        "read_only_execution": True,
        "shared_dependencies": list(SHARED_DEPENDENCIES),
        "started_utc": started,
        "finished_utc": finished,
        "returncode": proc.returncode,
        "raw_stdout_sha256": hashlib.sha256(proc.stdout.encode("utf-8")).hexdigest(),
        "verified_rounds": v_rounds,
        "offline_replay_rounds": v_rounds,
        "candidate_guard_rules": cand_rules,
        "deduplicated_root_cause_clusters": clusters,
        "chain_edges_verified": c_edges,
        "chain_edges_expected": c_expected,
        "double_hash_verified": d_hash,
        "diff_sha_verified": diff_sha,
        "stages_verified": stages,
        "failed_rounds": 324 - v_rounds,
        "all_passed": passed,
        "errors": errs,
        "raw_v1049_summary": parsed,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="V10.4.11 Independent 324-Round Historical Reviewer")
    ap.add_argument("--history-root", default=str(pathlib.Path(__file__).resolve().parent.parent.parent))
    ap.add_argument("--write-out", default=None)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    res = run_historical_324_independent_review(pathlib.Path(args.history_root).resolve())
    if args.write_out:
        pathlib.Path(args.write_out).write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(
            f"V10.4.11 Historical 324-Round Reviewer: status={res['status']} | "
            f"rounds={res['verified_rounds']}/324 | edges={res['chain_edges_verified']}/309 | "
            f"double_hash={res['double_hash_verified']}/324 | clusters={res['deduplicated_root_cause_clusters']} | PASS={res['all_passed']}"
        )
    return 0 if res["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
