#!/usr/bin/env python3
"""V10.4.11 Unified Package Manifest & Final Attestation Verifier (V410-02, V410-06, V410-08).
- Direct CLI `--final-remote-release` with arbitrary `--fresh-clone-proof-json` is UNCONDITIONALLY FORBIDDEN.
- Real FINAL_REMOTE_RELEASE can ONLY be executed via `final_remote_release_runner.py` calling
  `run_final_release_in_process(...)` with an ephemeral process-bound HMAC-SHA256 runner attestation.
"""
import argparse
import hashlib
import hmac
import json
import os
import pathlib
import sys
from typing import Dict, List, Optional, Set

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from production_collectors import (
    EvidenceRecorder,
    collect_git_tree_state,
    inspect_final_binding_ast,
    inspect_independent_reviewer_imports,
    scan_production_scripts_ast,
    verify_github_api_tree,
)
from v10411_common import (
    EXCLUDED_SELF_FILES,
    EXPECTED_REPO_SLUG,
    VERSION,
    git_blob_sha1_file,
    is_hex40,
    list_package_files,
    normalize_github_repo_identity,
    sha256_file,
    utc_now_iso,
)
from wired_production_gate import run_all_12_validators

# Ephemeral process-local secret: impossible to forge from external JSON files
_ATTESTATION_HMAC_KEY: bytes = os.urandom(32)
_USED_RUN_IDS: Set[str] = set()


