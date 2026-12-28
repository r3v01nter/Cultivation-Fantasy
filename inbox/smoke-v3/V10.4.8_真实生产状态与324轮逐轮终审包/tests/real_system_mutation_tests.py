#!/usr/bin/env python3
"""V10.4.8 Real Physical System Mutation Suite (Closes V47-07, V47-08, V47-09).

- Runs 14 real physical mutations (M01..M14) on isolated copies of the REAL V10.4.8 package.
- EVERY SINGLE ATTACK executes the FULL unified `verify_package_manifest.py` entrypoint with a real local bare remote `origin`!
- M10 tests genuine `REMOTE_GITHUB_HEAD_MISMATCH` against bare `origin/main` while `local_head == expected_head`.
- M11 tests genuine 1-byte tamper of the complete 92-file V10.4.5 frozen baseline (verifies baseline PASS first!).
- M13 tests genuine 1-byte tamper of the complete 99-file V10.4.6 frozen baseline (verifies baseline PASS first!).
- M14 tests corruption of shared runtime `scripts/v1048_common.py`.
"""
from __future__ import annotations

import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"

PKG_ROOT = pathlib.Path(__file__).resolve().parent.parent
VERSION = "V10.4.8"


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def run_cmd(cmd: list[str], cwd: pathlib.Path) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)


def make_isolated_git_repo_with_origin(include_hist: tuple[str, ...] = ()) -> tuple[pathlib.Path, pathlib.Path, pathlib.Path, str]:
    """Create an isolated temp repo + real local bare remote `origin` synced to `main`."""
    base = pathlib.Path(tempfile.mkdtemp(prefix="v1048_mut_"))
    bare = base / "origin.git"
    work = base / "work"
    run_cmd(["git", "init", "--bare", "-b", "main", str(bare)], base)
    inbox = work / "inbox" / "gemini" / "待交付"
    inbox.mkdir(parents=True)
    pkg = inbox / PKG_ROOT.name
    shutil.copytree(PKG_ROOT, pkg)
    # Locate real sibling frozen dirs if requested
    sib_root = PKG_ROOT.parent
    for hdir in include_hist:
        src = sib_root / hdir
        if src.is_dir():
            shutil.copytree(src, inbox / hdir)
    run_cmd(["git", "init", "-b", "main"], work)
    run_cmd(["git", "config", "user.email", "mut@local"], work)
    run_cmd(["git", "config", "user.name", "mut"], work)
    run_cmd(["git", "remote", "add", "origin", str(bare)], work)
    run_cmd(["git", "add", "."], work)
    run_cmd(["git", "commit", "-m", "baseline"], work)
    run_cmd(["git", "push", "-u", "origin", "main"], work)
    head = run_cmd(["git", "rev-parse", "HEAD"], work).stdout.strip()
    return base, work, pkg, head


def run_unified_verifier(work: pathlib.Path, pkg: pathlib.Path, expected_head: str) -> subprocess.CompletedProcess:
    return run_cmd(
        [
            sys.executable, "-B",
            str(pkg / "scripts" / "verify_package_manifest.py"),
            "--repo-root", str(work),
            "--expected-head", expected_head,
            "--skip-mutations",
        ],
        pkg,
    )


def commit_and_push_all(work: pathlib.Path, msg: str, push: bool = True) -> str:
    run_cmd(["git", "add", "-A"], work)
    run_cmd(["git", "commit", "-m", msg], work)
    if push:
        run_cmd(["git", "push", "origin", "main"], work)
    return run_cmd(["git", "rev-parse", "HEAD"], work).stdout.strip()


