# -*- coding: utf-8 -*-
"""V10.4.1 Second Independent Round Reviewer (zero imports from substantive_audit_evaluator).

Independently audits all 108 rounds for:
  - Duplicate round IDs or duplicate (summary, affected_symbol) signatures
  - Stage balance (6 stages A-F, >= 18 rounds each)
  - Forbidden maintenance/report disguises
  - Missing positive/negative behavioral test hooks
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import sys
from collections import Counter
from typing import List, Optional

SCHEMA_VERSION = "V10.4.1"
REQUIRED_STAGES = ("A", "B", "C", "D", "E", "F")
MAINTENANCE_BASENAMES = {
    "00_总执行报告、审计结论承接与版本继承.md",
    "26_递归全仓扫描结果与冲突处置清单.md",
    "27_108轮实质修订日志与逐轮Diff索引.md",
    "28_自动化测试、故障注入与独立复核报告.md",
    "29_风险登记、未决事项与作者终裁单.md",
    "30_最终验收、SHA256清单与上传批次说明.md",
}


class IndependentReviewError(RuntimeError):
    """Raised when independent audit detects counterfeit, duplicate, or split-disguised rounds."""


def review_all_rounds(index_path: pathlib.Path, min_rounds: int = 108, min_per_stage: int = 18) -> dict:
    data = json.loads(index_path.read_text(encoding="utf-8"))
    rounds = data.get("rounds", [])
    if len(rounds) < min_rounds:
        raise IndependentReviewError(f"Insufficient rounds: {len(rounds)} < {min_rounds}")

    seen_ids = set()
    seen_sigs = set()
    stage_counts: Counter = Counter()
    diff_hashes = set()

    for r in rounds:
        rid = str(r.get("round_id", ""))
        if not rid or rid in seen_ids:
            raise IndependentReviewError(f"Duplicate or missing round_id: {rid!r}")
        seen_ids.add(rid)

        st = str(r.get("stage", ""))
        stage_counts[st] += 1

        sym = str(r.get("affected_symbol", "")).strip()
        summ = str(r.get("summary", "")).strip()
        sig = hashlib.sha256(f"{st}|{sym}|{summ}".encode("utf-8")).hexdigest()
        if sig in seen_sigs:
            raise IndependentReviewError(f"{rid}: duplicate semantic signature ({sym} / {summ})")
        seen_sigs.add(sig)

        if not str(r.get("pos_test", "")).strip() or not str(r.get("neg_test", "")).strip():
            raise IndependentReviewError(f"{rid}: missing pos_test or neg_test")

        for f in r.get("files", []):
            rel = str(f.get("path", ""))
            if pathlib.PurePosixPath(rel).name in MAINTENANCE_BASENAMES:
                raise IndependentReviewError(f"{rid}: maintenance file disguised in round: {rel}")
            dsha = str(f.get("diff_sha256", ""))
            if dsha in diff_hashes:
                raise IndependentReviewError(f"{rid}: identical duplicate diff_sha256 reused on {rel}")
            diff_hashes.add(dsha)

    for st in REQUIRED_STAGES:
        if stage_counts[st] < min_per_stage:
            raise IndependentReviewError(f"Stage {st} has only {stage_counts[st]} rounds (< {min_per_stage})")

    return {
        "schema_version": SCHEMA_VERSION,
        "reviewed_rounds": len(rounds),
        "unique_signatures": len(seen_sigs),
        "unique_diffs": len(diff_hashes),
        "stage_counts": dict(sorted(stage_counts.items())),
        "independent_reviewer_zero_shared_imports": True,
    }


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Independent second reviewer for V10.4.1 108 rounds")
    ap.add_argument("--index", type=pathlib.Path, required=True)
    args = ap.parse_args(argv)
    res = review_all_rounds(args.index.resolve())
    print(f"[INDEP-REVIEW PASS] {res['reviewed_rounds']} rounds unique ({res['unique_diffs']} diffs, stages={res['stage_counts']}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
