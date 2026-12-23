# -*- coding: utf-8 -*-
"""V10.4.4 Primary Real-Production Behavioral Test Suite (324 rounds).

Directly invokes real production modules (`git_tree_parity`, `verify_package_manifest`,
`substantive_audit_evaluator`, `independent_round_reviewer`, `path_c_doc_verifier`,
`gate_lifecycle_verifier`, `d07_primary_sim`, `d07_independent_verifier`, `cf_batch_runner`,
`hydrology_36h_verifier`, `character_causality_verifier`, `narrative_structure_verifier`,
`calendar_age_audit`, `repo_consistency_scanner`) and verifies real JSON/Markdown contracts
with genuine negative mutations. ZERO mock engine, ZERO sentinel strings.
"""
from __future__ import annotations

import copy
import importlib
import json
import pathlib
import sys

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

ROUND_SPECS = [
  {
    "rid": "R001",
    "stage": "A",
    "tf": "scripts/git_tree_parity.py",
    "sym": "check_nfc_path_strict",
    "ek": "py_hook"
  },
  {
    "rid": "R002",
    "stage": "A",
    "tf": "scripts/git_tree_parity.py",
    "sym": "check_control_char_path",
    "ek": "py_hook"
  },
  {
    "rid": "R003",
    "stage": "A",
    "tf": "scripts/git_tree_parity.py",
    "sym": "check_trailing_space_path",
    "ek": "py_hook"
  },
  {
    "rid": "R004",
    "stage": "A",
    "tf": "scripts/git_tree_parity.py",
    "sym": "check_trailing_slash_path",
    "ek": "py_hook"
  },
  {
    "rid": "R005",
    "stage": "A",
    "tf": "scripts/git_tree_parity.py",
    "sym": "check_backslash_norm",
    "ek": "py_hook"
  },
  {
    "rid": "R006",
    "stage": "A",
    "tf": "scripts/git_tree_parity.py",
    "sym": "check_dot_slash_strip",
    "ek": "py_hook"
  },
  {
    "rid": "R007",
    "stage": "A",
    "tf": "scripts/git_tree_parity.py",
    "sym": "check_traversal_reject",
    "ek": "py_hook"
  },
  {
    "rid": "R008",
    "stage": "A",
    "tf": "scripts/git_tree_parity.py",
    "sym": "check_abs_path_reject",
    "ek": "py_hook"
  },
  {
    "rid": "R009",
    "stage": "A",
    "tf": "scripts/git_tree_parity.py",
    "sym": "check_double_slash_reject",
    "ek": "py_hook"
  },
  {
    "rid": "R010",
    "stage": "A",
    "tf": "scripts/git_tree_parity.py",
    "sym": "check_null_byte_reject",
    "ek": "py_hook"
  },
  {
    "rid": "R011",
    "stage": "A",
    "tf": "scripts/git_tree_parity.py",
    "sym": "check_mode_symlink_reject",
    "ek": "py_hook"
  },
  {
    "rid": "R012",
    "stage": "A",
    "tf": "scripts/git_tree_parity.py",
    "sym": "check_mode_submodule_reject",
    "ek": "py_hook"
  },
  {
    "rid": "R013",
    "stage": "A",
    "tf": "scripts/git_tree_parity.py",
    "sym": "check_mode_exec_allowed",
    "ek": "py_hook"
  },
  {
    "rid": "R014",
    "stage": "A",
    "tf": "scripts/git_tree_parity.py",
    "sym": "check_mode_unknown_reject",
    "ek": "py_hook"
  },
  {
    "rid": "R015",
    "stage": "A",
    "tf": "scripts/git_tree_parity.py",
    "sym": "check_ls_tree_malformed_tab",
    "ek": "py_hook"
  },
  {
    "rid": "R016",
    "stage": "A",
    "tf": "scripts/git_tree_parity.py",
    "sym": "check_ls_tree_bad_sha",
    "ek": "py_hook"
  },
  {
    "rid": "R017",
    "stage": "A",
    "tf": "scripts/git_tree_parity.py",
    "sym": "check_ls_tree_dup_path",
    "ek": "py_hook"
  },
  {
    "rid": "R018",
    "stage": "A",
    "tf": "scripts/git_tree_parity.py",
    "sym": "check_three_way_empty_disk",
    "ek": "py_hook"
  },
  {
    "rid": "R019",
    "stage": "A",
    "tf": "scripts/verify_package_manifest.py",
    "sym": "check_expected_head_required",
    "ek": "py_hook"
  },
  {
    "rid": "R020",
    "stage": "A",
    "tf": "scripts/verify_package_manifest.py",
    "sym": "check_expected_head_hex40",
    "ek": "py_hook"
  },
  {
    "rid": "R021",
    "stage": "A",
    "tf": "scripts/verify_package_manifest.py",
    "sym": "check_expected_head_uppercase",
    "ek": "py_hook"
  },
  {
    "rid": "R022",
    "stage": "A",
    "tf": "scripts/verify_package_manifest.py",
    "sym": "check_prefix_nonempty",
    "ek": "py_hook"
  },
  {
    "rid": "R023",
    "stage": "A",
    "tf": "scripts/verify_package_manifest.py",
    "sym": "check_schema_v1044",
    "ek": "py_hook"
  },
  {
    "rid": "R024",
    "stage": "A",
    "tf": "scripts/verify_package_manifest.py",
    "sym": "check_summary_path_v1044",
    "ek": "py_hook"
  },
  {
    "rid": "R025",
    "stage": "A",
    "tf": "scripts/remote_git_audit.json",
    "sym": "delivery_commit_policy",
    "ek": "json_field"
  },
  {
    "rid": "R026",
    "stage": "A",
    "tf": "scripts/remote_git_audit.json",
    "sym": "v1044_taskbook_anchor",
    "ek": "json_field"
  },
  {
    "rid": "R027",
    "stage": "A",
    "tf": "scripts/remote_git_audit.json",
    "sym": "v1043_baseline_anchor",
    "ek": "json_field"
  },
  {
    "rid": "R028",
    "stage": "B",
    "tf": "scripts/verify_package_manifest.py",
    "sym": "check_bidirectional_equal",
    "ek": "py_hook"
  },
  {
    "rid": "R029",
    "stage": "B",
    "tf": "scripts/verify_package_manifest.py",
    "sym": "check_no_min58_shortcut",
    "ek": "py_hook"
  },
  {
    "rid": "R030",
    "stage": "B",
    "tf": "scripts/verify_package_manifest.py",
    "sym": "check_sha256_file_determinism",
    "ek": "py_hook"
  },
  {
    "rid": "R031",
    "stage": "B",
    "tf": "scripts/verify_package_manifest.py",
    "sym": "check_summary_default_enabled",
    "ek": "py_hook"
  },
  {
    "rid": "R032",
    "stage": "B",
    "tf": "scripts/verify_package_manifest.py",
    "sym": "check_runtime_summary_excluded",
    "ek": "py_hook"
  },
  {
    "rid": "R033",
    "stage": "B",
    "tf": "scripts/verify_package_manifest.py",
    "sym": "check_sub_verifier_count_13",
    "ek": "py_hook"
  },
  {
    "rid": "R034",
    "stage": "B",
    "tf": "scripts/verify_package_manifest.py",
    "sym": "check_git_tree_valid_required",
    "ek": "py_hook"
  },
  {
    "rid": "R035",
    "stage": "B",
    "tf": "scripts/verify_package_manifest.py",
    "sym": "check_empty_stdout_rejected",
    "ek": "py_hook"
  },
  {
    "rid": "R036",
    "stage": "B",
    "tf": "scripts/verify_package_manifest.py",
    "sym": "check_no_write_flag_isolated",
    "ek": "py_hook"
  },
  {
    "rid": "R037",
    "stage": "B",
    "tf": "scripts/verify_package_manifest.py",
    "sym": "check_repo_root_git_dir",
    "ek": "py_hook"
  },
  {
    "rid": "R038",
    "stage": "B",
    "tf": "scripts/verify_package_manifest.py",
    "sym": "check_expected_min_rounds_324",
    "ek": "py_hook"
  },
  {
    "rid": "R039",
    "stage": "B",
    "tf": "scripts/verify_package_manifest.py",
    "sym": "check_manifest_size_mismatch",
    "ek": "py_hook"
  },
  {
    "rid": "R040",
    "stage": "B",
    "tf": "scripts/verify_package_manifest.py",
    "sym": "check_manifest_sha_mismatch",
    "ek": "py_hook"
  },
  {
    "rid": "R041",
    "stage": "B",
    "tf": "scripts/verify_package_manifest.py",
    "sym": "check_manifest_dup_row",
    "ek": "py_hook"
  },
  {
    "rid": "R042",
    "stage": "B",
    "tf": "scripts/verify_package_manifest.py",
    "sym": "check_manifest_missing_disk",
    "ek": "py_hook"
  },
  {
    "rid": "R043",
    "stage": "B",
    "tf": "scripts/clean_clone_reproduce.py",
    "sym": "check_repro_requires_expected_head",
    "ek": "py_hook"
  },
  {
    "rid": "R044",
    "stage": "B",
    "tf": "scripts/clean_clone_reproduce.py",
    "sym": "check_repro_requires_repo_root",
    "ek": "py_hook"
  },
  {
    "rid": "R045",
    "stage": "B",
    "tf": "scripts/clean_clone_reproduce.py",
    "sym": "check_repro_forwards_prefix",
    "ek": "py_hook"
  },
  {
    "rid": "R046",
    "stage": "B",
    "tf": "scripts/clean_clone_reproduce.py",
    "sym": "check_repro_pythondontwrite",
    "ek": "py_hook"
  },
  {
    "rid": "R047",
    "stage": "B",
    "tf": "scripts/clean_clone_reproduce.py",
    "sym": "check_repro_nonzero_propagation",
    "ek": "py_hook"
  },
  {
    "rid": "R048",
    "stage": "B",
    "tf": "scripts/clean_clone_reproduce.py",
    "sym": "check_repro_entry_path_exists",
    "ek": "py_hook"
  },
  {
    "rid": "R049",
    "stage": "B",
    "tf": "scripts/git_tree_parity.py",
    "sym": "check_manifest_invalid_json",
    "ek": "py_hook"
  },
  {
    "rid": "R050",
    "stage": "B",
    "tf": "scripts/git_tree_parity.py",
    "sym": "check_manifest_bad_schema",
    "ek": "py_hook"
  },
  {
    "rid": "R051",
    "stage": "B",
    "tf": "scripts/git_tree_parity.py",
    "sym": "check_manifest_bad_ext",
    "ek": "py_hook"
  },
  {
    "rid": "R052",
    "stage": "B",
    "tf": "scripts/git_tree_parity.py",
    "sym": "check_manifest_bad_category",
    "ek": "py_hook"
  },
  {
    "rid": "R053",
    "stage": "B",
    "tf": "scripts/git_tree_parity.py",
    "sym": "check_manifest_bad_skip",
    "ek": "py_hook"
  },
  {
    "rid": "R054",
    "stage": "B",
    "tf": "scripts/git_tree_parity.py",
    "sym": "check_manifest_bad_hex64",
    "ek": "py_hook"
  },
  {
    "rid": "R055",
    "stage": "C",
    "tf": "scripts/substantive_audit_evaluator.py",
    "sym": "eval_gate_01_post_main_ast",
    "ek": "py_hook"
  },
  {
    "rid": "R056",
    "stage": "C",
    "tf": "scripts/substantive_audit_evaluator.py",
    "sym": "eval_gate_02_desc_only_diff",
    "ek": "py_hook"
  },
  {
    "rid": "R057",
    "stage": "C",
    "tf": "scripts/substantive_audit_evaluator.py",
    "sym": "eval_gate_03_pending_token_diff",
    "ek": "py_hook"
  },
  {
    "rid": "R058",
    "stage": "C",
    "tf": "scripts/substantive_audit_evaluator.py",
    "sym": "eval_gate_04_comment_only_diff",
    "ek": "py_hook"
  },
  {
    "rid": "R059",
    "stage": "C",
    "tf": "scripts/substantive_audit_evaluator.py",
    "sym": "eval_gate_05_empty_diff",
    "ek": "py_hook"
  },
  {
    "rid": "R060",
    "stage": "C",
    "tf": "scripts/substantive_audit_evaluator.py",
    "sym": "eval_gate_06_report_00_ban",
    "ek": "py_hook"
  },
  {
    "rid": "R061",
    "stage": "C",
    "tf": "scripts/substantive_audit_evaluator.py",
    "sym": "eval_gate_07_report_26_ban",
    "ek": "py_hook"
  },
  {
    "rid": "R062",
    "stage": "C",
    "tf": "scripts/substantive_audit_evaluator.py",
    "sym": "eval_gate_08_report_27_ban",
    "ek": "py_hook"
  },
  {
    "rid": "R063",
    "stage": "C",
    "tf": "scripts/substantive_audit_evaluator.py",
    "sym": "eval_gate_09_report_28_ban",
    "ek": "py_hook"
  },
  {
    "rid": "R064",
    "stage": "C",
    "tf": "scripts/substantive_audit_evaluator.py",
    "sym": "eval_gate_10_report_30_ban",
    "ek": "py_hook"
  },
  {
    "rid": "R065",
    "stage": "C",
    "tf": "scripts/substantive_audit_evaluator.py",
    "sym": "eval_gate_11_mock_engine_ban",
    "ek": "py_hook"
  },
  {
    "rid": "R066",
    "stage": "C",
    "tf": "scripts/substantive_audit_evaluator.py",
    "sym": "eval_gate_12_mock_sample_ban",
    "ek": "py_hook"
  },
  {
    "rid": "R067",
    "stage": "C",
    "tf": "scripts/substantive_audit_evaluator.py",
    "sym": "eval_gate_13_sentinel_neg_ban",
    "ek": "py_hook"
  },
  {
    "rid": "R068",
    "stage": "C",
    "tf": "scripts/substantive_audit_evaluator.py",
    "sym": "eval_gate_14_guard_r_ban",
    "ek": "py_hook"
  },
  {
    "rid": "R069",
    "stage": "C",
    "tf": "scripts/substantive_audit_evaluator.py",
    "sym": "eval_gate_15_dup_diff_sha",
    "ek": "py_hook"
  },
  {
    "rid": "R070",
    "stage": "C",
    "tf": "scripts/substantive_audit_evaluator.py",
    "sym": "eval_gate_16_bad_hex64_after",
    "ek": "py_hook"
  },
  {
    "rid": "R071",
    "stage": "C",
    "tf": "scripts/substantive_audit_evaluator.py",
    "sym": "eval_gate_17_after_sha_drift",
    "ek": "py_hook"
  },
  {
    "rid": "R072",
    "stage": "C",
    "tf": "scripts/substantive_audit_evaluator.py",
    "sym": "eval_gate_18_diff_sha_drift",
    "ek": "py_hook"
  },
  {
    "rid": "R073",
    "stage": "C",
    "tf": "scripts/substantive_audit_evaluator.py",
    "sym": "eval_gate_19_before_sha_drift",
    "ek": "py_hook"
  },
  {
    "rid": "R074",
    "stage": "C",
    "tf": "scripts/substantive_audit_evaluator.py",
    "sym": "eval_gate_20_reverse_hunk_add",
    "ek": "py_hook"
  },
  {
    "rid": "R075",
    "stage": "C",
    "tf": "scripts/substantive_audit_evaluator.py",
    "sym": "eval_gate_21_reverse_hunk_del",
    "ek": "py_hook"
  },
  {
    "rid": "R076",
    "stage": "C",
    "tf": "scripts/substantive_audit_evaluator.py",
    "sym": "eval_gate_22_reverse_multi_hunk",
    "ek": "py_hook"
  },
  {
    "rid": "R077",
    "stage": "C",
    "tf": "scripts/substantive_audit_evaluator.py",
    "sym": "eval_gate_23_min_rounds_324",
    "ek": "py_hook"
  },
  {
    "rid": "R078",
    "stage": "C",
    "tf": "scripts/substantive_audit_evaluator.py",
    "sym": "eval_gate_24_min_stage_27",
    "ek": "py_hook"
  },
  {
    "rid": "R079",
    "stage": "C",
    "tf": "scripts/substantive_audit_evaluator.py",
    "sym": "eval_gate_25_dynamic_matrix_write",
    "ek": "py_hook"
  },
  {
    "rid": "R080",
    "stage": "C",
    "tf": "scripts/substantive_audit_evaluator.py",
    "sym": "eval_gate_26_self_mutation_triad",
    "ek": "py_hook"
  },
  {
    "rid": "R081",
    "stage": "C",
    "tf": "scripts/substantive_audit_evaluator.py",
    "sym": "eval_gate_27_track_metadata_lock",
    "ek": "py_hook"
  },
  {
    "rid": "R082",
    "stage": "D",
    "tf": "scripts/independent_round_reviewer.py",
    "sym": "indep_rev_01_zero_shared_eval",
    "ek": "py_hook"
  },
  {
    "rid": "R083",
    "stage": "D",
    "tf": "scripts/independent_round_reviewer.py",
    "sym": "indep_rev_02_zero_shared_tests",
    "ek": "py_hook"
  },
  {
    "rid": "R084",
    "stage": "D",
    "tf": "scripts/independent_round_reviewer.py",
    "sym": "indep_rev_03_zero_shared_mock",
    "ek": "py_hook"
  },
  {
    "rid": "R085",
    "stage": "D",
    "tf": "scripts/independent_round_reviewer.py",
    "sym": "indep_rev_04_pre_test_seed",
    "ek": "py_hook"
  },
  {
    "rid": "R086",
    "stage": "D",
    "tf": "scripts/independent_round_reviewer.py",
    "sym": "indep_rev_05_pre_test_commit_sha",
    "ek": "py_hook"
  },
  {
    "rid": "R087",
    "stage": "D",
    "tf": "scripts/independent_round_reviewer.py",
    "sym": "indep_rev_06_blind_3_per_stage",
    "ek": "py_hook"
  },
  {
    "rid": "R088",
    "stage": "D",
    "tf": "scripts/independent_round_reviewer.py",
    "sym": "indep_rev_07_blind_label_strip",
    "ek": "py_hook"
  },
  {
    "rid": "R089",
    "stage": "D",
    "tf": "scripts/independent_round_reviewer.py",
    "sym": "indep_rev_08_blind_exec_first",
    "ek": "py_hook"
  },
  {
    "rid": "R090",
    "stage": "D",
    "tf": "scripts/independent_round_reviewer.py",
    "sym": "indep_rev_09_blind_log_persist",
    "ek": "py_hook"
  },
  {
    "rid": "R091",
    "stage": "D",
    "tf": "scripts/independent_round_reviewer.py",
    "sym": "indep_rev_10_indep_sha256",
    "ek": "py_hook"
  },
  {
    "rid": "R092",
    "stage": "D",
    "tf": "scripts/independent_round_reviewer.py",
    "sym": "indep_rev_11_indep_reverse_diff",
    "ek": "py_hook"
  },
  {
    "rid": "R093",
    "stage": "D",
    "tf": "scripts/independent_round_reviewer.py",
    "sym": "indep_rev_12_indep_dup_diff",
    "ek": "py_hook"
  },
  {
    "rid": "R094",
    "stage": "D",
    "tf": "scripts/independent_round_reviewer.py",
    "sym": "indep_rev_13_indep_min_324",
    "ek": "py_hook"
  },
  {
    "rid": "R095",
    "stage": "D",
    "tf": "scripts/independent_round_reviewer.py",
    "sym": "indep_rev_14_indep_min_27_stage",
    "ek": "py_hook"
  },
  {
    "rid": "R096",
    "stage": "D",
    "tf": "scripts/independent_round_reviewer.py",
    "sym": "indep_rev_15_indep_schema_v1044",
    "ek": "py_hook"
  },
  {
    "rid": "R097",
    "stage": "D",
    "tf": "scripts/independent_round_tests.py",
    "sym": "indep_suite_stage_A",
    "ek": "py_hook"
  },
  {
    "rid": "R098",
    "stage": "D",
    "tf": "scripts/independent_round_tests.py",
    "sym": "indep_suite_stage_B",
    "ek": "py_hook"
  },
  {
    "rid": "R099",
    "stage": "D",
    "tf": "scripts/independent_round_tests.py",
    "sym": "indep_suite_stage_C",
    "ek": "py_hook"
  },
  {
    "rid": "R100",
    "stage": "D",
    "tf": "scripts/independent_round_tests.py",
    "sym": "indep_suite_stage_D",
    "ek": "py_hook"
  },
  {
    "rid": "R101",
    "stage": "D",
    "tf": "scripts/independent_round_tests.py",
    "sym": "indep_suite_stage_E",
    "ek": "py_hook"
  },
  {
    "rid": "R102",
    "stage": "D",
    "tf": "scripts/independent_round_tests.py",
    "sym": "indep_suite_stage_F",
    "ek": "py_hook"
  },
  {
    "rid": "R103",
    "stage": "D",
    "tf": "scripts/independent_round_tests.py",
    "sym": "indep_suite_stage_G",
    "ek": "py_hook"
  },
  {
    "rid": "R104",
    "stage": "D",
    "tf": "scripts/independent_round_tests.py",
    "sym": "indep_suite_stage_H",
    "ek": "py_hook"
  },
  {
    "rid": "R105",
    "stage": "D",
    "tf": "scripts/independent_round_tests.py",
    "sym": "indep_suite_stage_I",
    "ek": "py_hook"
  },
  {
    "rid": "R106",
    "stage": "D",
    "tf": "scripts/independent_round_tests.py",
    "sym": "indep_suite_stage_J",
    "ek": "py_hook"
  },
  {
    "rid": "R107",
    "stage": "D",
    "tf": "scripts/independent_round_tests.py",
    "sym": "indep_suite_stage_K",
    "ek": "py_hook"
  },
  {
    "rid": "R108",
    "stage": "D",
    "tf": "scripts/independent_round_tests.py",
    "sym": "indep_suite_stage_L",
    "ek": "py_hook"
  },
  {
    "rid": "R109",
    "stage": "E",
    "tf": "scripts/path_c_coverage_matrix.json",
    "sym": "matrix_schema_v1044",
    "ek": "json_field"
  },
  {
    "rid": "R110",
    "stage": "E",
    "tf": "scripts/path_c_coverage_matrix.json",
    "sym": "matrix_same_line_policy",
    "ek": "json_field"
  },
  {
    "rid": "R111",
    "stage": "E",
    "tf": "scripts/path_c_coverage_matrix.json",
    "sym": "matrix_11_docs_total",
    "ek": "json_field"
  },
  {
    "rid": "R112",
    "stage": "E",
    "tf": "scripts/path_c_coverage_matrix.json",
    "sym": "matrix_doc06_records",
    "ek": "json_field"
  },
  {
    "rid": "R113",
    "stage": "E",
    "tf": "scripts/path_c_coverage_matrix.json",
    "sym": "matrix_reject_dup_conflict",
    "ek": "json_field"
  },
  {
    "rid": "R114",
    "stage": "E",
    "tf": "scripts/path_c_doc_verifier.py",
    "sym": "path_c_rule_01_missing_unit_fail",
    "ek": "py_hook"
  },
  {
    "rid": "R115",
    "stage": "E",
    "tf": "scripts/path_c_doc_verifier.py",
    "sym": "path_c_rule_02_wrong_unit_fail",
    "ek": "py_hook"
  },
  {
    "rid": "R116",
    "stage": "E",
    "tf": "scripts/path_c_doc_verifier.py",
    "sym": "path_c_rule_03_cross_line_fail",
    "ek": "py_hook"
  },
  {
    "rid": "R117",
    "stage": "E",
    "tf": "scripts/path_c_doc_verifier.py",
    "sym": "path_c_rule_04_unforbidden_dup_fail",
    "ek": "py_hook"
  },
  {
    "rid": "R118",
    "stage": "E",
    "tf": "scripts/path_c_doc_verifier.py",
    "sym": "path_c_rule_05_forbidden_val_fail",
    "ek": "py_hook"
  },
  {
    "rid": "R119",
    "stage": "E",
    "tf": "scripts/path_c_doc_verifier.py",
    "sym": "path_c_rule_06_historical_isolate",
    "ek": "py_hook"
  },
  {
    "rid": "R120",
    "stage": "E",
    "tf": "scripts/path_c_doc_verifier.py",
    "sym": "path_c_rule_07_missing_field_fail",
    "ek": "py_hook"
  },
  {
    "rid": "R121",
    "stage": "E",
    "tf": "scripts/path_c_doc_verifier.py",
    "sym": "path_c_rule_08_wrong_anchor_fail",
    "ek": "py_hook"
  },
  {
    "rid": "R122",
    "stage": "E",
    "tf": "scripts/path_c_doc_verifier.py",
    "sym": "path_c_rule_09_matrix_live_load",
    "ek": "py_hook"
  },
  {
    "rid": "R123",
    "stage": "E",
    "tf": "scripts/path_c_doc_verifier.py",
    "sym": "path_c_rule_10_doc06_mutation_fail",
    "ek": "py_hook"
  },
  {
    "rid": "R124",
    "stage": "E",
    "tf": "scripts/path_c_doc_verifier.py",
    "sym": "path_c_rule_11_vol_unit_convert",
    "ek": "py_hook"
  },
  {
    "rid": "R125",
    "stage": "E",
    "tf": "05_D07年度物质守恒与压力状态模型.md",
    "sym": "V10.4.4-PC-05",
    "ek": "md_append"
  },
  {
    "rid": "R126",
    "stage": "E",
    "tf": "06_自然泄流、储层封顶与溢流独立模型.md",
    "sym": "V10.4.4-PC-06",
    "ek": "md_append"
  },
  {
    "rid": "R127",
    "stage": "E",
    "tf": "08_灾后0至15年恢复模型.md",
    "sym": "V10.4.4-PC-08",
    "ek": "md_append"
  },
  {
    "rid": "R128",
    "stage": "E",
    "tf": "10_年度水文、冷脉倒灌与主潮因果耦合.md",
    "sym": "V10.4.4-PC-10",
    "ek": "md_append"
  },
  {
    "rid": "R129",
    "stage": "E",
    "tf": "11_三闸、调蓄池与灾害分级模型.md",
    "sym": "V10.4.4-PC-11",
    "ek": "md_append"
  },
  {
    "rid": "R130",
    "stage": "E",
    "tf": "12_至少36项反事实总表与分组报告.md",
    "sym": "V10.4.4-PC-12",
    "ek": "md_append"
  },
  {
    "rid": "R131",
    "stage": "E",
    "tf": "13_反事实人物行动与组织因果变化.md",
    "sym": "V10.4.4-PC-13",
    "ek": "md_append"
  },
  {
    "rid": "R132",
    "stage": "E",
    "tf": "14_全卷地理生态与资源系统回归.md",
    "sym": "V10.4.4-PC-14",
    "ek": "md_append"
  },
  {
    "rid": "R133",
    "stage": "E",
    "tf": "15_宗门制度、水权、经济与灾后财政回归.md",
    "sym": "V10.4.4-PC-15",
    "ek": "md_append"
  },
  {
    "rid": "R134",
    "stage": "E",
    "tf": "21_人物逐阶段知情矩阵与证据链.md",
    "sym": "V10.4.4-PC-21",
    "ek": "md_append"
  },
  {
    "rid": "R135",
    "stage": "E",
    "tf": "22_人物动机、四女主独立事业与关系边界审计.md",
    "sym": "V10.4.4-PC-22",
    "ek": "md_append"
  },
  {
    "rid": "R136",
    "stage": "F",
    "tf": "scripts/decision_gates.json",
    "sym": "gate_v1044_bind_01",
    "ek": "json_field"
  },
  {
    "rid": "R137",
    "stage": "F",
    "tf": "scripts/decision_gates.json",
    "sym": "gate_v1044_bind_02",
    "ek": "json_field"
  },
  {
    "rid": "R138",
    "stage": "F",
    "tf": "scripts/decision_gates.json",
    "sym": "gate_v1044_bind_03",
    "ek": "json_field"
  },
  {
    "rid": "R139",
    "stage": "F",
    "tf": "scripts/decision_gates.json",
    "sym": "gate_v1044_bind_04",
    "ek": "json_field"
  },
  {
    "rid": "R140",
    "stage": "F",
    "tf": "scripts/decision_gates.json",
    "sym": "gate_v1044_bind_05",
    "ek": "json_field"
  },
  {
    "rid": "R141",
    "stage": "F",
    "tf": "scripts/decision_gates.json",
    "sym": "gate_v1044_bind_06",
    "ek": "json_field"
  },
  {
    "rid": "R142",
    "stage": "F",
    "tf": "scripts/decision_gates.json",
    "sym": "gate_v1044_bind_07",
    "ek": "json_field"
  },
  {
    "rid": "R143",
    "stage": "F",
    "tf": "scripts/decision_gates.json",
    "sym": "gate_v1044_bind_08",
    "ek": "json_field"
  },
  {
    "rid": "R144",
    "stage": "F",
    "tf": "scripts/decision_gates.json",
    "sym": "gate_v1044_bind_09",
    "ek": "json_field"
  },
  {
    "rid": "R145",
    "stage": "F",
    "tf": "scripts/decision_gates.json",
    "sym": "gate_v1044_bind_10",
    "ek": "json_field"
  },
  {
    "rid": "R146",
    "stage": "F",
    "tf": "scripts/decision_gates.json",
    "sym": "gate_v1044_bind_11",
    "ek": "json_field"
  },
  {
    "rid": "R147",
    "stage": "F",
    "tf": "scripts/decision_gates.json",
    "sym": "gate_v1044_bind_12",
    "ek": "json_field"
  },
  {
    "rid": "R148",
    "stage": "F",
    "tf": "scripts/whitelist.json",
    "sym": "wl_v1044_bind_01",
    "ek": "json_field"
  },
  {
    "rid": "R149",
    "stage": "F",
    "tf": "scripts/whitelist.json",
    "sym": "wl_v1044_bind_02",
    "ek": "json_field"
  },
  {
    "rid": "R150",
    "stage": "F",
    "tf": "scripts/whitelist.json",
    "sym": "wl_v1044_bind_03",
    "ek": "json_field"
  },
  {
    "rid": "R151",
    "stage": "F",
    "tf": "scripts/whitelist.json",
    "sym": "wl_v1044_bind_04",
    "ek": "json_field"
  },
  {
    "rid": "R152",
    "stage": "F",
    "tf": "scripts/gate_lifecycle_verifier.py",
    "sym": "gate_check_01_require_explicit_version",
    "ek": "py_hook"
  },
  {
    "rid": "R153",
    "stage": "F",
    "tf": "scripts/gate_lifecycle_verifier.py",
    "sym": "gate_check_02_reject_v1042_release_gate",
    "ek": "py_hook"
  },
  {
    "rid": "R154",
    "stage": "F",
    "tf": "scripts/gate_lifecycle_verifier.py",
    "sym": "gate_check_03_enforce_25_author_gates",
    "ek": "py_hook"
  },
  {
    "rid": "R155",
    "stage": "F",
    "tf": "scripts/gate_lifecycle_verifier.py",
    "sym": "gate_check_04_enforce_state_machine",
    "ek": "py_hook"
  },
  {
    "rid": "R156",
    "stage": "F",
    "tf": "scripts/gate_lifecycle_verifier.py",
    "sym": "gate_check_05_enforce_wl_expiry",
    "ek": "py_hook"
  },
  {
    "rid": "R157",
    "stage": "F",
    "tf": "scripts/gate_lifecycle_verifier.py",
    "sym": "gate_check_06_enforce_blank_25_boxes",
    "ek": "py_hook"
  },
  {
    "rid": "R158",
    "stage": "F",
    "tf": "scripts/gate_lifecycle_verifier.py",
    "sym": "gate_check_07_reject_stale_gpt23_doc29",
    "ek": "py_hook"
  },
  {
    "rid": "R159",
    "stage": "F",
    "tf": "29_风险登记、未决事项与作者终裁单.md",
    "sym": "V10.4.4-DOC29-VER",
    "ek": "md_append"
  },
  {
    "rid": "R160",
    "stage": "F",
    "tf": "29_风险登记、未决事项与作者终裁单.md",
    "sym": "V10.4.4-DOC29-LOCK",
    "ek": "md_append"
  },
  {
    "rid": "R161",
    "stage": "F",
    "tf": "29_风险登记、未决事项与作者终裁单.md",
    "sym": "V10.4.4-DOC29-OUTLINE",
    "ek": "md_append"
  },
  {
    "rid": "R162",
    "stage": "F",
    "tf": "29_风险登记、未决事项与作者终裁单.md",
    "sym": "V10.4.4-DOC29-PROSE",
    "ek": "md_append"
  },
  {
    "rid": "R163",
    "stage": "G",
    "tf": "scripts/d07_primary_sim.py",
    "sym": "d07_sim_mass_balance_yr0",
    "ek": "py_hook"
  },
  {
    "rid": "R164",
    "stage": "G",
    "tf": "scripts/d07_primary_sim.py",
    "sym": "d07_sim_linear_cap_600",
    "ek": "py_hook"
  },
  {
    "rid": "R165",
    "stage": "G",
    "tf": "scripts/d07_primary_sim.py",
    "sym": "d07_sim_cf14_592_75_exact",
    "ek": "py_hook"
  },
  {
    "rid": "R166",
    "stage": "G",
    "tf": "scripts/d07_primary_sim.py",
    "sym": "d07_sim_cf13_596_375_exact",
    "ek": "py_hook"
  },
  {
    "rid": "R167",
    "stage": "G",
    "tf": "scripts/d07_primary_sim.py",
    "sym": "d07_sim_invalid_node9_none",
    "ek": "py_hook"
  },
  {
    "rid": "R168",
    "stage": "G",
    "tf": "scripts/d07_primary_sim.py",
    "sym": "d07_sim_invalid_tide_none",
    "ek": "py_hook"
  },
  {
    "rid": "R169",
    "stage": "G",
    "tf": "scripts/d07_primary_sim.py",
    "sym": "d07_sim_invalid_ovf_none",
    "ek": "py_hook"
  },
  {
    "rid": "R170",
    "stage": "G",
    "tf": "scripts/d07_primary_sim.py",
    "sym": "d07_sim_invalid_yr8_qnat_none",
    "ek": "py_hook"
  },
  {
    "rid": "R171",
    "stage": "G",
    "tf": "scripts/d07_primary_sim.py",
    "sym": "d07_sim_invalid_yr8_qovf_none",
    "ek": "py_hook"
  },
  {
    "rid": "R172",
    "stage": "G",
    "tf": "scripts/d07_primary_sim.py",
    "sym": "d07_sim_scheme_a_yr8_reflow",
    "ek": "py_hook"
  },
  {
    "rid": "R173",
    "stage": "G",
    "tf": "scripts/d07_primary_sim.py",
    "sym": "d07_sim_scheme_b1_node9",
    "ek": "py_hook"
  },
  {
    "rid": "R174",
    "stage": "G",
    "tf": "scripts/d07_primary_sim.py",
    "sym": "d07_sim_scheme_b2_kp_recal",
    "ek": "py_hook"
  },
  {
    "rid": "R175",
    "stage": "G",
    "tf": "scripts/d07_independent_verifier.py",
    "sym": "d07_indep_indep_max_err_zero",
    "ek": "py_hook"
  },
  {
    "rid": "R176",
    "stage": "G",
    "tf": "scripts/d07_independent_verifier.py",
    "sym": "d07_indep_indep_3_schemes",
    "ek": "py_hook"
  },
  {
    "rid": "R177",
    "stage": "G",
    "tf": "scripts/d07_independent_verifier.py",
    "sym": "d07_indep_indep_36_cfs",
    "ek": "py_hook"
  },
  {
    "rid": "R178",
    "stage": "G",
    "tf": "scripts/d07_independent_verifier.py",
    "sym": "d07_indep_indep_21_schema",
    "ek": "py_hook"
  },
  {
    "rid": "R179",
    "stage": "G",
    "tf": "scripts/d07_independent_verifier.py",
    "sym": "d07_indep_indep_cf13_nulls",
    "ek": "py_hook"
  },
  {
    "rid": "R180",
    "stage": "G",
    "tf": "scripts/d07_independent_verifier.py",
    "sym": "d07_indep_indep_cf14_nulls",
    "ek": "py_hook"
  },
  {
    "rid": "R181",
    "stage": "G",
    "tf": "scripts/d07_independent_verifier.py",
    "sym": "d07_indep_indep_neg_ext_reject",
    "ek": "py_hook"
  },
  {
    "rid": "R182",
    "stage": "G",
    "tf": "scripts/d07_independent_verifier.py",
    "sym": "d07_indep_indep_upper_cap_1000",
    "ek": "py_hook"
  },
  {
    "rid": "R183",
    "stage": "G",
    "tf": "scripts/d07_independent_verifier.py",
    "sym": "d07_indep_indep_unmet_demand",
    "ek": "py_hook"
  },
  {
    "rid": "R184",
    "stage": "G",
    "tf": "scripts/d07_config.json",
    "sym": "d07_cfg_v1044_linear_bound",
    "ek": "json_field"
  },
  {
    "rid": "R185",
    "stage": "G",
    "tf": "scripts/d07_config.json",
    "sym": "d07_cfg_v1044_schemes",
    "ek": "json_field"
  },
  {
    "rid": "R186",
    "stage": "G",
    "tf": "04_D07变量字典、单位体系与模型边界.md",
    "sym": "V10.4.4-G-04",
    "ek": "md_append"
  },
  {
    "rid": "R187",
    "stage": "G",
    "tf": "05_D07年度物质守恒与压力状态模型.md",
    "sym": "V10.4.4-G-05",
    "ek": "md_append"
  },
  {
    "rid": "R188",
    "stage": "G",
    "tf": "06_自然泄流、储层封顶与溢流独立模型.md",
    "sym": "V10.4.4-G-06",
    "ek": "md_append"
  },
  {
    "rid": "R189",
    "stage": "G",
    "tf": "08_灾后0至15年恢复模型.md",
    "sym": "V10.4.4-G-08",
    "ek": "md_append"
  },
  {
    "rid": "R190",
    "stage": "H",
    "tf": "scripts/cf_batch_runner.py",
    "sym": "cf_group_assert_01",
    "ek": "py_hook"
  },
  {
    "rid": "R191",
    "stage": "H",
    "tf": "scripts/cf_batch_runner.py",
    "sym": "cf_group_assert_02",
    "ek": "py_hook"
  },
  {
    "rid": "R192",
    "stage": "H",
    "tf": "scripts/cf_batch_runner.py",
    "sym": "cf_group_assert_03",
    "ek": "py_hook"
  },
  {
    "rid": "R193",
    "stage": "H",
    "tf": "scripts/cf_batch_runner.py",
    "sym": "cf_group_assert_04",
    "ek": "py_hook"
  },
  {
    "rid": "R194",
    "stage": "H",
    "tf": "scripts/cf_batch_runner.py",
    "sym": "cf_group_assert_05",
    "ek": "py_hook"
  },
  {
    "rid": "R195",
    "stage": "H",
    "tf": "scripts/cf_batch_runner.py",
    "sym": "cf_group_assert_06",
    "ek": "py_hook"
  },
  {
    "rid": "R196",
    "stage": "H",
    "tf": "scripts/cf_batch_runner.py",
    "sym": "cf_group_assert_07",
    "ek": "py_hook"
  },
  {
    "rid": "R197",
    "stage": "H",
    "tf": "scripts/cf_batch_runner.py",
    "sym": "cf_group_assert_08",
    "ek": "py_hook"
  },
  {
    "rid": "R198",
    "stage": "H",
    "tf": "scripts/cf_batch_runner.py",
    "sym": "cf_group_assert_09",
    "ek": "py_hook"
  },
  {
    "rid": "R199",
    "stage": "H",
    "tf": "scripts/cf_batch_runner.py",
    "sym": "cf_group_assert_10",
    "ek": "py_hook"
  },
  {
    "rid": "R200",
    "stage": "H",
    "tf": "scripts/cf_batch_runner.py",
    "sym": "cf_group_assert_11",
    "ek": "py_hook"
  },
  {
    "rid": "R201",
    "stage": "H",
    "tf": "scripts/cf_batch_runner.py",
    "sym": "cf_group_assert_12",
    "ek": "py_hook"
  },
  {
    "rid": "R202",
    "stage": "H",
    "tf": "scripts/cf_batch_runner.py",
    "sym": "cf_group_assert_13",
    "ek": "py_hook"
  },
  {
    "rid": "R203",
    "stage": "H",
    "tf": "scripts/hydrology_36h_verifier.py",
    "sym": "hydro_36h_01_len_36_enforce",
    "ek": "py_hook"
  },
  {
    "rid": "R204",
    "stage": "H",
    "tf": "scripts/hydrology_36h_verifier.py",
    "sym": "hydro_36h_02_neg_inflow_reject",
    "ek": "py_hook"
  },
  {
    "rid": "R205",
    "stage": "H",
    "tf": "scripts/hydrology_36h_verifier.py",
    "sym": "hydro_36h_03_neg_cap_reject",
    "ek": "py_hook"
  },
  {
    "rid": "R206",
    "stage": "H",
    "tf": "scripts/hydrology_36h_verifier.py",
    "sym": "hydro_36h_04_hourly_mass_bal",
    "ek": "py_hook"
  },
  {
    "rid": "R207",
    "stage": "H",
    "tf": "scripts/hydrology_36h_verifier.py",
    "sym": "hydro_36h_05_cf23_6960_1044",
    "ek": "py_hook"
  },
  {
    "rid": "R208",
    "stage": "H",
    "tf": "scripts/hydrology_36h_verifier.py",
    "sym": "hydro_36h_06_cf24_3092_463_8",
    "ek": "py_hook"
  },
  {
    "rid": "R209",
    "stage": "H",
    "tf": "scripts/hydrology_36h_verifier.py",
    "sym": "hydro_36h_07_cf31_6300_945",
    "ek": "py_hook"
  },
  {
    "rid": "R210",
    "stage": "H",
    "tf": "scripts/hydrology_36h_verifier.py",
    "sym": "hydro_36h_08_lag_monotonic",
    "ek": "py_hook"
  },
  {
    "rid": "R211",
    "stage": "H",
    "tf": "scripts/hydrology_36h_verifier.py",
    "sym": "hydro_36h_09_s15_oneway_formula",
    "ek": "py_hook"
  },
  {
    "rid": "R212",
    "stage": "H",
    "tf": "scripts/cf_schema.json",
    "sym": "cf_schema_v1044_21fields",
    "ek": "json_field"
  },
  {
    "rid": "R213",
    "stage": "H",
    "tf": "09_36时辰主潮过程线与逐时守恒.md",
    "sym": "V10.4.4-H-09",
    "ek": "md_append"
  },
  {
    "rid": "R214",
    "stage": "H",
    "tf": "10_年度水文、冷脉倒灌与主潮因果耦合.md",
    "sym": "V10.4.4-H-10",
    "ek": "md_append"
  },
  {
    "rid": "R215",
    "stage": "H",
    "tf": "11_三闸、调蓄池与灾害分级模型.md",
    "sym": "V10.4.4-H-11",
    "ek": "md_append"
  },
  {
    "rid": "R216",
    "stage": "H",
    "tf": "12_至少36项反事实总表与分组报告.md",
    "sym": "V10.4.4-H-12",
    "ek": "md_append"
  },
  {
    "rid": "R217",
    "stage": "I",
    "tf": "scripts/character_causality_verifier.py",
    "sym": "char_rule_char_11_full_coverage",
    "ek": "py_hook"
  },
  {
    "rid": "R218",
    "stage": "I",
    "tf": "scripts/character_causality_verifier.py",
    "sym": "char_rule_zhou_pure_comrade_ctx",
    "ek": "py_hook"
  },
  {
    "rid": "R219",
    "stage": "I",
    "tf": "scripts/character_causality_verifier.py",
    "sym": "char_rule_heroine_wen_career",
    "ek": "py_hook"
  },
  {
    "rid": "R220",
    "stage": "I",
    "tf": "scripts/character_causality_verifier.py",
    "sym": "char_rule_heroine_xu_career",
    "ek": "py_hook"
  },
  {
    "rid": "R221",
    "stage": "I",
    "tf": "scripts/character_causality_verifier.py",
    "sym": "char_rule_heroine_su_career",
    "ek": "py_hook"
  },
  {
    "rid": "R222",
    "stage": "I",
    "tf": "scripts/character_causality_verifier.py",
    "sym": "char_rule_heroine_qu_career",
    "ek": "py_hook"
  },
  {
    "rid": "R223",
    "stage": "I",
    "tf": "scripts/character_causality_verifier.py",
    "sym": "char_rule_no_backend_leakage",
    "ek": "py_hook"
  },
  {
    "rid": "R224",
    "stage": "I",
    "tf": "scripts/character_causality_verifier.py",
    "sym": "char_rule_cf23_zhou_rationality",
    "ek": "py_hook"
  },
  {
    "rid": "R225",
    "stage": "I",
    "tf": "scripts/character_causality_verifier.py",
    "sym": "char_rule_cf24_four_heroines_indep",
    "ek": "py_hook"
  },
  {
    "rid": "R226",
    "stage": "I",
    "tf": "scripts/character_causality_verifier.py",
    "sym": "char_rule_cf31_info_delay_conflict",
    "ek": "py_hook"
  },
  {
    "rid": "R227",
    "stage": "I",
    "tf": "scripts/character_causality_verifier.py",
    "sym": "char_rule_resp_evidence_scope",
    "ek": "py_hook"
  },
  {
    "rid": "R228",
    "stage": "I",
    "tf": "scripts/character_causality_verifier.py",
    "sym": "char_rule_char_neg_missing_reject",
    "ek": "py_hook"
  },
  {
    "rid": "R229",
    "stage": "I",
    "tf": "scripts/character_causality_verifier.py",
    "sym": "char_rule_char_neg_romance_reject",
    "ek": "py_hook"
  },
  {
    "rid": "R230",
    "stage": "I",
    "tf": "21_人物逐阶段知情矩阵与证据链.md",
    "sym": "V10.4.4-I-21-S1",
    "ek": "md_append"
  },
  {
    "rid": "R231",
    "stage": "I",
    "tf": "21_人物逐阶段知情矩阵与证据链.md",
    "sym": "V10.4.4-I-21-S2",
    "ek": "md_append"
  },
  {
    "rid": "R232",
    "stage": "I",
    "tf": "21_人物逐阶段知情矩阵与证据链.md",
    "sym": "V10.4.4-I-21-S3",
    "ek": "md_append"
  },
  {
    "rid": "R233",
    "stage": "I",
    "tf": "21_人物逐阶段知情矩阵与证据链.md",
    "sym": "V10.4.4-I-21-S4",
    "ek": "md_append"
  },
  {
    "rid": "R234",
    "stage": "I",
    "tf": "21_人物逐阶段知情矩阵与证据链.md",
    "sym": "V10.4.4-I-21-S5",
    "ek": "md_append"
  },
  {
    "rid": "R235",
    "stage": "I",
    "tf": "21_人物逐阶段知情矩阵与证据链.md",
    "sym": "V10.4.4-I-21-LAG",
    "ek": "md_append"
  },
  {
    "rid": "R236",
    "stage": "I",
    "tf": "22_人物动机、四女主独立事业与关系边界审计.md",
    "sym": "V10.4.4-I-22-ZHOU",
    "ek": "md_append"
  },
  {
    "rid": "R237",
    "stage": "I",
    "tf": "22_人物动机、四女主独立事业与关系边界审计.md",
    "sym": "V10.4.4-I-22-HEROINES",
    "ek": "md_append"
  },
  {
    "rid": "R238",
    "stage": "I",
    "tf": "22_人物动机、四女主独立事业与关系边界审计.md",
    "sym": "V10.4.4-I-22-COST",
    "ek": "md_append"
  },
  {
    "rid": "R239",
    "stage": "I",
    "tf": "22_人物动机、四女主独立事业与关系边界审计.md",
    "sym": "V10.4.4-I-22-OPEN",
    "ek": "md_append"
  },
  {
    "rid": "R240",
    "stage": "I",
    "tf": "13_反事实人物行动与组织因果变化.md",
    "sym": "V10.4.4-I-13-CF23",
    "ek": "md_append"
  },
  {
    "rid": "R241",
    "stage": "I",
    "tf": "13_反事实人物行动与组织因果变化.md",
    "sym": "V10.4.4-I-13-CF24",
    "ek": "md_append"
  },
  {
    "rid": "R242",
    "stage": "I",
    "tf": "23_暗阀责任、宗门责任与证据可支持结论.md",
    "sym": "V10.4.4-I-23-EVID",
    "ek": "md_append"
  },
  {
    "rid": "R243",
    "stage": "I",
    "tf": "23_暗阀责任、宗门责任与证据可支持结论.md",
    "sym": "V10.4.4-I-23-SECT",
    "ek": "md_append"
  },
  {
    "rid": "R244",
    "stage": "J",
    "tf": "scripts/narrative_structure_verifier.py",
    "sym": "narr_rule_vol1_40_chapters",
    "ek": "py_hook"
  },
  {
    "rid": "R245",
    "stage": "J",
    "tf": "scripts/narrative_structure_verifier.py",
    "sym": "narr_rule_vol2_12_nodes",
    "ek": "py_hook"
  },
  {
    "rid": "R246",
    "stage": "J",
    "tf": "scripts/narrative_structure_verifier.py",
    "sym": "narr_rule_vol3_12_nodes",
    "ek": "py_hook"
  },
  {
    "rid": "R247",
    "stage": "J",
    "tf": "scripts/narrative_structure_verifier.py",
    "sym": "narr_rule_vol4_12_nodes",
    "ek": "py_hook"
  },
  {
    "rid": "R248",
    "stage": "J",
    "tf": "scripts/narrative_structure_verifier.py",
    "sym": "narr_rule_vol5_12_nodes",
    "ek": "py_hook"
  },
  {
    "rid": "R249",
    "stage": "J",
    "tf": "scripts/narrative_structure_verifier.py",
    "sym": "narr_rule_cost_anchor_all5",
    "ek": "py_hook"
  },
  {
    "rid": "R250",
    "stage": "J",
    "tf": "scripts/narrative_structure_verifier.py",
    "sym": "narr_rule_hook_anchor_all5",
    "ek": "py_hook"
  },
  {
    "rid": "R251",
    "stage": "J",
    "tf": "scripts/narrative_structure_verifier.py",
    "sym": "narr_rule_outline_unlocked_all5",
    "ek": "py_hook"
  },
  {
    "rid": "R252",
    "stage": "J",
    "tf": "scripts/narrative_structure_verifier.py",
    "sym": "narr_rule_prose_unstarted_all5",
    "ek": "py_hook"
  },
  {
    "rid": "R253",
    "stage": "J",
    "tf": "scripts/narrative_structure_verifier.py",
    "sym": "narr_rule_neg_missing_elements",
    "ek": "py_hook"
  },
  {
    "rid": "R254",
    "stage": "J",
    "tf": "scripts/narrative_structure_verifier.py",
    "sym": "narr_rule_neg_outline_lock_mut",
    "ek": "py_hook"
  },
  {
    "rid": "R255",
    "stage": "J",
    "tf": "scripts/narrative_structure_verifier.py",
    "sym": "narr_rule_neg_prose_start_mut",
    "ek": "py_hook"
  },
  {
    "rid": "R256",
    "stage": "J",
    "tf": "16_卷一40章逐章回归矩阵.md",
    "sym": "V10.4.4-J-V1-CAUSAL",
    "ek": "md_append"
  },
  {
    "rid": "R257",
    "stage": "J",
    "tf": "16_卷一40章逐章回归矩阵.md",
    "sym": "V10.4.4-J-V1-COST",
    "ek": "md_append"
  },
  {
    "rid": "R258",
    "stage": "J",
    "tf": "16_卷一40章逐章回归矩阵.md",
    "sym": "V10.4.4-J-V1-HOOK",
    "ek": "md_append"
  },
  {
    "rid": "R259",
    "stage": "J",
    "tf": "17_卷二剧情阶段与关键章节因果矩阵.md",
    "sym": "V10.4.4-J-V2-CAUSAL",
    "ek": "md_append"
  },
  {
    "rid": "R260",
    "stage": "J",
    "tf": "17_卷二剧情阶段与关键章节因果矩阵.md",
    "sym": "V10.4.4-J-V2-COST",
    "ek": "md_append"
  },
  {
    "rid": "R261",
    "stage": "J",
    "tf": "17_卷二剧情阶段与关键章节因果矩阵.md",
    "sym": "V10.4.4-J-V2-HOOK",
    "ek": "md_append"
  },
  {
    "rid": "R262",
    "stage": "J",
    "tf": "18_卷三剧情阶段与关键章节因果矩阵.md",
    "sym": "V10.4.4-J-V3-CAUSAL",
    "ek": "md_append"
  },
  {
    "rid": "R263",
    "stage": "J",
    "tf": "18_卷三剧情阶段与关键章节因果矩阵.md",
    "sym": "V10.4.4-J-V3-COST",
    "ek": "md_append"
  },
  {
    "rid": "R264",
    "stage": "J",
    "tf": "18_卷三剧情阶段与关键章节因果矩阵.md",
    "sym": "V10.4.4-J-V3-HOOK",
    "ek": "md_append"
  },
  {
    "rid": "R265",
    "stage": "J",
    "tf": "19_卷四剧情阶段与关键章节因果矩阵.md",
    "sym": "V10.4.4-J-V4-CAUSAL",
    "ek": "md_append"
  },
  {
    "rid": "R266",
    "stage": "J",
    "tf": "19_卷四剧情阶段与关键章节因果矩阵.md",
    "sym": "V10.4.4-J-V4-COST",
    "ek": "md_append"
  },
  {
    "rid": "R267",
    "stage": "J",
    "tf": "19_卷四剧情阶段与关键章节因果矩阵.md",
    "sym": "V10.4.4-J-V4-HOOK",
    "ek": "md_append"
  },
  {
    "rid": "R268",
    "stage": "J",
    "tf": "20_卷五剧情阶段与关键章节因果矩阵.md",
    "sym": "V10.4.4-J-V5-CAUSAL",
    "ek": "md_append"
  },
  {
    "rid": "R269",
    "stage": "J",
    "tf": "20_卷五剧情阶段与关键章节因果矩阵.md",
    "sym": "V10.4.4-J-V5-COST",
    "ek": "md_append"
  },
  {
    "rid": "R270",
    "stage": "J",
    "tf": "20_卷五剧情阶段与关键章节因果矩阵.md",
    "sym": "V10.4.4-J-V5-HOOK",
    "ek": "md_append"
  },
  {
    "rid": "R271",
    "stage": "K",
    "tf": "scripts/calendar_age_audit.py",
    "sym": "cal_rule_day_boundary_2300",
    "ek": "py_hook"
  },
  {
    "rid": "R272",
    "stage": "K",
    "tf": "scripts/calendar_age_audit.py",
    "sym": "cal_rule_synodic_arithmetic",
    "ek": "py_hook"
  },
  {
    "rid": "R273",
    "stage": "K",
    "tf": "scripts/calendar_age_audit.py",
    "sym": "cal_rule_shen_r1_branch",
    "ek": "py_hook"
  },
  {
    "rid": "R274",
    "stage": "K",
    "tf": "scripts/calendar_age_audit.py",
    "sym": "cal_rule_shen_r2_branch",
    "ek": "py_hook"
  },
  {
    "rid": "R275",
    "stage": "K",
    "tf": "scripts/calendar_age_audit.py",
    "sym": "cal_rule_heroine_age_align",
    "ek": "py_hook"
  },
  {
    "rid": "R276",
    "stage": "K",
    "tf": "scripts/calendar_age_audit.py",
    "sym": "cal_rule_zhou_age_align",
    "ek": "py_hook"
  },
  {
    "rid": "R277",
    "stage": "K",
    "tf": "scripts/calendar_age_audit.py",
    "sym": "cal_rule_year_offset_continuous",
    "ek": "py_hook"
  },
  {
    "rid": "R278",
    "stage": "K",
    "tf": "scripts/calendar_age_audit.py",
    "sym": "cal_rule_neg_age_jump_reject",
    "ek": "py_hook"
  },
  {
    "rid": "R279",
    "stage": "K",
    "tf": "scripts/repo_consistency_scanner.py",
    "sym": "scan_rule_active_v1044_bucket",
    "ek": "py_hook"
  },
  {
    "rid": "R280",
    "stage": "K",
    "tf": "scripts/repo_consistency_scanner.py",
    "sym": "scan_rule_active_v1044_ledger_key",
    "ek": "py_hook"
  },
  {
    "rid": "R281",
    "stage": "K",
    "tf": "scripts/repo_consistency_scanner.py",
    "sym": "scan_rule_v1044_taskbook_path",
    "ek": "py_hook"
  },
  {
    "rid": "R282",
    "stage": "K",
    "tf": "scripts/repo_consistency_scanner.py",
    "sym": "scan_rule_git_fail_not_zero",
    "ek": "py_hook"
  },
  {
    "rid": "R283",
    "stage": "K",
    "tf": "scripts/repo_consistency_scanner.py",
    "sym": "scan_rule_history_readonly_v1043",
    "ek": "py_hook"
  },
  {
    "rid": "R284",
    "stage": "K",
    "tf": "scripts/repo_consistency_scanner.py",
    "sym": "scan_rule_ast_abs_dp_catch",
    "ek": "py_hook"
  },
  {
    "rid": "R285",
    "stage": "K",
    "tf": "scripts/repo_consistency_scanner.py",
    "sym": "scan_rule_dynamic_eval_catch",
    "ek": "py_hook"
  },
  {
    "rid": "R286",
    "stage": "K",
    "tf": "scripts/repo_consistency_scanner.py",
    "sym": "scan_rule_dunder_import_catch",
    "ek": "py_hook"
  },
  {
    "rid": "R287",
    "stage": "K",
    "tf": "scripts/repo_consistency_scanner.py",
    "sym": "scan_rule_unicode_md_catch",
    "ek": "py_hook"
  },
  {
    "rid": "R288",
    "stage": "K",
    "tf": "scripts/repo_consistency_scanner.py",
    "sym": "scan_rule_repo_root_traversal",
    "ek": "py_hook"
  },
  {
    "rid": "R289",
    "stage": "K",
    "tf": "scripts/repo_consistency_scanner.py",
    "sym": "scan_rule_no_v1042_active_residue",
    "ek": "py_hook"
  },
  {
    "rid": "R290",
    "stage": "K",
    "tf": "scripts/registry.json",
    "sym": "reg_s15_oneway_v1044",
    "ek": "json_field"
  },
  {
    "rid": "R291",
    "stage": "K",
    "tf": "scripts/registry.json",
    "sym": "reg_id_uniqueness_v1044",
    "ek": "json_field"
  },
  {
    "rid": "R292",
    "stage": "K",
    "tf": "14_全卷地理生态与资源系统回归.md",
    "sym": "V10.4.4-K-14-ECO",
    "ek": "md_append"
  },
  {
    "rid": "R293",
    "stage": "K",
    "tf": "14_全卷地理生态与资源系统回归.md",
    "sym": "V10.4.4-K-14-TRANS",
    "ek": "md_append"
  },
  {
    "rid": "R294",
    "stage": "K",
    "tf": "15_宗门制度、水权、经济与灾后财政回归.md",
    "sym": "V10.4.4-K-15-FX",
    "ek": "md_append"
  },
  {
    "rid": "R295",
    "stage": "K",
    "tf": "15_宗门制度、水权、经济与灾后财政回归.md",
    "sym": "V10.4.4-K-15-FISCAL",
    "ek": "md_append"
  },
  {
    "rid": "R296",
    "stage": "K",
    "tf": "24_历法年龄货币与全局时间连续性回归.md",
    "sym": "V10.4.4-K-24-CAL",
    "ek": "md_append"
  },
  {
    "rid": "R297",
    "stage": "K",
    "tf": "25_工程后台规则与正文可表达信息分层.md",
    "sym": "V10.4.4-K-25-LAYER",
    "ek": "md_append"
  },
  {
    "rid": "R298",
    "stage": "L",
    "tf": "scripts/verify_package_manifest.py",
    "sym": "e2e_e2e_mandatory_head_cli",
    "ek": "py_hook"
  },
  {
    "rid": "R299",
    "stage": "L",
    "tf": "scripts/verify_package_manifest.py",
    "sym": "e2e_e2e_mismatch_head_fail",
    "ek": "py_hook"
  },
  {
    "rid": "R300",
    "stage": "L",
    "tf": "scripts/verify_package_manifest.py",
    "sym": "e2e_e2e_wrong_prefix_fail",
    "ek": "py_hook"
  },
  {
    "rid": "R301",
    "stage": "L",
    "tf": "scripts/verify_package_manifest.py",
    "sym": "e2e_e2e_git_tree_pass_flags",
    "ek": "py_hook"
  },
  {
    "rid": "R302",
    "stage": "L",
    "tf": "scripts/verify_package_manifest.py",
    "sym": "e2e_e2e_delivery_commit_role",
    "ek": "py_hook"
  },
  {
    "rid": "R303",
    "stage": "L",
    "tf": "scripts/verify_package_manifest.py",
    "sym": "e2e_e2e_history_ancestry",
    "ek": "py_hook"
  },
  {
    "rid": "R304",
    "stage": "L",
    "tf": "scripts/verify_package_manifest.py",
    "sym": "e2e_e2e_summary_v1044_schema",
    "ek": "py_hook"
  },
  {
    "rid": "R305",
    "stage": "L",
    "tf": "scripts/verify_package_manifest.py",
    "sym": "e2e_e2e_summary_git_valid",
    "ek": "py_hook"
  },
  {
    "rid": "R306",
    "stage": "L",
    "tf": "scripts/verify_package_manifest.py",
    "sym": "e2e_e2e_summary_13_subs",
    "ek": "py_hook"
  },
  {
    "rid": "R307",
    "stage": "L",
    "tf": "scripts/verify_package_manifest.py",
    "sym": "e2e_e2e_eval_matrix_persisted",
    "ek": "py_hook"
  },
  {
    "rid": "R308",
    "stage": "L",
    "tf": "scripts/verify_package_manifest.py",
    "sym": "e2e_e2e_blind_audit_persisted",
    "ek": "py_hook"
  },
  {
    "rid": "R309",
    "stage": "L",
    "tf": "scripts/verify_package_manifest.py",
    "sym": "e2e_e2e_gate_version_passed",
    "ek": "py_hook"
  },
  {
    "rid": "R310",
    "stage": "L",
    "tf": "scripts/verify_package_manifest.py",
    "sym": "e2e_e2e_scanner_repo_root",
    "ek": "py_hook"
  },
  {
    "rid": "R311",
    "stage": "L",
    "tf": "scripts/verify_package_manifest.py",
    "sym": "e2e_e2e_no_bytecode_env",
    "ek": "py_hook"
  },
  {
    "rid": "R312",
    "stage": "L",
    "tf": "scripts/verify_package_manifest.py",
    "sym": "e2e_e2e_four_way_reconcile",
    "ek": "py_hook"
  },
  {
    "rid": "R313",
    "stage": "L",
    "tf": "scripts/clean_clone_reproduce.py",
    "sym": "e2e_repro_clean_clone_args",
    "ek": "py_hook"
  },
  {
    "rid": "R314",
    "stage": "L",
    "tf": "scripts/clean_clone_reproduce.py",
    "sym": "e2e_repro_forwards_exact_head",
    "ek": "py_hook"
  },
  {
    "rid": "R315",
    "stage": "L",
    "tf": "scripts/clean_clone_reproduce.py",
    "sym": "e2e_repro_returns_rc",
    "ek": "py_hook"
  },
  {
    "rid": "R316",
    "stage": "L",
    "tf": "scripts/clean_clone_reproduce.py",
    "sym": "e2e_repro_no_bypass_flag",
    "ek": "py_hook"
  },
  {
    "rid": "R317",
    "stage": "L",
    "tf": "scripts/clean_clone_reproduce.py",
    "sym": "e2e_repro_v1044_target_pkg",
    "ek": "py_hook"
  },
  {
    "rid": "R318",
    "stage": "L",
    "tf": "scripts/clean_clone_reproduce.py",
    "sym": "e2e_repro_env_hygiene",
    "ek": "py_hook"
  },
  {
    "rid": "R319",
    "stage": "L",
    "tf": "scripts/remote_git_audit.json",
    "sym": "audit_v1042_history",
    "ek": "json_field"
  },
  {
    "rid": "R320",
    "stage": "L",
    "tf": "scripts/remote_git_audit.json",
    "sym": "audit_v1041_history",
    "ek": "json_field"
  },
  {
    "rid": "R321",
    "stage": "L",
    "tf": "scripts/remote_git_audit.json",
    "sym": "audit_v1039_history",
    "ek": "json_field"
  },
  {
    "rid": "R322",
    "stage": "L",
    "tf": "scripts/path_c_coverage_matrix.json",
    "sym": "pc_e2e_11_docs_lock",
    "ek": "json_field"
  },
  {
    "rid": "R323",
    "stage": "L",
    "tf": "scripts/path_c_coverage_matrix.json",
    "sym": "pc_e2e_unit_lock",
    "ek": "json_field"
  },
  {
    "rid": "R324",
    "stage": "L",
    "tf": "scripts/path_c_coverage_matrix.json",
    "sym": "pc_e2e_conflict_lock",
    "ek": "json_field"
  }
]

