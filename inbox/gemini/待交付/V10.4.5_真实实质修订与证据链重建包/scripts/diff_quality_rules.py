#!/usr/bin/env python3
"""Production Anti-Cheat & Substantive Diff Quality Rules for Substantive Audit Evaluator."""
import ast
import hashlib
import re

REPORT_PREFIXES = ("00_", "26_", "27_", "28_", "29_", "30_")
NON_PROD_DIRS = ("tests/", "evidence/", "diffs/")
VALID_STATUSES = {"PASS", "FAIL", "MERGED", "INSUFFICIENT_EVIDENCE"}
ACTIVE_RULES = []


def validate_diff_payload(record: dict, diff_text: str, pkg_dir=None) -> tuple[bool, str]:
    """Validate a single round diff against anti-cheat & substantive behavior rules."""
    _added = [ln[1:] for ln in diff_text.splitlines() if ln.startswith("+") and not ln.startswith("+++")]
    if any(re.search(r"^\s*def\s+(v104\d+_(check|neg)_|hook_)", ln) for ln in _added):
        return False, "REJECT_TEST_HOOK_DIFF"
    if record.get("target_file", "").startswith("scripts/") and any(re.search(r"^\s*def\s+test_", ln) for ln in _added):
        return False, "REJECT_PROD_TEST_FN"
    _ne = [ln for ln in _added if ln.strip()]
    if record.get("target_file", "").endswith(".md") and _ne and all(("V10.4." in ln and "-PC-" in ln) or "核验锚点" in ln for ln in _ne):
        return False, "REJECT_MD_ANCHOR_ONLY"
    if record.get("target_file", "").endswith(".json") and any("verified_contracts" in ln for ln in _added):
        return False, "REJECT_VERIFIED_CONTRACTS_CONTAINER"
    _ne_j = [ln for ln in _added if ln.strip()]
    if record.get("target_file", "").endswith(".json") and _ne_j and all(re.search(r':\s*(true|"PASS"|"verified")\s*,?$', ln.strip()) for ln in _ne_j):
        return False, "REJECT_JSON_BOOL_FLAG_ONLY"
    _ne_d = [ln for ln in _added if ln.strip()]
    if _ne_d and all(re.search(r'"(desc|description)"\s*:', ln) for ln in _ne_d):
        return False, "REJECT_DESC_ONLY_DIFF"
    _ne_py = [ln for ln in _added if ln.strip()]
    if record.get("target_file", "").endswith(".py") and _ne_py and all(ln.strip().startswith("#") for ln in _ne_py):
        return False, "REJECT_COMMENT_ONLY_PY"
    if not any(ln.strip() for ln in _added):
        return False, "REJECT_EMPTY_OR_WS_DIFF"
    _bn = record.get("target_file", "").split("/")[-1]
    if _bn.startswith(REPORT_PREFIXES):
        return False, "REJECT_REPORT_FILE_TARGET"
    if record.get("target_file", "").startswith(NON_PROD_DIRS):
        return False, "REJECT_NON_PROD_TARGET"
    if record.get("has_post_main_dead_code", False):
        return False, "REJECT_POST_MAIN_DEAD_CODE"
    if record.get("unused_added_fn", False):
        return False, "REJECT_UNUSED_ADDED_FN"
    if record.get("before_failure_exit_code", 0) == 0:
        return False, "MISSING_BEFORE_FAILURE"
    if record.get("after_pass_exit_code", 1) != 0:
        return False, "MISSING_AFTER_PASS"
    if not record.get("neg_mutation_rejected", False):
        return False, "NEG_MUTATION_NOT_REJECTED"
    if not record.get("neg_mutation_domain_specific", False):
        return False, "GENERIC_FALLBACK_MUTATION"
    if not record.get("chain_continuous", False) or record.get("before_sha256") == record.get("after_sha256"):
        return False, "BROKEN_SHA_CHAIN"
    if not record.get("reverse_replay_ok", False):
        return False, "REVERSE_REPLAY_FAILED"
    return True, "OK"


def validate_round_set(records: list[dict], pkg_dir=None) -> tuple[bool, str]:
    """Validate global 324-round set invariants (stage minimums, uniqueness, anti-splitting, zero inheritance)."""
    _rck = [(r.get("target_file"), r.get("root_cause_key")) for r in records]
    if len(_rck) != len(set(_rck)):
        return False, "DUPLICATE_ROOT_CAUSE_SPLIT"
    _ds = [r.get("diff_sha256") for r in records]
    if len(_ds) != len(set(_ds)):
        return False, "DUPLICATE_DIFF_SHA"
    for _st in "ABCDEFGHIJKL":
        if sum(1 for r in records if r.get("stage") == _st and r.get("status") == "PASS") < 27:
            return False, f"STAGE_{_st}_BELOW_27"
    if any(r.get("status") not in VALID_STATUSES for r in records):
        return False, "INVALID_ROUND_STATUS"
    if any(r.get("inherited_from_prior", False) for r in records):
        return False, "INHERITED_ROUND_FORBIDDEN"
    if any(r.get("status") == "PASS" and not r.get("no_cancellation_ok", False) for r in records):
        return False, "ROUND_CANCELLED_BY_LATER_EDIT"
    _invs = [str(r.get("invariant_uniqueness", "")).strip() for r in records]
    if any(not x for x in _invs) or len(_invs) != len(set(_invs)):
        return False, "DUPLICATE_OR_EMPTY_INVARIANT"
    if any(not r.get("target_symbol_exists", False) for r in records):
        return False, "TARGET_SYMBOL_NOT_FOUND"
    if any(not r.get("self_mut_4_of_4", True) for r in records):
        return False, "EVALUATOR_SELF_MUT_FAILED"
    return True, "OK"
