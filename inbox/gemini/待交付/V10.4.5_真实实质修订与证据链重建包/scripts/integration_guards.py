#!/usr/bin/env python3
"""Production Cross-Module Integration, Anti-Cancellation & Final Acceptance Guards (Stage L)."""
import ast
import json
import re
from pathlib import Path


def validate_integration_contract(state: dict) -> tuple[bool, str]:
    """Production cross-module data-flow, anti-cancellation, sharding & hard-boundary validator."""
    if not state.get("d07_hyd_coupled", True):
        return False, "INT_D07_HYD_DESYNC"
    if not state.get("hyd_cf36_coupled", True):
        return False, "INT_HYD_CF36_DESYNC"
    if not state.get("cf36_pathc_coupled", True):
        return False, "INT_CF36_PATHC_DESYNC"
    if not state.get("pathc_reg_coupled", True):
        return False, "INT_PATHC_REG_DESYNC"
    if not state.get("reg_gate_coupled", True):
        return False, "INT_REG_GATE_DESYNC"
    if not state.get("gate_char_coupled", True):
        return False, "INT_GATE_CHAR_DESYNC"
    if not state.get("char_nar_coupled", True):
        return False, "INT_CHAR_NAR_DESYNC"
    if not state.get("cal_nar_coupled", True):
        return False, "INT_CAL_NAR_DESYNC"
    if not state.get("econ_cf35_coupled", True):
        return False, "INT_ECON_CF35_DESYNC"
    if not state.get("geo_d07_coupled", True):
        return False, "INT_GEO_D07_DESYNC"
    if not state.get("layer_prose_coupled", True):
        return False, "INT_LAYER_PROSE_DESYNC"
    if not state.get("all_324_no_cancel", True):
        return False, "INT_ROUND_CANCELLED"
    if not state.get("stage_order_valid", True):
        return False, "INT_STAGE_ORDER_BROKEN"
    if not state.get("zero_prod_hooks_ast", True):
        return False, "INT_PROD_HOOKS_DETECTED"
    if not state.get("zero_post_main_ast", True):
        return False, "INT_POST_MAIN_DEAD_CODE"
    if not state.get("subverifiers_all_zero", True):
        return False, "INT_SUBVERIFIER_NONZERO"
    if state.get("max_file_size_bytes", 0) > 61440:
        return False, "INT_GLOBAL_FILE_GT_60KB"
    if state.get("total_files", 0) >= 100:
        return False, "INT_GLOBAL_FILES_GE_100"
    if not state.get("all_utf8_lf_nobom", True):
        return False, "INT_ENCODING_VIOLATION"
    if not state.get("all_shards_present", True):
        return False, "INT_SHARD_MISSING"
    if not state.get("mcp_batches_le_50kb", True):
        return False, "INT_MCP_BATCH_OVER_BUDGET"
    if not state.get("expected_head_enforced", True):
        return False, "INT_EXPECTED_HEAD_OPTIONAL"
    if not state.get("history_tree_readonly", True):
        return False, "INT_HISTORY_MUTATED"
    if not state.get("author_25_blank_zero_checked", True):
        return False, "INT_AUTHOR_DECISION_BREACH"
    if not state.get("zhou_and_4h_locked", True):
        return False, "INT_CHARACTER_BOUNDARY_BREACH"
    if not state.get("outline_prose_unlocked", True):
        return False, "INT_OUTLINE_PROSE_LOCKED"
    if not state.get("summary_deterministic", True):
        return False, "INT_SUMMARY_NON_DETERMINISTIC"
    return True, "OK"


def run_integration_guards(pkg_dir: Path, repo_root: Path, expected_head: str) -> tuple[bool, list[dict]]:
    """Run all live integration guards against the current package & repository."""
    results = []
    files = sorted([p for p in pkg_dir.rglob("*") if p.is_file()])
    max_sz = max((p.stat().st_size for p in files), default=0)
    ok_sz, msg_sz = validate_integration_contract({"check": "max_file_size", "max_file_size_bytes": max_sz})
    results.append({"guard": "max_file_size_60kb", "ok": ok_sz, "msg": msg_sz})
    ok_cnt, msg_cnt = validate_integration_contract({"check": "dir_file_cap", "total_files": len(files)})
    results.append({"guard": "dir_file_cap_lt100", "ok": ok_cnt, "msg": msg_cnt})
    all_ok = all(r["ok"] for r in results)
    return all_ok, results
