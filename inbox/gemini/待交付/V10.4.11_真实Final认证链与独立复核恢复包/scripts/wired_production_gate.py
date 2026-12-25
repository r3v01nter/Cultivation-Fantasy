#!/usr/bin/env python3
"""V10.4.11 Wired Production Gate: Runs all 12 real live validators via subprocess/JSON parsing.
Zero fabricated fields, zero __import__, zero hardcoded pass flags.
"""
import argparse
import json
import pathlib
import subprocess
import sys

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from v10411_common import VERSION, build_safe_subprocess_env


def _run_json_validator(name: str, cmd: list, cwd: pathlib.Path) -> dict:
    env = build_safe_subprocess_env()
    p = subprocess.run(cmd, cwd=str(cwd), env=env, capture_output=True, text=True, timeout=120)
    parsed = None
    parse_err = ""
    raw = (p.stdout or "").strip()
    if raw:
        try:
            parsed = json.loads(raw)
        except Exception as e:
            idx = raw.find("{")
            if idx >= 0:
                try:
                    parsed = json.loads(raw[idx:])
                except Exception as e2:
                    parse_err = str(e2)
            else:
                parse_err = str(e)
    ok = p.returncode == 0 and isinstance(parsed, dict)
    if ok:
        for flag in ("passed", "all_passed", "ok", "valid"):
            if flag in parsed and parsed[flag] is False:
                ok = False
    return {
        "validator": name,
        "returncode": p.returncode,
        "passed": ok,
        "parse_error": parse_err,
        "summary": parsed if isinstance(parsed, dict) else {"raw_stdout": raw[:300]},
    }


def run_all_12_validators(pkg_dir: pathlib.Path, history_root: pathlib.Path, repo_root: pathlib.Path = None) -> dict:
    sdir = pkg_dir / "scripts"
    py = sys.executable
    validators = [
        ("d07_primary_sim", [py, "-B", str(sdir / "d07_primary_sim.py")], pkg_dir),
        ("d07_independent_verifier", [py, "-B", str(sdir / "d07_independent_verifier.py")], pkg_dir),
        ("hydrology_36h_verifier", [py, "-B", str(sdir / "hydrology_36h_verifier.py")], pkg_dir),
        ("calendar_age_audit", [py, "-B", str(sdir / "calendar_age_audit.py")], pkg_dir),
        ("cf_batch_runner", [py, "-B", str(sdir / "cf_batch_runner.py")], pkg_dir),
        ("narrative_structure_verifier", [py, "-B", str(sdir / "narrative_structure_verifier.py")], pkg_dir),
        ("path_c_doc_verifier", [py, "-B", str(sdir / "path_c_doc_verifier.py")], pkg_dir),
        ("repo_consistency_scanner", [py, "-B", str(sdir / "repo_consistency_scanner.py")], pkg_dir),
        ("package_metadata_checker", [py, "-B", str(sdir / "package_metadata_checker.py"), "--pkg-dir", str(pkg_dir), "--json"], pkg_dir),
        ("historical_baseline_verifier", [py, "-B", str(sdir / "historical_baseline_verifier.py"), "--pkg-dir", str(pkg_dir), "--history-root", str(history_root), "--json"], pkg_dir),
        ("character_causality_verifier", [py, "-B", str(sdir / "character_causality_verifier.py"), "--pkg-dir", str(pkg_dir), "--json"], pkg_dir),
        ("gate_lifecycle_verifier", [py, "-B", str(sdir / "gate_lifecycle_verifier.py"), "--pkg-dir", str(pkg_dir), "--json"] + (["--repo-root", str(repo_root)] if repo_root else []), pkg_dir),
    ]
    results = []
    passed_count = 0
    for name, cmd, cwd in validators:
        r = _run_json_validator(name, cmd, cwd)
        results.append(r)
        if r["passed"]:
            passed_count += 1
    return {
        "schema_version": VERSION,
        "validators_total": len(validators),
        "validators_passed": passed_count,
        "all_passed": passed_count == len(validators),
        "results": results,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pkg-dir", default=str(SCRIPT_DIR.parent))
    ap.add_argument("--history-root", default=str(SCRIPT_DIR.parent.parent))
    ap.add_argument("--repo-root", default=None)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    rr = pathlib.Path(args.repo_root).resolve() if args.repo_root else None
    res = run_all_12_validators(pathlib.Path(args.pkg_dir).resolve(), pathlib.Path(args.history_root).resolve(), rr)
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"Wired Production Gate: {res['validators_passed']}/{res['validators_total']} PASS={res['all_passed']}")
    return 0 if res["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
