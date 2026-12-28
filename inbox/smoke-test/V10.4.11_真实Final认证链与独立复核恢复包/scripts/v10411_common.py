#!/usr/bin/env python3
"""V10.4.11 Shared Constants, Hashing, Secret Redaction, and Origin Identity Utilities."""
import hashlib
import os
import pathlib
import re
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

VERSION = "V10.4.11"
PACKAGE_DIR_NAME = "V10.4.11_真实Final认证链与独立复核恢复包"
EXPECTED_REPO_OWNER = "r3v01nter"
EXPECTED_REPO_NAME = "Cultivation-Fantasy"
EXPECTED_REPO_SLUG = f"{EXPECTED_REPO_OWNER}/{EXPECTED_REPO_NAME}"
EXPECTED_HTTPS_URL = f"https://github.com/{EXPECTED_REPO_SLUG}.git"
EXPECTED_BRANCH = "main"
MAX_FILES_LIMIT = 100
MAX_FILE_BYTES = 61440  # 60 KiB

EXCLUDED_SELF_FILES = {
    "manifests/v10411_file_manifest.json",
    "manifests/v10411_git_tree_manifest.json",
    "manifests/v10411_root_digest.json",
}

HISTORICAL_PACKAGES = [
    ("V10.4.5", "V10.4.5_真实实质修订与证据链重建包"),
    ("V10.4.6", "V10.4.6_全仓独立审计后重构与真实实质修订包"),
    ("V10.4.7", "V10.4.7_真实行为证据闭环与324轮实质修订终审包"),
    ("V10.4.8", "V10.4.8_真实生产状态与324轮逐轮终审包"),
    ("V10.4.9", "V10.4.9_真实数据血缘与远端最终验收包"),
    ("V10.4.10", "V10.4.10_远端终验门禁修复与作者基线澄清包"),
]

# Explicit ignored-file allowlist policy (empty for fresh production clones)
ALLOWED_FRESH_CLONE_IGNORED_PATTERNS: List[str] = []


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: pathlib.Path) -> str:
    return sha256_bytes(path.read_bytes())


def git_blob_sha1(data: bytes) -> str:
    header = f"blob {len(data)}\0".encode("utf-8")
    return hashlib.sha1(header + data).hexdigest()


def git_blob_sha1_file(path: pathlib.Path) -> str:
    return git_blob_sha1(path.read_bytes())


def is_hex40(val: object) -> bool:
    return isinstance(val, str) and bool(re.fullmatch(r"[0-9a-f]{40}", val))


def redact_secret(text: str, secrets: Optional[List[str]] = None) -> str:
    """Strictly redact any supplied token or GitHub PAT patterns from logs/output."""
    if not text:
        return text
    out = text
    for sec in (secrets or []):
        if sec and len(sec) >= 4:
            out = out.replace(sec, "[REDACTED_TOKEN]")
    out = re.sub(r"gh[pousr]_[A-Za-z0-9_]{10,}", "[REDACTED_GH_TOKEN]", out)
    out = re.sub(r"github_pat_[A-Za-z0-9_]{10,}", "[REDACTED_GH_PAT]", out)
    out = re.sub(r"(https?://)([^/@\s:]+):([^/@\s]+)@", r"\1[REDACTED_USER]:[REDACTED_TOKEN]@", out)
    out = re.sub(r"(Authorization:\s*(?:Bearer|token)\s+)\S+", r"\1[REDACTED_TOKEN]", out, flags=re.IGNORECASE)
    return out


def normalize_github_repo_identity(url: str) -> Dict[str, object]:
    """Parse canonical GitHub HTTPS or SSH remote URL into owner/repo identity."""
    raw = (url or "").strip()
    if not raw:
        return {"valid": False, "scheme": "EMPTY", "owner": "", "repo": "", "slug": "", "reason": "EMPTY_URL"}
    # Reject credentials embedded in URL (P1-A security redline)
    if re.match(r"^https?://[^/\s]+@", raw, flags=re.IGNORECASE):
        return {
            "valid": False,
            "scheme": "HTTPS_EMBEDDED_CREDS",
            "owner": "",
            "repo": "",
            "slug": "",
            "reason": "URL_EMBEDDED_CREDENTIALS_FORBIDDEN",
        }
    m_https = re.fullmatch(
        r"https://github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?/?",
        raw,
    )
    if m_https:
        owner, repo = m_https.group(1), m_https.group(2)
        return {
            "valid": True,
            "scheme": "https",
            "owner": owner,
            "repo": repo,
            "slug": f"{owner}/{repo}",
            "canonical_https": f"https://github.com/{owner}/{repo}.git",
        }
    m_ssh = re.fullmatch(
        r"(?:ssh://)?git@github\.com[:/]([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?/?",
        raw,
    )
    if m_ssh:
        owner, repo = m_ssh.group(1), m_ssh.group(2)
        return {
            "valid": True,
            "scheme": "ssh",
            "owner": owner,
            "repo": repo,
            "slug": f"{owner}/{repo}",
            "canonical_https": f"https://github.com/{owner}/{repo}.git",
        }
    return {"valid": False, "scheme": "NON_GITHUB", "owner": "", "repo": "", "slug": "", "reason": "NON_GITHUB_REMOTE"}


