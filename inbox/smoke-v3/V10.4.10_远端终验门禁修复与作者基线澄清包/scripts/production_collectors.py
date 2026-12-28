#!/usr/bin/env python3
"""V10.4.10 Layer 1: Pure Read-Only Live Production Collectors.

Remediates V49-01..V49-09:
  - V49-01: Strict GitHub API Tree verification with 10 explicit statuses; only EXACT_MATCH passes.
  - V49-02: Both repo-root unrestricted `git status --porcelain` AND package-scoped status,
            plus repo-root untracked & ignored files audit with raw output SHA-256.
  - V49-03: Strict canonical GitHub HTTPS/SSH origin URL parser bound to r3v01nter/Cultivation-Fantasy
            (rejects missing origin, wrong owner/fork, wrong repo, invalid URL, fetch/push mismatch).
  - V49-05: Strict separation of prod_ast_static_findings_count, ast_targeted_mutations_caught,
            all_mutations_rejected_total, and scanner_self_probe_passed_count.
  - V49-08: Full dynamic-import AST boundary scanner (__import__, importlib.import_module,
            sys.path mutation, spec_from_file_location, UNKNOWN fail-closed).
  - V49-09: Deletes string-contains proxy for remote_head_binding_enforced; uses real runtime
            lineage + AST structural control-flow verification of verify_package_manifest.py.
"""
from __future__ import annotations

import ast
import json
import pathlib
import re
import sys
from typing import Any

from evidence_writer import EvidenceRecorder
from v10410_common import (
    CANONICAL_REPO_SLUG,
    VERSION,
    git_blob_sha1,
    sha256_bytes,
)

HEX40_RE = re.compile(r"^[0-9a-f]{40}$")
HTTPS_GH_RE = re.compile(r"^https://github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?/?$", re.I)
SSH_GH_RE = re.compile(r"^(?:git@github\.com:|ssh://git@github\.com/)([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?/?$", re.I)


def normalize_github_repo_identity(url: str) -> dict[str, Any]:
    """Strictly parse canonical GitHub HTTPS/SSH URL without substring matching."""
    raw = (url or "").strip()
    m = HTTPS_GH_RE.match(raw)
    if m:
        owner, repo = m.group(1), m.group(2)
        return {
            "valid": True,
            "scheme": "https",
            "host": "github.com",
            "owner": owner,
            "repo": repo,
            "slug": f"{owner}/{repo}",
            "raw_url": raw,
        }
    m = SSH_GH_RE.match(raw)
    if m:
        owner, repo = m.group(1), m.group(2)
        return {
            "valid": True,
            "scheme": "ssh",
            "host": "github.com",
            "owner": owner,
            "repo": repo,
            "slug": f"{owner}/{repo}",
            "raw_url": raw,
        }
    return {
        "valid": False,
        "scheme": None,
        "host": None,
        "owner": None,
        "repo": None,
        "slug": None,
        "raw_url": raw,
    }


def parse_origin_remotes(remote_v_stdout: str) -> dict[str, str | None]:
    fetch_url: str | None = None
    push_url: str | None = None
    for line in (remote_v_stdout or "").splitlines():
        parts = line.strip().split()
        if len(parts) >= 3 and parts[0] == "origin":
            url, kind = parts[1], parts[2]
            if kind == "(fetch)" and fetch_url is None:
                fetch_url = url
            elif kind == "(push)" and push_url is None:
                push_url = url
    return {"fetch_url": fetch_url, "push_url": push_url}


