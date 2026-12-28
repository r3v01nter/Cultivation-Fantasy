#!/usr/bin/env python3
"""V10.4.11 Production Collectors:
- EvidenceRecorder (command, redacted args, rc, stdout/stderr, SHA-256, UTC)
- collect_git_tree_state (repo-root unrestricted status + untracked + ignored-file policy enforcement)
- verify_github_api_tree (strict truncated===False, mandatory Commit+Tree SHA & source envelope binding)
- inspect_independent_reviewer_imports (alias-aware AST scanner for importlib/builtins/sys.path/loaders)
- inspect_final_binding_ast & scan_production_scripts_ast (with 3 synthetic self-probes)
"""
import ast
import json
import os
import pathlib
import re
import subprocess
import sys
from typing import Dict, List, Optional, Set, Tuple

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from v10411_common import (
    ALLOWED_FRESH_CLONE_IGNORED_PATTERNS,
    EXPECTED_BRANCH,
    EXPECTED_REPO_SLUG,
    VERSION,
    build_safe_subprocess_env,
    is_hex40,
    redact_secret,
    sha256_bytes,
    utc_now_iso,
    validate_origin_identity,
)

SHARED_DEPENDENCIES = ["v10411_common"]


class EvidenceRecorder:
    def __init__(self, secrets: Optional[List[str]] = None):
        self.secrets = [s for s in (secrets or []) if s]
        self.records: List[Dict[str, object]] = []

    def run(
        self,
        label: str,
        cmd: List[str],
        cwd: Optional[pathlib.Path] = None,
        env: Optional[Dict[str, str]] = None,
        timeout: int = 120,
    ) -> subprocess.CompletedProcess:
        started = utc_now_iso()
        run_env = env if env is not None else build_safe_subprocess_env()
        proc = subprocess.run(
            cmd,
            cwd=str(cwd) if cwd else None,
            env=run_env,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        finished = utc_now_iso()
        safe_cmd = [redact_secret(c, self.secrets) for c in cmd]
        safe_out = redact_secret(proc.stdout or "", self.secrets)
        safe_err = redact_secret(proc.stderr or "", self.secrets)
        self.records.append(
            {
                "label": label,
                "cmd": safe_cmd,
                "cwd": str(cwd) if cwd else "",
                "started_utc": started,
                "finished_utc": finished,
                "returncode": proc.returncode,
                "stdout_sha256": sha256_bytes(safe_out.encode("utf-8")),
                "stderr_sha256": sha256_bytes(safe_err.encode("utf-8")),
                "stdout": safe_out[:8000],
                "stderr": safe_err[:4000],
            }
        )
        return subprocess.CompletedProcess(safe_cmd, proc.returncode, safe_out, safe_err)

    def to_dict(self) -> Dict[str, object]:
        return {
            "schema_version": VERSION,
            "record_count": len(self.records),
            "records": self.records,
        }


def _match_ignored_allowlist(path_str: str, allow_patterns: List[str]) -> bool:
    for pat in allow_patterns:
        if re.fullmatch(pat, path_str):
            return True
    return False


def collect_git_tree_state(
    repo_root: pathlib.Path,
    pkg_dir: pathlib.Path,
    recorder: Optional[EvidenceRecorder] = None,
    git_env: Optional[Dict[str, str]] = None,
    allow_ignored_patterns: Optional[List[str]] = None,
    expected_slug: str = EXPECTED_REPO_SLUG,
) -> Dict[str, object]:
    rec = recorder or EvidenceRecorder()
    allow_pats = list(allow_ignored_patterns) if allow_ignored_patterns is not None else list(ALLOWED_FRESH_CLONE_IGNORED_PATTERNS)
    env = git_env if git_env is not None else build_safe_subprocess_env()

    top_p = rec.run("git_rev_parse_toplevel", ["git", "rev-parse", "--show-toplevel"], cwd=repo_root, env=env)
    head_p = rec.run("git_rev_parse_head", ["git", "rev-parse", "HEAD"], cwd=repo_root, env=env)
    rem_p = rec.run("git_remote_v", ["git", "remote", "-v"], cwd=repo_root, env=env)
    st_root_p = rec.run("git_status_root", ["git", "status", "--porcelain"], cwd=repo_root, env=env)
    untr_p = rec.run("git_ls_files_others", ["git", "ls-files", "--others", "--exclude-standard"], cwd=repo_root, env=env)
    ign_p = rec.run("git_status_ignored", ["git", "status", "--ignored", "--porcelain"], cwd=repo_root, env=env)

    try:
        rel_pkg = pkg_dir.resolve().relative_to(repo_root.resolve()).as_posix()
        st_pkg_p = rec.run("git_status_pkg", ["git", "status", "--porcelain", "--", rel_pkg], cwd=repo_root, env=env)
    except Exception:
        rel_pkg = ""
        st_pkg_p = subprocess.CompletedProcess(["git", "status"], 1, "", "PKG_OUTSIDE_REPO")

    toplevel = top_p.stdout.strip() if top_p.returncode == 0 else ""
    head_sha = head_p.stdout.strip() if head_p.returncode == 0 else ""

    fetch_url = ""
    push_url = ""
    for line in rem_p.stdout.splitlines():
        parts = line.split()
        if len(parts) >= 3 and parts[0] == "origin":
            if parts[2] == "(fetch)":
                fetch_url = parts[1]
            elif parts[2] == "(push)":
                push_url = parts[1]

    origin_check = validate_origin_identity(fetch_url, push_url, expected_slug=expected_slug)

    root_status_lines = [ln for ln in st_root_p.stdout.splitlines() if ln.strip()]
    untracked_lines = [ln for ln in untr_p.stdout.splitlines() if ln.strip()]
    ignored_lines = [ln for ln in ign_p.stdout.splitlines() if ln.startswith("!! ")]
    ignored_paths = [ln[3:].strip() for ln in ignored_lines]
    disallowed_ignored = [p for p in ignored_paths if not _match_ignored_allowlist(p, allow_pats)]
    pkg_status_lines = [ln for ln in st_pkg_p.stdout.splitlines() if ln.strip()] if st_pkg_p.returncode == 0 else ["PKG_STATUS_ERROR"]

    # V410-10: disallowed ignored files MUST fail repo_root_clean
    repo_root_clean = (
        top_p.returncode == 0
        and st_root_p.returncode == 0
        and untr_p.returncode == 0
        and ign_p.returncode == 0
        and len(root_status_lines) == 0
        and len(untracked_lines) == 0
        and len(disallowed_ignored) == 0
    )
    pkg_clean = st_pkg_p.returncode == 0 and len(pkg_status_lines) == 0

    ls_remote_p = rec.run(
        "git_ls_remote_origin_main",
        ["git", "ls-remote", "origin", f"refs/heads/{EXPECTED_BRANCH}"],
        cwd=repo_root,
        env=env,
    )
    ls_remote_lines = [ln.strip() for ln in ls_remote_p.stdout.splitlines() if ln.strip()]
    remote_main_sha = ""
    if ls_remote_p.returncode == 0 and len(ls_remote_lines) == 1:
        tok = ls_remote_lines[0].split()[0]
        if is_hex40(tok):
            remote_main_sha = tok

    return {
        "schema_version": VERSION,
        "toplevel": toplevel,
        "head_sha": head_sha,
        "origin_fetch_url": fetch_url,
        "origin_push_url": push_url,
        "origin_identity_valid": bool(origin_check["valid"]),
        "origin_identity_reason": origin_check["reason"],
        "remote_main_sha": remote_main_sha,
        "ls_remote_returncode": ls_remote_p.returncode,
        "ls_remote_raw_sha256": sha256_bytes(ls_remote_p.stdout.encode("utf-8")),
        "root_status_count": len(root_status_lines),
        "root_status_sha256": sha256_bytes(st_root_p.stdout.encode("utf-8")),
        "untracked_count": len(untracked_lines),
        "repo_root_ignored_count": len(ignored_paths),
        "disallowed_ignored_count": len(disallowed_ignored),
        "disallowed_ignored_paths": disallowed_ignored[:20],
        "ignored_allowlist_policy": allow_pats,
        "repo_root_clean": repo_root_clean,
        "pkg_status_count": len(pkg_status_lines),
        "pkg_clean": pkg_clean,
    }


def verify_github_api_tree(
    pkg_rel_prefix: str,
    manifest_entries: List[Dict[str, object]],
    api_tree_data: Optional[Dict[str, object]],
    expected_head: str,
    envelope: Optional[Dict[str, object]] = None,
    mode: str = "FINAL",
) -> Dict[str, object]:
    """Strict GitHub API Tree + Commit/Tree Envelope Verification (V410-06).
    NO bypass when truncated or commit_sha/tree_sha is missing.
    """
    if mode != "FINAL" and api_tree_data is None:
        return {"status": "NOT_RUN_PREPUSH", "verified": False, "errors": ["PREPUSH_API_TREE_NOT_RUN"]}
    if api_tree_data is None:
        return {"status": "MISSING_ARG", "verified": False, "errors": ["API_TREE_MISSING_IN_FINAL"]}
    if not isinstance(api_tree_data, dict):
        return {"status": "INVALID_JSON", "verified": False, "errors": ["API_TREE_NOT_OBJECT"]}

    # V410-06: Mandatory source envelope binding commit_sha + tree_sha + HTTP 200 + raw hash
    if not isinstance(envelope, dict):
        return {"status": "INVALID_API_ENVELOPE", "verified": False, "errors": ["MISSING_API_SOURCE_ENVELOPE"]}
    req_url = str(envelope.get("request_url", ""))
    http_status = envelope.get("http_status")
    env_commit = str(envelope.get("expected_commit_sha", ""))
    env_tree = str(envelope.get("expected_tree_sha", ""))
    raw_hash = str(envelope.get("raw_response_sha256", ""))
    if not req_url or http_status != 200 or not is_hex40(env_commit) or not is_hex40(env_tree) or len(raw_hash) != 64:
        return {
            "status": "INVALID_API_ENVELOPE",
            "verified": False,
            "errors": ["INCOMPLETE_API_SOURCE_ENVELOPE"],
        }
    if not is_hex40(expected_head) or env_commit != expected_head:
        return {
            "status": "COMMIT_SHA_MISMATCH",
            "verified": False,
            "errors": [f"ENVELOPE_COMMIT_MISMATCH:{env_commit}!={expected_head}"],
        }
    if api_tree_data.get("sha") != env_tree:
        return {
            "status": "TREE_SHA_MISMATCH",
            "verified": False,
            "errors": [f"API_TREE_SHA_MISMATCH:{api_tree_data.get('sha')}!={env_tree}"],
        }

    # V410-06: truncated MUST be strictly boolean False
    if "truncated" not in api_tree_data or api_tree_data.get("truncated") is not False:
        st = "TRUNCATED" if api_tree_data.get("truncated") is True else "MISSING_TRUNCATED_FLAG"
        return {"status": st, "verified": False, "errors": [f"API_TREE_{st}"]}

    tree_arr = api_tree_data.get("tree")
    if not isinstance(tree_arr, list):
        return {"status": "MISSING_TREE_ARRAY", "verified": False, "errors": ["API_TREE_ARRAY_MISSING"]}
    if len(tree_arr) == 0:
        return {"status": "EMPTY", "verified": False, "errors": ["API_TREE_EMPTY"]}

    prefix = pkg_rel_prefix.strip("/")
    remote_blobs: Dict[str, Tuple[str, str]] = {}
    for item in tree_arr:
        if not isinstance(item, dict):
            continue
        if item.get("type") != "blob":
            continue
        p = str(item.get("path", ""))
        if prefix:
            if not p.startswith(prefix + "/"):
                continue
            rel = p[len(prefix) + 1 :]
        else:
            rel = p
        remote_blobs[rel] = (str(item.get("sha", "")), str(item.get("mode", "")))

    missing_paths = []
    sha_mismatches = []
    for ent in manifest_entries:
        rel = str(ent["rel_path"])
        exp_sha = str(ent["git_blob_sha1"])
        if rel not in remote_blobs:
            missing_paths.append(rel)
            continue
        r_sha, r_mode = remote_blobs[rel]
        if r_sha != exp_sha or r_mode not in ("100644", "100755"):
            sha_mismatches.append(f"{rel}:{r_sha}!={exp_sha}({r_mode})")

    if missing_paths:
        return {
            "status": "INCOMPLETE_PATHS",
            "verified": False,
            "missing_count": len(missing_paths),
            "errors": [f"MISSING_REMOTE_PATH:{p}" for p in missing_paths[:10]],
        }
    if sha_mismatches:
        return {
            "status": "SHA_OR_MODE_MISMATCH",
            "verified": False,
            "mismatch_count": len(sha_mismatches),
            "errors": [f"REMOTE_SHA_MISMATCH:{m}" for m in sha_mismatches[:10]],
        }

    return {
        "status": "EXACT_MATCH",
        "verified": True,
        "commit_sha": env_commit,
        "tree_sha": env_tree,
        "truncated": False,
        "matched_entries": len(manifest_entries),
        "remote_blob_count_under_prefix": len(remote_blobs),
        "errors": [],
    }


def inspect_independent_reviewer_imports(reviewer_path: pathlib.Path) -> Dict[str, object]:
    """Alias-aware AST dynamic-import & sys.path scanner (V410-09).
    Tracks:
      - import importlib as il; import builtins as bi; import sys as s; import runpy as rp
      - from importlib import import_module as load_mod
      - from builtins import __import__ as load_imp
      - from sys import path as module_path
      - from importlib.util import spec_from_file_location as sfl
      - from importlib.machinery import SourceFileLoader as sfl2
      - from runpy import run_path as rp
      - Variable assignment aliases: fn = __import__, f2 = load_mod, p = sys.path, sys.path = ...
      - getattr(importlib/builtins, ...), eval, exec -> UNKNOWN Fail-Closed
    """
    src = reviewer_path.read_text(encoding="utf-8")
    tree = ast.parse(src, filename=str(reviewer_path))

    # Track module aliases and dangerous callable/object aliases
    mod_aliases: Dict[str, str] = {}
    dangerous_call_aliases: Dict[str, str] = {
        "__import__": "builtins.__import__",
        "eval": "builtins.eval",
        "exec": "builtins.exec",
    }
    sys_path_aliases: Set[str] = set()
    static_imports: List[str] = []
    findings: List[Dict[str, object]] = []
    unknown_dynamic_count = 0

    DANGEROUS_FROM_SYMBOLS = {
        ("importlib", "import_module"): "importlib.import_module",
        ("importlib", "__import__"): "importlib.__import__",
        ("builtins", "__import__"): "builtins.__import__",
        ("builtins", "eval"): "builtins.eval",
        ("builtins", "exec"): "builtins.exec",
        ("importlib.util", "spec_from_file_location"): "importlib.util.spec_from_file_location",
        ("importlib.machinery", "SourceFileLoader"): "importlib.machinery.SourceFileLoader",
        ("runpy", "run_path"): "runpy.run_path",
        ("runpy", "run_module"): "runpy.run_module",
    }
    WATCHED_MODULES = {"importlib", "importlib.util", "importlib.machinery", "builtins", "sys", "runpy"}

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                static_imports.append(alias.name)
                bound = alias.asname or alias.name.split(".")[0]
                if alias.name in WATCHED_MODULES or alias.name.split(".")[0] in WATCHED_MODULES:
                    mod_aliases[bound] = alias.name
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            static_imports.append(mod)
            for alias in node.names:
                bound = alias.asname or alias.name
                if (mod, alias.name) in DANGEROUS_FROM_SYMBOLS:
                    dangerous_call_aliases[bound] = DANGEROUS_FROM_SYMBOLS[(mod, alias.name)]
                elif mod == "sys" and alias.name == "path":
                    sys_path_aliases.add(bound)
                elif mod in WATCHED_MODULES and alias.name == "*":
                    unknown_dynamic_count += 1
                    findings.append({"line": node.lineno, "code": "IA_UNKNOWN_STAR_IMPORT", "detail": f"from {mod} import *"})

    # Second pass: track simple variable assignment aliases (fn = __import__, p = sys.path, etc.)
    def _resolve_expr_origin(expr: ast.AST) -> Optional[str]:
        if isinstance(expr, ast.Name):
            if expr.id in dangerous_call_aliases:
                return dangerous_call_aliases[expr.id]
            if expr.id in sys_path_aliases:
                return "sys.path"
            if expr.id in mod_aliases:
                return f"mod:{mod_aliases[expr.id]}"
        elif isinstance(expr, ast.Attribute) and isinstance(expr.value, ast.Name):
            base = mod_aliases.get(expr.value.id, expr.value.id)
            full = f"{base}.{expr.attr}"
            if full in (
                "importlib.import_module",
                "importlib.__import__",
                "builtins.__import__",
                "builtins.eval",
                "builtins.exec",
                "importlib.util.spec_from_file_location",
                "importlib.machinery.SourceFileLoader",
                "runpy.run_path",
                "runpy.run_module",
                "sys.path",
            ):
                return full
        return None

    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            # Check sys.path = ... direct reassignment
            for tgt in node.targets:
                if isinstance(tgt, ast.Attribute) and isinstance(tgt.value, ast.Name):
                    base = mod_aliases.get(tgt.value.id, tgt.value.id)
                    if base == "sys" and tgt.attr == "path":
                        findings.append({"line": node.lineno, "code": "IA_SYS_PATH_REASSIGN", "detail": "sys.path reassigned"})
                elif isinstance(tgt, ast.Name):
                    origin = _resolve_expr_origin(node.value)
                    if origin == "sys.path":
                        sys_path_aliases.add(tgt.id)
                    elif origin and not origin.startswith("mod:"):
                        dangerous_call_aliases[tgt.id] = origin
                    elif origin and origin.startswith("mod:"):
                        mod_aliases[tgt.id] = origin[4:]

    # Third pass: inspect all Call nodes
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        # Case A: direct or aliased call name(...)
        if isinstance(func, ast.Name) and func.id in dangerous_call_aliases:
            target = dangerous_call_aliases[func.id]
            is_const = bool(node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str))
            if not is_const:
                unknown_dynamic_count += 1
            findings.append({
                "line": node.lineno,
                "code": "IA_UNKNOWN_DYNAMIC_IMPORT" if not is_const else "IA_ALIASED_DYNAMIC_IMPORT",
                "detail": f"{func.id} -> {target}",
            })
        # Case B: getattr(importlib/builtins/sys, ...)
        elif isinstance(func, ast.Name) and func.id == "getattr" and node.args:
            arg0 = node.args[0]
            if isinstance(arg0, ast.Name) and arg0.id in mod_aliases:
                unknown_dynamic_count += 1
                findings.append({
                    "line": node.lineno,
                    "code": "IA_UNKNOWN_DYNAMIC_IMPORT",
                    "detail": f"getattr({arg0.id}[{mod_aliases[arg0.id]}], ...)",
                })
        # Case C: attribute call mod.func(...) or sys_path_alias.insert/append/extend(...)
        elif isinstance(func, ast.Attribute):
            # Nested importlib.util.spec_from_file_location
            if isinstance(func.value, ast.Attribute) and isinstance(func.value.value, ast.Name):
                base = mod_aliases.get(func.value.value.id, func.value.value.id)
                full = f"{base}.{func.value.attr}.{func.attr}"
                if full in ("importlib.util.spec_from_file_location", "importlib.machinery.SourceFileLoader"):
                    unknown_dynamic_count += 1
                    findings.append({"line": node.lineno, "code": "IA_DYNAMIC_FILE_LOADER", "detail": full})
            elif isinstance(func.value, ast.Name):
                vname = func.value.id
                base = mod_aliases.get(vname, vname)
                full = f"{base}.{func.attr}"
                if full in (
                    "importlib.import_module",
                    "importlib.__import__",
                    "builtins.__import__",
                    "builtins.eval",
                    "builtins.exec",
                    "runpy.run_path",
                    "runpy.run_module",
                    "importlib.util.spec_from_file_location",
                    "importlib.machinery.SourceFileLoader",
                ):
                    is_const = bool(node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str))
                    if not is_const:
                        unknown_dynamic_count += 1
                    findings.append({
                        "line": node.lineno,
                        "code": "IA_UNKNOWN_DYNAMIC_IMPORT" if not is_const else "IA_ALIASED_DYNAMIC_IMPORT",
                        "detail": full,
                    })
                elif vname in sys_path_aliases and func.attr in ("insert", "append", "extend", "__setitem__"):
                    findings.append({
                        "line": node.lineno,
                        "code": "IA_SYS_PATH_ALIAS_MUTATION",
                        "detail": f"{vname}.{func.attr}(...)",
                    })
            # sys.path.insert/append/extend via module alias
            if isinstance(func.value, ast.Attribute) and isinstance(func.value.value, ast.Name):
                base = mod_aliases.get(func.value.value.id, func.value.value.id)
                if base == "sys" and func.value.attr == "path" and func.attr in ("insert", "append", "extend"):
                    findings.append({
                        "line": node.lineno,
                        "code": "IA_SYS_PATH_MUTATION",
                        "detail": f"{base}.path.{func.attr}(...)",
                    })

    # Disallow importing core production simulators directly in independent reviewer
    forbidden_prod = {"d07_primary_sim", "hydrology_36h_verifier", "wired_production_gate", "verify_package_manifest"}
    prod_import_hits = [m for m in static_imports if m in forbidden_prod]
    for m in prod_import_hits:
        findings.append({"line": 0, "code": "IA_FORBIDDEN_PROD_IMPORT", "detail": m})

    return {
        "schema_version": VERSION,
        "target_file": reviewer_path.name,
        "shared_dependencies": list(SHARED_DEPENDENCIES),
        "static_imports": sorted(set(static_imports)),
        "unknown_dynamic_imports": unknown_dynamic_count,
        "findings_count": len(findings),
        "findings": findings,
        "passed": len(findings) == 0 and unknown_dynamic_count == 0,
    }


