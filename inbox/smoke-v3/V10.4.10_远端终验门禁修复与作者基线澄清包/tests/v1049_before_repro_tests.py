#!/usr/bin/env python3
"""V10.4.10 Before-Fix Defect Reproduction Suite against Read-Only Frozen V10.4.9.

Operates ONLY on isolated temporary copies (never modifies frozen V10.4.9!).
Proves the exact pre-fix failures of V49-01, V49-02, V49-03, V49-05, and V49-09.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile


def _git(args: list[str], cwd: pathlib.Path) -> str:
    p = subprocess.run(["git"] + args, cwd=str(cwd), capture_output=True, text=True, check=True)
    return p.stdout.strip()


def run_repro(v9_dir: pathlib.Path) -> dict:
    results = []
    if not v9_dir.is_dir():
        return {"v9_present": False, "all_reproduced": False, "results": []}

    tmp = pathlib.Path(tempfile.mkdtemp(prefix="v1049_before_repro_"))
    try:
        # Build isolated temp git repo with bare origin containing V10.4.9
        bare = tmp / "other_repo.git"
        work = tmp / "work"
        bare.mkdir()
        work.mkdir()
        _git(["init", "--bare", "-b", "main"], bare)
        _git(["init", "-b", "main"], work)
        _git(["config", "user.email", "audit@example.com"], work)
        _git(["config", "user.name", "Audit"], work)

        pkg_dst = work / "inbox" / "gemini" / "待交付" / v9_dir.name
        shutil.copytree(v9_dir, pkg_dst)
        (work / "README_OUTSIDE.md").write_text("outside baseline\n", encoding="utf-8")
        _git(["add", "."], work)
        _git(["commit", "-m", "baseline v1049"], work)
        head = _git(["rev-parse", "HEAD"], work)
        _git(["remote", "add", "origin", str(bare)], work)
        _git(["push", "origin", "main"], work)

        # BEFORE-V49-01: V10.4.9 Final mode WITHOUT --github-api-tree-json!
        vpm9 = pkg_dst / "scripts" / "verify_package_manifest.py"
        p1 = subprocess.run(
            [sys.executable, "-B", str(vpm9), "--pkg-dir", str(pkg_dst), "--repo-root", str(work),
             "--final-remote-release", "--expected-head", head, "--skip-mutations", "--json"],
            capture_output=True, text=True, cwd=str(work),
        )
        # Note: historical dirs aren't in work, so check specifically that api_tree_p is None did NOT add any API tree error
        j1 = json.loads(p1.stdout) if p1.stdout.strip().startswith("{") else {}
        v49_01_repro = (
            "GITHUB_API_TREE_MISMATCH" not in j1.get("errors", [])
            and "FINAL_MISSING_API_TREE_ARG" not in j1.get("errors", [])
            and j1.get("github_api_tree_verified") is False
            and ("api_tree_p is None or github_api_tree_verified" in vpm9.read_text(encoding="utf-8"))
        )
        results.append({
            "id": "BEFORE-V49-01",
            "defect": "V10.4.9 Final mode omits API Tree without failing API tree check",
            "reproduced": v49_01_repro,
            "v1049_github_api_tree_verified": j1.get("github_api_tree_verified"),
            "v1049_errors_sample": j1.get("errors", [])[:5],
        })

        # BEFORE-V49-02: Modify outside tracked file + add outside untracked file -> V10.4.9 still says CLEAN!
        (work / "README_OUTSIDE.md").write_text("DIRTY OUTSIDE TRACKED\n", encoding="utf-8")
        (work / "UNTRACKED_OUTSIDE.txt").write_text("untracked\n", encoding="utf-8")
        sys.path.insert(0, str(pkg_dst / "scripts"))
        import evidence_writer as ew9
        import production_collectors as pc9
        gt9 = pc9.collect_git_tree_state(pkg_dst, work, head, "FINAL_REMOTE_RELEASE", ew9.EvidenceRecorder(), None)
        v49_02_repro = (gt9["git_status"] == "CLEAN" and gt9["tracked_files_clean"] is True)
        results.append({
            "id": "BEFORE-V49-02",
            "defect": "V10.4.9 reports CLEAN despite out-of-package tracked dirty + untracked files",
            "reproduced": v49_02_repro,
            "v1049_git_status": gt9["git_status"],
            "v1049_tracked_files_clean": gt9["tracked_files_clean"],
        })

        # BEFORE-V49-03: origin points to local bare repo (NOT r3v01nter/Cultivation-Fantasy) -> V10.4.9 accepts remote_head!
        v49_03_repro = (gt9["remote_head"] == head and gt9["remote_head_status"] == "VERIFIED")
        results.append({
            "id": "BEFORE-V49-03",
            "defect": "V10.4.9 accepts arbitrary origin URL without verifying r3v01nter/Cultivation-Fantasy",
            "reproduced": v49_03_repro,
            "v1049_remote_head_status": gt9["remote_head_status"],
        })

        # BEFORE-V49-05 & BEFORE-V49-09: Static evidence of exact lines in frozen V10.4.9 production_collectors.py
        pc9_src = (v9_dir / "scripts" / "production_collectors.py").read_text(encoding="utf-8")
        v49_05_repro = ('attacks_caught = int(mutation_json.get("passed_count", 0))' in pc9_src and '"ast_attacks_caught": attacks_caught' in pc9_src)
        v49_09_repro = ('"FINAL_REMOTE_RELEASE" in vpm_src and "remote_head" in vpm_src' in pc9_src)
        results.append({
            "id": "BEFORE-V49-05",
            "defect": "V10.4.9 writes total mutation passed_count directly into ast_attacks_caught",
            "reproduced": v49_05_repro,
        })
        results.append({
            "id": "BEFORE-V49-09",
            "defect": "V10.4.9 computes remote_head_binding_enforced via source string-contains proxy",
            "reproduced": v49_09_repro,
        })

        return {
            "v9_present": True,
            "all_reproduced": all(r["reproduced"] for r in results),
            "reproduced_count": sum(1 for r in results if r["reproduced"]),
            "total": len(results),
            "results": results,
        }
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--v9-dir", required=True)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    res = run_repro(pathlib.Path(args.v9_dir).resolve())
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"[V10.4.9 BEFORE-REPRO] reproduced={res.get('reproduced_count')}/{res.get('total')}")
    return 0 if res.get("all_reproduced") else 1


if __name__ == "__main__":
    raise SystemExit(main())
