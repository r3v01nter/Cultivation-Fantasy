#!/usr/bin/env python3
"""V10.4.8 Unified Package Verification Entrypoint (Closes V47-02, V47-03, V47-10).

Strictly separates two modes:
  - Default (`FINAL_PASS` mode): runs ALL 6 checks including strict remote origin/main HEAD binding.
    `overall_pass` is True ONLY when ALL 6 gates succeed AND remote_github_head_verified == True.
  - `--staging-prepush-only`: runs local checks for pre-push staging; ALWAYS sets `overall_pass = False`
    and `remote_github_head_verified = False`, while reporting `staging_local_pass` separately.
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import pathlib
import platform
import subprocess
import sys
import time

sys.dont_write_bytecode = True
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"

PKG_ROOT = pathlib.Path(__file__).resolve().parent.parent
VERSION = "V10.4.8"
GITHUB_PARENT_HEAD = "87c1f101d82b38a874c0c41713790b7690da1645"


def run_step(name: str, cmd: list[str], cwd: pathlib.Path) -> tuple[dict, dict | None]:
    t0 = time.monotonic()
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    dt = round(time.monotonic() - t0, 3)
    parsed = None
    try:
        parsed = json.loads(p.stdout)
    except Exception:
        parsed = None
    step = {
        "name": name,
        "cmd": " ".join(cmd),
        "rc": p.returncode,
        "duration_sec": dt,
        "stdout_tail": p.stdout.strip().splitlines()[-80:],
        "stderr_tail": p.stderr.strip().splitlines()[-8:],
    }
    return step, parsed


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo-root", required=True)
    ap.add_argument("--expected-head", required=True)
    ap.add_argument("--staging-prepush-only", action="store_true")
    ap.add_argument("--write-summary", action="store_true")
    ap.add_argument("--skip-mutations", action="store_true", help="Internal flag used only by mutation runner to prevent recursion")
    args = ap.parse_args()

    py = sys.executable
    steps_spec = [
        ("wired_production_gate", [py, "-B", str(PKG_ROOT / "scripts" / "wired_production_gate.py")]),
        ("substantive_audit_evaluator", [py, "-B", str(PKG_ROOT / "scripts" / "substantive_audit_evaluator.py")]),
        ("primary_round_tests", [py, "-B", str(PKG_ROOT / "tests" / "primary_round_tests.py")]),
        ("independent_round_reviewer", [py, "-B", str(PKG_ROOT / "tests" / "independent_round_reviewer.py")]),
    ]
    if not args.skip_mutations:
        steps_spec.append(("real_system_mutation_tests", [py, "-B", str(PKG_ROOT / "tests" / "real_system_mutation_tests.py")]))
    parity_cmd = [
        py, "-B", str(PKG_ROOT / "scripts" / "git_tree_parity.py"),
        "--repo-root", args.repo_root,
        "--expected-head", args.expected_head,
    ]
    if args.staging_prepush_only:
        parity_cmd.append("--staging-prepush-only")
    steps_spec.append(("git_tree_parity", parity_cmd))

    results = []
    parsed_by_name: dict[str, dict | None] = {}
    for name, cmd in steps_spec:
        st, pdata = run_step(name, cmd, PKG_ROOT)
        results.append(st)
        parsed_by_name[name] = pdata

    parity = parsed_by_name.get("git_tree_parity") or {}
    checks_passed = sum(1 for r in results if r["rc"] == 0)
    checks_total = len(results)
    all_steps_rc0 = (checks_passed == checks_total)

    remote_verified = bool(parity.get("remote_github_head_verified", False))
    local_matches_remote = bool(parity.get("local_head_matches_remote", False))
    clean_clone_verified = (remote_verified and bool(parity.get("clean_worktree", False)))
    tree_parity_verified = bool(parity.get("tree_parity_verified", False))
    manifest_100 = bool(parity.get("manifest_coverage_100pct", False))
    hist_ok = bool(parity.get("historical_baselines_verified", False))

    # V47-02 / V47-03: overall_pass MUST be False if ANY of the 6 final gates is False!
    final_overall_pass = (
        all_steps_rc0
        and remote_verified
        and clean_clone_verified
        and local_matches_remote
        and tree_parity_verified
        and manifest_100
        and hist_ok
        and (not args.staging_prepush_only)
    )
    staging_local_pass = (all_steps_rc0 and tree_parity_verified and manifest_100 and hist_ok)

    all_files = sorted(p for p in PKG_ROOT.rglob("*") if p.is_file())
    ev_dir = PKG_ROOT / "evidence"
    # V47-10: Explicitly separate pre_summary_files and final_package_files (exact 100 matching final Git Tree!)
    missing_ev = sum(
        1 for fn in ("verification_summary_v1048.json", "independent_audit_results_v1048.json", "mutation_attack_log_v1048.json")
        if not (ev_dir / fn).is_file()
    )
    pre_summary_files = len(all_files)
    final_package_files = pre_summary_files + (missing_ev if args.write_summary else 0)
    max_bytes = max(p.stat().st_size for p in all_files)

    summary = {
        "version": VERSION,
        "run_mode": ("STAGING_PREPUSH_LOCAL_ONLY" if args.staging_prepush_only else "FINAL_REMOTE_RELEASE"),
        "audit_identity": "delivery_side_local_self_test",
        "claims_external_signed": False,
        "github_parent_head_before_push": GITHUB_PARENT_HEAD,
        "utc_timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "python_version": platform.python_version(),
        "os_platform": platform.platform(),
        "expected_head": args.expected_head,
        "actual_head": parity.get("local_head"),
        "remote_main_head": parity.get("remote_main_head"),
        "remote_github_head_verified": remote_verified,
        "clean_clone_verified": clean_clone_verified,
        "local_head_matches_remote": local_matches_remote,
        "tree_parity_verified": tree_parity_verified,
        "manifest_coverage_100pct": manifest_100,
        "historical_baselines_verified": hist_ok,
        "pre_summary_files": pre_summary_files,
        "final_package_files": final_package_files,
        "max_file_bytes": max_bytes,
        "checks_passed": checks_passed,
        "checks_total": checks_total,
        "staging_local_pass": staging_local_pass,
        "overall_pass": final_overall_pass,
        "steps": results,
    }

    if args.write_summary:
        ev_dir.mkdir(parents=True, exist_ok=True)
        (ev_dir / "verification_summary_v1048.json").write_bytes(
            (json.dumps(summary, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
        )
        if parsed_by_name.get("independent_round_reviewer"):
            (ev_dir / "independent_audit_results_v1048.json").write_bytes(
                (json.dumps(parsed_by_name["independent_round_reviewer"], ensure_ascii=False, indent=2) + "\n").encode("utf-8")
            )
        if parsed_by_name.get("real_system_mutation_tests"):
            (ev_dir / "mutation_attack_log_v1048.json").write_bytes(
                (json.dumps(parsed_by_name["real_system_mutation_tests"], ensure_ascii=False, indent=2) + "\n").encode("utf-8")
            )

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    # Exit 0 ONLY on FINAL_PASS (or when --staging-prepush-only passes all local checks cleanly)
    if args.staging_prepush_only:
        return 0 if staging_local_pass else 1
    return 0 if final_overall_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
