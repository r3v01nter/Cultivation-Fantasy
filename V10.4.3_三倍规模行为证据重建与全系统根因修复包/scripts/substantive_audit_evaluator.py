# -*- coding: utf-8 -*-
"""V10.4.3 Strict 324-Round Behavioral Eligibility Evaluator & Anti-Forgery AST Gate.

Closes GPT #26 F-26-01, F-26-02:
  1. Hard AST gate: REJECTS any Python file with functions defined after `if __name__ == "__main__":`.
  2. Hard anti-forgery gate: REJECTS `round_behavior_tests.py` containing `__INVALID_MUTATION__`
     or static `"guard_r"` substring checks.
  3. Actually executes ALL 324 rounds' real behavioral `pos` & `neg` test functions.
  4. Validates 64-hex SHA-256, `diff_sha256`, and real reverse unified-diff replay.
  5. Requires >= 324 PASS rounds across all 12 stages A-L (>= 27 each).
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import importlib.util
import json
import pathlib
import re
import sys
from collections import Counter
from typing import Dict, List, Optional

SCHEMA_VERSION = "V10.4.3"
STAGES = tuple("ABCDEFGHIJKL")
HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
FORBIDDEN_TEST_TOKENS = ("__INVALID_MUTATION_", "guard_r0", "guard_r1", "guard_r2", "guard_r3")


class SubstantiveAuditError(RuntimeError):
    """Raised on any eligibility, replay, post-main dead code, or forged-test violation."""


def sha256_text(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def check_no_post_main_defs(pkg_dir: pathlib.Path) -> int:
    checked = 0
    for pyf in sorted((pkg_dir / "scripts").glob("*.py")):
        src = pyf.read_text(encoding="utf-8")
        tree = ast.parse(src, filename=str(pyf))
        main_lineno = None
        for node in tree.body:
            if isinstance(node, ast.If) and isinstance(node.test, ast.Compare):
                if isinstance(node.test.left, ast.Name) and node.test.left.id == "__name__":
                    main_lineno = node.lineno
                    break
        if main_lineno is not None:
            for node in tree.body:
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.lineno > main_lineno:
                    raise SubstantiveAuditError(f"Post-__main__ dead definition forbidden in {pyf.name}: {node.name} (line {node.lineno})")
        checked += 1
    return checked


def check_no_forged_test_patterns(test_file: pathlib.Path) -> None:
    src = test_file.read_text(encoding="utf-8")
    for tok in FORBIDDEN_TEST_TOKENS:
        if tok in src:
            raise SubstantiveAuditError(f"Forbidden static/sentinel test pattern {tok!r} in {test_file.name}")


def apply_reverse_unified_diff(after_text: str, diff_text: str) -> str:
    lines = after_text.splitlines(keepends=True)
    diff_lines = diff_text.splitlines(keepends=True)
    out: List[str] = []
    pos = 0
    i = 0
    hunk_re = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
    while i < len(diff_lines):
        m = hunk_re.match(diff_lines[i])
        if not m:
            i += 1
            continue
        new_start = int(m.group(3))
        target_idx = 0 if new_start == 0 else new_start - 1
        while pos < target_idx and pos < len(lines):
            out.append(lines[pos])
            pos += 1
        i += 1
        while i < len(diff_lines) and not diff_lines[i].startswith(("@@ ", "--- ")):
            dl = diff_lines[i]
            if dl.startswith("\\"):
                i += 1
                continue
            tag = dl[:1]
            if tag == " ":
                out.append(lines[pos]); pos += 1
            elif tag == "+":
                pos += 1
            elif tag == "-":
                out.append(dl[1:])
            i += 1
    out.extend(lines[pos:])
    return "".join(out)


def load_module(path: pathlib.Path, name: str):
    spec = importlib.util.spec_from_file_location(name, str(path))
    if spec is None or spec.loader is None:
        raise SubstantiveAuditError(f"Cannot load module {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def verify_byte_chain(pkg_dir: pathlib.Path, rounds: List[dict]) -> int:
    live: Dict[str, Optional[str]] = {}
    for r in rounds:
        for f in r["files"]:
            rel = f["path"]
            if rel not in live:
                live[rel] = (pkg_dir / rel).read_text(encoding="utf-8")
    steps = 0
    for r in reversed(rounds):
        for f in reversed(r["files"]):
            rel = f["path"]
            cur = live[rel]
            if cur is None or sha256_text(cur) != f["after_sha256"]:
                raise SubstantiveAuditError(f"{r['round_id']}: after_sha256 mismatch on {rel}")
            if sha256_text(f["diff_text"]) != f["diff_sha256"]:
                raise SubstantiveAuditError(f"{r['round_id']}: diff_sha256 mismatch on {rel}")
            prev = apply_reverse_unified_diff(cur, f["diff_text"])
            if f.get("existed_before", True):
                if sha256_text(prev) != f["before_sha256"]:
                    raise SubstantiveAuditError(f"{r['round_id']}: before_sha256 mismatch on {rel}")
                live[rel] = prev
            else:
                if prev != "":
                    raise SubstantiveAuditError(f"{r['round_id']}: new file failed reverse to empty on {rel}")
                live[rel] = None
            steps += 1
    return steps


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="V10.4.3 324-round behavioral evaluator")
    ap.add_argument("--index", type=pathlib.Path, required=True)
    ap.add_argument("--pkg-dir", type=pathlib.Path, default=None)
    ap.add_argument("--min-rounds", type=int, default=324)
    ap.add_argument("--min-per-stage", type=int, default=27)
    args = ap.parse_args(argv)

    pkg_dir = args.pkg_dir.resolve() if args.pkg_dir else args.index.resolve().parent.parent
    idx = json.loads(args.index.read_text(encoding="utf-8"))
    if idx.get("evidence_type") != "DIFF_SNAPSHOT_BYTE_CHAIN" or idx.get("claimed_as_remote_git_commit") is not False:
        raise SubstantiveAuditError("Invalid diff index track metadata")

    n_py = check_no_post_main_defs(pkg_dir)
    test_file = pkg_dir / "scripts/round_behavior_tests.py"
    check_no_forged_test_patterns(test_file)

    rounds = idx.get("rounds", [])
    if len(rounds) < args.min_rounds:
        raise SubstantiveAuditError(f"Expected >= {args.min_rounds} rounds, got {len(rounds)}")

    replay_steps = verify_byte_chain(pkg_dir, rounds)
    test_mod = load_module(test_file, "v1043_round_behavior_tests")
    reg = test_mod.TEST_REGISTRY

    stage_counts: Counter = Counter()
    seen_ids = set()
    executed = 0
    for r in rounds:
        rid = r["round_id"]
        if rid in seen_ids:
            raise SubstantiveAuditError(f"Duplicate round_id: {rid}")
        seen_ids.add(rid)
        stage_counts[r["stage"]] += 1
        if rid not in reg:
            raise SubstantiveAuditError(f"{rid}: missing executable behavioral test")
        entry = reg[rid]
        if entry["pos"](pkg_dir) is not True:
            raise SubstantiveAuditError(f"{rid}: positive behavioral test failed")
        if entry["neg"](pkg_dir) is not True:
            raise SubstantiveAuditError(f"{rid}: negative mutation test failed")
        executed += 1

    for st in STAGES:
        if stage_counts[st] < args.min_per_stage:
            raise SubstantiveAuditError(f"Stage {st} has {stage_counts[st]} < {args.min_per_stage}")

    print(
        f"[EVAL PASS] {executed}/{args.min_rounds} real behavioral rounds PASS "
        f"(stages=12x{args.min_per_stage}, replay_steps={replay_steps}, ast_clean_py={n_py}, anti_forgery=OK)."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
