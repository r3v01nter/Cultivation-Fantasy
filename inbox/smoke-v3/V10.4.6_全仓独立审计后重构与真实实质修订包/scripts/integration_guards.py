#!/usr/bin/env python3
"""V10.4.6 Stage L: Fail-closed cross-module integration & release gate guards."""
from __future__ import annotations

from typing import Any
from v1046_common import VERSION, require_bool, require_finite_float, require_int, require_key, require_list, require_str


def validate_integration_contract(state: dict[str, Any]) -> tuple[bool, str]:
    """Fail-closed contract validator (populated by real production rounds)."""
    if not isinstance(state, dict):
        return False, "INVALID_STATE_TYPE"
    if require_int(state, 'max_file_bytes') > 61440: return False, 'IG_MAX_60KB'
    if not require_bool(state, 'd07_primary_passed'): return False, 'IG_D07_A'
    if not require_bool(state, 'd07_pathb_passed'): return False, 'IG_D07_B'
    if require_finite_float(state, 'path_ab_max_err') >= 1e-9: return False, 'IG_AB_ERR'
    if not require_bool(state, 'hydrology_36h_passed'): return False, 'IG_HYDRO'
    if require_int(state, 'cf36_passed_count') != 36: return False, 'IG_CF36'
    if require_int(state, 'path_c_docs_verified') != 11: return False, 'IG_PATHC_11'
    if require_int(state, 'path_c_faults_blocked') != 10: return False, 'IG_PATHC_F10'
    if require_int(state, 'author_blank_boxes') != 25 or require_int(state, 'author_checked_boxes') != 0: return False, 'IG_GATE_25'
    if require_int(state, 'characters_verified') != 11: return False, 'IG_CHAR_11'
    if not require_bool(state, 'zhou_pure_comrade_verified'): return False, 'IG_ZHOU'
    if require_int(state, 'heroines_independent_verified') != 4: return False, 'IG_HER4'
    if require_int(state, 'volumes_verified') != 5: return False, 'IG_VOL5'
    if not require_bool(state, 'outline_unlocked') or not require_bool(state, 'prose_unstarted'): return False, 'IG_LOCK'
    if not require_bool(state, 'calendar_age_passed'): return False, 'IG_CAL'
    if require_int(state, 'repo_active_conflicts') != 0: return False, 'IG_SCAN0'
    if require_int(state, 'substantive_rounds_verified') != 324: return False, 'IG_SUB324'
    if require_int(state, 'primary_replay_passed') != 324: return False, 'IG_PRI324'
    if require_int(state, 'independent_review_passed') != 324: return False, 'IG_IND324'
    if require_int(state, 'post_main_defs_count') != 0: return False, 'IG_NO_PM'
    if require_str(state, 'git_tree_status') != 'VALID_TREE': return False, 'IG_TREE'
    if require_str(state, 'expected_head') != require_str(state, 'actual_head'): return False, 'IG_HEAD'
    if not require_bool(state, 'historical_dirs_unchanged'): return False, 'IG_HIST_RO'
    if require_int(state, 'cancelled_rounds') != 0: return False, 'IG_NO_CANCEL'
    if require_int(state, 'failed_subprocesses') != 0: return False, 'IG_SUB_ZERO'
    if require_bool(state, 'json_has_nan'): return False, 'IG_NO_NAN'
    if require_str(state, 'version') != VERSION: return False, 'IG_VER'
    return True, "OK"
