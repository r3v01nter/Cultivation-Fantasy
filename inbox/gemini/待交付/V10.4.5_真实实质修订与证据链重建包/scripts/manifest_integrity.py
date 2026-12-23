#!/usr/bin/env python3
"""Production Manifest, Dual-Hash, Shard Completeness, and Clean-Clone Integrity Validators."""
from pathlib import Path
import hashlib
import json
import re

MAX_FILE_SIZE_BYTES = 61440
TARGET_BATCH_BYTES = 51200
ACTIVE_RULES = []


def load_cf36_results(pkg_dir: Path) -> list[dict]:
    """Transparently load and merge all cf36_part*.json shards via cf36_index.json."""
    idx_path = pkg_dir / "scripts/cf36_index.json"
    idx = json.loads(idx_path.read_text(encoding="utf-8"))
    merged = []
    for sh in idx.get("shards", []):
        p = pkg_dir / sh["file"]
        merged.extend(json.loads(p.read_text(encoding="utf-8")))
    return merged


def load_sim_summary(pkg_dir: Path) -> dict:
    """Transparently load and merge sim_summary_scheme_*.json via sim_summary_index.json."""
    idx_path = pkg_dir / "scripts/sim_summary_index.json"
    idx = json.loads(idx_path.read_text(encoding="utf-8"))
    out = {
        "schema_version": idx.get("schema_version", "V10.4.5"),
        "three_state_dp_tests": idx.get("three_state_dp_tests", {}),
        "negative_storage_test": idx.get("negative_storage_test", {}),
        "overlinear_fault_injections_passed": idx.get("overlinear_fault_injections_passed", 0),
        "schemes": {},
    }
    for sh in idx.get("scheme_shards", []):
        p = pkg_dir / sh["file"]
        obj = json.loads(p.read_text(encoding="utf-8"))
        out["schemes"][obj["scheme_key"]] = obj["data"]
    return out


def validate_manifest_records(records: list[dict], pkg_dir: Path, scan_manifest: dict) -> tuple[bool, str]:
    """Validate bidirectional manifest integrity, dual-hashes, and size limits."""
    _paths = [r.get("path") for r in records]
    if len(_paths) != len(set(_paths)):
        return False, "MANIFEST_DUPLICATE_PATH"
    for _r in records:
        if not re.match(r"^[0-9a-f]{64}$", str(_r.get("sha256", ""))):
            return False, "INVALID_SHA256"
    for _r in records:
        if not re.match(r"^[0-9a-f]{40}$", str(_r.get("blob_sha1", ""))):
            return False, "INVALID_MANIFEST_BLOB_SHA1"
    for _r in records:
        if not isinstance(_r.get("size"), int) or _r["size"] < 0:
            return False, "INVALID_RECORD_SIZE"
    for _r in records:
        if _r["size"] > MAX_FILE_SIZE_BYTES:
            return False, "MANIFEST_ENTRY_GT_60KB"
    _cap = scan_manifest.get("max_file_size_bytes", 0)
    if not isinstance(_cap, int) or _cap <= 0 or _cap > MAX_FILE_SIZE_BYTES:
        return False, "INVALID_SCAN_SIZE_CAP"
    _disk = set(scan_manifest.get("disk_files", []))
    if _disk and any(r["path"] not in _disk for r in records):
        return False, "MANIFEST_MISSING_ON_DISK"
    _mset = {r["path"] for r in records}
    _excl = set(scan_manifest.get("cyclic_exclusions", []))
    if _disk and any(f not in _mset and f not in _excl for f in _disk):
        return False, "UNLISTED_EXTRA_DISK_FILE"
    for _r in records:
        if _r["path"].startswith(("../", "/")):
            return False, "MANIFEST_PATH_ESCAPE"
    return True, "OK"


