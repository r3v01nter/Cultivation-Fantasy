#!/usr/bin/env python3
"""V10.4.6 Primary Round Tests: Live Isolated-Tempdir Before/After Replay for ALL 324 Rounds.
Closes F-002: reconstructs every round's before & after file from final disk + reverse-diff,
writes them into an isolated TemporaryDirectory, and executes real before->FAIL / after->PASS /
missing-key->FailClosed checks.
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

from v1046_common import VERSION, FailClosedError, parse_md_tables, sha256_bytes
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

    replayed_py = 0
    replayed_md = 0
    failures = []

    with tempfile.TemporaryDirectory(prefix="v1046_replay_") as tmpdir:
        tmp = Path(tmpdir)
        for rel_file, rounds in sorted(by_file.items()):
            # Reconstruct exact (before_text, after_text) for every round of this file
            running_text = (PKG_ROOT / rel_file).read_text(encoding="utf-8")
            pairs = []
            for idx in range(len(rounds) - 1, -1, -1):
                r = rounds[idx]
                after_text = running_text
                before_text = reverse_apply_unified_diff(after_text, diffs_by_round[r["round_id"]])
                assert sha256_bytes(before_text.encode("utf-8")) == r["before_sha256"], f"{r['round_id']} before sha"
                assert sha256_bytes(after_text.encode("utf-8")) == r["after_sha256"], f"{r['round_id']} after sha"
                pairs.append((r, before_text, after_text))
                running_text = before_text
            pairs.reverse()

            # Build cumulative good_state across rounds for this file
            cum_good = {}
            for r, before_text, after_text in pairs:
                rid = r["round_id"]
                if r["kind"] == "py_prod":
                    cum_good.update(r["good_delta"])
                    bad_state = dict(cum_good)
                    bad_state.update(r["bad_delta"])

                    bf = tmp / f"{rid}_before.py"
                    af = tmp / f"{rid}_after.py"
                    bf.write_text(before_text, encoding="utf-8")
                    af.write_text(after_text, encoding="utf-8")

                    fn_name = r["target_symbol"]
                    rule_code = r["rule_code"]

                    # BEFORE check: must NOT return (False, rule_code)
                    mod_b = load_isolated_py(bf, f"b_{rid}")
                    fn_b = getattr(mod_b, fn_name)
                    ok_b, msg_b = fn_b(bad_state)
                    if ok_b is False and msg_b == rule_code:
                        failures.append(f"{rid}: BEFORE unexpectedly enforced {rule_code}")
                        continue

                    # AFTER check: good->(True,'OK'), bad->(False, rule_code), empty->FailClosedError
                    mod_a = load_isolated_py(af, f"a_{rid}")
                    fn_a = getattr(mod_a, fn_name)
                    ok_g, msg_g = fn_a(cum_good)
                    if not (ok_g is True and msg_g == "OK"):
                        failures.append(f"{rid}: AFTER good failed: {(ok_g, msg_g)}")
                        continue
                    ok_bad, msg_bad = fn_a(bad_state)
                    if not (ok_bad is False and msg_bad == rule_code):
                        failures.append(f"{rid}: AFTER bad failed: {(ok_bad, msg_bad)}")
                        continue
                    try:
                        fn_a({})
                        failures.append(f"{rid}: AFTER failed-open on empty dict")
                        continue
                    except (FailClosedError, KeyError, ValueError, TypeError):
                        pass
                    replayed_py += 1
                else:
                    # Markdown structured contract replay in isolated tempdir
                    rec_id = r["rule_code"]
                    val_str = r["expected_val"]
                    bf = tmp / f"{rid}_before.md"
                    af = tmp / f"{rid}_after.md"
                    bf.write_text(before_text, encoding="utf-8")
                    af.write_text(after_text, encoding="utf-8")

                    b_tables = parse_md_tables(bf.read_text(encoding="utf-8"))
                    b_match = [row for t in b_tables for row in t["rows"] if row.get("契约ID") == rec_id]
                    if len(b_match) != 0:
                        failures.append(f"{rid}: MD BEFORE already had {rec_id}")
                        continue
                    a_tables = parse_md_tables(af.read_text(encoding="utf-8"))
                    a_match = [
                        row for t in a_tables for row in t["rows"]
                        if row.get("契约ID") == rec_id and row.get("权威值或约束") == val_str
                    ]
                    if len(a_match) != 1:
                        failures.append(f"{rid}: MD AFTER missing {rec_id}")
                        continue
                    replayed_md += 1

    total = replayed_py + replayed_md
    passed = (len(failures) == 0 and total == 324)
    print(json.dumps({
        "version": VERSION,
        "replayed_py_rounds": replayed_py,
        "replayed_md_rounds": replayed_md,
        "total_replayed": total,
        "failures": failures[:20],
        "overall_pass": passed,
    }, ensure_ascii=False, indent=2))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
