# -*- coding: utf-8 -*-
"""V10.4.3 Clean Clone Reproducibility Wrapper."""
from __future__ import annotations
import argparse, pathlib, subprocess, sys

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo-root", type=pathlib.Path, required=True)
    ap.add_argument("--expected-head", type=str, default=None)
    args = ap.parse_args()
    entry = pathlib.Path(__file__).resolve().parent / "verify_package_manifest.py"
    cmd = [sys.executable, str(entry), "--repo-root", str(args.repo_root.resolve())]
    if args.expected_head:
        cmd.extend(["--expected-head", args.expected_head])
    return subprocess.call(cmd)

if __name__ == "__main__":
    sys.exit(main())
