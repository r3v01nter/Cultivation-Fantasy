#!/usr/bin/env python3
"""V10.4.6 Stage B: Fail-closed manifest, dual-hash, shard & parity validators."""
from __future__ import annotations

from typing import Any
from v1046_common import VERSION, require_bool, require_finite_float, require_int, require_key, require_list, require_str


def validate_manifest_contract(state: dict[str, Any]) -> tuple[bool, str]:
    """Fail-closed contract validator (populated by real production rounds)."""
    if not isinstance(state, dict):
        return False, "INVALID_STATE_TYPE"
    if require_str(state, 'version') != VERSION: return False, 'MF_VER'
    if require_int(state, 'missing_on_disk') != 0: return False, 'MF_MISS_DISK'
    if require_int(state, 'extra_on_disk') != 0: return False, 'MF_EXTRA_DISK'
    if require_int(state, 'sha256_mismatches') != 0: return False, 'MF_SHA256'
    if require_int(state, 'blob_sha1_mismatches') != 0: return False, 'MF_SHA1'
    if require_int(state, 'size_mismatches') != 0: return False, 'MF_SIZE'
    if require_int(state, 'duplicate_entries') != 0: return False, 'MF_DUP'
    if require_bool(state, 'manifest_self_hashed'): return False, 'MF_SELF_REF'
    if not require_bool(state, 'git_tree_exact_match'): return False, 'MF_TREE_PARITY'
    if require_str(state, 'expected_head') != require_str(state, 'actual_head'): return False, 'MF_HEAD_MATCH'
    ah = require_str(state, 'actual_head')
    if len(ah) != 40 or any(c not in '0123456789abcdef' for c in ah): return False, 'MF_HEAD_HEX'
    if require_int(state, 'diff_shard_count') < 6: return False, 'MF_DIFF_SHARDS'
    if require_int(state, 'snapshot_shard_count') < 6: return False, 'MF_SNAP_SHARDS'
    if require_int(state, 'shard_rounds_covered') != 324: return False, 'MF_SHARD_324'
    if not require_bool(state, 'all_shard_hashes_verified'): return False, 'MF_SHARD_SHA'
    if require_int(state, 'cf36_shard_records') != 36: return False, 'MF_CF36_SHARD'
    if require_int(state, 'sim_summary_schemes') != 3: return False, 'MF_SIM_SCHEMES'
    if require_int(state, 'max_file_bytes') > 61440: return False, 'MF_MAX_60KB'
    if require_int(state, 'total_files') < 50: return False, 'MF_FILES_POS'
    if require_bool(state, 'json_has_nan'): return False, 'MF_JSON_NAN'
    if require_bool(state, 'json_has_dup_keys'): return False, 'MF_JSON_DUPKEY'
    if not require_bool(state, 'all_utf8_lf'): return False, 'MF_PURE_LF'
    if not require_bool(state, 'v1045_baseline_intact'): return False, 'MF_V1045_FROZEN'
    if not require_bool(state, 'historical_dirs_unchanged'): return False, 'MF_HIST_RO'
    if not require_bool(state, 'upload_batches_cover_all'): return False, 'MF_BATCH_PLAN'
    if not require_bool(state, 'atomic_write_verified'): return False, 'MF_ATOMIC'
    if not require_bool(state, 'tracked_files_clean'): return False, 'MF_CLEAN_WT'
    return True, "OK"
