#!/usr/bin/env python3
"""V10.4.9 Primary Substantive Audit Evaluator (Honest 324 Candidate Rules vs 17 Clusters)."""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from v1049_common import VERSION, sha256_bytes


def evaluate_package_rounds(pkg_dir: pathlib.Path) -> dict:
    errors: list[str] = []
    snaps: list[dict] = []
    for pair in ("AB", "CD", "EF", "GH", "IJ", "KL"):
        sp = pkg_dir / "diffs" / f"snapshots_stage_{pair}.json"
        if not sp.is_file():
            errors.append(f"MISSING_SNAPSHOT_SHARD:{pair}")
            continue
        snaps.extend(json.loads(sp.read_text(encoding="utf-8")))

    if len(snaps) != 324:
        errors.append(f"ROUND_COUNT_NE_324:{len(snaps)}")

    rids = [s.get("round_id") for s in snaps]
    rcs = [s.get("root_cause_id") for s in snaps]
    codes = [s.get("rule_code") for s in snaps]
    clusters = sorted({s.get("root_cause_cluster_id") for s in snaps if s.get("root_cause_cluster_id")})

    if len(set(rids)) != 324:
        errors.append("DUPLICATE_ROUND_ID")
    if len(set(rcs)) != 324:
        errors.append("DUPLICATE_ROOT_CAUSE_ID")
    if len(set(codes)) != 324:
        errors.append("DUPLICATE_RULE_CODE")

    # Verify diff shard hashes match diff_shards_manifest.json
    dsm = pkg_dir / "diffs" / "diff_shards_manifest.json"
    if not dsm.is_file():
        errors.append("MISSING_DIFF_SHARDS_MANIFEST")
    else:
        for sh in json.loads(dsm.read_text(encoding="utf-8")).get("shards", []):
            p = pkg_dir / sh["file"]
            if not p.is_file() or sha256_bytes(p.read_bytes()) != sh["sha256"]:
                errors.append(f"DIFF_SHARD_SHA_MISMATCH:{sh['file']}")

    # Check author gate sheet has 25 blank `- [ ]` and 0 checked `- [x]`
    gate_doc = pkg_dir / "13_风险登记与作者终裁单.md"
    if not gate_doc.is_file():
        errors.append("AUTHOR_GATE_DOC_MISSING")
    else:
        txt = gate_doc.read_text(encoding="utf-8")
        blanks = len(re.findall(r"^- \[ \]", txt, flags=re.M))
        checked = len(re.findall(r"^- \[[xX]\]", txt, flags=re.M))
        if blanks != 25 or checked != 0:
            errors.append(f"AUTHOR_GATE_TAMPERED:blank={blanks},checked={checked}")

    return {
        "schema_version": VERSION,
        "evidence_type": "REPLAY_FIXTURE_METADATA_AUDIT",
        "candidate_guard_rules": len(snaps),
        "deduplicated_root_cause_clusters": len(clusters),
        "clusters": clusters,
        "passed": (len(errors) == 0),
        "errors": errors,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="V10.4.9 Substantive Audit Evaluator")
    ap.add_argument("--pkg-dir", default=str(SCRIPT_DIR.parent))
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    res = evaluate_package_rounds(pathlib.Path(args.pkg_dir).resolve())
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"Substantive Evaluator: {'PASS' if res['passed'] else 'FAIL'} | rules={res['candidate_guard_rules']} | clusters={res['deduplicated_root_cause_clusters']}")
    return 0 if res["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
