#!/usr/bin/env python3
"""V10.4.6 Unified Fail-Closed Acceptance Entrypoint (ZERO hardcoded PASS constants).
Closes F-005, F-017, F-022..F-027:
- Strictly requires --repo-root and --expected-head.
- Executes all 5 verification stages live and aggregates real exit codes, stdout/stderr,
  timestamps, Python/OS environment, and live Git HEAD.
"""
import argparse
import datetime
import json
import platform
import subprocess
import sys
import time
from pathlib import Path

PKG_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = PKG_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from v1046_common import VERSION


def run_step(name: str, cmd: list, cwd: Path) -> dict:
    t0 = time.monotonic()
    proc = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True, timeout=180)
    dt = round(time.monotonic() - t0, 3)
    return {
        "name": name,
        "cmd": " ".join(cmd),
        "rc": proc.returncode,
        "duration_sec": dt,
        "stdout_tail": proc.stdout.strip().splitlines()[-5:] if proc.stdout.strip() else [],
        "stderr_tail": proc.stderr.strip().splitlines()[-5:] if proc.stderr.strip() else [],
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="V10.4.6 Unified Fail-Closed Package Verifier")
    ap.add_argument("--repo-root", required=True, help="Local Git repo root")
    ap.add_argument("--expected-head", required=True, help="Expected 40-char hex Git HEAD SHA")
    ap.add_argument("--write-summary", action="store_true", help="Write evidence/verification_summary_v1046.json")
    args = ap.parse_args()

    repo_root = Path(args.repo_root).resolve()
    expected_head = args.expected_head.strip()

    # Live actual_head check
    gp = subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(repo_root), capture_output=True, text=True)
    actual_head = gp.stdout.strip() if gp.returncode == 0 else ""

    steps = [
        ("wired_production_gate", [sys.executable, str(SCRIPTS_DIR / "wired_production_gate.py")]),
        ("substantive_audit_evaluator", [sys.executable, str(SCRIPTS_DIR / "substantive_audit_evaluator.py")]),
        ("primary_round_tests", [sys.executable, str(PKG_ROOT / "tests" / "primary_round_tests.py")]),
        ("independent_round_reviewer", [sys.executable, str(PKG_ROOT / "tests" / "independent_round_reviewer.py")]),
        ("git_tree_parity", [
            sys.executable, str(SCRIPTS_DIR / "git_tree_parity.py"),
            "--repo-root", str(repo_root),
            "--expected-head", expected_head,
        ]),
    ]

    results = [run_step(name, cmd, PKG_ROOT) for name, cmd in steps]
    passed_count = sum(1 for r in results if r["rc"] == 0)
    overall_pass = (passed_count == len(steps) and actual_head == expected_head and len(actual_head) == 40)

    pkg_files = [p for p in PKG_ROOT.rglob("*") if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"]
    summary = {
        "version": VERSION,
        "audit_scope_declaration": "delivery_side_local_verification_only_not_external_third_party_signoff",
        "claims_external_signed": False,
        "utc_timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "python_version": platform.python_version(),
        "os_platform": platform.platform(),
        "expected_head": expected_head,
        "actual_head": actual_head,
        "total_files": len(pkg_files),
        "max_file_bytes": max((p.stat().st_size for p in pkg_files), default=0),
        "checks_passed": passed_count,
        "checks_total": len(steps),
        "overall_pass": overall_pass,
        "steps": results,
    }
    if args.write_summary:
        (PKG_ROOT / "evidence" / "verification_summary_v1046.json").write_text(
            json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if overall_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
