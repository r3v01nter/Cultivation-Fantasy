#!/usr/bin/env python3
"""V10.4.7 Shared Fail-Closed Primitives (Single Source of Truth for VERSION & strict type/value guards)."""
import hashlib
import math
import re
from typing import Any

VERSION = "V10.4.7"


class FailClosedError(ValueError):
    """Raised whenever a required contract field is missing, None, wrong type, or non-finite."""


def require_key(state: dict, key: str) -> Any:
    if not isinstance(state, dict):
        raise FailClosedError(f"State must be dict, got {type(state).__name__}")
    if key not in state:
        raise FailClosedError(f"Missing required key: {key}")
    val = state[key]
    if val is None:
        raise FailClosedError(f"Required key {key} cannot be None")
    return val


def require_bool(state: dict, key: str) -> bool:
    val = require_key(state, key)
    if not isinstance(val, bool):
        raise FailClosedError(f"Field {key} must be bool, got {type(val).__name__}")
    return val


def require_int(state: dict, key: str) -> int:
    val = require_key(state, key)
    if isinstance(val, bool) or not isinstance(val, int):
        raise FailClosedError(f"Field {key} must be int (not bool), got {type(val).__name__}")
    return val


def require_finite_float(state: dict, key: str) -> float:
    val = require_key(state, key)
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        raise FailClosedError(f"Field {key} must be finite number, got {type(val).__name__}")
    f = float(val)
    if not math.isfinite(f):
        raise FailClosedError(f"Field {key} must be finite (no NaN/Inf), got {val!r}")
    return f


def require_str(state: dict, key: str, allow_empty: bool = False) -> str:
    val = require_key(state, key)
    if not isinstance(val, str):
        raise FailClosedError(f"Field {key} must be str, got {type(val).__name__}")
    if not allow_empty and not val.strip():
        raise FailClosedError(f"Field {key} must be non-empty str")
    return val


def require_list(state: dict, key: str) -> list:
    val = require_key(state, key)
    if not isinstance(val, list):
        raise FailClosedError(f"Field {key} must be list, got {type(val).__name__}")
    return val


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def git_blob_sha1(b: bytes) -> str:
    return hashlib.sha1(f"blob {len(b)}{chr(0)}".encode("ascii") + b).hexdigest()


def parse_md_tables(md_text: str) -> list:
    """Structured Markdown table parser returning list of {'headers': [...], 'rows': [dict, ...]}."""
    lines = md_text.splitlines()
    tables = []
    i = 0
    while i + 1 < len(lines):
        if "|" in lines[i] and re.match(r"^\s*\|?[\s:\-]+\|[\s:\-|]+$", lines[i + 1]):
            headers = [c.strip() for c in lines[i].strip().strip("|").split("|")]
            i += 2
            rows = []
            while i < len(lines) and "|" in lines[i] and lines[i].strip():
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if len(cells) == len(headers):
                    rows.append(dict(zip(headers, cells)))
                i += 1
            tables.append({"headers": headers, "rows": rows})
        else:
            i += 1
    return tables
