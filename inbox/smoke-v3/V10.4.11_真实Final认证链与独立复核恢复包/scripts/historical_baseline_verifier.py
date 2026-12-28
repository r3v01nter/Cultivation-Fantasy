#!/usr/bin/env python3
"""V10.4.11 Historical Frozen Baseline Verifier (V10.4.5 - V10.4.10, 580 files)."""
import argparse
import json
import os
import pathlib
import sys

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from v10411_common import HISTORICAL_PACKAGES, VERSION, sha256_file


def load_baselines(pkg_dir: pathlib.Path) -> dict:
    s1_path = pkg_dir / "evidence" / "historical_frozen_baselines_v1045_v1047.json"
    s2_path = pkg_dir / "evidence" / "historical_frozen_baselines_v1048_v10410.json"
    merged = {}
    for sp in (s1_path, s2_path):
        if not sp.is_file():
            raise FileNotFoundError(f"Missing baseline shard: {sp}")
        obj = json.loads(sp.read_text(encoding="utf-8"))
        merged.update(obj.get("packages", {}))
    return merged


def verify_historical_baselines(pkg_dir: pathlib.Path, history_root: pathlib.Path) -> dict:
    baselines = load_baselines(pkg_dir)
    expected_versions = [v for v, _ in HISTORICAL_PACKAGES]
    per_version = {}
    errors = []
    total_expected = 0
    total_verified = 0

    for ver, dname in HISTORICAL_PACKAGES:
        b = baselines.get(ver)
        if not b:
            errors.append(f"HIST_BASELINE_MISSING:{ver}")
            per_version[ver] = {"passed": False, "reason": "BASELINE_MISSING"}
            continue
        hdir = history_root / dname
        if not hdir.is_dir():
            errors.append(f"HIST_DIR_MISSING:{ver}:{dname}")
            per_version[ver] = {"passed": False, "reason": "DIR_MISSING"}
            continue
        expected_files = b.get("files", {})
        actual_files = {}
        for r, dirs, fns in os.walk(hdir):
            dirs[:] = sorted([d for d in dirs if d != "__pycache__"])
            for fn in sorted(fns):
                if fn.endswith(".pyc"):
                    continue
                fp = pathlib.Path(r) / fn
                rel = fp.relative_to(hdir).as_posix()
                actual_files[rel] = fp

        v_errors = []
        for rel, meta in expected_files.items():
            total_expected += 1
            if rel not in actual_files:
                v_errors.append(f"HIST_FILE_MISSING:{ver}:{rel}")
                continue
            actual_sha = sha256_file(actual_files[rel])
            actual_size = actual_files[rel].stat().st_size
            if actual_sha != meta["sha256"] or actual_size != meta["size"]:
                v_errors.append(f"HIST_SHA_MISMATCH:{ver}:{rel}")
            else:
                total_verified += 1
        extra = sorted(set(actual_files.keys()) - set(expected_files.keys()))
        for ex in extra:
            v_errors.append(f"HIST_EXTRA_FILE:{ver}:{ex}")
        if len(actual_files) != b.get("file_count"):
            v_errors.append(f"HIST_COUNT_MISMATCH:{ver}:{len(actual_files)}!={b.get('file_count')}")

        errors.extend(v_errors)
        per_version[ver] = {
            "dir_name": dname,
            "expected_count": b.get("file_count"),
            "actual_count": len(actual_files),
            "passed": len(v_errors) == 0,
            "errors": v_errors[:10],
        }

    return {
        "schema_version": VERSION,
        "versions_checked": expected_versions,
        "total_expected_files": total_expected,
        "total_verified_files": total_verified,
        "per_version": per_version,
        "all_passed": len(errors) == 0 and total_verified == total_expected and len(per_version) == len(expected_versions),
        "errors": errors[:30],
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Verify V10.4.5-V10.4.10 frozen historical baselines")
    ap.add_argument("--pkg-dir", default=str(SCRIPT_DIR.parent))
    ap.add_argument("--history-root", default=str(SCRIPT_DIR.parent.parent))
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    res = verify_historical_baselines(pathlib.Path(args.pkg_dir).resolve(), pathlib.Path(args.history_root).resolve())
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"Historical Baselines: {res['total_verified_files']}/{res['total_expected_files']} PASS={res['all_passed']}")
    return 0 if res["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