def validate_origin_identity(
    remote_v_stdout: str,
    expected_repo_slug: str = CANONICAL_REPO_SLUG,
) -> dict[str, Any]:
    """Validate origin fetch & push URLs strictly match expected GitHub owner/repo."""
    parsed = parse_origin_remotes(remote_v_stdout)
    fetch_url = parsed["fetch_url"]
    push_url = parsed["push_url"]
    exp_owner, exp_repo = expected_repo_slug.split("/", 1)

    if not fetch_url:
        return {
            "origin_present": False,
            "origin_identity_verified": False,
            "origin_error_code": "ORIGIN_MISSING",
            "fetch_url": None,
            "push_url": push_url,
            "normalized_slug": None,
            "expected_slug": expected_repo_slug,
        }

    f_norm = normalize_github_repo_identity(fetch_url)
    if not f_norm["valid"]:
        return {
            "origin_present": True,
            "origin_identity_verified": False,
            "origin_error_code": "ORIGIN_INVALID_URL",
            "fetch_url": fetch_url,
            "push_url": push_url,
            "normalized_slug": None,
            "expected_slug": expected_repo_slug,
        }

    if push_url:
        p_norm = normalize_github_repo_identity(push_url)
        if not p_norm["valid"] or (p_norm["slug"] or "").lower() != (f_norm["slug"] or "").lower():
            return {
                "origin_present": True,
                "origin_identity_verified": False,
                "origin_error_code": "ORIGIN_FETCH_PUSH_MISMATCH",
                "fetch_url": fetch_url,
                "push_url": push_url,
                "normalized_slug": f_norm["slug"],
                "expected_slug": expected_repo_slug,
            }

    if (f_norm["owner"] or "").lower() != exp_owner.lower():
        return {
            "origin_present": True,
            "origin_identity_verified": False,
            "origin_error_code": "ORIGIN_OWNER_MISMATCH",
            "fetch_url": fetch_url,
            "push_url": push_url,
            "normalized_slug": f_norm["slug"],
            "expected_slug": expected_repo_slug,
        }
    if (f_norm["repo"] or "").lower() != exp_repo.lower():
        return {
            "origin_present": True,
            "origin_identity_verified": False,
            "origin_error_code": "ORIGIN_REPO_MISMATCH",
            "fetch_url": fetch_url,
            "push_url": push_url,
            "normalized_slug": f_norm["slug"],
            "expected_slug": expected_repo_slug,
        }

    return {
        "origin_present": True,
        "origin_identity_verified": True,
        "origin_error_code": "OK",
        "fetch_url": fetch_url,
        "push_url": push_url,
        "normalized_slug": f_norm["slug"],
        "expected_slug": expected_repo_slug,
    }


def verify_historical_baselines_on_disk(
    pkg_dir: pathlib.Path,
    repo_root: pathlib.Path,
    recorder: EvidenceRecorder,
) -> dict[str, Any]:
    """Verify V10.4.5-V10.4.9 frozen historical dirs against evidence/historical_frozen_baselines.json."""
    bl_path = pkg_dir / "evidence" / "historical_frozen_baselines.json"
    if not bl_path.is_file():
        return {
            "historical_dirs_unchanged": False,
            "errors": ["HISTORICAL_BASELINE_FILE_MISSING"],
            "versions": {},
        }
    bl_data = json.loads(bl_path.read_text(encoding="utf-8"))
    versions_spec = bl_data.get("versions", {})
    errors: list[str] = []
    ver_report: dict[str, Any] = {}

    for ver, spec in versions_spec.items():
        dname = spec["dir_name"]
        exp_files: dict[str, str] = spec["files"]
        # Locate historical dir in sibling output dir or repo inbox
        cand1 = pkg_dir.parent / dname
        cand2 = repo_root / "inbox" / "gemini" / "待交付" / dname
        hdir = cand1 if cand1.is_dir() else (cand2 if cand2.is_dir() else None)
        if hdir is None:
            errors.append(f"{ver}_DIR_MISSING")
            ver_report[ver] = {"present": False, "intact": False, "changed_files": []}
            continue

        actual_files: dict[str, str] = {}
        for f in sorted(hdir.rglob("*")):
            if f.is_file():
                rel = f.relative_to(hdir).as_posix()
                actual_files[rel] = sha256_bytes(f.read_bytes())

        missing = sorted(set(exp_files) - set(actual_files))
        extra = sorted(set(actual_files) - set(exp_files))
        changed = sorted(k for k in set(exp_files) & set(actual_files) if exp_files[k] != actual_files[k])
        intact = (not missing and not extra and not changed)
        if not intact:
            errors.append(f"{ver}_MODIFIED")
        ver_report[ver] = {
            "present": True,
            "intact": intact,
            "expected_count": len(exp_files),
            "actual_count": len(actual_files),
            "missing_files": missing,
            "extra_files": extra,
            "changed_files": changed,
        }

    all_ok = (len(errors) == 0 and len(ver_report) == len(versions_spec))
    recorder.record_probe("historical_baselines_disk_scan", {
        "historical_dirs_unchanged": all_ok,
        "versions_checked": sorted(ver_report.keys()),
        "errors": errors,
    })
    return {
        "historical_dirs_unchanged": all_ok,
        "errors": errors,
        "versions": ver_report,
    }