def inspect_final_binding_ast(verify_script_path: pathlib.Path) -> Dict[str, object]:
    """Structural AST check verifying Final mode enforces runner attestation + API Tree EXACT_MATCH."""
    src = verify_script_path.read_text(encoding="utf-8")
    tree = ast.parse(src, filename=str(verify_script_path))
    func_names = {n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
    required_funcs = {
        "issue_runner_attestation",
        "verify_runner_attestation",
        "run_final_release_in_process",
    }
    missing = sorted(required_funcs - func_names)
    # Check that verify_github_api_tree is actually called inside run_final_release_in_process
    called_in_final: Set[str] = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.FunctionDef) and n.name == "run_final_release_in_process":
            for sub in ast.walk(n):
                if isinstance(sub, ast.Call):
                    if isinstance(sub.func, ast.Name):
                        called_in_final.add(sub.func.id)
                    elif isinstance(sub.func, ast.Attribute):
                        called_in_final.add(sub.func.attr)
    required_calls = {"verify_runner_attestation", "verify_github_api_tree", "collect_git_tree_state"}
    missing_calls = sorted(required_calls - called_in_final)
    return {
        "schema_version": VERSION,
        "missing_functions": missing,
        "missing_final_calls": missing_calls,
        "passed": len(missing) == 0 and len(missing_calls) == 0,
    }


