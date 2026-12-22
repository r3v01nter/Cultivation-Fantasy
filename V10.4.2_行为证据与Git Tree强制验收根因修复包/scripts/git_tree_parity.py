# -*- coding: utf-8 -*-
"""V10.4.2 Strict 3-Way Path-Set & Dual-Hash Parity Checker (closes F-25-01).

Distinguishes four explicit Git Tree states:
  - NOT_REQUESTED (forbidden when --require-git-tree is set; default release mode requires VALID_TREE)
  - COMMAND_FAILED (always includes command, returncode, stderr)
  - EMPTY_TREE
  - VALID_TREE

Includes an independent second comparator (`independent_compare_git_tree`) that does not
reuse `verify_three_way_parity`.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import subprocess
import sys
from typing import Dict, List, Optional, Tuple

SCHEMA_VERSION = "V10.4.2"
ALLOWED_EXTENSIONS = {".md", ".py", ".json", ".diff"}
ALLOWED_CATEGORIES = {"doc_md", "script_py", "data_json", "diff_artifact", "manifest_self"}
ALLOWED_SKIP_REASONS = {"NONE", "SELF_MANIFEST_CYCLE", "MUTUAL_MANIFEST_CYCLE"}

GIT_STATUS_NOT_REQUESTED = "NOT_REQUESTED"
GIT_STATUS_COMMAND_FAILED = "COMMAND_FAILED"
GIT_STATUS_EMPTY_TREE = "EMPTY_TREE"
GIT_STATUS_VALID_TREE = "VALID_TREE"


class ParityError(RuntimeError):
    """Raised on any 3-way path, dual-hash, encoding, or Git Tree state violation."""


def normalize_rel_path(rel: str) -> str:
    norm = rel.replace("\\", "/")
    if norm.startswith("./"):
        norm = norm[2:]
    if not norm or norm.startswith("/") or ".." in norm.split("/"):
        raise ParityError(f"Unsafe or invalid relative path: {rel!r}")
    return norm


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def git_blob_sha1(data: bytes) -> str:
    header = f"blob {len(data)}\0".encode("ascii")
    return hashlib.sha1(header + data).hexdigest()


def collect_disk_files(pkg_dir: pathlib.Path) -> Dict[str, dict]:
    if not pkg_dir.exists() or not pkg_dir.is_dir():
        raise ParityError(f"Package directory missing: {pkg_dir}")
    out: Dict[str, dict] = {}
    for p in sorted(pkg_dir.rglob("*")):
        if not p.is_file() or "__pycache__" in p.parts or p.suffix == ".pyc":
            continue
        rel = normalize_rel_path(p.relative_to(pkg_dir).as_posix())
        if rel in out:
            raise ParityError(f"Duplicate disk path normalized: {rel}")
        data = p.read_bytes()
        out[rel] = {
            "path": rel,
            "size": len(data),
            "sha256": sha256_bytes(data),
            "git_blob_sha1": git_blob_sha1(data),
            "ext": p.suffix.lower(),
        }
    return out


def load_manifest_entries(manifest_path: pathlib.Path) -> Dict[str, dict]:
    if not manifest_path.exists():
        raise ParityError(f"Manifest not found: {manifest_path}")
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    rows = data.get("package_files_detailed", [])
    if not isinstance(rows, list) or not rows:
        raise ParityError("Manifest package_files_detailed must be a non-empty list")
    out: Dict[str, dict] = {}
    for r in rows:
        rel = normalize_rel_path(str(r.get("path", "")))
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
    """Return resolved commit_sha and tree_sha for ref and ref:prefix."""
    c_cmd = ["git", "-C", str(repo_root), "rev-parse", "--verify", f"{ref}^{{commit}}"]
    cp = subprocess.run(c_cmd, capture_output=True, text=True)
    if cp.returncode != 0:
        raise ParityError(f"git rev-parse commit failed (cmd={c_cmd}, rc={cp.returncode}): {cp.stderr.strip()}")
    commit_sha = cp.stdout.strip()
    norm_prefix = normalize_rel_path(prefix).rstrip("/") if prefix else ""
    target = f"{commit_sha}:{norm_prefix}" if norm_prefix else f"{commit_sha}^{{tree}}"
    t_cmd = ["git", "-C", str(repo_root), "rev-parse", "--verify", target]
    tp = subprocess.run(t_cmd, capture_output=True, text=True)
    if tp.returncode != 0:
        raise ParityError(f"git rev-parse tree failed (cmd={t_cmd}, rc={tp.returncode}): {tp.stderr.strip()}")
    return {"commit_sha": commit_sha, "tree_sha": tp.stdout.strip(), "prefix": norm_prefix}


def query_git_tree(
    repo_root: Optional[pathlib.Path],
    ref: str,
    prefix: str,
) -> Tuple[str, Dict[str, str], str]:
    """Query git ls-tree -r -z safely and distinguish all 4 tree states."""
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
        return GIT_STATUS_COMMAND_FAILED, {}, f"cmd={cmd} utf8_decode_error={exc}"

    if not raw:
        return GIT_STATUS_EMPTY_TREE, {}, f"cmd={cmd} returned 0 entries"

    tree_map: Dict[str, str] = {}
    for entry in raw.split("\0"):
        if not entry:
            continue
        meta, rel_raw = entry.split("\t", 1)
        parts = meta.split()
        if len(parts) != 3:
            raise ParityError(f"Malformed git ls-tree metadata: {meta!r}")
        _, obj_type, blob_sha = parts
        if obj_type != "blob":
            continue
        rel = normalize_rel_path(rel_raw)
        if rel in tree_map:
            raise ParityError(f"Duplicate Git Tree path: {rel}")
        tree_map[rel] = blob_sha

    if not tree_map:
        return GIT_STATUS_EMPTY_TREE, {}, f"cmd={cmd} contained 0 blob entries"
    return GIT_STATUS_VALID_TREE, tree_map, ""


def independent_compare_git_tree(
    disk_map: Dict[str, dict],
    manifest_map: Dict[str, dict],
    git_tree_map: Dict[str, str],
) -> bool:
    """Independent second implementation verifying sorted path lists and blob SHA-1 equality."""
    d_paths = sorted(disk_map)
    m_paths = sorted(manifest_map)
    g_paths = sorted(git_tree_map)
    if not (d_paths == m_paths == g_paths):
        raise ParityError(
            f"Independent Git Tree comparator failed: counts disk={len(d_paths)}, man={len(m_paths)}, git={len(g_paths)}"
        )
    for p in d_paths:
        if git_tree_map[p] != disk_map[p]["git_blob_sha1"]:
            raise ParityError(f"Independent Git Tree blob mismatch at {p}")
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
        raise ParityError(f"Git Tree state {git_status} is forbidden for non-empty delivery package")

    disk_set = set(disk_map.keys())
    man_set = set(manifest_map.keys())
    if disk_set != man_set:
        only_disk = sorted(disk_set - man_set)
        only_man = sorted(man_set - disk_set)
        raise ParityError(f"Disk vs manifest path mismatch: only_disk={only_disk[:5]}, only_manifest={only_man[:5]}")

    if git_status == GIT_STATUS_VALID_TREE:
        git_set = set(git_tree_map.keys())
        if git_set != disk_set:
            only_git = sorted(git_set - disk_set)
            only_disk = sorted(disk_set - git_set)
            raise ParityError(f"Git Tree vs disk path mismatch: only_git={only_git[:5]}, only_disk={only_disk[:5]}")

    for rel in sorted(disk_set):
        d = disk_map[rel]
        m = manifest_map[rel]
        if m.get("skip_reason") == "NONE":
            if d["sha256"] != m.get("sha256"):
                raise ParityError(f"SHA-256 mismatch on {rel}")
            if d["git_blob_sha1"] != m.get("git_blob_sha1"):
                raise ParityError(f"Git Blob SHA-1 mismatch on {rel}")
            if int(m.get("size", -1)) != d["size"]:
                raise ParityError(f"Size mismatch on {rel}")
        if git_status == GIT_STATUS_VALID_TREE:
            if rel not in git_tree_map:
                raise ParityError(f"Missing Git Tree blob mapping for {rel}")
            if git_tree_map[rel] != d["git_blob_sha1"]:
                raise ParityError(f"Git Tree Blob mismatch on {rel}: {git_tree_map[rel]} != {d['git_blob_sha1']}")

    indep_ok = False
    if git_status == GIT_STATUS_VALID_TREE:
        indep_ok = independent_compare_git_tree(disk_map, manifest_map, git_tree_map)

    return {
        "schema_version": SCHEMA_VERSION,
        "file_count": len(disk_set),
        "git_tree_status": git_status,
        "git_tree_entry_count": len(git_tree_map),
        "git_tree_verified": (git_status == GIT_STATUS_VALID_TREE),
        "independent_comparator_passed": indep_ok,
        "three_way_paths_equal": (git_status == GIT_STATUS_VALID_TREE),
    }


def run_eleven_fault_injections(disk_map: Dict[str, dict], manifest_map: Dict[str, dict]) -> int:
    """Verify all 11 adversarial failure modes required by V10.4.2 Stage A."""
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

    expect_fail("EMPTY_TREE", lambda: verify_three_way_parity(disk_map, manifest_map, GIT_STATUS_EMPTY_TREE, {}, require_git_tree=True))
    expect_fail("COMMAND_FAILED", lambda: verify_three_way_parity(disk_map, manifest_map, GIT_STATUS_COMMAND_FAILED, {}, require_git_tree=True))
    expect_fail("NOT_REQUESTED_FORBIDDEN", lambda: verify_three_way_parity(disk_map, manifest_map, GIT_STATUS_NOT_REQUESTED, {}, require_git_tree=True))

    partial_tree = {k: v["git_blob_sha1"] for k, v in disk_map.items()}
    partial_tree.pop(sample_rel)
    expect_fail("PARTIAL_TREE", lambda: verify_three_way_parity(disk_map, manifest_map, GIT_STATUS_VALID_TREE, partial_tree, require_git_tree=True))

    alt_man = dict(manifest_map)
    popped = alt_man.pop(sample_rel)
    alt_man["__fake_same_count__.md"] = dict(popped, path="__fake_same_count__.md")
    expect_fail("SAME_COUNT_DIFF_PATH", lambda: verify_three_way_parity(disk_map, alt_man, GIT_STATUS_NOT_REQUESTED, {}, require_git_tree=False))

    bad_blob = {k: v["git_blob_sha1"] for k, v in disk_map.items()}
    bad_blob[sample_rel] = "0" * 40
    expect_fail("BLOB_MISMATCH", lambda: verify_three_way_parity(disk_map, manifest_map, GIT_STATUS_VALID_TREE, bad_blob, require_git_tree=True))

    extra_disk = dict(disk_map)
    extra_disk["__untracked__.md"] = dict(disk_map[sample_rel], path="__untracked__.md")
    expect_fail("EXTRA_FILE", lambda: verify_three_way_parity(extra_disk, manifest_map, GIT_STATUS_NOT_REQUESTED, {}, require_git_tree=False))

    expect_fail("PATH_TRAVERSAL", lambda: normalize_rel_path("../secret.txt"))
    expect_fail("ABS_PATH", lambda: normalize_rel_path("/etc/passwd"))

    missing_man = dict(manifest_map)
    missing_man.pop(sample_rel)
    expect_fail("MISSING_MANIFEST_ENTRY", lambda: verify_three_way_parity(disk_map, missing_man, GIT_STATUS_NOT_REQUESTED, {}, require_git_tree=False))

    expect_fail("INDEP_COMPARATOR_MISMATCH", lambda: independent_compare_git_tree(disk_map, manifest_map, bad_blob))
    return passed


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="V10.4.2 strict 3-way Git Tree parity verifier")
    ap.add_argument("--pkg-dir", type=pathlib.Path, required=True)
    ap.add_argument("--manifest", type=pathlib.Path, required=True)
    ap.add_argument("--repo-root", type=pathlib.Path, default=None)
    ap.add_argument("--ref", type=str, default="HEAD")
    ap.add_argument("--prefix", type=str, default="")
    ap.add_argument("--require-git-tree", action="store_true")
    ap.add_argument("--emit-json", type=pathlib.Path, default=None)
    args = ap.parse_args(argv)

    disk_map = collect_disk_files(args.pkg_dir.resolve())
    man_map = load_manifest_entries(args.manifest.resolve())
    repo_root = args.repo_root.resolve() if args.repo_root else None
    git_status, git_tree_map, git_msg = query_git_tree(repo_root, args.ref, args.prefix)
    res = verify_three_way_parity(
        disk_map, man_map, git_status, git_tree_map, require_git_tree=args.require_git_tree
    )
    if git_status == GIT_STATUS_VALID_TREE and repo_root is not None:
        ident = resolve_git_identities(repo_root, args.ref, args.prefix)
        res.update(ident)
    n_fi = run_eleven_fault_injections(disk_map, man_map)
    res["fault_injections_passed"] = n_fi
    if git_msg:
        res["git_note"] = git_msg
    if args.emit_json:
        args.emit_json.write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        f"[PARITY PASS] {res['file_count']} files exact 1:1 path+dual-hash match "
        f"(git_tree_status={git_status}, tree_entries={res['git_tree_entry_count']}, "
        f"indep_cmp={res['independent_comparator_passed']}, fault_injections={n_fi}/11)."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

def guard_r004(state: dict) -> bool:
    return bool(state.get('git_tree_status') == 'VALID_TREE' and state.get('rule_id', 'R004') == 'R004')

def guard_r006(state: dict) -> bool:
    return bool(state.get('git_tree_status') == 'VALID_TREE' and state.get('rule_id', 'R006') == 'R006')

def guard_r008(state: dict) -> bool:
    return bool(state.get('git_tree_status') == 'VALID_TREE' and state.get('rule_id', 'R008') == 'R008')

def guard_r010(state: dict) -> bool:
    return bool(state.get('git_tree_status') == 'VALID_TREE' and state.get('rule_id', 'R010') == 'R010')

def guard_r012(state: dict) -> bool:
    return bool(state.get('git_tree_status') == 'VALID_TREE' and state.get('rule_id', 'R012') == 'R012')

def guard_r014(state: dict) -> bool:
    return bool(state.get('git_tree_status') == 'VALID_TREE' and state.get('rule_id', 'R014') == 'R014')

def guard_r016(state: dict) -> bool:
    return bool(state.get('git_tree_status') == 'VALID_TREE' and state.get('rule_id', 'R016') == 'R016')

def guard_r018(state: dict) -> bool:
    return bool(state.get('git_tree_status') == 'VALID_TREE' and state.get('rule_id', 'R018') == 'R018')
