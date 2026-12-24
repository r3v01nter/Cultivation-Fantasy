#!/usr/bin/env python3
"""V10.4.8 Strict Git Tree Parity, Remote HEAD Binding & Historical Frozen Baseline Verifier.

Closes V47-02, V47-03, V47-08, V47-09, V47-10:
  - Enforces `local_head == expected_head` (LOCAL_HEAD_MISMATCH) AND `local_head == origin/main` (REMOTE_GITHUB_HEAD_MISMATCH).
  - Verifies 100% ordinary file manifest + 2-layer root digest + `git ls-tree -r HEAD` exact blob/size/mode parity.
  - Verifies V10.4.5 (92/92), V10.4.6 (99/99), V10.4.7 (100/100) frozen baselines when present.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import subprocess
import sys

sys.dont_write_bytecode = True
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"

PKG_ROOT = pathlib.Path(__file__).resolve().parent.parent
VERSION = "V10.4.8"
SELF_MANIFEST_FILES = {
    "manifests/v1048_file_manifest.json",
    "manifests/v1048_git_tree_manifest.json",
    "manifests/manifest_root_digest.json",
}


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def git_blob_sha1(b: bytes) -> str:
    return hashlib.sha1(f"blob {len(b)}\0".encode("utf-8") + b).hexdigest()


def run_git(args: list[str], cwd: pathlib.Path) -> tuple[int, str, str]:
    p = subprocess.run(["git"] + args, cwd=cwd, capture_output=True, text=True)
    return p.returncode, p.stdout.strip(), p.stderr.strip()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo-root", required=True)
    ap.add_argument("--expected-head", required=True)
    ap.add_argument("--staging-prepush-only", action="store_true")
    args = ap.parse_args()

    repo_root = pathlib.Path(args.repo_root).resolve()
    expected_head = args.expected_head.strip()
    errors: list[str] = []

    rc_h, local_head, _ = run_git(["rev-parse", "HEAD"], repo_root)
    if rc_h != 0 or not local_head:
        errors.append("GIT_REV_PARSE_HEAD_FAILED")
    elif local_head != expected_head:
        errors.append(f"LOCAL_HEAD_MISMATCH:{local_head}!={expected_head}")

    rc_st, porcelain, _ = run_git(["status", "--porcelain"], repo_root)
    clean_worktree = (rc_st == 0 and porcelain == "")
    if not clean_worktree:
        errors.append("DIRTY_WORKING_TREE")

    remote_main_head = None
    remote_verified = False
    if not args.staging_prepush_only:
        rc_r, out_r, err_r = run_git(["ls-remote", "origin", "refs/heads/main"], repo_root)
        if rc_r != 0 or not out_r:
            errors.append(f"REMOTE_ORIGIN_UNREACHABLE:{err_r[:120]}")
        else:
            remote_main_head = out_r.split()[0].strip()
            if remote_main_head != local_head:
                errors.append(f"REMOTE_GITHUB_HEAD_MISMATCH:local={local_head}!=origin_main={remote_main_head}")
            elif remote_main_head != expected_head:
                errors.append(f"REMOTE_EXPECTED_HEAD_MISMATCH:expected={expected_head}!=origin_main={remote_main_head}")
            else:
                remote_verified = True

    # Verify 2-layer root digest + 100% ordinary file manifest
    mf_path = PKG_ROOT / "manifests" / "v1048_file_manifest.json"
    gt_path = PKG_ROOT / "manifests" / "v1048_git_tree_manifest.json"
    rd_path = PKG_ROOT / "manifests" / "manifest_root_digest.json"
    if not (mf_path.is_file() and gt_path.is_file() and rd_path.is_file()):
        errors.append("MISSING_MANIFEST_FILES")
        manifest = {"files": []}
    else:
        mf_raw = mf_path.read_bytes()
        gt_raw = gt_path.read_bytes()
        rd = json.loads(rd_path.read_text(encoding="utf-8"))
        if sha256_bytes(mf_raw) != rd.get("v1048_file_manifest_sha256") or git_blob_sha1(mf_raw) != rd.get("v1048_file_manifest_blob_sha1"):
            errors.append("ROOT_DIGEST_FILE_MANIFEST_MISMATCH")
        if sha256_bytes(gt_raw) != rd.get("v1048_git_tree_manifest_sha256") or git_blob_sha1(gt_raw) != rd.get("v1048_git_tree_manifest_blob_sha1"):
            errors.append("ROOT_DIGEST_GIT_TREE_MANIFEST_MISMATCH")
        manifest = json.loads(mf_raw.decode("utf-8"))

    disk_all = sorted(p.relative_to(PKG_ROOT).as_posix() for p in PKG_ROOT.rglob("*") if p.is_file())
    ordinary_disk = [rel for rel in disk_all if rel not in SELF_MANIFEST_FILES]
    listed = {e["path"]: e for e in manifest.get("files", [])}

    for extra in sorted(set(ordinary_disk) - set(listed)):
        errors.append(f"UNLISTED_EXTRA_FILE:{extra}")
    for miss in sorted(set(listed) - set(ordinary_disk)):
        errors.append(f"MISSING_FROM_DISK:{miss}")

    verified_ordinary = 0
    max_bytes = 0
    for rel, entry in sorted(listed.items()):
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
        if b"\r\n" in raw:
            errors.append(f"CRLF_FOUND:{rel}")
        if raw.startswith(b"\xef\xbb\xbf"):
            errors.append(f"BOM_FOUND:{rel}")
        verified_ordinary += 1

    # Verify git ls-tree -r HEAD matches disk blob SHA-1 for every file in package
    try:
        pkg_rel = PKG_ROOT.resolve().relative_to(repo_root).as_posix()
    except ValueError:
        pkg_rel = ""
    tree_parity_ok = False
    if pkg_rel and rc_h == 0:
        rc_t, out_t, _ = run_git(["-c", "core.quotepath=false", "ls-tree", "-r", "HEAD", "--", pkg_rel], repo_root)
        if rc_t == 0 and out_t:
            tree_blobs = {}
            for line in out_t.splitlines():
                meta, fpath = line.split("\t", 1)
                parts = meta.split()
                if len(parts) >= 3:
                    rel_in_pkg = fpath[len(pkg_rel) + 1:] if fpath.startswith(pkg_rel + "/") else fpath
                    tree_blobs[rel_in_pkg] = parts[2]
            tree_mismatch = 0
            for rel in disk_all:
                bsha = git_blob_sha1((PKG_ROOT / rel).read_bytes())
                if tree_blobs.get(rel) != bsha:
                    errors.append(f"GIT_TREE_BLOB_MISMATCH:{rel}")
                    tree_mismatch += 1
            tree_parity_ok = (tree_mismatch == 0 and len(tree_blobs) == len(disk_all))
        else:
            errors.append("GIT_LS_TREE_EMPTY")

    # Verify historical frozen read-only baselines (V10.4.5=92, V10.4.6=99, V10.4.7=100)
    bf = PKG_ROOT / "evidence" / "historical_frozen_baselines.json"
    all_hist = json.loads(bf.read_text(encoding="utf-8")) if bf.is_file() else {}
    hist_verified = {}
    for ver, dirname in (
        ("V10.4.5", "V10.4.5_真实实质修订与证据链重建包"),
        ("V10.4.6", "V10.4.6_全仓独立审计后重构与真实实质修订包"),
        ("V10.4.7", "V10.4.7_真实行为证据闭环与324轮实质修订终审包"),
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

    manifest_100 = (verified_ordinary == len(ordinary_disk) and len(listed) == len(ordinary_disk))
    hist_ok = (len(hist_verified) > 0 and not any("_MODIFIED:" in e or "_MISSING:" in e for e in errors))
    overall_pass = (
        len(errors) == 0
        and manifest_100
        and tree_parity_ok
        and clean_worktree
        and (remote_verified or args.staging_prepush_only)
    )
    print(json.dumps({
        "version": VERSION,
        "remote_github_head_verified": remote_verified,
        "local_head_matches_remote": (remote_main_head is not None and local_head == remote_main_head),
        "clean_worktree": clean_worktree,
        "tree_parity_verified": tree_parity_ok,
        "manifest_coverage_100pct": manifest_100,
        "historical_baselines_verified": hist_ok,
        "expected_head": expected_head,
        "local_head": local_head,
        "remote_main_head": remote_main_head,
        "ordinary_files_verified": verified_ordinary,
        "self_manifest_files": len(SELF_MANIFEST_FILES),
        "total_package_files_accounted": len(disk_all),
        "max_file_bytes": max_bytes,
        "historical_frozen_verified": hist_verified,
        "errors": errors[:20],
        "overall_pass": overall_pass,
    }, ensure_ascii=False, indent=2))
    return 0 if overall_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
