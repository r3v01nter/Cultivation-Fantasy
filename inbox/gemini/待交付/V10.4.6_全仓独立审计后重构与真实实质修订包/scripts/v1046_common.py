#!/usr/bin/env python3
"""V10.4.6 Shared Production Common Library (F-006, F-013, F-023, F-025).
Single read-only VERSION constant, fail-closed schema accessors, NaN/Inf guards,
structured Markdown table parser, and Git blob SHA-1 helper.
"""
from __future__ import annotations

import hashlib
import math
import re
from pathlib import Path
from typing import Any

VERSION = "V10.4.6"
PKG_DIR_NAME = "V10.4.6_全仓独立审计后重构与真实实质修订包"
FROZEN_V1045_COMMIT = "77944b81f3e842ceb404ab20351848a17e2de6eb"
AUDIT_COMMIT = "12c0ca1345f8160ad45a2288724c9e98ca192526"
MAX_FILE_BYTES = 61440  # 60 KB hard cap


class FailClosedError(ValueError):
    """Raised whenever a required contract field is missing, None, NaN/Inf, or wrong type."""


def require_key(state: dict[str, Any], key: str) -> Any:
    if not isinstance(state, dict):
        raise FailClosedError(f"Expected dict state, got {type(state).__name__}")
    if key not in state:
        raise FailClosedError(f"Missing required field: {key}")
    val = state[key]
    if val is None:
        raise FailClosedError(f"Required field is None: {key}")
    return val


def require_bool(state: dict[str, Any], key: str) -> bool:
    val = require_key(state, key)
    if not isinstance(val, bool):
        raise FailClosedError(f"Field {key} must be bool, got {type(val).__name__}")
    return val


def require_finite_float(state: dict[str, Any], key: str) -> float:
    val = require_key(state, key)
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        raise FailClosedError(f"Field {key} must be numeric, got {type(val).__name__}")
    f = float(val)
    if math.isnan(f) or math.isinf(f):
        raise FailClosedError(f"Field {key} is non-finite: {val}")
    return f


def require_int(state: dict[str, Any], key: str) -> int:
    val = require_key(state, key)
    if isinstance(val, bool) or not isinstance(val, int):
        raise FailClosedError(f"Field {key} must be int, got {type(val).__name__}")
    return val


def require_str(state: dict[str, Any], key: str, non_empty: bool = True) -> str:
    val = require_key(state, key)
    if not isinstance(val, str):
        raise FailClosedError(f"Field {key} must be str, got {type(val).__name__}")
    if non_empty and not val.strip():
        raise FailClosedError(f"Field {key} must be non-empty str")
    return val


def require_list(state: dict[str, Any], key: str, min_len: int = 0) -> list[Any]:
    val = require_key(state, key)
    if not isinstance(val, list):
        raise FailClosedError(f"Field {key} must be list, got {type(val).__name__}")
    if len(val) < min_len:
        raise FailClosedError(f"Field {key} length {len(val)} < {min_len}")
    return val


def check_json_no_nan(obj: Any, path: str = "$") -> bool:
    if isinstance(obj, float):
        if math.isnan(obj) or math.isinf(obj):
            raise FailClosedError(f"Non-finite float at {path}: {obj}")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            check_json_no_nan(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            check_json_no_nan(v, f"{path}[{i}]")
    return True


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def git_blob_sha1(data: bytes) -> str:
    hdr = f"blob {len(data)}\0".encode("utf-8")
    return hashlib.sha1(hdr + data).hexdigest()


def parse_md_tables(md_text: str) -> list[dict[str, Any]]:
    """Structured Markdown table parser (F-013): returns list of tables with section, headers, rows."""
    lines = md_text.replace("\r\n", "\n").splitlines()
    tables: list[dict[str, Any]] = []
    current_section = ""
    i = 0
    while i < len(lines):
        ln = lines[i].strip()
        if ln.startswith("#"):
            current_section = ln.lstrip("#").strip()
            i += 1
            continue
        if ln.startswith("|") and i + 1 < len(lines) and re.match(r"^\|[\s:\-|]+\|$", lines[i + 1].strip()):
            headers = [c.strip() for c in ln.strip("|").split("|")]
            i += 2
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                row_dict = {headers[j]: (cells[j] if j < len(cells) else "") for j in range(len(headers))}
                row_dict["_line_no"] = i + 1
                row_dict["_raw"] = lines[i]
                rows.append(row_dict)
                i += 1
            tables.append({"section": current_section, "headers": headers, "rows": rows})
            continue
        i += 1
    return tables
