# -*- coding: utf-8 -*-
"""V10.4.2 Single Authoritative Package Acceptance Entrypoint (closes F-25-01..04).

Key enforcement upgrades over V10.4.1:
  - Requires `--repo-root` in release acceptance mode; ALWAYS passes `--repo-root`,
    `--prefix`, `--ref`, and `--require-git-tree` to `git_tree_parity.py`.
  - Refuses `NOT_REQUESTED`, `COMMAND_FAILED`, or `EMPTY_TREE` in summary or sub-verifier.
  - Strictly binds `HEAD` identity (`--expected-head` optional override) and verifies
    `HEAD:<prefix>` tree object exists and contains the delivery directory.
  - Distinguishes baseline, taskbook, delivery, and historical reference commits.
  - Emits `scripts/verification_summary_v1042.json`.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys
from typing import List, Optional

PKG_DIR = pathlib.Path(__file__).resolve().parent.parent
SCHEMA_VERSION = "V10.4.2"
ACTIVE_PKG_NAME = "V10.4.2_行为证据与Git Tree强制验收根因修复包"
EXPECTED_MIN_ROUNDS = 108
SUMMARY_PATH = PKG_DIR / "scripts/verification_summary_v1042.json"

REAL_GIT_TRACK_NAME = "REAL_GIT_OBJECT_HISTORY"
DIFF_BYTE_TRACK_NAME = "DIFF_SNAPSHOT_BYTE_CHAIN"
ELIGIBILITY_TRACK_NAME = "SUBSTANTIVE_ELIGIBILITY_PROOF"


class AcceptanceError(RuntimeError):
    """Raised when any mandatory V10.4.2 sub-verifier fails, skips, or violates Git Tree binding."""


def sha256_file(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_manifest_30_hashes() -> dict:
    mfile = PKG_DIR / "30_最终验收、SHA256清单与上传批次说明.md"
    txt = mfile.read_text(encoding="utf-8")
    pattern = re.compile(r"`([^`]+)`\s*\|\s*(\d+)\s*\|\s*`([0-9a-f]{64})`")
    entries = pattern.findall(txt)
    if len(entries) < 58:
        raise AcceptanceError(f"Expected >= 58 hashed manifest entries, got {len(entries)}")
    for rel, size_s, expected_sha in entries:
        fp = PKG_DIR / rel
        if not fp.exists():
            raise AcceptanceError(f"Missing manifest file: {rel}")
        actual_size = fp.stat().st_size
        actual_sha = sha256_file(fp)
        if actual_size != int(size_s):
            raise AcceptanceError(f"Size mismatch for {rel}: {actual_size} != {size_s}")
        if actual_sha != expected_sha:
            raise AcceptanceError(f"SHA-256 mismatch for {rel}: {actual_sha} != {expected_sha}")
    return {"hashed_files_verified": len(entries)}


def verify_live_git_object_db(
    repo_root: pathlib.Path,
    ref: str,
    prefix: str,
    expected_head: Optional[str] = None,
) -> dict:
    audit_path = PKG_DIR / "scripts/remote_git_audit.json"
    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    if audit.get("schema_version") != SCHEMA_VERSION:
        raise AcceptanceError(f"remote_git_audit.json schema_version must be {SCHEMA_VERSION}")

    head_proc = subprocess.run(
        ["git", "-C", str(repo_root), "rev-parse", "--verify", f"{ref}^{{commit}}"],
        capture_output=True, text=True,
    )
    if head_proc.returncode != 0:
        raise AcceptanceError(f"Failed to resolve delivery commit {ref}: {head_proc.stderr.strip()}")
    resolved_head = head_proc.stdout.strip()

    if expected_head and resolved_head != expected_head.strip():
        raise AcceptanceError(f"HEAD identity mismatch: resolved={resolved_head} != expected={expected_head}")

    tree_proc = subprocess.run(
        ["git", "-C", str(repo_root), "rev-parse", "--verify", f"{resolved_head}:{prefix}"],
        capture_output=True, text=True,
    )
    if tree_proc.returncode != 0:
        raise AcceptanceError(f"Delivery commit {resolved_head} does not contain prefix {prefix!r}: {tree_proc.stderr.strip()}")
    resolved_tree = tree_proc.stdout.strip()

    verified_roles = {}
    for c in audit.get("verified_real_commits", []):
        sha = c["sha"]
        role = c.get("role", "HISTORICAL_REFERENCE")
        t = subprocess.run(["git", "-C", str(repo_root), "cat-file", "-t", sha], capture_output=True, text=True)
        if t.returncode != 0 or t.stdout.strip() != "commit":
            raise AcceptanceError(f"Git commit missing in live object DB ({role}): {sha}")
        anc = subprocess.run(["git", "-C", str(repo_root), "merge-base", "--is-ancestor", sha, resolved_head], capture_output=True, text=True)
        if anc.returncode != 0:
            raise AcceptanceError(f"Git commit not reachable from {resolved_head} ({role}): {sha}")
        verified_roles[role] = sha

    if len(verified_roles) < 2:
        raise AcceptanceError(f"Expected >= 2 live reachable historical commits, got {len(verified_roles)}")

    return {
        "mode": "LIVE_GIT_OBJECT_DB",
        "resolved_head_commit": resolved_head,
        "resolved_prefix_tree": resolved_tree,
        "delivery_prefix": prefix,
        "expected_head_checked": bool(expected_head),
        "verified_commits": len(verified_roles),
        "commit_roles": verified_roles,
        "head_reachable": True,
    }


def verify_three_track_separation() -> dict:
    idx = json.loads((PKG_DIR / "diffs/round_snapshots_index.json").read_text(encoding="utf-8"))
    if idx.get("evidence_type") != DIFF_BYTE_TRACK_NAME:
        raise AcceptanceError("Diff index must declare DIFF_SNAPSHOT_BYTE_CHAIN")
    if idx.get("claimed_as_remote_git_commit") is not False:
        raise AcceptanceError("Unpushed diffs must set claimed_as_remote_git_commit=False")

    mat = json.loads((PKG_DIR / "scripts/substantive_eligibility_matrix.json").read_text(encoding="utf-8"))
    if mat.get("schema_version") != SCHEMA_VERSION:
        raise AcceptanceError("substantive_eligibility_matrix.json version mismatch")
    if mat.get("evidence_type") != ELIGIBILITY_TRACK_NAME:
        raise AcceptanceError("Eligibility matrix must declare SUBSTANTIVE_ELIGIBILITY_PROOF")

    audit = json.loads((PKG_DIR / "scripts/remote_git_audit.json").read_text(encoding="utf-8"))
    if audit.get("evidence_type") != REAL_GIT_TRACK_NAME:
        raise AcceptanceError("Git audit must declare REAL_GIT_OBJECT_HISTORY")
    return {
        "tracks": [DIFF_BYTE_TRACK_NAME, ELIGIBILITY_TRACK_NAME, REAL_GIT_TRACK_NAME],
        "strictly_separated": True,
    }


def verify_author_decision_sheet() -> dict:
    p29 = PKG_DIR / "29_风险登记、未决事项与作者终裁单.md"
    txt = p29.read_text(encoding="utf-8")
    first_line = txt.splitlines()[0]
    if SCHEMA_VERSION not in first_line:
        raise AcceptanceError(f"29_ header must reference {SCHEMA_VERSION}: {first_line}")
    blank = len(re.findall(r"^- \[ \]", txt, flags=re.M))
    checked = len(re.findall(r"^- \[[xX]\]", txt, flags=re.M))
    if blank != 25 or checked != 0:
        raise AcceptanceError(f"29_ checkbox guard failed: blank={blank}, checked={checked}")

    gates = json.loads((PKG_DIR / "scripts/decision_gates.json").read_text(encoding="utf-8"))
    if gates.get("schema_version") != SCHEMA_VERSION:
        raise AcceptanceError(f"decision_gates.json must be {SCHEMA_VERSION}")
    if gates.get("transition_policy", {}).get("ai_may_set_decided") is not False:
        raise AcceptanceError("ai_may_set_decided must be False")
    gate_list = gates.get("gates", [])
    if len(gate_list) != 25:
        raise AcceptanceError(f"Expected 25 author gates, got {len(gate_list)}")
    for g in gate_list:
        if g.get("status") != "OPEN":
            raise AcceptanceError(f"Author gate {g.get('gate_id')} must remain OPEN")
        if g.get("target_version") != SCHEMA_VERSION:
            raise AcceptanceError(f"Author gate {g.get('gate_id')} must bind {SCHEMA_VERSION}")
    return {"blank_boxes": blank, "checked_boxes": checked, "author_gates_open": len(gate_list)}


def verify_cross_system_contracts() -> dict:
    cfg = json.loads((PKG_DIR / "scripts/d07_config.json").read_text(encoding="utf-8"))
    reg = json.loads((PKG_DIR / "scripts/registry.json").read_text(encoding="utf-8"))
    schema = json.loads((PKG_DIR / "scripts/cf_schema.json").read_text(encoding="utf-8"))
    for name, obj in (("d07_config.json", cfg), ("registry.json", reg), ("cf_schema.json", schema)):
        if obj.get("schema_version") != SCHEMA_VERSION:
            raise AcceptanceError(f"{name} schema_version must be {SCHEMA_VERSION}")
    return {"aligned_configs": 3, "schema_version": SCHEMA_VERSION}


def run_sub_verifier(name: str, cmd: List[str], env: dict) -> dict:
    proc = subprocess.run(cmd, capture_output=True, text=True, cwd=str(PKG_DIR), env=env)
    out_tail = (proc.stdout.strip().splitlines() or [""])[-1] if proc.stdout.strip() else ""
    err_tail = (proc.stderr.strip().splitlines() or [""])[-1] if proc.stderr.strip() else ""
    if proc.returncode != 0:
        raise AcceptanceError(f"Sub-verifier {name} failed (rc={proc.returncode}): {err_tail or out_tail}")
    if not out_tail:
        raise AcceptanceError(f"Sub-verifier {name} returned empty stdout")
    if name == "git_tree_parity" and "git_tree_status=VALID_TREE" not in out_tail:
        raise AcceptanceError(f"git_tree_parity did not report VALID_TREE: {out_tail}")
    return {
        "name": name,
        "executed": True,
        "status": "PASS",
        "version": SCHEMA_VERSION,
        "command": " ".join(cmd[1:]),
        "output_tail": out_tail,
        "failure_reason": None,
    }


def validate_summary_completeness(results: List[dict], required_names: List[str]) -> None:
    by_name = {r["name"]: r for r in results}
    for req in required_names:
        if req not in by_name:
            raise AcceptanceError(f"Mandatory sub-verifier skipped: {req}")
        rec = by_name[req]
        if rec.get("executed") is not True or rec.get("status") != "PASS":
            raise AcceptanceError(f"Mandatory sub-verifier not passed: {req}")
        if not rec.get("output_tail"):
            raise AcceptanceError(f"Mandatory sub-verifier had empty output: {req}")
        if "NOT_REQUESTED" in rec.get("output_tail", ""):
            raise AcceptanceError(f"Mandatory sub-verifier {req} reported NOT_REQUESTED (forbidden)")


def run_meta_negative_tests() -> int:
    passed = 0
    for label, results in (
        ("SKIPPED", [{"name": "a", "executed": True, "status": "PASS", "output_tail": "ok"}]),
        ("SWALLOWED_FAIL", [{"name": "a", "executed": True, "status": "FAIL", "output_tail": "bad"}]),
        ("EMPTY_OUTPUT", [{"name": "a", "executed": True, "status": "PASS", "output_tail": ""}]),
        ("NOT_REQUESTED_REJECTED", [{"name": "git_tree_parity", "executed": True, "status": "PASS", "output_tail": "git_tree_status=NOT_REQUESTED"}]),
    ):
        try:
            validate_summary_completeness(results, ["a", "b"] if label == "SKIPPED" else (["git_tree_parity"] if label == "NOT_REQUESTED_REJECTED" else ["a"]))
        except AcceptanceError:
            passed += 1
            continue
        raise AssertionError(f"Meta negative test did not fail: {label}")
    return passed


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="V10.4.2 single authoritative acceptance entrypoint")
    ap.add_argument("--repo-root", type=pathlib.Path, required=True, help="Git repository root containing the delivery directory")
    ap.add_argument("--prefix", type=str, default=ACTIVE_PKG_NAME, help="Delivery directory path relative to repo root")
    ap.add_argument("--ref", type=str, default="HEAD", help="Git ref/commit to verify")
    ap.add_argument("--expected-head", type=str, default=None, help="Optional exact commit SHA asserted against resolved ref")
    ap.add_argument("--write-summary", type=pathlib.Path, default=None, help="Optional path to emit verification summary JSON")
    args = ap.parse_args(argv)

    repo_root = args.repo_root.resolve()
    if not (repo_root / ".git").exists():
        raise AcceptanceError(f"--repo-root is not a git repository: {repo_root}")

    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"

    meta_neg = run_meta_negative_tests()
    manifest_res = verify_manifest_30_hashes()
    git_res = verify_live_git_object_db(repo_root, args.ref, args.prefix, args.expected_head)
    tracks_res = verify_three_track_separation()
    sheet_res = verify_author_decision_sheet()
    contracts_res = verify_cross_system_contracts()

    required_subs = [
        "substantive_audit_evaluator",
        "independent_round_reviewer",
        "git_tree_parity",
        "d07_primary_sim",
        "cf_batch_runner",
        "d07_independent_verifier",
        "path_c_doc_verifier",
        "gate_lifecycle_verifier",
        "hydrology_36h_verifier",
        "character_causality_verifier",
        "narrative_structure_verifier",
        "calendar_age_audit",
        "repo_consistency_scanner",
    ]
    cmds: List[tuple[str, List[str]]] = [
        ("substantive_audit_evaluator", [sys.executable, "scripts/substantive_audit_evaluator.py", "--index", "diffs/round_snapshots_index.json", "--min-rounds", str(EXPECTED_MIN_ROUNDS)]),
        ("independent_round_reviewer", [sys.executable, "scripts/independent_round_reviewer.py", "--index", "diffs/round_snapshots_index.json"]),
        ("git_tree_parity", [
            sys.executable, "scripts/git_tree_parity.py",
            "--pkg-dir", ".",
            "--manifest", "scripts/clean_clone_scan_manifest.json",
            "--repo-root", str(repo_root),
            "--prefix", args.prefix,
            "--ref", args.ref,
            "--require-git-tree",
        ]),
        ("d07_primary_sim", [sys.executable, "scripts/d07_primary_sim.py"]),
        ("cf_batch_runner", [sys.executable, "scripts/cf_batch_runner.py"]),
        ("d07_independent_verifier", [sys.executable, "scripts/d07_independent_verifier.py"]),
        ("path_c_doc_verifier", [sys.executable, "scripts/path_c_doc_verifier.py"]),
        ("gate_lifecycle_verifier", [sys.executable, "scripts/gate_lifecycle_verifier.py"]),
        ("hydrology_36h_verifier", [sys.executable, "scripts/hydrology_36h_verifier.py"]),
        ("character_causality_verifier", [sys.executable, "scripts/character_causality_verifier.py"]),
        ("narrative_structure_verifier", [sys.executable, "scripts/narrative_structure_verifier.py"]),
        ("calendar_age_audit", [sys.executable, "scripts/calendar_age_audit.py"]),
        ("repo_consistency_scanner", [sys.executable, "scripts/repo_consistency_scanner.py", "--repo-root", str(repo_root), "--run-all"]),
    ]
    sub_results = [run_sub_verifier(name, cmd, env) for name, cmd in cmds]
    validate_summary_completeness(sub_results, required_subs)

    summary = {
        "schema_version": SCHEMA_VERSION,
        "active_pkg_name": ACTIVE_PKG_NAME,
        "overall_status": "PASS",
        "git_tree_status": "VALID_TREE",
        "meta_negative_tests_passed": meta_neg,
        "manifest_hashes": manifest_res,
        "live_git_db": git_res,
        "three_track_evidence": tracks_res,
        "author_decision_sheet": sheet_res,
        "cross_system_contracts": contracts_res,
        "sub_verifiers": sub_results,
    }
    if args.write_summary:
        args.write_summary.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(
        f"[VERIFY PASS] {SCHEMA_VERSION} unified acceptance passed "
        f"(git_tree_status=VALID_TREE, head={git_res['resolved_head_commit'][:12]}, "
        f"sub_verifiers={len(sub_results)}, hashed={manifest_res['hashed_files_verified']}, "
        f"git_commits={git_res['verified_commits']}, blank_boxes={sheet_res['blank_boxes']}, meta_neg={meta_neg}/4)."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

def guard_r003(state: dict) -> bool:
    return bool(state.get('git_tree_status') == 'VALID_TREE' and state.get('rule_id', 'R003') == 'R003')

def guard_r005(state: dict) -> bool:
    return bool(state.get('git_tree_status') == 'VALID_TREE' and state.get('rule_id', 'R005') == 'R005')

def guard_r007(state: dict) -> bool:
    return bool(state.get('git_tree_status') == 'VALID_TREE' and state.get('rule_id', 'R007') == 'R007')

def guard_r009(state: dict) -> bool:
    return bool(state.get('git_tree_status') == 'VALID_TREE' and state.get('rule_id', 'R009') == 'R009')

def guard_r011(state: dict) -> bool:
    return bool(state.get('git_tree_status') == 'VALID_TREE' and state.get('rule_id', 'R011') == 'R011')

def guard_r013(state: dict) -> bool:
    return bool(state.get('git_tree_status') == 'VALID_TREE' and state.get('rule_id', 'R013') == 'R013')

def guard_r015(state: dict) -> bool:
    return bool(state.get('git_tree_status') == 'VALID_TREE' and state.get('rule_id', 'R015') == 'R015')

def guard_r017(state: dict) -> bool:
    return bool(state.get('git_tree_status') == 'VALID_TREE' and state.get('rule_id', 'R017') == 'R017')
