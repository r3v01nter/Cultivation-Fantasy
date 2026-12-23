#!/usr/bin/env python3
"""V10.4.6 Stage D: Fail-closed independent audit, replay & provenance validators."""
from __future__ import annotations

from typing import Any
from v1046_common import VERSION, require_bool, require_finite_float, require_int, require_key, require_list, require_str


def validate_independent_audit_contract(state: dict[str, Any]) -> tuple[bool, str]:
    """Fail-closed contract validator (populated by real production rounds)."""
    if not isinstance(state, dict):
        return False, "INVALID_STATE_TYPE"
    if not require_bool(state, 'zero_shared_imports'): return False, 'IA_SHARED_IMP'
    if require_int(state, 'prod_hook_calls') != 0: return False, 'IA_PROD_HOOKS'
    if require_bool(state, 'claims_external_signed') and not require_bool(state, 'has_external_sig_artifact'): return False, 'IA_FAKE_SIGN'
    if not require_bool(state, 'independent_oracle_constructed'): return False, 'IA_SHARED_ORACLE'
    if require_int(state, 'unreachable_post_main_defs') != 0: return False, 'IA_CFG_UNREACH'
    if not require_bool(state, 'replayed_in_isolated_tempdir'): return False, 'IA_NO_TMP'
    if not str(require_key(state, 'exec_cmd')).strip(): return False, 'IA_NO_CMD'
    if not str(require_key(state, 'python_version')).strip(): return False, 'IA_NO_PYVER'
    if not str(require_key(state, 'os_platform')).strip(): return False, 'IA_NO_OS'
    if require_str(state, 'started_at') > require_str(state, 'finished_at'): return False, 'IA_BAD_TIME'
    if not require_bool(state, 'rejects_hardcoded_pass_mut'): return False, 'IA_SM_PASS'
    if not require_bool(state, 'rejects_skipped_subproc_mut'): return False, 'IA_SM_SKIP'
    if not require_bool(state, 'rejects_missing_evidence_mut'): return False, 'IA_SM_EVID'
    if not require_bool(state, 'rejects_wrong_sha_mut'): return False, 'IA_SM_SHA'
    if not require_bool(state, 'rejects_spec_contamination_mut'): return False, 'IA_SM_CONTAM'
    if not require_bool(state, 'rejects_forged_stdout_mut'): return False, 'IA_SM_STDOUT'
    if require_int(state, 'unknown_fields_count') != 0: return False, 'IA_UNKNOWN_PASS'
    if require_int(state, 'sample_rounds_count') < 36: return False, 'IA_SAMPLE_36'
    if require_int(state, 'stages_sampled') != 12: return False, 'IA_STAGES_12'
    if not require_bool(state, 'all_subproc_rc_checked'): return False, 'IA_SUBPROC_RC'
    if len(require_str(state, 'input_manifest_sha256')) != 64: return False, 'IA_IN_SHA'
    if len(require_str(state, 'output_evidence_sha256')) != 64: return False, 'IA_OUT_SHA'
    if require_bool(state, 'inherited_v1045_pass'): return False, 'IA_NO_INHERIT'
    if not require_bool(state, 'raw_logs_persisted'): return False, 'IA_RAW_LOGS'
    if require_int(state, 'evaluator_self_mut_passed') != 4: return False, 'IA_EVAL_SM4'
    if require_int(state, 'verified_rounds_total') != 324: return False, 'IA_TOTAL_324'
    if not require_bool(state, 'actual_head_read_from_git'): return False, 'IA_HEAD_INDEP'
    return True, "OK"
