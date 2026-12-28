#!/usr/bin/env python3
"""V10.4.10 3-Layer Character Causality, Cross-Version Conflict & Semantic Boundary Verifier.

Explicitly separates:
  - Layer 1: Automated keyword pre-screen (PRE_SCREEN_ONLY_NOT_SEMANTIC_SIGN_OFF)
  - Layer 2: Cross-version heroine career conflict detection (flags unmarked divergence)
  - Layer 3: Manual semantic review ledger verification (evidence/character_semantic_review_v10410.json)
"""
from __future__ import annotations

import argparse
import ast
import json
import pathlib
import re
from typing import Any

from v10410_common import (
    VERSION,
    FailClosedError,
    require_bool,
    require_int,
    require_str,
)

CORE_11_CHARACTERS = [
    "沈梦天", "温见微", "周小满", "许知微", "苏泠", "曲红袖",
    "老石叔", "陆闻", "张平", "林岳", "顾衡",
]
FOUR_HEROINES = ["温见微", "许知微", "苏泠", "曲红袖"]


class CharacterCausalityError(ValueError):
    """Raised when character knowledge, boundary, or conflict-disclosure invariants are violated."""


def verify_11_characters_coverage(doc21_text: str) -> int:
    missing = [c for c in CORE_11_CHARACTERS if c not in doc21_text]
    if missing:
        raise CharacterCausalityError(f"21_ missing core characters: {missing}")
    return len(CORE_11_CHARACTERS)


def verify_heroines_and_zhou_boundaries(doc22_text: str) -> dict[str, Any]:
    for h in FOUR_HEROINES:
        if h not in doc22_text:
            raise CharacterCausalityError(f"22_ missing heroine career line: {h}")
    if "纯战友" not in doc22_text or "周小满" not in doc22_text:
        raise CharacterCausalityError("22_ missing 周小满 pure-comrade invariant")
    if "独立事业" not in doc22_text:
        raise CharacterCausalityError("22_ missing independent career boundary declaration")
    return {"heroines_verified": len(FOUR_HEROINES), "zhou_pure_comrade": True}


def assert_zhou_no_romance_contradiction(doc22_text: str) -> None:
    for bad in ("周小满恋爱线", "周小满官配", "周小满暧昧线"):
        if bad in doc22_text:
            raise CharacterCausalityError(f"Forbidden romance contradiction for 周小满: {bad}")


def detect_cross_version_heroine_conflicts(doc22_text: str) -> dict[str, Any]:
    """Layer 2: Detect cross-version heroine career conflicts inside doc 22 and verify disclosure."""
    # Check whether the 3 known incompatible historical layers coexist in doc22
    has_r42 = ("阵道测绘" in doc22_text and "底层医道" in doc22_text and "跨郡灵材商路" in doc22_text)
    has_v1040 = ("账册稽核" in doc22_text and "水文观测" in doc22_text)
    has_bound22 = all(f"BOUND-22-H{i}" in doc22_text for i in (1, 2, 3, 4))

    conflicts_found: list[str] = []
    if has_r42 and has_v1040:
        conflicts_found.extend([
            "HEROINE-CONFLICT-01",
            "HEROINE-CONFLICT-02",
            "HEROINE-CONFLICT-03",
            "HEROINE-CONFLICT-04",
        ])
    if has_bound22:
        conflicts_found.append("HEROINE-CONFLICT-05")

    disclosed_ids = [cid for cid in conflicts_found if cid in doc22_text]
    author_decision_marked = ("AUTHOR_DECISION_REQUIRED" in doc22_text)
    undisclosed_conflicts = [cid for cid in conflicts_found if cid not in disclosed_ids]
    if conflicts_found and not author_decision_marked:
        undisclosed_conflicts = list(conflicts_found)

    return {
        "layer2_conflicts_detected": len(conflicts_found),
        "layer2_conflict_ids": conflicts_found,
        "layer2_undisclosed_conflicts": len(undisclosed_conflicts),
        "layer2_author_decision_marked": author_decision_marked,
    }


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
    # Layer 2 negative test: unmarked conflict must report undisclosed > 0
    unmarked = detect_cross_version_heroine_conflicts("阵道测绘 底层医道 跨郡灵材商路 账册稽核 水文观测 BOUND-22-H1 BOUND-22-H2 BOUND-22-H3 BOUND-22-H4")
    if unmarked["layer2_undisclosed_conflicts"] == 5:
        passed += 1
    return passed


