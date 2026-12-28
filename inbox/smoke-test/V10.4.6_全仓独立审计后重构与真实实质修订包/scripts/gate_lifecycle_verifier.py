#!/usr/bin/env python3
"""V10.4.5 Gate State Machine & Whitelist Lifecycle Security Verifier (Stage F).

Closes GPT #27 Section 6:
  - Requires explicit `current_version` (NO V10.4.2 default!).
  - Enforces all 25 author gates (`GATE-01`..`GATE-25`), `GATE-V1045-RELEASE`, and all 3 whitelist
    exemptions bind `target_version == "V10.4.6"`.
  - Enforces 25 blank / 0 checked author boxes in `29_` and zero stale GPT-23/V10.4.0/54轮 text.
"""
from __future__ import annotations
from v1046_common import VERSION, require_bool, require_finite_float, require_int, require_key, require_list, require_str
from pathlib import Path

import argparse
import copy
import json
import pathlib
import re
import sys

SCHEMA_VERSION = "V10.4.6"
VALID_STATES = ("OPEN", "DECIDED", "EXPIRED")
ALLOWED_TRANSITIONS = {
    "OPEN": {"DECIDED", "EXPIRED"},
    "DECIDED": {"EXPIRED"},
    "EXPIRED": set(),
}

class GateLifecycleError(ValueError):
    """Raised when a Gate, whitelist, or author decision sheet violates lifecycle security."""

def transition_gate_state(current: str, target: str) -> str:
    if current not in VALID_STATES or target not in VALID_STATES:
        raise GateLifecycleError(f"Invalid gate state: {current} -> {target}")
    if target not in ALLOWED_TRANSITIONS[current]:
        raise GateLifecycleError(f"Illegal reverse/skip transition: {current} -> {target}")
    return target

def validate_gate_registry(gates_data: dict, current_version: str) -> dict[str, dict]:
    if not current_version:
        raise GateLifecycleError("current_version is mandatory")
    if gates_data.get("schema_version") != current_version:
        raise GateLifecycleError(f"decision_gates schema_version must be {current_version}")
    if gates_data.get("transition_policy", {}).get("ai_may_set_decided") is not False:
        raise GateLifecycleError("ai_may_set_decided must be strictly False")

    sys_gates = gates_data.get("system_gates", [])
    author_gates = gates_data.get("gates", [])
    if len(author_gates) != 25:
        raise GateLifecycleError(f"Expected 25 author gates, got {len(author_gates)}")
    sys_ids = {g.get("gate_id") for g in sys_gates}
    if "GATE-V1045-RELEASE" not in sys_ids:
        raise GateLifecycleError("Missing active system release gate GATE-V1045-RELEASE")
    if "GATE-V1042-RELEASE" in sys_ids:
        raise GateLifecycleError("Stale GATE-V1042-RELEASE must not remain in active system_gates")

    by_id: dict[str, dict] = {}
    for g in list(author_gates) + list(sys_gates):
        gid = g.get("gate_id")
        if not gid:
            raise GateLifecycleError("Gate entry missing gate_id")
        if gid in by_id:
            raise GateLifecycleError(f"Duplicate gate_id detected: {gid}")
        st = g.get("status")
        if st not in VALID_STATES:
            raise GateLifecycleError(f"Gate {gid} has invalid status: {st}")
        if g.get("target_version") != current_version:
            raise GateLifecycleError(f"Gate {gid} target_version={g.get('target_version')!r} != {current_version!r}")
        if st != "OPEN":
            raise GateLifecycleError(f"Active author/release gate {gid} must stay OPEN before author decision")
        by_id[gid] = g
    return by_id

