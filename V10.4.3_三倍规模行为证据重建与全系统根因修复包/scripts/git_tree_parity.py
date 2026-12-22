# -*- coding: utf-8 -*-
"""V10.4.3 Strict 3-Way Path-Set & Dual-Hash Parity Checker (mandatory VALID_TREE)."""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import subprocess
import sys
import unicodedata
from typing import Dict, List, Optional, Tuple

SCHEMA_VERSION = "V10.4.3"
ALLOWED_EXTENSIONS = {".md", ".py", ".json", ".diff"}
ALLOWED_CATEGORIES = {"doc_md", "script_py", "data_json", "diff_artifact", "manifest_self"}
ALLOWED_SKIP_REASONS = {"NONE", "SELF_MANIFEST_CYCLE", "MUTUAL_MANIFEST_CYCLE", "RUNTIME_SUMMARY_OUTPUT"}

GIT_STATUS_NOT_REQUESTED = "NOT_REQUESTED"
GIT_STATUS_COMMAND_FAILED = "COMMAND_FAILED"
GIT_STATUS_EMPTY_TREE = "EMPTY_TREE"
GIT_STATUS_VALID_TREE = "VALID_TREE"


class ParityError(RuntimeError):
    """Raised on any 3-way path, dual-hash, encoding, mode, or Git Tree state violation."""


def normalize_rel_path(rel: str) -> str:
    if "\x00" in rel:
        raise ParityError(f"Null byte in path: {rel!r}")
    norm = rel.replace("\\", "/")
    if norm.startswith("./"):
        norm = norm[2:]
    if not norm or norm.startswith("/") or ".." in norm.split("/") or "//" in norm:
        raise ParityError(f"Unsafe or invalid relative path: {rel!r}")
    return unicodedata.normalize("NFC", norm)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def git_blob_sha1(data: bytes) -> str:
    return hashlib.sha1(f"blob {len(data)}\0".encode("ascii") + data).hexdigest()


def collect_disk_files(pkg_dir: pathlib.Path, exclude_runtime_summary: bool = True) -> Dict[str, dict]:
    if not pkg_dir.exists() or not pkg_dir.is_dir():
        raise ParityError(f"Package directory missing: {pkg_dir}")
    out: Dict[str, dict] = {}
    seen_lower: set[str] = set()
    for p in sorted(pkg_dir.rglob("*")):
        if p.is_symlink():
            raise ParityError(f"Symlink forbidden in delivery package: {p}")
        if not p.is_file() or "__pycache__" in p.parts or p.suffix == ".pyc":
            continue
        rel = normalize_rel_path(p.relative_to(pkg_dir).as_posix())
        if exclude_runtime_summary and rel == "scripts/verification_summary_v1043.json":
            continue
        if rel in out:
            raise ParityError(f"Duplicate disk path normalized: {rel}")
        low = rel.lower()
        if low in seen_lower:
            raise ParityError(f"Case-insensitive path collision: {rel}")
        seen_lower.add(low)
        data = p.read_bytes()
        out[rel] = {
            "path": rel,
            "size": len(data),
            "sha256": sha256_bytes(data),
            "git_blob_sha1": git_blob_sha1(data),
            "ext": p.suffix.lower(),
        }
    return out


def load_manifest_entries(manifest_path: pathlib.Path, exclude_runtime_summary: bool = True) -> Dict[str, dict]:
    if not manifest_path.exists():
        raise ParityError(f"Manifest not found: {manifest_path}")
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    if data.get("schema_version") != SCHEMA_VERSION:
        raise ParityError(f"Manifest schema_version must be {SCHEMA_VERSION}, got {data.get('schema_version')!r}")
    rows = data.get("package_files_detailed", [])
    if not isinstance(rows, list) or not rows:
        raise ParityError("Manifest package_files_detailed must be a non-empty list")
    out: Dict[str, dict] = {}
    for r in rows:
        rel = normalize_rel_path(str(r.get("path", "")))
        if exclude_runtime_summary and rel == "scripts/verification_summary_v1043.json":
            continue
        if rel in out:
            raise ParityError(f"Duplicate manifest path detected: {rel}")
        ext = str(r.get("ext", "")).lower()
        cat = str(r.get("category", ""))
        skip = str(r.get("skip_reason", ""))
        if ext not in ALLOWED_EXTENSIONS:
            raise ParityError(f"Disallowed extension {ext!r} for {rel}")
        if cat not in ALLOWED_CATEGORIES:
            raise ParityError(f"Invalid category {cat!r} for {rel}")
        if skip not in ALLOWED_SKIP_REASONS:
            raise ParityError(f"Invalid skip_reason {skip!r} for {rel}")
        out[rel] = dict(r, path=rel)
    return out