def _canonical_attestation_bytes(payload: Dict[str, object]) -> bytes:
    filtered = {k: v for k, v in payload.items() if k != "hmac_sig"}
    return json.dumps(filtered, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def issue_runner_attestation(payload: Dict[str, object]) -> Dict[str, object]:
    """Called in-process ONLY by final_remote_release_runner.py immediately after a real clone."""
    signed = dict(payload)
    mac = hmac.new(_ATTESTATION_HMAC_KEY, _canonical_attestation_bytes(signed), hashlib.sha256).hexdigest()
    signed["hmac_sig"] = mac
    return signed


def verify_runner_attestation(
    attestation: Optional[Dict[str, object]],
    expected_head: str,
    repo_root: pathlib.Path,
    allow_local_bare_dryrun: bool = False,
) -> Dict[str, object]:
    if not isinstance(attestation, dict):
        return {"verified": False, "error_code": "PROOF_ATTESTATION_MISSING", "detail": "No runner attestation provided"}

    provided_sig = str(attestation.get("hmac_sig", ""))
    expected_sig = hmac.new(_ATTESTATION_HMAC_KEY, _canonical_attestation_bytes(attestation), hashlib.sha256).hexdigest()
    if not provided_sig or not hmac.compare_digest(provided_sig, expected_sig):
        return {"verified": False, "error_code": "PROOF_HMAC_INVALID_OR_FORGED", "detail": "HMAC signature mismatch (forged or external JSON)"}

    run_id = str(attestation.get("run_id", ""))
    if not run_id or len(run_id) < 16:
        return {"verified": False, "error_code": "PROOF_INVALID_RUN_ID", "detail": "Missing or short run_id"}
    if run_id in _USED_RUN_IDS:
        return {"verified": False, "error_code": "PROOF_REPLAY_DETECTED", "detail": f"run_id {run_id} already consumed"}

    if attestation.get("clone_exit_code") != 0:
        return {"verified": False, "error_code": "PROOF_CLONE_FAILED", "detail": f"clone_exit_code={attestation.get('clone_exit_code')}"}

    att_top = pathlib.Path(str(attestation.get("clone_toplevel", ""))).resolve()
    if att_top != repo_root.resolve():
        return {"verified": False, "error_code": "PROOF_TOPLEVEL_MISMATCH", "detail": f"{att_top} != {repo_root.resolve()}"}

    if attestation.get("expected_head") != expected_head or attestation.get("clone_head") != expected_head:
        return {"verified": False, "error_code": "PROOF_HEAD_MISMATCH", "detail": "Attestation HEAD does not match expected_head"}

    clone_cmd = attestation.get("clone_command", [])
    target_url = str(attestation.get("clone_target_url", ""))
    if not isinstance(clone_cmd, list) or "clone" not in clone_cmd or target_url not in clone_cmd:
        return {"verified": False, "error_code": "PROOF_CLONE_SOURCE_MISMATCH", "detail": "clone_command does not match clone_target_url"}

    is_real_gh = bool(attestation.get("is_real_github_remote"))
    if not allow_local_bare_dryrun:
        if not is_real_gh:
            return {"verified": False, "error_code": "PROOF_NOT_REAL_GITHUB_REMOTE", "detail": "Production Final requires real GitHub remote"}
        id_check = normalize_github_repo_identity(target_url)
        if not id_check.get("valid") or str(id_check.get("slug", "")).lower() != EXPECTED_REPO_SLUG.lower():
            return {"verified": False, "error_code": "PROOF_CLONE_SOURCE_MISMATCH", "detail": f"clone_target_url={target_url}"}
        if attestation.get("ls_remote_sha") != expected_head:
            return {"verified": False, "error_code": "PROOF_LS_REMOTE_MISMATCH", "detail": "ls_remote_sha != expected_head"}

    # Consume run_id (single-use anti-replay)
    _USED_RUN_IDS.add(run_id)
    return {
        "verified": True,
        "error_code": "OK",
        "run_id": run_id,
        "is_real_github_remote": is_real_gh,
    }


def _verify_manifests_on_disk(pkg_dir: pathlib.Path) -> Dict[str, object]:
    fm_path = pkg_dir / "manifests" / "v10411_file_manifest.json"
    gt_path = pkg_dir / "manifests" / "v10411_git_tree_manifest.json"
    rd_path = pkg_dir / "manifests" / "v10411_root_digest.json"
    errors: List[str] = []

    if not fm_path.is_file() or not gt_path.is_file() or not rd_path.is_file():
        return {"passed": False, "error_code": "MANIFEST_FILE_MISSING", "errors": ["MANIFEST_FILE_MISSING"], "entries": []}

    fm = json.loads(fm_path.read_text(encoding="utf-8"))
    gt = json.loads(gt_path.read_text(encoding="utf-8"))
    entries = fm.get("files", [])
    disk_files = {
        f.relative_to(pkg_dir).as_posix(): f
        for f in list_package_files(pkg_dir)
        if f.relative_to(pkg_dir).as_posix() not in EXCLUDED_SELF_FILES
    }
    manifest_map = {e["rel_path"]: e for e in entries}

    for rel, ent in manifest_map.items():
        if rel not in disk_files:
            errors.append(f"MANIFEST_MISSING_ON_DISK:{rel}")
            continue
        fp = disk_files[rel]
        actual_sha256 = sha256_file(fp)
        actual_blob = git_blob_sha1_file(fp)
        actual_size = fp.stat().st_size
        if actual_sha256 != ent["sha256"]:
            errors.append(f"MANIFEST_SHA256_MISMATCH:{rel}")
        if actual_blob != ent["git_blob_sha1"]:
            errors.append(f"MANIFEST_BLOB_SHA1_MISMATCH:{rel}")
        if actual_size != ent["size"]:
            errors.append(f"MANIFEST_SIZE_MISMATCH:{rel}")

    extra_on_disk = sorted(set(disk_files.keys()) - set(manifest_map.keys()))
    for ex in extra_on_disk:
        errors.append(f"MANIFEST_EXTRA_UNLISTED_FILE:{ex}")

    gt_entries = gt.get("entries", [])
    if len(gt_entries) < len(entries):
        errors.append("GIT_TREE_MANIFEST_INCOMPLETE")

    first_code = errors[0].split(":")[0] if errors else "OK"
    return {
        "passed": len(errors) == 0,
        "error_code": first_code,
        "checked_entries": len(entries),
        "errors": errors[:20],
        "entries": entries,
    }


def run_final_release_in_process(
    pkg_dir: pathlib.Path,
    repo_root: pathlib.Path,
    history_root: pathlib.Path,
    expected_head: str,
    runner_attestation: Dict[str, object],
    api_tree_data: Dict[str, object],
    api_envelope: Dict[str, object],
    recorder: EvidenceRecorder,
    git_env: Optional[Dict[str, str]] = None,
    allow_local_bare_dryrun: bool = False,
) -> Dict[str, object]:
    """Authoritative in-process Final verification called ONLY by final_remote_release_runner.py."""
    att_res = verify_runner_attestation(
        runner_attestation,
        expected_head=expected_head,
        repo_root=repo_root,
        allow_local_bare_dryrun=allow_local_bare_dryrun,
    )
    if not att_res["verified"]:
        return {
            "schema_version": VERSION,
            "run_mode": "FINAL_REMOTE_RELEASE",
            "clean_clone_verified": False,
            "overall_pass": False,
            "error_code": att_res["error_code"],
            "detail": att_res["detail"],
        }

    manifest_res = _verify_manifests_on_disk(pkg_dir)
    pkg_rel = pkg_dir.resolve().relative_to(repo_root.resolve()).as_posix()
    git_state = collect_git_tree_state(
        repo_root=repo_root,
        pkg_dir=pkg_dir,
        recorder=recorder,
        git_env=git_env,
        expected_slug=EXPECTED_REPO_SLUG,
    )
    api_res = verify_github_api_tree(
        pkg_rel_prefix=pkg_rel,
        manifest_entries=manifest_res.get("entries", []),
        api_tree_data=api_tree_data,
        expected_head=expected_head,
        envelope=api_envelope,
        mode="FINAL",
    )
    ast_bind = inspect_final_binding_ast(pathlib.Path(__file__).resolve())
    prod_ast = scan_production_scripts_ast(pkg_dir / "scripts")
    rev_imp = inspect_independent_reviewer_imports(pkg_dir / "tests" / "independent_round_reviewer.py")
    gate_res = run_all_12_validators(pkg_dir, history_root, repo_root=repo_root)

    is_real_gh = bool(att_res.get("is_real_github_remote"))
    origin_ok = git_state["origin_identity_valid"] if is_real_gh else True
    head_triple_match = (
        git_state["head_sha"] == expected_head
        and git_state["remote_main_sha"] == expected_head
        and runner_attestation.get("clone_head") == expected_head
    )

    checks_ok = (
        manifest_res["passed"]
        and git_state["repo_root_clean"]
        and git_state["pkg_clean"]
        and origin_ok
        and head_triple_match
        and api_res["status"] == "EXACT_MATCH"
        and ast_bind["passed"]
        and prod_ast["passed"]
        and rev_imp["passed"]
        and gate_res["all_passed"]
    )

    # Local bare dry-run NEVER produces overall_pass=True
    overall_pass = bool(checks_ok and is_real_gh and not allow_local_bare_dryrun)
    verdict = (
        "FINAL_REMOTE_RELEASE_PASS"
        if overall_pass
        else ("LOCAL_BARE_DRYRUN_PASS_NOT_PRODUCTION_FINAL" if (checks_ok and allow_local_bare_dryrun) else "FINAL_REMOTE_RELEASE_FAILED")
    )

    return {
        "schema_version": VERSION,
        "generated_utc": utc_now_iso(),
        "run_mode": "FINAL_REMOTE_RELEASE" if is_real_gh else "LOCAL_BARE_DRYRUN",
        "verdict": verdict,
        "is_real_github_remote": is_real_gh,
        "clean_clone_verified": bool(att_res["verified"] and is_real_gh),
        "local_bare_dryrun_pass": bool(checks_ok and allow_local_bare_dryrun),
        "remote_github_head_verified": bool(head_triple_match and origin_ok),
        "repo_root_clean_verified": git_state["repo_root_clean"],
        "github_api_tree_verified": api_res["status"] == "EXACT_MATCH",
        "github_api_tree_status": api_res["status"],
        "manifest_verified": manifest_res["passed"],
        "validators_passed": gate_res["validators_passed"],
        "validators_total": gate_res["validators_total"],
        "prod_ast_static_findings_count": prod_ast["prod_ast_static_findings_count"],
        "scanner_self_probe_passed_count": prod_ast["scanner_self_probe_passed_count"],
        "reviewer_imports_clean": rev_imp["passed"],
        "final_binding_ast_clean": ast_bind["passed"],
        "overall_pass": overall_pass,
        "git_state": git_state,
        "api_tree_result": api_res,
        "manifest_result": {k: v for k, v in manifest_res.items() if k != "entries"},
        "gate_result": {"validators_passed": gate_res["validators_passed"], "validators_total": gate_res["validators_total"], "all_passed": gate_res["all_passed"]},
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="V10.4.11 Package Manifest Verifier")
    ap.add_argument("--pkg-dir", default=str(SCRIPT_DIR.parent))
    ap.add_argument("--history-root", default=str(SCRIPT_DIR.parent.parent))
    ap.add_argument("--staging-local-check", action="store_true")
    ap.add_argument("--final-remote-release", action="store_true")
    ap.add_argument("--fresh-clone-proof-json", default=None)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    # V410-02: Direct CLI --final-remote-release is UNCONDITIONALLY FORBIDDEN
    if args.final_remote_release or args.fresh_clone_proof_json:
        err = {
            "schema_version": VERSION,
            "run_mode": "FINAL_REMOTE_RELEASE_DIRECT_CLI_REJECTED",
            "clean_clone_verified": False,
            "overall_pass": False,
            "error_code": "PROOF_DIRECT_CLI_FORBIDDEN",
            "detail": "Direct CLI --final-remote-release or external --fresh-clone-proof-json is forbidden. Use scripts/final_remote_release_runner.py.",
        }
        print(json.dumps(err, ensure_ascii=False, indent=2))
        return 2

    pkg_dir = pathlib.Path(args.pkg_dir).resolve()
    history_root = pathlib.Path(args.history_root).resolve()
    manifest_res = _verify_manifests_on_disk(pkg_dir)
    ast_bind = inspect_final_binding_ast(pathlib.Path(__file__).resolve())
    prod_ast = scan_production_scripts_ast(pkg_dir / "scripts")
    rev_imp = inspect_independent_reviewer_imports(pkg_dir / "tests" / "independent_round_reviewer.py")
    gate_res = run_all_12_validators(pkg_dir, history_root)

    staging_checks = [
        manifest_res["passed"],
        ast_bind["passed"],
        prod_ast["passed"],
        rev_imp["passed"],
        gate_res["all_passed"],
    ]
    out = {
        "schema_version": VERSION,
        "generated_utc": utc_now_iso(),
        "run_mode": "STAGING_PREPUSH_LOCAL_ONLY",
        "staging_passed_count": sum(1 for x in staging_checks if x),
        "staging_total_count": len(staging_checks),
        "staging_local_pass": all(staging_checks),
        "clean_clone_verified": False,
        "remote_github_head_verified": False,
        "github_api_tree_verified": False,
        "github_api_tree_status": "NOT_RUN_PREPUSH",
        "overall_pass": False,
        "error_code": manifest_res["error_code"] if not manifest_res["passed"] else "PREPUSH_STAGING_ONLY",
        "validators_passed": gate_res["validators_passed"],
        "validators_total": gate_res["validators_total"],
        "prod_ast_static_findings_count": prod_ast["prod_ast_static_findings_count"],
        "scanner_self_probe_passed_count": prod_ast["scanner_self_probe_passed_count"],
        "manifest_errors": manifest_res["errors"],
    }
    if args.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        print(f"Staging Check: {out['staging_passed_count']}/{out['staging_total_count']} | validators={out['validators_passed']}/{out['validators_total']} | overall_pass=False")
    return 0 if out["staging_local_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