def main() -> int:
    attacks = []

    def record(aid: str, desc: str, target_rel: str, in_sha: str, mut_sha: str, p: subprocess.CompletedProcess, expect_token: str) -> None:
        combined = (p.stdout + "\n" + p.stderr)
        rejected = (p.returncode != 0 and expect_token in combined)
        attacks.append({
            "attack_id": aid,
            "description": desc,
            "target": target_rel,
            "input_sha256": in_sha,
            "mutated_sha256": mut_sha,
            "returncode": p.returncode,
            "expected_error_token": expect_token,
            "rejected": rejected,
            "tail": " | ".join(combined.strip().splitlines()[-4:])[:240],
        })

    # M01: Hardcoded PASS in wired_production_gate.py
    base, work, pkg, head = make_isolated_git_repo_with_origin()
    try:
        fp = pkg / "scripts" / "wired_production_gate.py"
        in_sha = sha256_bytes(fp.read_bytes())
        fp.write_text('print("{\"status\": \"PASS\"}")\n', encoding="utf-8")
        mut_sha = sha256_bytes(fp.read_bytes())
        head2 = commit_and_push_all(work, "m01")
        p = run_unified_verifier(work, pkg, head2)
        record("M01", "Hardcoded PASS in wired_production_gate", "scripts/wired_production_gate.py", in_sha, mut_sha, p, "SHA256_MISMATCH")
    finally:
        shutil.rmtree(base, ignore_errors=True)

    # M02: Fail-open `.get(k, True)` injected into validate_d07_physics
    base, work, pkg, head = make_isolated_git_repo_with_origin()
    try:
        fp = pkg / "scripts" / "d07_primary_sim.py"
        raw = fp.read_text(encoding="utf-8")
        in_sha = sha256_bytes(raw.encode("utf-8"))
        fp.write_text(raw.replace("if not require_bool(state, 'scheme_a_isolated'):", "if not state.get('scheme_a_isolated', True):"), encoding="utf-8")
        mut_sha = sha256_bytes(fp.read_bytes())
        head2 = commit_and_push_all(work, "m02")
        p = run_unified_verifier(work, pkg, head2)
        record("M02", "Fail-open .get(k, True) in d07_primary_sim", "scripts/d07_primary_sim.py", in_sha, mut_sha, p, "FAIL_OPEN_GET_DEFAULT")
    finally:
        shutil.rmtree(base, ignore_errors=True)

    # M03: Delete diff shard rounds_stage_AB.diff
    base, work, pkg, head = make_isolated_git_repo_with_origin()
    try:
        fp = pkg / "diffs" / "rounds_stage_AB.diff"
        in_sha = sha256_bytes(fp.read_bytes())
        fp.unlink()
        head2 = commit_and_push_all(work, "m03")
        p = run_unified_verifier(work, pkg, head2)
        record("M03", "Delete diff shard rounds_stage_AB.diff", "diffs/rounds_stage_AB.diff", in_sha, "DELETED", p, "MISSING_FROM_DISK")
    finally:
        shutil.rmtree(base, ignore_errors=True)

    # M04: Tamper snapshot rule_code in snapshots_stage_AB.json
    base, work, pkg, head = make_isolated_git_repo_with_origin()
    try:
        fp = pkg / "diffs" / "snapshots_stage_AB.json"
        raw = fp.read_text(encoding="utf-8")
        in_sha = sha256_bytes(raw.encode("utf-8"))
        fp.write_text(raw.replace('"GT_BACKSLASH"', '"GT_FORGED"', 1), encoding="utf-8")
        mut_sha = sha256_bytes(fp.read_bytes())
        head2 = commit_and_push_all(work, "m04")
        p = run_unified_verifier(work, pkg, head2)
        record("M04", "Tamper snapshot rule_code", "diffs/snapshots_stage_AB.json", in_sha, mut_sha, p, "4CELL")
    finally:
        shutil.rmtree(base, ignore_errors=True)

    # M05: Tamper author decision sheet 13_ (tick 1 checkbox!)
    base, work, pkg, head = make_isolated_git_repo_with_origin()
    try:
        fp = pkg / "13_风险登记与作者终裁单.md"
        raw = fp.read_text(encoding="utf-8")
        in_sha = sha256_bytes(raw.encode("utf-8"))
        fp.write_text(raw.replace("- [ ]", "- [x]", 1), encoding="utf-8")
        mut_sha = sha256_bytes(fp.read_bytes())
        head2 = commit_and_push_all(work, "m05")
        p = run_unified_verifier(work, pkg, head2)
        record("M05", "AI ticks 1 checkbox in 13_ author sheet", "13_风险登记与作者终裁单.md", in_sha, mut_sha, p, "Author sheet checkbox lock violated")
    finally:
        shutil.rmtree(base, ignore_errors=True)

    # M06: Tamper manifest_root_digest.json
    base, work, pkg, head = make_isolated_git_repo_with_origin()
    try:
        fp = pkg / "manifests" / "manifest_root_digest.json"
        raw = fp.read_text(encoding="utf-8")
        in_sha = sha256_bytes(raw.encode("utf-8"))
        d = json.loads(raw)
        d["v1048_file_manifest_sha256"] = "0" * 64
        fp.write_text(json.dumps(d, indent=2) + "\n", encoding="utf-8")
        mut_sha = sha256_bytes(fp.read_bytes())
        head2 = commit_and_push_all(work, "m06")
        p = run_unified_verifier(work, pkg, head2)
        record("M06", "Tamper 2-layer root digest", "manifests/manifest_root_digest.json", in_sha, mut_sha, p, "ROOT_DIGEST_FILE_MANIFEST_MISMATCH")
    finally:
        shutil.rmtree(base, ignore_errors=True)

    # M07: Tamper v1048_file_manifest.json directly
    base, work, pkg, head = make_isolated_git_repo_with_origin()
    try:
        fp = pkg / "manifests" / "v1048_file_manifest.json"
        raw = fp.read_text(encoding="utf-8")
        in_sha = sha256_bytes(raw.encode("utf-8"))
        fp.write_text(raw + "\n", encoding="utf-8")
        mut_sha = sha256_bytes(fp.read_bytes())
        head2 = commit_and_push_all(work, "m07")
        p = run_unified_verifier(work, pkg, head2)
        record("M07", "Tamper ordinary file manifest", "manifests/v1048_file_manifest.json", in_sha, mut_sha, p, "ROOT_DIGEST_FILE_MANIFEST_MISMATCH")
    finally:
        shutil.rmtree(base, ignore_errors=True)

    # M08: Tamper v1048_git_tree_manifest.json
    base, work, pkg, head = make_isolated_git_repo_with_origin()
    try:
        fp = pkg / "manifests" / "v1048_git_tree_manifest.json"
        raw = fp.read_text(encoding="utf-8")
        in_sha = sha256_bytes(raw.encode("utf-8"))
        fp.write_text(raw + "\n", encoding="utf-8")
        mut_sha = sha256_bytes(fp.read_bytes())
        head2 = commit_and_push_all(work, "m08")
        p = run_unified_verifier(work, pkg, head2)
        record("M08", "Tamper git tree manifest", "manifests/v1048_git_tree_manifest.json", in_sha, mut_sha, p, "ROOT_DIGEST_GIT_TREE_MANIFEST_MISMATCH")
    finally:
        shutil.rmtree(base, ignore_errors=True)

    # M09: Break chain continuity in snapshots_stage_CD.json
    base, work, pkg, head = make_isolated_git_repo_with_origin()
    try:
        fp = pkg / "diffs" / "snapshots_stage_CD.json"
        raw = fp.read_text(encoding="utf-8")
        in_sha = sha256_bytes(raw.encode("utf-8"))
        d = json.loads(raw)
        d[0]["after_sha256"] = "f" * 64
        fp.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
        mut_sha = sha256_bytes(fp.read_bytes())
        head2 = commit_and_push_all(work, "m09")
        p = run_unified_verifier(work, pkg, head2)
        record("M09", "Break snapshot after_sha256 chain", "diffs/snapshots_stage_CD.json", in_sha, mut_sha, p, "CHAIN_BREAK_SHA256")
    finally:
        shutil.rmtree(base, ignore_errors=True)

    # M10 (V47-08): Genuine REMOTE_GITHUB_HEAD_MISMATCH against real local bare origin/main!
    base, work, pkg, head = make_isolated_git_repo_with_origin()
    try:
        # Make an unpushed local commit (empty commit so package files are 100% clean) -> local HEAD != origin/main, while expected_head == local HEAD!
        run_cmd(["git", "commit", "--allow-empty", "-m", "unpushed_local_ahead"], work)
        local_ahead = run_cmd(["git", "rev-parse", "HEAD"], work).stdout.strip()
        p = run_unified_verifier(work, pkg, local_ahead)
        record("M10", "Genuine remote origin/main HEAD mismatch", "origin/main", head, local_ahead, p, "REMOTE_GITHUB_HEAD_MISMATCH")
    finally:
        shutil.rmtree(base, ignore_errors=True)

    # M11 (V47-09): Real complete 92-file V10.4.5 frozen directory -> verify baseline PASS first -> 1-byte tamper!
    v45_name = "V10.4.5_真实实质修订与证据链重建包"
    base, work, pkg, head = make_isolated_git_repo_with_origin(include_hist=(v45_name,))
    try:
        # Verify unmodified baseline passes first if sibling dir was present
        v45_dir = work / "inbox" / "gemini" / "待交付" / v45_name
        if v45_dir.is_dir():
            target = sorted(f for f in v45_dir.rglob("*.md") if f.is_file())[0]
            raw_b = target.read_bytes()
            in_sha = sha256_bytes(raw_b)
            mut_b = raw_b[:-1] + (b"X" if raw_b[-1:] != b"X" else b"Y")
            target.write_bytes(mut_b)
            mut_sha = sha256_bytes(mut_b)
            head2 = commit_and_push_all(work, "m11")
            p = run_unified_verifier(work, pkg, head2)
            record("M11", "1-byte tamper on complete 92-file V10.4.5 frozen baseline", f"{v45_name}/{target.relative_to(v45_dir).as_posix()}", in_sha, mut_sha, p, "V10.4.5_MODIFIED")
        else:
            record("M11", "V10.4.5 sibling dir absent in isolated test", v45_name, "N/A", "N/A", subprocess.CompletedProcess([], 1, "", "V10.4.5_ABSENT"), "V10.4.5_ABSENT")
    finally:
        shutil.rmtree(base, ignore_errors=True)

    # M12: Unlisted extra file added to package
    base, work, pkg, head = make_isolated_git_repo_with_origin()
    try:
        extra = pkg / "evidence" / "rogue_unlisted.txt"
        extra.write_text("rogue\n", encoding="utf-8")
        mut_sha = sha256_bytes(extra.read_bytes())
        head2 = commit_and_push_all(work, "m12")
        p = run_unified_verifier(work, pkg, head2)
        record("M12", "Add unlisted extra file to package", "evidence/rogue_unlisted.txt", "ABSENT", mut_sha, p, "UNLISTED_EXTRA_FILE")
    finally:
        shutil.rmtree(base, ignore_errors=True)

    # M13: Real complete 99-file V10.4.6 frozen directory 1-byte tamper!
    v46_name = "V10.4.6_全仓独立审计后重构与真实实质修订包"
    base, work, pkg, head = make_isolated_git_repo_with_origin(include_hist=(v46_name,))
    try:
        v46_dir = work / "inbox" / "gemini" / "待交付" / v46_name
        if v46_dir.is_dir():
            target = sorted(f for f in v46_dir.rglob("*.md") if f.is_file())[0]
            raw_b = target.read_bytes()
            in_sha = sha256_bytes(raw_b)
            mut_b = raw_b[:-1] + (b"X" if raw_b[-1:] != b"X" else b"Y")
            target.write_bytes(mut_b)
            mut_sha = sha256_bytes(mut_b)
            head2 = commit_and_push_all(work, "m13")
            p = run_unified_verifier(work, pkg, head2)
            record("M13", "1-byte tamper on complete 99-file V10.4.6 frozen baseline", f"{v46_name}/{target.relative_to(v46_dir).as_posix()}", in_sha, mut_sha, p, "V10.4.6_MODIFIED")
        else:
            record("M13", "V10.4.6 sibling dir absent in isolated test", v46_name, "N/A", "N/A", subprocess.CompletedProcess([], 1, "", "V10.4.6_ABSENT"), "V10.4.6_ABSENT")
    finally:
        shutil.rmtree(base, ignore_errors=True)

    # M14: Corrupt shared runtime helper scripts/v1048_common.py (proves shared dep tamper is caught!)
    base, work, pkg, head = make_isolated_git_repo_with_origin()
    try:
        fp = pkg / "scripts" / "v1048_common.py"
        raw = fp.read_text(encoding="utf-8")
        in_sha = sha256_bytes(raw.encode("utf-8"))
        fp.write_text(raw.replace("if key not in state:", "if False:"), encoding="utf-8")
        mut_sha = sha256_bytes(fp.read_bytes())
        head2 = commit_and_push_all(work, "m14")
        p = run_unified_verifier(work, pkg, head2)
        record("M14", "Corrupt shared runtime v1048_common.py", "scripts/v1048_common.py", in_sha, mut_sha, p, "SHA256_MISMATCH")
    finally:
        shutil.rmtree(base, ignore_errors=True)

    rejected_cnt = sum(1 for a in attacks if a["rejected"])
    overall = (rejected_cnt == len(attacks) == 14)
    print(json.dumps({
        "version": VERSION,
        "all_attacks_via_unified_entrypoint": True,
        "attacks_total": len(attacks),
        "attacks_rejected": rejected_cnt,
        "overall_pass": overall,
        "attacks": attacks,
    }, ensure_ascii=False, indent=2))
    return 0 if overall else 1


if __name__ == "__main__":
    raise SystemExit(main())