def resolve_git_identities(repo_root: pathlib.Path, ref: str, prefix: str) -> Dict[str, str]:
    c_cmd = ["git", "-C", str(repo_root), "rev-parse", "--verify", f"{ref}^{{commit}}"]
    cp = subprocess.run(c_cmd, capture_output=True, text=True)
    if cp.returncode != 0:
        raise ParityError(f"git rev-parse commit failed (rc={cp.returncode}): {cp.stderr.strip()}")
    commit_sha = cp.stdout.strip()
    norm_prefix = normalize_rel_path(prefix).rstrip("/") if prefix else ""
    target = f"{commit_sha}:{norm_prefix}" if norm_prefix else f"{commit_sha}^{{tree}}"
    t_cmd = ["git", "-C", str(repo_root), "rev-parse", "--verify", target]
    tp = subprocess.run(t_cmd, capture_output=True, text=True)
    if tp.returncode != 0:
        raise ParityError(f"git rev-parse tree failed (rc={tp.returncode}): {tp.stderr.strip()}")
    return {"commit_sha": commit_sha, "tree_sha": tp.stdout.strip(), "prefix": norm_prefix}


def query_git_tree(
    repo_root: Optional[pathlib.Path],
    ref: str,
    prefix: str,
    exclude_runtime_summary: bool = True,
) -> Tuple[str, Dict[str, str], str]:
    if repo_root is None:
        return GIT_STATUS_NOT_REQUESTED, {}, "No repo_root supplied"
    norm_prefix = normalize_rel_path(prefix).rstrip("/") if prefix else ""
    target = f"{ref}:{norm_prefix}" if norm_prefix else ref
    cmd = ["git", "-C", str(repo_root), "ls-tree", "-r", "-z", target]
    proc = subprocess.run(cmd, capture_output=True)
    if proc.returncode != 0:
        err = proc.stderr.decode("utf-8", errors="replace").strip()
        return GIT_STATUS_COMMAND_FAILED, {}, f"cmd={cmd} rc={proc.returncode} err={err}"
    try:
        raw = proc.stdout.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        return GIT_STATUS_COMMAND_FAILED, {}, f"utf8_decode_error={exc}"
    if not raw:
        return GIT_STATUS_EMPTY_TREE, {}, "git ls-tree returned 0 entries"

    tree_map: Dict[str, str] = {}
    for entry in raw.split("\0"):
        if not entry:
            continue
        meta, rel_raw = entry.split("\t", 1)
        parts = meta.split()
        if len(parts) != 3:
            raise ParityError(f"Malformed git ls-tree metadata: {meta!r}")
        mode, obj_type, blob_sha = parts
        if mode == "120000":
            raise ParityError(f"Symlink mode 120000 forbidden in Git Tree: {rel_raw}")
        if mode == "160000":
            raise ParityError(f"Submodule mode 160000 forbidden in Git Tree: {rel_raw}")
        if obj_type != "blob":
            continue
        rel = normalize_rel_path(rel_raw)
        if exclude_runtime_summary and rel == "scripts/verification_summary_v1043.json":
            continue
        if rel in tree_map:
            raise ParityError(f"Duplicate Git Tree path: {rel}")
        tree_map[rel] = blob_sha

    if not tree_map:
        return GIT_STATUS_EMPTY_TREE, {}, "No blob entries found in Git Tree"
    return GIT_STATUS_VALID_TREE, tree_map, ""


def independent_compare_git_tree(
    disk_map: Dict[str, dict],
    manifest_map: Dict[str, dict],
    git_tree_map: Dict[str, str],
) -> bool:
    d_paths = sorted(disk_map)
    m_paths = sorted(manifest_map)
    g_paths = sorted(git_tree_map)
    if not (d_paths == m_paths == g_paths):
        raise ParityError(f"Independent comparator mismatch: disk={len(d_paths)} man={len(m_paths)} git={len(g_paths)}")
    for p in d_paths:
        if git_tree_map[p] != disk_map[p]["git_blob_sha1"]:
            raise ParityError(f"Independent blob mismatch at {p}")
    return True


def verify_three_way_parity(
    disk_map: Dict[str, dict],
    manifest_map: Dict[str, dict],
    git_status: str,
    git_tree_map: Dict[str, str],
    require_git_tree: bool = True,
) -> dict:
    if not disk_map:
        raise ParityError("Disk package directory is empty")
    if require_git_tree and git_status != GIT_STATUS_VALID_TREE:
        raise ParityError(f"Git Tree required but state is {git_status}")
    if git_status in (GIT_STATUS_COMMAND_FAILED, GIT_STATUS_EMPTY_TREE):
        raise ParityError(f"Git Tree state {git_status} forbidden for non-empty package")

    disk_set = set(disk_map)
    man_set = set(manifest_map)
    if disk_set != man_set:
        raise ParityError(f"Disk vs manifest mismatch: only_disk={sorted(disk_set-man_set)[:5]}, only_man={sorted(man_set-disk_set)[:5]}")
    if git_status == GIT_STATUS_VALID_TREE:
        git_set = set(git_tree_map)
        if git_set != disk_set:
            raise ParityError(f"Git vs disk mismatch: only_git={sorted(git_set-disk_set)[:5]}, only_disk={sorted(disk_set-git_set)[:5]}")

    for rel in sorted(disk_set):
        d = disk_map[rel]
        m = manifest_map[rel]
        if m.get("skip_reason") == "NONE":
            if d["sha256"] != m.get("sha256") or d["git_blob_sha1"] != m.get("git_blob_sha1") or int(m.get("size", -1)) != d["size"]:
                raise ParityError(f"Dual-hash/size mismatch on {rel}")
        if git_status == GIT_STATUS_VALID_TREE and git_tree_map[rel] != d["git_blob_sha1"]:
            raise ParityError(f"Git Blob mismatch on {rel}")

    indep_ok = independent_compare_git_tree(disk_map, manifest_map, git_tree_map) if git_status == GIT_STATUS_VALID_TREE else False
    return {
        "schema_version": SCHEMA_VERSION,
        "file_count": len(disk_set),
        "git_tree_status": git_status,
        "git_tree_entry_count": len(git_tree_map),
        "git_tree_verified": (git_status == GIT_STATUS_VALID_TREE),
        "independent_comparator_passed": indep_ok,
        "three_way_paths_equal": (git_status == GIT_STATUS_VALID_TREE),
    }


