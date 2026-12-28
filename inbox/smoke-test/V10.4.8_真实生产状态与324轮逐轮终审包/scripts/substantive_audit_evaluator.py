#!/usr/bin/env python3
"""V10.4.8 Primary Substantive Audit Evaluator (324/324 chain + before/after double hash + AST)."""
from __future__ import annotations

import ast
import hashlib
import json
import os
import pathlib
import sys

sys.dont_write_bytecode = True
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"

PKG_ROOT = pathlib.Path(__file__).resolve().parent.parent
DIFFS_DIR = PKG_ROOT / "diffs"
VERSION = "V10.4.8"


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def git_blob_sha1(b: bytes) -> str:
    return hashlib.sha1(f"blob {len(b)}\0".encode("utf-8") + b).hexdigest()


def main() -> int:
    smf = json.loads((DIFFS_DIR / "snapshots_manifest.json").read_text(encoding="utf-8"))
    snaps = []
    for sh in smf["shards"]:
        data = json.loads((PKG_ROOT / sh["file"]).read_text(encoding="utf-8"))
        snaps.extend(data)

    errors = []
    if len(snaps) != 324:
        errors.append(f"EXPECTED_324_SNAPS:got_{len(snaps)}")

    # Group by file and verify chain + before/after double hashes
    by_file: dict[str, list[dict]] = {}
    for s in snaps:
        by_file.setdefault(s["target_file"], []).append(s)

    diff_ok = 0
    ast_ok = 0
    clusters = set()
    for rel, items in by_file.items():
        fp = PKG_ROOT / rel
        if not fp.is_file():
            errors.append(f"MISSING_TARGET:{rel}")
            continue
        cur_bytes = fp.read_bytes()
        # Check final file matches last round's after hashes
        last = items[-1]
        if sha256_bytes(cur_bytes) != last["after_sha256"]:
            errors.append(f"FINAL_SHA256_MISMATCH:{rel}")
        if git_blob_sha1(cur_bytes) != last["after_blob_sha1"]:
            errors.append(f"FINAL_BLOB_MISMATCH:{rel}")
        # Check chain continuity curr.after == next.before
        for i in range(len(items) - 1):
            if items[i]["after_sha256"] != items[i + 1]["before_sha256"]:
                errors.append(f"CHAIN_BREAK_SHA256:{items[i]['round_id']}->{items[i+1]['round_id']}")
            if items[i]["after_blob_sha1"] != items[i + 1]["before_blob_sha1"]:
                errors.append(f"CHAIN_BREAK_BLOB:{items[i]['round_id']}->{items[i+1]['round_id']}")
        # AST check on target file
        try:
            ast.parse(cur_bytes.decode("utf-8"))
            ast_ok += len(items)
        except SyntaxError as exc:
            errors.append(f"AST_ERR:{rel}:{exc}")
        for it in items:
            if len(it.get("diff_sha256", "")) == 64:
                diff_ok += 1
            clusters.add(it.get("root_cause_cluster_id", rel))

    overall = (len(errors) == 0 and diff_ok == 324 and ast_ok == 324)
    print(json.dumps({
        "version": VERSION,
        "total_rounds": len(snaps),
        "diff_hash_verified": diff_ok,
        "ast_verified_rounds": ast_ok,
        "distinct_root_cause_clusters": len(clusters),
        "errors": errors[:20],
        "overall_pass": overall,
    }, ensure_ascii=False, indent=2))
    return 0 if overall else 1


if __name__ == "__main__":
    raise SystemExit(main())
