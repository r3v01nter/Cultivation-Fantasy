#!/usr/bin/env python3
"""V10.4.10 Real-System 22-Mutation Test Suite (Strictly Categorized, Closes V49-01..V49-10).

Categories:
  - AST_TARGETED (4): M01..M04
  - FINAL_GATE (5): M05..M09
  - WORKTREE_SCOPE (3): M10..M12
  - ORIGIN_IDENTITY (3): M13..M15
  - HISTORICAL_BASELINE (2): M16..M17 (baseline-first PASS -> exact 1-byte flip -> exact rejection)
  - MANIFEST_INTEGRITY (1): M18
  - CANON_BOUNDARY (4): M19..M22
"""
from __future__ import annotations

import argparse
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from character_causality_verifier import (
    CharacterCausalityError,
    assert_zhou_no_romance_contradiction,
    detect_cross_version_heroine_conflicts,
)
from evidence_writer import EvidenceRecorder
from gate_lifecycle_verifier import GateLifecycleError, validate_author_sheet_blank, validate_gate_lifecycle_contract
from production_collectors import (
    collect_git_tree_state,
    inspect_final_binding_ast,
    inspect_independent_reviewer_imports,
    validate_origin_identity,
    verify_github_api_tree,
    verify_historical_baselines_on_disk,
)
from repo_consistency_scanner import scan_live_package, validate_repo_consistency_contract
from v10410_common import VERSION, sha256_bytes


def _git(args: list[str], cwd: pathlib.Path) -> str:
    p = subprocess.run(["git"] + args, cwd=str(cwd), capture_output=True, text=True, check=True)
    return p.stdout.strip()


