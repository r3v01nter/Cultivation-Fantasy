# -*- coding: utf-8 -*-
"""V10.4.4 Clean Clone Reproducibility Wrapper (mandatory --expected-head)."""
from __future__ import annotations
import argparse, os, pathlib, subprocess, sys

SCHEMA_VERSION = "V10.4.4"

def build_repro_cmd(pkg_dir: pathlib.Path, expected_head: str, repo_root: pathlib.Path | None = None) -> list[str]:
    if not expected_head or len(expected_head.strip()) != 40:
        raise ValueError("Mandatory 40-hex --expected-head required")
    entry = pkg_dir / "scripts/verify_package_manifest.py"
    rr = str((repo_root or pkg_dir.parent).resolve())
    return [sys.executable, str(entry), "--repo-root", rr, "--expected-head", expected_head.strip()]

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo-root", type=pathlib.Path, required=True)
    ap.add_argument("--expected-head", type=str, required=True)
    args = ap.parse_args()
    pkg_dir = pathlib.Path(__file__).resolve().parent.parent
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return subprocess.call(build_repro_cmd(pkg_dir, args.expected_head, args.repo_root), env=env)

if __name__ == "__main__":
    sys.exit(main())
