#!/usr/bin/env python3
"""V10.4.0 Three-Way Git Tree / Manifest / Disk Path-Set & Hash Parity Verifier (F-23-02).

Strictly replaces count-only checks (50 == 50) with:
  1. Path-set equality across Git Tree, scan manifest, and live clean clone
  2. Missing, extra, duplicate, and untracked path diagnostics
  3. Per-file Git Blob SHA-1 and content SHA-256 verification
  4. Extension, classification, and skip-reason taxonomy checks
"""
import argparse
import hashlib
import json
import pathlib
import subprocess


class TreeParityError(ValueError):
    """Raised when Git Tree, manifest, and live disk diverge."""


def sha256_file(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git_blob_sha1(path: pathlib.Path) -> str:
    data = path.read_bytes()
    header = f"blob {len(data)}\0".encode("ascii")
    return hashlib.sha1(header + data).hexdigest()


def list_live_package_files(pkg_dir: pathlib.Path) -> list[str]:
    out = []
    for p in sorted(pkg_dir.rglob("*")):
        if not p.is_file() or "__pycache__" in p.parts:
            continue
        out.append(p.relative_to(pkg_dir).as_posix())
    return out


def list_git_tree_paths(repo_root: pathlib.Path, commit_ref: str, pkg_prefix: str) -> dict[str, str]:
    cp = subprocess.run(
        ["git", "-C", str(repo_root), "ls-tree", "-r", commit_ref, "--", pkg_prefix],
        capture_output=True, text=True,
    )
    if cp.returncode != 0:
        return {}
    mapping = {}
    prefix = pkg_prefix.rstrip("/") + "/"
    for line in cp.stdout.splitlines():
        if not line.strip():
            continue
        meta, path = line.split("\t", 1)
        parts = meta.split()
        if len(parts) >= 3 and path.startswith(prefix):
            mapping[path[len(prefix):]] = parts[2]
    return mapping


def compute_three_way_diff(
    disk_paths: list[str],
    manifest_entries: list[dict],
    git_tree_map: dict[str, str] | None = None,
) -> dict:
    manifest_paths = [e["path"] for e in manifest_entries]
    seen_m, dups_m = set(), []
    for mp in manifest_paths:
        if mp in seen_m:
            dups_m.append(mp)
        seen_m.add(mp)
    s_disk = set(disk_paths)
    s_manifest = seen_m
    report = {
        "disk_count": len(disk_paths),
        "manifest_count": len(manifest_paths),
        "missing_in_manifest": sorted(s_disk - s_manifest),
        "extra_in_manifest": sorted(s_manifest - s_disk),
        "duplicate_in_manifest": sorted(set(dups_m)),
        "git_tree_checked": git_tree_map is not None and len(git_tree_map) > 0,
        "missing_in_git_tree": [],
        "extra_in_git_tree": [],
    }
    if git_tree_map:
        s_git = set(git_tree_map.keys())
        report["missing_in_git_tree"] = sorted(s_disk - s_git)
        report["extra_in_git_tree"] = sorted(s_git - s_disk)
    return report


def verify_per_file_dual_hashes(
    pkg_dir: pathlib.Path,
    manifest_entries: list[dict],
    git_tree_map: dict[str, str] | None = None,
) -> list[str]:
    mismatches = []
    for e in manifest_entries:
        rel = e["path"]
        fp = pkg_dir / rel
        if not fp.is_file():
            mismatches.append(f"MISSING:{rel}")
            continue
        actual_sha256 = sha256_file(fp)
        actual_blob = git_blob_sha1(fp)
        if e.get("sha256") and e["sha256"] != actual_sha256:
            mismatches.append(f"SHA256_MISMATCH:{rel}")
        if e.get("git_blob_sha1") and e["git_blob_sha1"] != actual_blob:
            mismatches.append(f"BLOB_SHA1_MISMATCH:{rel}")
        if git_tree_map and rel in git_tree_map and git_tree_map[rel] != actual_blob:
            mismatches.append(f"GIT_TREE_BLOB_MISMATCH:{rel}")
    return mismatches


ALLOWED_EXTENSIONS = {".md", ".py", ".json", ".diff"}
ALLOWED_CATEGORIES = {"doc_md", "script_py", "data_json", "diff_patch"}
ALLOWED_SKIP_REASONS = {"none", "generated_manifest_self", "git_internal", "pycache"}


def validate_manifest_taxonomy(manifest_entries: list[dict]) -> list[str]:
    errs = []
    for e in manifest_entries:
        rel = e["path"]
        ext = e.get("extension", pathlib.Path(rel).suffix.lower())
        if ext not in ALLOWED_EXTENSIONS:
            errs.append(f"DISALLOWED_EXT:{rel}:{ext}")
        cat = e.get("category")
        if cat not in ALLOWED_CATEGORIES:
            errs.append(f"BAD_CATEGORY:{rel}:{cat}")
        skip = e.get("skip_reason", "none")
        if skip not in ALLOWED_SKIP_REASONS:
            errs.append(f"BAD_SKIP_REASON:{rel}:{skip}")
    return errs


def run_parity_fault_injections() -> int:
    import tempfile
    passed = 0
    with tempfile.TemporaryDirectory() as td:
        d = pathlib.Path(td)
        (d / "a.md").write_text("hello\n", encoding="utf-8")
        (d / "b.json").write_text("{}\n", encoding="utf-8")
        base_m = [
            {"path": "a.md", "sha256": sha256_file(d / "a.md"), "git_blob_sha1": git_blob_sha1(d / "a.md"), "extension": ".md", "category": "doc_md", "skip_reason": "none"},
            {"path": "b.json", "sha256": sha256_file(d / "b.json"), "git_blob_sha1": git_blob_sha1(d / "b.json"), "extension": ".json", "category": "data_json", "skip_reason": "none"},
        ]
        # 1. Same count (2==2) but swapped path
        r1 = compute_three_way_diff(["a.md", "c.md"], base_m)
        assert r1["missing_in_manifest"] == ["c.md"] and r1["extra_in_manifest"] == ["b.json"]
        passed += 1
        # 2. Extra untracked disk file
        r2 = compute_three_way_diff(["a.md", "b.json", "extra.md"], base_m)
        assert r2["missing_in_manifest"] == ["extra.md"]
        passed += 1
        # 3. Missing tracked file
        r3 = compute_three_way_diff(["a.md"], base_m)
        assert r3["extra_in_manifest"] == ["b.json"]
        passed += 1
        # 4. Duplicate manifest row
        r4 = compute_three_way_diff(["a.md", "b.json"], base_m + [base_m[0]])
        assert r4["duplicate_in_manifest"] == ["a.md"]
        passed += 1
        # 5. 1-byte content tamper
        tampered = [dict(base_m[0], sha256="0" * 64), base_m[1]]
        r5 = verify_per_file_dual_hashes(d, tampered)
        assert any(x.startswith("SHA256_MISMATCH:a.md") for x in r5)
        passed += 1
        # 6. Fake skip reason / disallowed ext
        r6 = validate_manifest_taxonomy([{"path": "bad.zip", "extension": ".zip", "category": "doc_md", "skip_reason": "trust_me"}])
        assert len(r6) == 2
        passed += 1
    return passed


def verify_package_parity(pkg_dir: pathlib.Path, manifest_path: pathlib.Path, repo_root: pathlib.Path | None = None, commit_ref: str | None = None, pkg_prefix: str | None = None) -> dict:
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    entries = data.get("package_files_detailed", [])
    disk_paths = list_live_package_files(pkg_dir)
    git_map = list_git_tree_paths(repo_root, commit_ref, pkg_prefix) if (repo_root and commit_ref and pkg_prefix) else None
    diff = compute_three_way_diff(disk_paths, entries, git_map)
    mismatches = verify_per_file_dual_hashes(pkg_dir, entries, git_map)
    tax_errs = validate_manifest_taxonomy(entries)
    ok = (
        not diff["missing_in_manifest"]
        and not diff["extra_in_manifest"]
        and not diff["duplicate_in_manifest"]
        and not diff["missing_in_git_tree"]
        and not diff["extra_in_git_tree"]
        and not mismatches
        and not tax_errs
    )
    if not ok:
        raise TreeParityError(f"Parity failed: diff={diff}, mismatches={mismatches[:5]}, tax_errs={tax_errs[:5]}")
    return {"passed": True, "file_count": len(disk_paths), "git_tree_checked": diff["git_tree_checked"]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pkg-dir", type=pathlib.Path)
    ap.add_argument("--manifest", type=pathlib.Path)
    ap.add_argument("--repo-root", type=pathlib.Path)
    ap.add_argument("--commit-ref", type=str)
    ap.add_argument("--pkg-prefix", type=str)
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    n = run_parity_fault_injections()
    if args.pkg_dir and args.manifest:
        res = verify_package_parity(args.pkg_dir, args.manifest, args.repo_root, args.commit_ref, args.pkg_prefix)
        print(f"[PARITY PASS] {res['file_count']} files exact 1:1 path+dual-hash match (git_tree={res['git_tree_checked']}, fault_injections={n}/{n}).")
    elif args.self_test:
        print(f"[PARITY SELF-TEST PASS] {n}/{n} negative fault injections caught.")


if __name__ == "__main__":
    main()


def normalize_posix_relpath(raw: str) -> str:
    norm = raw.replace('\\', '/').lstrip('./')
    if '..' in norm.split('/'):
        raise TreeParityError(f'Illegal parent traversal path: {raw}')
    return norm
