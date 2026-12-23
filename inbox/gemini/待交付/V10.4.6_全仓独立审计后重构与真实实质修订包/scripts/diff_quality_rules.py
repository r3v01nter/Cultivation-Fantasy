#!/usr/bin/env python3
"""V10.4.6 Stage C: Fail-closed diff quality, root-cause & anti-cancellation validators."""
from __future__ import annotations

from typing import Any
from v1046_common import VERSION, require_bool, require_finite_float, require_int, require_key, require_list, require_str


def validate_diff_quality(state: dict[str, Any]) -> tuple[bool, str]:
    """Fail-closed contract validator (populated by real production rounds)."""
    if not isinstance(state, dict):
        return False, "INVALID_STATE_TYPE"
    if require_int(state, 'added_lines') + require_int(state, 'removed_lines') <= 0: return False, 'DQ_EMPTY'
    if require_str(state, 'before_sha') == require_str(state, 'after_sha'): return False, 'DQ_SAME_SHA'
    if require_bool(state, 'adds_test_hook_fn'): return False, 'DQ_TEST_HOOK'
    if require_bool(state, 'adds_fake_pc_anchor'): return False, 'DQ_FAKE_ANCHOR'
    if require_bool(state, 'adds_json_verified_container'): return False, 'DQ_JSON_PAD'
    if require_bool(state, 'desc_or_comment_only'): return False, 'DQ_DESC_ONLY'
    if require_str(state, 'target_file').startswith('tests/'): return False, 'DQ_TEST_TARGET'
    if require_bool(state, 'whitespace_only'): return False, 'DQ_WS_ONLY'
    if not require_bool(state, 'root_cause_unique'): return False, 'DQ_DUP_RC'
    if not require_bool(state, 'chain_continuous_computed'): return False, 'DQ_CHAIN'
    if not require_bool(state, 'reverse_replay_computed'): return False, 'DQ_REV_REPLAY'
    if not require_bool(state, 'no_cancellation_computed'): return False, 'DQ_CANCELLED'
    if not require_bool(state, 'target_symbol_ast_verified'): return False, 'DQ_NO_SYM'
    if require_bool(state, 'has_post_main_def'): return False, 'DQ_POST_MAIN'
    if not require_bool(state, 'wired_to_prod_entry'): return False, 'DQ_UNWIRED'
    if require_int(state, 'before_exit_code') == 0: return False, 'DQ_BEFORE_FAIL'
    if require_int(state, 'after_exit_code') != 0: return False, 'DQ_AFTER_PASS'
    if require_int(state, 'neg_exit_code') == 0: return False, 'DQ_NEG_MUT'
    if not require_bool(state, 'diff_sha_verified'): return False, 'DQ_DIFF_SHA'
    if len(require_str(state, 'before_blob_sha')) != 40 or len(require_str(state, 'after_blob_sha')) != 40: return False, 'DQ_BLOB_SHA'
    if require_bool(state, 'evaluator_has_hardcoded_pass'): return False, 'DQ_HARDCODED_TRUE'
    if require_bool(state, 'uses_fail_open_default'): return False, 'DQ_FAIL_OPEN'
    if require_bool(state, 'version_bump_only'): return False, 'DQ_VER_BUMP'
    if require_bool(state, 'rename_only'): return False, 'DQ_RENAME_ONLY'
    if require_str(state, 'stage') not in set('ABCDEFGHIJKL'): return False, 'DQ_BAD_STAGE'
    rid = require_str(state, 'round_id')
    if not (len(rid) == 4 and rid.startswith('R') and rid[1:].isdigit()): return False, 'DQ_BAD_RID'
    if not require_bool(state, 'independent_verified'): return False, 'DQ_NO_INDEP'
    return True, "OK"
