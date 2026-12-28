#!/usr/bin/env python3
"""V10.4.8 Independent 324-Round Reviewer (Closes V47-04, V47-05, V47-06).

- Zero imports from primary evaluator or primary tests (stdlib only; explicitly declares shared runtime `scripts/v1048_common.py`).
- Independently verifies ALL 324 rounds:
    * Unique round_id (324), rule_code (324), root_cause_id (324), and 12x27 stage distribution.
    * BOTH before AND after double hashes (SHA-256 + Git blob SHA-1) + diff SHA-256 + curr.after == next.before chain.
    * Strict 4-cell behavioral replay + missing-field probe accepting ONLY FailClosedError (NO broad `except Exception`).
    * None, wrong-type (strict FailClosedError or exact rule_code), numeric NaN/Inf (non-numeric marked N/A).
    * Post-324 anti-cancellation sweep on final files + AST fail-open check.
    * Live cross-check against `scripts/wired_production_gate.py` real computed output.
"""
from __future__ import annotations

import ast
import collections
import hashlib
import importlib.util
import json
import os
import pathlib
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"

PKG_ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPTS_DIR = PKG_ROOT / "scripts"
DIFFS_DIR = PKG_ROOT / "diffs"
VERSION = "V10.4.8"
SHARED_RUNTIME_DEP = "scripts/v1048_common.py"


def _sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _blob_sha1(b: bytes) -> str:
    return hashlib.sha1(f"blob {len(b)}\0".encode("utf-8") + b).hexdigest()


def _reverse_patch(text: str, diff_text: str) -> str:
    lines = text.splitlines(keepends=True)
    dlines = diff_text.splitlines(keepends=True)
    hunks = []
    idx = 0
    while idx < len(dlines):
        if dlines[idx].startswith("@@"):
            new_spec = dlines[idx].split("@@")[1].strip().split(" ")[1][1:]
            new_s = int(new_spec.split(",")[0])
            idx += 1
            body = []
            while idx < len(dlines) and not dlines[idx].startswith("@@") and not dlines[idx].startswith("--- "):
                body.append(dlines[idx])
                idx += 1
            hunks.append((new_s, body))
        else:
            idx += 1
    for new_s, body in reversed(hunks):
        pos = max(0, new_s - 1)
        new_c = [l[1:] for l in body if l.startswith((" ", "+"))]
        old_c = [l[1:] for l in body if l.startswith((" ", "-"))]
        if lines[pos:pos + len(new_c)] != new_c:
            raise ValueError(f"Independent reverse patch mismatch at line {new_s}")
        lines[pos:pos + len(new_c)] = old_c
    return "".join(lines)


def _load_fn(py_path: pathlib.Path, fn_name: str, mod_id: str):
    if str(SCRIPTS_DIR) not in sys.path:
        sys.path.insert(0, str(SCRIPTS_DIR))
    spec = importlib.util.spec_from_file_location(mod_id, py_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return getattr(mod, fn_name), getattr(mod, "FailClosedError")


def _ast_audit_scripts() -> list[str]:
    errs = []
    for pyf in sorted(SCRIPTS_DIR.glob("*.py")):
        src = pyf.read_text(encoding="utf-8")
        tree = ast.parse(src)
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name.startswith("validate_"):
                for sub in ast.walk(node):
                    if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Attribute) and sub.func.attr == "get":
                        if len(sub.args) >= 2 and isinstance(sub.args[1], ast.Constant) and isinstance(sub.args[1].value, (bool, int)):
                            errs.append(f"{pyf.name}:FAIL_OPEN_GET_DEFAULT:{node.name}")
    return errs


