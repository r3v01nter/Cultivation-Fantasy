#!/usr/bin/env python3
"""V10.4.10 Layer 2: Default-Free Wired Production Gate (12 Live Validators)."""
from __future__ import annotations

import json
import pathlib
import sys
from typing import Any

from evidence_writer import EvidenceRecorder
from production_collectors import (
    collect_git_tree_state,
    collect_repo_consistency_state,
    inspect_independent_reviewer_imports,
)
from v10410_common import CANONICAL_REPO_SLUG, VERSION, sha256_bytes

CORE_EMITTERS = [
    ("d07_primary_sim", "d07_primary_sim.py", "validate_d07_physics"),
    ("d07_independent_verifier", "d07_independent_verifier.py", "validate_d07_independent"),
    ("hydrology_36h_verifier", "hydrology_36h_verifier.py", "validate_hydrology_36h"),
    ("cf_batch_runner", "cf_batch_runner.py", "validate_cf_contract"),
    ("calendar_age_audit", "calendar_age_audit.py", "validate_calendar_world"),
    ("path_c_doc_verifier", "path_c_doc_verifier.py", "validate_path_c_contract"),
    ("gate_lifecycle_verifier", "gate_lifecycle_verifier.py", "validate_gate_lifecycle_contract"),
    ("character_causality_verifier", "character_causality_verifier.py", "validate_character_causality"),
    ("narrative_structure_verifier", "narrative_structure_verifier.py", "validate_narrative_structure"),
]


def _verify_manifests_on_disk(pkg_dir: pathlib.Path, disk_blobs: dict[str, dict[str, Any]]) -> dict[str, Any]:
    mf_path = pkg_dir / "manifests" / "v10410_file_manifest.json"
    gt_path = pkg_dir / "manifests" / "v10410_git_tree_manifest.json"
    if not mf_path.is_file() or not gt_path.is_file():
        return {"passed": False, "code": "MANIFEST_MISSING", "extra_on_disk": 0, "mismatches": ["manifest missing"]}

    mf = json.loads(mf_path.read_text(encoding="utf-8"))
    gt = json.loads(gt_path.read_text(encoding="utf-8"))
    excluded_mf = {"manifests/v10410_file_manifest.json", "manifests/v10410_git_tree_manifest.json", "manifests/manifest_root_digest.json"}
    excluded_gt = {"manifests/v10410_git_tree_manifest.json", "manifests/manifest_root_digest.json"}

    mf_entries = {e["path"]: e for e in mf.get("files", [])}
    gt_entries = {e["path"]: e for e in gt.get("entries", [])}

    exp_mf_paths = {p for p in disk_blobs if p not in excluded_mf}
    exp_gt_paths = {p for p in disk_blobs if p not in excluded_gt}

    mismatches: list[str] = []
    extra_on_disk = len(exp_mf_paths - set(mf_entries))
    for p in sorted(exp_mf_paths - set(mf_entries)):
        mismatches.append(f"MF_MISSING:{p}")
    for p in sorted(set(mf_entries) - exp_mf_paths):
        mismatches.append(f"MF_STALE:{p}")
    for p in sorted(exp_mf_paths & set(mf_entries)):
        if mf_entries[p]["sha256"] != disk_blobs[p]["sha256"] or mf_entries[p]["git_blob_sha1"] != disk_blobs[p]["blob_sha1"]:
            mismatches.append(f"MF_HASH_MISMATCH:{p}")

    for p in sorted(exp_gt_paths - set(gt_entries)):
        mismatches.append(f"GT_MISSING:{p}")
    for p in sorted(set(gt_entries) - exp_gt_paths):
        mismatches.append(f"GT_STALE:{p}")
    for p in sorted(exp_gt_paths & set(gt_entries)):
        if gt_entries[p]["blob_sha1"] != disk_blobs[p]["blob_sha1"]:
            mismatches.append(f"GT_BLOB_MISMATCH:{p}")

    return {
        "passed": len(mismatches) == 0,
        "code": "OK" if not mismatches else "MANIFEST_MISMATCH",
        "file_manifest_count": len(mf_entries),
        "git_tree_manifest_count": len(gt_entries),
        "extra_on_disk": extra_on_disk,
        "mismatches": mismatches[:20],
    }


