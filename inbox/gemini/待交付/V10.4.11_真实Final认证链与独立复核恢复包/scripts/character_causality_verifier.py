#!/usr/bin/env python3
"""V10.4.11 Three-Layer Character Causality & Semantic Review Verifier.
Strictly separates:
  Layer 1: Lexical pre-screen (EXPLICITLY NOT a sign-off criterion)
  Layer 2: Cross-version heroine career conflict detector (HEROINE-CONFLICT-01..05)
  Layer 3: Traceable manual semantic review ledger (file path, line anchor, excerpt, unreviewed boundary)
"""
import argparse
import json
import pathlib
import sys

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from v10411_common import VERSION

REQUIRED_L3_FIELDS = (
    "character",
    "reviewed_file",
    "line_anchor",
    "chapter_or_section_anchor",
    "reviewed_scope",
    "evidence_excerpt",
    "findings",
    "semantic_status",
    "unreviewed_boundary",
)


def run_character_causality_check(pkg_dir: pathlib.Path) -> dict:
    docs_dir = pkg_dir / "docs"
    doc22_list = list(docs_dir.glob("22_*"))
    errors = []

    # Layer 1: Lexical pre-screen (NOT sign-off)
    zhou_hits = []
    romance_flags = []
    for df in sorted(docs_dir.glob("*.md")):
        txt = df.read_text(encoding="utf-8")
        for idx, line in enumerate(txt.splitlines(), 1):
            if "周小满" in line:
                zhou_hits.append(f"{df.name}:L{idx}")
                for bad in ("官配", "恋爱线", "暧昧关系", "后宫"):
                    if bad in line and "不得" not in line and "禁止" not in line and "无" not in line:
                        romance_flags.append(f"{df.name}:L{idx}:{bad}")

    layer1 = {
        "is_signoff_evidence": False,
        "note": "Layer 1 lexical pre-screen ONLY; cannot certify semantic causality.",
        "zhou_xiaoman_mentions": len(zhou_hits),
        "romance_flag_hits": romance_flags,
        "pre_screen_clean": len(romance_flags) == 0 and len(zhou_hits) > 0,
    }

    # Layer 2: Cross-version heroine career conflict detector
    conflicts_found = []
    if doc22_list:
        d22_txt = doc22_list[0].read_text(encoding="utf-8")
        for cid in ("HEROINE-CONFLICT-01", "HEROINE-CONFLICT-02", "HEROINE-CONFLICT-03", "HEROINE-CONFLICT-04", "HEROINE-CONFLICT-05"):
            if cid in d22_txt:
                conflicts_found.append(cid)
    else:
        errors.append("DOC22_MISSING")

    layer2 = {
        "doc22_present": bool(doc22_list),
        "conflict_tags_detected": conflicts_found,
        "all_5_conflicts_tagged": len(conflicts_found) == 5,
        "canon_resolution_status": "AUTHOR_DECISION_REQUIRED",
    }
    if len(conflicts_found) != 5:
        errors.append(f"HEROINE_CONFLICT_TAGS_INCOMPLETE:{len(conflicts_found)}/5")

    # Layer 3: Traceable manual semantic review ledger
    ledger_path = pkg_dir / "evidence" / "character_semantic_review_v10411.json"
    if not ledger_path.is_file():
        errors.append("L3_SEMANTIC_LEDGER_MISSING")
        layer3 = {"present": False, "valid_schema": False, "entries_count": 0}
    else:
        l3 = json.loads(ledger_path.read_text(encoding="utf-8"))
        entries = l3.get("entries", [])
        missing_fields = []
        status_dist = {}
        for i, ent in enumerate(entries):
            for f in REQUIRED_L3_FIELDS:
                if not ent.get(f):
                    missing_fields.append(f"entry[{i}].{f}")
            st = ent.get("semantic_status", "UNKNOWN")
            status_dist[st] = status_dist.get(st, 0) + 1
        if missing_fields:
            errors.append(f"L3_MISSING_FIELDS:{missing_fields[:5]}")
        has_not_reviewed_boundary = status_dist.get("NOT_REVIEWED", 0) >= 1
        has_author_pending = status_dist.get("AUTHOR_DECISION_REQUIRED", 0) >= 4
        if not has_author_pending:
            errors.append("L3_HEROINE_AUTHOR_DECISION_MISSING")
        layer3 = {
            "present": True,
            "valid_schema": len(missing_fields) == 0,
            "entries_count": len(entries),
            "status_distribution": status_dist,
            "explicit_unreviewed_boundary_recorded": has_not_reviewed_boundary,
            "all_four_heroines_author_pending": has_author_pending,
            "claims_100pct_semantic_signoff": False,
        }

    ok = (
        layer1["pre_screen_clean"]
        and layer2["all_5_conflicts_tagged"]
        and layer3.get("valid_schema", False)
        and layer3.get("all_four_heroines_author_pending", False)
        and len(errors) == 0
    )
    return {
        "schema_version": VERSION,
        "layer1_lexical_prescreen": layer1,
        "layer2_cross_version_conflicts": layer2,
        "layer3_manual_semantic_ledger": layer3,
        "passed": ok,
        "errors": errors,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pkg-dir", default=str(SCRIPT_DIR.parent))
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    res = run_character_causality_check(pathlib.Path(args.pkg_dir).resolve())
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"Character Causality 3-Layer: PASS={res['passed']} | L2={len(res['layer2_cross_version_conflicts']['conflict_tags_detected'])}/5 | L3={res['layer3_manual_semantic_ledger'].get('entries_count', 0)}")
    return 0 if res["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
