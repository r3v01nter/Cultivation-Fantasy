#!/usr/bin/env python3
"""V10.4.7 Substantive Audit Evaluator (ZERO hardcoded PASS, ZERO fake self-mutations).
Real system mutations live in tests/real_system_mutation_tests.py (12/12 full-system attacks).
"""
import ast
import json
import re
import sys
from pathlib import Path

PKG_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = PKG_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from v1047_common import VERSION, sha256_bytes, git_blob_sha1

HUNK_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


def reverse_apply_unified_diff(after_text: str, diff_text: str) -> str:
    after_lines = after_text.splitlines(keepends=True)
    diff_lines = diff_text.splitlines(keepends=True)
    hunks = []
    i = 0
    while i < len(diff_lines):
        m = HUNK_RE.match(diff_lines[i])
        if m:
            old_start = int(m.group(1))
            new_start = int(m.group(3))
            i += 1
            body = []
            while i < len(diff_lines) and not diff_lines[i].startswith(("@@ ", "--- ", "+++ ", "# ROUND ")):
                body.append(diff_lines[i])
                i += 1
            hunks.append((old_start, new_start, body))
        else:
            i += 1
    if not hunks:
        raise ValueError("Empty or unparseable unified diff")

    out = []
    pos = 0
    for _old_start, new_start, body in hunks:
        target_idx = max(0, new_start - 1)
        out.extend(after_lines[pos:target_idx])
        cur = target_idx
        for ln in body:
            if ln.startswith(" "):
                expected = ln[1:]
                if cur >= len(after_lines) or after_lines[cur] != expected:
                    raise ValueError(f"Context mismatch at line {cur+1}")
                out.append(expected)
                cur += 1
            elif ln.startswith("+"):
                expected = ln[1:]
                if cur >= len(after_lines) or after_lines[cur] != expected:
                    raise ValueError(f"Added line mismatch at line {cur+1}")
                cur += 1
            elif ln.startswith("-"):
                out.append(ln[1:])
        pos = cur
    out.extend(after_lines[pos:])
    return "".join(out)


def parse_diff_shards(diffs_dir: Path) -> dict:
    by_round = {}
    for df in sorted(diffs_dir.glob("rounds_stage_*.diff")):
        txt = df.read_text(encoding="utf-8")
        chunks = re.split(r"(?m)^(?=# ROUND R\d{3} \| )", txt)
        for ch in chunks:
            ch = ch.strip("\n")
            if not ch.startswith("# ROUND "):
                continue
            header, _, body = ch.partition("\n")
            rid = header.split()[2]
            by_round[rid] = body + "\n"
    return by_round


def check_ast_symbol_order_and_fail_open(py_text: str, symbol: str) -> tuple:
    tree = ast.parse(py_text)
    main_line = None
    for node in tree.body:
        if isinstance(node, ast.If):
            src = ast.unparse(node.test)
            if "__name__" in src and "__main__" in src:
                main_line = node.lineno
                break
    has_symbol = False
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.name == symbol:
                has_symbol = True
                # Reject fail-open .get(k, True/False/0) inside validate_*
                for sub in ast.walk(node):
                    if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Attribute) and sub.func.attr == "get":
                        if len(sub.args) >= 2 and isinstance(sub.args[1], ast.Constant) and sub.args[1].value in (True, False, 0):
                            return False, f"FAIL_OPEN_GET_DEFAULT:{node.name}"
            if main_line is not None and node.lineno > main_line:
                return False, f"POST_MAIN_DEF:{node.name}"
    if not has_symbol:
        return False, f"MISSING_SYMBOL:{symbol}"
    return True, "OK"


def evaluate_package(pkg_root: Path) -> dict:
    snap_files = sorted((pkg_root / "diffs").glob("snapshots_stage_*.json"))
    all_snaps = []
    for sf in snap_files:
        all_snaps.extend(json.loads(sf.read_text(encoding="utf-8")))
    diffs_by_round = parse_diff_shards(pkg_root / "diffs")

    by_file = {}
    for s in all_snaps:
        by_file.setdefault(s["target_file"], []).append(s)

    chain_ok = 0
    reverse_diff_ok = 0
    ast_ok = 0
    diff_hash_ok = 0
    errors = []

    for rel_file, rounds in sorted(by_file.items()):
        fpath = pkg_root / rel_file
        cur_bytes = fpath.read_bytes()
        cur_text = cur_bytes.decode("utf-8")
        last = rounds[-1]
        if sha256_bytes(cur_bytes) != last["after_sha256"]:
            errors.append(f"{rel_file}: final disk SHA256 mismatch vs {last['round_id']}")
            continue
        if git_blob_sha1(cur_bytes) != last["after_blob_sha1"]:
            errors.append(f"{rel_file}: final git blob SHA1 mismatch vs {last['round_id']}")
            continue

        ok_a, msg_a = check_ast_symbol_order_and_fail_open(cur_text, last["target_symbol"])
        if ok_a:
            ast_ok += len(rounds)
        else:
            errors.append(f"{rel_file}: AST failure {msg_a}")

        running_text = cur_text
        for idx in range(len(rounds) - 1, -1, -1):
            r = rounds[idx]
            rid = r["round_id"]
            if sha256_bytes(running_text.encode("utf-8")) != r["after_sha256"]:
                errors.append(f"{rid}: chain after_sha256 mismatch")
                break
            dtxt = diffs_by_round.get(rid, "")
            if not dtxt or sha256_bytes(dtxt.encode("utf-8")) != r["diff_sha256"]:
                errors.append(f"{rid}: diff missing or diff_sha256 mismatch")
                break
            diff_hash_ok += 1
            try:
                prev_text = reverse_apply_unified_diff(running_text, dtxt)
            except Exception as exc:
                errors.append(f"{rid}: reverse_apply failed: {exc}")
                break
            if sha256_bytes(prev_text.encode("utf-8")) != r["before_sha256"]:
                errors.append(f"{rid}: reconstructed before_sha256 mismatch")
                break
            if git_blob_sha1(prev_text.encode("utf-8")) != r["before_blob_sha1"]:
                errors.append(f"{rid}: reconstructed before_blob_sha1 mismatch")
                break
            reverse_diff_ok += 1
            chain_ok += 1
            running_text = prev_text

    unique_rids = len({s["round_id"] for s in all_snaps})
    unique_rcs = len({s["root_cause_id"] for s in all_snaps})
    unique_codes = len({s["rule_code"] for s in all_snaps})
    stage_counts = {}
    for s in all_snaps:
        stage_counts[s["stage"]] = stage_counts.get(s["stage"], 0) + 1
    stages_balanced = (len(stage_counts) == 12 and all(v == 27 for v in stage_counts.values()))

    overall_pass = (
        len(errors) == 0
        and unique_rids == 324
        and unique_rcs == 324
        and unique_codes == 324
        and stages_balanced
        and chain_ok == 324
        and reverse_diff_ok == 324
        and diff_hash_ok == 324
        and ast_ok == 324
    )
    return {
        "version": VERSION,
        "total_rounds": len(all_snaps),
        "unique_rounds": unique_rids,
        "unique_root_causes": unique_rcs,
        "unique_rule_codes": unique_codes,
        "stages_balanced_12x27": stages_balanced,
        "chain_verified": chain_ok,
        "reverse_diff_reconstructed": reverse_diff_ok,
        "diff_hash_verified": diff_hash_ok,
        "ast_verified_rounds": ast_ok,
        "errors": errors[:20],
        "overall_pass": overall_pass,
    }


def main() -> int:
    res = evaluate_package(PKG_ROOT)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res["overall_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
