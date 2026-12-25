#!/usr/bin/env python3
"""V10.4.9 Real-System Mutation Attacks M01..M14 via Unified Entrypoint.

Closes V48-07 & V48-08:
- M11 (V10.4.5, 92 files) and M13 (V10.4.6, 99 files) enforce strict preconditions:
  1. Historical directory MUST exist with exact 92/99 file count, exact path set,
     and 100% SHA-256 match against historical_frozen_baselines.json; missing
     precondition IMMEDIATELY FAILS the test (never fabricated as rejection).
  2. Unified entrypoint (verify_package_manifest.py) MUST PASS on the unmodified
     historical baseline FIRST (baseline_first_pass=True).
  3. Flip EXACT 1 BYTE on 1 target file, recording offset, old_byte, new_byte,
     before_sha256, after_sha256, and proving ONLY 1 file's hash changed.
  4. Re-run the exact same unified entrypoint and assert exact error code
     (`V10.4.5_MODIFIED` / `V10.4.6_MODIFIED`).
- All 14 mutations verify exact structured error codes (not merely rc != 0).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
from typing import Any

HIST_DIRS = {
    "V10.4.5": ("V10.4.5_真实实质修订与证据链重建包", 92),
    "V10.4.6": ("V10.4.6_全仓独立审计后重构与真实实质修订包", 99),
    "V10.4.7": ("V10.4.7_真实行为证据闭环与324轮实质修订终审包", 100),
    "V10.4.8": ("V10.4.8_真实生产状态与324轮逐轮终审包", 100),
}


def _sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _git(cmd: list[str], cwd: pathlib.Path) -> str:
    p = subprocess.run(["git", "-c", "core.quotepath=false"] + cmd, cwd=str(cwd), capture_output=True, text=True, check=True)
    return p.stdout.strip()


def _init_isolated_repo(pkg_dir: pathlib.Path, repo_root: pathlib.Path, tmp_root: pathlib.Path) -> tuple[pathlib.Path, pathlib.Path, str]:
    """Copy V10.4.5..V10.4.9 into an isolated Git repo and commit cleanly."""
    iso_repo = tmp_root / "repo"
    delivery = iso_repo / "inbox" / "gemini" / "待交付"
    delivery.mkdir(parents=True, exist_ok=True)
    parent_dir = pkg_dir.parent
    for _ver, (dname, _cnt) in HIST_DIRS.items():
        src = parent_dir / dname
        if not src.is_dir():
            src = repo_root / "inbox" / "gemini" / "待交付" / dname
        if src.is_dir():
            shutil.copytree(src, delivery / dname)
    iso_pkg = delivery / pkg_dir.name
    shutil.copytree(pkg_dir, iso_pkg)
    _git(["init", "-b", "main"], iso_repo)
    _git(["config", "user.email", "v1049-mut@local"], iso_repo)
    _git(["config", "user.name", "V1049MutTest"], iso_repo)
    _git(["add", "."], iso_repo)
    _git(["commit", "-m", "baseline"], iso_repo)
    head = _git(["rev-parse", "HEAD"], iso_repo)
    return iso_repo, iso_pkg, head


def _run_unified(iso_repo: pathlib.Path, iso_pkg: pathlib.Path, extra_args: list[str] | None = None) -> tuple[int, dict[str, Any] | None, str]:
    cmd = [
        sys.executable, "-B", str(iso_pkg / "scripts" / "verify_package_manifest.py"),
        "--pkg-dir", str(iso_pkg), "--repo-root", str(iso_repo),
        "--staging-prepush-only", "--skip-mutations", "--json",
    ]
    if extra_args:
        cmd = [
            sys.executable, "-B", str(iso_pkg / "scripts" / "verify_package_manifest.py"),
            "--pkg-dir", str(iso_pkg), "--repo-root", str(iso_repo),
            "--skip-mutations", "--json",
        ] + extra_args
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    p = subprocess.run(cmd, cwd=str(iso_pkg), capture_output=True, text=True, env=env, timeout=120)
    parsed = None
    try:
        parsed = json.loads(p.stdout.strip())
    except Exception:
        parsed = None
    return p.returncode, parsed, p.stdout + "\n" + p.stderr


def _has_error_token(parsed: dict[str, Any] | None, raw: str, token: str) -> bool:
    if isinstance(parsed, dict):
        errs = parsed.get("errors", [])
        if any(token in str(e) for e in errs):
            return True
    return token in raw


def _run_historical_1byte_attack(
    mid: str,
    ver: str,
    expected_token: str,
    pkg_dir: pathlib.Path,
    repo_root: pathlib.Path,
) -> dict[str, Any]:
    dname, expected_count = HIST_DIRS[ver]
    baselines = json.loads((pkg_dir / "evidence" / "historical_frozen_baselines.json").read_text(encoding="utf-8"))
    if ver not in baselines:
        return {"id": mid, "passed": False, "precondition_failed": True, "reason": f"{ver} missing in baseline JSON"}
    exp_files: dict[str, str] = baselines[ver]["files"]

    with tempfile.TemporaryDirectory(prefix=f"v1049_{mid}_") as td:
        iso_repo, iso_pkg, _head = _init_isolated_repo(pkg_dir, repo_root, pathlib.Path(td))
        hist_dir = iso_repo / "inbox" / "gemini" / "待交付" / dname
        if not hist_dir.is_dir():
            return {"id": mid, "passed": False, "precondition_failed": True, "reason": f"{dname} directory missing"}

        # 1. Strict precondition verification: exact count, exact path set, 100% SHA-256 match
        actual_before = {
            p.relative_to(hist_dir).as_posix(): _sha256(p.read_bytes())
            for p in sorted(hist_dir.rglob("*")) if p.is_file()
        }
        if len(actual_before) != expected_count or actual_before != exp_files:
            return {
                "id": mid, "passed": False, "precondition_failed": True,
                "reason": f"Precondition hash/count mismatch: got {len(actual_before)}, expected {expected_count}",
            }

        # 2. Baseline-FIRST unified verifier run -> MUST PASS!
        rc_base, parsed_base, raw_base = _run_unified(iso_repo, iso_pkg)
        base_ok = (
            rc_base == 0
            and isinstance(parsed_base, dict)
            and parsed_base.get("staging_local_pass") is True
            and parsed_base.get("checks", {}).get("historical_baselines") is True
        )
        if not base_ok:
            return {
                "id": mid, "passed": False, "baseline_first_pass": False,
                "reason": f"Unmodified baseline failed unified verifier: rc={rc_base}, errs={parsed_base.get('errors') if parsed_base else raw_base[:160]}",
            }

        # 3. Exact 1-BYTE flip on 1 target file
        target_rel = sorted(k for k in actual_before if k.endswith(".md"))[0]
        target_p = hist_dir / target_rel
        orig_bytes = target_p.read_bytes()
        offset = min(10, len(orig_bytes) - 1)
        old_b = orig_bytes[offset]
        new_b = old_b ^ 0x01
        mut_bytes = bytearray(orig_bytes)
        mut_bytes[offset] = new_b
        target_p.write_bytes(bytes(mut_bytes))

        actual_after = {
            p.relative_to(hist_dir).as_posix(): _sha256(p.read_bytes())
            for p in sorted(hist_dir.rglob("*")) if p.is_file()
        }
        changed_files = [k for k in actual_before if actual_before[k] != actual_after.get(k)]
        single_file_changed = (changed_files == [target_rel])

        # 4. Re-run EXACT SAME unified verifier -> MUST reject with exact token!
        rc_mut, parsed_mut, raw_mut = _run_unified(iso_repo, iso_pkg)
        tok_hit = _has_error_token(parsed_mut, raw_mut, expected_token)
        passed = base_ok and single_file_changed and (rc_mut != 0) and tok_hit

        return {
            "id": mid,
            "target_version": ver,
            "file_count_verified": expected_count,
            "precondition_failed": False,
            "baseline_first_pass": base_ok,
            "baseline_rc": rc_base,
            "mutation_target_file": target_rel,
            "byte_offset": offset,
            "old_byte_hex": f"0x{old_b:02x}",
            "new_byte_hex": f"0x{new_b:02x}",
            "before_sha256": actual_before[target_rel],
            "after_sha256": actual_after[target_rel],
            "changed_files_count": len(changed_files),
            "mutated_rc": rc_mut,
            "expected_error_code": expected_token,
            "observed_errors": parsed_mut.get("errors", []) if isinstance(parsed_mut, dict) else [],
            "passed": passed,
        }


def run_all_mutations(pkg_dir: pathlib.Path, repo_root: pathlib.Path) -> dict[str, Any]:
    results: list[dict[str, Any]] = []

    def _run_case(mid: str, desc: str, expected_token: str, mutator, extra_args: list[str] | None = None) -> dict[str, Any]:
        with tempfile.TemporaryDirectory(prefix=f"v1049_{mid}_") as td:
            iso_repo, iso_pkg, head = _init_isolated_repo(pkg_dir, repo_root, pathlib.Path(td))
            mutator(iso_repo, iso_pkg, head)
            rc, parsed, raw = _run_unified(iso_repo, iso_pkg, extra_args=extra_args)
            tok_hit = _has_error_token(parsed, raw, expected_token)
            return {
                "id": mid,
                "desc": desc,
                "mutated_rc": rc,
                "expected_error_code": expected_token,
                "observed_errors": parsed.get("errors", []) if isinstance(parsed, dict) else [],
                "passed": (rc != 0 and tok_hit),
            }

    # M01: Inject hardcoded PASS into substantive_audit_evaluator.py
    def m01(_r, p, _h):
        f = p / "scripts" / "substantive_audit_evaluator.py"
        f.write_text(f.read_text(encoding="utf-8") + "\n# HARDCODED_PASS\n", encoding="utf-8")
    results.append(_run_case("M01", "Inject hardcoded PASS in evaluator", "HARDCODED_PASS_DETECTED", m01))

    # M02: Break primary_round_tests.py (skipped/failing subprocess)
    def m02(_r, p, _h):
        f = p / "tests" / "primary_round_tests.py"
        f.write_text("import sys; sys.exit(1)\n", encoding="utf-8")
    results.append(_run_case("M02", "Break primary_round_tests subprocess", "PRIMARY_REPLAY_FAILED", m02))

    # M03: Delete a required diff shard
    def m03(_r, p, _h):
        (p / "diffs" / "rounds_stage_AB.diff").unlink()
    results.append(_run_case("M03", "Delete required diff shard AB", "DIFF_SHARD_SHA_MISMATCH", m03))

    # M04: Corrupt 1 byte in a tracked script (manifest SHA-256 mismatch)
    def m04(_r, p, _h):
        f = p / "scripts" / "d07_config.json"
        f.write_text(f.read_text(encoding="utf-8") + " ", encoding="utf-8")
    results.append(_run_case("M04", "Corrupt d07_config.json SHA-256", "MF_SHA256", m04))

    # M05: Tamper author gate checkbox (`- [ ]` -> `- [x]`)
    def m05(_r, p, _h):
        f = p / "13_风险登记与作者终裁单.md"
        txt = f.read_text(encoding="utf-8").replace("- [ ]", "- [x]", 1)
        f.write_text(txt, encoding="utf-8")
    results.append(_run_case("M05", "Tamper author gate checkbox", "AUTHOR_GATE_TAMPERED", m05))

    # M06: Corrupt core9 emitter stdout to non-JSON
    def m06(_r, p, _h):
        f = p / "scripts" / "d07_primary_sim.py"
        f.write_text("print('FORGED_NON_JSON_STDOUT')\n", encoding="utf-8")
    results.append(_run_case("M06", "Forge non-JSON stdout in core9 script", "SOURCE_UNAVAILABLE", m06))

    # M07: Wrong expected HEAD in staging
    def m07(_r, _p, _h):
        pass
    results.append(_run_case("M07", "Wrong expected HEAD SHA", "EXPECTED_HEAD_MISMATCH", m07, extra_args=["--staging-prepush-only", "--expected-head", "0" * 40]))

    # M08: Dirty worktree (uncommitted edit)
    def m08(_r, p, _h):
        f = p / "00_总执行摘要与最终签收边界.md"
        f.write_text(f.read_text(encoding="utf-8") + "\ndirty\n", encoding="utf-8")
    results.append(_run_case("M08", "Dirty worktree uncommitted change", "DIRTY_WORKTREE", m08))

    # M09: FINAL_REMOTE_RELEASE without origin remote -> must reject REMOTE_HEAD_UNVERIFIED
    def m09(_r, _p, _h):
        pass
    results.append(_run_case("M09", "FINAL mode without remote origin", "REMOTE_HEAD_UNVERIFIED", m09, extra_args=["--final-remote-release", "--expected-head", "1" * 40]))

    # M10: Corrupt snapshot shard JSON -> independent reviewer fails
    def m10(_r, p, _h):
        f = p / "diffs" / "snapshots_stage_KL.json"
        f.write_text("[]\n", encoding="utf-8")
    results.append(_run_case("M10", "Truncate snapshot shard KL", "INDEPENDENT_REVIEW_FAILED", m10))

    # M11: Complete 92-file V10.4.5 baseline-first PASS -> exact 1-byte flip -> V10.4.5_MODIFIED
    results.append(_run_historical_1byte_attack("M11", "V10.4.5", "V10.4.5_MODIFIED", pkg_dir, repo_root))

    # M12: Unlisted extra file dropped into package
    def m12(_r, p, _h):
        (p / "rogue_unlisted.txt").write_text("rogue\n", encoding="utf-8")
    results.append(_run_case("M12", "Drop unlisted rogue file into package", "MF_EXTRA_DISK", m12))

    # M13: Complete 99-file V10.4.6 baseline-first PASS -> exact 1-byte flip -> V10.4.6_MODIFIED
    results.append(_run_historical_1byte_attack("M13", "V10.4.6", "V10.4.6_MODIFIED", pkg_dir, repo_root))

    # M14: Inject dynamic eval() into a production script -> repo consistency scanner catches conflict
    def m14(_r, p, _h):
        f = p / "scripts" / "calendar_age_audit.py"
        f.write_text(f.read_text(encoding="utf-8") + "\n_x = eval('1+1')\n", encoding="utf-8")
    results.append(_run_case("M14", "Inject dynamic eval() in prod script", "RS_CONF0", m14))

    passed_count = sum(1 for r in results if r["passed"])
    return {
        "schema_version": "V10.4.9",
        "evidence_type": "LIVE_REAL_SYSTEM_MUTATION_ATTACKS",
        "total_attacks": len(results),
        "passed_count": passed_count,
        "all_passed": (passed_count == 14),
        "results": results,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="V10.4.9 Real-System Mutation Attacks M01..M14")
    ap.add_argument("--pkg-dir", default=str(pathlib.Path(__file__).resolve().parent.parent))
    ap.add_argument("--repo-root", required=True)
    ap.add_argument("--write-out", default=None)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    res = run_all_mutations(pathlib.Path(args.pkg_dir).resolve(), pathlib.Path(args.repo_root).resolve())
    if args.write_out:
        pathlib.Path(args.write_out).write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"Real-System Mutations: {res['passed_count']}/{res['total_attacks']} REJECTED WITH EXACT ERROR CODES")
    return 0 if res["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
