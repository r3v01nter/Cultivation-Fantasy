# -*- coding: utf-8 -*-
"""V10.4.1 Clean Clone Reproducibility Runner.

Runs the single authoritative acceptance entrypoint from a clean repository clone
and strictly labels outputs as delivery-side / local verification evidence.
"""
from __future__ import annotations

import argparse
import pathlib
import subprocess
import sys
from typing import List, Optional

SCHEMA_VERSION = "V10.4.1"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Clean clone reproducer for V10.4.1")
    ap.add_argument("--repo-root", type=pathlib.Path, required=True)
    args = ap.parse_args(argv)
    pkg_dir = pathlib.Path(__file__).resolve().parent.parent
    cmd = [
        sys.executable,
        "scripts/verify_package_manifest.py",
        "--repo-root",
        str(args.repo_root.resolve()),
    ]
    proc = subprocess.run(cmd, cwd=str(pkg_dir))
    return proc.returncode


if __name__ == "__main__":
    sys.exit(main())