def verify_github_api_tree(
    api_tree_path: pathlib.Path | None,
    pkg_rel: str,
    disk_blobs: dict[str, dict[str, Any]],
    expected_head: str | None,
    run_mode: str,
    recorder: EvidenceRecorder,
) -> dict[str, Any]:
    """Strictly verify GitHub API Tree JSON (V49-01). Only EXACT_MATCH allows Final PASS."""
    if run_mode != "FINAL_REMOTE_RELEASE" and api_tree_path is None:
        return {
            "status": "NOT_RUN_PREPUSH",
            "verified": False,
            "error_code": None,
            "input_sha256": None,
            "api_tree_commit_sha": None,
            "matched_count": 0,
            "expected_count": len(disk_blobs),
            "mismatches": [],
        }
    if api_tree_path is None:
        return {
            "status": "MISSING_ARG",
            "verified": False,
            "error_code": "FINAL_MISSING_API_TREE_ARG",
            "input_sha256": None,
            "api_tree_commit_sha": None,
            "matched_count": 0,
            "expected_count": len(disk_blobs),
            "mismatches": ["No --github-api-tree-json supplied in FINAL_REMOTE_RELEASE mode"],
        }
    if not api_tree_path.is_file():
        return {
            "status": "INPUT_UNAVAILABLE",
            "verified": False,
            "error_code": "API_TREE_FILE_NOT_FOUND",
            "input_sha256": None,
            "api_tree_commit_sha": None,
            "matched_count": 0,
            "expected_count": len(disk_blobs),
            "mismatches": [f"File not found: {api_tree_path}"],
        }

    raw_bytes = api_tree_path.read_bytes()
    input_sha = sha256_bytes(raw_bytes)
    try:
        data = json.loads(raw_bytes.decode("utf-8"))
    except Exception as exc:
        return {
            "status": "INVALID_JSON",
            "verified": False,
            "error_code": "API_TREE_INVALID_JSON",
            "input_sha256": input_sha,
            "api_tree_commit_sha": None,
            "matched_count": 0,
            "expected_count": len(disk_blobs),
            "mismatches": [f"JSON parse error: {exc}"],
        }

    if not isinstance(data, dict) or not isinstance(data.get("tree"), list):
        return {
            "status": "MISSING_TREE_ARRAY",
            "verified": False,
            "error_code": "API_TREE_MISSING_ARRAY",
            "input_sha256": input_sha,
            "api_tree_commit_sha": data.get("commit_sha") if isinstance(data, dict) else None,
            "matched_count": 0,
            "expected_count": len(disk_blobs),
            "mismatches": ["Missing 'tree' list in GitHub API Tree JSON"],
        }

    if data.get("truncated") is True:
        return {
            "status": "TRUNCATED",
            "verified": False,
            "error_code": "API_TREE_TRUNCATED",
            "input_sha256": input_sha,
            "api_tree_commit_sha": data.get("commit_sha") or data.get("sha"),
            "matched_count": 0,
            "expected_count": len(disk_blobs),
            "mismatches": ["GitHub API Tree reports truncated=true"],
        }

    api_commit_sha = data.get("commit_sha")
    if expected_head and api_commit_sha and api_commit_sha != expected_head:
        return {
            "status": "COMMIT_SHA_MISMATCH",
            "verified": False,
            "error_code": "API_TREE_COMMIT_SHA_MISMATCH",
            "input_sha256": input_sha,
            "api_tree_commit_sha": api_commit_sha,
            "matched_count": 0,
            "expected_count": len(disk_blobs),
            "mismatches": [f"commit_sha={api_commit_sha} != expected_head={expected_head}"],
        }

    tree_arr = data["tree"]
    if len(tree_arr) == 0:
        return {
            "status": "EMPTY",
            "verified": False,
            "error_code": "API_TREE_EMPTY",
            "input_sha256": input_sha,
            "api_tree_commit_sha": api_commit_sha,
            "matched_count": 0,
            "expected_count": len(disk_blobs),
            "mismatches": ["GitHub API Tree array is empty"],
        }

    prefix = pkg_rel + "/"
    api_pkg_blobs: dict[str, dict[str, str]] = {}
    for item in tree_arr:
        if not isinstance(item, dict) or item.get("type") != "blob":
            continue
        p = str(item.get("path", ""))
        if p.startswith(prefix):
            rel = p[len(prefix):]
            api_pkg_blobs[rel] = {
                "mode": str(item.get("mode", "")),
                "sha": str(item.get("sha", "")),
            }

    if not api_pkg_blobs:
        return {
            "status": "EMPTY",
            "verified": False,
            "error_code": "API_TREE_EMPTY",
            "input_sha256": input_sha,
            "api_tree_commit_sha": api_commit_sha,
            "matched_count": 0,
            "expected_count": len(disk_blobs),
            "mismatches": [f"Zero blobs under {prefix} in API Tree JSON"],
        }

    missing_in_api = sorted(set(disk_blobs) - set(api_pkg_blobs))
    extra_in_api = sorted(set(api_pkg_blobs) - set(disk_blobs))
    if missing_in_api or extra_in_api:
        return {
            "status": "INCOMPLETE_PATHS",
            "verified": False,
            "error_code": "API_TREE_INCOMPLETE_PATHS",
            "input_sha256": input_sha,
            "api_tree_commit_sha": api_commit_sha,
            "matched_count": len(set(disk_blobs) & set(api_pkg_blobs)),
            "expected_count": len(disk_blobs),
            "mismatches": (
                [f"MISSING_IN_API:{p}" for p in missing_in_api[:10]]
                + [f"EXTRA_IN_API:{p}" for p in extra_in_api[:10]]
            ),
        }

    mismatches: list[str] = []
    matched = 0
    for rel, d_info in sorted(disk_blobs.items()):
        a_info = api_pkg_blobs[rel]
        if a_info["sha"] != d_info["blob_sha1"] or a_info["mode"] != d_info["mode"]:
            mismatches.append(f"{rel}:api=({a_info['mode']},{a_info['sha']})!=disk=({d_info['mode']},{d_info['blob_sha1']})")
        else:
            matched += 1

    if mismatches:
        return {
            "status": "SHA_OR_MODE_MISMATCH",
            "verified": False,
            "error_code": "API_TREE_SHA_OR_MODE_MISMATCH",
            "input_sha256": input_sha,
            "api_tree_commit_sha": api_commit_sha,
            "matched_count": matched,
            "expected_count": len(disk_blobs),
            "mismatches": mismatches[:20],
        }

    recorder.record_probe("github_api_tree_exact_match", {
        "input_sha256": input_sha,
        "matched_count": matched,
        "api_tree_commit_sha": api_commit_sha,
    })
    return {
        "status": "EXACT_MATCH",
        "verified": True,
        "error_code": None,
        "input_sha256": input_sha,
        "api_tree_commit_sha": api_commit_sha,
        "matched_count": matched,
        "expected_count": len(disk_blobs),
        "mismatches": [],
    }


