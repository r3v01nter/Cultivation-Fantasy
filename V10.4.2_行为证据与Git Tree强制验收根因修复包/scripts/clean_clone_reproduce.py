#!/usr/bin/env python3
"""V10.4.2 Clean-Clone End-to-End Reproduction Script (mandatory Git Tree VALID_TREE)."""
from __future__ import annotations

import pathlib
import subprocess
import sys

def main() -> int:
    repo_root = pathlib.Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else pathlib.Path(".").resolve()
    pkg_dir = repo_root / "V10.4.2_行为证据与Git Tree强制验收根因修复包"
    cmd = [
        sys.executable,
        str(pkg_dir / "scripts/verify_package_manifest.py"),
        "--repo-root", str(repo_root),
        "--prefix", "V10.4.2_行为证据与Git Tree强制验收根因修复包",
        "--ref", "HEAD",
    ]
    return subprocess.run(cmd).returncode

if __name__ == "__main__":
    sys.exit(main())