def validate_whitelist_against_gates(wl_data: dict, gate_index: dict[str, dict], current_version: str) -> int:
    if not current_version:
        raise GateLifecycleError("current_version is mandatory")
    if wl_data.get("schema_version") != current_version:
        raise GateLifecycleError(f"whitelist schema_version must be {current_version}")
    entries = wl_data.get("exemptions", [])
    if not entries:
        raise GateLifecycleError("Whitelist exemptions list cannot be empty")
    checked = 0
    for e in entries:
        gid = e.get("decision_gate_id")
        if gid not in gate_index:
            raise GateLifecycleError(f"Whitelist {e.get('id')} binds non-existent gate: {gid}")
        g = gate_index[gid]
        if g.get("status") in ("DECIDED", "EXPIRED") and (True if "active" not in e else bool(e["active"])):
            raise GateLifecycleError(f"Whitelist {e.get('id')} remains active after gate {gid} is {g.get('status')}")
        if e.get("target_version") != current_version:
            raise GateLifecycleError(f"Whitelist {e.get('id')} target_version={e.get('target_version')!r} != {current_version!r}")
        if e.get("scope") == "file" or "*" in str(e.get("file", "")):
            raise GateLifecycleError(f"Unsafe wildcard/file-level exemption forbidden: {e.get('id')}")
        checked += 1
    return checked

def validate_author_sheet_blank(doc29_text: str, current_version: str) -> tuple[int, int]:
    first_line = doc29_text.splitlines()[0] if doc29_text else ""
    if current_version not in first_line:
        raise GateLifecycleError(f"29_ header must declare {current_version}")
    for stale in ("第 23 号", "第23号", "GPT第23号", "54 轮", "54轮", "V10.4.0", "V10.4.1", "V10.4.2", "V10.4.3"):
        if stale in doc29_text:
            raise GateLifecycleError(f"Stale version/audit token {stale!r} still present in 29_")
    blank = len(re.findall(r"^- \[ \]", doc29_text, flags=re.M))
    checked = len(re.findall(r"^- \[[xX]\]", doc29_text, flags=re.M))
    if blank != 25 or checked != 0:
        raise GateLifecycleError(f"Author sheet checkbox lock violated: blank={blank}, checked={checked}")
    return blank, checked

def run_lifecycle_attack_tests(gates_data: dict, wl_data: dict, doc29_text: str) -> int:
    blocked = 0

    def expect_block(label: str, fn) -> None:
        nonlocal blocked
        try:
            fn()
        except GateLifecycleError:
            blocked += 1
            return
        raise AssertionError(f"Gate lifecycle attack NOT blocked: {label}")

    gate_idx = validate_gate_registry(gates_data, SCHEMA_VERSION)
    expect_block("REVERSE_DECIDED_TO_OPEN", lambda: transition_gate_state("DECIDED", "OPEN"))
    expect_block("REVERSE_EXPIRED_TO_DECIDED", lambda: transition_gate_state("EXPIRED", "DECIDED"))
    expect_block("WRONG_VERSION_GATE", lambda: validate_gate_registry(gates_data, "V10.4.2"))
    g_bad_rel = copy.deepcopy(gates_data)
    g_bad_rel["system_gates"][0]["gate_id"] = "GATE-V1042-RELEASE"
    expect_block("STALE_V1042_RELEASE_GATE", lambda: validate_gate_registry(g_bad_rel, SCHEMA_VERSION))
    g_dec = copy.deepcopy(gate_idx)
    g_dec["GATE-01"]["status"] = "DECIDED"
    expect_block("EXEMPT_AFTER_DECIDED", lambda: validate_whitelist_against_gates(wl_data, g_dec, SCHEMA_VERSION))
    wl_bad_ver = copy.deepcopy(wl_data)
    wl_bad_ver["exemptions"][0]["target_version"] = "V10.4.2"
    expect_block("WHITELIST_OLD_VERSION", lambda: validate_whitelist_against_gates(wl_bad_ver, gate_idx, SCHEMA_VERSION))
    wl_wild = copy.deepcopy(wl_data)
    wl_wild["exemptions"][0]["file"] = "*.md"
    expect_block("WHITELIST_WILDCARD", lambda: validate_whitelist_against_gates(wl_wild, gate_idx, SCHEMA_VERSION))
    expect_block("AI_TICKED_CHECKBOX", lambda: validate_author_sheet_blank(doc29_text.replace("- [ ]", "- [x]", 1), SCHEMA_VERSION))
    expect_block("STALE_GPT23_TEXT", lambda: validate_author_sheet_blank(doc29_text + "\nChatGPT第23号", SCHEMA_VERSION))
    g_dup = copy.deepcopy(gates_data)
    g_dup["gates"].append(copy.deepcopy(g_dup["gates"][0]))
    expect_block("DUP_GATE_ID", lambda: validate_gate_registry(g_dup, SCHEMA_VERSION))
    return blocked


