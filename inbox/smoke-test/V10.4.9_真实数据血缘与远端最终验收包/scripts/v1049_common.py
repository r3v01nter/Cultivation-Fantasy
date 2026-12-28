#!/usr/bin/env python3
"""V10.4.9 Shared Fail-Closed Runtime Helpers (strictly declared shared dependency)."""
from __future__ import annotations

import math
from typing import Any

VERSION = "V10.4.9"


class FailClosedError(ValueError):
    """Raised whenever a required contract field is missing, None, wrong-typed, or non-finite."""


def require_key(state: dict, key: str) -> Any:
    if not isinstance(state, dict):
        raise FailClosedError(f"Expected dict state, got {type(state).__name__}")
    if key not in state:
        raise FailClosedError(f"Missing required field: {key}")
    val = state[key]
    if val is None:
        raise FailClosedError(f"Required field is None: {key}")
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
        raise FailClosedError(f"Field {key} must be finite float/int, got {type(val).__name__}")
    fval = float(val)
    if not math.isfinite(fval):
        raise FailClosedError(f"Field {key} is non-finite: {val!r}")
    return fval


def require_str(state: dict, key: str, allow_empty: bool = False) -> str:
    val = require_key(state, key)
    if not isinstance(val, str):
        raise FailClosedError(f"Field {key} must be str, got {type(val).__name__}")
    if not allow_empty and not val.strip():
        raise FailClosedError(f"Field {key} cannot be empty")
    return val


def require_list(state: dict, key: str) -> list:
    val = require_key(state, key)
    if not isinstance(val, list):
        raise FailClosedError(f"Field {key} must be list, got {type(val).__name__}")
    return val

import hashlib as _hashlib


def sha256_bytes(b: bytes) -> str:
    return _hashlib.sha256(b).hexdigest()


def git_blob_sha1(b: bytes) -> str:
    hdr = f"blob {len(b)}\0".encode("utf-8")
    return _hashlib.sha1(hdr + b).hexdigest()