def main() -> int:
    smf = json.loads((DIFFS_DIR / "snapshots_manifest.json").read_text(encoding="utf-8"))
    snaps = []
    for sh in smf["shards"]:
        snaps.extend(json.loads((PKG_ROOT / sh["file"]).read_text(encoding="utf-8")))

    dmf = json.loads((DIFFS_DIR / "diff_shards_manifest.json").read_text(encoding="utf-8"))
    diffs = {}
    for sh in dmf["shards"]:
        raw = (PKG_ROOT / sh["file"]).read_text(encoding="utf-8")
        for ch in raw.split("# ROUND ")[1:]:
            nl = ch.index("\n")
            rid = ch[:nl].strip().split()[0]
            diffs[rid] = ch[nl + 1:]

    errors = []
    ast_errors = _ast_audit_scripts()
    # 1. Independent uniqueness & 12x27 distribution check (V47-06)
    rids = {s["round_id"] for s in snaps}
    rcodes = {s["rule_code"] for s in snaps}
    rcids = {s["root_cause_id"] for s in snaps}
    stage_counts = collections.Counter(s["stage"] for s in snaps)
    if len(snaps) != 324 or len(rids) != 324 or len(rcodes) != 324 or len(rcids) != 324:
        errors.append(f"UNIQUENESS_FAIL:snaps={len(snaps)},rids={len(rids)},rcodes={len(rcodes)},rcids={len(rcids)}")
    if len(stage_counts) != 12 or any(v != 27 for v in stage_counts.values()):
        errors.append(f"STAGE_DIST_FAIL:{dict(stage_counts)}")

    by_file: dict[str, list[dict]] = {}
    for s in snaps:
        by_file.setdefault(s["target_file"], []).append(s)

    both_hashes_verified = 0
    chain_links_verified = 0
    four_cell_verified = 0
    neg_probes_verified = 0
    anti_cancel_verified = 0
    nan_executed = 0
    nan_na = 0

    with tempfile.TemporaryDirectory(prefix="v1048_indep_") as td:
        td_path = pathlib.Path(td)
        for rel, items in by_file.items():
            final_bytes = (PKG_ROOT / rel).read_bytes()
            cur_text = final_bytes.decode("utf-8")
            pairs = []
            for s in reversed(items):
                rid = s["round_id"]
                dtxt = diffs.get(rid)
                if dtxt is None:
                    errors.append(f"MISSING_DIFF:{rid}")
                    continue
                if _sha256((dtxt.rstrip("\n") + "\n").encode("utf-8")) != s["diff_sha256"]:
                    errors.append(f"DIFF_SHA_MISMATCH:{rid}")
                after_bytes = cur_text.encode("utf-8")
                try:
                    before_text = _reverse_patch(cur_text, dtxt)
                except Exception:
                    errors.append(f'REVERSE_DIFF_FAIL:{rid}')
                    break
                before_bytes = before_text.encode("utf-8")

                # V47-04: Verify BOTH before AND after double hashes (SHA-256 + Git blob SHA-1) on EVERY round!
                if (_sha256(before_bytes) != s["before_sha256"]
                        or _blob_sha1(before_bytes) != s["before_blob_sha1"]
                        or _sha256(after_bytes) != s["after_sha256"]
                        or _blob_sha1(after_bytes) != s["after_blob_sha1"]):
                    errors.append(f"DOUBLE_HASH_MISMATCH:{rid}")
                else:
                    both_hashes_verified += 1
                pairs.append((s, before_text, cur_text))
                cur_text = before_text

            # Verify explicit chain continuity curr.after == next.before
            for i in range(len(items) - 1):
                if (items[i]["after_sha256"] == items[i + 1]["before_sha256"]
                        and items[i]["after_blob_sha1"] == items[i + 1]["before_blob_sha1"]):
                    chain_links_verified += 1
                else:
                    errors.append(f"CHAIN_MISMATCH:{items[i]['round_id']}->{items[i+1]['round_id']}")

            if len(pairs) != len(items):
                continue
            # Load final file once for post-324 anti-cancellation
            final_fn, _ = _load_fn(PKG_ROOT / rel, items[0]["target_symbol"], f"ifinal_{pathlib.Path(rel).stem}")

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

                bf = td_path / f"{rid}_b.py"
                af = td_path / f"{rid}_a.py"
                bf.write_text(before_text, encoding="utf-8")
                af.write_text(after_text, encoding="utf-8")
                fn_b, _ = _load_fn(bf, fn_name, f"ib_{rid}")
                fn_a, fc_err = _load_fn(af, fn_name, f"ia_{rid}")

                if (fn_b(good_state) == (True, "OK")
                        and fn_b(bad_state) == (True, "OK")
                        and fn_a(good_state) == (True, "OK")
                        and fn_a(bad_state) == (False, rule_code)):
                    four_cell_verified += 1
                else:
                    errors.append(f"INDEP_4CELL_FAIL:{rid}")

                # Post-324 anti-cancellation
                full_good = {}
                for _it in items:
                    full_good.update(_it["good_delta"])
                final_bad = dict(full_good)
                final_bad.update(s["bad_delta"])
                if final_fn(final_bad) == (False, rule_code):
                    anti_cancel_verified += 1
                else:
                    errors.append(f"ANTI_CANCEL_FAIL:{rid}")

                # V47-05: Strict FailClosedError ONLY (ZERO broad `except Exception: pass`!)
                neg_ok = True
                ms = dict(good_state)
                del ms[tkey]
                try:
                    fn_a(ms)
                    neg_ok = False
                    errors.append(f"INDEP_MISS_OPEN:{rid}")
                except fc_err:
                    pass

                ns = dict(good_state)
                ns[tkey] = None
                try:
                    fn_a(ns)
                    neg_ok = False
                    errors.append(f"INDEP_NONE_OPEN:{rid}")
                except fc_err:
                    pass

                wt = dict(good_state)
                wt[tkey] = {"__wrong_type__": 1}
                try:
                    rw = fn_a(wt)
                    if not (rw[0] is False and rw[1] == rule_code):
                        neg_ok = False
                        errors.append(f"INDEP_WT_FAIL:{rid}:{rw}")
                except fc_err:
                    pass

                gv = good_state[tkey]
                if isinstance(gv, (int, float)) and not isinstance(gv, bool):
                    for bv in (float("nan"), float("inf")):
                        ninf = dict(good_state)
                        ninf[tkey] = bv
                        try:
                            fn_a(ninf)
                            neg_ok = False
                            errors.append(f"INDEP_NAN_OPEN:{rid}")
                        except fc_err:
                            pass
                    nan_executed += 1
                else:
                    nan_na += 1

                if neg_ok:
                    neg_probes_verified += 1

    # ast_errors computed at start of main()

    # V47-06: Cross-verify real production output from wired_production_gate.py
    p_wpg = subprocess.run([sys.executable, "-B", str(SCRIPTS_DIR / "wired_production_gate.py")], cwd=PKG_ROOT, capture_output=True, text=True)
    prod_wire_ok = False
    if p_wpg.returncode == 0:
        wdata = json.loads(p_wpg.stdout)
        prod_wire_ok = (
            wdata.get("status") == "PASS"
            and wdata.get("snapshot_good_delta_used") is False
            and wdata.get("validators_wired_from_real_outputs") == 15
        )
    if not prod_wire_ok:
        errors.append("INDEP_PROD_GATE_CROSSCHECK_FAIL")

    overall = (
        len(errors) == 0
        and len(ast_errors) == 0
        and both_hashes_verified == 324
        and four_cell_verified == 324
        and neg_probes_verified == 324
        and anti_cancel_verified == 324
        and prod_wire_ok
    )
    out = {
        "version": VERSION,
        "audit_identity": "package_internal_independent_recheck",
        "claims_external_signed": False,
        "shared_runtime_dependency": SHARED_RUNTIME_DEP,
        "shared_primary_evaluator_or_test_imports": False,
        "before_and_after_double_hash_verified": both_hashes_verified,
        "chain_links_verified": chain_links_verified,
        "strict_4cell_verified": four_cell_verified,
        "strict_fail_closed_neg_probes_verified": neg_probes_verified,
        "nan_inf_numeric_executed": nan_executed,
        "nan_inf_non_numeric_na": nan_na,
        "post_324_anti_cancellation_verified": anti_cancel_verified,
        "live_production_gate_crosschecked": prod_wire_ok,
        "errors": errors[:20],
        "ast_errors": ast_errors,
        "overall_pass": overall,
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if overall else 1


if __name__ == "__main__":
    raise SystemExit(main())
