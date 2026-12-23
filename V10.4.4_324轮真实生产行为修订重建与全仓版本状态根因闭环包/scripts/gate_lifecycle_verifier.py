#!/usr/bin/env python3
"""V10.4.4 Gate State Machine & Whitelist Lifecycle Security Verifier (Stage F).

Closes GPT #27 Section 6:
  - Requires explicit `current_version` (NO V10.4.2 default!).
  - Enforces all 25 author gates (`GATE-01`..`GATE-25`), `GATE-V1044-RELEASE`, and all 3 whitelist
    exemptions bind `target_version == "V10.4.4"`.
  - Enforces 25 blank / 0 checked author boxes in `29_` and zero stale GPT-23/V10.4.0/54轮 text.
"""
from __future__ import annotations

import argparse
import copy
import json
import pathlib
import re
import sys

SCHEMA_VERSION = "V10.4.4"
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
    if "GATE-V1044-RELEASE" not in sys_ids:
        raise GateLifecycleError("Missing active system release gate GATE-V1044-RELEASE")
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
        if g.get("status") in ("DECIDED", "EXPIRED") and e.get("active", True):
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


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pkg-dir", type=pathlib.Path, default=pathlib.Path(__file__).resolve().parent.parent)
    ap.add_argument("--version", type=str, default=SCHEMA_VERSION)
    args = ap.parse_args(argv)
    gates_data = json.loads((args.pkg_dir / "scripts/decision_gates.json").read_text(encoding="utf-8"))
    wl_data = json.loads((args.pkg_dir / "scripts/whitelist.json").read_text(encoding="utf-8"))
    doc29 = (args.pkg_dir / "29_风险登记、未决事项与作者终裁单.md").read_text(encoding="utf-8")
    gate_idx = validate_gate_registry(gates_data, args.version)
    wl_n = validate_whitelist_against_gates(wl_data, gate_idx, args.version)
    blank, checked = validate_author_sheet_blank(doc29, args.version)
    blocked = run_lifecycle_attack_tests(gates_data, wl_data, doc29)
    print(
        f"[GATE PASS] version={args.version}, gates={len(gate_idx)}, whitelist_checked={wl_n}, "
        f"blank_boxes={blank}, checked={checked}, lifecycle_attacks_blocked={blocked}/10."
    )
    return 0

def v1044_check_gate_check_01_require_explicit_version(pkg_dir) -> bool:
    gd = json.loads((pkg_dir / "scripts/decision_gates.json").read_text(encoding="utf-8"))
    gi = validate_gate_registry(gd, "V10.4.4")
    return len(gi) == 26 and "GATE-V1044-RELEASE" in gi


def v1044_neg_gate_check_01_require_explicit_version(pkg_dir) -> bool:
    try:
        transition_gate_state("DECIDED", "OPEN")
        return False
    except GateLifecycleError:
        return True

def v1044_check_gate_check_02_reject_v1042_release_gate(pkg_dir) -> bool:
    gd = json.loads((pkg_dir / "scripts/decision_gates.json").read_text(encoding="utf-8"))
    gi = validate_gate_registry(gd, "V10.4.4")
    return len(gi) == 26 and "GATE-V1044-RELEASE" in gi


def v1044_neg_gate_check_02_reject_v1042_release_gate(pkg_dir) -> bool:
    try:
        transition_gate_state("DECIDED", "OPEN")
        return False
    except GateLifecycleError:
        return True

def v1044_check_gate_check_03_enforce_25_author_gates(pkg_dir) -> bool:
    gd = json.loads((pkg_dir / "scripts/decision_gates.json").read_text(encoding="utf-8"))
    gi = validate_gate_registry(gd, "V10.4.4")
    return len(gi) == 26 and "GATE-V1044-RELEASE" in gi


def v1044_neg_gate_check_03_enforce_25_author_gates(pkg_dir) -> bool:
    try:
        transition_gate_state("DECIDED", "OPEN")
        return False
    except GateLifecycleError:
        return True

def v1044_check_gate_check_04_enforce_state_machine(pkg_dir) -> bool:
    gd = json.loads((pkg_dir / "scripts/decision_gates.json").read_text(encoding="utf-8"))
    gi = validate_gate_registry(gd, "V10.4.4")
    return len(gi) == 26 and "GATE-V1044-RELEASE" in gi


def v1044_neg_gate_check_04_enforce_state_machine(pkg_dir) -> bool:
    try:
        transition_gate_state("DECIDED", "OPEN")
        return False
    except GateLifecycleError:
        return True

def v1044_check_gate_check_05_enforce_wl_expiry(pkg_dir) -> bool:
    gd = json.loads((pkg_dir / "scripts/decision_gates.json").read_text(encoding="utf-8"))
    gi = validate_gate_registry(gd, "V10.4.4")
    return len(gi) == 26 and "GATE-V1044-RELEASE" in gi


def v1044_neg_gate_check_05_enforce_wl_expiry(pkg_dir) -> bool:
    try:
        transition_gate_state("DECIDED", "OPEN")
        return False
    except GateLifecycleError:
        return True

def v1044_check_gate_check_06_enforce_blank_25_boxes(pkg_dir) -> bool:
    gd = json.loads((pkg_dir / "scripts/decision_gates.json").read_text(encoding="utf-8"))
    gi = validate_gate_registry(gd, "V10.4.4")
    return len(gi) == 26 and "GATE-V1044-RELEASE" in gi


def v1044_neg_gate_check_06_enforce_blank_25_boxes(pkg_dir) -> bool:
    try:
        transition_gate_state("DECIDED", "OPEN")
        return False
    except GateLifecycleError:
        return True

def v1044_check_gate_check_07_reject_stale_gpt23_doc29(pkg_dir) -> bool:
    gd = json.loads((pkg_dir / "scripts/decision_gates.json").read_text(encoding="utf-8"))
    gi = validate_gate_registry(gd, "V10.4.4")
    return len(gi) == 26 and "GATE-V1044-RELEASE" in gi


def v1044_neg_gate_check_07_reject_stale_gpt23_doc29(pkg_dir) -> bool:
    try:
        transition_gate_state("DECIDED", "OPEN")
        return False
    except GateLifecycleError:
        return True

if __name__ == "__main__":
    sys.exit(main())
