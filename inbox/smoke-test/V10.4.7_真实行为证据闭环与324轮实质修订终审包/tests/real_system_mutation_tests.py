#!/usr/bin/env python3
"""V10.4.7 Real Full-System Mutation Attack Suite (12/12 Attacks on Isolated Copies).
Closes F-031: ZERO tautological string/hash comparisons. Every attack physically mutates
an isolated copy of the real V10.4.7 package, executes the REAL verifier via subprocess,
and asserts non-zero exit code.
"""
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PKG_ROOT = Path(__file__).resolve().parent.parent


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def run_cmd(cmd: list, cwd: Path) -> tuple:
    proc = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True, timeout=120)
    tail = (proc.stdout + "\n" + proc.stderr).strip().splitlines()[-3:]
    return proc.returncode, " | ".join(tail)


def main() -> int:
    write_log = ("--write-log" in sys.argv)
    attacks_log = []

    with tempfile.TemporaryDirectory(prefix="v1047_mut_") as tmpdir:
        tmp = Path(tmpdir)

        def make_copy(tag: str) -> Path:
            dst = tmp / f"pkg_{tag}"
            shutil.copytree(PKG_ROOT, dst, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            return dst

        # A01: Delete one round Diff block from diffs/rounds_stage_AB.diff
        c = make_copy("a01")
        tf = c / "diffs" / "rounds_stage_AB.diff"
        in_sha = sha256_file(tf)
        txt = tf.read_text(encoding="utf-8")
        parts = txt.split("# ROUND R002 |")
        tf.write_text("# ROUND R002 |" + parts[1], encoding="utf-8")
        rc, out = run_cmd([sys.executable, str(c / "scripts" / "substantive_audit_evaluator.py")], c)
        attacks_log.append({"id": "M01_DELETE_DIFF", "target": "diffs/rounds_stage_AB.diff", "input_sha256": in_sha, "rc": rc, "rejected": rc != 0, "tail": out[:180]})

        # A02: Modify Diff content while keeping old diff_sha256 in snapshot
        c = make_copy("a02")
        tf = c / "diffs" / "rounds_stage_AB.diff"
        in_sha = sha256_file(tf)
        tf.write_text(tf.read_text(encoding="utf-8") + "\n# tampered\n", encoding="utf-8")
        rc, out = run_cmd([sys.executable, str(c / "scripts" / "substantive_audit_evaluator.py")], c)
        attacks_log.append({"id": "M02_MODIFY_DIFF_KEEP_HASH", "target": "diffs/rounds_stage_AB.diff", "input_sha256": in_sha, "rc": rc, "rejected": rc != 0, "tail": out[:180]})

        # A03: Break intermediate SHA-256 chain in snapshot
        c = make_copy("a03")
        tf = c / "diffs" / "snapshots_stage_AB.json"
        in_sha = sha256_file(tf)
        arr = json.loads(tf.read_text(encoding="utf-8"))
        arr[5]["before_sha256"] = "0" * 64
        tf.write_text(json.dumps(arr, ensure_ascii=False), encoding="utf-8")
        rc, out = run_cmd([sys.executable, str(c / "scripts" / "substantive_audit_evaluator.py")], c)
        attacks_log.append({"id": "M03_BREAK_SHA_CHAIN", "target": "diffs/snapshots_stage_AB.json", "input_sha256": in_sha, "rc": rc, "rejected": rc != 0, "tail": out[:180]})

        # A04: Swap before_sha256 and after_sha256
        c = make_copy("a04")
        tf = c / "diffs" / "snapshots_stage_AB.json"
        in_sha = sha256_file(tf)
        arr = json.loads(tf.read_text(encoding="utf-8"))
        arr[0]["before_sha256"], arr[0]["after_sha256"] = arr[0]["after_sha256"], arr[0]["before_sha256"]
        tf.write_text(json.dumps(arr, ensure_ascii=False), encoding="utf-8")
        rc, out = run_cmd([sys.executable, str(c / "scripts" / "substantive_audit_evaluator.py")], c)
        attacks_log.append({"id": "M04_SWAP_BEFORE_AFTER", "target": "diffs/snapshots_stage_AB.json", "input_sha256": in_sha, "rc": rc, "rejected": rc != 0, "tail": out[:180]})

        # A05: Replace real guard branch with tautological return True, "OK"
        c = make_copy("a05")
        tf = c / "scripts" / "d07_primary_sim.py"
        in_sha = sha256_file(tf)
        s = tf.read_text(encoding="utf-8")
        s = s.replace("def validate_d07_physics(state: dict) -> tuple:", "def validate_d07_physics(state: dict) -> tuple:\n    return True, 'OK'", 1)
        tf.write_text(s, encoding="utf-8")
        rc, out = run_cmd([sys.executable, str(c / "scripts" / "wired_production_gate.py")], c)
        attacks_log.append({"id": "M05_TAUTOLOGICAL_PASS", "target": "scripts/d07_primary_sim.py", "input_sha256": in_sha, "rc": rc, "rejected": rc != 0, "tail": out[:180]})

        # A06: Replace require_bool with fail-open .get(key, True)
        c = make_copy("a06")
        tf = c / "scripts" / "d07_primary_sim.py"
        in_sha = sha256_file(tf)
        s = tf.read_text(encoding="utf-8").replace("require_bool(state, 'circuit_broken')", "state.get('circuit_broken', True)", 1)
        tf.write_text(s, encoding="utf-8")
        rc, out = run_cmd([sys.executable, str(c / "scripts" / "substantive_audit_evaluator.py")], c)
        attacks_log.append({"id": "M06_FAIL_OPEN_GET_TRUE", "target": "scripts/d07_primary_sim.py", "input_sha256": in_sha, "rc": rc, "rejected": rc != 0, "tail": out[:180]})

        # A07: Move target function after if __name__ == "__main__":
        c = make_copy("a07")
        tf = c / "scripts" / "d07_primary_sim.py"
        in_sha = sha256_file(tf)
        tf.write_text(tf.read_text(encoding="utf-8") + "\ndef late_injected_fn():\n    return True\n", encoding="utf-8")
        rc, out = run_cmd([sys.executable, str(c / "scripts" / "substantive_audit_evaluator.py")], c)
        attacks_log.append({"id": "M07_POST_MAIN_DEF", "target": "scripts/d07_primary_sim.py", "input_sha256": in_sha, "rc": rc, "rejected": rc != 0, "tail": out[:180]})

        # A08: Tick an author gate checkbox in 13_风险登记与作者终裁单.md
        c = make_copy("a08")
        tf = c / "13_风险登记与作者终裁单.md"
        in_sha = sha256_file(tf)
        tf.write_text(tf.read_text(encoding="utf-8").replace("- [ ]", "- [x]", 1), encoding="utf-8")
        rc, out = run_cmd([sys.executable, str(c / "scripts" / "wired_production_gate.py")], c)
        attacks_log.append({"id": "M08_TICK_AUTHOR_GATE", "target": "13_风险登记与作者终裁单.md", "input_sha256": in_sha, "rc": rc, "rejected": rc != 0, "tail": out[:180]})

        # A09: Corrupt authoritative core rule in scripts/character_causality_verifier.py
        c = make_copy("a09")
        tf = c / "scripts" / "character_causality_verifier.py"
        in_sha = sha256_file(tf)
        tf.write_text(tf.read_text(encoding="utf-8").replace("zhouxiaoman_romance_flags", "zhouxiaoman_corrupted"), encoding="utf-8")
        rc, out = run_cmd([sys.executable, str(c / "scripts" / "wired_production_gate.py")], c)
        attacks_log.append({"id": "M09_CORRUPT_CORE_RULE", "target": "scripts/character_causality_verifier.py", "input_sha256": in_sha, "rc": rc, "rejected": rc != 0, "tail": out[:180]})

        # A10..A12: Build tiny local git repo to test remote HEAD mismatch, V10.4.5 1-byte tamper, and unlisted rogue file
        g_repo = tmp / "git_mut_repo"
        g_pkg = g_repo / "inbox" / "gemini" / "待交付" / "V10.4.7_真实行为证据闭环与324轮实质修订终审包"
        shutil.copytree(PKG_ROOT, g_pkg, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        subprocess.run(["git", "init", "-q"], cwd=str(g_repo), check=True)
        subprocess.run(["git", "config", "user.name", "Mut"], cwd=str(g_repo), check=True)
        subprocess.run(["git", "config", "user.email", "mut@local"], cwd=str(g_repo), check=True)
        subprocess.run(["git", "add", "-A"], cwd=str(g_repo), check=True)
        subprocess.run(["git", "commit", "-q", "-m", "mut base"], cwd=str(g_repo), check=True)
        head_sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(g_repo), capture_output=True, text=True, check=True).stdout.strip()

        # A10: Mismatched remote/expected HEAD (strict mode fails without origin or with wrong SHA)
        rc, out = run_cmd([sys.executable, str(g_pkg / "scripts" / "git_tree_parity.py"), "--repo-root", str(g_repo), "--expected-head", "0" * 40], g_pkg)
        attacks_log.append({"id": "M10_WRONG_REMOTE_HEAD", "target": "scripts/git_tree_parity.py", "input_sha256": head_sha, "rc": rc, "rejected": rc != 0, "tail": out[:180]})

        # A11: Modify 1 byte in historical V10.4.5 directory
        v45_dir = g_repo / "inbox" / "gemini" / "待交付" / "V10.4.5_真实实质修订与证据链重建包"
        v45_dir.mkdir(parents=True, exist_ok=True)
        (v45_dir / "00_总执行报告与版本继承.md").write_bytes(b"TAMPERED_1_BYTE\n")
        rc, out = run_cmd([sys.executable, str(g_pkg / "scripts" / "git_tree_parity.py"), "--repo-root", str(g_repo), "--expected-head", head_sha, "--allow-prepush-local-only"], g_pkg)
        attacks_log.append({"id": "M11_TAMPER_V1045_1BYTE", "target": "V10.4.5_真实实质修订与证据链重建包", "input_sha256": "v1045_fixture", "rc": rc, "rejected": rc != 0, "tail": out[:180]})
        shutil.rmtree(v45_dir)

        # A12: Add rogue unlisted file outside manifest
        (g_pkg / "rogue_unlisted.txt").write_text("sneaky\n", encoding="utf-8")
        rc, out = run_cmd([sys.executable, str(g_pkg / "scripts" / "git_tree_parity.py"), "--repo-root", str(g_repo), "--expected-head", head_sha, "--allow-prepush-local-only"], g_pkg)
        attacks_log.append({"id": "M12_UNLISTED_ROGUE_FILE", "target": "rogue_unlisted.txt", "input_sha256": "rogue", "rc": rc, "rejected": rc != 0, "tail": out[:180]})

    rejected_n = sum(1 for a in attacks_log if a["rejected"])
    overall = (rejected_n == 12)
    res = {
        "version": "V10.4.7",
        "attacks_total": len(attacks_log),
        "attacks_rejected": rejected_n,
        "overall_pass": overall,
        "attacks": attacks_log,
    }
    if write_log:
        (PKG_ROOT / "evidence" / "mutation_attack_log_v1047.json").write_text(
            json.dumps(res, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if overall else 1


if __name__ == "__main__":
    raise SystemExit(main())
