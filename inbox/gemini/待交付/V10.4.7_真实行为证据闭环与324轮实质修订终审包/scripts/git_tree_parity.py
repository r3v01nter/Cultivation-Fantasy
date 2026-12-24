#!/usr/bin/env python3
"""V10.4.7 Remote GitHub HEAD, 100% Full-Coverage Manifest, & Historical Read-Only Verifier.
Closes F-032, F-033, F-037, F-041:
- Default (Strict Mode): Runs `git ls-remote origin refs/heads/main` and requires
  local HEAD == origin/main == --expected-head (fail-closed if origin missing or mismatch).
- Pre-Push Staging Mode (`--allow-prepush-local-only`): Explicitly records
  `remote_github_head_verified: false` so local staging SHA is NEVER misrepresented as GitHub HEAD.
- Verifies 100% of ALL ordinary files (no omitted evidence or batch files) + 2-layer root digest
  in `manifests/manifest_root_digest.json`, AND rejects any unlisted extra file on disk.
- Verifies 92/92 V10.4.5 and 99/99 V10.4.6 frozen read-only baselines when present in repo.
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

from v1047_common import VERSION, sha256_bytes, git_blob_sha1

SELF_MANIFEST_FILES = {
    "manifests/v1047_file_manifest.json",
    "manifests/v1047_git_tree_manifest.json",
    "manifests/manifest_root_digest.json",
}


def main() -> int:
    ap = argparse.ArgumentParser(description="V10.4.7 Remote Git Tree & 100% Manifest Parity Verifier")
    ap.add_argument("--repo-root", required=True)
    ap.add_argument("--expected-head", required=True)
    ap.add_argument("--allow-prepush-local-only", action="store_true",
                    help="Explicit pre-push local staging mode (marks remote_github_head_verified=false)")
    args = ap.parse_args()

    repo_root = Path(args.repo_root).resolve()
    expected_head = args.expected_head.strip()
    if len(expected_head) != 40 or any(c not in "0123456789abcdef" for c in expected_head):
        print(json.dumps({"overall_pass": False, "error": "INVALID_EXPECTED_HEAD_HEX40"}))
        return 1

    gp = subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(repo_root), capture_output=True, text=True)
    if gp.returncode != 0:
        print(json.dumps({"overall_pass": False, "error": f"GIT_REV_PARSE_FAILED:{gp.stderr.strip()}"}))
        return 1
    local_head = gp.stdout.strip()
    if local_head != expected_head:
        print(json.dumps({"overall_pass": False, "error": "LOCAL_HEAD_MISMATCH", "expected_head": expected_head, "local_head": local_head}))
        return 1

    # Remote GitHub origin/main binding check (F-032)
    remote_main_head = ""
    remote_verified = False
    if not args.allow_prepush_local_only:
        lsr = subprocess.run(["git", "ls-remote", "origin", "refs/heads/main"], cwd=str(repo_root), capture_output=True, text=True)
        if lsr.returncode != 0 or not lsr.stdout.strip():
            print(json.dumps({"overall_pass": False, "error": "REMOTE_ORIGIN_MAIN_UNAVAILABLE", "stderr": lsr.stderr.strip()}))
            return 1
        remote_main_head = lsr.stdout.strip().split()[0]
        if remote_main_head != expected_head or remote_main_head != local_head:
            print(json.dumps({
                "overall_pass": False,
                "error": "REMOTE_GITHUB_HEAD_MISMATCH",
                "expected_head": expected_head,
                "local_head": local_head,
                "remote_main_head": remote_main_head,
            }))
            return 1
        remote_verified = True

    errors = []
    manifest_path = PKG_ROOT / "manifests" / "v1047_file_manifest.json"
    tree_path = PKG_ROOT / "manifests" / "v1047_git_tree_manifest.json"
    root_digest_path = PKG_ROOT / "manifests" / "manifest_root_digest.json"

    if not (manifest_path.is_file() and tree_path.is_file() and root_digest_path.is_file()):
        print(json.dumps({"overall_pass": False, "error": "MISSING_MANIFEST_FILES"}))
        return 1

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    root_digest = json.loads(root_digest_path.read_text(encoding="utf-8"))

    # Verify 2-layer root digest of manifest & git_tree_manifest
    if sha256_bytes(manifest_path.read_bytes()) != root_digest.get("v1047_file_manifest_sha256"):
        errors.append("ROOT_DIGEST_FILE_MANIFEST_MISMATCH")
    if sha256_bytes(tree_path.read_bytes()) != root_digest.get("v1047_git_tree_manifest_sha256"):
        errors.append("ROOT_DIGEST_TREE_MANIFEST_MISMATCH")

    # Verify 100% of ALL ordinary files on disk match manifest (zero missing, zero extra!)
    disk_files = {
        p.relative_to(PKG_ROOT).as_posix()
        for p in PKG_ROOT.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"
    }
    ordinary_disk = disk_files - SELF_MANIFEST_FILES
    listed_paths = {entry["path"] for entry in manifest["files"]}

    missing_on_disk = sorted(listed_paths - ordinary_disk)
    extra_on_disk = sorted(ordinary_disk - listed_paths)
    for m in missing_on_disk:
        errors.append(f"MISSING_ON_DISK:{m}")
    for ex in extra_on_disk:
        errors.append(f"UNLISTED_EXTRA_FILE:{ex}")

    verified_ordinary = 0
    max_bytes = 0
    for entry in manifest["files"]:
        rel = entry["path"]
        fp = PKG_ROOT / rel
        if not fp.is_file():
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
        verified_ordinary += 1

    # Verify historical V10.4.5 (92 files) and V10.4.6 (99 files) frozen read-only baselines when present
    hist_verified = {}
    bf = PKG_ROOT / "evidence" / "historical_frozen_baselines.json"
    all_hist = json.loads(bf.read_text(encoding="utf-8")) if bf.is_file() else {}
    for ver, dirname in (
        ("V10.4.5", "V10.4.5_真实实质修订与证据链重建包"),
        ("V10.4.6", "V10.4.6_全仓独立审计后重构与真实实质修订包"),
    ):
        hd = repo_root / "inbox" / "gemini" / "待交付" / dirname
        if ver in all_hist and hd.is_dir():
            bdata = all_hist[ver]
            ok_n = 0
            for rel, exp_sha in bdata["files"].items():
                fp = hd / rel
                if not fp.is_file():
                    errors.append(f"{ver}_MISSING:{rel}")
                elif sha256_bytes(fp.read_bytes()) != exp_sha:
                    errors.append(f"{ver}_MODIFIED:{rel}")
                else:
                    ok_n += 1
            hist_verified[ver] = ok_n

    overall_pass = (len(errors) == 0 and verified_ordinary == len(manifest["files"]))
    print(json.dumps({
        "version": VERSION,
        "remote_github_head_verified": remote_verified,
        "expected_head": expected_head,
        "local_head": local_head,
        "remote_main_head": remote_main_head,
        "ordinary_files_verified": verified_ordinary,
        "self_manifest_files": len(SELF_MANIFEST_FILES),
        "total_package_files_accounted": verified_ordinary + len(SELF_MANIFEST_FILES),
        "max_file_bytes": max_bytes,
        "historical_frozen_verified": hist_verified,
        "errors": errors[:20],
        "overall_pass": overall_pass,
    }, ensure_ascii=False, indent=2))
    return 0 if overall_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
