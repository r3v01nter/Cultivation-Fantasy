#!/usr/bin/env python3
"""V10.4.11 Substantive Defect Closure Evaluator (V410-03).
Strictly reduces closure status for V410-01..V410-12 from real verifier outputs,
negative mutation logs, before-repro logs, auth-matrix logs, and 324-round historical review.
ZERO hardcoded defect counts; report file existence NEVER counts as closure.
"""
import argparse
import json
import pathlib
import sys
from typing import Dict, List

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from v10411_common import VERSION


def _load_json(p: pathlib.Path) -> dict:
    if not p.is_file():
        return {}
    return json.loads(p.read_text(encoding="utf-8"))


def evaluate_substantive_closure(pkg_dir: pathlib.Path) -> dict:
    ev = pkg_dir / "evidence"
    hist_324 = _load_json(ev / "historical_324_independent_review_v10411.json")
    dryrun = _load_json(ev / "final_dryrun_evidence_v10411.json")
    mut = _load_json(ev / "mutation_and_auth_evidence_v10411.json")
    sem = _load_json(ev / "character_semantic_review_v10411.json")

    mut_by_id: Dict[str, dict] = {m["id"]: m for m in mut.get("mutations", []) if isinstance(m, dict) and "id" in m}
    auth_cases: Dict[str, dict] = {a["id"]: a for a in mut.get("auth_matrix", []) if isinstance(a, dict) and "id" in a}

    def m_ok(mid: str) -> bool:
        return bool(mut_by_id.get(mid, {}).get("rejected_as_expected"))

    def m_code(mid: str) -> str:
        return str(mut_by_id.get(mid, {}).get("observed_error_code", "NOT_RUN"))

    def a_ok(aid: str) -> bool:
        return bool(auth_cases.get(aid, {}).get("passed"))

    ledger: List[dict] = []

    def add_row(did: str, sev: str, fix_loc: str, ev_id: str, mut_ids: List[str], cond: bool, pending_reason: str = ""):
        if cond:
            status = "CLOSED_BY_EVIDENCE"
        elif pending_reason:
            status = pending_reason
        else:
            status = "OPEN_OR_UNVERIFIED"
        ledger.append({
            "defect_id": did,
            "severity": sev,
            "fix_location": fix_loc,
            "evidence_id": ev_id,
            "mutation_ids": mut_ids,
            "observed_error_codes": [m_code(m) for m in mut_ids],
            "status": status,
        })

    # V410-01: Private repo clone & remote auth (4-case auth matrix)
    add_row(
        "V410-01", "P1",
        "scripts/final_remote_release_runner.py::AuthContext",
        "mutation_and_auth_evidence_v10411.json#auth_matrix",
        ["M07"],
        all(a_ok(aid) for aid in ("AUTH-01", "AUTH-02", "AUTH-03", "AUTH-04")) and m_ok("M07"),
    )
    # V410-02: Unforgeable fresh-clone proof (M23-M26)
    add_row(
        "V410-02", "P1",
        "scripts/verify_package_manifest.py::verify_runner_attestation",
        "mutation_and_auth_evidence_v10411.json#M23-M26",
        ["M23", "M24", "M25", "M26"],
        all(m_ok(m) for m in ("M23", "M24", "M25", "M26")),
    )
    # V410-03: Substantive evaluator split & zero hardcoded defect count
    add_row(
        "V410-03", "P1",
        "scripts/package_metadata_checker.py + scripts/substantive_defect_evaluator.py",
        "v410_defect_closure_ledger_v10411.json",
        ["M22"],
        m_ok("M22") and (pkg_dir / "scripts" / "package_metadata_checker.py").is_file(),
    )
    # V410-04: Restore real 324-round historical independent reviewer
    h324_ok = (
        hist_324.get("status") == "EXECUTED_PASS"
        and hist_324.get("verified_rounds") == 324
        and hist_324.get("chain_edges_verified") == 309
        and hist_324.get("double_hash_verified") == 324
    )
    add_row(
        "V410-04", "P1",
        "tests/independent_round_reviewer.py -> V10.4.9/tests/independent_round_reviewer.py",
        "historical_324_independent_review_v10411.json",
        ["M03"],
        h324_ok and m_ok("M03"),
    )
    # V410-05: Real post-push FINAL_REMOTE_RELEASE on new main SHA (honestly PENDING until pushed & executed)
    real_final_ok = bool(dryrun.get("is_real_github_remote") and dryrun.get("overall_pass"))
    add_row(
        "V410-05", "P1",
        "scripts/final_remote_release_runner.py (awaiting post-push execution on new main SHA)",
        "final_dryrun_evidence_v10411.json",
        ["M09"],
        real_final_ok,
        pending_reason="PENDING_POST_PUSH_EXECUTION",
    )
    # V410-06: API Tree strict truncated===False & Commit/Tree envelope binding
    add_row(
        "V410-06", "P2",
        "scripts/production_collectors.py::verify_github_api_tree",
        "mutation_and_auth_evidence_v10411.json#M08,M28",
        ["M08", "M28"],
        m_ok("M08") and m_ok("M28"),
    )
    # V410-07: Complete external raw evidence archival outside clone
    ext_ev_ok = bool(
        dryrun.get("evidence_archived_outside_clone")
        and dryrun.get("archived_file_count", 0) >= 6
        and dryrun.get("clone_worktree_remained_clean_after_run")
    )
    add_row(
        "V410-07", "P2",
        "scripts/final_remote_release_runner.py --evidence-out-dir",
        "final_dryrun_evidence_v10411.json",
        ["M05"],
        ext_ev_ok and m_ok("M05"),
    )
    # V410-08: M18 real manifest validator invocation (no hardcoded rejection code)
    m18_real = m_ok("M18") and mut_by_id.get("M18", {}).get("execution_tier") == "SYSTEM_E2E_MUTATION" and mut_by_id.get("M18", {}).get("invoked_real_cli") is True
    add_row(
        "V410-08", "P2",
        "tests/real_system_mutation_tests.py::test_m18_real_manifest_gate",
        "mutation_and_auth_evidence_v10411.json#M18",
        ["M18"],
        m18_real,
    )
    # V410-09: Alias-aware dynamic import AST scanner
    add_row(
        "V410-09", "P2",
        "scripts/production_collectors.py::inspect_independent_reviewer_imports",
        "mutation_and_auth_evidence_v10411.json#M27",
        ["M27"],
        m_ok("M27"),
    )
    # V410-10: Ignored files enforced in repo_root_clean
    add_row(
        "V410-10", "P2",
        "scripts/production_collectors.py::collect_git_tree_state",
        "mutation_and_auth_evidence_v10411.json#M06",
        ["M06"],
        m_ok("M06"),
    )
    # V410-11: Traceable Layer 3 semantic review ledger with line anchors & excerpts
    l3_entries = sem.get("entries", [])
    l3_ok = (
        len(l3_entries) >= 6
        and all(e.get("reviewed_file") and e.get("line_anchor") and e.get("evidence_excerpt") and e.get("unreviewed_boundary") for e in l3_entries)
        and any(e.get("semantic_status") == "NOT_REVIEWED" for e in l3_entries)
    )
    add_row(
        "V410-11", "P2",
        "evidence/character_semantic_review_v10411.json + scripts/character_causality_verifier.py",
        "character_semantic_review_v10411.json",
        ["M20"],
        l3_ok and m_ok("M20"),
    )
    # V410-12: Unified summary & dry-run consistency + 580-file 6-version historical freeze
    add_row(
        "V410-12", "P2",
        "scripts/historical_baseline_verifier.py + unified summary ordering",
        "final_dryrun_evidence_v10411.json + mutation_and_auth_evidence_v10411.json#M21",
        ["M21"],
        bool(dryrun.get("local_bare_dryrun_pass")) and m_ok("M21"),
    )

    closed_count = sum(1 for r in ledger if r["status"] == "CLOSED_BY_EVIDENCE")
    pending_count = sum(1 for r in ledger if r["status"] == "PENDING_POST_PUSH_EXECUTION")
    open_count = sum(1 for r in ledger if r["status"] == "OPEN_OR_UNVERIFIED")

    return {
        "schema_version": VERSION,
        "evaluation_basis": "EVIDENCE_REDUCED_FROM_LIVE_VERIFIERS_AND_MUTATIONS",
        "total_v410_defects": len(ledger),
        "closed_by_evidence_count": closed_count,
        "pending_post_push_count": pending_count,
        "open_or_unverified_count": open_count,
        "all_local_prepush_defects_closed": open_count == 0,
        "all_defects_including_postpush_final_closed": open_count == 0 and pending_count == 0,
        "ledger": ledger,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pkg-dir", default=str(SCRIPT_DIR.parent))
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    res = evaluate_substantive_closure(pathlib.Path(args.pkg_dir).resolve())
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(
            f"Substantive Defect Evaluator: closed={res['closed_by_evidence_count']}/{res['total_v410_defects']} "
            f"pending_postpush={res['pending_post_push_count']} open={res['open_or_unverified_count']}"
        )
    return 0 if res["all_local_prepush_defects_closed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
