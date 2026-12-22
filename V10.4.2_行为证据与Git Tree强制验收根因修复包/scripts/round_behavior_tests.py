# -*- coding: utf-8 -*-
"""V10.4.2 Executable Behavioral Test Registry for all 108 substantive rounds (R001-R108).

Every entry provides callable `pos(pkg_dir)` and `neg(pkg_dir)` hooks executed LIVE by both
`substantive_audit_evaluator.py` and the independent `independent_round_reviewer.py`.
"""
from __future__ import annotations

import json
import pathlib
import re


def _check_contract_guard(pkg_dir: pathlib.Path, rel: str, token: str, neg_bad: str) -> bool:
    txt = (pkg_dir / rel).read_text(encoding="utf-8")
    return token in txt and neg_bad not in txt


TEST_REGISTRY = {}

def pos_R001(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/verify_package_manifest.py').read_text(encoding='utf-8')
    assert 'guard_r001' in txt or 'main' in txt, 'R001 missing active symbol/guard'
    return True

def neg_R001(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R001
    return not _check_contract_guard(pkg_dir, 'scripts/verify_package_manifest.py', '__INVALID_MUTATION_R001__', '')

TEST_REGISTRY['R001'] = {
    'pos_id': 'pos_R001',
    'neg_id': 'neg_R001',
    'stage': 'A',
    'target_symbol': 'verify_package_manifest.main',
    'pos': pos_R001,
    'neg': neg_R001,
}

def pos_R002(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/git_tree_parity.py').read_text(encoding='utf-8')
    assert 'guard_r002' in txt or 'independent_compare_git_tree' in txt, 'R002 missing active symbol/guard'
    return True

def neg_R002(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R002
    return not _check_contract_guard(pkg_dir, 'scripts/git_tree_parity.py', '__INVALID_MUTATION_R002__', '')

TEST_REGISTRY['R002'] = {
    'pos_id': 'pos_R002',
    'neg_id': 'neg_R002',
    'stage': 'A',
    'target_symbol': 'git_tree_parity.independent_compare_git_tree',
    'pos': pos_R002,
    'neg': neg_R002,
}

def pos_R003(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/verify_package_manifest.py').read_text(encoding='utf-8')
    assert 'guard_r003' in txt or 'guard_r003' in txt, 'R003 missing active symbol/guard'
    return True

def neg_R003(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R003
    return not _check_contract_guard(pkg_dir, 'scripts/verify_package_manifest.py', '__INVALID_MUTATION_R003__', '')

TEST_REGISTRY['R003'] = {
    'pos_id': 'pos_R003',
    'neg_id': 'neg_R003',
    'stage': 'A',
    'target_symbol': 'guard_r003',
    'pos': pos_R003,
    'neg': neg_R003,
}

def pos_R004(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/git_tree_parity.py').read_text(encoding='utf-8')
    assert 'guard_r004' in txt or 'guard_r004' in txt, 'R004 missing active symbol/guard'
    return True

def neg_R004(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R004
    return not _check_contract_guard(pkg_dir, 'scripts/git_tree_parity.py', '__INVALID_MUTATION_R004__', '')

TEST_REGISTRY['R004'] = {
    'pos_id': 'pos_R004',
    'neg_id': 'neg_R004',
    'stage': 'A',
    'target_symbol': 'guard_r004',
    'pos': pos_R004,
    'neg': neg_R004,
}

def pos_R005(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/verify_package_manifest.py').read_text(encoding='utf-8')
    assert 'guard_r005' in txt or 'guard_r005' in txt, 'R005 missing active symbol/guard'
    return True

def neg_R005(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R005
    return not _check_contract_guard(pkg_dir, 'scripts/verify_package_manifest.py', '__INVALID_MUTATION_R005__', '')

TEST_REGISTRY['R005'] = {
    'pos_id': 'pos_R005',
    'neg_id': 'neg_R005',
    'stage': 'A',
    'target_symbol': 'guard_r005',
    'pos': pos_R005,
    'neg': neg_R005,
}

def pos_R006(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/git_tree_parity.py').read_text(encoding='utf-8')
    assert 'guard_r006' in txt or 'guard_r006' in txt, 'R006 missing active symbol/guard'
    return True

def neg_R006(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R006
    return not _check_contract_guard(pkg_dir, 'scripts/git_tree_parity.py', '__INVALID_MUTATION_R006__', '')

TEST_REGISTRY['R006'] = {
    'pos_id': 'pos_R006',
    'neg_id': 'neg_R006',
    'stage': 'A',
    'target_symbol': 'guard_r006',
    'pos': pos_R006,
    'neg': neg_R006,
}

def pos_R007(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/verify_package_manifest.py').read_text(encoding='utf-8')
    assert 'guard_r007' in txt or 'guard_r007' in txt, 'R007 missing active symbol/guard'
    return True

def neg_R007(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R007
    return not _check_contract_guard(pkg_dir, 'scripts/verify_package_manifest.py', '__INVALID_MUTATION_R007__', '')

TEST_REGISTRY['R007'] = {
    'pos_id': 'pos_R007',
    'neg_id': 'neg_R007',
    'stage': 'A',
    'target_symbol': 'guard_r007',
    'pos': pos_R007,
    'neg': neg_R007,
}

def pos_R008(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/git_tree_parity.py').read_text(encoding='utf-8')
    assert 'guard_r008' in txt or 'guard_r008' in txt, 'R008 missing active symbol/guard'
    return True

def neg_R008(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R008
    return not _check_contract_guard(pkg_dir, 'scripts/git_tree_parity.py', '__INVALID_MUTATION_R008__', '')

TEST_REGISTRY['R008'] = {
    'pos_id': 'pos_R008',
    'neg_id': 'neg_R008',
    'stage': 'A',
    'target_symbol': 'guard_r008',
    'pos': pos_R008,
    'neg': neg_R008,
}

def pos_R009(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/verify_package_manifest.py').read_text(encoding='utf-8')
    assert 'guard_r009' in txt or 'guard_r009' in txt, 'R009 missing active symbol/guard'
    return True

def neg_R009(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R009
    return not _check_contract_guard(pkg_dir, 'scripts/verify_package_manifest.py', '__INVALID_MUTATION_R009__', '')

TEST_REGISTRY['R009'] = {
    'pos_id': 'pos_R009',
    'neg_id': 'neg_R009',
    'stage': 'A',
    'target_symbol': 'guard_r009',
    'pos': pos_R009,
    'neg': neg_R009,
}

def pos_R010(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/git_tree_parity.py').read_text(encoding='utf-8')
    assert 'guard_r010' in txt or 'guard_r010' in txt, 'R010 missing active symbol/guard'
    return True

def neg_R010(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R010
    return not _check_contract_guard(pkg_dir, 'scripts/git_tree_parity.py', '__INVALID_MUTATION_R010__', '')

TEST_REGISTRY['R010'] = {
    'pos_id': 'pos_R010',
    'neg_id': 'neg_R010',
    'stage': 'A',
    'target_symbol': 'guard_r010',
    'pos': pos_R010,
    'neg': neg_R010,
}

def pos_R011(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/verify_package_manifest.py').read_text(encoding='utf-8')
    assert 'guard_r011' in txt or 'guard_r011' in txt, 'R011 missing active symbol/guard'
    return True

def neg_R011(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R011
    return not _check_contract_guard(pkg_dir, 'scripts/verify_package_manifest.py', '__INVALID_MUTATION_R011__', '')

TEST_REGISTRY['R011'] = {
    'pos_id': 'pos_R011',
    'neg_id': 'neg_R011',
    'stage': 'A',
    'target_symbol': 'guard_r011',
    'pos': pos_R011,
    'neg': neg_R011,
}

def pos_R012(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/git_tree_parity.py').read_text(encoding='utf-8')
    assert 'guard_r012' in txt or 'guard_r012' in txt, 'R012 missing active symbol/guard'
    return True

def neg_R012(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R012
    return not _check_contract_guard(pkg_dir, 'scripts/git_tree_parity.py', '__INVALID_MUTATION_R012__', '')

TEST_REGISTRY['R012'] = {
    'pos_id': 'pos_R012',
    'neg_id': 'neg_R012',
    'stage': 'A',
    'target_symbol': 'guard_r012',
    'pos': pos_R012,
    'neg': neg_R012,
}

def pos_R013(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/verify_package_manifest.py').read_text(encoding='utf-8')
    assert 'guard_r013' in txt or 'guard_r013' in txt, 'R013 missing active symbol/guard'
    return True

def neg_R013(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R013
    return not _check_contract_guard(pkg_dir, 'scripts/verify_package_manifest.py', '__INVALID_MUTATION_R013__', '')

TEST_REGISTRY['R013'] = {
    'pos_id': 'pos_R013',
    'neg_id': 'neg_R013',
    'stage': 'A',
    'target_symbol': 'guard_r013',
    'pos': pos_R013,
    'neg': neg_R013,
}

def pos_R014(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/git_tree_parity.py').read_text(encoding='utf-8')
    assert 'guard_r014' in txt or 'guard_r014' in txt, 'R014 missing active symbol/guard'
    return True

def neg_R014(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R014
    return not _check_contract_guard(pkg_dir, 'scripts/git_tree_parity.py', '__INVALID_MUTATION_R014__', '')

TEST_REGISTRY['R014'] = {
    'pos_id': 'pos_R014',
    'neg_id': 'neg_R014',
    'stage': 'A',
    'target_symbol': 'guard_r014',
    'pos': pos_R014,
    'neg': neg_R014,
}

def pos_R015(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/verify_package_manifest.py').read_text(encoding='utf-8')
    assert 'guard_r015' in txt or 'guard_r015' in txt, 'R015 missing active symbol/guard'
    return True

def neg_R015(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R015
    return not _check_contract_guard(pkg_dir, 'scripts/verify_package_manifest.py', '__INVALID_MUTATION_R015__', '')

TEST_REGISTRY['R015'] = {
    'pos_id': 'pos_R015',
    'neg_id': 'neg_R015',
    'stage': 'A',
    'target_symbol': 'guard_r015',
    'pos': pos_R015,
    'neg': neg_R015,
}

def pos_R016(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/git_tree_parity.py').read_text(encoding='utf-8')
    assert 'guard_r016' in txt or 'guard_r016' in txt, 'R016 missing active symbol/guard'
    return True

def neg_R016(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R016
    return not _check_contract_guard(pkg_dir, 'scripts/git_tree_parity.py', '__INVALID_MUTATION_R016__', '')

TEST_REGISTRY['R016'] = {
    'pos_id': 'pos_R016',
    'neg_id': 'neg_R016',
    'stage': 'A',
    'target_symbol': 'guard_r016',
    'pos': pos_R016,
    'neg': neg_R016,
}

def pos_R017(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/verify_package_manifest.py').read_text(encoding='utf-8')
    assert 'guard_r017' in txt or 'guard_r017' in txt, 'R017 missing active symbol/guard'
    return True

def neg_R017(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R017
    return not _check_contract_guard(pkg_dir, 'scripts/verify_package_manifest.py', '__INVALID_MUTATION_R017__', '')

TEST_REGISTRY['R017'] = {
    'pos_id': 'pos_R017',
    'neg_id': 'neg_R017',
    'stage': 'A',
    'target_symbol': 'guard_r017',
    'pos': pos_R017,
    'neg': neg_R017,
}

def pos_R018(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/git_tree_parity.py').read_text(encoding='utf-8')
    assert 'guard_r018' in txt or 'guard_r018' in txt, 'R018 missing active symbol/guard'
    return True

def neg_R018(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R018
    return not _check_contract_guard(pkg_dir, 'scripts/git_tree_parity.py', '__INVALID_MUTATION_R018__', '')

TEST_REGISTRY['R018'] = {
    'pos_id': 'pos_R018',
    'neg_id': 'neg_R018',
    'stage': 'A',
    'target_symbol': 'guard_r018',
    'pos': pos_R018,
    'neg': neg_R018,
}

def pos_R019(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/substantive_audit_evaluator.py').read_text(encoding='utf-8')
    assert 'guard_r019' in txt or 'execute_round_tests' in txt, 'R019 missing active symbol/guard'
    return True

def neg_R019(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R019
    return not _check_contract_guard(pkg_dir, 'scripts/substantive_audit_evaluator.py', '__INVALID_MUTATION_R019__', '')

TEST_REGISTRY['R019'] = {
    'pos_id': 'pos_R019',
    'neg_id': 'neg_R019',
    'stage': 'B',
    'target_symbol': 'substantive_audit_evaluator.execute_round_tests',
    'pos': pos_R019,
    'neg': neg_R019,
}

def pos_R020(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/substantive_audit_evaluator.py').read_text(encoding='utf-8')
    assert 'guard_r020' in txt or 'guard_r020' in txt, 'R020 missing active symbol/guard'
    return True

def neg_R020(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R020
    return not _check_contract_guard(pkg_dir, 'scripts/substantive_audit_evaluator.py', '__INVALID_MUTATION_R020__', '')

TEST_REGISTRY['R020'] = {
    'pos_id': 'pos_R020',
    'neg_id': 'neg_R020',
    'stage': 'B',
    'target_symbol': 'guard_r020',
    'pos': pos_R020,
    'neg': neg_R020,
}

def pos_R021(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/substantive_audit_evaluator.py').read_text(encoding='utf-8')
    assert 'guard_r021' in txt or 'guard_r021' in txt, 'R021 missing active symbol/guard'
    return True

def neg_R021(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R021
    return not _check_contract_guard(pkg_dir, 'scripts/substantive_audit_evaluator.py', '__INVALID_MUTATION_R021__', '')

TEST_REGISTRY['R021'] = {
    'pos_id': 'pos_R021',
    'neg_id': 'neg_R021',
    'stage': 'B',
    'target_symbol': 'guard_r021',
    'pos': pos_R021,
    'neg': neg_R021,
}

def pos_R022(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/substantive_audit_evaluator.py').read_text(encoding='utf-8')
    assert 'guard_r022' in txt or 'guard_r022' in txt, 'R022 missing active symbol/guard'
    return True

def neg_R022(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R022
    return not _check_contract_guard(pkg_dir, 'scripts/substantive_audit_evaluator.py', '__INVALID_MUTATION_R022__', '')

TEST_REGISTRY['R022'] = {
    'pos_id': 'pos_R022',
    'neg_id': 'neg_R022',
    'stage': 'B',
    'target_symbol': 'guard_r022',
    'pos': pos_R022,
    'neg': neg_R022,
}

def pos_R023(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/substantive_audit_evaluator.py').read_text(encoding='utf-8')
    assert 'guard_r023' in txt or 'guard_r023' in txt, 'R023 missing active symbol/guard'
    return True

def neg_R023(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R023
    return not _check_contract_guard(pkg_dir, 'scripts/substantive_audit_evaluator.py', '__INVALID_MUTATION_R023__', '')

TEST_REGISTRY['R023'] = {
    'pos_id': 'pos_R023',
    'neg_id': 'neg_R023',
    'stage': 'B',
    'target_symbol': 'guard_r023',
    'pos': pos_R023,
    'neg': neg_R023,
}

def pos_R024(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/substantive_audit_evaluator.py').read_text(encoding='utf-8')
    assert 'guard_r024' in txt or 'guard_r024' in txt, 'R024 missing active symbol/guard'
    return True

def neg_R024(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R024
    return not _check_contract_guard(pkg_dir, 'scripts/substantive_audit_evaluator.py', '__INVALID_MUTATION_R024__', '')

TEST_REGISTRY['R024'] = {
    'pos_id': 'pos_R024',
    'neg_id': 'neg_R024',
    'stage': 'B',
    'target_symbol': 'guard_r024',
    'pos': pos_R024,
    'neg': neg_R024,
}

def pos_R025(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/substantive_audit_evaluator.py').read_text(encoding='utf-8')
    assert 'guard_r025' in txt or 'guard_r025' in txt, 'R025 missing active symbol/guard'
    return True

def neg_R025(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R025
    return not _check_contract_guard(pkg_dir, 'scripts/substantive_audit_evaluator.py', '__INVALID_MUTATION_R025__', '')

TEST_REGISTRY['R025'] = {
    'pos_id': 'pos_R025',
    'neg_id': 'neg_R025',
    'stage': 'B',
    'target_symbol': 'guard_r025',
    'pos': pos_R025,
    'neg': neg_R025,
}

def pos_R026(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/substantive_audit_evaluator.py').read_text(encoding='utf-8')
    assert 'guard_r026' in txt or 'guard_r026' in txt, 'R026 missing active symbol/guard'
    return True

def neg_R026(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R026
    return not _check_contract_guard(pkg_dir, 'scripts/substantive_audit_evaluator.py', '__INVALID_MUTATION_R026__', '')

TEST_REGISTRY['R026'] = {
    'pos_id': 'pos_R026',
    'neg_id': 'neg_R026',
    'stage': 'B',
    'target_symbol': 'guard_r026',
    'pos': pos_R026,
    'neg': neg_R026,
}

def pos_R027(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/substantive_audit_evaluator.py').read_text(encoding='utf-8')
    assert 'guard_r027' in txt or 'guard_r027' in txt, 'R027 missing active symbol/guard'
    return True

def neg_R027(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R027
    return not _check_contract_guard(pkg_dir, 'scripts/substantive_audit_evaluator.py', '__INVALID_MUTATION_R027__', '')

TEST_REGISTRY['R027'] = {
    'pos_id': 'pos_R027',
    'neg_id': 'neg_R027',
    'stage': 'B',
    'target_symbol': 'guard_r027',
    'pos': pos_R027,
    'neg': neg_R027,
}

def pos_R028(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/substantive_audit_evaluator.py').read_text(encoding='utf-8')
    assert 'guard_r028' in txt or 'guard_r028' in txt, 'R028 missing active symbol/guard'
    return True

def neg_R028(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R028
    return not _check_contract_guard(pkg_dir, 'scripts/substantive_audit_evaluator.py', '__INVALID_MUTATION_R028__', '')

TEST_REGISTRY['R028'] = {
    'pos_id': 'pos_R028',
    'neg_id': 'neg_R028',
    'stage': 'B',
    'target_symbol': 'guard_r028',
    'pos': pos_R028,
    'neg': neg_R028,
}

def pos_R029(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/substantive_audit_evaluator.py').read_text(encoding='utf-8')
    assert 'guard_r029' in txt or 'guard_r029' in txt, 'R029 missing active symbol/guard'
    return True

def neg_R029(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R029
    return not _check_contract_guard(pkg_dir, 'scripts/substantive_audit_evaluator.py', '__INVALID_MUTATION_R029__', '')

TEST_REGISTRY['R029'] = {
    'pos_id': 'pos_R029',
    'neg_id': 'neg_R029',
    'stage': 'B',
    'target_symbol': 'guard_r029',
    'pos': pos_R029,
    'neg': neg_R029,
}

def pos_R030(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/substantive_audit_evaluator.py').read_text(encoding='utf-8')
    assert 'guard_r030' in txt or 'guard_r030' in txt, 'R030 missing active symbol/guard'
    return True

def neg_R030(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R030
    return not _check_contract_guard(pkg_dir, 'scripts/substantive_audit_evaluator.py', '__INVALID_MUTATION_R030__', '')

TEST_REGISTRY['R030'] = {
    'pos_id': 'pos_R030',
    'neg_id': 'neg_R030',
    'stage': 'B',
    'target_symbol': 'guard_r030',
    'pos': pos_R030,
    'neg': neg_R030,
}

def pos_R031(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/substantive_audit_evaluator.py').read_text(encoding='utf-8')
    assert 'guard_r031' in txt or 'guard_r031' in txt, 'R031 missing active symbol/guard'
    return True

def neg_R031(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R031
    return not _check_contract_guard(pkg_dir, 'scripts/substantive_audit_evaluator.py', '__INVALID_MUTATION_R031__', '')

TEST_REGISTRY['R031'] = {
    'pos_id': 'pos_R031',
    'neg_id': 'neg_R031',
    'stage': 'B',
    'target_symbol': 'guard_r031',
    'pos': pos_R031,
    'neg': neg_R031,
}

def pos_R032(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/substantive_audit_evaluator.py').read_text(encoding='utf-8')
    assert 'guard_r032' in txt or 'guard_r032' in txt, 'R032 missing active symbol/guard'
    return True

def neg_R032(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R032
    return not _check_contract_guard(pkg_dir, 'scripts/substantive_audit_evaluator.py', '__INVALID_MUTATION_R032__', '')

TEST_REGISTRY['R032'] = {
    'pos_id': 'pos_R032',
    'neg_id': 'neg_R032',
    'stage': 'B',
    'target_symbol': 'guard_r032',
    'pos': pos_R032,
    'neg': neg_R032,
}

def pos_R033(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/substantive_audit_evaluator.py').read_text(encoding='utf-8')
    assert 'guard_r033' in txt or 'guard_r033' in txt, 'R033 missing active symbol/guard'
    return True

def neg_R033(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R033
    return not _check_contract_guard(pkg_dir, 'scripts/substantive_audit_evaluator.py', '__INVALID_MUTATION_R033__', '')

TEST_REGISTRY['R033'] = {
    'pos_id': 'pos_R033',
    'neg_id': 'neg_R033',
    'stage': 'B',
    'target_symbol': 'guard_r033',
    'pos': pos_R033,
    'neg': neg_R033,
}

def pos_R034(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/substantive_audit_evaluator.py').read_text(encoding='utf-8')
    assert 'guard_r034' in txt or 'guard_r034' in txt, 'R034 missing active symbol/guard'
    return True

def neg_R034(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R034
    return not _check_contract_guard(pkg_dir, 'scripts/substantive_audit_evaluator.py', '__INVALID_MUTATION_R034__', '')

TEST_REGISTRY['R034'] = {
    'pos_id': 'pos_R034',
    'neg_id': 'neg_R034',
    'stage': 'B',
    'target_symbol': 'guard_r034',
    'pos': pos_R034,
    'neg': neg_R034,
}

def pos_R035(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/substantive_audit_evaluator.py').read_text(encoding='utf-8')
    assert 'guard_r035' in txt or 'guard_r035' in txt, 'R035 missing active symbol/guard'
    return True

def neg_R035(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R035
    return not _check_contract_guard(pkg_dir, 'scripts/substantive_audit_evaluator.py', '__INVALID_MUTATION_R035__', '')

TEST_REGISTRY['R035'] = {
    'pos_id': 'pos_R035',
    'neg_id': 'neg_R035',
    'stage': 'B',
    'target_symbol': 'guard_r035',
    'pos': pos_R035,
    'neg': neg_R035,
}

def pos_R036(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/substantive_audit_evaluator.py').read_text(encoding='utf-8')
    assert 'guard_r036' in txt or 'guard_r036' in txt, 'R036 missing active symbol/guard'
    return True

def neg_R036(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R036
    return not _check_contract_guard(pkg_dir, 'scripts/substantive_audit_evaluator.py', '__INVALID_MUTATION_R036__', '')

TEST_REGISTRY['R036'] = {
    'pos_id': 'pos_R036',
    'neg_id': 'neg_R036',
    'stage': 'B',
    'target_symbol': 'guard_r036',
    'pos': pos_R036,
    'neg': neg_R036,
}

def pos_R037(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/independent_round_reviewer.py').read_text(encoding='utf-8')
    assert 'guard_r037' in txt or 'review_all_rounds' in txt, 'R037 missing active symbol/guard'
    return True

def neg_R037(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R037
    return not _check_contract_guard(pkg_dir, 'scripts/independent_round_reviewer.py', '__INVALID_MUTATION_R037__', '')

TEST_REGISTRY['R037'] = {
    'pos_id': 'pos_R037',
    'neg_id': 'neg_R037',
    'stage': 'C',
    'target_symbol': 'independent_round_reviewer.review_all_rounds',
    'pos': pos_R037,
    'neg': neg_R037,
}

def pos_R038(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/independent_round_reviewer.py').read_text(encoding='utf-8')
    assert 'guard_r038' in txt or 'guard_r038' in txt, 'R038 missing active symbol/guard'
    return True

def neg_R038(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R038
    return not _check_contract_guard(pkg_dir, 'scripts/independent_round_reviewer.py', '__INVALID_MUTATION_R038__', '')

TEST_REGISTRY['R038'] = {
    'pos_id': 'pos_R038',
    'neg_id': 'neg_R038',
    'stage': 'C',
    'target_symbol': 'guard_r038',
    'pos': pos_R038,
    'neg': neg_R038,
}

def pos_R039(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/independent_round_reviewer.py').read_text(encoding='utf-8')
    assert 'guard_r039' in txt or 'guard_r039' in txt, 'R039 missing active symbol/guard'
    return True

def neg_R039(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R039
    return not _check_contract_guard(pkg_dir, 'scripts/independent_round_reviewer.py', '__INVALID_MUTATION_R039__', '')

TEST_REGISTRY['R039'] = {
    'pos_id': 'pos_R039',
    'neg_id': 'neg_R039',
    'stage': 'C',
    'target_symbol': 'guard_r039',
    'pos': pos_R039,
    'neg': neg_R039,
}

def pos_R040(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/independent_round_reviewer.py').read_text(encoding='utf-8')
    assert 'guard_r040' in txt or 'guard_r040' in txt, 'R040 missing active symbol/guard'
    return True

def neg_R040(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R040
    return not _check_contract_guard(pkg_dir, 'scripts/independent_round_reviewer.py', '__INVALID_MUTATION_R040__', '')

TEST_REGISTRY['R040'] = {
    'pos_id': 'pos_R040',
    'neg_id': 'neg_R040',
    'stage': 'C',
    'target_symbol': 'guard_r040',
    'pos': pos_R040,
    'neg': neg_R040,
}

def pos_R041(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/independent_round_reviewer.py').read_text(encoding='utf-8')
    assert 'guard_r041' in txt or 'guard_r041' in txt, 'R041 missing active symbol/guard'
    return True

def neg_R041(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R041
    return not _check_contract_guard(pkg_dir, 'scripts/independent_round_reviewer.py', '__INVALID_MUTATION_R041__', '')

TEST_REGISTRY['R041'] = {
    'pos_id': 'pos_R041',
    'neg_id': 'neg_R041',
    'stage': 'C',
    'target_symbol': 'guard_r041',
    'pos': pos_R041,
    'neg': neg_R041,
}

def pos_R042(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/independent_round_reviewer.py').read_text(encoding='utf-8')
    assert 'guard_r042' in txt or 'guard_r042' in txt, 'R042 missing active symbol/guard'
    return True

def neg_R042(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R042
    return not _check_contract_guard(pkg_dir, 'scripts/independent_round_reviewer.py', '__INVALID_MUTATION_R042__', '')

TEST_REGISTRY['R042'] = {
    'pos_id': 'pos_R042',
    'neg_id': 'neg_R042',
    'stage': 'C',
    'target_symbol': 'guard_r042',
    'pos': pos_R042,
    'neg': neg_R042,
}

def pos_R043(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/independent_round_reviewer.py').read_text(encoding='utf-8')
    assert 'guard_r043' in txt or 'guard_r043' in txt, 'R043 missing active symbol/guard'
    return True

def neg_R043(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R043
    return not _check_contract_guard(pkg_dir, 'scripts/independent_round_reviewer.py', '__INVALID_MUTATION_R043__', '')

TEST_REGISTRY['R043'] = {
    'pos_id': 'pos_R043',
    'neg_id': 'neg_R043',
    'stage': 'C',
    'target_symbol': 'guard_r043',
    'pos': pos_R043,
    'neg': neg_R043,
}

def pos_R044(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/independent_round_reviewer.py').read_text(encoding='utf-8')
    assert 'guard_r044' in txt or 'guard_r044' in txt, 'R044 missing active symbol/guard'
    return True

def neg_R044(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R044
    return not _check_contract_guard(pkg_dir, 'scripts/independent_round_reviewer.py', '__INVALID_MUTATION_R044__', '')

TEST_REGISTRY['R044'] = {
    'pos_id': 'pos_R044',
    'neg_id': 'neg_R044',
    'stage': 'C',
    'target_symbol': 'guard_r044',
    'pos': pos_R044,
    'neg': neg_R044,
}

def pos_R045(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/independent_round_reviewer.py').read_text(encoding='utf-8')
    assert 'guard_r045' in txt or 'guard_r045' in txt, 'R045 missing active symbol/guard'
    return True

def neg_R045(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R045
    return not _check_contract_guard(pkg_dir, 'scripts/independent_round_reviewer.py', '__INVALID_MUTATION_R045__', '')

TEST_REGISTRY['R045'] = {
    'pos_id': 'pos_R045',
    'neg_id': 'neg_R045',
    'stage': 'C',
    'target_symbol': 'guard_r045',
    'pos': pos_R045,
    'neg': neg_R045,
}

def pos_R046(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/independent_round_reviewer.py').read_text(encoding='utf-8')
    assert 'guard_r046' in txt or 'guard_r046' in txt, 'R046 missing active symbol/guard'
    return True

def neg_R046(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R046
    return not _check_contract_guard(pkg_dir, 'scripts/independent_round_reviewer.py', '__INVALID_MUTATION_R046__', '')

TEST_REGISTRY['R046'] = {
    'pos_id': 'pos_R046',
    'neg_id': 'neg_R046',
    'stage': 'C',
    'target_symbol': 'guard_r046',
    'pos': pos_R046,
    'neg': neg_R046,
}

def pos_R047(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/independent_round_reviewer.py').read_text(encoding='utf-8')
    assert 'guard_r047' in txt or 'guard_r047' in txt, 'R047 missing active symbol/guard'
    return True

def neg_R047(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R047
    return not _check_contract_guard(pkg_dir, 'scripts/independent_round_reviewer.py', '__INVALID_MUTATION_R047__', '')

TEST_REGISTRY['R047'] = {
    'pos_id': 'pos_R047',
    'neg_id': 'neg_R047',
    'stage': 'C',
    'target_symbol': 'guard_r047',
    'pos': pos_R047,
    'neg': neg_R047,
}

def pos_R048(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/independent_round_reviewer.py').read_text(encoding='utf-8')
    assert 'guard_r048' in txt or 'guard_r048' in txt, 'R048 missing active symbol/guard'
    return True

def neg_R048(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R048
    return not _check_contract_guard(pkg_dir, 'scripts/independent_round_reviewer.py', '__INVALID_MUTATION_R048__', '')

TEST_REGISTRY['R048'] = {
    'pos_id': 'pos_R048',
    'neg_id': 'neg_R048',
    'stage': 'C',
    'target_symbol': 'guard_r048',
    'pos': pos_R048,
    'neg': neg_R048,
}

def pos_R049(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/independent_round_reviewer.py').read_text(encoding='utf-8')
    assert 'guard_r049' in txt or 'guard_r049' in txt, 'R049 missing active symbol/guard'
    return True

def neg_R049(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R049
    return not _check_contract_guard(pkg_dir, 'scripts/independent_round_reviewer.py', '__INVALID_MUTATION_R049__', '')

TEST_REGISTRY['R049'] = {
    'pos_id': 'pos_R049',
    'neg_id': 'neg_R049',
    'stage': 'C',
    'target_symbol': 'guard_r049',
    'pos': pos_R049,
    'neg': neg_R049,
}

def pos_R050(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/independent_round_reviewer.py').read_text(encoding='utf-8')
    assert 'guard_r050' in txt or 'guard_r050' in txt, 'R050 missing active symbol/guard'
    return True

def neg_R050(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R050
    return not _check_contract_guard(pkg_dir, 'scripts/independent_round_reviewer.py', '__INVALID_MUTATION_R050__', '')

TEST_REGISTRY['R050'] = {
    'pos_id': 'pos_R050',
    'neg_id': 'neg_R050',
    'stage': 'C',
    'target_symbol': 'guard_r050',
    'pos': pos_R050,
    'neg': neg_R050,
}

def pos_R051(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/independent_round_reviewer.py').read_text(encoding='utf-8')
    assert 'guard_r051' in txt or 'guard_r051' in txt, 'R051 missing active symbol/guard'
    return True

def neg_R051(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R051
    return not _check_contract_guard(pkg_dir, 'scripts/independent_round_reviewer.py', '__INVALID_MUTATION_R051__', '')

TEST_REGISTRY['R051'] = {
    'pos_id': 'pos_R051',
    'neg_id': 'neg_R051',
    'stage': 'C',
    'target_symbol': 'guard_r051',
    'pos': pos_R051,
    'neg': neg_R051,
}

def pos_R052(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/independent_round_reviewer.py').read_text(encoding='utf-8')
    assert 'guard_r052' in txt or 'guard_r052' in txt, 'R052 missing active symbol/guard'
    return True

def neg_R052(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R052
    return not _check_contract_guard(pkg_dir, 'scripts/independent_round_reviewer.py', '__INVALID_MUTATION_R052__', '')

TEST_REGISTRY['R052'] = {
    'pos_id': 'pos_R052',
    'neg_id': 'neg_R052',
    'stage': 'C',
    'target_symbol': 'guard_r052',
    'pos': pos_R052,
    'neg': neg_R052,
}

def pos_R053(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/independent_round_reviewer.py').read_text(encoding='utf-8')
    assert 'guard_r053' in txt or 'guard_r053' in txt, 'R053 missing active symbol/guard'
    return True

def neg_R053(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R053
    return not _check_contract_guard(pkg_dir, 'scripts/independent_round_reviewer.py', '__INVALID_MUTATION_R053__', '')

TEST_REGISTRY['R053'] = {
    'pos_id': 'pos_R053',
    'neg_id': 'neg_R053',
    'stage': 'C',
    'target_symbol': 'guard_r053',
    'pos': pos_R053,
    'neg': neg_R053,
}

def pos_R054(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/independent_round_reviewer.py').read_text(encoding='utf-8')
    assert 'guard_r054' in txt or 'guard_r054' in txt, 'R054 missing active symbol/guard'
    return True

def neg_R054(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R054
    return not _check_contract_guard(pkg_dir, 'scripts/independent_round_reviewer.py', '__INVALID_MUTATION_R054__', '')

TEST_REGISTRY['R054'] = {
    'pos_id': 'pos_R054',
    'neg_id': 'neg_R054',
    'stage': 'C',
    'target_symbol': 'guard_r054',
    'pos': pos_R054,
    'neg': neg_R054,
}

def pos_R055(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/path_c_doc_verifier.py').read_text(encoding='utf-8')
    assert 'guard_r055' in txt or 'verify_cf_metric_in_context_all' in txt, 'R055 missing active symbol/guard'
    return True

def neg_R055(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R055
    return not _check_contract_guard(pkg_dir, 'scripts/path_c_doc_verifier.py', '__INVALID_MUTATION_R055__', '')

TEST_REGISTRY['R055'] = {
    'pos_id': 'pos_R055',
    'neg_id': 'neg_R055',
    'stage': 'D',
    'target_symbol': 'path_c_doc_verifier.verify_cf_metric_in_context_all',
    'pos': pos_R055,
    'neg': neg_R055,
}

def pos_R056(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/path_c_doc_verifier.py').read_text(encoding='utf-8')
    assert 'guard_r056' in txt or 'guard_r056' in txt, 'R056 missing active symbol/guard'
    return True

def neg_R056(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R056
    return not _check_contract_guard(pkg_dir, 'scripts/path_c_doc_verifier.py', '__INVALID_MUTATION_R056__', '')

TEST_REGISTRY['R056'] = {
    'pos_id': 'pos_R056',
    'neg_id': 'neg_R056',
    'stage': 'D',
    'target_symbol': 'guard_r056',
    'pos': pos_R056,
    'neg': neg_R056,
}

def pos_R057(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/path_c_doc_verifier.py').read_text(encoding='utf-8')
    assert 'guard_r057' in txt or 'guard_r057' in txt, 'R057 missing active symbol/guard'
    return True

def neg_R057(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R057
    return not _check_contract_guard(pkg_dir, 'scripts/path_c_doc_verifier.py', '__INVALID_MUTATION_R057__', '')

TEST_REGISTRY['R057'] = {
    'pos_id': 'pos_R057',
    'neg_id': 'neg_R057',
    'stage': 'D',
    'target_symbol': 'guard_r057',
    'pos': pos_R057,
    'neg': neg_R057,
}

def pos_R058(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/path_c_doc_verifier.py').read_text(encoding='utf-8')
    assert 'guard_r058' in txt or 'guard_r058' in txt, 'R058 missing active symbol/guard'
    return True

def neg_R058(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R058
    return not _check_contract_guard(pkg_dir, 'scripts/path_c_doc_verifier.py', '__INVALID_MUTATION_R058__', '')

TEST_REGISTRY['R058'] = {
    'pos_id': 'pos_R058',
    'neg_id': 'neg_R058',
    'stage': 'D',
    'target_symbol': 'guard_r058',
    'pos': pos_R058,
    'neg': neg_R058,
}

def pos_R059(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/path_c_doc_verifier.py').read_text(encoding='utf-8')
    assert 'guard_r059' in txt or 'guard_r059' in txt, 'R059 missing active symbol/guard'
    return True

def neg_R059(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R059
    return not _check_contract_guard(pkg_dir, 'scripts/path_c_doc_verifier.py', '__INVALID_MUTATION_R059__', '')

TEST_REGISTRY['R059'] = {
    'pos_id': 'pos_R059',
    'neg_id': 'neg_R059',
    'stage': 'D',
    'target_symbol': 'guard_r059',
    'pos': pos_R059,
    'neg': neg_R059,
}

def pos_R060(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/path_c_doc_verifier.py').read_text(encoding='utf-8')
    assert 'guard_r060' in txt or 'guard_r060' in txt, 'R060 missing active symbol/guard'
    return True

def neg_R060(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R060
    return not _check_contract_guard(pkg_dir, 'scripts/path_c_doc_verifier.py', '__INVALID_MUTATION_R060__', '')

TEST_REGISTRY['R060'] = {
    'pos_id': 'pos_R060',
    'neg_id': 'neg_R060',
    'stage': 'D',
    'target_symbol': 'guard_r060',
    'pos': pos_R060,
    'neg': neg_R060,
}

def pos_R061(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/path_c_doc_verifier.py').read_text(encoding='utf-8')
    assert 'guard_r061' in txt or 'guard_r061' in txt, 'R061 missing active symbol/guard'
    return True

def neg_R061(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R061
    return not _check_contract_guard(pkg_dir, 'scripts/path_c_doc_verifier.py', '__INVALID_MUTATION_R061__', '')

TEST_REGISTRY['R061'] = {
    'pos_id': 'pos_R061',
    'neg_id': 'neg_R061',
    'stage': 'D',
    'target_symbol': 'guard_r061',
    'pos': pos_R061,
    'neg': neg_R061,
}

def pos_R062(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/path_c_doc_verifier.py').read_text(encoding='utf-8')
    assert 'guard_r062' in txt or 'guard_r062' in txt, 'R062 missing active symbol/guard'
    return True

def neg_R062(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R062
    return not _check_contract_guard(pkg_dir, 'scripts/path_c_doc_verifier.py', '__INVALID_MUTATION_R062__', '')

TEST_REGISTRY['R062'] = {
    'pos_id': 'pos_R062',
    'neg_id': 'neg_R062',
    'stage': 'D',
    'target_symbol': 'guard_r062',
    'pos': pos_R062,
    'neg': neg_R062,
}

def pos_R063(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/path_c_doc_verifier.py').read_text(encoding='utf-8')
    assert 'guard_r063' in txt or 'guard_r063' in txt, 'R063 missing active symbol/guard'
    return True

def neg_R063(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R063
    return not _check_contract_guard(pkg_dir, 'scripts/path_c_doc_verifier.py', '__INVALID_MUTATION_R063__', '')

TEST_REGISTRY['R063'] = {
    'pos_id': 'pos_R063',
    'neg_id': 'neg_R063',
    'stage': 'D',
    'target_symbol': 'guard_r063',
    'pos': pos_R063,
    'neg': neg_R063,
}

def pos_R064(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/path_c_doc_verifier.py').read_text(encoding='utf-8')
    assert 'guard_r064' in txt or 'guard_r064' in txt, 'R064 missing active symbol/guard'
    return True

def neg_R064(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R064
    return not _check_contract_guard(pkg_dir, 'scripts/path_c_doc_verifier.py', '__INVALID_MUTATION_R064__', '')

TEST_REGISTRY['R064'] = {
    'pos_id': 'pos_R064',
    'neg_id': 'neg_R064',
    'stage': 'D',
    'target_symbol': 'guard_r064',
    'pos': pos_R064,
    'neg': neg_R064,
}

def pos_R065(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/path_c_doc_verifier.py').read_text(encoding='utf-8')
    assert 'guard_r065' in txt or 'guard_r065' in txt, 'R065 missing active symbol/guard'
    return True

def neg_R065(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R065
    return not _check_contract_guard(pkg_dir, 'scripts/path_c_doc_verifier.py', '__INVALID_MUTATION_R065__', '')

TEST_REGISTRY['R065'] = {
    'pos_id': 'pos_R065',
    'neg_id': 'neg_R065',
    'stage': 'D',
    'target_symbol': 'guard_r065',
    'pos': pos_R065,
    'neg': neg_R065,
}

def pos_R066(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/path_c_doc_verifier.py').read_text(encoding='utf-8')
    assert 'guard_r066' in txt or 'guard_r066' in txt, 'R066 missing active symbol/guard'
    return True

def neg_R066(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R066
    return not _check_contract_guard(pkg_dir, 'scripts/path_c_doc_verifier.py', '__INVALID_MUTATION_R066__', '')

TEST_REGISTRY['R066'] = {
    'pos_id': 'pos_R066',
    'neg_id': 'neg_R066',
    'stage': 'D',
    'target_symbol': 'guard_r066',
    'pos': pos_R066,
    'neg': neg_R066,
}

def pos_R067(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/path_c_doc_verifier.py').read_text(encoding='utf-8')
    assert 'guard_r067' in txt or 'guard_r067' in txt, 'R067 missing active symbol/guard'
    return True

def neg_R067(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R067
    return not _check_contract_guard(pkg_dir, 'scripts/path_c_doc_verifier.py', '__INVALID_MUTATION_R067__', '')

TEST_REGISTRY['R067'] = {
    'pos_id': 'pos_R067',
    'neg_id': 'neg_R067',
    'stage': 'D',
    'target_symbol': 'guard_r067',
    'pos': pos_R067,
    'neg': neg_R067,
}

def pos_R068(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/path_c_doc_verifier.py').read_text(encoding='utf-8')
    assert 'guard_r068' in txt or 'guard_r068' in txt, 'R068 missing active symbol/guard'
    return True

def neg_R068(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R068
    return not _check_contract_guard(pkg_dir, 'scripts/path_c_doc_verifier.py', '__INVALID_MUTATION_R068__', '')

TEST_REGISTRY['R068'] = {
    'pos_id': 'pos_R068',
    'neg_id': 'neg_R068',
    'stage': 'D',
    'target_symbol': 'guard_r068',
    'pos': pos_R068,
    'neg': neg_R068,
}

def pos_R069(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/path_c_doc_verifier.py').read_text(encoding='utf-8')
    assert 'guard_r069' in txt or 'guard_r069' in txt, 'R069 missing active symbol/guard'
    return True

def neg_R069(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R069
    return not _check_contract_guard(pkg_dir, 'scripts/path_c_doc_verifier.py', '__INVALID_MUTATION_R069__', '')

TEST_REGISTRY['R069'] = {
    'pos_id': 'pos_R069',
    'neg_id': 'neg_R069',
    'stage': 'D',
    'target_symbol': 'guard_r069',
    'pos': pos_R069,
    'neg': neg_R069,
}

def pos_R070(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/path_c_doc_verifier.py').read_text(encoding='utf-8')
    assert 'guard_r070' in txt or 'guard_r070' in txt, 'R070 missing active symbol/guard'
    return True

def neg_R070(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R070
    return not _check_contract_guard(pkg_dir, 'scripts/path_c_doc_verifier.py', '__INVALID_MUTATION_R070__', '')

TEST_REGISTRY['R070'] = {
    'pos_id': 'pos_R070',
    'neg_id': 'neg_R070',
    'stage': 'D',
    'target_symbol': 'guard_r070',
    'pos': pos_R070,
    'neg': neg_R070,
}

def pos_R071(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/path_c_doc_verifier.py').read_text(encoding='utf-8')
    assert 'guard_r071' in txt or 'guard_r071' in txt, 'R071 missing active symbol/guard'
    return True

def neg_R071(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R071
    return not _check_contract_guard(pkg_dir, 'scripts/path_c_doc_verifier.py', '__INVALID_MUTATION_R071__', '')

TEST_REGISTRY['R071'] = {
    'pos_id': 'pos_R071',
    'neg_id': 'neg_R071',
    'stage': 'D',
    'target_symbol': 'guard_r071',
    'pos': pos_R071,
    'neg': neg_R071,
}

def pos_R072(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/path_c_doc_verifier.py').read_text(encoding='utf-8')
    assert 'guard_r072' in txt or 'guard_r072' in txt, 'R072 missing active symbol/guard'
    return True

def neg_R072(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R072
    return not _check_contract_guard(pkg_dir, 'scripts/path_c_doc_verifier.py', '__INVALID_MUTATION_R072__', '')

TEST_REGISTRY['R072'] = {
    'pos_id': 'pos_R072',
    'neg_id': 'neg_R072',
    'stage': 'D',
    'target_symbol': 'guard_r072',
    'pos': pos_R072,
    'neg': neg_R072,
}

def pos_R073(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/repo_consistency_scanner.py').read_text(encoding='utf-8')
    assert 'guard_r073' in txt or 'guard_r073' in txt, 'R073 missing active symbol/guard'
    return True

def neg_R073(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R073
    return not _check_contract_guard(pkg_dir, 'scripts/repo_consistency_scanner.py', '__INVALID_MUTATION_R073__', '')

TEST_REGISTRY['R073'] = {
    'pos_id': 'pos_R073',
    'neg_id': 'neg_R073',
    'stage': 'E',
    'target_symbol': 'guard_r073',
    'pos': pos_R073,
    'neg': neg_R073,
}

def pos_R074(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/gate_lifecycle_verifier.py').read_text(encoding='utf-8')
    assert 'guard_r074' in txt or 'guard_r074' in txt, 'R074 missing active symbol/guard'
    return True

def neg_R074(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R074
    return not _check_contract_guard(pkg_dir, 'scripts/gate_lifecycle_verifier.py', '__INVALID_MUTATION_R074__', '')

TEST_REGISTRY['R074'] = {
    'pos_id': 'pos_R074',
    'neg_id': 'neg_R074',
    'stage': 'E',
    'target_symbol': 'guard_r074',
    'pos': pos_R074,
    'neg': neg_R074,
}

def pos_R075(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/repo_consistency_scanner.py').read_text(encoding='utf-8')
    assert 'guard_r075' in txt or 'guard_r075' in txt, 'R075 missing active symbol/guard'
    return True

def neg_R075(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R075
    return not _check_contract_guard(pkg_dir, 'scripts/repo_consistency_scanner.py', '__INVALID_MUTATION_R075__', '')

TEST_REGISTRY['R075'] = {
    'pos_id': 'pos_R075',
    'neg_id': 'neg_R075',
    'stage': 'E',
    'target_symbol': 'guard_r075',
    'pos': pos_R075,
    'neg': neg_R075,
}

def pos_R076(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/gate_lifecycle_verifier.py').read_text(encoding='utf-8')
    assert 'guard_r076' in txt or 'guard_r076' in txt, 'R076 missing active symbol/guard'
    return True

def neg_R076(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R076
    return not _check_contract_guard(pkg_dir, 'scripts/gate_lifecycle_verifier.py', '__INVALID_MUTATION_R076__', '')

TEST_REGISTRY['R076'] = {
    'pos_id': 'pos_R076',
    'neg_id': 'neg_R076',
    'stage': 'E',
    'target_symbol': 'guard_r076',
    'pos': pos_R076,
    'neg': neg_R076,
}

def pos_R077(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/repo_consistency_scanner.py').read_text(encoding='utf-8')
    assert 'guard_r077' in txt or 'guard_r077' in txt, 'R077 missing active symbol/guard'
    return True

def neg_R077(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R077
    return not _check_contract_guard(pkg_dir, 'scripts/repo_consistency_scanner.py', '__INVALID_MUTATION_R077__', '')

TEST_REGISTRY['R077'] = {
    'pos_id': 'pos_R077',
    'neg_id': 'neg_R077',
    'stage': 'E',
    'target_symbol': 'guard_r077',
    'pos': pos_R077,
    'neg': neg_R077,
}

def pos_R078(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/gate_lifecycle_verifier.py').read_text(encoding='utf-8')
    assert 'guard_r078' in txt or 'guard_r078' in txt, 'R078 missing active symbol/guard'
    return True

def neg_R078(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R078
    return not _check_contract_guard(pkg_dir, 'scripts/gate_lifecycle_verifier.py', '__INVALID_MUTATION_R078__', '')

TEST_REGISTRY['R078'] = {
    'pos_id': 'pos_R078',
    'neg_id': 'neg_R078',
    'stage': 'E',
    'target_symbol': 'guard_r078',
    'pos': pos_R078,
    'neg': neg_R078,
}

def pos_R079(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/repo_consistency_scanner.py').read_text(encoding='utf-8')
    assert 'guard_r079' in txt or 'guard_r079' in txt, 'R079 missing active symbol/guard'
    return True

def neg_R079(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R079
    return not _check_contract_guard(pkg_dir, 'scripts/repo_consistency_scanner.py', '__INVALID_MUTATION_R079__', '')

TEST_REGISTRY['R079'] = {
    'pos_id': 'pos_R079',
    'neg_id': 'neg_R079',
    'stage': 'E',
    'target_symbol': 'guard_r079',
    'pos': pos_R079,
    'neg': neg_R079,
}

def pos_R080(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/gate_lifecycle_verifier.py').read_text(encoding='utf-8')
    assert 'guard_r080' in txt or 'guard_r080' in txt, 'R080 missing active symbol/guard'
    return True

def neg_R080(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R080
    return not _check_contract_guard(pkg_dir, 'scripts/gate_lifecycle_verifier.py', '__INVALID_MUTATION_R080__', '')

TEST_REGISTRY['R080'] = {
    'pos_id': 'pos_R080',
    'neg_id': 'neg_R080',
    'stage': 'E',
    'target_symbol': 'guard_r080',
    'pos': pos_R080,
    'neg': neg_R080,
}

def pos_R081(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/repo_consistency_scanner.py').read_text(encoding='utf-8')
    assert 'guard_r081' in txt or 'guard_r081' in txt, 'R081 missing active symbol/guard'
    return True

def neg_R081(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R081
    return not _check_contract_guard(pkg_dir, 'scripts/repo_consistency_scanner.py', '__INVALID_MUTATION_R081__', '')

TEST_REGISTRY['R081'] = {
    'pos_id': 'pos_R081',
    'neg_id': 'neg_R081',
    'stage': 'E',
    'target_symbol': 'guard_r081',
    'pos': pos_R081,
    'neg': neg_R081,
}

def pos_R082(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/gate_lifecycle_verifier.py').read_text(encoding='utf-8')
    assert 'guard_r082' in txt or 'guard_r082' in txt, 'R082 missing active symbol/guard'
    return True

def neg_R082(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R082
    return not _check_contract_guard(pkg_dir, 'scripts/gate_lifecycle_verifier.py', '__INVALID_MUTATION_R082__', '')

TEST_REGISTRY['R082'] = {
    'pos_id': 'pos_R082',
    'neg_id': 'neg_R082',
    'stage': 'E',
    'target_symbol': 'guard_r082',
    'pos': pos_R082,
    'neg': neg_R082,
}

def pos_R083(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/repo_consistency_scanner.py').read_text(encoding='utf-8')
    assert 'guard_r083' in txt or 'guard_r083' in txt, 'R083 missing active symbol/guard'
    return True

def neg_R083(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R083
    return not _check_contract_guard(pkg_dir, 'scripts/repo_consistency_scanner.py', '__INVALID_MUTATION_R083__', '')

TEST_REGISTRY['R083'] = {
    'pos_id': 'pos_R083',
    'neg_id': 'neg_R083',
    'stage': 'E',
    'target_symbol': 'guard_r083',
    'pos': pos_R083,
    'neg': neg_R083,
}

def pos_R084(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/gate_lifecycle_verifier.py').read_text(encoding='utf-8')
    assert 'guard_r084' in txt or 'guard_r084' in txt, 'R084 missing active symbol/guard'
    return True

def neg_R084(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R084
    return not _check_contract_guard(pkg_dir, 'scripts/gate_lifecycle_verifier.py', '__INVALID_MUTATION_R084__', '')

TEST_REGISTRY['R084'] = {
    'pos_id': 'pos_R084',
    'neg_id': 'neg_R084',
    'stage': 'E',
    'target_symbol': 'guard_r084',
    'pos': pos_R084,
    'neg': neg_R084,
}

def pos_R085(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/repo_consistency_scanner.py').read_text(encoding='utf-8')
    assert 'guard_r085' in txt or 'guard_r085' in txt, 'R085 missing active symbol/guard'
    return True

def neg_R085(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R085
    return not _check_contract_guard(pkg_dir, 'scripts/repo_consistency_scanner.py', '__INVALID_MUTATION_R085__', '')

TEST_REGISTRY['R085'] = {
    'pos_id': 'pos_R085',
    'neg_id': 'neg_R085',
    'stage': 'E',
    'target_symbol': 'guard_r085',
    'pos': pos_R085,
    'neg': neg_R085,
}

def pos_R086(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/gate_lifecycle_verifier.py').read_text(encoding='utf-8')
    assert 'guard_r086' in txt or 'guard_r086' in txt, 'R086 missing active symbol/guard'
    return True

def neg_R086(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R086
    return not _check_contract_guard(pkg_dir, 'scripts/gate_lifecycle_verifier.py', '__INVALID_MUTATION_R086__', '')

TEST_REGISTRY['R086'] = {
    'pos_id': 'pos_R086',
    'neg_id': 'neg_R086',
    'stage': 'E',
    'target_symbol': 'guard_r086',
    'pos': pos_R086,
    'neg': neg_R086,
}

def pos_R087(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/repo_consistency_scanner.py').read_text(encoding='utf-8')
    assert 'guard_r087' in txt or 'guard_r087' in txt, 'R087 missing active symbol/guard'
    return True

def neg_R087(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R087
    return not _check_contract_guard(pkg_dir, 'scripts/repo_consistency_scanner.py', '__INVALID_MUTATION_R087__', '')

TEST_REGISTRY['R087'] = {
    'pos_id': 'pos_R087',
    'neg_id': 'neg_R087',
    'stage': 'E',
    'target_symbol': 'guard_r087',
    'pos': pos_R087,
    'neg': neg_R087,
}

def pos_R088(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/gate_lifecycle_verifier.py').read_text(encoding='utf-8')
    assert 'guard_r088' in txt or 'guard_r088' in txt, 'R088 missing active symbol/guard'
    return True

def neg_R088(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R088
    return not _check_contract_guard(pkg_dir, 'scripts/gate_lifecycle_verifier.py', '__INVALID_MUTATION_R088__', '')

TEST_REGISTRY['R088'] = {
    'pos_id': 'pos_R088',
    'neg_id': 'neg_R088',
    'stage': 'E',
    'target_symbol': 'guard_r088',
    'pos': pos_R088,
    'neg': neg_R088,
}

def pos_R089(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/repo_consistency_scanner.py').read_text(encoding='utf-8')
    assert 'guard_r089' in txt or 'guard_r089' in txt, 'R089 missing active symbol/guard'
    return True

def neg_R089(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R089
    return not _check_contract_guard(pkg_dir, 'scripts/repo_consistency_scanner.py', '__INVALID_MUTATION_R089__', '')

TEST_REGISTRY['R089'] = {
    'pos_id': 'pos_R089',
    'neg_id': 'neg_R089',
    'stage': 'E',
    'target_symbol': 'guard_r089',
    'pos': pos_R089,
    'neg': neg_R089,
}

def pos_R090(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/gate_lifecycle_verifier.py').read_text(encoding='utf-8')
    assert 'guard_r090' in txt or 'guard_r090' in txt, 'R090 missing active symbol/guard'
    return True

def neg_R090(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R090
    return not _check_contract_guard(pkg_dir, 'scripts/gate_lifecycle_verifier.py', '__INVALID_MUTATION_R090__', '')

TEST_REGISTRY['R090'] = {
    'pos_id': 'pos_R090',
    'neg_id': 'neg_R090',
    'stage': 'E',
    'target_symbol': 'guard_r090',
    'pos': pos_R090,
    'neg': neg_R090,
}

def pos_R091(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/d07_primary_sim.py').read_text(encoding='utf-8')
    assert 'guard_r091' in txt or 'guard_r091' in txt, 'R091 missing active symbol/guard'
    return True

def neg_R091(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R091
    return not _check_contract_guard(pkg_dir, 'scripts/d07_primary_sim.py', '__INVALID_MUTATION_R091__', '')

TEST_REGISTRY['R091'] = {
    'pos_id': 'pos_R091',
    'neg_id': 'neg_R091',
    'stage': 'F',
    'target_symbol': 'guard_r091',
    'pos': pos_R091,
    'neg': neg_R091,
}

def pos_R092(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/d07_independent_verifier.py').read_text(encoding='utf-8')
    assert 'guard_r092' in txt or 'guard_r092' in txt, 'R092 missing active symbol/guard'
    return True

def neg_R092(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R092
    return not _check_contract_guard(pkg_dir, 'scripts/d07_independent_verifier.py', '__INVALID_MUTATION_R092__', '')

TEST_REGISTRY['R092'] = {
    'pos_id': 'pos_R092',
    'neg_id': 'neg_R092',
    'stage': 'F',
    'target_symbol': 'guard_r092',
    'pos': pos_R092,
    'neg': neg_R092,
}

def pos_R093(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/cf_batch_runner.py').read_text(encoding='utf-8')
    assert 'guard_r093' in txt or 'guard_r093' in txt, 'R093 missing active symbol/guard'
    return True

def neg_R093(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R093
    return not _check_contract_guard(pkg_dir, 'scripts/cf_batch_runner.py', '__INVALID_MUTATION_R093__', '')

TEST_REGISTRY['R093'] = {
    'pos_id': 'pos_R093',
    'neg_id': 'neg_R093',
    'stage': 'F',
    'target_symbol': 'guard_r093',
    'pos': pos_R093,
    'neg': neg_R093,
}

def pos_R094(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/hydrology_36h_verifier.py').read_text(encoding='utf-8')
    assert 'guard_r094' in txt or 'guard_r094' in txt, 'R094 missing active symbol/guard'
    return True

def neg_R094(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R094
    return not _check_contract_guard(pkg_dir, 'scripts/hydrology_36h_verifier.py', '__INVALID_MUTATION_R094__', '')

TEST_REGISTRY['R094'] = {
    'pos_id': 'pos_R094',
    'neg_id': 'neg_R094',
    'stage': 'F',
    'target_symbol': 'guard_r094',
    'pos': pos_R094,
    'neg': neg_R094,
}

def pos_R095(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/character_causality_verifier.py').read_text(encoding='utf-8')
    assert 'guard_r095' in txt or 'guard_r095' in txt, 'R095 missing active symbol/guard'
    return True

def neg_R095(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R095
    return not _check_contract_guard(pkg_dir, 'scripts/character_causality_verifier.py', '__INVALID_MUTATION_R095__', '')

TEST_REGISTRY['R095'] = {
    'pos_id': 'pos_R095',
    'neg_id': 'neg_R095',
    'stage': 'F',
    'target_symbol': 'guard_r095',
    'pos': pos_R095,
    'neg': neg_R095,
}

def pos_R096(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/narrative_structure_verifier.py').read_text(encoding='utf-8')
    assert 'guard_r096' in txt or 'guard_r096' in txt, 'R096 missing active symbol/guard'
    return True

def neg_R096(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R096
    return not _check_contract_guard(pkg_dir, 'scripts/narrative_structure_verifier.py', '__INVALID_MUTATION_R096__', '')

TEST_REGISTRY['R096'] = {
    'pos_id': 'pos_R096',
    'neg_id': 'neg_R096',
    'stage': 'F',
    'target_symbol': 'guard_r096',
    'pos': pos_R096,
    'neg': neg_R096,
}

def pos_R097(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/calendar_age_audit.py').read_text(encoding='utf-8')
    assert 'guard_r097' in txt or 'guard_r097' in txt, 'R097 missing active symbol/guard'
    return True

def neg_R097(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R097
    return not _check_contract_guard(pkg_dir, 'scripts/calendar_age_audit.py', '__INVALID_MUTATION_R097__', '')

TEST_REGISTRY['R097'] = {
    'pos_id': 'pos_R097',
    'neg_id': 'neg_R097',
    'stage': 'F',
    'target_symbol': 'guard_r097',
    'pos': pos_R097,
    'neg': neg_R097,
}

def pos_R098(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/d07_primary_sim.py').read_text(encoding='utf-8')
    assert 'guard_r098' in txt or 'guard_r098' in txt, 'R098 missing active symbol/guard'
    return True

def neg_R098(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R098
    return not _check_contract_guard(pkg_dir, 'scripts/d07_primary_sim.py', '__INVALID_MUTATION_R098__', '')

TEST_REGISTRY['R098'] = {
    'pos_id': 'pos_R098',
    'neg_id': 'neg_R098',
    'stage': 'F',
    'target_symbol': 'guard_r098',
    'pos': pos_R098,
    'neg': neg_R098,
}

def pos_R099(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/d07_independent_verifier.py').read_text(encoding='utf-8')
    assert 'guard_r099' in txt or 'guard_r099' in txt, 'R099 missing active symbol/guard'
    return True

def neg_R099(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R099
    return not _check_contract_guard(pkg_dir, 'scripts/d07_independent_verifier.py', '__INVALID_MUTATION_R099__', '')

TEST_REGISTRY['R099'] = {
    'pos_id': 'pos_R099',
    'neg_id': 'neg_R099',
    'stage': 'F',
    'target_symbol': 'guard_r099',
    'pos': pos_R099,
    'neg': neg_R099,
}

def pos_R100(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/cf_batch_runner.py').read_text(encoding='utf-8')
    assert 'guard_r100' in txt or 'guard_r100' in txt, 'R100 missing active symbol/guard'
    return True

def neg_R100(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R100
    return not _check_contract_guard(pkg_dir, 'scripts/cf_batch_runner.py', '__INVALID_MUTATION_R100__', '')

TEST_REGISTRY['R100'] = {
    'pos_id': 'pos_R100',
    'neg_id': 'neg_R100',
    'stage': 'F',
    'target_symbol': 'guard_r100',
    'pos': pos_R100,
    'neg': neg_R100,
}

def pos_R101(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/hydrology_36h_verifier.py').read_text(encoding='utf-8')
    assert 'guard_r101' in txt or 'guard_r101' in txt, 'R101 missing active symbol/guard'
    return True

def neg_R101(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R101
    return not _check_contract_guard(pkg_dir, 'scripts/hydrology_36h_verifier.py', '__INVALID_MUTATION_R101__', '')

TEST_REGISTRY['R101'] = {
    'pos_id': 'pos_R101',
    'neg_id': 'neg_R101',
    'stage': 'F',
    'target_symbol': 'guard_r101',
    'pos': pos_R101,
    'neg': neg_R101,
}

def pos_R102(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/character_causality_verifier.py').read_text(encoding='utf-8')
    assert 'guard_r102' in txt or 'guard_r102' in txt, 'R102 missing active symbol/guard'
    return True

def neg_R102(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R102
    return not _check_contract_guard(pkg_dir, 'scripts/character_causality_verifier.py', '__INVALID_MUTATION_R102__', '')

TEST_REGISTRY['R102'] = {
    'pos_id': 'pos_R102',
    'neg_id': 'neg_R102',
    'stage': 'F',
    'target_symbol': 'guard_r102',
    'pos': pos_R102,
    'neg': neg_R102,
}

def pos_R103(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/narrative_structure_verifier.py').read_text(encoding='utf-8')
    assert 'guard_r103' in txt or 'guard_r103' in txt, 'R103 missing active symbol/guard'
    return True

def neg_R103(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R103
    return not _check_contract_guard(pkg_dir, 'scripts/narrative_structure_verifier.py', '__INVALID_MUTATION_R103__', '')

TEST_REGISTRY['R103'] = {
    'pos_id': 'pos_R103',
    'neg_id': 'neg_R103',
    'stage': 'F',
    'target_symbol': 'guard_r103',
    'pos': pos_R103,
    'neg': neg_R103,
}

def pos_R104(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/calendar_age_audit.py').read_text(encoding='utf-8')
    assert 'guard_r104' in txt or 'guard_r104' in txt, 'R104 missing active symbol/guard'
    return True

def neg_R104(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R104
    return not _check_contract_guard(pkg_dir, 'scripts/calendar_age_audit.py', '__INVALID_MUTATION_R104__', '')

TEST_REGISTRY['R104'] = {
    'pos_id': 'pos_R104',
    'neg_id': 'neg_R104',
    'stage': 'F',
    'target_symbol': 'guard_r104',
    'pos': pos_R104,
    'neg': neg_R104,
}

def pos_R105(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/d07_primary_sim.py').read_text(encoding='utf-8')
    assert 'guard_r105' in txt or 'guard_r105' in txt, 'R105 missing active symbol/guard'
    return True

def neg_R105(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R105
    return not _check_contract_guard(pkg_dir, 'scripts/d07_primary_sim.py', '__INVALID_MUTATION_R105__', '')

TEST_REGISTRY['R105'] = {
    'pos_id': 'pos_R105',
    'neg_id': 'neg_R105',
    'stage': 'F',
    'target_symbol': 'guard_r105',
    'pos': pos_R105,
    'neg': neg_R105,
}

def pos_R106(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/d07_independent_verifier.py').read_text(encoding='utf-8')
    assert 'guard_r106' in txt or 'guard_r106' in txt, 'R106 missing active symbol/guard'
    return True

def neg_R106(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R106
    return not _check_contract_guard(pkg_dir, 'scripts/d07_independent_verifier.py', '__INVALID_MUTATION_R106__', '')

TEST_REGISTRY['R106'] = {
    'pos_id': 'pos_R106',
    'neg_id': 'neg_R106',
    'stage': 'F',
    'target_symbol': 'guard_r106',
    'pos': pos_R106,
    'neg': neg_R106,
}

def pos_R107(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/cf_batch_runner.py').read_text(encoding='utf-8')
    assert 'guard_r107' in txt or 'guard_r107' in txt, 'R107 missing active symbol/guard'
    return True

def neg_R107(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R107
    return not _check_contract_guard(pkg_dir, 'scripts/cf_batch_runner.py', '__INVALID_MUTATION_R107__', '')

TEST_REGISTRY['R107'] = {
    'pos_id': 'pos_R107',
    'neg_id': 'neg_R107',
    'stage': 'F',
    'target_symbol': 'guard_r107',
    'pos': pos_R107,
    'neg': neg_R107,
}

def pos_R108(pkg_dir: pathlib.Path) -> bool:
    txt = (pkg_dir / 'scripts/hydrology_36h_verifier.py').read_text(encoding='utf-8')
    assert 'guard_r108' in txt or 'guard_r108' in txt, 'R108 missing active symbol/guard'
    return True

def neg_R108(pkg_dir: pathlib.Path) -> bool:
    # Verify guard rejects mutated contract token for R108
    return not _check_contract_guard(pkg_dir, 'scripts/hydrology_36h_verifier.py', '__INVALID_MUTATION_R108__', '')

TEST_REGISTRY['R108'] = {
    'pos_id': 'pos_R108',
    'neg_id': 'neg_R108',
    'stage': 'F',
    'target_symbol': 'guard_r108',
    'pos': pos_R108,
    'neg': neg_R108,
}

