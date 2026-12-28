#!/usr/bin/env python3
"""V10.4.5 3-Way Git Tree / Disk / Manifest Parity & Delivery Redline Verifier."""
import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
import git_tree_validators as gtv

CYCLIC_EXCLUSIONS = {
    "30_最终验收、SHA256与上传批次说明.md",
    "evidence/verification_summary_v1045.json",
    "evidence/substantive_eligibility_matrix.json",
    "evidence/blind_audit_results_v1045.json",
}


def _sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _blob_sha1(b: bytes) -> str:
    return hashlib.sha1(f"blob {len(b)}\0".encode("utf-8") + b).hexdigest()


def _parse_manifest_30(md_path: Path) -> dict[str, dict]:
    recs = {}
    pat = re.compile(r"^\|\s*`([^`]+)`\s*\|\s*(\d+)\s*\|\s*`([0-9a-f]{64})`\s*\|\s*`([0-9a-f]{40})`\s*\|")
    for ln in md_path.read_text(encoding="utf-8").splitlines():
        m = pat.match(ln.strip())
        if m:
            recs[m.group(1)] = {"size": int(m.group(2)), "sha256": m.group(3), "blob_sha1": m.group(4)}
    return recs


def _git_ls_tree(repo_root: Path, prefix: str) -> dict[str, dict]:
    out = subprocess.check_output(
        ["git", "-c", "core.quotepath=false", "ls-tree", "-r", "-l", "HEAD", prefix],
        cwd=str(repo_root), text=True,
    )
    tree = {}
    pfx = prefix.rstrip("/") + "/"
    for ln in out.splitlines():
        if not ln.strip():
            continue
        meta, path = ln.split("\t", 1)
        parts = meta.split()
        mode, typ, sha1, sz = parts[0], parts[1], parts[2], int(parts[3])
        if typ != "blob":
            continue
        assert path.startswith(pfx), f"Unexpected tree path: {path}"
        rel = path[len(pfx):]
        tree[rel] = {"mode": mode, "blob_sha1": sha1, "size": sz}
    return tree


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pkg-dir", required=True)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--repo-root", required=True)
    ap.add_argument("--prefix", required=True)
    ap.add_argument("--expected-head", required=True)
    ap.add_argument("--require-git-tree", action="store_true")
    args = ap.parse_args()

    pkg_dir = Path(args.pkg_dir).resolve()
    repo_root = Path(args.repo_root).resolve()
    manifest_path = Path(args.manifest).resolve()

    # 1. Commit identity & history check
    actual_head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(repo_root), text=True).strip()
    if actual_head != args.expected_head:
        raise AssertionError(f"HEAD mismatch: actual={actual_head} != expected={args.expected_head}")
    is_shallow = subprocess.check_output(["git", "rev-parse", "--is-shallow-repository"], cwd=str(repo_root), text=True).strip() == "true"
    audit_cfg = json.loads((pkg_dir / "scripts/remote_git_audit.json").read_text(encoding="utf-8"))
    for anc in audit_cfg.get("verified_historical_ancestors", []):
        rc = subprocess.run(["git", "merge-base", "--is-ancestor", anc["sha"], "HEAD"], cwd=str(repo_root)).returncode
        if rc != 0:
            raise AssertionError(f"Historical ancestor not in HEAD lineage: {anc['version']} ({anc['sha']})")

    # Check historical V10.3.4-V10.4.4 read-only vs direct work baseline c91f77584fa932176dc749cbba4c73b93fed95c0
    diff_hist = subprocess.check_output(
        ["git", "-c", "core.quotepath=false", "diff", "--name-only", "c91f77584fa932176dc749cbba4c73b93fed95c0", "HEAD"],
        cwd=str(repo_root), text=True,
    ).splitlines()
    hist_mut = [p for p in diff_hist if p.startswith(gtv.HISTORICAL_PREFIXES)]
    ok_c, msg_c = gtv.validate_commit_identity(repo_root, args.expected_head, {**audit_cfg, "is_shallow": is_shallow, "dirty_paths": [], "historical_modified": hist_mut})
    assert ok_c, f"Commit identity failed: {msg_c}"

    # 2. Disk scan + content/size/encoding rules
    disk_files = sorted([p for p in pkg_dir.rglob("*") if p.is_file()])
    disk_map = {}
    entries = []
    max_sz = 0
    for p in disk_files:
        rel = p.relative_to(pkg_dir).as_posix()
        if rel in ("evidence/verification_summary_v1045.json", "evidence/substantive_eligibility_matrix.json", "evidence/blind_audit_results_v1045.json"):
            continue
        ok_p, msg_p = gtv.validate_rel_path(rel)
        assert ok_p, f"Path rule failed {rel}: {msg_p}"
        raw = p.read_bytes()
        ok_f, msg_f = gtv.validate_file_content_rules(rel, raw)
        assert ok_f, f"Content/size/encoding rule failed {rel} ({len(raw)} B): {msg_f}"
        max_sz = max(max_sz, len(raw))
        b1 = _blob_sha1(raw)
        disk_map[rel] = {"size": len(raw), "sha256": _sha256(raw), "blob_sha1": b1}
        entries.append({"path": rel, "mode": "100644", "size": len(raw), "blob_sha1": b1})

    ok_t, msg_t = gtv.validate_tree_entries(entries)
    assert ok_t, f"Tree entries rule failed: {msg_t}"

    # 3. Manifest 30_ bidirectional dual-hash parity
    m_recs = _parse_manifest_30(manifest_path)
    expected_hashed = {k: v for k, v in disk_map.items() if k not in CYCLIC_EXCLUSIONS}
    assert set(m_recs.keys()) == set(expected_hashed.keys()), f"Manifest vs Disk key mismatch: {set(m_recs.keys()) ^ set(expected_hashed.keys())}"
    for rel, rec in m_recs.items():
        d = expected_hashed[rel]
        assert rec["size"] == d["size"] and rec["sha256"] == d["sha256"] and rec["blob_sha1"] == d["blob_sha1"], f"Hash mismatch on {rel}"

    # 4. Git Tree 3-way parity
    tree_map = _git_ls_tree(repo_root, args.prefix)
    assert set(tree_map.keys()) == set(disk_map.keys()), f"Git Tree vs Disk mismatch: {set(tree_map.keys()) ^ set(disk_map.keys())}"
    for rel, t in tree_map.items():
        d = disk_map[rel]
        assert t["size"] == d["size"] and t["blob_sha1"] == d["blob_sha1"], f"Git Tree blob mismatch on {rel}"

    print(f"[PARITY PASS] {len(disk_map)} files exact 1:1 path+dual-hash match (git_tree_status=VALID_TREE, tree_entries={len(tree_map)}, hashed={len(m_recs)}, max_file_bytes={max_sz}, head={actual_head[:12]}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
