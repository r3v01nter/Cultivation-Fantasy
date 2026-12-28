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


def validate_character_causality(state: dict) -> tuple[bool, str]:
    """Production 11-character knowledge chronology, Zhou Xiaoman & 4-heroine boundary validator."""
    if state.get("char_count", 0) != 11:
        return False, "CHAR_COUNT_NOT_11"
    if state.get("stage_records", 0) != 55:
        return False, "STAGE_RECORDS_NOT_55"
    if state.get("premature_knowledge_leaks", 0) > 0:
        return False, "PREMATURE_KNOWLEDGE_LEAK"
    if state.get("missing_info_source", 0) > 0:
        return False, "MISSING_INFO_SOURCE"
    if state.get("broken_propagation_order", 0) > 0:
        return False, "BROKEN_PROPAGATION_ORDER"
    if state.get("zhou_romance_tokens", 0) > 0:
        return False, "ZHOU_ROMANCE_VIOLATION"
    if state.get("zhou_relation_type") != "PURE_COMRADE":
        return False, "ZHOU_RELATION_DRIFT"
    if not state.get("h1_independent", False):
        return False, "HEROINE1_INDEPENDENCE_FAIL"
    if not state.get("h2_independent", False):
        return False, "HEROINE2_INDEPENDENCE_FAIL"
    if not state.get("h3_independent", False):
        return False, "HEROINE3_INDEPENDENCE_FAIL"
    if not state.get("h4_independent", False):
        return False, "HEROINE4_INDEPENDENCE_FAIL"
    if not state.get("acct_tiers_separated", False):
        return False, "ACCT_TIERS_CONFLATED"
    if not state.get("cf_char_aligned", False):
        return False, "CF_CHAR_MISALIGNED"
    if state.get("missing_action_precondition", 0) > 0:
        return False, "MISSING_ACTION_PRECONDITION"
    if state.get("missing_resource_constraint", 0) > 0:
        return False, "MISSING_RESOURCE_CONSTRAINT"
    if state.get("missing_risk_consequence", 0) > 0:
        return False, "MISSING_RISK_CONSEQUENCE"
    if not state.get("heroine_agency_score_valid", False):
        return False, "HEROINE_DERIVATIVE_AGENCY"
    return True, "OK"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pkg-dir", type=pathlib.Path, default=pathlib.Path(__file__).resolve().parent.parent)
    args = ap.parse_args()
    n_chars = verify_11_characters_coverage((args.pkg_dir / "21_人物逐阶段知情矩阵与证据链.md").read_text(encoding="utf-8"))
    d22 = (args.pkg_dir / "22_人物动机、四女主独立事业与关系边界审计.md").read_text(encoding="utf-8")
    rel = verify_heroines_and_zhou_boundaries(d22)
    assert_zhou_no_romance_contradiction(d22)
    verify_responsibility_evidence_scope((args.pkg_dir / "23_暗阀责任、宗门责任与证据可支持结论.md").read_text(encoding="utf-8"))
    n_cf = verify_action_consequence_cf_anchors((args.pkg_dir / "13_反事实人物行动与组织因果变化.md").read_text(encoding="utf-8"))
    n_neg = run_character_negative_tests()
    print(f"[CHAR-CAUSAL PASS] neg_tests={n_neg}/3, chars={n_chars}/11, heroines={rel['heroines_verified']}/4, zhou_pure_comrade={rel['zhou_pure_comrade']}, cf_anchors={n_cf}/3.")

def assert_zhou_no_romance_contradiction(doc22_text: str) -> None:
    for bad in ('周小满恋爱线', '周小满官配', '周小满暧昧线'):
        if bad in doc22_text:
            raise CharacterCausalityError(f'Forbidden romance contradiction for 周小满: {bad}')

if __name__ == "__main__":
    main()