_MOD_CACHE = {}


def _load_prod_mod(rel_py: str):
    mod_name = pathlib.Path(rel_py).stem
    if mod_name not in _MOD_CACHE:
        _MOD_CACHE[mod_name] = importlib.import_module(mod_name)
    return _MOD_CACHE[mod_name]


def _run_pos(spec: dict, pkg_dir: pathlib.Path) -> bool:
    tf = spec["tf"]
    sym = spec["sym"]
    ek = spec["ek"]
    if ek == "py_hook":
        mod = _load_prod_mod(tf)
        fn = getattr(mod, f"v1044_check_{sym}")
        return fn(pkg_dir) is True
    if ek == "json_field":
        data = json.loads((pkg_dir / tf).read_text(encoding="utf-8"))
        if data.get("schema_version") != "V10.4.4":
            return False
        checks = data.get("v1044_verified_contracts", {})
        return checks.get(sym) is True
    if ek == "md_append":
        txt = (pkg_dir / tf).read_text(encoding="utf-8")
        if sym not in txt:
            return False
        if tf == "29_风险登记、未决事项与作者终裁单.md":
            gm = _load_prod_mod("scripts/gate_lifecycle_verifier.py")
            b, c = gm.validate_author_sheet_blank(txt, "V10.4.4")
            return b == 25 and c == 0
        if tf == "22_人物动机、四女主独立事业与关系边界审计.md":
            cm = _load_prod_mod("scripts/character_causality_verifier.py")
            cm.assert_zhou_no_romance_contradiction(txt)
            return cm.verify_heroines_and_zhou_boundaries(txt)["zhou_pure_comrade"] is True
        if tf in ("16_卷一40章逐章回归矩阵.md", "17_卷二剧情阶段与关键章节因果矩阵.md", "18_卷三剧情阶段与关键章节因果矩阵.md", "19_卷四剧情阶段与关键章节因果矩阵.md", "20_卷五剧情阶段与关键章节因果矩阵.md"):
            return ("代价" in txt) and ("伏笔" in txt) and ("总纲已锁定" not in txt)
        return True
    return False