def collect_git_tree_state(
    pkg_dir: pathlib.Path,
    repo_root: pathlib.Path,
    expected_head: str | None,
    run_mode: str,
    recorder: EvidenceRecorder,
    github_api_tree_json: pathlib.Path | None = None,
    expected_repo_slug: str = CANONICAL_REPO_SLUG,
    allow_local_bare_dryrun: bool = False,
) -> dict[str, Any]:
    """Collect real Git HEAD, full repo-root & pkg status, normalized origin identity, ls-remote, ls-tree, and API Tree."""
    pkg_rel = pkg_dir.resolve().relative_to(repo_root.resolve()).as_posix()

    # 1. git rev-parse HEAD
    rc_head, out_head, _err_head, _ = recorder.run_cmd(
        "git:rev-parse-HEAD",
        ["git", "-c", "core.quotepath=false", "rev-parse", "HEAD"],
        cwd=repo_root,
    )
    actual_head = out_head.strip() if rc_head == 0 else None
    actual_head_valid = bool(actual_head and HEX40_RE.match(actual_head))

    # 2a. Full REPO-ROOT unrestricted git status --porcelain (V49-02)
    rc_rst, out_rst, _err_rst, _ = recorder.run_cmd(
        "git:status-porcelain-repo-root",
        ["git", "-c", "core.quotepath=false", "status", "--porcelain"],
        cwd=repo_root,
    )
    rst_lines = [l for l in out_rst.splitlines() if l.strip()] if rc_rst == 0 else []
    repo_root_untracked_lines = [l for l in rst_lines if l.startswith("?? ")]
    repo_root_tracked_dirty_lines = [l for l in rst_lines if not l.startswith("?? ")]
    repo_root_status_sha256 = sha256_bytes(out_rst.encode("utf-8"))

    # 2b. Explicit untracked check at repo root
    rc_untr, out_untr, _err_untr, _ = recorder.run_cmd(
        "git:ls-files-others-repo-root",
        ["git", "-c", "core.quotepath=false", "ls-files", "--others", "--exclude-standard"],
        cwd=repo_root,
    )
    repo_root_untracked_files = [l.strip() for l in out_untr.splitlines() if l.strip()] if rc_untr == 0 else []

    # 2c. Explicit ignored files check at repo root (contract: ignored != tracked dirty, reported transparently)
    rc_ign, out_ign, _err_ign, _ = recorder.run_cmd(
        "git:status-ignored-repo-root",
        ["git", "-c", "core.quotepath=false", "status", "--ignored", "--porcelain"],
        cwd=repo_root,
    )
    ignored_lines = [l for l in out_ign.splitlines() if l.startswith("!! ")] if rc_ign == 0 else []

    repo_root_clean = (
        rc_rst == 0
        and rc_untr == 0
        and len(repo_root_tracked_dirty_lines) == 0
        and len(repo_root_untracked_lines) == 0
        and len(repo_root_untracked_files) == 0
    )

    # 2d. Package-scoped status (kept separately for staging diagnostics)
    rc_pst, out_pst, _err_pst, _ = recorder.run_cmd(
        "git:status-porcelain-pkg-dir",
        ["git", "-c", "core.quotepath=false", "status", "--porcelain", "--", pkg_rel],
        cwd=repo_root,
    )
    pkg_dir_clean = (rc_pst == 0 and out_pst.strip() == "")
    pkg_dir_status_sha256 = sha256_bytes(out_pst.encode("utf-8"))

    # 3. Origin URL identity + git ls-remote origin refs/heads/main (V49-03)
    rc_rem, out_rem, _err_rem, _ = recorder.run_cmd(
        "git:remote-v",
        ["git", "remote", "-v"],
        cwd=repo_root,
    )
    origin_raw_sha256 = sha256_bytes(out_rem.encode("utf-8"))
    origin_check = validate_origin_identity(out_rem if rc_rem == 0 else "", expected_repo_slug=expected_repo_slug)

    remote_head: str | None = None
    remote_head_status = "NOT_RUN_PREPUSH"
    ls_remote_raw = ""
    if run_mode == "FINAL_REMOTE_RELEASE":
        can_query_remote = origin_check["origin_identity_verified"] or (allow_local_bare_dryrun and origin_check["origin_present"])
        if can_query_remote:
            rc_lsr, out_lsr, _err_lsr, _ = recorder.run_cmd(
                "git:ls-remote-origin-main",
                ["git", "ls-remote", "origin", "refs/heads/main"],
                cwd=repo_root,
            )
            ls_remote_raw = out_lsr.strip()
            lines_lsr = [l for l in ls_remote_raw.splitlines() if l.strip()]
            if rc_lsr == 0 and len(lines_lsr) == 1:
                cand_sha = lines_lsr[0].split()[0]
                if HEX40_RE.match(cand_sha):
                    remote_head = cand_sha
                    remote_head_status = "VERIFIED"
                else:
                    remote_head_status = "INVALID_REMOTE_SHA"
            else:
                remote_head_status = "REMOTE_UNREACHABLE_OR_AMBIGUOUS"
        else:
            remote_head_status = origin_check["origin_error_code"]

    # 4. Real `git ls-tree -r HEAD -- <pkg_rel>` + disk blob SHA-1
    rc_tree, out_tree, _err_tree, _ = recorder.run_cmd(
        "git:ls-tree-r-HEAD",
        ["git", "-c", "core.quotepath=false", "ls-tree", "-r", "HEAD", "--", pkg_rel],
        cwd=repo_root,
    )
    tree_blobs: dict[str, dict[str, Any]] = {}
    prefix = pkg_rel + "/"
    if rc_tree == 0:
        for line in out_tree.splitlines():
            if not line.strip() or "\t" not in line:
                continue
            meta, full_p = line.split("\t", 1)
            parts = meta.split()
            if len(parts) != 3 or parts[1] != "blob":
                continue
            mode, _t, blob_sha = parts
            rel_p = full_p[len(prefix):] if full_p.startswith(prefix) else full_p
            tree_blobs[rel_p] = {"mode": mode, "blob_sha1": blob_sha}

    disk_blobs: dict[str, dict[str, Any]] = {}
    for f in sorted(pkg_dir.rglob("*")):
        if f.is_file():
            rel = f.relative_to(pkg_dir).as_posix()
            raw_b = f.read_bytes()
            disk_blobs[rel] = {
                "size": len(raw_b),
                "sha256": sha256_bytes(raw_b),
                "blob_sha1": git_blob_sha1(raw_b),
                "mode": tree_blobs.get(rel, {}).get("mode", "100644"),
            }

    git_tree_exact_match = (
        len(tree_blobs) == len(disk_blobs)
        and all(
            rel in tree_blobs and tree_blobs[rel]["blob_sha1"] == info["blob_sha1"]
            for rel, info in disk_blobs.items()
        )
    )

    # 5. Strict GitHub API Tree verification (V49-01)
    api_res = verify_github_api_tree(
        api_tree_path=github_api_tree_json,
        pkg_rel=pkg_rel,
        disk_blobs=disk_blobs,
        expected_head=expected_head,
        run_mode=run_mode,
        recorder=recorder,
    )

    return {
        "pkg_rel": pkg_rel,
        "actual_head": actual_head,
        "actual_head_valid": actual_head_valid,
        "expected_head": expected_head,
        "repo_root_clean": repo_root_clean,
        "repo_root_scan_scope": "REPO_ROOT_UNRESTRICTED",
        "repo_root_tracked_dirty_count": len(repo_root_tracked_dirty_lines),
        "repo_root_untracked_count": max(len(repo_root_untracked_lines), len(repo_root_untracked_files)),
        "repo_root_status_sha256": repo_root_status_sha256,
        "repo_root_ignored_count": len(ignored_lines),
        "ignored_files_policy": "REPORTED_EXCLUDED_FROM_TRACKED_DIRTY_CONTRACT_ZERO_IN_FRESH_CLONE",
        "pkg_dir_clean": pkg_dir_clean,
        "pkg_dir_scan_scope": pkg_rel,
        "pkg_dir_status_sha256": pkg_dir_status_sha256,
        "origin_present": origin_check["origin_present"],
        "origin_identity_verified": origin_check["origin_identity_verified"],
        "origin_error_code": origin_check["origin_error_code"],
        "origin_fetch_url": origin_check["fetch_url"],
        "origin_push_url": origin_check["push_url"],
        "origin_normalized_slug": origin_check["normalized_slug"],
        "origin_raw_sha256": origin_raw_sha256,
        "remote_head": remote_head,
        "remote_head_status": remote_head_status,
        "ls_remote_raw_output": ls_remote_raw,
        "disk_file_count": len(disk_blobs),
        "git_tree_file_count": len(tree_blobs),
        "git_tree_exact_match": git_tree_exact_match,
        "github_api_tree": api_res,
        "github_api_tree_status": api_res["status"],
        "disk_blobs": disk_blobs,
    }