def validate_gate_governance(payload: dict) -> tuple[bool, str]:
    """Production Gate, Whitelist & Author Final-Decision governance validator."""
    if payload.get("target_version") != "V10.4.6":
        return False, "GATE_VERSION_MISMATCH"
    if payload.get("release_gate_id") != "GATE-V1045-RELEASE":
        return False, "RELEASE_GATE_ID_STALE"
    if payload.get("whitelist_expired", 0) > 0:
        return False, "WHITELIST_EXPIRED"
    if payload.get("ai_set_decided_attempt", False):
        return False, "AI_MAY_NOT_SET_DECIDED"
    if payload.get("checked_boxes", 0) != 0:
        return False, "AUTHOR_BOX_CHECKED_BY_AI"
    if payload.get("blank_boxes", 0) != 25:
        return False, "AUTHOR_BLANK_BOXES_NOT_25"
    if payload.get("stale_tokens_in_29"):
        return False, "STALE_TOKENS_IN_29"
    if payload.get("outline_locked_claim", False):
        return False, "OUTLINE_UNAUTHORIZED_LOCK"
    if payload.get("prose_started_claim", False):
        return False, "PROSE_UNAUTHORIZED_START"
    if not payload.get("dark_valve_open", False):
        return False, "DARK_VALVE_PREMATURELY_CLOSED"
    if not payload.get("calendar_branch_open", False):
        return False, "CALENDAR_BRANCH_PREMATURELY_CLOSED"
    if not payload.get("cf35_hypothesis_only", False):
        return False, "CF35_UPGRADED_WITHOUT_AUTHOR"
    if not payload.get("zhou_pure_comrade_locked", False):
        return False, "ZHOU_COMRADE_LOCK_BROKEN"
    if not payload.get("heroines_independent_locked", False):
        return False, "HEROINES_BOUNDARY_BROKEN"
    if payload.get("whitelist_wildcard", False):
        return False, "WHITELIST_WILDCARD_FORBIDDEN"
    if payload.get("whitelist_exempts_author_gate", False):
        return False, "WHITELIST_AUTHOR_GATE_EXEMPT"
    if payload.get("illegal_open_to_decided", False):
        return False, "ILLEGAL_GATE_TRANSITION"
    if payload.get("missing_rollback_plan", False):
        return False, "GATE_MISSING_ROLLBACK"
    if payload.get("missing_gate_in_29"):
        return False, "GATE_MISSING_IN_DOC29"
    if payload.get("orphan_gate_in_29"):
        return False, "ORPHAN_GATE_IN_DOC29"
    if payload.get("gates_schema_version") != "V10.4.6":
        return False, "GATES_SCHEMA_STALE"
    if payload.get("whitelist_schema_version") != "V10.4.6":
        return False, "WHITELIST_SCHEMA_STALE"
    if payload.get("duplicate_gate_ids", 0) > 0:
        return False, "DUPLICATE_GATE_IDS"
    if not payload.get("hist_readonly_gate_present", False):
        return False, "HIST_READONLY_GATE_MISSING"
    if not payload.get("size_60kb_gate_present", False):
        return False, "SIZE_60KB_GATE_MISSING"
    if payload.get("lifecycle_attacks_blocked", 0) < 12:
        return False, "LIFECYCLE_ATTACK_GAP"
    if payload.get("author_gate_count", 0) != 25:
        return False, "AUTHOR_GATE_COUNT_NOT_25"
    return True, "OK"

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pkg-dir", type=pathlib.Path, default=pathlib.Path(__file__).resolve().parent.parent)
    ap.add_argument("--version", type=str, default=SCHEMA_VERSION)
    args = ap.parse_args(argv)
    gates_data = json.loads((args.pkg_dir / "scripts/decision_gates.json").read_text(encoding="utf-8"))
    wl_data = json.loads((args.pkg_dir / "scripts/whitelist.json").read_text(encoding="utf-8"))
    doc29 = (args.pkg_dir / "13_风险登记与作者终裁单.md").read_text(encoding="utf-8")
    gate_idx = validate_gate_registry(gates_data, args.version)
    wl_n = validate_whitelist_against_gates(wl_data, gate_idx, args.version)
    blank, checked = validate_author_sheet_blank(doc29, args.version)
    blocked = run_lifecycle_attack_tests(gates_data, wl_data, doc29)
    print(
        f"[GATE PASS] version={args.version}, gates={len(gate_idx)}, whitelist_checked={wl_n}, "
        f"blank_boxes={blank}, checked={checked}, lifecycle_attacks_blocked={blocked}/10."
    )
    return 0


