#!/usr/bin/env python3
"""V10.4.10 Shared Strict Runtime Helpers (explicitly disclosed shared dependency)."""
from __future__ import annotations

import hashlib
import math
from typing import Any

VERSION = "V10.4.10"
CANONICAL_REPO_SLUG = "r3v01nter/Cultivation-Fantasy"
CANONICAL_REPO_HTTPS = "https://github.com/r3v01nter/Cultivation-Fantasy.git"


class FailClosedError(ValueError):
    """Raised when a required production state field is missing, malformed, or out-of-contract."""


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def git_blob_sha1(data: bytes) -> str:
    header = f"blob {len(data)}\0".encode("ascii")
    return hashlib.sha1(header + data).hexdigest()


def require_key(state: dict[str, Any], key: str) -> Any:
    if not isinstance(state, dict) or key not in state:
        raise FailClosedError(f"Missing required production state key: {key}")
    return state[key]


def require_bool(state: dict[str, Any], key: str) -> bool:
    v = require_key(state, key)
    if type(v) is not bool:
        raise FailClosedError(f"Key {key} must be strict bool, got {type(v).__name__}")
    return v


def require_int(state: dict[str, Any], key: str) -> int:
    v = require_key(state, key)
    if type(v) is not int:
        raise FailClosedError(f"Key {key} must be strict int, got {type(v).__name__}")
    return v


def require_finite_float(state: dict[str, Any], key: str) -> float:
    v = require_key(state, key)
    if type(v) not in (int, float) or type(v) is bool:
        raise FailClosedError(f"Key {key} must be numeric, got {type(v).__name__}")
    fv = float(v)
    if not math.isfinite(fv):
        raise FailClosedError(f"Key {key} must be finite, got {v!r}")
    return fv


def require_str(state: dict[str, Any], key: str) -> str:
    v = require_key(state, key)
    if not isinstance(v, str):
        raise FailClosedError(f"Key {key} must be str, got {type(v).__name__}")
    return v


def require_list(state: dict[str, Any], key: str) -> list[Any]:
    v = require_key(state, key)
    if not isinstance(v, list):
        raise FailClosedError(f"Key {key} must be list, got {type(v).__name__}")
    return v
