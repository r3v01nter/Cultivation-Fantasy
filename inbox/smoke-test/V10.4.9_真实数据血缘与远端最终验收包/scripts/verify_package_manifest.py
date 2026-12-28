#!/usr/bin/env python3
"""V10.4.9 Unified Package Acceptance Entrypoint (Layer 4 of 4: Pure Aggregator).

Strictly separates:
- STAGING_PREPUSH_LOCAL_ONLY (pre-push local checks; overall_pass MUST remain False!)
- FINAL_REMOTE_RELEASE (post-push clean-clone remote HEAD + Git Tree + optional GitHub API Tree)
"""
from __future__ import annotations

import argparse
import ast
import datetime
import json
import pathlib
import sys
from typing import Any

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from evidence_writer import EvidenceRecorder
from production_collectors import verify_historical_baselines_on_disk
from substantive_audit_evaluator import evaluate_package_rounds
from v1049_common import VERSION, sha256_bytes
from wired_production_gate import evaluate_wired_production_gate


def _detect_hardcoded_pass_in_evaluator(pkg_dir: pathlib.Path) -> bool:
    """AST-check substantive_audit_evaluator.py for injected hardcoded PASS bypasses."""
    ev = pkg_dir / "scripts" / "substantive_audit_evaluator.py"
    if not ev.is_file():
        return True
    src = ev.read_text(encoding="utf-8")
    if "HARDCODED_PASS" in src or '"passed": True' in src:
        return True
    try:
        tree = ast.parse(src, filename=str(ev))
    except SyntaxError:
        return True
    for node in ast.walk(tree):
        if isinstance(node, ast.Return) and isinstance(node.value, ast.Constant) and node.value.value is True:
            return True
    return False


