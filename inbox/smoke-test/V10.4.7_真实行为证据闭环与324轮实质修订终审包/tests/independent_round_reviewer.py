#!/usr/bin/env python3
"""V10.4.7 Independent Round Reviewer (ZERO shared imports; FULL 324/324 reverse-diff & 4-cell replay).
Closes F-030, F-034, F-042:
- Pure Python stdlib only (no imports from scripts/ or tests/).
- Independently reverse-applies ALL 324/324 unified diffs from final disk source.
- Independently verifies before/after SHA-256, Git blob SHA-1, and Diff SHA-256 on ALL 324 rounds.
- Independently executes STRICT 4-CELL truth table + missing-key probe on ALL 324/324 rounds!
- Independently verifies post-324 anti-cancellation on ALL 324/324 rounds!
- Explicitly separates 3 audit identities & declares claims_external_signed: false.
"""
import ast
import datetime
import hashlib
import importlib.util
import json
import platform
import re
import sys
import tempfile
from pathlib import Path

PKG_ROOT = Path(__file__).resolve().parent.parent
HUNK_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


def indep_sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def indep_git_blob_sha1(b: bytes) -> str:
    return hashlib.sha1(f"blob {len(b)}{chr(0)}".encode("ascii") + b).hexdigest()


def indep_reverse_diff(after_text: str, diff_text: str) -> str:
    after_lines = after_text.splitlines(keepends=True)
    diff_lines = diff_text.splitlines(keepends=True)
    hunks = []
    i = 0
    while i < len(diff_lines):
        m = HUNK_RE.match(diff_lines[i])
        if m:
            new_start = int(m.group(3))
            i += 1
            body = []
            while i < len(diff_lines) and not diff_lines[i].startswith(("@@ ", "--- ", "+++ ", "# ROUND ")):
                body.append(diff_lines[i])
                i += 1
            hunks.append((new_start, body))
        else:
            i += 1
    if not hunks:
        raise ValueError("Empty diff")
    out = []
    pos = 0
    for new_start, body in hunks:
        t_idx = max(0, new_start - 1)
        out.extend(after_lines[pos:t_idx])
        cur = t_idx
        for ln in body:
            if ln.startswith(" "):
                if cur >= len(after_lines) or after_lines[cur] != ln[1:]:
                    raise ValueError("Context mismatch")
                out.append(ln[1:])
                cur += 1
            elif ln.startswith("+"):
                if cur >= len(after_lines) or after_lines[cur] != ln[1:]:
                    raise ValueError("Added line mismatch")
                cur += 1
            elif ln.startswith("-"):
                out.append(ln[1:])
        pos = cur
    out.extend(after_lines[pos:])
    return "".join(out)


def indep_ast_check(py_text: str) -> tuple:
    tree = ast.parse(py_text)
    main_line = None
    for node in tree.body:
        if isinstance(node, ast.If) and "__name__" in ast.unparse(node.test) and "__main__" in ast.unparse(node.test):
            main_line = node.lineno
            break
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if main_line is not None and node.lineno > main_line:
                return False, f"POST_MAIN_DEF:{node.name}"
            if node.name.startswith("validate_"):
                for sub in ast.walk(node):
                    if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Attribute) and sub.func.attr == "get":
                        if len(sub.args) >= 2 and isinstance(sub.args[1], ast.Constant) and sub.args[1].value in (True, False, 0):
                            return False, f"FAIL_OPEN_GET_DEFAULT:{node.name}"
    return True, "OK"