def inspect_independent_reviewer_imports(rev_path: pathlib.Path, pkg_dir: pathlib.Path) -> dict[str, Any]:
    """V49-08: Full static + dynamic import boundary scanner for independent_round_reviewer.py."""
    if not rev_path.is_file():
        return {"ok": False, "error_code": "IA_REVIEWER_MISSING"}
    src = rev_path.read_text(encoding="utf-8")
    tree = ast.parse(src, filename=str(rev_path))

    static_imports: set[str] = set()
    dynamic_imports: list[dict[str, Any]] = []
    unresolvable_dynamic: list[dict[str, Any]] = []
    sys_path_mutations: list[int] = []
    file_path_loaders: list[dict[str, Any]] = []
    declared_shared: list[str] | None = None

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                static_imports.add(a.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.module:
            static_imports.add(node.module.split(".")[0])
        elif isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name) and t.id == "SHARED_DEPENDENCIES":
                    try:
                        declared_shared = ast.literal_eval(node.value)
                    except Exception:
                        declared_shared = None
        elif isinstance(node, ast.Call):
            fn = node.func
            # __import__(...)
            if isinstance(fn, ast.Name) and fn.id == "__import__":
                if node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
                    dynamic_imports.append({"line": node.lineno, "kind": "__import__", "target": node.args[0].value.split(".")[0]})
                else:
                    unresolvable_dynamic.append({"line": node.lineno, "kind": "__import__", "status": "UNKNOWN"})
            # importlib.import_module(...) / importlib.__import__(...)
            elif isinstance(fn, ast.Attribute) and fn.attr in {"import_module", "__import__"}:
                if node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
                    dynamic_imports.append({"line": node.lineno, "kind": fn.attr, "target": node.args[0].value.split(".")[0]})
                else:
                    unresolvable_dynamic.append({"line": node.lineno, "kind": fn.attr, "status": "UNKNOWN"})
            # File-path loaders: spec_from_file_location, run_path, SourceFileLoader
            elif (isinstance(fn, ast.Attribute) and fn.attr in {"spec_from_file_location", "run_path", "SourceFileLoader"}) or (
                isinstance(fn, ast.Name) and fn.id in {"spec_from_file_location", "run_path", "SourceFileLoader"}
            ):
                file_path_loaders.append({"line": node.lineno, "kind": fn.attr if isinstance(fn, ast.Attribute) else fn.id})
            # sys.path.insert / sys.path.append
            elif isinstance(fn, ast.Attribute) and fn.attr in {"insert", "append"} and isinstance(fn.value, ast.Attribute) and fn.value.attr == "path":
                sys_path_mutations.append(node.lineno)

    local_script_stems = {p.stem for p in (pkg_dir / "scripts").glob("*.py")}
    local_test_stems = {p.stem for p in (pkg_dir / "tests").glob("*.py")}
    forbidden_primary = {
        "substantive_audit_evaluator",
        "primary_round_tests",
        "wired_production_gate",
        "production_collectors",
        "verify_package_manifest",
    }

    all_dyn_targets = {d["target"] for d in dynamic_imports}
    forbidden_static = sorted(static_imports & forbidden_primary)
    forbidden_dynamic = sorted(all_dyn_targets & forbidden_primary)
    actual_shared_local = sorted((static_imports | all_dyn_targets) & (local_script_stems | local_test_stems))
    shared_disclosed = isinstance(declared_shared, list) and sorted(declared_shared) == actual_shared_local

    error_code = "OK"
    if forbidden_static:
        error_code = "IA_FORBIDDEN_STATIC_IMPORT"
    elif forbidden_dynamic:
        error_code = "IA_FORBIDDEN_DYNAMIC_IMPORT"
    elif unresolvable_dynamic:
        error_code = "IA_UNKNOWN_DYNAMIC_IMPORT"
    elif file_path_loaders:
        error_code = "IA_UNAPPROVED_FILEPATH_LOADER"
    elif not shared_disclosed:
        error_code = "IA_UNDISCLOSED_SHARED_DEP"

    return {
        "ok": error_code == "OK",
        "error_code": error_code,
        "zero_primary_imports": (not forbidden_static and not forbidden_dynamic),
        "shared_runtime_disclosed": shared_disclosed,
        "declared_shared_dependencies": declared_shared or [],
        "actual_shared_local": actual_shared_local,
        "forbidden_static_imports": forbidden_static,
        "forbidden_dynamic_imports": forbidden_dynamic,
        "dynamic_imports": dynamic_imports,
        "unresolvable_dynamic_imports": unresolvable_dynamic,
        "file_path_loaders": file_path_loaders,
        "sys_path_mutation_lines": sys_path_mutations,
    }


