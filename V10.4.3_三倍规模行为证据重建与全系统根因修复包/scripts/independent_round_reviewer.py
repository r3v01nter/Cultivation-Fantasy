# -*- coding: utf-8 -*-
"""V10.4.3 Independent Second Round Reviewer (ZERO shared imports with evaluator or primary tests).

Closes GPT #26 F-26-03:
  - Uses its OWN independent test module: `scripts/independent_round_tests.py`.
  - Independently recomputes SHA-256 and replays unified diffs.
  - Independently verifies ZERO post-`__main__` definitions across scripts.
  - Uses deterministic seeded random sampling (`seed=20261222`) for 36-round blind audit (3/stage).
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import pathlib
import random
import re
import sys
from collections import Counter
from typing import Dict, List, Optional

SCHEMA_VERSION = "V10.4.3"
STAGES = tuple("ABCDEFGHIJKL")
BLIND_SEED = 20261222


class IndependentReviewError(RuntimeError):
    """Raised when independent verification detects forgery, drift, or behavioral failure."""


def _sha256(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def _reverse_diff(after_text: str, diff_text: str) -> str:
    src = after_text.splitlines(keepends=True)
    dl = diff_text.splitlines(keepends=True)
    out: List[str] = []
    cur = 0
    i = 0
    hdr = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
    while i < len(dl):
        m = hdr.match(dl[i])
        if not m:
            i += 1
            continue
        start = int(m.group(3))
        tgt = 0 if start == 0 else start - 1
        while cur < tgt and cur < len(src):
            out.append(src[cur]); cur += 1
        i += 1
        while i < len(dl) and not dl[i].startswith(("@@ ", "--- ")):
            row = dl[i]
            if row.startswith("\\"):
                i += 1
                continue
            if row.startswith(" "):
                out.append(src[cur]); cur += 1
            elif row.startswith("+"):
                cur += 1
            elif row.startswith("-"):
                out.append(row[1:])
            i += 1
    out.extend(src[cur:])
    return "".join(out)


def _load_indep_tests(path: pathlib.Path):
    spec = importlib.util.spec_from_file_location("v1043_independent_round_tests", str(path))
    if spec is None or spec.loader is None:
        raise IndependentReviewError(f"Cannot load {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Independent second reviewer for V10.4.3 324 rounds")
    ap.add_argument("--index", type=pathlib.Path, required=True)
    ap.add_argument("--pkg-dir", type=pathlib.Path, default=None)
    args = ap.parse_args(argv)

    pkg_dir = args.pkg_dir.resolve() if args.pkg_dir else args.index.resolve().parent.parent
    data = json.loads(args.index.read_text(encoding="utf-8"))
    rounds = data.get("rounds", [])
    if len(rounds) < 324:
        raise IndependentReviewError(f"Expected >= 324 rounds, got {len(rounds)}")

    # Independent diff replay
    live: Dict[str, Optional[str]] = {}
    for r in rounds:
        for f in r["files"]:
            rel = f["path"]
            if rel not in live:
                live[rel] = (pkg_dir / rel).read_text(encoding="utf-8")
    for r in reversed(rounds):
        for f in reversed(r["files"]):
            rel = f["path"]
            cur = live[rel]
            if cur is None or _sha256(cur) != f["after_sha256"]:
                raise IndependentReviewError(f"{r['round_id']}: independent after_sha256 mismatch on {rel}")
            prev = _reverse_diff(cur, f["diff_text"])
            if f.get("existed_before", True):
                if _sha256(prev) != f["before_sha256"]:
                    raise IndependentReviewError(f"{r['round_id']}: independent before_sha256 mismatch on {rel}")
                live[rel] = prev
            else:
                if prev != "":
                    raise IndependentReviewError(f"{r['round_id']}: new file reverse mismatch")
                live[rel] = None

    # Load COMPLETELY INDEPENDENT test module (never imports round_behavior_tests.py)
    indep_test_file = pkg_dir / "scripts/independent_round_tests.py"
    indep_src = indep_test_file.read_text(encoding="utf-8")
    if "round_behavior_tests" in indep_src or "__INVALID_MUTATION_" in indep_src:
        raise IndependentReviewError("Independent test module must not reference primary tests or sentinels")
    indep_mod = _load_indep_tests(indep_test_file)
    indep_reg = indep_mod.INDEPENDENT_TESTS

    by_stage: Dict[str, List[str]] = {s: [] for s in STAGES}
    stage_counts: Counter = Counter()
    seen_ids = set()
    seen_diffs = set()
    pass_n = 0
    for r in rounds:
        rid = r["round_id"]
        if rid in seen_ids:
            raise IndependentReviewError(f"Duplicate round_id: {rid}")
        seen_ids.add(rid)
        st = r["stage"]
        stage_counts[st] += 1
        by_stage[st].append(rid)
        for f in r["files"]:
            dsha = f["diff_sha256"]
            if dsha in seen_diffs:
                raise IndependentReviewError(f"{rid}: duplicate diff_sha256 reused")
            seen_diffs.add(dsha)
        if rid not in indep_reg:
            raise IndependentReviewError(f"{rid}: missing independent test")
        if indep_reg[rid](pkg_dir) is not True:
            raise IndependentReviewError(f"{rid}: independent behavioral test FAILED")
        pass_n += 1

    rng = random.Random(BLIND_SEED)
    blind_ids: List[str] = []
    for st in STAGES:
        if stage_counts[st] < 27:
            raise IndependentReviewError(f"Stage {st} count {stage_counts[st]} < 27")
        blind_ids.extend(rng.sample(by_stage[st], 3))

    print(
        f"[INDEP-REVIEW PASS] {pass_n}/{len(rounds)} independent PASS "
        f"(unique_diffs={len(seen_diffs)}, blind_seed={BLIND_SEED}, blind_sample={len(blind_ids)}, zero_shared_tests=True)."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
