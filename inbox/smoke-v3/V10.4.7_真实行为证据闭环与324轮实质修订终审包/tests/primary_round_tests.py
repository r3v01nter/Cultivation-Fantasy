#!/usr/bin/env python3
"""V10.4.7 Primary Round Tests: STRICT 4-CELL TRUTH TABLE + 4 NEGATIVE PROBES for ALL 324 Rounds.
Closes F-028:
  Cell 1: Before(good) == (True, 'OK')
  Cell 2: Before(bad)  == (True, 'OK')   (proves old code genuinely missed this defect!)
  Cell 3: After(good)  == (True, 'OK')
  Cell 4: After(bad)   == (False, exact_rule_code)
Plus missing-key, None, wrong-type, and NaN/Inf negative probes in isolated TemporaryDirectory.
"""
import importlib.util
import json
import sys
import tempfile
from pathlib import Path

PKG_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = PKG_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from v1047_common import VERSION, FailClosedError, sha256_bytes
from substantive_audit_evaluator import parse_diff_shards, reverse_apply_unified_diff


def load_isolated_py(path: Path, mod_name: str):
    spec = importlib.util.spec_from_file_location(mod_name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main() -> int:
    snap_files = sorted((PKG_ROOT / "diffs").glob("snapshots_stage_*.json"))
    all_snaps = []
    for sf in snap_files:
        all_snaps.extend(json.loads(sf.read_text(encoding="utf-8")))
    diffs_by_round = parse_diff_shards(PKG_ROOT / "diffs")

    by_file = {}
    for s in all_snaps:
        by_file.setdefault(s["target_file"], []).append(s)

    passed_4cell = 0
    neg_probes_passed = 0
    failures = []

    with tempfile.TemporaryDirectory(prefix="v1047_4cell_") as tmpdir:
        tmp = Path(tmpdir)
        for rel_file, rounds in sorted(by_file.items()):
            running_text = (PKG_ROOT / rel_file).read_text(encoding="utf-8")
            pairs = []
            for idx in range(len(rounds) - 1, -1, -1):
                r = rounds[idx]
                after_text = running_text
                before_text = reverse_apply_unified_diff(after_text, diffs_by_round[r["round_id"]])
                if sha256_bytes(before_text.encode("utf-8")) != r["before_sha256"]:
                    failures.append(f"{r['round_id']}: before_sha256 mismatch")
                    break
                if sha256_bytes(after_text.encode("utf-8")) != r["after_sha256"]:
                    failures.append(f"{r['round_id']}: after_sha256 mismatch")
                    break
                pairs.append((r, before_text, after_text))
                running_text = before_text
            pairs.reverse()

            cum_good = {}
            for r, before_text, after_text in pairs:
                rid = r["round_id"]
                cum_good.update(r["good_delta"])
                good_state = dict(cum_good)
                bad_state = dict(cum_good)
                bad_state.update(r["bad_delta"])

                bf = tmp / f"{rid}_before.py"
                af = tmp / f"{rid}_after.py"
                bf.write_text(before_text, encoding="utf-8")
                af.write_text(after_text, encoding="utf-8")

                fn_name = r["target_symbol"]
                rule_code = r["rule_code"]

                fn_b = getattr(load_isolated_py(bf, f"b_{rid}"), fn_name)
                fn_a = getattr(load_isolated_py(af, f"a_{rid}"), fn_name)

                # STRICT 4-CELL CHECK
                c1 = fn_b(good_state)
                c2 = fn_b(bad_state)
                c3 = fn_a(good_state)
                c4 = fn_a(bad_state)
                if c1 != (True, "OK") or c2 != (True, "OK") or c3 != (True, "OK") or c4 != (False, rule_code):
                    failures.append(f"{rid}: 4-cell failed: c1={c1} c2={c2} c3={c3} c4={c4} exp={rule_code}")
                    continue
                passed_4cell += 1

                # 4 EXTRA NEGATIVE PROBES
                target_key = r["trigger_key"]
                try:
                    fn_a({})
                    failures.append(f"{rid}: missing key not fail-closed")
                    continue
                except FailClosedError:
                    pass
                ns = dict(good_state)
                ns[target_key] = None
                try:
                    fn_a(ns)
                    failures.append(f"{rid}: None not fail-closed")
                    continue
                except FailClosedError:
                    pass
                wt = dict(good_state)
                wt[target_key] = {"__wrong__": 1}
                try:
                    res_wt = fn_a(wt)
                    if res_wt[0] is True:
                        failures.append(f"{rid}: wrong type passed")
                        continue
                except (FailClosedError, TypeError, ValueError):
                    pass
                gv = good_state[target_key]
                if isinstance(gv, (int, float)) and not isinstance(gv, bool):
                    for bad_num in (float("nan"), float("inf")):
                        nn = dict(good_state)
                        nn[target_key] = bad_num
                        try:
                            fn_a(nn)
                            failures.append(f"{rid}: {bad_num} not fail-closed")
                            continue
                        except FailClosedError:
                            pass
                neg_probes_passed += 1

    overall = (len(failures) == 0 and passed_4cell == 324 and neg_probes_passed == 324)
    print(json.dumps({
        "version": VERSION,
        "strict_4cell_passed": passed_4cell,
        "extra_negative_probes_passed": neg_probes_passed,
        "failures": failures[:20],
        "overall_pass": overall,
    }, ensure_ascii=False, indent=2))
    return 0 if overall else 1


if __name__ == "__main__":
    raise SystemExit(main())
