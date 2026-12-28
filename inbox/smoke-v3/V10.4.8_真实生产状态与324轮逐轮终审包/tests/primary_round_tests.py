#!/usr/bin/env python3
"""V10.4.8 Primary 324-Round Strict 4-Cell + Tightened 4-Negative-Probe Test Suite (Closes V47-15)."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import pathlib
import sys
import tempfile

sys.dont_write_bytecode = True
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"

PKG_ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPTS_DIR = PKG_ROOT / "scripts"
DIFFS_DIR = PKG_ROOT / "diffs"
sys.path.insert(0, str(SCRIPTS_DIR))

from v1048_common import VERSION, FailClosedError  # noqa: E402


def parse_unified_diff_reverse(text: str, diff_text: str) -> str:
    """Apply a unified diff in reverse to reconstruct exact `before` text."""
    lines = text.splitlines(keepends=True)
    hunks = []
    dlines = diff_text.splitlines(keepends=True)
    i = 0
    while i < len(dlines):
        if dlines[i].startswith("@@"):
            hdr = dlines[i]
            # @@ -old_s,old_c +new_s,new_c @@
            parts = hdr.split("@@")[1].strip().split(" ")
            new_spec = parts[1][1:]
            new_s = int(new_spec.split(",")[0])
            i += 1
            body = []
            while i < len(dlines) and not dlines[i].startswith("@@") and not dlines[i].startswith("--- "):
                body.append(dlines[i])
                i += 1
            hunks.append((new_s, body))
        else:
            i += 1
    for new_s, body in reversed(hunks):
        idx = max(0, new_s - 1)
        new_chunk = [l[1:] for l in body if l.startswith((" ", "+"))]
        old_chunk = [l[1:] for l in body if l.startswith((" ", "-"))]
        if lines[idx:idx + len(new_chunk)] != new_chunk:
            raise ValueError(f"Reverse diff hunk mismatch at line {new_s}")
        lines[idx:idx + len(new_chunk)] = old_chunk
    return "".join(lines)


def load_fn(py_path: pathlib.Path, fn_name: str, mod_id: str):
    spec = importlib.util.spec_from_file_location(mod_id, py_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return getattr(mod, fn_name)


def load_all_diffs() -> dict[str, str]:
    dmf = json.loads((DIFFS_DIR / "diff_shards_manifest.json").read_text(encoding="utf-8"))
    by_rid = {}
    for sh in dmf["shards"]:
        raw = (PKG_ROOT / sh["file"]).read_text(encoding="utf-8")
        chunks = raw.split("# ROUND ")
        for ch in chunks[1:]:
            nl = ch.index("\n")
            rid = ch[:nl].strip().split()[0]
            by_rid[rid] = ch[nl + 1:]
    return by_rid


def main() -> int:
    smf = json.loads((DIFFS_DIR / "snapshots_manifest.json").read_text(encoding="utf-8"))
    snaps = []
    for sh in smf["shards"]:
        snaps.extend(json.loads((PKG_ROOT / sh["file"]).read_text(encoding="utf-8")))
    diffs = load_all_diffs()

    by_file: dict[str, list[dict]] = {}
    for s in snaps:
        by_file.setdefault(s["target_file"], []).append(s)

    passed_4cell = 0
    passed_neg = 0
    nan_executed = 0
    nan_na = 0
    failures = []

    with tempfile.TemporaryDirectory(prefix="v1048_primary_") as td:
        td_path = pathlib.Path(td)
        for rel, items in by_file.items():
            cur_text = (PKG_ROOT / rel).read_text(encoding="utf-8")
            # Walk backwards from final file to reconstruct exact (before, after) for each round
            pairs = []
            for s in reversed(items):
                rid = s["round_id"]
                before_text = parse_unified_diff_reverse(cur_text, diffs[rid])
                pairs.append((s, before_text, cur_text))
                cur_text = before_text

            acc_good = {}
            for s, before_text, after_text in reversed(pairs):
                rid = s["round_id"]
                fn_name = s["target_symbol"]
                rule_code = s["rule_code"]
                acc_good.update(s["good_delta"])
                good_state = dict(acc_good)
                bad_state = dict(good_state)
                bad_state.update(s["bad_delta"])
                tkey = s["trigger_key"]

                bf = td_path / f"{rid}_before.py"
                af = td_path / f"{rid}_after.py"
                bf.write_text(before_text, encoding="utf-8")
                af.write_text(after_text, encoding="utf-8")
                fn_b = load_fn(bf, fn_name, f"pb_{rid}")
                fn_a = load_fn(af, fn_name, f"pa_{rid}")

                # Strict 4-cell truth table
                c1 = fn_b(good_state)
                c2 = fn_b(bad_state)
                c3 = fn_a(good_state)
                c4 = fn_a(bad_state)
                if not (c1 == (True, "OK") and c2 == (True, "OK") and c3 == (True, "OK") and c4 == (False, rule_code)):
                    failures.append(f"{rid}:4CELL:{(c1, c2, c3, c4)}")
                    continue
                passed_4cell += 1

                # 4 Negative probes (V47-15: strict precision on wrong_type!)
                ok_neg = True
                # 1. Missing key -> FailClosedError ONLY
                ms = dict(good_state)
                del ms[tkey]
                try:
                    fn_a(ms)
                    ok_neg = False
                    failures.append(f"{rid}:MISS_NO_ERR")
                except FailClosedError:
                    pass

                # 2. None -> FailClosedError ONLY
                ns = dict(good_state)
                ns[tkey] = None
                try:
                    fn_a(ns)
                    ok_neg = False
                    failures.append(f"{rid}:NONE_NO_ERR")
                except FailClosedError:
                    pass

                # 3. Wrong type -> ONLY FailClosedError or (False, exact_rule_code)
                wt = dict(good_state)
                wt[tkey] = {"__wrong_type__": 1}
                try:
                    res_wt = fn_a(wt)
                    if not (res_wt[0] is False and res_wt[1] == rule_code):
                        ok_neg = False
                        failures.append(f"{rid}:WT_IMPRECISE:{res_wt}")
                except FailClosedError:
                    pass

                # 4. NaN/Inf on numeric fields ONLY; non-numeric explicitly marked N/A
                gv = good_state[tkey]
                if isinstance(gv, (int, float)) and not isinstance(gv, bool):
                    for bv in (float("nan"), float("inf")):
                        ninf = dict(good_state)
                        ninf[tkey] = bv
                        try:
                            fn_a(ninf)
                            ok_neg = False
                            failures.append(f"{rid}:NAN_NO_ERR")
                        except FailClosedError:
                            pass
                    nan_executed += 1
                else:
                    nan_na += 1

                if ok_neg:
                    passed_neg += 1

    overall = (passed_4cell == 324 and passed_neg == 324 and len(failures) == 0)
    print(json.dumps({
        "version": VERSION,
        "strict_4cell_passed": passed_4cell,
        "extra_negative_probes_passed": passed_neg,
        "nan_inf_numeric_executed": nan_executed,
        "nan_inf_non_numeric_na": nan_na,
        "failures": failures[:20],
        "overall_pass": overall,
    }, ensure_ascii=False, indent=2))
    return 0 if overall else 1


if __name__ == "__main__":
    raise SystemExit(main())
