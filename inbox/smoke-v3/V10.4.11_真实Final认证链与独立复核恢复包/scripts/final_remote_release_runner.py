#!/usr/bin/env python3
"""V10.4.11 Authoritative Final Remote Release Runner (V410-01, V410-02, V410-05, V410-06, V410-07).
- Sole public entrypoint allowed to produce FINAL_REMOTE_RELEASE_PASS.
- Uses secure non-interactive AuthContext (temporary GIT_ASKPASS + GIT_TERMINAL_PROMPT=0; zero token in URL/CLI/logs).
- Performs two-step GitHub Commit API -> Git Trees API verification (strict truncated===False).
- Passes ephemeral HMAC-SHA256 in-process RunnerAttestation directly to verify_package_manifest.run_final_release_in_process().
- Archives ALL raw command/API/verifier evidence strictly OUTSIDE the cloned worktree.
"""
import argparse
import json
import os
import pathlib
import platform
import secrets
import shutil
import stat
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from typing import Dict, List, Optional, Tuple

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from production_collectors import EvidenceRecorder
from v10411_common import (
    EXPECTED_BRANCH,
    EXPECTED_HTTPS_URL,
    EXPECTED_REPO_OWNER,
    EXPECTED_REPO_NAME,
    EXPECTED_REPO_SLUG,
    PACKAGE_DIR_NAME,
    VERSION,
    build_safe_subprocess_env,
    is_hex40,
    redact_secret,
    sha256_bytes,
    utc_now_iso,
)
from verify_package_manifest import issue_runner_attestation, run_final_release_in_process


class AuthContext:
    """Non-interactive Git + GitHub API auth context using temporary GIT_ASKPASS (never puts token in URL/args/logs)."""

    def __init__(self, token: Optional[str] = None, allow_credential_helper: bool = True):
        self.token = (token or "").strip()
        self.allow_credential_helper = allow_credential_helper
        self._askpass_dir: Optional[pathlib.Path] = None
        self.askpass_path: Optional[pathlib.Path] = None
        self.auth_mode = "NONE"

    def __enter__(self) -> "AuthContext":
        if self.token:
            self.auth_mode = "TEMP_GIT_ASKPASS_TOKEN"
            self._askpass_dir = pathlib.Path(tempfile.mkdtemp(prefix="v10411_askpass_"))
            if platform.system().lower().startswith("win"):
                self.askpass_path = self._askpass_dir / "git_askpass.cmd"
                script = (
                    "@echo off\r\n"
                    'echo %* | findstr /I "Username" >nul\r\n'
                    "if %errorlevel%==0 (\r\n"
                    "  echo x-access-token\r\n"
                    ") else (\r\n"
                    "  echo %_V10411_ASKPASS_TOKEN%\r\n"
                    ")\r\n"
                )
                self.askpass_path.write_bytes(script.encode("utf-8"))
            else:
                self.askpass_path = self._askpass_dir / "git_askpass.sh"
                script = (
                    "#!/bin/sh\n"
                    'case "$1" in\n'
                    "  *Username*|*username*) printf '%s\\n' 'x-access-token' ;;\n"
                    "  *) printf '%s\\n' \"$_V10411_ASKPASS_TOKEN\" ;;\n"
                    "esac\n"
                )
                self.askpass_path.write_bytes(script.encode("utf-8"))
                os.chmod(self.askpass_path, stat.S_IRUSR | stat.S_IWUSR | stat.S_IXUSR)
        elif self.allow_credential_helper:
            self.auth_mode = "SYSTEM_CREDENTIAL_HELPER"
        else:
            self.auth_mode = "NO_CREDENTIALS"
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        if self._askpass_dir and self._askpass_dir.exists():
            shutil.rmtree(self._askpass_dir, ignore_errors=True)

    def git_env(self) -> Dict[str, str]:
        extra: Dict[str, str] = {"GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"}
        if self.token and self.askpass_path:
            extra["GIT_ASKPASS"] = str(self.askpass_path)
            extra["GIT_CONFIG_COUNT"] = "1"
            extra["GIT_CONFIG_KEY_0"] = "credential.helper"
            extra["GIT_CONFIG_VALUE_0"] = ""
            extra["_V10411_ASKPASS_TOKEN"] = self.token
        elif not self.allow_credential_helper:
            extra["GIT_CONFIG_COUNT"] = "1"
            extra["GIT_CONFIG_KEY_0"] = "credential.helper"
            extra["GIT_CONFIG_VALUE_0"] = ""
        return build_safe_subprocess_env(extra=extra, allow_git_prompt=False)

    def api_headers(self) -> Dict[str, str]:
        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": "V10.4.11-Final-Remote-Release-Runner",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers


def classify_git_auth_error(stderr: str) -> str:
    low = (stderr or "").lower()
    if "authentication failed" in low or "invalid username or password" in low or "401" in low or "403" in low:
        return "AUTH_FAILED"
    if "could not read username" in low or "terminal prompts disabled" in low or "repository not found" in low:
        return "AUTH_REQUIRED"
    return "GIT_CLONE_FAILED"


def fetch_github_commit_and_tree(
    expected_head: str,
    auth: AuthContext,
    owner: str = EXPECTED_REPO_OWNER,
    repo: str = EXPECTED_REPO_NAME,
) -> Tuple[dict, dict, dict]:
    """Two-step GitHub Commit API -> Git Trees API fetch with cryptographic raw-bytes envelope."""
    commit_url = f"https://api.github.com/repos/{owner}/{repo}/commits/{expected_head}"
    req1 = urllib.request.Request(commit_url, headers=auth.api_headers())
    with urllib.request.urlopen(req1, timeout=30) as r1:
        c_raw = r1.read()
        c_status = r1.status
    c_obj = json.loads(c_raw.decode("utf-8"))
    if c_obj.get("sha") != expected_head:
        raise RuntimeError(f"COMMIT_API_SHA_MISMATCH:{c_obj.get('sha')}!={expected_head}")
    tree_sha = str(c_obj.get("commit", {}).get("tree", {}).get("sha", ""))
    if not is_hex40(tree_sha):
        raise RuntimeError(f"COMMIT_API_MISSING_TREE_SHA:{tree_sha}")

    tree_url = f"https://api.github.com/repos/{owner}/{repo}/git/trees/{tree_sha}?recursive=1"
    req2 = urllib.request.Request(tree_url, headers=auth.api_headers())
    with urllib.request.urlopen(req2, timeout=30) as r2:
        t_raw = r2.read()
        t_status = r2.status
    t_obj = json.loads(t_raw.decode("utf-8"))

    envelope = {
        "commit_request_url": commit_url,
        "commit_http_status": c_status,
        "commit_api_raw_sha256": sha256_bytes(c_raw),
        "request_url": tree_url,
        "http_status": t_status,
        "expected_commit_sha": expected_head,
        "expected_tree_sha": tree_sha,
        "raw_response_sha256": sha256_bytes(t_raw),
    }
    return c_obj, t_obj, envelope


def _build_local_bare_synthetic_tree(clone_dir: pathlib.Path, expected_head: str) -> Tuple[dict, dict]:
    """Build local-bare dry-run git ls-tree structure matching GitHub Trees API shape."""
    p = subprocess.run(["git", "-c", "core.quotepath=false", "ls-tree", "-r", expected_head], cwd=str(clone_dir), capture_output=True, text=True, check=True)
    tp = subprocess.run(["git", "rev-parse", f"{expected_head}^{{tree}}"], cwd=str(clone_dir), capture_output=True, text=True, check=True)
    tree_sha = tp.stdout.strip()
    entries = []
    for line in p.stdout.splitlines():
        if not line.strip():
            continue
        meta, path = line.split("	", 1)
        mode, typ, sha = meta.split(" ")
        entries.append({"path": path, "mode": mode, "type": typ, "sha": sha})
    tree_obj = {"sha": tree_sha, "truncated": False, "tree": entries}
    raw = json.dumps(tree_obj, sort_keys=True).encode("utf-8")
    env = {
        "commit_request_url": f"local-bare://commits/{expected_head}",
        "commit_http_status": 200,
        "commit_api_raw_sha256": sha256_bytes(expected_head.encode("utf-8")),
        "request_url": f"local-bare://git/trees/{tree_sha}?recursive=1",
        "http_status": 200,
        "expected_commit_sha": expected_head,
        "expected_tree_sha": tree_sha,
        "raw_response_sha256": sha256_bytes(raw),
    }
    return tree_obj, env