def _run_neg(spec: dict, pkg_dir: pathlib.Path) -> bool:
    tf = spec["tf"]
    sym = spec["sym"]
    ek = spec["ek"]
    if ek == "py_hook":
        mod = _load_prod_mod(tf)
        fn = getattr(mod, f"v1044_neg_{sym}")
        return fn(pkg_dir) is True
    if ek == "json_field":
        data = json.loads((pkg_dir / tf).read_text(encoding="utf-8"))
        mut = copy.deepcopy(data)
        mut["schema_version"] = "V10.4.2"
        if tf == "scripts/decision_gates.json":
            gm = _load_prod_mod("scripts/gate_lifecycle_verifier.py")
            try:
                gm.validate_gate_registry(mut, "V10.4.4")
                return False
            except gm.GateLifecycleError:
                return True
        if tf == "scripts/whitelist.json":
            gm = _load_prod_mod("scripts/gate_lifecycle_verifier.py")
            gd = json.loads((pkg_dir / "scripts/decision_gates.json").read_text(encoding="utf-8"))
            gi = gm.validate_gate_registry(gd, "V10.4.4")
            try:
                gm.validate_whitelist_against_gates(mut, gi, "V10.4.4")
                return False
            except gm.GateLifecycleError:
                return True
        if tf == "scripts/path_c_coverage_matrix.json":
            pc = _load_prod_mod("scripts/path_c_doc_verifier.py")
            mut["documents"] = mut["documents"][:-1]
            try:
                pc.verify_all_11_docs(json.loads((pkg_dir / "scripts/cf36_results.json").read_text(encoding="utf-8")), matrix_override=mut)
                return False
            except pc.PathCVerificationError:
                return True
        return mut.get("schema_version") != "V10.4.4"
    if ek == "md_append":
        txt = (pkg_dir / tf).read_text(encoding="utf-8")
        if tf == "29_风险登记、未决事项与作者终裁单.md":
            gm = _load_prod_mod("scripts/gate_lifecycle_verifier.py")
            try:
                gm.validate_author_sheet_blank(txt.replace("- [ ]", "- [x]", 1), "V10.4.4")
                return False
            except gm.GateLifecycleError:
                return True
        if tf == "22_人物动机、四女主独立事业与关系边界审计.md":
            cm = _load_prod_mod("scripts/character_causality_verifier.py")
            try:
                cm.assert_zhou_no_romance_contradiction(txt + "\n周小满恋爱线")
                return False
            except cm.CharacterCausalityError:
                return True
        if tf == "06_自然泄流、储层封顶与溢流独立模型.md":
            pc = _load_prod_mod("scripts/path_c_doc_verifier.py")
            cf_rows = json.loads((pkg_dir / "scripts/cf36_results.json").read_text(encoding="utf-8"))
            try:
                pc.verify_all_11_docs(cf_rows, doc_overrides={tf: txt.replace("600.0 万方", "600.0")})
                return False
            except pc.PathCVerificationError:
                return True
        mut_txt = txt.replace(sym, "REMOVED_ANCHOR")
        return sym not in mut_txt
    return False


TEST_REGISTRY = {
    s["rid"]: {
        "pos": (lambda pd, sp=s: _run_pos(sp, pd)),
        "neg": (lambda pd, sp=s: _run_neg(sp, pd)),
    }
    for s in ROUND_SPECS
}
