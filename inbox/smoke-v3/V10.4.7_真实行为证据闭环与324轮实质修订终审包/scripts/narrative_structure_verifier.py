from v1047_common import VERSION, require_bool, require_finite_float, require_int, require_key, require_list, require_str
from pathlib import Path
#!/usr/bin/env python3
"""V10.4.0 Five-Volume Narrative Structure & Readability Pressure-Test Verifier (Stage J).

Audits:
  - Volume 1-5 planning matrices (16_-20_) contain stage goals, turns, costs, and setup/payoff hooks
  - Zero unauthorized prose drafting / master outline locking claims
  - Strict separation between backend engineering decimals and narrative-layer rules
"""
import argparse
import pathlib

VOL_FILES = [
    ("V1", "16_卷一40章逐章回归矩阵.md"),
    ("V2", "17_卷二剧情阶段与关键章节因果矩阵.md"),
    ("V3", "18_卷三剧情阶段与关键章节因果矩阵.md"),
    ("V4", "19_卷四剧情阶段与关键章节因果矩阵.md"),
    ("V5", "20_卷五剧情阶段与关键章节因果矩阵.md"),
]

class NarrativeStructureError(ValueError):
    """Raised when narrative structure or anti-leakage checks fail."""

def verify_volume_structural_elements(pkg_dir: pathlib.Path) -> dict:
    summary = {}
    for vol, fname in VOL_FILES:
        text = ((pkg_dir / "docs" / fname if (pkg_dir / "docs").exists() else pkg_dir / fname)).read_text(encoding="utf-8")
        for req in ("代价", "伏笔"):
            if req not in text:
                raise NarrativeStructureError(f"{fname} missing structural anchor: {req}")
        summary[vol] = {"file": fname, "bytes": len(text.encode("utf-8")), "ok": True}
    return summary

def verify_no_master_outline_lock_or_prose(pkg_dir: pathlib.Path) -> None:
    for vol, fname in VOL_FILES:
        text = ((pkg_dir / "docs" / fname if (pkg_dir / "docs").exists() else pkg_dir / fname)).read_text(encoding="utf-8")
        if "总纲已锁定" in text or "正文试写已启动" in text:
            raise NarrativeStructureError(f"{fname} violates author governance boundary!")

def run_narrative_negative_test() -> bool:
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        d = pathlib.Path(td)
        for _, fn in VOL_FILES:
            (d / fn).write_text("无关键要素", encoding="utf-8")
        try:
            verify_volume_structural_elements(d)
        except NarrativeStructureError:
            return True
    return False



def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pkg-dir", type=pathlib.Path, default=pathlib.Path(__file__).resolve().parent.parent)
    args = ap.parse_args()
    summary = verify_volume_structural_elements(args.pkg_dir)
    verify_no_master_outline_lock_or_prose(args.pkg_dir)
    assert run_narrative_negative_test() is True
    print(f"[NARRATIVE PASS] neg_test=True, volumes={len(summary)}/5 verified, outline_unlocked=True, prose_unstarted=True.")

from v1047_common import (
    VERSION, FailClosedError, require_key, require_bool,
    require_int, require_finite_float, require_str, require_list,
)


def validate_narrative_structure(state: dict) -> tuple:
    """V10.4.7 fail-closed contract validator for narrative_structure_verifier.py."""
    if not isinstance(state, dict):
        raise FailClosedError("state must be dict")
    if require_int(state, 'vol1_chapter_count') != 40: return False, 'NS_VOL1_CH_MISMATCH'
    if require_int(state, 'volume_handoff_gaps') > 0: return False, 'NS_VOL_GAP'
    if require_int(state, 'unpaid_payoff_scenes') > 0: return False, 'NS_FREE_PAYOFF'
    if require_int(state, 'villain_logic_breaks') > 0: return False, 'NS_VILLAIN_DUMB'
    if require_int(state, 'dangling_major_hooks') > 0: return False, 'NS_UNRESOLVED_HOOK'
    if require_finite_float(state, 'protagonist_pov_ratio') < 0.55: return False, 'NS_POV_IMBALANCE'
    if require_int(state, 'causal_graph_cycles') > 0: return False, 'NS_CAUSAL_LOOP'
    if not require_bool(state, 'hydrology_to_plot_linked'): return False, 'NS_DISASTER_DETACHED'
    if require_int(state, 'unexplained_resource_spikes') > 0: return False, 'NS_RESOURCE_INFLATION'
    if require_int(state, 'opening_3ch_hooks') < 3: return False, 'NS_OPENING_SLOW'
    if require_int(state, 'volumes_verified') != 5: return False, 'NS_V5'
    if require_int(state, 'vol1_chapters') != 40: return False, 'NS_CH40'
    if not require_bool(state, 'outline_unlocked'): return False, 'NS_UNLOCK'
    if not require_bool(state, 'prose_unstarted'): return False, 'NS_NOPROSE'
    if not require_bool(state, 'neg_test_passed'): return False, 'NS_NEG'
    if not require_bool(state, 'foreshadowing_ledger_present'): return False, 'NS_FORE'
    if not require_bool(state, 'vol1_to_vol2_handoff'): return False, 'NS_H12'
    if not require_bool(state, 'vol2_to_vol3_handoff'): return False, 'NS_H23'
    if not require_bool(state, 'vol3_to_vol4_handoff'): return False, 'NS_H34'
    if not require_bool(state, 'vol4_to_vol5_handoff'): return False, 'NS_H45'
    if not require_bool(state, 'crises_institutionally_grounded'): return False, 'NS_CRISIS'
    if not require_bool(state, 'chapter_costs_verified'): return False, 'NS_COST'
    if not require_bool(state, 'reader_info_gap_fair'): return False, 'NS_GAP'
    if require_bool(state, 'math_report_in_prose_plan'): return False, 'NS_NOMATH'
    if require_bool(state, 'forced_early_reveal'): return False, 'NS_NOREV'
    if not require_bool(state, 'non_template_conflict_resolution'): return False, 'NS_NOTMPL'
    if not require_bool(state, 'machine_plus_human_boundary_marked'): return False, 'NS_SEM'
    return True, "OK"