def validate_character_causality(state: dict[str, Any]) -> tuple[bool, str]:
    """V10.4.10 fail-closed 3-layer contract validator for character_causality_verifier.py."""
    if not isinstance(state, dict):
        raise FailClosedError("state must be dict")
    if require_int(state, "chars_verified") != 11:
        return False, "CH_11"
    if require_int(state, "heroines_verified") != 4:
        return False, "CH_H4"
    if not require_bool(state, "zhou_pure_comrade"):
        return False, "CH_ZHOU"
    if require_int(state, "zhou_romance_hints") != 0:
        return False, "CH_ZHOU_NR"
    if require_int(state, "cf_anchors_verified") != 3:
        return False, "CH_CF3"
    if require_int(state, "neg_tests_passed") < 4:
        return False, "CH_NEG4"
    if not require_bool(state, "zhou_fn_defined_before_main"):
        return False, "CH_DEF_ORD"
    if require_str(state, "layer1_scope_label") != "KEYWORD_PRESCREEN_ONLY_NOT_SEMANTIC_SIGN_OFF":
        return False, "CH_L1_OVERCLAIM"
    if require_int(state, "layer2_undisclosed_conflicts") != 0:
        return False, "CH_L2_UNDISCLOSED_CONFLICT"
    if not require_bool(state, "layer2_author_decision_marked"):
        return False, "CH_L2_NO_AUTHOR_MARKER"
    if not require_bool(state, "layer3_manual_review_ledger_present"):
        return False, "CH_L3_LEDGER_MISSING"
    if require_bool(state, "claims_100pct_automated_semantic_pass"):
        return False, "CH_L3_FALSE_100PCT_SEMANTIC"
    return True, "OK"


def emit_production_state(pkg_dir: pathlib.Path | None = None) -> dict[str, Any]:
    pkg = (pkg_dir or pathlib.Path(__file__).resolve().parent.parent).resolve()
    doc21 = (pkg / "docs" / "21_人物逐阶段知情矩阵与证据链.md").read_text(encoding="utf-8")
    doc22 = (pkg / "docs" / "22_人物动机、四女主独立事业与关系边界审计.md").read_text(encoding="utf-8")
    doc23 = (pkg / "docs" / "23_暗阀责任、宗门责任与证据可支持结论.md").read_text(encoding="utf-8")
    doc13 = (pkg / "docs" / "13_反事实人物行动与组织因果变化.md").read_text(encoding="utf-8")

    n_chars = verify_11_characters_coverage(doc21)
    rel = verify_heroines_and_zhou_boundaries(doc22)
    assert_zhou_no_romance_contradiction(doc22)
    verify_responsibility_evidence_scope(doc23)
    n_cf = verify_action_consequence_cf_anchors(doc13)
    l2 = detect_cross_version_heroine_conflicts(doc22)
    n_neg = run_character_negative_tests()

    tree = ast.parse(pathlib.Path(__file__).read_text(encoding="utf-8"))
    fn_lines = {n.name: n.lineno for n in tree.body if isinstance(n, ast.FunctionDef)}
    zhou_before_main = (
        "verify_heroines_and_zhou_boundaries" in fn_lines
        and "main" in fn_lines
        and fn_lines["verify_heroines_and_zhou_boundaries"] < fn_lines["main"]
    )

    l3_path = pkg / "evidence" / "character_semantic_review_v10410.json"
    l3_ok = False
    if l3_path.is_file():
        try:
            l3_data = json.loads(l3_path.read_text(encoding="utf-8"))
            l3_ok = (
                isinstance(l3_data, dict)
                and l3_data.get("automated_keyword_scan_is_semantic_signoff") is False
                and len(l3_data.get("sampled_semantic_reviews", [])) >= 4
            )
        except Exception:
            l3_ok = False

    return {
        "module": "scripts/character_causality_verifier.py",
        "chars_verified": n_chars,
        "heroines_verified": rel["heroines_verified"],
        "zhou_pure_comrade": rel["zhou_pure_comrade"],
        "zhou_romance_hints": 0,
        "cf_anchors_verified": n_cf,
        "neg_tests_passed": n_neg,
        "zhou_fn_defined_before_main": zhou_before_main,
        "layer1_scope_label": "KEYWORD_PRESCREEN_ONLY_NOT_SEMANTIC_SIGN_OFF",
        "layer2_conflicts_detected": l2["layer2_conflicts_detected"],
        "layer2_conflict_ids": l2["layer2_conflict_ids"],
        "layer2_undisclosed_conflicts": l2["layer2_undisclosed_conflicts"],
        "layer2_author_decision_marked": l2["layer2_author_decision_marked"],
        "layer3_manual_review_ledger_present": l3_ok,
        "claims_100pct_automated_semantic_pass": False,
        "semantic_review_boundary_noted": True,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pkg-dir", type=pathlib.Path, default=pathlib.Path(__file__).resolve().parent.parent)
    args = ap.parse_args()
    print(json.dumps(emit_production_state(args.pkg_dir), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