def evaluate_wired_production_gate(
    pkg_dir: pathlib.Path,
    repo_root: pathlib.Path,
    expected_head: str | None,
    run_mode: str,
    historical_result: dict[str, Any],
    indep_review_json: dict[str, Any] | None,
    mutation_json: dict[str, Any] | None,
    github_api_tree_json: pathlib.Path | None = None,
    expected_repo_slug: str = CANONICAL_REPO_SLUG,
    allow_local_bare_dryrun: bool = False,
    write_raw_evidence_to: pathlib.Path | None = None,
) -> dict[str, Any]:
    recorder = EvidenceRecorder()
    validator_results: dict[str, dict[str, Any]] = {}
    sdir = pkg_dir / "scripts"
    if str(sdir) not in sys.path:
        sys.path.insert(0, str(sdir))

    # 1. Execute all 9 core live emitters
    for name, fname, val_fn_name in CORE_EMITTERS:
        rc, _out, err, state = recorder.run_cmd(
            f"live:{name}",
            [sys.executable, "-B", str(sdir / fname)],
            cwd=pkg_dir,
            parse_json=True,
        )
        if rc != 0 or not isinstance(state, dict):
            validator_results[name] = {"passed": False, "code": f"EMITTER_FAILED:rc={rc}"}
            continue
        import calendar_age_audit, cf_batch_runner, character_causality_verifier, d07_independent_verifier, d07_primary_sim, gate_lifecycle_verifier, hydrology_36h_verifier, narrative_structure_verifier, path_c_doc_verifier
        _mod_map = {
            "d07_primary_sim": d07_primary_sim,
            "d07_independent_verifier": d07_independent_verifier,
            "hydrology_36h_verifier": hydrology_36h_verifier,
            "cf_batch_runner": cf_batch_runner,
            "calendar_age_audit": calendar_age_audit,
            "path_c_doc_verifier": path_c_doc_verifier,
            "gate_lifecycle_verifier": gate_lifecycle_verifier,
            "character_causality_verifier": character_causality_verifier,
            "narrative_structure_verifier": narrative_structure_verifier,
        }
        val_fn = getattr(_mod_map[name], val_fn_name)
        ok, code = val_fn(state)
        validator_results[name] = {"passed": bool(ok), "code": str(code)}

    # 2. Live Git Tree, Repo-Root Status, Origin Identity & API Tree
    gt_data = collect_git_tree_state(
        pkg_dir=pkg_dir,
        repo_root=repo_root,
        expected_head=expected_head,
        run_mode=run_mode,
        recorder=recorder,
        github_api_tree_json=github_api_tree_json,
        expected_repo_slug=expected_repo_slug,
        allow_local_bare_dryrun=allow_local_bare_dryrun,
    )

    # 3. Manifest integrity check
    mf_res = _verify_manifests_on_disk(pkg_dir, gt_data["disk_blobs"])
    validator_results["manifest_integrity"] = {"passed": mf_res["passed"], "code": mf_res["code"]}

    # 4. Independent Reviewer Dynamic-Import Boundary (V49-08)
    imp_res = inspect_independent_reviewer_imports(pkg_dir / "tests" / "independent_round_reviewer.py", pkg_dir)
    validator_results["independent_import_boundary"] = {
        "passed": bool(imp_res["ok"] and isinstance(indep_review_json, dict) and indep_review_json.get("all_passed") is True),
        "code": imp_res["error_code"] if not imp_res["ok"] else "OK",
    }

    # 5. Live Repo Consistency & AST/Mutation Metric Separation (V49-05 & V49-09)
    rc_state = collect_repo_consistency_state(
        pkg_dir=pkg_dir,
        repo_root=repo_root,
        git_tree_data=gt_data,
        manifest_extra_on_disk=mf_res["extra_on_disk"],
        mutation_json=mutation_json,
        historical_result=historical_result,
        recorder=recorder,
    )
    import repo_consistency_scanner as rcs
    if "__source_unavailable__" in rc_state:
        validator_results["repo_consistency"] = {"passed": False, "code": "SCANNER_UNAVAILABLE"}
    else:
        ok_rc, code_rc = rcs.validate_repo_consistency_contract(rc_state)
        validator_results["repo_consistency"] = {"passed": bool(ok_rc), "code": str(code_rc)}

    passed_n = sum(1 for v in validator_results.values() if v["passed"])
    total_n = len(validator_results)

    gt_summary = {k: v for k, v in gt_data.items() if k != "disk_blobs"}

    if write_raw_evidence_to is not None:
        raw_obj = {
            "schema_version": VERSION,
            "run_mode": run_mode,
            "validator_results": validator_results,
            "git_tree_summary": gt_summary,
            "manifest_summary": mf_res,
            "independent_import_boundary": imp_res,
            "repo_consistency_state": rc_state,
            "recorded_commands": getattr(recorder, "commands", []),
            "recorded_probes": getattr(recorder, "probes", []),
        }
        write_raw_evidence_to.write_text(json.dumps(raw_obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    return {
        "all_validators_passed": (passed_n == total_n),
        "validators_passed": passed_n,
        "validators_total": total_n,
        "validator_results": validator_results,
        "git_tree_summary": gt_summary,
        "manifest_summary": mf_res,
        "independent_import_boundary": imp_res,
        "repo_consistency_state": rc_state,
    }