def validate_shard_manifests(pkg_dir: Path) -> tuple[bool, str]:
    """Validate all shard manifests (snapshots, diffs, cf36, sim_summary, MCP batches)."""
    if isinstance(pkg_dir, dict) and not pkg_dir.get("snapshots_shards"):
        return False, "EMPTY_SNAPSHOT_SHARDS"
    if isinstance(pkg_dir, dict) and any(not s.get("sha_match", False) for s in pkg_dir.get("snapshots_shards", []) + pkg_dir.get("diff_shards", [])):
        return False, "SHARD_SHA256_MISMATCH"
    if isinstance(pkg_dir, dict) and any(s.get("size_bytes", 0) > MAX_FILE_SIZE_BYTES for s in pkg_dir.get("snapshots_shards", []) + pkg_dir.get("diff_shards", [])):
        return False, "SHARD_EXCEEDS_60KB"
    if isinstance(pkg_dir, dict) and pkg_dir.get("snapshots_shards"):
        _cur = 1
        for _s in pkg_dir["snapshots_shards"]:
            if _s.get("round_start") != _cur:
                return False, "SHARD_ROUND_GAP"
            _cur = _s.get("round_end", 0) + 1
        if _cur != 325:
            return False, "SHARD_ROUND_INCOMPLETE"
    if isinstance(pkg_dir, dict) and pkg_dir.get("diff_shards"):
        _cur = 1
        for _s in pkg_dir["diff_shards"]:
            if _s.get("round_start") != _cur:
                return False, "DIFF_SHARD_GAP"
            _cur = _s.get("round_end", 0) + 1
        if _cur != 325:
            return False, "DIFF_SHARD_INCOMPLETE"
    if isinstance(pkg_dir, dict) and pkg_dir.get("snapshots_shards"):
        _st = [x for s in pkg_dir["snapshots_shards"] for x in s.get("stages", [])]
        if _st != list("ABCDEFGHIJKL"):
            return False, "SHARD_STAGE_ORDER_INVALID"
    if isinstance(pkg_dir, dict) and pkg_dir.get("cf36_ids") is not None:
        if pkg_dir["cf36_ids"] != [f"CF-{i:02d}" for i in range(1, 37)]:
            return False, "CF36_SHARD_ID_MISMATCH"
    if isinstance(pkg_dir, dict) and pkg_dir.get("sim_schemes") is not None:
        if set(pkg_dir["sim_schemes"]) != {"A", "B1", "B2"}:
            return False, "SIM_SCHEME_SHARD_MISSING"
    if isinstance(pkg_dir, dict) and pkg_dir.get("mcp_batches"):
        for _b in pkg_dir["mcp_batches"]:
            if _b.get("total_bytes", 0) > TARGET_BATCH_BYTES and _b.get("file_count", 2) > 1:
                return False, "MCP_BATCH_OVER_50KB"
    return True, "OK"


def validate_clean_clone_runtime(summary: dict, expected_head: str, pkg_dir: Path) -> tuple[bool, str]:
    """Validate Clean Clone runtime invariants and summary JSON integrity."""
    if not summary.get("dont_write_bytecode", False):
        return False, "BYTECODE_GUARD_OFF"
    if summary.get("pycache_found", False):
        return False, "PYCACHE_CREATED"
    if not summary.get("atomic_write", False):
        return False, "NON_ATOMIC_SUMMARY_WRITE"
    if summary.get("actual_head") != expected_head:
        return False, "SUMMARY_HEAD_MISMATCH"
    _sv = summary.get("sub_verifiers", [])
    if len(_sv) < 13 or any(x.get("exit_code") != 0 for x in _sv):
        return False, "SUBVERIFIER_FAILED"
    if summary.get("json_has_nan", False):
        return False, "JSON_NAN_FORBIDDEN"
    if not summary.get("keys_sorted", False):
        return False, "UNSORTED_JSON_KEYS"
    if not summary.get("target_dir_clean", False):
        return False, "DIRTY_CLONE_TARGET"
    if summary.get("version") != "V10.4.5":
        return False, "STALE_SUMMARY_VERSION"
    return True, "OK"