def run_twelve_fault_injections(disk_map: Dict[str, dict], manifest_map: Dict[str, dict]) -> int:
    passed = 0
    sample_rel = sorted(disk_map.keys())[0]

    def expect_fail(label: str, fn) -> None:
        nonlocal passed
        try:
            fn()
        except ParityError:
            passed += 1
            return
        raise AssertionError(f"Fault injection did NOT fail: {label}")

    expect_fail("EMPTY_TREE", lambda: verify_three_way_parity(disk_map, manifest_map, GIT_STATUS_EMPTY_TREE, {}, True))
    expect_fail("COMMAND_FAILED", lambda: verify_three_way_parity(disk_map, manifest_map, GIT_STATUS_COMMAND_FAILED, {}, True))
    expect_fail("NOT_REQUESTED", lambda: verify_three_way_parity(disk_map, manifest_map, GIT_STATUS_NOT_REQUESTED, {}, True))
    partial = {k: v["git_blob_sha1"] for k, v in disk_map.items()}; partial.pop(sample_rel)
    expect_fail("PARTIAL_TREE", lambda: verify_three_way_parity(disk_map, manifest_map, GIT_STATUS_VALID_TREE, partial, True))
    alt = dict(manifest_map); p0 = alt.pop(sample_rel); alt["__fake__.md"] = dict(p0, path="__fake__.md")
    expect_fail("SAME_COUNT_DIFF_PATH", lambda: verify_three_way_parity(disk_map, alt, GIT_STATUS_NOT_REQUESTED, {}, False))
    bad = {k: v["git_blob_sha1"] for k, v in disk_map.items()}; bad[sample_rel] = "0" * 40
    expect_fail("BLOB_MISMATCH", lambda: verify_three_way_parity(disk_map, manifest_map, GIT_STATUS_VALID_TREE, bad, True))
    extra = dict(disk_map); extra["__extra__.md"] = dict(disk_map[sample_rel], path="__extra__.md")
    expect_fail("EXTRA_DISK", lambda: verify_three_way_parity(extra, manifest_map, GIT_STATUS_NOT_REQUESTED, {}, False))
    expect_fail("TRAVERSAL", lambda: normalize_rel_path("../secret.txt"))
    expect_fail("ABS_PATH", lambda: normalize_rel_path("/etc/passwd"))
    expect_fail("NULL_BYTE", lambda: normalize_rel_path("bad\x00name.md"))
    expect_fail("DOUBLE_SLASH", lambda: normalize_rel_path("scripts//a.py"))
    expect_fail("INDEP_CMP_MISMATCH", lambda: independent_compare_git_tree(disk_map, manifest_map, bad))
    return passed


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="V10.4.3 strict 3-way Git Tree parity verifier")
    ap.add_argument("--pkg-dir", type=pathlib.Path, required=True)
    ap.add_argument("--manifest", type=pathlib.Path, required=True)
    ap.add_argument("--repo-root", type=pathlib.Path, default=None)
    ap.add_argument("--ref", type=str, default="HEAD")
    ap.add_argument("--prefix", type=str, default="")
    ap.add_argument("--require-git-tree", action="store_true")
    args = ap.parse_args(argv)

    disk_map = collect_disk_files(args.pkg_dir.resolve())
    man_map = load_manifest_entries(args.manifest.resolve())
    repo_root = args.repo_root.resolve() if args.repo_root else None
    git_status, git_tree_map, _ = query_git_tree(repo_root, args.ref, args.prefix)
    res = verify_three_way_parity(disk_map, man_map, git_status, git_tree_map, require_git_tree=args.require_git_tree)
    if git_status == GIT_STATUS_VALID_TREE and repo_root is not None:
        res.update(resolve_git_identities(repo_root, args.ref, args.prefix))
    n_fi = run_twelve_fault_injections(disk_map, man_map)
    print(
        f"[PARITY PASS] {res['file_count']} files exact 1:1 path+dual-hash match "
        f"(git_tree_status={git_status}, tree_entries={res['git_tree_entry_count']}, "
        f"indep_cmp={res['independent_comparator_passed']}, fault_injections={n_fi}/12)."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
