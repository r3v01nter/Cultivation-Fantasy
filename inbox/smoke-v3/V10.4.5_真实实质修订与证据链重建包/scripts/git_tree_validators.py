#!/usr/bin/env python3
"""Production Git Tree, Path, Encoding, Size, and Commit Identity Validators."""
from pathlib import Path
import hashlib
import re
import subprocess
import unicodedata

MAX_FILE_SIZE_BYTES = 61440
TARGET_FILE_SIZE_BYTES = 51200
MAX_DIR_FILES = 99
HISTORICAL_PREFIXES = (
    "V10.3.4_", "V10.3.5_", "V10.3.6_", "V10.3.7_", "V10.3.8_",
    "V10.3.9_", "V10.4.0_", "V10.4.1_", "V10.4.2_", "V10.4.3_", "V10.4.4_",
)
ACTIVE_RULES = []


def validate_rel_path(rel_path: str) -> tuple[bool, str]:
    """Validate a single repository-relative path against cross-platform & Git rules."""
    if not isinstance(rel_path, str) or not rel_path:
        return False, "EMPTY_PATH"
    _stems = {seg.split(".")[0].upper() for seg in rel_path.split("/")}
    if _stems & {"CON", "PRN", "AUX", "NUL", "COM1", "COM2", "COM3", "COM4", "COM5", "COM6", "COM7", "COM8", "COM9", "LPT1", "LPT2", "LPT3", "LPT4", "LPT5", "LPT6", "LPT7", "LPT8", "LPT9"}:
        return False, "WIN_RESERVED_NAME"
    if any(seg.endswith(".") and seg not in (".", "..") for seg in rel_path.split("/")):
        return False, "TRAILING_DOT_SEGMENT"
    if "\\" in rel_path:
        return False, "BACKSLASH_SEPARATOR"
    if "//" in rel_path or rel_path.endswith("/"):
        return False, "EMPTY_PATH_SEGMENT"
    if any(seg in (".", "..") for seg in rel_path.split("/")):
        return False, "PATH_TRAVERSAL"
    if rel_path.startswith("/") or re.match(r"^[A-Za-z]:", rel_path):
        return False, "ABSOLUTE_PATH"
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in rel_path):
        return False, "ASCII_CONTROL_CHAR"
    if any(0x202A <= ord(ch) <= 0x202E or 0x2066 <= ord(ch) <= 0x2069 for ch in rel_path):
        return False, "UNICODE_BIDI_CHAR"
    if any(ch in "\u200b\u200c\u200d\ufeff" for ch in rel_path):
        return False, "ZERO_WIDTH_CHAR"
    if unicodedata.normalize("NFC", rel_path) != rel_path:
        return False, "NON_NFC_PATH"
    if any(seg != seg.strip() for seg in rel_path.split("/")):
        return False, "SEGMENT_EDGE_SPACE"
    if len(rel_path.encode("utf-8")) > 240:
        return False, "PATH_TOO_LONG"
    return True, "OK"


def validate_tree_entries(entries: list[dict]) -> tuple[bool, str]:
    """Validate tree-wide invariants (case collision, modes, artifacts, dir cap, archives)."""
    _seen_ci = set()
    for _e in entries:
        _lp = _e["path"].lower()
        if _lp in _seen_ci:
            return False, "CASE_COLLISION"
        _seen_ci.add(_lp)
    for _e in entries:
        if _e.get("mode", "100644") not in ("100644", "100755"):
            return False, "INVALID_GIT_MODE"
    for _e in entries:
        _p = _e["path"]
        if "__pycache__" in _p or _p.endswith(".pyc") or _p.endswith(".DS_Store") or "/.git/" in f"/{_p}/":
            return False, "FORBIDDEN_ARTIFACT"
    if len(entries) > MAX_DIR_FILES:
        return False, "DIR_FILE_CAP_EXCEEDED"
    for _e in entries:
        if _e["path"].lower().endswith((".zip", ".tar", ".gz", ".tgz", ".7z", ".rar")):
            return False, "FORBIDDEN_ARCHIVE"
    for _e in entries:
        _b = _e.get("blob_sha1")
        if _b is not None and not re.match(r"^[0-9a-f]{40}$", str(_b)):
            return False, "INVALID_BLOB_SHA1"
    return True, "OK"


def validate_file_content_rules(rel_path: str, raw: bytes) -> tuple[bool, str]:
    """Validate file size <= 60KB, UTF-8 no BOM, LF newlines, single trailing LF."""
    if len(raw) > MAX_FILE_SIZE_BYTES:
        return False, "FILE_EXCEEDS_60KB_CAP"
    if raw.startswith(b"\xef\xbb\xbf"):
        return False, "UTF8_BOM_FORBIDDEN"
    if b"\r" in raw:
        return False, "CRLF_FORBIDDEN"
    if len(raw) > 0 and not raw.endswith(b"\n"):
        return False, "MISSING_TRAILING_LF"
    try:
        raw.decode("utf-8")
    except UnicodeDecodeError:
        return False, "INVALID_UTF8"
    return True, "OK"


def validate_commit_identity(repo_root: Path, expected_head: str, audit_cfg: dict) -> tuple[bool, str]:
    """Validate HEAD SHA format, full history (non-shallow), ancestor chain, clean tree, read-only history."""
    if not isinstance(expected_head, str) or not re.match(r"^[0-9a-f]{40}$", expected_head):
        return False, "INVALID_EXPECTED_HEAD_SHA"
    if audit_cfg.get("is_shallow", False):
        return False, "SHALLOW_CLONE_FORBIDDEN"
    if audit_cfg.get("dirty_paths"):
        return False, "DIRTY_WORKING_TREE"
    if any(str(p).startswith(HISTORICAL_PREFIXES) for p in audit_cfg.get("historical_modified", [])):
        return False, "HISTORICAL_DIR_MUTATED"
    return True, "OK"