def validate_origin_identity(fetch_url: str, push_url: str, expected_slug: str = EXPECTED_REPO_SLUG) -> Dict[str, object]:
    f_id = normalize_github_repo_identity(fetch_url)
    p_id = normalize_github_repo_identity(push_url or fetch_url)
    fetch_matches = bool(f_id.get("valid")) and str(f_id.get("slug", "")).lower() == expected_slug.lower()
    push_matches = bool(p_id.get("valid")) and str(p_id.get("slug", "")).lower() == expected_slug.lower()
    parity = fetch_matches and push_matches and (str(f_id.get("slug", "")).lower() == str(p_id.get("slug", "")).lower())
    reason = "OK"
    if not f_id.get("valid"):
        reason = str(f_id.get("reason", "INVALID_FETCH_URL"))
    elif not fetch_matches:
        reason = f"ORIGIN_FETCH_REPO_MISMATCH:{f_id.get('slug')}"
    elif not p_id.get("valid"):
        reason = str(p_id.get("reason", "INVALID_PUSH_URL"))
    elif not push_matches:
        reason = f"ORIGIN_PUSH_REPO_MISMATCH:{p_id.get('slug')}"
    return {
        "valid": parity,
        "fetch_identity": f_id,
        "push_identity": p_id,
        "expected_slug": expected_slug,
        "reason": reason,
    }


def build_safe_subprocess_env(extra: Optional[Dict[str, str]] = None, allow_git_prompt: bool = False) -> Dict[str, str]:
    """Cross-platform safe subprocess environment preserving Windows/POSIX essentials."""
    keep_keys = [
        "PATH",
        "HOME",
        "USER",
        "LOGNAME",
        "LANG",
        "LC_ALL",
        "LC_CTYPE",
        "TMPDIR",
        "TEMP",
        "TMP",
        # Windows essentials
        "SystemRoot",
        "SYSTEMROOT",
        "WINDIR",
        "COMSPEC",
        "PATHEXT",
        "USERPROFILE",
        "HOMEDRIVE",
        "HOMEPATH",
        "APPDATA",
        "LOCALAPPDATA",
        "ProgramFiles",
        "ProgramData",
        "SSH_AUTH_SOCK",
        "GCM_INTERACTIVE",
    ]
    env: Dict[str, str] = {}
    for k in keep_keys:
        if k in os.environ:
            env[k] = os.environ[k]
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONUTF8"] = "1"
    if not allow_git_prompt:
        env["GIT_TERMINAL_PROMPT"] = "0"
        env["GCM_INTERACTIVE"] = "never"
    if extra:
        env.update(extra)
    return env


def list_package_files(pkg_dir: pathlib.Path) -> List[pathlib.Path]:
    files: List[pathlib.Path] = []
    for root, dirs, filenames in os.walk(pkg_dir):
        dirs[:] = sorted([d for d in dirs if d != "__pycache__"])
        for fn in sorted(filenames):
            if fn.endswith(".pyc"):
                continue
            files.append(pathlib.Path(root) / fn)
    return sorted(files)


# --- Type/Schema Guard Helpers for Core Live Emitters ---
import math as _math

def require_key(d: dict, key: str):
    if not isinstance(d, dict) or key not in d:
        raise ValueError(f"Missing required key: {key}")
    return d[key]

def require_bool(d: dict, key: str) -> bool:
    v = require_key(d, key)
    if not isinstance(v, bool):
        raise ValueError(f"Expected bool for {key}, got {type(v).__name__}")
    return v

def require_int(d: dict, key: str) -> int:
    v = require_key(d, key)
    if isinstance(v, bool) or not isinstance(v, int):
        raise ValueError(f"Expected int for {key}, got {type(v).__name__}")
    return v

def require_finite_float(d: dict, key: str) -> float:
    v = require_key(d, key)
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not _math.isfinite(float(v)):
        raise ValueError(f"Expected finite float for {key}, got {v!r}")
    return float(v)

def require_str(d: dict, key: str) -> str:
    v = require_key(d, key)
    if not isinstance(v, str) or not v.strip():
        raise ValueError(f"Expected non-empty str for {key}")
    return v

def require_list(d: dict, key: str) -> list:
    v = require_key(d, key)
    if not isinstance(v, list):
        raise ValueError(f"Expected list for {key}")
    return v

# --- Compatibility helpers from v10410_common ---
class FailClosedError(ValueError):
    """Raised when a required production state field is missing, malformed, or out-of-contract."""

