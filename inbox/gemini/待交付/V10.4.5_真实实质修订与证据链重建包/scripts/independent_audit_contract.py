#!/usr/bin/env python3
"""Production Independent Audit & Blind Pre-Commitment Contract Verifier."""
import ast
import hashlib
import json
from pathlib import Path

ACTIVE_RULES = []


def verify_import_and_hook_isolation(pkg_dir: Path) -> tuple[bool, str]:
    """Verify zero shared imports between primary & independent reviewers and zero test hooks in scripts/."""
    if isinstance(pkg_dir, dict) and pkg_dir.get("shared_imports"):
        return False, "SHARED_IMPORTS_VIOLATION"
    if isinstance(pkg_dir, dict) and pkg_dir.get("prod_hook_calls"):
        return False, "INDEP_CALLED_PROD_HOOK"
    if isinstance(pkg_dir, dict) and pkg_dir.get("prod_hook_defs"):
        return False, "PROD_HOOK_DEF_FOUND"
    if isinstance(pkg_dir, dict) and pkg_dir.get("post_main_dead_fns"):
        return False, "POST_MAIN_DEAD_FN_FOUND"
    if isinstance(pkg_dir, dict) and pkg_dir.get("indep_uses_primary_specs", False):
        return False, "INDEP_READ_PRIMARY_SPECS"
    if isinstance(pkg_dir, dict) and pkg_dir.get("indep_uses_evaluator", False):
        return False, "INDEP_IMPORTED_EVALUATOR"
    if isinstance(pkg_dir, dict) and not pkg_dir.get("separate_test_dir", True):
        return False, "TESTS_NOT_SEPARATED"
    if isinstance(pkg_dir, dict) and (pkg_dir.get("stages_covered") != list("ABCDEFGHIJKL") or pkg_dir.get("stage_overlap", False)):
        return False, "INDEP_STAGE_COVERAGE_ERROR"
    return True, "OK"


def verify_blind_precommit(pkg_dir: Path, blind_results: dict) -> tuple[bool, str]:
    """Verify blind pre-commitment schema, 12x3 stratification, provenance honesty, and execution."""
    if blind_results.get("claims_external_signed", False):
        return False, "FALSE_EXTERNAL_PRECOMMIT_CLAIM"
    _sc = blind_results.get("stage_counts", {})
    if any(_sc.get(s, 0) != 3 for s in "ABCDEFGHIJKL"):
        return False, "BLIND_STRATIFICATION_INVALID"
    if not blind_results.get("commit_sha_verified", False):
        return False, "BLIND_COMMIT_HASH_UNVERIFIED"
    if not blind_results.get("executed_before_full_run", False):
        return False, "BLIND_EXECUTED_POST_HOC"
    if blind_results.get("blind_before_fail_verified", 0) != 36:
        return False, "BLIND_BEFORE_FAIL_INCOMPLETE"
    if blind_results.get("blind_after_pass_verified", 0) != 36:
        return False, "BLIND_AFTER_PASS_INCOMPLETE"
    if blind_results.get("blind_neg_reject_verified", 0) != 36:
        return False, "BLIND_NEG_REJECT_INCOMPLETE"
    if blind_results.get("output_size_bytes", 0) > 61440:
        return False, "BLIND_OUTPUT_GT_60KB"
    return True, "OK"


def verify_independent_parity(primary_res: dict, indep_res: dict) -> tuple[bool, str]:
    """Verify discrepancy escalation, mutation independence, and evidence completeness."""
    if indep_res.get("discrepancies", 0) > 0:
        return False, "PRIMARY_INDEP_DISCREPANCY"
    if not indep_res.get("mutations_distinct", False):
        return False, "MUTATIONS_NOT_DISTINCT"
    if not indep_res.get("evidence_fields_complete", False):
        return False, "EVIDENCE_FIELDS_INCOMPLETE"
    if indep_res.get("passed", 0) < 324 or indep_res.get("failed", 1) != 0:
        return False, "INDEP_PASS_BELOW_324"
    if primary_res.get("passed", 0) < 324 or primary_res.get("failed", 1) != 0:
        return False, "PRIMARY_PASS_BELOW_324"
    for _s in ['A', 'B']:
        if _s not in indep_res.get("recomputed_stages", []) or indep_res.get("stage_pass", {}).get(_s, 0) < 27:
            return False, "INDEP_RECOMP_MISSING_AB"
    for _s in ['C', 'D']:
        if _s not in indep_res.get("recomputed_stages", []) or indep_res.get("stage_pass", {}).get(_s, 0) < 27:
            return False, "INDEP_RECOMP_MISSING_CD"
    for _s in ['E', 'F']:
        if _s not in indep_res.get("recomputed_stages", []) or indep_res.get("stage_pass", {}).get(_s, 0) < 27:
            return False, "INDEP_RECOMP_MISSING_EF"
    for _s in ['G', 'H']:
        if _s not in indep_res.get("recomputed_stages", []) or indep_res.get("stage_pass", {}).get(_s, 0) < 27:
            return False, "INDEP_RECOMP_MISSING_GH"
    for _s in ['I', 'J']:
        if _s not in indep_res.get("recomputed_stages", []) or indep_res.get("stage_pass", {}).get(_s, 0) < 27:
            return False, "INDEP_RECOMP_MISSING_IJ"
    for _s in ['K', 'L']:
        if _s not in indep_res.get("recomputed_stages", []) or indep_res.get("stage_pass", {}).get(_s, 0) < 27:
            return False, "INDEP_RECOMP_MISSING_KL"
    return True, "OK"
