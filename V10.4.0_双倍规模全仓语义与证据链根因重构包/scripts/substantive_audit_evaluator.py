#!/usr/bin/env python3
"""V10.4.0 Independent Substantive Revision Eligibility Evaluator.

Programmatically evaluates every round (R001-R108) to enforce F-23-01:
report writing, maintenance, README/index updates, version tags, comment-only
edits, whitespace-only edits, and pure test re-runs are strictly rejected.
"""
import argparse
import hashlib
import json
import pathlib
import re
import sys

FORBIDDEN_PATHS = {
    "00_总执行报告、审计结论承接与版本继承.md",
    "26_递归全仓扫描结果与冲突处置清单.md",
    "27_54轮实质修订日志与逐轮Diff索引.md",
    "27_108轮实质修订日志与逐轮Diff索引.md",
    "28_自动化测试、故障注入与独立复核报告.md",
    "29_风险登记、未决事项与作者终裁单.md",
    "30_最终验收、SHA256清单与上传批次说明.md",
    "diffs/round_snapshots_index.json",
    "diffs/rounds_01_to_54_unified.diff",
    "diffs/rounds_001_to_108_unified.diff",
    "scripts/substantive_eligibility_matrix.json",
    "scripts/clean_clone_scan_manifest.json",
}

ALLOWED_CATEGORIES = {
    "MODEL_MATH",
    "CODE_LOGIC",
    "DATA_CONTRACT",
    "EXECUTABLE_CONSTRAINT",
    "PLOT_CAUSALITY",
    "CHARACTER_ACTION",
}


class SubstantiveAuditError(ValueError):
    """Raised when a round fails substantive eligibility verification."""


def extract_changed_payload_lines(diff_text: str) -> tuple[list[str], list[str]]:
    removed, added = [], []
    for ln in diff_text.splitlines():
        if ln.startswith("---") or ln.startswith("+++") or ln.startswith("@@"):
            continue
        if ln.startswith("-"):
            removed.append(ln[1:])
        elif ln.startswith("+"):
            added.append(ln[1:])
    return removed, added


def _normalize_line_for_semantic_check(path: str, line: str) -> str:
    s = line.strip()
    if not s:
        return ""
    if path.endswith(".py") and s.startswith("#"):
        return ""
    if path.endswith(".md") and re.match(r"^#+\s+.*V10\.\d+\.\d+", s):
        s = re.sub(r"V10\.\d+\.\d+", "VER", s)
    else:
        s = re.sub(r"V10\.3\.[6789]|V10\.4\.0", "VER", s)
    return s


def has_substantive_delta(path: str, diff_text: str) -> tuple[bool, str]:
    removed, added = extract_changed_payload_lines(diff_text)
    rem_norm = [x for x in (_normalize_line_for_semantic_check(path, ln) for ln in removed) if x]
    add_norm = [x for x in (_normalize_line_for_semantic_check(path, ln) for ln in added) if x]
    if rem_norm == add_norm:
        return False, "comment_whitespace_or_version_tag_only"
    return True, "semantic_payload_changed"


def evaluate_round_eligibility(rnd: dict) -> dict:
    rid = rnd.get("round_id", "")
    reasons = []
    if not rid:
        reasons.append("missing_round_id")
    if rnd.get("category") not in ALLOWED_CATEGORIES:
        reasons.append(f"invalid_category:{rnd.get('category')}")
    if not rnd.get("files"):
        reasons.append("empty_files")
    if not (rnd.get("behavior_diff") or "").strip():
        reasons.append("missing_behavior_diff")
    for f in rnd.get("files", []):
        p = f.get("path", "")
        if p in FORBIDDEN_PATHS:
            reasons.append(f"forbidden_maintenance_path:{p}")
        if not f.get("diff_text", "").strip():
            reasons.append(f"empty_diff:{p}")
        if f.get("before_sha256") == f.get("after_sha256"):
            reasons.append(f"noop_sha256:{p}")
        ok_delta, delta_reason = has_substantive_delta(p, f.get("diff_text", ""))
        if not ok_delta:
            reasons.append(f"{delta_reason}:{p}")
    return {
        "round_id": rid,
        "eligible": len(reasons) == 0,
        "reasons": reasons,
        "file_count": len(rnd.get("files", [])),
    }