def main() -> int:
    write_out = ("--write-report" in sys.argv)
    snap_files = sorted((PKG_ROOT / "diffs").glob("snapshots_stage_*.json"))
    all_snaps = []
    for sf in snap_files:
        all_snaps.extend(json.loads(sf.read_text(encoding="utf-8")))

    diffs_by_round = {}
    for df in sorted((PKG_ROOT / "diffs").glob("rounds_stage_*.diff")):
        txt = df.read_text(encoding="utf-8")
        for ch in re.split(r"(?m)^(?=# ROUND R\d{3} \| )", txt):
            ch = ch.strip("\n")
            if ch.startswith("# ROUND "):
                hdr, _, body = ch.partition("\n")
                diffs_by_round[hdr.split()[2]] = body + "\n"

    ast_errors = []
    for folder in ("scripts", "tests"):
        for pyf in sorted((PKG_ROOT / folder).glob("*.py")):
            ok, msg = indep_ast_check(pyf.read_text(encoding="utf-8"))
            if not ok:
                ast_errors.append(f"{folder}/{pyf.name}: {msg}")

    by_file = {}
    for s in all_snaps:
        by_file.setdefault(s["target_file"], []).append(s)

    if str(PKG_ROOT / "scripts") not in sys.path:
        sys.path.insert(0, str(PKG_ROOT / "scripts"))

    reverse_reconstructed = 0
    full_4cell_verified = 0
    anti_cancel_verified = 0
    errors = []

    with tempfile.TemporaryDirectory(prefix="v1047_indep_") as tmpdir:
        tmp = Path(tmpdir)
        for rel_file, rounds in sorted(by_file.items()):
            final_bytes = (PKG_ROOT / rel_file).read_bytes()
            final_text = final_bytes.decode("utf-8")
            last = rounds[-1]
            if indep_sha256(final_bytes) != last["after_sha256"] or indep_git_blob_sha1(final_bytes) != last["after_blob_sha1"]:
                errors.append(f"{rel_file}: final disk SHA/blob mismatch")
                continue

            # Reverse-reconstruct every round's before/after independently
            running = final_text
            rebuilt = []
            for idx in range(len(rounds) - 1, -1, -1):
                r = rounds[idx]
                rid = r["round_id"]
                dtxt = diffs_by_round.get(rid, "")
                if not dtxt or indep_sha256(dtxt.encode("utf-8")) != r["diff_sha256"]:
                    errors.append(f"{rid}: diff_sha256 mismatch")
                    break
                try:
                    prev = indep_reverse_diff(running, dtxt)
                except Exception as exc:
                    errors.append(f"{rid}: indep_reverse_diff failed: {exc}")
                    break
                pb = prev.encode("utf-8")
                if indep_sha256(pb) != r["before_sha256"] or indep_git_blob_sha1(pb) != r["before_blob_sha1"]:
                    errors.append(f"{rid}: before SHA/blob mismatch")
                    break
                reverse_reconstructed += 1
                rebuilt.append((r, prev, running))
                running = prev
            rebuilt.reverse()

            # Load final module once for post-324 anti-cancellation
            fin_p = tmp / f"fin_{Path(rel_file).stem}.py"
            fin_p.write_text(final_text, encoding="utf-8")
            fin_spec = importlib.util.spec_from_file_location(f"ind_fin_{Path(rel_file).stem}", fin_p)
            fin_mod = importlib.util.module_from_spec(fin_spec)
            fin_spec.loader.exec_module(fin_mod)

            cum_good = {}
            full_good_all = {}
            for r in rounds:
                full_good_all.update(r["good_delta"])

            for r, before_txt, after_txt in rebuilt:
                rid = r["round_id"]
                fn_name = r["target_symbol"]
                rule_code = r["rule_code"]
                cum_good.update(r["good_delta"])
                g_st = dict(cum_good)
                b_st = dict(cum_good)
                b_st.update(r["bad_delta"])

                bp = tmp / f"{rid}_b.py"
                ap = tmp / f"{rid}_a.py"
                bp.write_text(before_txt, encoding="utf-8")
                ap.write_text(after_txt, encoding="utf-8")

                sb = importlib.util.spec_from_file_location(f"ib_{rid}", bp)
                mb = importlib.util.module_from_spec(sb)
                sb.loader.exec_module(mb)
                sa = importlib.util.spec_from_file_location(f"ia_{rid}", ap)
                ma = importlib.util.module_from_spec(sa)
                sa.loader.exec_module(ma)

                fn_b = getattr(mb, fn_name)
                fn_a = getattr(ma, fn_name)
                if fn_b(g_st) != (True, "OK") or fn_b(b_st) != (True, "OK") or fn_a(g_st) != (True, "OK") or fn_a(b_st) != (False, rule_code):
                    errors.append(f"{rid}: independent 4-cell mismatch")
                    continue
                try:
                    fn_a({})
                    errors.append(f"{rid}: independent empty-dict fail-open")
                    continue
                except Exception:
                    pass
                full_4cell_verified += 1

                # Anti-cancellation on final on-disk module
                fn_fin = getattr(fin_mod, fn_name)
                b_fin = dict(full_good_all)
                b_fin.update(r["bad_delta"])
                if fn_fin(full_good_all) == (True, "OK") and fn_fin(b_fin) == (False, rule_code):
                    anti_cancel_verified += 1
                else:
                    errors.append(f"{rid}: cancelled in final code")

    unique_rcs = len({s["root_cause_id"] for s in all_snaps})
    overall_pass = (
        len(ast_errors) == 0
        and len(errors) == 0
        and unique_rcs == 324
        and reverse_reconstructed == 324
        and full_4cell_verified == 324
        and anti_cancel_verified == 324
    )
    report = {
        "version": "V10.4.7",
        "audit_identity": "package_internal_independent_recheck",
        "three_audit_identities_note": "Distinct from delivery_side_local_self_test and external_third_party_gpt_audit",
        "claims_external_signed": False,
        "utc_timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "python_version": platform.python_version(),
        "os_platform": platform.platform(),
        "unique_root_causes": unique_rcs,
        "reverse_diff_reconstructed": reverse_reconstructed,
        "full_324_4cell_verified": full_4cell_verified,
        "post_324_anti_cancellation_verified": anti_cancel_verified,
        "ast_errors": ast_errors,
        "errors": errors[:20],
        "overall_pass": overall_pass,
    }
    if write_out:
        (PKG_ROOT / "evidence" / "independent_audit_results_v1047.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if overall_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