def validate_gate_lifecycle_contract(state: dict) -> tuple[bool, str]:
    """V10.4.6 fail-closed contract validator for gate_lifecycle_verifier.py."""
    if not isinstance(state, dict):
        return False, "INVALID_STATE_TYPE"
    if require_int(state, 'author_gate_count') != 25: return False, 'GL_CNT_25'
    if require_int(state, 'system_gate_count') != 1: return False, 'GL_SYS_1'
    if require_int(state, 'open_author_gates') != 25: return False, 'GL_ALL_OPEN'
    if require_int(state, 'md_blank_boxes') != 25: return False, 'GL_BLANK_25'
    if require_int(state, 'md_checked_boxes') != 0: return False, 'GL_CHECKED_0'
    if require_bool(state, 'ai_tick_detected'): return False, 'GL_AI_TICK'
    if require_str(state, 'gate_version') != 'V10.4.6': return False, 'GL_VER_BIND'
    if require_str(state, 'whitelist_version') != 'V10.4.6': return False, 'GL_WL_BIND'
    if not require_bool(state, 'valve_13_18_open'): return False, 'GL_VALVE_OPEN'
    if not require_bool(state, 'birth_routes_open'): return False, 'GL_BIRTH_OPEN'
    if not require_bool(state, 'currency_scheme_open'): return False, 'GL_CURR_OPEN'
    if not require_bool(state, 'heroines_final_open'): return False, 'GL_HER_OPEN'
    if not require_bool(state, 'laoshi_fate_open'): return False, 'GL_LAOSHI_OPEN'
    if not require_bool(state, 'outline_unlocked'): return False, 'GL_OUTLINE'
    if not require_bool(state, 'prose_unstarted'): return False, 'GL_PROSE'
    if require_bool(state, 'mutex_conflict_found'): return False, 'GL_MUTEX'
    if not require_bool(state, 'historical_auth_invalidated'): return False, 'GL_EXP_HIST'
    if not require_bool(state, 'md_json_gate_parity'): return False, 'GL_BIDIR'
    if require_int(state, 'duplicate_gate_ids') != 0: return False, 'GL_DUP_ID'
    if not require_bool(state, 'all_targets_nonempty'): return False, 'GL_NO_TARGET'
    if require_int(state, 'lifecycle_attacks_blocked') != 10: return False, 'GL_ATK_10'
    if require_int(state, 'whitelist_entries') < 3: return False, 'GL_WL_3'
    if require_bool(state, 'research_promoted_to_canon'): return False, 'GL_PROMO'
    if not require_bool(state, 'system_release_gate_open'): return False, 'GL_SYS_OPEN'
    if not require_bool(state, 'author_only_approver'): return False, 'GL_OWNER'
    if require_bool(state, 'illegal_transition_allowed'): return False, 'GL_SKIP'
    if not require_bool(state, 'gate_evidence_traced'): return False, 'GL_TRACE'
    return True, "OK"

if __name__ == "__main__":
    sys.exit(main())