def run_self_tests() -> int:
    cases = [
        ("report_only", {"round_id": "BAD1", "category": "CODE_LOGIC", "behavior_diff": "x", "files": [{"path": "00_总执行报告、审计结论承接与版本继承.md", "before_sha256": "a", "after_sha256": "b", "diff_text": "-old\n+new"}]}),
        ("version_bump_only", {"round_id": "BAD2", "category": "CODE_LOGIC", "behavior_diff": "x", "files": [{"path": "scripts/calendar_age_audit.py", "before_sha256": "a", "after_sha256": "b", "diff_text": "-TAG = 'V10.3.9'\n+TAG = 'V10.4.0'"}]}),
        ("comment_only", {"round_id": "BAD3", "category": "CODE_LOGIC", "behavior_diff": "x", "files": [{"path": "scripts/d07_primary_sim.py", "before_sha256": "a", "after_sha256": "b", "diff_text": "-# old\n+# new"}]}),
        ("whitespace_only", {"round_id": "BAD4", "category": "CODE_LOGIC", "behavior_diff": "x", "files": [{"path": "scripts/d07_primary_sim.py", "before_sha256": "a", "after_sha256": "b", "diff_text": "-x = 1\n+  x = 1  "}]}),
        ("empty_diff", {"round_id": "BAD5", "category": "CODE_LOGIC", "behavior_diff": "x", "files": [{"path": "scripts/d07_primary_sim.py", "before_sha256": "a", "after_sha256": "b", "diff_text": ""}]}),
        ("invalid_category", {"round_id": "BAD6", "category": "REPORT_EDIT", "behavior_diff": "x", "files": [{"path": "scripts/d07_primary_sim.py", "before_sha256": "a", "after_sha256": "b", "diff_text": "-x=1\n+x=2"}]}),
    ]
    for name, payload in cases:
        res = evaluate_round_eligibility(payload)
        if res["eligible"]:
            raise SubstantiveAuditError(f"Negative self-test failed (should reject): {name}")
    good = evaluate_round_eligibility({
        "round_id": "GOOD1", "category": "CODE_LOGIC", "behavior_diff": "guard NaN",
        "files": [{"path": "scripts/d07_primary_sim.py", "before_sha256": "a", "after_sha256": "b", "diff_text": "-def f(x): return x\n+def f(x): return max(0, x)"}],
    })
    if not good["eligible"]:
        raise SubstantiveAuditError(f"Positive self-test failed: {good}")
    return len(cases)


def evaluate_index_and_emit(index_path: pathlib.Path, out_path: pathlib.Path | None = None, min_rounds: int = 108) -> dict:
    data = json.loads(index_path.read_text(encoding="utf-8"))
    seen = set()
    rows = []
    for rnd in data.get("rounds", []):
        rid = rnd.get("round_id", "")
        if rid in seen:
            raise SubstantiveAuditError(f"Duplicate round_id: {rid}")
        seen.add(rid)
        rows.append(evaluate_round_eligibility(rnd))
    eligible_count = sum(1 for r in rows if r["eligible"])
    ineligible = [r for r in rows if not r["eligible"]]
    report = {
        "schema_version": "V10.4.0",
        "evidence_type": "SUBSTANTIVE_ELIGIBILITY_PROOF",
        "total_evaluated": len(rows),
        "eligible_count": eligible_count,
        "ineligible_count": len(ineligible),
        "min_required_rounds": min_rounds,
        "passed": len(ineligible) == 0 and eligible_count >= min_rounds,
        "rounds": rows,
    }
    if out_path is not None:
        out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if ineligible:
        raise SubstantiveAuditError(f"Found {len(ineligible)} ineligible rounds: {ineligible[:5]}")
    if eligible_count < min_rounds:
        raise SubstantiveAuditError(f"Eligible rounds {eligible_count} < {min_rounds}")
    return report


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--index", type=pathlib.Path)
    ap.add_argument("--out", type=pathlib.Path)
    ap.add_argument("--min-rounds", type=int, default=108)
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    n_neg = run_self_tests()
    if args.index:
        rep = evaluate_index_and_emit(args.index, args.out, args.min_rounds)
        print(f"[EVAL PASS] {rep['eligible_count']}/{rep['total_evaluated']} substantive rounds eligible (neg_self_tests={n_neg}/{n_neg}).")
    elif args.self_test:
        print(f"[EVAL SELF-TEST PASS] {n_neg}/{n_neg} negative cases rejected.")


if __name__ == "__main__":
    main()