def run_final_release(
    expected_head: str,
    evidence_out_dir: pathlib.Path,
    repo_url: str = EXPECTED_HTTPS_URL,
    pkg_rel_path: str = f"inbox/gemini/待交付/{PACKAGE_DIR_NAME}",
    allow_local_bare_dryrun: bool = False,
    token_override: Optional[str] = None,
    allow_credential_helper: bool = True,
) -> Dict[str, object]:
    ev_dir = evidence_out_dir.resolve()
    ev_dir.mkdir(parents=True, exist_ok=True)
    token = token_override if token_override is not None else (os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or "")
    recorder = EvidenceRecorder(secrets=[token] if token else [])
    run_id = secrets.token_hex(16)
    clone_parent = pathlib.Path(tempfile.mkdtemp(prefix="v10411_fresh_clone_"))
    clone_dir = clone_parent / "repo"

    # V410-07: Guarantee evidence_out_dir is strictly OUTSIDE clone_dir
    try:
        ev_dir.relative_to(clone_parent.resolve())
        raise RuntimeError("EVIDENCE_DIR_MUST_BE_OUTSIDE_CLONE")
    except ValueError:
        pass

    try:
        with AuthContext(token=token, allow_credential_helper=allow_credential_helper) as auth:
            git_env = auth.git_env()
            clone_cmd = ["git", "clone", "--branch", EXPECTED_BRANCH, "--single-branch", repo_url, str(clone_dir)]
            clone_p = recorder.run("git_fresh_clone", clone_cmd, cwd=clone_parent, env=git_env, timeout=180)
            if clone_p.returncode != 0:
                code = classify_git_auth_error(clone_p.stderr)
                fail_res = {
                    "schema_version": VERSION,
                    "run_id": run_id,
                    "auth_mode": auth.auth_mode,
                    "error_code": code,
                    "overall_pass": False,
                    "clean_clone_verified": False,
                    "stderr_redacted": redact_secret(clone_p.stderr, [token]),
                }
                (ev_dir / "final_summary.json").write_text(json.dumps(fail_res, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                (ev_dir / "raw_command_evidence.json").write_text(json.dumps(recorder.to_dict(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                return fail_res

            head_p = recorder.run("clone_rev_parse_head", ["git", "rev-parse", "HEAD"], cwd=clone_dir, env=git_env)
            ls_p = recorder.run("clone_ls_remote", ["git", "ls-remote", "origin", f"refs/heads/{EXPECTED_BRANCH}"], cwd=clone_dir, env=git_env)
            st_p = recorder.run("clone_initial_status", ["git", "status", "--porcelain"], cwd=clone_dir, env=git_env)
            clone_head = head_p.stdout.strip()
            ls_sha = ls_p.stdout.strip().split()[0] if ls_p.returncode == 0 and ls_p.stdout.strip() else ""

            is_real_gh = not allow_local_bare_dryrun
            if is_real_gh:
                try:
                    c_obj, api_tree, api_env = fetch_github_commit_and_tree(expected_head, auth)
                    (ev_dir / "github_commit_api.json").write_text(json.dumps(c_obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                except urllib.error.HTTPError as he:
                    code = "AUTH_FAILED" if he.code in (401, 403) else f"GITHUB_API_HTTP_{he.code}"
                    fail_res = {"schema_version": VERSION, "run_id": run_id, "error_code": code, "overall_pass": False, "clean_clone_verified": False}
                    (ev_dir / "final_summary.json").write_text(json.dumps(fail_res, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                    return fail_res
            else:
                api_tree, api_env = _build_local_bare_synthetic_tree(clone_dir, expected_head)

            (ev_dir / "github_api_tree.json").write_text(json.dumps(api_tree, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            (ev_dir / "github_api_envelope.json").write_text(json.dumps(api_env, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

            attestation = issue_runner_attestation({
                "schema_version": VERSION,
                "run_id": run_id,
                "created_utc": utc_now_iso(),
                "auth_mode": auth.auth_mode,
                "is_real_github_remote": is_real_gh,
                "expected_head": expected_head,
                "clone_target_url": repo_url,
                "clone_command": clone_cmd,
                "clone_toplevel": str(clone_dir.resolve()),
                "clone_exit_code": clone_p.returncode,
                "clone_head": clone_head,
                "ls_remote_sha": ls_sha,
                "ls_remote_raw_sha256": sha256_bytes(ls_p.stdout.encode("utf-8")),
                "root_status_sha256": sha256_bytes(st_p.stdout.encode("utf-8")),
                "commit_api_raw_sha256": api_env["commit_api_raw_sha256"],
                "tree_sha": api_env["expected_tree_sha"],
                "tree_api_raw_sha256": api_env["raw_response_sha256"],
            })
            (ev_dir / "runner_attestation_proof.json").write_text(json.dumps(attestation, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

            pkg_dir = clone_dir / pkg_rel_path
            history_root = pkg_dir.parent
            summary = run_final_release_in_process(
                pkg_dir=pkg_dir,
                repo_root=clone_dir,
                history_root=history_root,
                expected_head=expected_head,
                runner_attestation=attestation,
                api_tree_data=api_tree,
                api_envelope=api_env,
                recorder=recorder,
                git_env=git_env,
                allow_local_bare_dryrun=allow_local_bare_dryrun,
            )

            # Verify clone worktree remained 100% clean after run (nothing written inside clone!)
            post_st = recorder.run("post_run_clone_status", ["git", "status", "--porcelain"], cwd=clone_dir, env=git_env)
            summary["clone_worktree_remained_clean_after_run"] = (post_st.returncode == 0 and post_st.stdout.strip() == "")
            summary["evidence_archived_outside_clone"] = True
            summary["auth_mode"] = auth.auth_mode
            summary["run_id"] = run_id

            (ev_dir / "final_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            (ev_dir / "raw_command_evidence.json").write_text(json.dumps(recorder.to_dict(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

            archived = sorted(p.name for p in ev_dir.iterdir() if p.is_file())
            ev_manifest = {
                "schema_version": VERSION,
                "run_id": run_id,
                "generated_utc": utc_now_iso(),
                "archived_files": {
                    fn: {"sha256": sha256_bytes((ev_dir / fn).read_bytes()), "size": (ev_dir / fn).stat().st_size}
                    for fn in archived
                },
            }
            (ev_dir / "final_evidence_manifest.json").write_text(json.dumps(ev_manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            summary["archived_file_count"] = len(archived) + 1
            (ev_dir / "final_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            return summary
    finally:
        shutil.rmtree(clone_parent, ignore_errors=True)


def main() -> int:
    ap = argparse.ArgumentParser(description="V10.4.11 Authoritative Final Remote Release Runner")
    ap.add_argument("--expected-head", required=True)
    ap.add_argument("--evidence-out-dir", required=True)
    ap.add_argument("--repo-url", default=EXPECTED_HTTPS_URL)
    ap.add_argument("--pkg-rel-path", default=f"inbox/gemini/待交付/{PACKAGE_DIR_NAME}")
    ap.add_argument("--allow-local-bare-dryrun", action="store_true")
    args = ap.parse_args()
    res = run_final_release(
        expected_head=args.expected_head,
        evidence_out_dir=pathlib.Path(args.evidence_out_dir),
        repo_url=args.repo_url,
        pkg_rel_path=args.pkg_rel_path,
        allow_local_bare_dryrun=args.allow_local_bare_dryrun,
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))
    if args.allow_local_bare_dryrun:
        return 0 if res.get("local_bare_dryrun_pass") else 1
    return 0 if res.get("overall_pass") else 1


if __name__ == "__main__":
    raise SystemExit(main())
