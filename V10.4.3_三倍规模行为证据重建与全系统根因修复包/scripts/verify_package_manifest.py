# -*- coding: utf-8 -*-
"""V10.4.3 Single Authoritative Package Acceptance Entrypoint.

Closes GPT #26 F-26-01..06:
  - Always writes persistent machine summary `scripts/verification_summary_v1043.json` by default.
  - Enforces `--repo-root`, `--prefix`, `--ref`, and `--require-git-tree` on `git_tree_parity.py`.
  - Supports `--expected-head` immutable commit identity assertion and verifies `HEAD:<prefix>`.
  - Runs all 13 mandatory sub-verifiers (including 324 real behavioral rounds & independent reviewer).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys
from typing import List, Optional

PKG_DIR = pathlib.Path(__file__).resolve().parent.parent
SCHEMA_VERSION = "V10.4.3"
ACTIVE_PKG_NAME = "V10.4.3_三倍规模行为证据重建与全系统根因修复包"
EXPECTED_MIN_ROUNDS = 324
SUMMARY_PATH = PKG_DIR / "scripts/verification_summary_v1043.json"


class AcceptanceError(RuntimeError):
    """Raised when any mandatory V10.4.3 acceptance check fails, skips, or violates Git Tree binding."""


def sha256_file(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_manifest_30_hashes() -> dict:
    mfile = PKG_DIR / "30_最终验收、SHA256清单与上传批次说明.md"
    txt = mfile.read_text(encoding="utf-8")
    entries = re.findall(r"`([^`]+)`\s*\|\s*(\d+)\s*\|\s*`([0-9a-f]{64})`", txt)
    if len(entries) < 58:
        raise AcceptanceError(f"Expected >= 58 hashed entries in 30_*.md, got {len(entries)}")
    for rel, size_s, expected_sha in entries:
        fp = PKG_DIR / rel
        if not fp.exists():
            raise AcceptanceError(f"Missing manifest file: {rel}")
        if fp.stat().st_size != int(size_s):
            raise AcceptanceError(f"Size mismatch for {rel}: {fp.stat().st_size} != {size_s}")
        actual_sha = sha256_file(fp)
        if actual_sha != expected_sha:
            raise AcceptanceError(f"SHA-256 mismatch for {rel}: {actual_sha} != {expected_sha}")
    return {"hashed_files_verified": len(entries)}


def verify_live_git_object_db(repo_root: pathlib.Path, ref: str, prefix: str, expected_head: Optional[str]) -> dict:
    audit = json.loads((PKG_DIR / "scripts/remote_git_audit.json").read_text(encoding="utf-8"))
    if audit.get("schema_version") != SCHEMA_VERSION:
        raise AcceptanceError(f"remote_git_audit.json schema_version must be {SCHEMA_VERSION}")
    hp = subprocess.run(["git", "-C", str(repo_root), "rev-parse", "--verify", f"{ref}^{{commit}}"], capture_output=True, text=True)
    if hp.returncode != 0:
        raise AcceptanceError(f"Cannot resolve commit {ref}: {hp.stderr.strip()}")
    resolved_head = hp.stdout.strip()
    if expected_head and resolved_head != expected_head.strip():
        raise AcceptanceError(f"HEAD identity mismatch: {resolved_head} != {expected_head}")
    tp = subprocess.run(["git", "-C", str(repo_root), "rev-parse", "--verify", f"{resolved_head}:{prefix}"], capture_output=True, text=True)
    if tp.returncode != 0:
        raise AcceptanceError(f"Prefix {prefix!r} missing from commit {resolved_head}")
    roles = {}
    for c in audit.get("verified_real_commits", []):
        sha = c["sha"]
        role = c.get("role", "HISTORICAL_REFERENCE")
        t = subprocess.run(["git", "-C", str(repo_root), "cat-file", "-t", sha], capture_output=True, text=True)
        if t.returncode != 0 or t.stdout.strip() != "commit":
            raise AcceptanceError(f"Missing Git commit {role}: {sha}")
        anc = subprocess.run(["git", "-C", str(repo_root), "merge-base", "--is-ancestor", sha, resolved_head], capture_output=True, text=True)
        if anc.returncode != 0:
            raise AcceptanceError(f"Unreachable Git commit {role}: {sha}")
        roles[role] = sha
    return {
        "mode": "LIVE_GIT_OBJECT_DB",
        "resolved_head_commit": resolved_head,
        "resolved_prefix_tree": tp.stdout.strip(),
        "delivery_prefix": prefix,
        "expected_head_checked": bool(expected_head),
        "verified_commits": len(roles),
        "commit_roles": roles,
    }


def verify_author_decision_sheet() -> dict:
    p29 = PKG_DIR / "29_风险登记、未决事项与作者终裁单.md"
    txt = p29.read_text(encoding="utf-8")
    if SCHEMA_VERSION not in txt.splitlines()[0]:
        raise AcceptanceError("29_ header must declare V10.4.3")
    for stale in ("V10.4.0", "V10.4.1", "V10.4.2", "GPT第23号", "GPT第24号", "GPT第25号"):
        if stale in txt.splitlines()[0]:
            raise AcceptanceError(f"Stale version {stale} in 29_ header")
    blank = len(re.findall(r"^- \[ \]", txt, flags=re.M))
    checked = len(re.findall(r"^- \[[xX]\]", txt, flags=re.M))
    if blank != 25 or checked != 0:
        raise AcceptanceError(f"29_ checkbox guard failed: blank={blank}, checked={checked}")
    gates = json.loads((PKG_DIR / "scripts/decision_gates.json").read_text(encoding="utf-8"))
    if gates.get("schema_version") != SCHEMA_VERSION or gates.get("transition_policy", {}).get("ai_may_set_decided") is not False:
        raise AcceptanceError("decision_gates.json contract violation")
    return {"blank_boxes": blank, "checked_boxes": checked, "author_gates_open": len(gates["gates"])}


def run_sub_verifier(name: str, cmd: List[str], env: dict) -> dict:
    proc = subprocess.run(cmd, capture_output=True, text=True, cwd=str(PKG_DIR), env=env)
    out_tail = (proc.stdout.strip().splitlines() or [""])[-1] if proc.stdout.strip() else ""
    err_tail = (proc.stderr.strip().splitlines() or [""])[-1] if proc.stderr.strip() else ""
    if proc.returncode != 0:
        raise AcceptanceError(f"Sub-verifier {name} failed (rc={proc.returncode}): {err_tail or out_tail}")
    if not out_tail:
        raise AcceptanceError(f"Sub-verifier {name} returned empty stdout")
    if name == "git_tree_parity" and "git_tree_status=VALID_TREE" not in out_tail:
        raise AcceptanceError(f"git_tree_parity did not return VALID_TREE: {out_tail}")
    return {"name": name, "executed": True, "status": "PASS", "version": SCHEMA_VERSION, "output_tail": out_tail}


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="V10.4.3 single authoritative acceptance entrypoint")
    ap.add_argument("--repo-root", type=pathlib.Path, required=True)
    ap.add_argument("--prefix", type=str, default=ACTIVE_PKG_NAME)
    ap.add_argument("--ref", type=str, default="HEAD")
    ap.add_argument("--expected-head", type=str, default=None)
    ap.add_argument("--write-summary", type=pathlib.Path, default=SUMMARY_PATH)
    ap.add_argument("--no-write-summary", action="store_true")
    args = ap.parse_args(argv)

    repo_root = args.repo_root.resolve()
    if not (repo_root / ".git").exists():
        raise AcceptanceError(f"--repo-root is not a git repo: {repo_root}")

    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"

    manifest_res = verify_manifest_30_hashes()
    git_res = verify_live_git_object_db(repo_root, args.ref, args.prefix, args.expected_head)
    sheet_res = verify_author_decision_sheet()

    cmds = [
        ("substantive_audit_evaluator", [sys.executable, "scripts/substantive_audit_evaluator.py", "--index", "diffs/round_snapshots_index.json", "--min-rounds", str(EXPECTED_MIN_ROUNDS)]),
        ("independent_round_reviewer", [sys.executable, "scripts/independent_round_reviewer.py", "--index", "diffs/round_snapshots_index.json"]),
        ("git_tree_parity", [
            sys.executable, "scripts/git_tree_parity.py",
            "--pkg-dir", ".",
            "--manifest", "scripts/clean_clone_scan_manifest.json",
            "--repo-root", str(repo_root),
            "--prefix", args.prefix,
            "--ref", args.ref,
            "--require-git-tree",
        ]),
        ("d07_primary_sim", [sys.executable, "scripts/d07_primary_sim.py"]),
        ("cf_batch_runner", [sys.executable, "scripts/cf_batch_runner.py"]),
        ("d07_independent_verifier", [sys.executable, "scripts/d07_independent_verifier.py"]),
        ("path_c_doc_verifier", [sys.executable, "scripts/path_c_doc_verifier.py"]),
        ("gate_lifecycle_verifier", [sys.executable, "scripts/gate_lifecycle_verifier.py"]),
        ("hydrology_36h_verifier", [sys.executable, "scripts/hydrology_36h_verifier.py"]),
        ("character_causality_verifier", [sys.executable, "scripts/character_causality_verifier.py"]),
        ("narrative_structure_verifier", [sys.executable, "scripts/narrative_structure_verifier.py"]),
        ("calendar_age_audit", [sys.executable, "scripts/calendar_age_audit.py"]),
        ("repo_consistency_scanner", [sys.executable, "scripts/repo_consistency_scanner.py", "--repo-root", str(repo_root), "--run-all"]),
    ]
    sub_results = [run_sub_verifier(name, cmd, env) for name, cmd in cmds]

    summary = {
        "schema_version": SCHEMA_VERSION,
        "active_pkg_name": ACTIVE_PKG_NAME,
        "overall_status": "PASS",
        "git_tree_status": "VALID_TREE",
        "manifest_hashes": manifest_res,
        "live_git_db": git_res,
        "author_decision_sheet": sheet_res,
        "sub_verifiers": sub_results,
    }
    if not args.no_write_summary and args.write_summary:
        args.write_summary.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(
        f"[VERIFY PASS] {SCHEMA_VERSION} unified acceptance passed "
        f"(git_tree_status=VALID_TREE, head={git_res['resolved_head_commit'][:12]}, "
        f"sub_verifiers={len(sub_results)}, hashed={manifest_res['hashed_files_verified']}, "
        f"git_commits={git_res['verified_commits']}, blank_boxes={sheet_res['blank_boxes']})."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
