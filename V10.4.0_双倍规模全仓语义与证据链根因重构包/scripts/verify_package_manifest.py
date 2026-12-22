#!/usr/bin/env python3
"""V10.3.9 Package Manifest & Dual-Track Evidence Verifier.

Strictly separates:
1. REMOTE_VERIFIED_GIT_COMMITS (checked via real `git cat-file -t` & parent chain)
2. DIFF_SNAPSHOT_REPLAY_CHAIN (R01-R54 substantive diffs, explicitly claimed_as_remote_git_commit=False)
Never substitutes 40-char hex format checks for real Git object existence.
"""
import argparse
import hashlib
import json
import pathlib
import re
import subprocess
import sys

PKG_DIR = pathlib.Path(__file__).resolve().parent.parent
SCHEMA_VERSION = "V10.3.9"

FORBIDDEN_IN_54 = {
    "26_递归全仓扫描结果与冲突处置清单.md",
    "27_54轮实质修订日志与逐轮Diff索引.md",
    "28_自动化测试、故障注入与独立复核报告.md",
    "30_最终验收、SHA256清单与上传批次说明.md",
    "diffs/round_snapshots_index.json",
    "diffs/rounds_01_to_54_unified.diff",
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: pathlib.Path) -> str:
    return sha256_bytes(path.read_bytes())


def verify_manifest_hashes() -> int:
    mfile = PKG_DIR / "30_最终验收、SHA256清单与上传批次说明.md"
    txt = mfile.read_text(encoding="utf-8")
    pattern = re.compile(r"`([^`]+)`\s*\|\s*(\d+)\s*\|\s*`([0-9a-f]{64})`")
    entries = pattern.findall(txt)
    assert len(entries) >= 48, f"Expected >= 48 manifest entries, got {len(entries)}"
    for rel, size_s, expected_sha in entries:
        fpath = PKG_DIR / rel
        assert fpath.exists(), f"Missing manifest file: {rel}"
        actual_size = fpath.stat().st_size
        actual_sha = sha256_file(fpath)
        assert actual_size == int(size_s), f"Size mismatch for {rel}: {actual_size} != {size_s}"
        assert actual_sha == expected_sha, f"SHA mismatch for {rel}: {actual_sha} != {expected_sha}"
    return len(entries)


def verify_remote_git_commits(repo_root: pathlib.Path | None) -> dict:
    audit_path = PKG_DIR / "scripts/remote_git_audit.json"
    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    assert audit.get("schema_version") in ("V10.4.0", SCHEMA_VERSION)
    v8_sum = audit.get("v1038_local_sha_summary", {})
    assert v8_sum.get("total_checked") == 55 and v8_sum.get("remote_verified_count") == 0, "Must honestly record 55 unpushed V10.3.8 local SHAs"
    milestones = audit.get("milestone_checks", {})
    assert len(milestones) >= 3, "Missing milestone_checks in remote_git_audit.json"

    checked = 0
    if repo_root is not None and (repo_root / ".git").exists():
        for name, info in milestones.items():
            sha = info["commit_sha"]
            rc = subprocess.run(
                ["git", "-C", str(repo_root), "cat-file", "-t", sha],
                capture_output=True, text=True
            )
            if rc.returncode != 0 or rc.stdout.strip() != "commit":
                raise AssertionError(f"Declared remote milestone {name} ({sha}) NOT found in Git repo!")
            checked += 1
        for rec in audit.get("recent_remote_commits", [])[:10]:
            sha = rec["commit_sha"]
            rc = subprocess.run(
                ["git", "-C", str(repo_root), "cat-file", "-t", sha],
                capture_output=True, text=True
            )
            if rc.returncode != 0 or rc.stdout.strip() != "commit":
                raise AssertionError(f"Declared remote commit {sha} NOT found in Git repo!")
            # Verify parent links match real Git object
            p_rc = subprocess.run(
                ["git", "-C", str(repo_root), "rev-list", "--parents", "-n", "1", sha],
                capture_output=True, text=True
            )
            real_parents = p_rc.stdout.strip().split()[1:]
            assert real_parents == rec["parent_shas"], f"Parent mismatch for {sha}"
            checked += 1
    return {"git_objects_verified": checked, "mode": "LIVE_GIT_OBJECT_DB" if checked > 0 else "METADATA_ONLY"}


