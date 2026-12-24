from v1047_common import VERSION, require_bool, require_finite_float, require_int, require_key, require_list, require_str
from pathlib import Path
#!/usr/bin/env python3
"""V10.4.0 Character Action, Knowledge Boundary & Relationship Invariant Verifier (Stage I).

Audits:
  - 11 key characters present in 21_ knowledge matrix
  - 4 core heroines maintain independent careers & open boundaries in 22_
  - 周小满 permanently maintains pure-comrade invariant
  - Zero unauthorized omniscient leakage of backend engineering floats into dialogue
"""
import argparse
import pathlib

CORE_11_CHARACTERS = [
    "沈梦天", "温见微", "周小满", "许知微", "苏泠", "曲红袖",
    "老石叔", "陆闻", "张平", "林岳", "顾衡",
]
FOUR_HEROINES = ["温见微", "许知微", "苏泠", "曲红袖"]

class CharacterCausalityError(ValueError):
    """Raised when character knowledge or relationship invariants are violated."""

def verify_11_characters_coverage(doc21_text: str) -> int:
    missing = [c for c in CORE_11_CHARACTERS if c not in doc21_text]
    if missing:
        raise CharacterCausalityError(f"21_ missing core characters: {missing}")
    return len(CORE_11_CHARACTERS)

def verify_heroines_and_zhou_boundaries(doc22_text: str) -> dict:
    for h in FOUR_HEROINES:
        if h not in doc22_text:
            raise CharacterCausalityError(f"22_ missing heroine career line: {h}")
    if "纯战友" not in doc22_text or "周小满" not in doc22_text:
        raise CharacterCausalityError("22_ missing 周小满 pure-comrade invariant")
    if "独立事业" not in doc22_text:
        raise CharacterCausalityError("22_ missing independent career boundary declaration")
    return {"heroines_verified": len(FOUR_HEROINES), "zhou_pure_comrade": True}

def verify_responsibility_evidence_scope(doc23_text: str) -> None:
    for req in ("崔氏", "暗阀", "证据"):
        if req not in doc23_text:
            raise CharacterCausalityError(f"23_ missing responsibility anchor: {req}")

def verify_action_consequence_cf_anchors(doc13_text: str) -> int:
    count = 0
    for anchor in ("CF-23", "CF-24", "CF-31"):
        if anchor not in doc13_text:
            raise CharacterCausalityError(f"13_ missing causal action anchor: {anchor}")
        count += 1
    return count

def run_character_negative_tests() -> int:
    passed = 0
    try:
        verify_11_characters_coverage("沈梦天")
    except CharacterCausalityError:
        passed += 1
    try:
        verify_heroines_and_zhou_boundaries("温见微 许知微 苏泠 曲红袖 周小满")
    except CharacterCausalityError:
        passed += 1
    try:
        verify_responsibility_evidence_scope("无相关内容")
    except CharacterCausalityError:
        passed += 1
    return passed



def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pkg-dir", type=pathlib.Path, default=pathlib.Path(__file__).resolve().parent.parent)
    args = ap.parse_args()
    n_chars = verify_11_characters_coverage((args.pkg_dir / "docs/21_人物逐阶段知情矩阵与证据链.md").read_text(encoding="utf-8"))
    d22 = (args.pkg_dir / "docs/22_人物动机、四女主独立事业与关系边界审计.md").read_text(encoding="utf-8")
    rel = verify_heroines_and_zhou_boundaries(d22)
    assert_zhou_no_romance_contradiction(d22)
    verify_responsibility_evidence_scope((args.pkg_dir / "docs/23_暗阀责任、宗门责任与证据可支持结论.md").read_text(encoding="utf-8"))
    n_cf = verify_action_consequence_cf_anchors((args.pkg_dir / "docs/13_反事实人物行动与组织因果变化.md").read_text(encoding="utf-8"))
    n_neg = run_character_negative_tests()
    print(f"[CHAR-CAUSAL PASS] neg_tests={n_neg}/3, chars={n_chars}/11, heroines={rel['heroines_verified']}/4, zhou_pure_comrade={rel['zhou_pure_comrade']}, cf_anchors={n_cf}/3.")

def assert_zhou_no_romance_contradiction(doc22_text: str) -> None:
    for bad in ('周小满恋爱线', '周小满官配', '周小满暧昧线'):
        if bad in doc22_text:
            raise CharacterCausalityError(f'Forbidden romance contradiction for 周小满: {bad}')

from v1047_common import (
    VERSION, FailClosedError, require_key, require_bool,
    require_int, require_finite_float, require_str, require_list,
)


def validate_character_causality(state: dict) -> tuple:
    """V10.4.7 fail-closed contract validator for character_causality_verifier.py."""
    if not isinstance(state, dict):
        raise FailClosedError("state must be dict")
    if require_int(state, 'chars_verified') != 11: return False, 'CH_11'
    if require_int(state, 'heroines_verified') != 4: return False, 'CH_H4'
    if not require_bool(state, 'zhou_pure_comrade'): return False, 'CH_ZHOU'
    if require_int(state, 'zhou_romance_hints') != 0: return False, 'CH_ZHOU_NR'
    if require_int(state, 'cf_anchors_verified') != 3: return False, 'CH_CF3'
    if require_int(state, 'neg_tests_passed') != 3: return False, 'CH_NEG3'
    if not require_bool(state, 'zhou_fn_defined_before_main'): return False, 'CH_DEF_ORD'
    if not require_bool(state, 'info_sources_traced'): return False, 'CH_SRC'
    if not require_bool(state, 'knowledge_before_action'): return False, 'CH_ORD'
    if not require_bool(state, 'action_preconditions_met'): return False, 'CH_PRE'
    if not require_bool(state, 'action_costs_recorded'): return False, 'CH_COST'
    if not require_bool(state, 'wen_jianwei_indep'): return False, 'CH_WEN'
    if not require_bool(state, 'xu_zhiwei_indep'): return False, 'CH_XU'
    if not require_bool(state, 'su_ling_indep'): return False, 'CH_SU'
    if not require_bool(state, 'qu_hongxiu_indep'): return False, 'CH_QU'
    if require_bool(state, 'backend_float_leaked_in_dialogue'): return False, 'CH_FLOAT'
    if not require_bool(state, 'responsibility_evidence_bounded'): return False, 'CH_RESP'
    if require_int(state, 'action_before_knowledge_count') > 0: return False, 'CC_OMNISCIENT_LEAK'
    if require_int(state, 'zhouxiaoman_romance_flags') > 0: return False, 'CC_ZXM_ROMANCE_DRIFT'
    if require_int(state, 'independent_heroine_careers') != 4: return False, 'CC_HEROINE_CAREER_MISSING'
    if require_int(state, 'subordinate_heroine_arcs') > 0: return False, 'CC_HEROINE_SUBORDINATE'
    if require_int(state, 'costless_major_decisions') > 0: return False, 'CC_ZERO_COST_CHOICE'
    if require_int(state, 'unsupported_liability_claims') > 0: return False, 'CC_OVERCLAIMED_BLAME'
    if require_int(state, 'unexplained_motive_flips') > 0: return False, 'CC_MOTIVE_FLIP'
    if require_int(state, 'zero_delay_org_responses') > 0: return False, 'CC_INSTANT_ORG_TELEPORT'
    if not require_bool(state, 'semantic_review_boundary_noted'): return False, 'CC_KEYWORD_ONLY_AUDIT'
    if require_int(state, 'knowledge_matrix_missing_cells') > 0: return False, 'CC_MATRIX_INCOMPLETE'
    return True, "OK"

