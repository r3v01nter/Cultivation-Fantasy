#!/usr/bin/env python3
"""V10.4.7 Governance Contract Module: repo_consistency_scanner.py."""
from v1047_common import (
    VERSION, FailClosedError, require_key, require_bool,
    require_int, require_finite_float, require_str, require_list,
)


def validate_repo_consistency_contract(state: dict) -> tuple:
    """V10.4.7 fail-closed contract validator for repo_consistency_scanner.py."""
    if not isinstance(state, dict):
        raise FailClosedError("state must be dict")
    if require_int(state, 'active_conflicts_count') != 0: return False, 'RS_CONF0'
    if require_int(state, 'ast_attacks_caught') < 12: return False, 'RS_AST12'
    if require_int(state, 'dynamic_caught') < 1: return False, 'RS_DYN1'
    if require_int(state, 'dunder_caught') < 1: return False, 'RS_DUN1'
    if require_int(state, 'unicode_md_caught') < 1: return False, 'RS_UNI1'
    if not require_bool(state, 'historical_dirs_read_only'): return False, 'RS_HIST'
    if require_str(state, 'active_version') != 'V10.4.7': return False, 'RS_VER'
    if not require_bool(state, 'scanned_from_live_tree'): return False, 'RS_TREE'
    if require_bool(state, 'relies_on_self_claim_only'): return False, 'RS_NOSELF'
    if not require_bool(state, 'remote_head_binding_enforced'): return False, 'RC_LOCAL_ONLY_HEAD'
    if require_int(state, 'unlisted_ordinary_files') > 0: return False, 'RC_MANIFEST_OMISSION'
    if require_bool(state, 'prod_gate_reads_snapshot_good_delta'): return False, 'RC_SNAPSHOT_IN_PROD'
    if not require_bool(state, 'three_audit_identities_separated'): return False, 'RC_IDENTITY_BLURRED'
    return True, "OK"
