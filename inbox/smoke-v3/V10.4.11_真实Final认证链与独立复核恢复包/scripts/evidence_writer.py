#!/usr/bin/env python3
"""V10.4.10 Raw Evidence Writer (Layer 3 of 4: Collector -> Validator -> EvidenceWriter -> Aggregator).

Persists raw subprocess invocations (command, exit code, timestamps, duration,
SHA-256 of stdout/stderr, excerpts, input hashes, and parsed JSON) atomically.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import os
import pathlib
import subprocess
import tempfile
import time
from typing import Any


def _utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _sha256_str(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8", errors="replace")).hexdigest()


def _reject_nan(val: str) -> Any:
    raise ValueError(f"Non-finite JSON constant rejected: {val}")


class EvidenceRecorder:
    """Collects raw execution records without fabricating or mutating results."""

    def __init__(self) -> None:
        self.records: list[dict[str, Any]] = []

    def run_cmd(
        self,
        name: str,
        cmd: list[str],
        cwd: pathlib.Path | str,
        parse_json: bool = False,
        input_hashes: dict[str, str] | None = None,
        timeout: int = 120,
    ) -> tuple[int, str, str, Any]:
        started_at = _utc_now()
        t0 = time.monotonic()
        env = dict(os.environ)
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        p = subprocess.run(
            cmd,
            cwd=str(cwd),
            capture_output=True,
            text=True,
            timeout=timeout,
            env=env,
        )
        duration_ms = round((time.monotonic() - t0) * 1000.0, 2)
        finished_at = _utc_now()
        parsed = None
        parse_error = None
        if parse_json and p.returncode == 0 and p.stdout.strip():
            try:
                parsed = json.loads(p.stdout.strip(), parse_constant=_reject_nan)
            except Exception as exc:
                parse_error = str(exc)
        rec = {
            "name": name,
            "cmd": cmd,
            "cwd": str(cwd),
            "started_at": started_at,
            "finished_at": finished_at,
            "duration_ms": duration_ms,
            "returncode": p.returncode,
            "stdout_bytes": len(p.stdout.encode("utf-8")),
            "stderr_bytes": len(p.stderr.encode("utf-8")),
            "stdout_sha256": _sha256_str(p.stdout),
            "stderr_sha256": _sha256_str(p.stderr),
            "stdout_excerpt": p.stdout[:240],
            "stderr_excerpt": p.stderr[:240],
            "input_hashes": input_hashes or {},
            "json_parsed": (parsed is not None) if parse_json else None,
            "json_parse_error": parse_error,
        }
        self.records.append(rec)
        return p.returncode, p.stdout, p.stderr, parsed

    def record_probe(self, name: str, details: dict[str, Any]) -> None:
        self.records.append({
            "name": name,
            "kind": "in_process_probe",
            "timestamp": _utc_now(),
            "details": details,
        })

    @property
    def failed_subprocesses(self) -> int:
        return sum(
            1 for r in self.records
            if "returncode" in r and r["returncode"] != 0
        )

    def write_atomic(self, target_path: pathlib.Path, metadata: dict[str, Any]) -> str:
        payload = {
            "schema_version": "V10.4.10",
            "evidence_type": "LIVE_PRODUCTION_RAW_EXECUTION_LOG",
            "metadata": metadata,
            "total_records": len(self.records),
            "failed_subprocesses": self.failed_subprocesses,
            "records": self.records,
        }
        raw = (json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
        target_path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(prefix=".ev_tmp_", dir=str(target_path.parent))
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(raw)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp_name, target_path)
        finally:
            if os.path.exists(tmp_name):
                os.unlink(tmp_name)
        return hashlib.sha256(raw).hexdigest()