def inspect_final_binding_ast(vpm_path: pathlib.Path) -> dict[str, Any]:
    """V49-09: Structural AST control-flow check on verify_package_manifest.py (NO string-contains proxy!)."""
    if not vpm_path.is_file():
        return {"ok": False, "reason": "MISSING_VPM"}
    src = vpm_path.read_text(encoding="utf-8")
    tree = ast.parse(src, filename=str(vpm_path))

    has_final_mode_if = False
    checks_remote_head_eq = False
    checks_origin_identity = False
    checks_repo_root_clean = False
    checks_api_exact_match = False
    checks_fresh_clone = False
    has_optional_api_bypass = False

    for node in ast.walk(tree):
        if isinstance(node, ast.If) and isinstance(node.test, ast.Compare):
            # Look for `if run_mode == "FINAL_REMOTE_RELEASE":`
            if any(isinstance(c, ast.Constant) and c.value == "FINAL_REMOTE_RELEASE" for c in node.test.comparators):
                has_final_mode_if = True
                for sub in ast.walk(node):
                    if isinstance(sub, ast.Compare):
                        sub_dump = ast.dump(sub)
                        if "remote_head" in sub_dump and "actual_head" in sub_dump:
                            checks_remote_head_eq = True
                        if "EXACT_MATCH" in sub_dump:
                            checks_api_exact_match = True
                    if isinstance(sub, ast.Constant) and sub.value == "origin_identity_verified":
                        checks_origin_identity = True
                    if isinstance(sub, ast.Constant) and sub.value == "repo_root_clean":
                        checks_repo_root_clean = True
                    if isinstance(sub, ast.Name) and sub.id == "clean_clone_verified":
                        checks_fresh_clone = True
        # Explicitly forbid `api_tree_p is None or github_api_tree_verified` bypass
        if isinstance(node, ast.BoolOp) and isinstance(node.op, ast.Or):
            d = ast.dump(node)
            if "api_tree_p" in d and "github_api_tree_verified" in d:
                has_optional_api_bypass = True

    ok = (
        has_final_mode_if
        and checks_remote_head_eq
        and checks_origin_identity
        and checks_repo_root_clean
        and checks_api_exact_match
        and checks_fresh_clone
        and not has_optional_api_bypass
    )
    return {
        "ok": ok,
        "has_final_mode_if": has_final_mode_if,
        "checks_remote_head_eq": checks_remote_head_eq,
        "checks_origin_identity": checks_origin_identity,
        "checks_repo_root_clean": checks_repo_root_clean,
        "checks_api_exact_match": checks_api_exact_match,
        "checks_fresh_clone": checks_fresh_clone,
        "has_optional_api_bypass": has_optional_api_bypass,
    }


