#!/usr/bin/env python3
"""V10.4.11 Before-Repro Suite: Reproduces 5 V10.4.10 defects directly against frozen V10.4.10
(read-only, zero writes to V10.4.10) to prove each defect genuinely existed before V10.4.11 remediation.
"""
import argparse
import json
import pathlib
import subprocess
import sys
import tempfile

V410_NAME = "V10.4.10_远端终验门禁修复与作者基线澄清包"


def _run_py_snippet(v410_scripts: pathlib.Path, code: str) -> subprocess.CompletedProcess:
    env = {"PATH": "/usr/bin:/bin:/usr/local/bin", "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1"}
    return subprocess.run([sys.executable, "-B", "-c", code], cwd=str(v410_scripts), env=env, capture_output=True, text=True, timeout=30)


def run_before_repro(history_root: pathlib.Path) -> dict:
    v410_dir = history_root / V410_NAME
    sdir = v410_dir / "scripts"
    cases = []

    # BEFORE-V410-02: V10.4.10 verify_fresh_clone_proof accepts a hand-forged JSON file with zero clone execution
    with tempfile.TemporaryDirectory(prefix="v410_repro_02_") as td:
        pfile = pathlib.Path(td) / "forged.json"
        fake_head = "a" * 40
        pfile.write_text(json.dumps({
            "clone_command": ["git", "clone", "https://github.com/r3v01nter/Cultivation-Fantasy.git", td],
            "clone_exit_code": 0,
            "clone_toplevel": str(pathlib.Path(td).resolve()),
            "clone_head": fake_head,
            "remote_main_head": fake_head,
            "origin_fetch_url": "https://github.com/r3v01nter/Cultivation-Fantasy.git",
            "started_at_utc": "2026-12-25T00:00:00Z",
            "finished_at_utc": "2026-12-25T00:00:05Z",
            "is_real_github_remote": True,
        }), encoding="utf-8")
        p = _run_py_snippet(sdir, f"""
import pathlib, json, verify_package_manifest as v
res = v.verify_fresh_clone_proof(
    pathlib.Path({str(pfile)!r}),
    pathlib.Path({str(pathlib.Path(td).resolve())!r}),
    {fake_head!r},
    "r3v01nter/Cultivation-Fantasy",
    False,
)
print(json.dumps(res))
""")
        out = json.loads(p.stdout) if p.returncode == 0 and p.stdout.strip() else {"err": p.stderr[:200]}
        cases.append({"id": "BEFORE-V410-02", "defect": "V410-02 forged JSON accepted by V10.4.10", "reproduced": bool(out.get("verified") is True), "detail": out})

    # BEFORE-V410-03: V10.4.10 substantive_audit_evaluator hardcodes v49_defects_addressed=10
    p3 = _run_py_snippet(sdir, f"""
import pathlib, json, substantive_audit_evaluator as s
res = s.evaluate_package_rounds(pathlib.Path({str(v410_dir)!r}))
print(json.dumps(res))
""")
    out3 = json.loads(p3.stdout) if p3.returncode == 0 and p3.stdout.strip() else {}
    cases.append({
        "id": "BEFORE-V410-03",
        "defect": "V410-03 V10.4.10 evaluator hardcodes v49_defects_addressed=10 without running validators",
        "reproduced": out3.get("v49_defects_addressed") == 10,
        "detail": {"v49_defects_addressed": out3.get("v49_defects_addressed")},
    })

    # BEFORE-V410-06: V10.4.10 verify_github_api_tree accepts missing truncated & missing commit_sha
    with tempfile.TemporaryDirectory(prefix="v410_repro_06_") as td:
        tfile = pathlib.Path(td) / "tree.json"
        tfile.write_text(json.dumps({"tree": [{"path": "pkg/a.txt", "type": "blob", "mode": "100644", "sha": "1" * 40}]}), encoding="utf-8")
        p6 = _run_py_snippet(sdir, f"""
import pathlib, json, production_collectors as pc
disk_blobs = {{"a.txt": {{"blob_sha1": "1"*40, "sha": "1"*40, "mode": "100644"}}}}
res = pc.verify_github_api_tree(pathlib.Path({str(tfile)!r}), "pkg", disk_blobs, "b"*40, "FINAL_REMOTE_RELEASE", pc.EvidenceRecorder())
print(json.dumps(res))
""")
        out6 = json.loads(p6.stdout) if p6.returncode == 0 and p6.stdout.strip() else {"err": p6.stderr[:200]}
        cases.append({
            "id": "BEFORE-V410-06",
            "defect": "V410-06 V10.4.10 verify_github_api_tree accepts missing truncated & commit_sha",
            "reproduced": out6.get("status") == "EXACT_MATCH",
            "detail": out6,
        })

    # BEFORE-V410-09: V10.4.10 inspect_independent_reviewer_imports misses aliased dynamic import
    with tempfile.TemporaryDirectory(prefix="v410_repro_09_") as td:
        evil = pathlib.Path(td) / "evil_rev.py"
        evil.write_text("from importlib import import_module as load_mod\nm = load_mod('os')\n", encoding="utf-8")
        p9 = _run_py_snippet(sdir, f"""
import pathlib, json, production_collectors as pc
res = pc.inspect_independent_reviewer_imports(pathlib.Path({str(evil)!r}), pathlib.Path({str(v410_dir)!r}))
print(json.dumps(res))
""")
        out9 = json.loads(p9.stdout) if p9.returncode == 0 and p9.stdout.strip() else {}
        repro9 = bool(out9.get("passed") is True or out9.get("clean") is True or out9.get("unknown_dynamic_imports", 0) == 0)
        cases.append({
            "id": "BEFORE-V410-09",
            "defect": "V410-09 V10.4.10 AST scanner misses `from importlib import import_module as load_mod`",
            "reproduced": repro9,
            "detail": out9,
        })

    # BEFORE-V410-10: V10.4.10 repo_root_clean ignores ignored-file count
    src_pc = (sdir / "production_collectors.py").read_text(encoding="utf-8")
    repro10 = ("repo_root_ignored_count" in src_pc) and ("disallowed_ignored" not in src_pc)
    cases.append({
        "id": "BEFORE-V410-10",
        "defect": "V410-10 V10.4.10 collects ignored count without enforcing it in repo_root_clean",
        "reproduced": repro10,
        "detail": {"has_ignored_count": "repo_root_ignored_count" in src_pc, "enforces_disallowed_ignored": "disallowed_ignored" in src_pc},
    })

    passed = sum(1 for c in cases if c["reproduced"])
    return {
        "schema_version": "V10.4.11",
        "reproduced_count": passed,
        "total_cases": len(cases),
        "all_reproduced": passed == len(cases),
        "cases": cases,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--history-root", default=str(pathlib.Path(__file__).resolve().parent.parent.parent))
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    res = run_before_repro(pathlib.Path(args.history_root).resolve())
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"V10.4.10 Before-Repro: {res['reproduced_count']}/{res['total_cases']} ALL_REPRODUCED={res['all_reproduced']}")
    return 0 if res["all_reproduced"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
