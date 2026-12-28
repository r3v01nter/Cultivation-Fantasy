#!/usr/bin/env python3
"""V10.4.9 Primary 324-Rule Offline 4-Cell Replay Suite (REPLAY_FIXTURE).

Explicitly labeled REPLAY_FIXTURE: replays snapshot good_delta/bad_delta on
reconstructed before/after Python module versions in an isolated tempdir.
Does NOT claim to be live production telemetry.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import pathlib
import sys
import tempfile
from typing import Any

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from v1049_common import VERSION, FailClosedError, git_blob_sha1, sha256_bytes


def _load_mod(tmp_path: pathlib.Path, code: str, mod_name: str):
    tmp_path.write_text(code, encoding="utf-8")
    spec = importlib.util.spec_from_file_location(mod_name, str(tmp_path))
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _reverse_apply_single_guard(after_txt: str, diff_block: str) -> str:
    """Reverse-apply a unified diff hunk produced by Step 2."""
    added = [ln[1:] for ln in diff_block.splitlines() if ln.startswith("+") and not ln.startswith("+++")]
    removed = [ln[1:] for ln in diff_block.splitlines() if ln.startswith("-") and not ln.startswith("---")]
    if not added or removed:
        raise ValueError("Unexpected diff structure")
    lines = after_txt.splitlines()
    n = len(added)
    for i in range(len(lines) - n, -1, -1):
        if lines[i : i + n] == added:
            out_lines = lines[:i] + lines[i + n :]
            return "\n".join(out_lines) + "\n"
    raise ValueError(f"Could not reverse-locate added lines: {added[0][:60]}")


def _parse_diff_blocks(pkg_dir: pathlib.Path) -> dict[str, str]:
    import re
    blocks: dict[str, str] = {}
    for pair in ("AB", "CD", "EF", "GH", "IJ", "KL"):
        dp = pkg_dir / "diffs" / f"rounds_stage_{pair}.diff"
        cur_rid = None
        cur_lines: list[str] = []
        for ln in dp.read_text(encoding="utf-8").splitlines(keepends=True):
            m = re.match(r"^# ROUND (R\d{3})\b", ln)
            if m:
                if cur_rid is not None:
                    blocks[cur_rid] = "".join(cur_lines).rstrip("\n") + "\n"
                cur_rid = m.group(1)
                cur_lines = []
            elif cur_rid is not None:
                cur_lines.append(ln)
        if cur_rid is not None:
            blocks[cur_rid] = "".join(cur_lines).rstrip("\n") + "\n"
    return blocks


def run_primary_replay(pkg_dir: pathlib.Path) -> dict[str, Any]:
    snaps: list[dict[str, Any]] = []
    for pair in ("AB", "CD", "EF", "GH", "IJ", "KL"):
        snaps.extend(json.loads((pkg_dir / "diffs" / f"snapshots_stage_{pair}.json").read_text(encoding="utf-8")))
    diff_blocks = _parse_diff_blocks(pkg_dir)

    # Reconstruct before/after source for every round in reverse order per file
    by_file: dict[str, list[dict[str, Any]]] = {}
    for s in snaps:
        by_file.setdefault(s["target_file"], []).append(s)

    reconstructed: dict[str, tuple[str, str]] = {}
    for rf, flist in by_file.items():
        cur_txt = (pkg_dir / rf).read_text(encoding="utf-8")
        for s in reversed(flist):
            rid = s["round_id"]
            after_txt = cur_txt
            before_txt = _reverse_apply_single_guard(after_txt, diff_blocks[rid])
            if sha256_bytes(after_txt.encode("utf-8")) != s["after_sha256"]:
                raise AssertionError(f"{rid}: after_sha256 mismatch")
            if sha256_bytes(before_txt.encode("utf-8")) != s["before_sha256"]:
                raise AssertionError(f"{rid}: before_sha256 mismatch")
            reconstructed[rid] = (before_txt, after_txt)
            cur_txt = before_txt

    passed = 0
    failures: list[str] = []
    cum_good: dict[str, dict[str, Any]] = {}
    with tempfile.TemporaryDirectory(prefix="v1049_primary_replay_") as td:
        tmp = pathlib.Path(td)
        for idx, s in enumerate(snaps, 1):
            rid = s["round_id"]
            rf = s["target_file"]
            fn_name = s["target_symbol"]
            code = s["rule_code"]
            good_d = s["good_delta"]
            bad_d = s["bad_delta"]
            cum = cum_good.setdefault(rf, {})
            cum.update(good_d)
            g_st = dict(cum)
            b_st = dict(cum)
            b_st.update(bad_d)
            before_txt, after_txt = reconstructed[rid]
            mod_b = _load_mod(tmp / f"b_{idx}.py", before_txt, f"pb_{idx}")
            mod_a = _load_mod(tmp / f"a_{idx}.py", after_txt, f"pa_{idx}")
            fn_b = getattr(mod_b, fn_name)
            fn_a = getattr(mod_a, fn_name)
            c1 = fn_b(g_st)
            c2 = fn_b(b_st)
            c3 = fn_a(g_st)
            c4 = fn_a(b_st)
            if c1 == (True, "OK") and c2 == (True, "OK") and c3 == (True, "OK") and c4 == (False, code):
                passed += 1
            else:
                failures.append(f"{rid}:c1={c1},c2={c2},c3={c3},c4={c4}")

    return {
        "schema_version": VERSION,
        "evidence_type": "REPLAY_FIXTURE",
        "rounds_total": len(snaps),
        "rounds_passed": passed,
        "all_passed": (passed == 324 and not failures),
        "failures": failures[:10],
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="V10.4.9 Primary 324-Rule Offline 4-Cell Replay")
    ap.add_argument("--pkg-dir", default=str(pathlib.Path(__file__).resolve().parent.parent))
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    res = run_primary_replay(pathlib.Path(args.pkg_dir).resolve())
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"Primary 4-Cell Replay [REPLAY_FIXTURE]: {res['rounds_passed']}/{res['rounds_total']} PASS")
    return 0 if res["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