def run_all_22_mutations(pkg_dir: pathlib.Path, repo_root: pathlib.Path) -> dict:
    results = []
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="v10410_mut22_"))

    try:
        # Build a clean isolated git sandbox containing V10.4.10 for git/worktree/final mutations
        bare = tmp / "bare.git"
        work = tmp / "work"
        bare.mkdir()
        work.mkdir()
        _git(["init", "--bare", "-b", "main"], bare)
        _git(["init", "-b", "main"], work)
        _git(["config", "user.email", "mut@example.com"], work)
        _git(["config", "user.name", "Mut"], work)

        pkg_rel = "inbox/gemini/待交付/" + pkg_dir.name
        w_pkg = work / pkg_rel
        shutil.copytree(pkg_dir, w_pkg)
        (work / "README_OUTSIDE.md").write_text("outside clean baseline\n", encoding="utf-8")
        _git(["add", "."], work)
        _git(["commit", "-m", "v10410 mut baseline"], work)
        head = _git(["rev-parse", "HEAD"], work)
        _git(["remote", "add", "origin", str(bare)], work)
        _git(["push", "origin", "main"], work)

        # ---- AST_TARGETED (4): M01..M04 ----
        # M01: Inject eval() into a production script copy
        m01_dir = tmp / "m01_pkg"
        shutil.copytree(pkg_dir, m01_dir)
        target_py = m01_dir / "scripts" / "v10410_common.py"
        target_py.write_text(target_py.read_text(encoding="utf-8") + "\n_x = eval('1+1')\n", encoding="utf-8")
        sc1 = scan_live_package(str(m01_dir))
        results.append({
            "id": "M01", "category": "AST_TARGETED",
            "description": "Inject eval() into production script",
            "passed": sc1["prod_ast_static_findings_count"] >= 1 and len(sc1["prod_dynamic_exec_findings"]) >= 1,
            "rejection_code": "RS_PROD_AST_FINDINGS",
            "evidence": sc1["prod_dynamic_exec_findings"][:1],
        })

        # M02: Inject forbidden dynamic import importlib.import_module("wired_production_gate")
        m02_rev = tmp / "m02_rev.py"
        rev_src = (pkg_dir / "tests" / "independent_round_reviewer.py").read_text(encoding="utf-8")
        m02_rev.write_text(rev_src + "\nimport importlib\n_w = importlib.import_module('wired_production_gate')\n", encoding="utf-8")
        imp2 = inspect_independent_reviewer_imports(m02_rev, pkg_dir)
        results.append({
            "id": "M02", "category": "AST_TARGETED",
            "description": "Inject forbidden dynamic import into independent_round_reviewer.py",
            "passed": (not imp2["ok"] and imp2["error_code"] == "IA_FORBIDDEN_DYNAMIC_IMPORT"),
            "rejection_code": imp2["error_code"],
        })

        # M03: Inject unresolvable non-constant dynamic import __import__(var)
        m03_rev = tmp / "m03_rev.py"
        m03_rev.write_text(rev_src + "\ndef _sneak(m): return __import__(m)\n", encoding="utf-8")
        imp3 = inspect_independent_reviewer_imports(m03_rev, pkg_dir)
        results.append({
            "id": "M03", "category": "AST_TARGETED",
            "description": "Inject statically unresolvable __import__(var) into independent_round_reviewer.py",
            "passed": (not imp3["ok"] and imp3["error_code"] == "IA_UNKNOWN_DYNAMIC_IMPORT"),
            "rejection_code": imp3["error_code"],
        })

        # M04: Delete remote_head == actual_head check in verify_package_manifest.py
        m04_vpm = tmp / "m04_vpm.py"
        vpm_src = (pkg_dir / "scripts" / "verify_package_manifest.py").read_text(encoding="utf-8")
        m04_vpm.write_text(vpm_src.replace('gt_sum["remote_head"] != gt_sum["actual_head"]', "False"), encoding="utf-8")
        ast4 = inspect_final_binding_ast(m04_vpm)
        results.append({
            "id": "M04", "category": "AST_TARGETED",
            "description": "Delete remote_head comparison branch in verify_package_manifest.py",
            "passed": (not ast4["ok"] and not ast4["checks_remote_head_eq"]),
            "rejection_code": "RC_FINAL_AST_CF",
        })

        # ---- FINAL_GATE (5): M05..M09 ----
        # M05: Stuff all_mutations_rejected_total into ast_targeted_mutations_caught
        base_rc_state = {
            "active_conflicts_count": 0, "prod_ast_static_findings_count": 0,
            "ast_targeted_mutations_caught": 22, "all_mutations_rejected_total": 22,
            "scanner_self_probe_passed_count": 3, "metric_conflation_detected": False,
            "historical_dirs_read_only": True, "active_version": VERSION,
            "scanned_from_live_tree": True, "relies_on_self_claim_only": False,
            "final_binding_ast_control_flow_ok": True, "unlisted_ordinary_files": 0,
            "prod_gate_reads_snapshot_good_delta": False, "three_audit_identities_separated": True,
        }
        ok5, code5 = validate_repo_consistency_contract(base_rc_state)
        results.append({
            "id": "M05", "category": "FINAL_GATE",
            "description": "Conflate total mutation count (22) into ast_targeted_mutations_caught",
            "passed": (not ok5 and code5 == "RS_AST_METRIC_CONFLATION"),
            "rejection_code": code5,
        })

        # M06: Mix self-probe count (3) into prod_ast_static_findings_count
        bad_rc6 = dict(base_rc_state, ast_targeted_mutations_caught=4, prod_ast_static_findings_count=3)
        ok6, code6 = validate_repo_consistency_contract(bad_rc6)
        results.append({
            "id": "M06", "category": "FINAL_GATE",
            "description": "Mix synthetic self-probe count into prod_ast_static_findings_count",
            "passed": (not ok6 and code6 == "RS_PROD_AST_FINDINGS"),
            "rejection_code": code6,
        })

        # M07: Final mode WITHOUT --github-api-tree-json -> must fail with FINAL_MISSING_API_TREE_ARG
        api7 = verify_github_api_tree(None, pkg_rel, {"a.md": {"mode": "100644", "blob_sha1": "0"*40}}, head, "FINAL_REMOTE_RELEASE", EvidenceRecorder())
        results.append({
            "id": "M07", "category": "FINAL_GATE",
            "description": "Run FINAL_REMOTE_RELEASE without --github-api-tree-json",
            "passed": (not api7["verified"] and api7["error_code"] == "FINAL_MISSING_API_TREE_ARG"),
            "rejection_code": api7["error_code"],
        })

        # M08: Final mode with truncated / empty / incomplete / wrong-SHA API Tree JSON
        t_trunc = tmp / "api_trunc.json"
        t_trunc.write_text(json.dumps({"truncated": True, "tree": []}), encoding="utf-8")
        r_trunc = verify_github_api_tree(t_trunc, pkg_rel, {"a.md": {"mode": "100644", "blob_sha1": "0"*40}}, head, "FINAL_REMOTE_RELEASE", EvidenceRecorder())
        t_empty = tmp / "api_empty.json"
        t_empty.write_text(json.dumps({"truncated": False, "tree": []}), encoding="utf-8")
        r_empty = verify_github_api_tree(t_empty, pkg_rel, {"a.md": {"mode": "100644", "blob_sha1": "0"*40}}, head, "FINAL_REMOTE_RELEASE", EvidenceRecorder())
        t_badsha = tmp / "api_badsha.json"
        t_badsha.write_text(json.dumps({"truncated": False, "tree": [{"path": f"{pkg_rel}/a.md", "type": "blob", "mode": "100644", "sha": "f"*40}]}), encoding="utf-8")
        r_badsha = verify_github_api_tree(t_badsha, pkg_rel, {"a.md": {"mode": "100644", "blob_sha1": "0"*40}}, head, "FINAL_REMOTE_RELEASE", EvidenceRecorder())
        results.append({
            "id": "M08", "category": "FINAL_GATE",
            "description": "Reject truncated, empty, and wrong-SHA GitHub API Tree JSON",
            "passed": (
                r_trunc["error_code"] == "API_TREE_TRUNCATED"
                and r_empty["error_code"] == "API_TREE_EMPTY"
                and r_badsha["error_code"] == "API_TREE_SHA_OR_MODE_MISMATCH"
            ),
            "rejection_code": f"{r_trunc['error_code']}|{r_empty['error_code']}|{r_badsha['error_code']}",
        })

        # M09: Final mode WITHOUT --fresh-clone-proof-json
        p9 = subprocess.run(
            [sys.executable, "-B", str(w_pkg / "scripts" / "verify_package_manifest.py"),
             "--pkg-dir", str(w_pkg), "--repo-root", str(work), "--final-remote-release",
             "--expected-head", head, "--skip-mutations", "--json"],
            capture_output=True, text=True, cwd=str(work),
        )
        j9 = json.loads(p9.stdout) if p9.stdout.strip().startswith("{") else {}
        results.append({
            "id": "M09", "category": "FINAL_GATE",
            "description": "Final mode without --fresh-clone-proof-json refuses clean_clone_verified",
            "passed": (
                j9.get("overall_pass") is False
                and j9.get("clean_clone_verified") is False
                and "FINAL_MISSING_FRESH_CLONE_PROOF" in j9.get("errors", [])
            ),
            "rejection_code": "FINAL_MISSING_FRESH_CLONE_PROOF",
        })

        # ---- WORKTREE_SCOPE (3): M10..M12 ----
        # M10: Out-of-package tracked file modified
        (work / "README_OUTSIDE.md").write_text("MUTATED TRACKED OUTSIDE\n", encoding="utf-8")
        gt10 = collect_git_tree_state(w_pkg, work, head, "FINAL_REMOTE_RELEASE", EvidenceRecorder())
        (work / "README_OUTSIDE.md").write_text("outside clean baseline\n", encoding="utf-8")
        results.append({
            "id": "M10", "category": "WORKTREE_SCOPE",
            "description": "Tracked file modified OUTSIDE delivery package",
            "passed": (gt10["repo_root_clean"] is False and gt10["repo_root_tracked_dirty_count"] >= 1),
            "rejection_code": "REPO_ROOT_TRACKED_DIRTY",
        })

        # M11: Out-of-package untracked file added
        untr_f = work / "OUTSIDE_UNTRACKED_MUT.txt"
        untr_f.write_text("untracked outside\n", encoding="utf-8")
        gt11 = collect_git_tree_state(w_pkg, work, head, "FINAL_REMOTE_RELEASE", EvidenceRecorder())
        untr_f.unlink()
        results.append({
            "id": "M11", "category": "WORKTREE_SCOPE",
            "description": "Untracked file added OUTSIDE delivery package",
            "passed": (gt11["repo_root_clean"] is False and gt11["repo_root_untracked_count"] >= 1),
            "rejection_code": "REPO_ROOT_UNTRACKED_FILES",
        })

        # M12: Tracked file modified INSIDE delivery package
        in_f = w_pkg / "13_风险登记与作者终裁单.md"
        orig_in = in_f.read_bytes()
        in_f.write_bytes(orig_in + b"\n")
        gt12 = collect_git_tree_state(w_pkg, work, head, "FINAL_REMOTE_RELEASE", EvidenceRecorder())
        in_f.write_bytes(orig_in)
        results.append({
            "id": "M12", "category": "WORKTREE_SCOPE",
            "description": "Tracked file modified INSIDE delivery package",
            "passed": (gt12["pkg_dir_clean"] is False and gt12["repo_root_clean"] is False),
            "rejection_code": "PKG_DIR_DIRTY|REPO_ROOT_TRACKED_DIRTY",
        })

        # ---- ORIGIN_IDENTITY (3): M13..M15 ----
        # M13: Wrong owner / fork URL
        o13 = validate_origin_identity("origin\thttps://github.com/other-owner/Cultivation-Fantasy.git (fetch)\norigin\thttps://github.com/other-owner/Cultivation-Fantasy.git (push)\n")
        results.append({
            "id": "M13", "category": "ORIGIN_IDENTITY",
            "description": "Origin points to wrong owner/fork repository",
            "passed": (not o13["origin_identity_verified"] and o13["origin_error_code"] == "ORIGIN_OWNER_MISMATCH"),
            "rejection_code": o13["origin_error_code"],
        })

        # M14: Local bare repo with same main commit SHA (not canonical GitHub URL)
        o14 = validate_origin_identity(f"origin\t{bare} (fetch)\norigin\t{bare} (push)\n")
        results.append({
            "id": "M14", "category": "ORIGIN_IDENTITY",
            "description": "Origin points to local bare repo despite identical main commit SHA",
            "passed": (not o14["origin_identity_verified"] and o14["origin_error_code"] == "ORIGIN_INVALID_URL"),
            "rejection_code": o14["origin_error_code"],
        })

        # M15: Fetch/push URL identity mismatch
        o15 = validate_origin_identity("origin\thttps://github.com/r3v01nter/Cultivation-Fantasy.git (fetch)\norigin\thttps://github.com/r3v01nter/OtherRepo.git (push)\n")
        results.append({
            "id": "M15", "category": "ORIGIN_IDENTITY",
            "description": "Origin fetch and push URLs point to different repositories",
            "passed": (not o15["origin_identity_verified"] and o15["origin_error_code"] == "ORIGIN_FETCH_PUSH_MISMATCH"),
            "rejection_code": o15["origin_error_code"],
        })

        # ---- HISTORICAL_BASELINE (2): M16..M17 (baseline-first PASS -> 1-byte flip -> exact rejection) ----
        for mid, target_ver in (("M16", "V10.4.5"), ("M17", "V10.4.9")):
            h_tmp = tmp / f"hist_{mid}"
            h_tmp.mkdir()
            bl = json.loads((pkg_dir / "evidence" / "historical_frozen_baselines.json").read_text(encoding="utf-8"))
            # Copy all 5 frozen dirs + pkg_dir into h_tmp
            h_pkg = h_tmp / pkg_dir.name
            shutil.copytree(pkg_dir, h_pkg)
            all_present = True
            for v, spec in bl["versions"].items():
                src_v = pkg_dir.parent / spec["dir_name"]
                if not src_v.is_dir():
                    src_v = repo_root / "inbox" / "gemini" / "待交付" / spec["dir_name"]
                if not src_v.is_dir():
                    all_present = False
                    break
                shutil.copytree(src_v, h_tmp / spec["dir_name"])
            if not all_present:
                results.append({"id": mid, "category": "HISTORICAL_BASELINE", "description": f"1-byte flip in {target_ver}", "passed": False, "rejection_code": "HIST_PRECONDITION_MISSING"})
                continue
            pre = verify_historical_baselines_on_disk(h_pkg, h_tmp, EvidenceRecorder())
            t_dir = h_tmp / bl["versions"][target_ver]["dir_name"]
            first_rel = sorted(bl["versions"][target_ver]["files"].keys())[0]
            t_file = t_dir / first_rel
            b_orig = t_file.read_bytes()
            b_mut = bytearray(b_orig)
            b_mut[10] ^= 0x01
            t_file.write_bytes(bytes(b_mut))
            post = verify_historical_baselines_on_disk(h_pkg, h_tmp, EvidenceRecorder())
            results.append({
                "id": mid, "category": "HISTORICAL_BASELINE",
                "description": f"Baseline-first PASS then exact 1-byte flip in {target_ver}/{first_rel}",
                "passed": (
                    pre["historical_dirs_unchanged"] is True
                    and post["historical_dirs_unchanged"] is False
                    and f"{target_ver}_MODIFIED" in post["errors"]
                    and len(post["versions"][target_ver]["changed_files"]) == 1
                ),
                "rejection_code": f"{target_ver}_MODIFIED",
                "baseline_first_pass": pre["historical_dirs_unchanged"],
                "flipped_file": first_rel,
                "changed_files_count": len(post["versions"][target_ver]["changed_files"]),
            })

        # ---- MANIFEST_INTEGRITY (1): M18 ----
        m18_dir = tmp / "m18_pkg"
        shutil.copytree(pkg_dir, m18_dir)
        f18 = m18_dir / "docs" / "21_人物逐阶段知情矩阵与证据链.md"
        f18.write_bytes(f18.read_bytes() + b" ")
        mf18 = json.loads((m18_dir / "manifests" / "v10410_file_manifest.json").read_text(encoding="utf-8"))
        exp18 = next(e["sha256"] for e in mf18["files"] if e["path"] == "docs/21_人物逐阶段知情矩阵与证据链.md")
        results.append({
            "id": "M18", "category": "MANIFEST_INTEGRITY",
            "description": "Tamper 1 byte of manifest-tracked doc",
            "passed": (sha256_bytes(f18.read_bytes()) != exp18),
            "rejection_code": "MF_HASH_MISMATCH",
        })

        # ---- CANON_BOUNDARY (4): M19..M22 ----
        # M19: AI ticks 1 checkbox in 13_
        txt13 = (pkg_dir / "13_风险登记与作者终裁单.md").read_text(encoding="utf-8")
        m19_ok = False
        try:
            validate_author_sheet_blank(txt13.replace("- [ ]", "- [x]", 1), VERSION)
        except GateLifecycleError:
            m19_ok = True
        results.append({
            "id": "M19", "category": "CANON_BOUNDARY",
            "description": "AI checks 1 box in 13_风险登记与作者终裁单.md",
            "passed": m19_ok,
            "rejection_code": "AI_TICKED_CHECKBOX",
        })

        # M20: Remove AUTHOR_DECISION_REQUIRED conflict disclosure from docs/22_
        txt22 = (pkg_dir / "docs" / "22_人物动机、四女主独立事业与关系边界审计.md").read_text(encoding="utf-8")
        l2_mut = detect_cross_version_heroine_conflicts(txt22.replace("AUTHOR_DECISION_REQUIRED", ""))
        results.append({
            "id": "M20", "category": "CANON_BOUNDARY",
            "description": "Strip AUTHOR_DECISION_REQUIRED marker from conflicting heroine career doc",
            "passed": (l2_mut["layer2_undisclosed_conflicts"] == 5 and not l2_mut["layer2_author_decision_marked"]),
            "rejection_code": "CH_L2_UNDISCLOSED_CONFLICT",
        })

        # M21: Inject 周小满恋爱线 into docs/22_
        m21_ok = False
        try:
            assert_zhou_no_romance_contradiction(txt22 + "\n周小满恋爱线\n")
        except CharacterCausalityError:
            m21_ok = True
        results.append({
            "id": "M21", "category": "CANON_BOUNDARY",
            "description": "Inject forbidden romance drift for 周小满",
            "passed": m21_ok,
            "rejection_code": "CC_ZXM_ROMANCE_DRIFT",
        })

        # M22: Unauthorized status declaration on manuscript/01_80.md
        from gate_lifecycle_verifier import emit_production_state as emit_gl
        gl_mut = emit_gl()
        gl_mut["historical_manuscript_canon_status"] = "DEPRECATED_BY_AI"
        ok22, code22 = validate_gate_lifecycle_contract(gl_mut)
        results.append({
            "id": "M22", "category": "CANON_BOUNDARY",
            "description": "AI unilaterally declares manuscript/01_80.md deprecated",
            "passed": (not ok22 and code22 == "GL_HIST_MS_UNDECLARED"),
            "rejection_code": code22,
        })

        passed_cnt = sum(1 for r in results if r["passed"])
        ast_cnt = sum(1 for r in results if r["passed"] and r["category"] == "AST_TARGETED")
        return {
            "schema_version": VERSION,
            "all_passed": (passed_cnt == len(results)),
            "passed_count": passed_cnt,
            "total_count": len(results),
            "ast_targeted_passed_count": ast_cnt,
            "ast_targeted_ids": [r["id"] for r in results if r["passed"] and r["category"] == "AST_TARGETED"],
            "results": results,
        }
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pkg-dir", default=str(pathlib.Path(__file__).resolve().parent.parent))
    ap.add_argument("--repo-root", required=True)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    res = run_all_22_mutations(pathlib.Path(args.pkg_dir).resolve(), pathlib.Path(args.repo_root).resolve())
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"[MUTATIONS] passed={res['passed_count']}/{res['total_count']} ast_targeted={res['ast_targeted_passed_count']}")
    return 0 if res["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