def main() -> int:
    ap = argparse.ArgumentParser(description="V10.4.9 Unified Verification Entrypoint")
    ap.add_argument("--pkg-dir", default=str(SCRIPT_DIR.parent))
    ap.add_argument("--repo-root", required=True)
    ap.add_argument("--staging-prepush-only", action="store_true")
    ap.add_argument("--final-remote-release", action="store_true")
    ap.add_argument("--expected-head", default=None)
    ap.add_argument("--github-api-tree-json", default=None)
    ap.add_argument("--skip-mutations", action="store_true", help="Internal flag for mutation runner subprocess calls to prevent recursion")
    ap.add_argument("--write-summary", action="store_true")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    if args.staging_prepush_only and args.final_remote_release:
        print(json.dumps({"error": "CONFLICTING_RUN_MODES", "overall_pass": False}))
        return 2
    run_mode = "FINAL_REMOTE_RELEASE" if args.final_remote_release else "STAGING_PREPUSH_LOCAL_ONLY"

    pkg_dir = pathlib.Path(args.pkg_dir).resolve()
    repo_root = pathlib.Path(args.repo_root).resolve()
    api_tree_p = pathlib.Path(args.github_api_tree_json).resolve() if args.github_api_tree_json else None

    recorder = EvidenceRecorder()
    errors: list[str] = []

    # Check 0: Guard against hardcoded PASS tampering in evaluator
    if _detect_hardcoded_pass_in_evaluator(pkg_dir):
        errors.append("HARDCODED_PASS_DETECTED")

    # Check 1: Historical frozen baselines (V10.4.5=92, V10.4.6=99, V10.4.7=100, V10.4.8=100)
    hist_res = verify_historical_baselines_on_disk(pkg_dir, repo_root, recorder)
    if not hist_res["historical_dirs_unchanged"]:
        errors.extend(hist_res["errors"])

    # Check 2: Substantive audit metadata + 25 blank author checkboxes
    eval_res = evaluate_package_rounds(pkg_dir)
    if not eval_res["passed"]:
        errors.extend(eval_res["errors"])

    # Check 3: Primary 324-rule 4-cell offline replay test
    rc_pri, _o_pri, err_pri, pri_json = recorder.run_cmd(
        "test:primary_round_tests",
        [sys.executable, "-B", str(pkg_dir / "tests" / "primary_round_tests.py"), "--pkg-dir", str(pkg_dir), "--json"],
        cwd=pkg_dir,
        parse_json=True,
    )
    pri_ok = (rc_pri == 0 and isinstance(pri_json, dict) and pri_json.get("all_passed") is True)
    if not pri_ok:
        errors.append(f"PRIMARY_REPLAY_FAILED:rc={rc_pri}")

    # Check 4: Independent round reviewer (strict boundary, shared v1049_common disclosed)
    indep_cmd = [
        sys.executable, "-B", str(pkg_dir / "tests" / "independent_round_reviewer.py"),
        "--pkg-dir", str(pkg_dir), "--json",
    ]
    rc_ind, _o_ind, err_ind, ind_json = recorder.run_cmd(
        "test:independent_round_reviewer",
        indep_cmd,
        cwd=pkg_dir,
        parse_json=True,
    )
    ind_ok = (rc_ind == 0 and isinstance(ind_json, dict) and ind_json.get("all_passed") is True)
    if not ind_ok:
        errors.append(f"INDEPENDENT_REVIEW_FAILED:rc={rc_ind}")

    # Check 5: Real-system mutation attacks M01..M14 (unless --skip-mutations for child calls)
    mut_json: dict[str, Any] | None = None
    if args.skip_mutations:
        mut_path = pkg_dir / "evidence" / "mutation_attack_log_v1049.json"
        if mut_path.is_file():
            mut_json = json.loads(mut_path.read_text(encoding="utf-8"))
        mut_ok = True
    else:
        mut_cmd = [
            sys.executable, "-B", str(pkg_dir / "tests" / "real_system_mutation_tests.py"),
            "--pkg-dir", str(pkg_dir), "--repo-root", str(repo_root), "--json",
        ]
        rc_mut, _o_mut, _err_mut, mut_json = recorder.run_cmd(
            "test:real_system_mutation_tests",
            mut_cmd,
            cwd=pkg_dir,
            parse_json=True,
            timeout=240,
        )
        mut_ok = (rc_mut == 0 and isinstance(mut_json, dict) and mut_json.get("all_passed") is True)
        if not mut_ok:
            errors.append(f"MUTATION_ATTACKS_FAILED:rc={rc_mut}")

    # Check 6: Wired Production Gate (15/15 real-collector validators + 6x5 fault probes)
    import tempfile as _tf
    _tmp_ev_dir = _tf.TemporaryDirectory(prefix="v1049_ev_")
    raw_ev_target = (pathlib.Path(_tmp_ev_dir.name) / "collector_raw_evidence_v1049.json") if args.write_summary else None
    gate_res = evaluate_wired_production_gate(
        pkg_dir=pkg_dir,
        repo_root=repo_root,
        expected_head=args.expected_head,
        run_mode=run_mode,
        primary_test_json=pri_json,
        indep_review_json=ind_json,
        mutation_json=mut_json,
        github_api_tree_json=api_tree_p,
        write_raw_evidence_to=raw_ev_target,
    )
    if not gate_res["all_15_passed"]:
        for vname, vres in gate_res["validator_results"].items():
            if not vres["passed"]:
                errors.append(f"VALIDATOR_FAILED:{vname}:{vres['code']}")
        if not gate_res["fault_injection_probes"]["all_probes_rejected"]:
            errors.append("FAULT_INJECTION_PROBES_FAILED")

    gt_sum = gate_res["git_tree_summary"]
    if args.expected_head and gt_sum["actual_head"] != args.expected_head:
        errors.append("EXPECTED_HEAD_MISMATCH")
    if not gt_sum["tracked_files_clean"]:
        errors.append("DIRTY_WORKTREE")
    if not gt_sum["git_tree_exact_match"]:
        errors.append("GIT_TREE_MISMATCH")

    # Strict FINAL_REMOTE_RELEASE boundary
    remote_head_verified = False
    clean_clone_verified = False
    github_api_tree_verified = False

    if run_mode == "FINAL_REMOTE_RELEASE":
        if not args.expected_head:
            errors.append("FINAL_REQUIRES_EXPECTED_HEAD")
        if gt_sum["remote_head"] is None or gt_sum["remote_head"] != gt_sum["actual_head"]:
            errors.append("REMOTE_HEAD_UNVERIFIED")
        else:
            remote_head_verified = True
        if gt_sum["tracked_files_clean"] and gt_sum["git_tree_exact_match"] and remote_head_verified:
            clean_clone_verified = True
        if api_tree_p is not None:
            if gt_sum["github_api_tree_status"] == "VERIFIED":
                github_api_tree_verified = True
            else:
                errors.append("GITHUB_API_TREE_MISMATCH")

    checks = {
        "historical_baselines": hist_res["historical_dirs_unchanged"],
        "substantive_evaluator": eval_res["passed"] and ("HARDCODED_PASS_DETECTED" not in errors),
        "primary_replay_324": pri_ok,
        "independent_reviewer_324": ind_ok,
        "mutation_attacks_14": mut_ok,
        "wired_production_gate_15": gate_res["all_15_passed"],
    }
    staging_checks_passed = sum(1 for v in checks.values() if v)
    staging_local_pass = (staging_checks_passed == 6 and not errors)

    # CRITICAL V48-12 RULE: In STAGING_PREPUSH_LOCAL_ONLY, overall_pass MUST ALWAYS BE False!
    final_remote_release_pass = (
        run_mode == "FINAL_REMOTE_RELEASE"
        and staging_local_pass
        and remote_head_verified
        and clean_clone_verified
        and (api_tree_p is None or github_api_tree_verified)
    )
    overall_pass = final_remote_release_pass

    summary = {
        "schema_version": VERSION,
        "generated_at_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "run_mode": run_mode,
        "staging_checks_passed": staging_checks_passed,
        "staging_checks_total": 6,
        "staging_local_pass": staging_local_pass,
        "final_remote_release_pass": final_remote_release_pass,
        "remote_github_head_verified": remote_head_verified,
        "clean_clone_verified": clean_clone_verified,
        "github_api_tree_verified": github_api_tree_verified,
        "overall_pass": overall_pass,
        "overall_status_label": (
            "FINAL_REMOTE_RELEASE_PASS" if overall_pass
            else ("STAGING_LOCAL_PASS_ONLY_NOT_FINAL" if staging_local_pass else "FAILED")
        ),
        "checks": checks,
        "candidate_guard_rules": eval_res["candidate_guard_rules"],
        "replay_4cell_evidence_count": pri_json.get("rounds_passed", 0) if isinstance(pri_json, dict) else 0,
        "deduplicated_root_cause_clusters": eval_res["deduplicated_root_cause_clusters"],
        "validators_passed": gate_res["validators_passed"],
        "validators_total": gate_res["validators_total"],
        "fault_probes_rejected": gate_res["fault_injection_probes"]["all_probes_rejected"],
        "shared_runtime_modules": gate_res["shared_runtime_modules"],
        "git_tree_summary": gt_sum,
        "errors": errors,
    }

    if args.write_summary:
        import shutil as _sh
        if raw_ev_target and raw_ev_target.is_file():
            _sh.copy2(raw_ev_target, pkg_dir / "evidence" / "collector_raw_evidence_v1049.json")
        if isinstance(ind_json, dict):
            (pkg_dir / "evidence" / "independent_audit_results_v1049.json").write_text(
                json.dumps(ind_json, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
        if isinstance(mut_json, dict):
            (pkg_dir / "evidence" / "mutation_attack_log_v1049.json").write_text(
                json.dumps(mut_json, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
        out_p = pkg_dir / "evidence" / "verification_summary_v1049.json"
        out_p.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    _tmp_ev_dir.cleanup()

    if args.json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    else:
        print(
            f"V10.4.9 [{run_mode}] staging={staging_checks_passed}/6 "
            f"staging_local_pass={staging_local_pass} overall_pass={overall_pass} errors={errors}"
        )

    if run_mode == "STAGING_PREPUSH_LOCAL_ONLY":
        return 0 if staging_local_pass else 1
    return 0 if final_remote_release_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
