#!/usr/bin/env python3
"""V10.4.10 Standalone Genuine Fresh-Clone Final Remote Release Driver (Closes V49-04).

Executes end-to-end post-push Final acceptance in a brand-new temporary git clone:
  1. Creates unique temporary workspace.
  2. Runs `git clone --branch main --single-branch <repo_url> <clone_dir>`.
  3. Verifies rev-parse --show-toplevel, remote -v, rev-parse HEAD, ls-remote origin refs/heads/main,
     and repo-root unrestricted `git status --porcelain`.
  4. Confirms 3-way SHA match: clone_head == remote_main_head == expected_head.
  5. Fetches or verifies commit-bound GitHub API Tree JSON (truncated=false).
  6. Executes verify_package_manifest.py INSIDE the fresh clone with clean env.
  7. Archives raw evidence outside the temp clone before cleaning up the temp clone.
  8. Fails closed (NOT_RUN / FAIL) if network, clone, remote, or API Tree is unavailable.
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from typing import Any

CANONICAL_URL = "https://github.com/r3v01nter/Cultivation-Fantasy.git"
CANONICAL_API_TREE = "https://api.github.com/repos/r3v01nter/Cultivation-Fantasy/git/trees/{sha}?recursive=1"
PKG_REL = "inbox/gemini/待交付/V10.4.10_远端终验门禁修复与作者基线澄清包"


def _utc() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _run(cmd: list[str], cwd: pathlib.Path | None = None, env: dict[str, str] | None = None) -> tuple[int, str, str]:
    p = subprocess.run(cmd, cwd=str(cwd) if cwd else None, capture_output=True, text=True, env=env)
    return p.returncode, p.stdout, p.stderr


def main() -> int:
    ap = argparse.ArgumentParser(description="V10.4.10 Genuine Fresh-Clone Final Release Runner")
    ap.add_argument("--expected-head", required=True, help="40-hex commit SHA on GitHub main")
    ap.add_argument("--repo-url", default=CANONICAL_URL)
    ap.add_argument("--api-tree-json", default=None, help="Optional pre-fetched GitHub API Tree JSON path (else fetched via HTTPS)")
    ap.add_argument("--evidence-out-dir", required=True, help="Directory outside temp clone to archive final evidence")
    ap.add_argument("--allow-local-bare-dryrun", action="store_true", help="Local bare-origin dry-run only; never production FINAL_PASS")
    args = ap.parse_args()

    out_dir = pathlib.Path(args.evidence_out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    started = _utc()
    tmp_root = pathlib.Path(tempfile.mkdtemp(prefix="v10410_fresh_clone_"))
    clone_dir = tmp_root / "repo"

    try:
        clone_cmd = ["git", "clone", "--branch", "main", "--single-branch", args.repo_url, str(clone_dir)]
        rc_cl, out_cl, err_cl = _run(clone_cmd)
        if rc_cl != 0:
            fail = {"status": "NOT_RUN", "reason": "GIT_CLONE_FAILED", "clone_cmd": clone_cmd, "exit_code": rc_cl, "stderr": err_cl[:400], "overall_pass": False}
            (out_dir / "final_runner_result.json").write_text(json.dumps(fail, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(json.dumps(fail, ensure_ascii=False))
            return 1

        rc_top, out_top, _ = _run(["git", "rev-parse", "--show-toplevel"], cwd=clone_dir)
        rc_rem, out_rem, _ = _run(["git", "remote", "-v"], cwd=clone_dir)
        rc_hd, out_hd, _ = _run(["git", "rev-parse", "HEAD"], cwd=clone_dir)
        rc_lsr, out_lsr, _ = _run(["git", "ls-remote", "origin", "refs/heads/main"], cwd=clone_dir)
        rc_st, out_st, _ = _run(["git", "-c", "core.quotepath=false", "status", "--porcelain"], cwd=clone_dir)

        clone_head = out_hd.strip() if rc_hd == 0 else ""
        remote_main = out_lsr.strip().split()[0] if (rc_lsr == 0 and out_lsr.strip()) else ""
        fetch_url = ""
        for line in out_rem.splitlines():
            parts = line.strip().split()
            if len(parts) >= 3 and parts[0] == "origin" and parts[2] == "(fetch)":
                fetch_url = parts[1]
                break

        api_tree_file = out_dir / "github_api_tree_fetched.json"
        if args.api_tree_json:
            shutil.copy2(pathlib.Path(args.api_tree_json).resolve(), api_tree_file)
        else:
            req = urllib.request.Request(
                CANONICAL_API_TREE.format(sha=args.expected_head),
                headers={"Accept": "application/vnd.github+json", "User-Agent": "V10.4.10-Final-Runner"},
            )
            token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
            if token:
                req.add_header("Authorization", f"Bearer {token}")
            try:
                with urllib.request.urlopen(req, timeout=30) as resp:
                    api_bytes = resp.read()
                api_obj = json.loads(api_bytes.decode("utf-8"))
                api_obj["commit_sha"] = args.expected_head
                api_tree_file.write_text(json.dumps(api_obj, ensure_ascii=False), encoding="utf-8")
            except Exception as exc:
                fail = {"status": "NOT_RUN", "reason": f"GITHUB_API_TREE_FETCH_FAILED:{exc}", "overall_pass": False}
                (out_dir / "final_runner_result.json").write_text(json.dumps(fail, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                print(json.dumps(fail, ensure_ascii=False))
                return 1

        proof_file = out_dir / "fresh_clone_proof.json"
        proof = {
            "clone_command": clone_cmd,
            "clone_exit_code": rc_cl,
            "clone_toplevel": out_top.strip(),
            "clone_head": clone_head,
            "remote_main_head": remote_main,
            "expected_head": args.expected_head,
            "origin_fetch_url": fetch_url,
            "repo_root_porcelain_empty": (rc_st == 0 and out_st.strip() == ""),
            "started_at_utc": started,
            "finished_at_utc": _utc(),
        }
        proof_file.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        # Run unified entrypoint INSIDE the fresh clone with clean env
        vpm = clone_dir / PKG_REL / "scripts" / "verify_package_manifest.py"
        clean_env = {"PATH": os.environ.get("PATH", ""), "HOME": os.environ.get("HOME", ""), "LANG": "C.UTF-8"}
        vpm_cmd = [
            sys.executable, "-B", str(vpm),
            "--pkg-dir", str(clone_dir / PKG_REL),
            "--repo-root", str(clone_dir),
            "--final-remote-release",
            "--expected-head", args.expected_head,
            "--github-api-tree-json", str(api_tree_file),
            "--fresh-clone-proof-json", str(proof_file),
            "--json",
        ]
        if args.allow_local_bare_dryrun:
            vpm_cmd.append("--allow-local-bare-dryrun")

        rc_vpm, out_vpm, err_vpm = _run(vpm_cmd, cwd=clone_dir, env=clean_env)
        (out_dir / "final_verify_stdout.json").write_text(out_vpm, encoding="utf-8")
        (out_dir / "final_verify_stderr.log").write_text(err_vpm, encoding="utf-8")
        print(out_vpm)
        return rc_vpm
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