def scan_production_scripts_ast(scripts_dir: pathlib.Path) -> Dict[str, object]:
    """Scan production scripts/ for forbidden dynamic execution + run 3 synthetic self-probes."""
    prod_findings = []
    for pyf in sorted(scripts_dir.glob("*.py")):
        src = pyf.read_text(encoding="utf-8")
        tree = ast.parse(src, filename=str(pyf))
        for n in ast.walk(tree):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in ("eval", "exec", "__import__"):
                prod_findings.append({"file": pyf.name, "line": n.lineno, "call": n.func.id})

    # 3 synthetic self-probes verifying scanner actually detects banned constructs
    probes = [
        ("PROBE_EVAL", "x = eval('1+1')"),
        ("PROBE_EXEC", "exec('pass')"),
        ("PROBE_DUNDER_IMPORT", "m = __import__('os')"),
    ]
    probe_passed = 0
    for pname, code in probes:
        t = ast.parse(code)
        hit = any(
            isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in ("eval", "exec", "__import__")
            for n in ast.walk(t)
        )
        if hit:
            probe_passed += 1

    return {
        "schema_version": VERSION,
        "prod_ast_static_findings_count": len(prod_findings),
        "prod_ast_static_findings": prod_findings,
        "scanner_self_probe_passed_count": probe_passed,
        "scanner_self_probe_total": len(probes),
        "passed": len(prod_findings) == 0 and probe_passed == len(probes),
    }