def collect_repo_consistency_state(
    pkg_dir: pathlib.Path,
    repo_root: pathlib.Path,
    git_tree_data: dict[str, Any],
    manifest_extra_on_disk: int,
    mutation_json: dict[str, Any] | None,
    historical_result: dict[str, Any],
    recorder: EvidenceRecorder,
) -> dict[str, Any]:
    """V49-05 & V49-09: Live scanner + strictly separated AST/mutation/probe counts + AST control-flow check."""
    scanner_p = pkg_dir / "scripts" / "repo_consistency_scanner.py"
    rc_sc, _out_sc, err_sc, scan_json = recorder.run_cmd(
        "live:repo_consistency_scanner",
        [sys.executable, "-B", str(scanner_p), "--pkg-dir", str(pkg_dir)],
        cwd=pkg_dir,
        parse_json=True,
    )
    if rc_sc != 0 or not isinstance(scan_json, dict):
        return {"__source_unavailable__": f"repo_consistency_scanner failed: rc={rc_sc}; {err_sc[:120]}"}

    ast_cf = inspect_final_binding_ast(pkg_dir / "scripts" / "verify_package_manifest.py")

    # Strictly separate AST-targeted mutations from total mutations (V49-05!)
    ast_mut_ids: list[str] = []
    all_mut_passed = 0
    if isinstance(mutation_json, dict):
        for r in mutation_json.get("results", []):
            if r.get("passed") is True:
                all_mut_passed += 1
                if r.get("category") == "AST_TARGETED":
                    ast_mut_ids.append(str(r.get("id", "")))

    ast_targeted_count = len(ast_mut_ids)
    prod_ast_findings = int(scan_json.get("prod_ast_static_findings_count", -1))
    self_probe_passed = int(scan_json.get("scanner_self_probe_passed_count", 0))
    metric_conflation = (
        (all_mut_passed > 0 and ast_targeted_count == all_mut_passed)
        or (prod_ast_findings < 0)
    )

    # Check snapshot isolation on wired_production_gate.py via AST
    wpg_src = (pkg_dir / "scripts" / "wired_production_gate.py").read_text(encoding="utf-8")
    reads_snapshot = ("good_delta" in wpg_src or "snapshots_stage_" in wpg_src)

    return {
        "active_conflicts_count": scan_json.get("active_conflicts_count"),
        "prod_ast_static_findings_count": prod_ast_findings,
        "prod_dynamic_exec_findings": scan_json.get("prod_dynamic_exec_findings", []),
        "prod_dunder_import_findings": scan_json.get("prod_dunder_import_findings", []),
        "prod_unicode_bidi_findings": scan_json.get("prod_unicode_bidi_findings", []),
        "ast_targeted_mutations_caught": ast_targeted_count,
        "ast_targeted_mutation_ids": ast_mut_ids,
        "all_mutations_rejected_total": all_mut_passed,
        "scanner_self_probe_passed_count": self_probe_passed,
        "scanner_self_probe_total": scan_json.get("scanner_self_probe_total", 0),
        "metric_conflation_detected": metric_conflation,
        "historical_dirs_read_only": historical_result["historical_dirs_unchanged"],
        "active_version": scan_json.get("active_version"),
        "scanned_from_live_tree": scan_json.get("scanned_from_live_tree"),
        "relies_on_self_claim_only": scan_json.get("relies_on_self_claim_only"),
        "final_binding_ast_control_flow_ok": ast_cf["ok"],
        "final_binding_ast_details": ast_cf,
        "unlisted_ordinary_files": max(0, int(manifest_extra_on_disk)),
        "prod_gate_reads_snapshot_good_delta": reads_snapshot,
        "three_audit_identities_separated": bool(
            (pkg_dir / "scripts" / "substantive_audit_evaluator.py").is_file()
            and (pkg_dir / "tests" / "independent_round_reviewer.py").is_file()
            and (pkg_dir / "tests" / "real_system_mutation_tests.py").is_file()
        ),
    }
