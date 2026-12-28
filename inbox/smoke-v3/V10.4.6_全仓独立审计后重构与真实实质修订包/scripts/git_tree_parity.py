#!/usr/bin/env python3
"""V10.4.6 Git Tree Parity & Historical Read-Only Verifier (Fail-Closed).
Closes F-017, F-021, F-024:
- Requires --repo-root and --expected-head (40-char hex).
- Reads live actual_head via `git rev-parse HEAD` and rejects mismatch.
- Verifies all manifest files exist on disk, match SHA-256 & git blob SHA-1, and <= 60 KB.
- Verifies V10.4.5 frozen baseline SHA-256 read-only integrity when present in repo.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

PKG_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = PKG_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from v1046_common import VERSION, sha256_bytes, git_blob_sha1


def main() -> int:
    ap = argparse.ArgumentParser(description="V10.4.6 Git tree parity verifier")
    ap.add_argument("--repo-root", required=True, help="Path to local Git repository root")
    ap.add_argument("--expected-head", required=True, help="Expected 40-char hex Git HEAD SHA")
    args = ap.parse_args()

    repo_root = Path(args.repo_root).resolve()
    expected_head = args.expected_head.strip()
    if len(expected_head) != 40 or any(c not in "0123456789abcdef" for c in expected_head):
        print(json.dumps({"overall_pass": False, "error": "INVALID_EXPECTED_HEAD_HEX40"}))
        return 1

    proc = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        print(json.dumps({"overall_pass": False, "error": f"GIT_REV_PARSE_FAILED:{proc.stderr.strip()}"}))
        return 1
    actual_head = proc.stdout.strip()
    if actual_head != expected_head:
        print(json.dumps({
            "overall_pass": False,
            "error": "HEAD_MISMATCH",
            "expected_head": expected_head,
            "actual_head": actual_head,
        }))
        return 1

    manifest_path = PKG_ROOT / "manifests" / "v1046_file_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    errors = []
    verified_files = 0
    max_bytes = 0
    for entry in manifest["files"]:
        rel = entry["path"]
        fp = PKG_ROOT / rel
        if not fp.is_file():
            errors.append(f"MISSING:{rel}")
            continue
        raw = fp.read_bytes()
        sz = len(raw)
        max_bytes = max(max_bytes, sz)
        if sz > 61440:
            errors.append(f"OVERSIZE:{rel}:{sz}")
        if sha256_bytes(raw) != entry["sha256"]:
            errors.append(f"SHA256_MISMATCH:{rel}")
        if git_blob_sha1(raw) != entry["git_blob_sha1"]:
            errors.append(f"BLOB_SHA1_MISMATCH:{rel}")
        verified_files += 1

    # Check V10.4.5 frozen read-only baseline if present under repo_root
    v1045_checked = 0
    v1045_errors = []
    v1045_base_file = PKG_ROOT / "evidence" / "v1045_frozen_baseline_sha256.json"
    v1045_dir = repo_root / "inbox" / "gemini" / "待交付" / "V10.4.5_真实实质修订与证据链重建包"
    if v1045_base_file.is_file() and v1045_dir.is_dir():
        base_map = json.loads(v1045_base_file.read_text(encoding="utf-8"))
        for item in base_map["files"]:
            rel, expected_sha = item["path"], item["sha256"]
            fp = v1045_dir / rel
            if not fp.is_file():
                v1045_errors.append(f"V1045_MISSING:{rel}")
            elif sha256_bytes(fp.read_bytes()) != expected_sha:
                v1045_errors.append(f"V1045_MODIFIED:{rel}")
            else:
                v1045_checked += 1

    overall_pass = (len(errors) == 0 and len(v1045_errors) == 0 and verified_files == len(manifest["files"]))
    out = {
        "version": VERSION,
        "expected_head": expected_head,
        "actual_head": actual_head,
        "verified_files": verified_files,
        "max_file_bytes": max_bytes,
        "v1045_frozen_files_verified": v1045_checked,
        "v1045_errors": v1045_errors[:10],
        "errors": errors[:20],
        "overall_pass": overall_pass,
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if overall_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