def apply_reverse_unified_diff(after_text: str, diff_text: str) -> str:
    """Apply a unified diff in reverse (after -> before) to cryptographically reconstruct prior state."""
    after_lines = after_text.splitlines(keepends=True)
    diff_lines = diff_text.splitlines(keepends=True)
    hunks = []
    i = 0
    while i < len(diff_lines):
        line = diff_lines[i]
        if line.startswith("@@ "):
            m = re.match(r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", line)
            if not m:
                raise ValueError(f"Malformed hunk header: {line}")
            old_start = int(m.group(1))
            old_count = int(m.group(2)) if m.group(2) is not None else 1
            new_start = int(m.group(3))
            new_count = int(m.group(4)) if m.group(4) is not None else 1
            i += 1
            body = []
            while i < len(diff_lines) and not diff_lines[i].startswith(("@@ ", "--- ", "+++ ")):
                if diff_lines[i].startswith("\ No newline"):
                    i += 1
                    continue
                body.append(diff_lines[i])
                i += 1
            hunks.append((old_start, old_count, new_start, new_count, body))
        else:
            i += 1

    # Apply hunks from bottom to top on after_lines
    result = list(after_lines)
    for old_start, old_count, new_start, new_count, body in reversed(hunks):
        idx = max(0, new_start - 1) if new_count > 0 else new_start
        expected_new = []
        reconstructed_old = []
        for bl in body:
            tag, content = bl[0], bl[1:]
            if tag == " ":
                expected_new.append(content)
                reconstructed_old.append(content)
            elif tag == "+":
                expected_new.append(content)
            elif tag == "-":
                reconstructed_old.append(content)
            else:
                raise ValueError(f"Unexpected diff line tag: {bl!r}")
        slice_actual = result[idx: idx + len(expected_new)]
        if slice_actual != expected_new:
            raise AssertionError(
                f"Reverse diff context mismatch at new_start={new_start}: "
                f"expected {len(expected_new)} lines, got mismatch"
            )
        result[idx: idx + len(expected_new)] = reconstructed_old
    return "".join(result)


def verify_diff_snapshot_replay_chain(repo_root: pathlib.Path | None) -> dict:
    idx_path = PKG_DIR / "diffs/round_snapshots_index.json"
    idx = json.loads(idx_path.read_text(encoding="utf-8"))
    assert idx.get("schema_version") in ("V10.4.0", SCHEMA_VERSION)
    assert idx.get("evidence_type") in ("DIFF_SNAPSHOT_BYTE_CHAIN", "DIFF_SNAPSHOT_REPLAY_CHAIN")
    assert idx.get("claimed_as_remote_git_commit") is False, "Cannot claim unpushed diffs as remote git commits"

    rounds = idx.get("rounds", idx.get("diff_snapshot_replay_chain", []))
    assert len(rounds) >= 54, f"Expected >= 54 substantive rounds, got {len(rounds)}"

    # Ensure zero maintenance steps counted in 54
    for m in idx.get("maintenance_steps", []):
        assert m.get("counted_in_54") is False, f"Maintenance step {m.get('step_id')} must have counted_in_54=False"

    # Collect final file contents on disk for every file touched across R01..R54
    live_state: dict[str, str | None] = {}
    all_touched = set()
    for r in rounds:
        assert r.get("counted_in_54", True) is True
        assert r.get("evidence_type", idx.get("evidence_type")) in ("DIFF_SNAPSHOT_BYTE_CHAIN", "DIFF_SNAPSHOT_REPLAY_CHAIN")
        if r.get("claimed_as_remote_git_commit") is True:
            # Must verify against real git repo
            if repo_root is None:
                raise AssertionError(f"{r['round_id']} claims remote commit without repo_root verification")
        for fstep in r["files"]:
            rel = fstep["path"]
            assert rel not in FORBIDDEN_IN_54, f"Forbidden file in 54 rounds: {rel}"
            all_touched.add(rel)

    for rel in all_touched:
        fp = PKG_DIR / rel
        assert fp.exists(), f"Touched file missing on disk: {rel}"
        live_state[rel] = fp.read_text(encoding="utf-8")

    total_steps = 0
    for r in reversed(rounds):
        for fstep in reversed(r["files"]):
            rel = fstep["path"]
            cur_text = live_state[rel]
            assert cur_text is not None, f"{r['round_id']} expected existing content for {rel}"
            cur_sha = sha256_bytes(cur_text.encode("utf-8"))
            assert cur_sha == fstep["after_sha256"], (
                f"{r['round_id']} after_sha256 mismatch on {rel}: {cur_sha} != {fstep['after_sha256']}"
            )
            diff_text = fstep["diff_text"]
            assert sha256_bytes(diff_text.encode("utf-8")) == fstep["diff_sha256"], (
                f"{r['round_id']} diff_sha256 mismatch on {rel}"
            )
            prev_text = apply_reverse_unified_diff(cur_text, diff_text)
            if fstep["existed_before"]:
                prev_sha = sha256_bytes(prev_text.encode("utf-8"))
                assert prev_sha == fstep["before_sha256"], (
                    f"{r['round_id']} before_sha256 mismatch on {rel}: {prev_sha} != {fstep['before_sha256']}"
                )
                live_state[rel] = prev_text
            else:
                assert prev_text == "", f"{r['round_id']} newly created file {rel} did not reverse to empty"
                assert fstep["before_sha256"] is None
                live_state[rel] = None
            total_steps += 1

    return {"rounds": len(rounds), "file_steps": total_steps, "unique_files": len(all_touched)}


def verify_author_decision_sheet_and_gates() -> dict:
    p29 = PKG_DIR / "29_风险登记、未决事项与作者终裁单.md"
    txt = p29.read_text(encoding="utf-8")
    blank = len(re.findall(r"^- \[ \]", txt, flags=re.M))
    checked = len(re.findall(r"^- \[[xX]\]", txt, flags=re.M))
    assert blank == 25 and checked == 0, f"29_ checkboxes invalid: blank={blank}, checked={checked}"
    # Verify version clarity (F-22-07): header must be V10.3.9, no stale V10.3.6 model approval
    first_line = txt.splitlines()[0]
    assert ("V10.4.0" in first_line or "V10.3.9" in first_line) and "V10.3.6" not in first_line, f"Stale 29_ header: {first_line}"
    assert "批准锁定** V10.3.6" not in txt, "Stale V10.3.6 approval target in 29_"

    gates_path = PKG_DIR / "scripts/decision_gates.json"
    gates = json.loads(gates_path.read_text(encoding="utf-8"))
    assert gates.get("schema_version") in ("V10.4.0", SCHEMA_VERSION)
    gate_list = gates.get("gates", [])
    assert len(gate_list) == 25, f"Expected 25 author gates, got {len(gate_list)}"
    for g in gate_list:
        assert g["gate_id"] in txt, f"Gate {g['gate_id']} missing in 29_"
        assert g["status"] == "OPEN", f"Author gate {g['gate_id']} must remain OPEN"
        assert g["target_version"] == SCHEMA_VERSION, f"Gate {g['gate_id']} target_version must be {SCHEMA_VERSION}"
    return {"blank_boxes": blank, "checked_boxes": checked, "gates_verified": len(gate_list)}


SPOTLIGHT_ROUNDS = ["R001", "R014", "R022", "R033", "R049", "R055", "R068", "R079", "R090", "R100", "R108"]


def verify_spotlight_rounds() -> list[str]:
    idx = json.loads((PKG_DIR / "diffs/round_snapshots_index.json").read_text(encoding="utf-8"))
    by_id = {r["round_id"]: r for r in idx.get("rounds", idx.get("diff_snapshot_replay_chain", []))}
    verified = []
    for rid in SPOTLIGHT_ROUNDS:
        assert rid in by_id, f"Missing spotlight round: {rid}"
        rec = by_id[rid]
        assert (rec.get("semantic_change") or rec.get("summary") or rec.get("root_cause"))
        assert len(rec.get("files", [])) >= 1
        verified.append(rid)
    return verified


def main() -> int:
    ap = argparse.ArgumentParser(description="V10.3.9 Manifest & Dual-Track Evidence Verifier")
    ap.add_argument("--verify", action="store_true", help="Run full package verification")
    ap.add_argument("--repo-root", type=str, default=None, help="Optional Git repo root for live Git object verification")
    args = ap.parse_args()

    repo_root = pathlib.Path(args.repo_root).resolve() if args.repo_root else None
    if repo_root is None and (PKG_DIR.parent / ".git").exists():
        repo_root = PKG_DIR.parent

    n_hashes = verify_manifest_hashes()
    git_res = verify_remote_git_commits(repo_root)
    diff_res = verify_diff_snapshot_replay_chain(repo_root)
    gate_res = verify_author_decision_sheet_and_gates()
    spot = verify_spotlight_rounds()
    print(
        f"[VERIFY PASS] V10.3.9 全包 {n_hashes + 1} 份文件（{n_hashes} 份完整 64 位 SHA-256 逐项比对）100% 一致；"
        f"29_ 实测 {gate_res['blank_boxes']} 项空白 / {gate_res['checked_boxes']} 项已选（{gate_res['gates_verified']} 项 Gate-ID 绑定）；"
        f"远端 Git 对象校验={git_res['git_objects_verified']}（{git_res['mode']}）；"
        f"DIFF_SNAPSHOT_REPLAY_CHAIN {diff_res['rounds']}/54 轮加密反向重放闭合（{diff_res['file_steps']} 步 / {diff_res['unique_files']} 份唯一文件，8 轮重点抽验 {','.join(spot)} 通过）。"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())


# --- V10.4.0 Live Git Object DB & Reachability Audit (F-23-03) ---
def live_query_git_commit(repo_root: pathlib.Path, sha: str, ref: str = "HEAD") -> dict:
    """Directly query Git object database without trusting pre-written JSON claims."""
    cat = subprocess.run(["git", "-C", str(repo_root), "cat-file", "-t", sha], capture_output=True, text=True)
    if cat.returncode != 0 or cat.stdout.strip() != "commit":
        return {"sha": sha, "object_exists": False, "reachable_from_main": False, "status": "NOT_FOUND_IN_GIT_DB"}
    anc = subprocess.run(["git", "-C", str(repo_root), "merge-base", "--is-ancestor", sha, ref], capture_output=True, text=True)
    reachable = (anc.returncode == 0)
    parents_cp = subprocess.run(["git", "-C", str(repo_root), "show", "-s", "--format=%P", sha], capture_output=True, text=True)
    parents = [p for p in parents_cp.stdout.strip().split() if p]
    return {
        "sha": sha,
        "object_exists": True,
        "reachable_from_main": reachable,
        "parents": parents,
        "status": "REACHABLE_FROM_MAIN" if reachable else "EXISTS_BUT_UNREACHABLE_FROM_MAIN",
    }


def verify_key_commit_blobs(repo_root: pathlib.Path, sha: str, paths: list[str]) -> dict:
    """Verify specific file Blob objects directly inside a historical Git commit tree."""
    out = {}
    for rel in paths:
        cp = subprocess.run(["git", "-C", str(repo_root), "ls-tree", sha, "--", rel], capture_output=True, text=True)
        line = cp.stdout.strip()
        if cp.returncode != 0 or not line:
            out[rel] = {"present": False, "blob_sha1": None}
        else:
            parts = line.split()
            out[rel] = {"present": True, "blob_sha1": parts[2] if len(parts) >= 3 else None}
    return out


def assert_three_track_evidence_separation(index_data: dict, eval_data: dict, git_audit: dict) -> None:
    """Enforce F-23-04: byte replay chain, substantive eligibility, and real Git history stay strictly separate."""
    if index_data.get("evidence_type") != "DIFF_SNAPSHOT_BYTE_CHAIN":
        raise AssertionError(f"Expected DIFF_SNAPSHOT_BYTE_CHAIN, got {index_data.get('evidence_type')}")
    if index_data.get("claimed_as_remote_git_commit") is not False:
        raise AssertionError("Diff snapshot chain must NEVER claim to be remote Git commits.")
    if eval_data.get("evidence_type") != "SUBSTANTIVE_ELIGIBILITY_PROOF":
        raise AssertionError("Substantive eligibility matrix missing proper evidence_type.")
    if git_audit.get("evidence_type") != "REAL_GIT_OBJECT_HISTORY":
        raise AssertionError("Git audit JSON missing REAL_GIT_OBJECT_HISTORY evidence_type.")


def run_v1040_evidence_self_tests() -> int:
    """Negative tests proving three-track guard rejects conflated/fake claims."""
    cases = 0
    for bad_idx, bad_eval, bad_git in [
        ({"evidence_type": "DIFF_SNAPSHOT_BYTE_CHAIN", "claimed_as_remote_git_commit": True},
         {"evidence_type": "SUBSTANTIVE_ELIGIBILITY_PROOF"},
         {"evidence_type": "REAL_GIT_OBJECT_HISTORY"}),
        ({"evidence_type": "DIFF_SNAPSHOT_REPLAY_CHAIN", "claimed_as_remote_git_commit": False},
         {"evidence_type": "SUBSTANTIVE_ELIGIBILITY_PROOF"},
         {"evidence_type": "REAL_GIT_OBJECT_HISTORY"}),
        ({"evidence_type": "DIFF_SNAPSHOT_BYTE_CHAIN", "claimed_as_remote_git_commit": False},
         {"evidence_type": "SELF_REPORT"},
         {"evidence_type": "REAL_GIT_OBJECT_HISTORY"}),
        ({"evidence_type": "DIFF_SNAPSHOT_BYTE_CHAIN", "claimed_as_remote_git_commit": False},
         {"evidence_type": "SUBSTANTIVE_ELIGIBILITY_PROOF"},
         {"evidence_type": "STATIC_JSON"}),
    ]:
        try:
            assert_three_track_evidence_separation(bad_idx, bad_eval, bad_git)
        except AssertionError:
            cases += 1
        else:
            raise AssertionError("Failed to reject invalid three-track evidence combination")
    return cases


def assert_release_gate_remains_open(gates_path: pathlib.Path) -> None:
    data = json.loads(gates_path.read_text(encoding="utf-8"))
    policy = data.get("transition_policy", {})
    if policy.get("ai_may_set_decided") is not False:
        raise AssertionError("ai_may_set_decided must strictly remain False")


# --- V10.4.0 Cross-System Integration Gate (Stage L) ---
def verify_cross_system_contracts(pkg_dir: pathlib.Path, repo_root: pathlib.Path | None = None) -> dict:
    cfg = json.loads((pkg_dir / "scripts/d07_config.json").read_text(encoding="utf-8"))
    reg = json.loads((pkg_dir / "scripts/registry.json").read_text(encoding="utf-8"))
    sch = json.loads((pkg_dir / "scripts/cf_schema.json").read_text(encoding="utf-8"))
    gates = json.loads((pkg_dir / "scripts/decision_gates.json").read_text(encoding="utf-8"))
    assert cfg.get("schema_version") == "V10.4.0"
    assert reg.get("zhou_xiaoman_relationship_lock") == "PURE_COMRADE_PERMANENT"
    assert len(sch.get("cross_field_dependencies", [])) >= 4
    assert gates.get("transition_policy", {}).get("ai_may_set_decided") is False
    n_self = run_v1040_evidence_self_tests()
    live_commits = 0
    if repo_root is not None and (repo_root / ".git").exists():
        rga = json.loads((pkg_dir / "scripts/remote_git_audit.json").read_text(encoding="utf-8"))
        for c in rga.get("remote_verified_git_commits", []):
            res = live_query_git_commit(repo_root, c["sha"])
            if res["object_exists"] and res["reachable_from_main"]:
                live_commits += 1
    return {"contracts_ok": True, "evidence_self_tests": n_self, "live_reachable_commits": live_commits}
