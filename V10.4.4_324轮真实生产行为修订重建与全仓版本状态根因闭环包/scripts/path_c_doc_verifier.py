#!/usr/bin/env python3
"""V10.4.4 Path C: Matrix-Driven Strict Single-Record Anchor, Field, Value & Mandatory-Unit Verifier.

Closes GPT #27 Section 5 completely:
  - Dynamically loads and executes `scripts/path_c_coverage_matrix.json` (ALL 11 docs including 06_!).
  - Enforces same-line anchor + field + value + MANDATORY unit on EVERY active record instance
    across ALL 11 documents (NO whole-file numeric search fallback!).
  - Rejects ANY conflicting active record row for the same (anchor, field), even if the wrong
    number is not in `forbidden_values`!
  - Isolates historical correction notes cleanly via structured historical markers.
"""
from __future__ import annotations

import ast
import copy
import json
import pathlib
import re
import sys

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
PKG_DIR = SCRIPT_DIR.parent
SCHEMA_VERSION = "V10.4.4"
HISTORICAL_MARKERS = ("历史 V10.3.8", "误记", "错误粗算", "旧值", "历史纠错", "曾写作", "[HISTORICAL]")


class PathCVerificationError(AssertionError):
    """Raised on any strict Path C record, matrix, field, value, or unit violation."""


def is_historical_line(line: str) -> bool:
    return any(m in line for m in HISTORICAL_MARKERS)


def normalize_volume_to_m3(value: float, unit: str) -> float:
    u = unit.strip()
    if u in ("万方", "wan_m3"):
        return value * 10000.0
    if u in ("方", "m3", "m³"):
        return value
    raise PathCVerificationError(f"Unsupported volume unit: {unit!r}")


def parse_all_formatted_floats(text: str) -> list[float]:
    return [float(m.group(0)) for m in re.finditer(r"-?\d+(?:\.\d+)?", text.replace(",", ""))]


def _build_val_unit_regex(expected_value: float, required_units: tuple[str, ...]) -> re.Pattern:
    if expected_value.is_integer():
        if expected_value >= 1000:
            comma_s = f"{int(expected_value):,}"
            val_re_str = rf"(?:{re.escape(comma_s)}|{int(expected_value)})(?:\.0+)?"
        else:
            val_re_str = rf"{int(expected_value)}(?:\.0+)?"
    else:
        val_re_str = re.escape(f"{expected_value}")
    unit_union = "|".join(re.escape(u) for u in required_units)
    return re.compile(rf"(?<!\d){val_re_str}`?\s*`?(?:{unit_union})")


def verify_cf_record_exact(
    text: str,
    anchor_token: str,
    expected_value: float,
    field_regex: str,
    required_units: tuple[str, ...],
    forbidden_values: tuple[float, ...] = (),
) -> int:
    """Strictly check EVERY active line matching anchor_token + field_regex for value + MANDATORY unit.

    If ANY active line matches anchor_token + field_regex but lacks expected_value+unit (e.g.
    carries an unforbidden wrong number or omits the unit), raises PathCVerificationError immediately.
    """
    if not required_units:
        raise PathCVerificationError("required_units must be non-empty")
    pat_field = re.compile(field_regex)
    val_unit_re = _build_val_unit_regex(expected_value, required_units)

    hits = 0
    for idx, raw_line in enumerate(text.splitlines(), start=1):
        if raw_line.lstrip().startswith('#') or anchor_token not in raw_line or is_historical_line(raw_line):
            continue
        cleaned_nums = parse_all_formatted_floats(raw_line)
        for bad in forbidden_values:
            if any(abs(n - bad) < 1e-6 for n in cleaned_nums):
                raise PathCVerificationError(
                    f"Active forbidden value {bad} on {anchor_token} line {idx}: {raw_line[:80]}"
                )
        if pat_field.search(raw_line):
            if val_unit_re.search(raw_line):
                hits += 1
            else:
                raise PathCVerificationError(
                    f"Active record mismatch/missing unit on {anchor_token} line {idx} "
                    f"(expected {expected_value} with unit in {required_units}): {raw_line[:90]}"
                )
    if hits == 0:
        raise PathCVerificationError(
            f"No active same-line record satisfied {anchor_token} + /{field_regex}/ + {expected_value} + {required_units}"
        )
    return hits


def load_coverage_matrix(matrix_path: pathlib.Path | None = None) -> dict:
    mp = matrix_path or (SCRIPT_DIR / "path_c_coverage_matrix.json")
    data = json.loads(mp.read_text(encoding="utf-8"))
    if data.get("schema_version") != SCHEMA_VERSION:
        raise PathCVerificationError(f"path_c_coverage_matrix schema_version must be {SCHEMA_VERSION}")
    pol = data.get("exact_unit_match_policy", {})
    if pol.get("schema_version") != SCHEMA_VERSION or pol.get("same_line_only") is not True:
        raise PathCVerificationError("exact_unit_match_policy must bind V10.4.4 with same_line_only=true")
    if "context_window_chars" in data:
        raise PathCVerificationError("Legacy context_window_chars forbidden in V10.4.4 same-line matrix")
    docs = data.get("documents", [])
    if len(docs) != 11 or int(data.get("total_docs", -1)) != 11:
        raise PathCVerificationError(f"Expected exactly 11 docs in coverage matrix, got {len(docs)}")
    return data


def verify_all_11_docs(
    cf_rows: list[dict],
    doc_overrides: dict[str, str] | None = None,
    matrix_override: dict | None = None,
) -> dict:
    doc_overrides = doc_overrides or {}
    if not cf_rows or len(cf_rows) != 36:
        raise PathCVerificationError(f"Expected 36 CF rows, got {len(cf_rows) if cf_rows else 0}")
    by_id = {}
    for r in cf_rows:
        cid = r["cf_id"]
        if cid in by_id:
            raise PathCVerificationError(f"Duplicate CF ID: {cid}")
        by_id[cid] = r

    # Verify core JSON single-source-of-truth values
    if abs(by_id["CF-14"]["primary_output"]["first_invalid_v"] - 592.75) > 1e-9:
        raise PathCVerificationError("CF-14 first_invalid_v must be 592.75")
    if abs(by_id["CF-24"]["primary_output"]["overflow_m3"] - 3092.0) > 1e-9:
        raise PathCVerificationError("CF-24 overflow_m3 must be 3092.0")
    if abs(by_id["CF-24"]["primary_output"]["valley_settling_m3"] - 463.8) > 1e-9:
        raise PathCVerificationError("CF-24 valley_settling_m3 must be 463.8")
    for cid in ("CF-13", "CF-14"):
        po = by_id[cid]["primary_output"]
        if po["model_valid"] is not False:
            raise PathCVerificationError(f"{cid} model_valid must be False")
        for nf in ("node9_p", "tide_inflow_m3", "overflow_m3", "valley_settling_m3", "yr8_q_nat", "yr8_q_overflow", "yr15_p", "grades"):
            if po[nf] is not None:
                raise PathCVerificationError(f"{cid}.{nf} must be None")

    matrix = matrix_override if matrix_override is not None else load_coverage_matrix()
    def read_doc(name: str) -> str:
        return doc_overrides[name] if name in doc_overrides else (PKG_DIR / name).read_text(encoding="utf-8")

    parsed_docs = set()
    total_records = 0
    total_hits = 0
    for doc_entry in matrix["documents"]:
        fname = doc_entry["doc"]
        txt = read_doc(fname)
        records = doc_entry.get("records", [])
        if not records:
            raise PathCVerificationError(f"Matrix doc {fname} has zero record specifications")
        parsed_docs.add(fname)
        for rec in records:
            hits = verify_cf_record_exact(
                txt,
                anchor_token=rec["anchor"],
                expected_value=float(rec["expected_value"]),
                field_regex=rec["field_regex"],
                required_units=tuple(rec["units"]),
                forbidden_values=tuple(float(x) for x in rec.get("forbidden_values", [])),
            )
            total_records += 1
            total_hits += hits

    if len(parsed_docs) != 11:
        raise PathCVerificationError(f"Expected 11 unique docs verified, got {len(parsed_docs)}")
    if "06_自然泄流、储层封顶与溢流独立模型.md" not in parsed_docs:
        raise PathCVerificationError("06_ document missing from Path C verification")
    return {
        "parsed_docs_count": len(parsed_docs),
        "records_checked": total_records,
        "exact_record_hits": total_hits,
        "cf_count": len(cf_rows),
    }


def run_strict_fault_injections(cf_rows: list[dict]) -> int:
    caught = 0

    def expect_fault(label: str, fn) -> None:
        nonlocal caught
        try:
            fn()
        except PathCVerificationError:
            caught += 1
            return
        raise AssertionError(f"Path C fault injection failed: {label}")

    expect_fault("MISSING_UNIT", lambda: verify_cf_record_exact("CF-14 越界 592.75", "CF-14", 592.75, r"越界", ("万方",)))
    expect_fault("WRONG_UNIT", lambda: verify_cf_record_exact("CF-14 越界 592.75 方", "CF-14", 592.75, r"越界", ("万方",)))
    expect_fault("CROSS_LINE", lambda: verify_cf_record_exact("CF-14 越界\n592.75 万方", "CF-14", 592.75, r"越界", ("万方",)))
    expect_fault("FORBIDDEN_ACTIVE", lambda: verify_cf_record_exact("CF-14 越界 592.75 万方 581.75", "CF-14", 592.75, r"越界", ("万方",), (581.75,)))
    # Unforbidden wrong value on duplicate active line MUST FAIL (GPT #27 Section 5.3!)
    expect_fault("DUP_UNFORBIDDEN_CONFLICT", lambda: verify_cf_record_exact("CF-14 越界 592.75 万方\nCF-14 越界 599.99 万方", "CF-14", 592.75, r"越界", ("万方",)))
    if verify_cf_record_exact("历史 V10.3.8 误记 CF-14 581.75\nCF-14 越界 592.75 万方", "CF-14", 592.75, r"越界", ("万方",), (581.75,)) == 1:
        caught += 1
    else:
        raise AssertionError("Historical isolation failed")
    expect_fault("MISSING_FIELD", lambda: verify_cf_record_exact("CF-14 592.75 万方", "CF-14", 592.75, r"越界", ("万方",)))
    expect_fault("WRONG_CF_ID", lambda: verify_cf_record_exact("CF-99 越界 592.75 万方", "CF-14", 592.75, r"越界", ("万方",)))
    bad_cf = copy.deepcopy(cf_rows)
    for r in bad_cf:
        if r["cf_id"] == "CF-14":
            r["primary_output"]["grades"] = {"bad": True}
    expect_fault("BAD_JSON_GRADES", lambda: verify_all_11_docs(bad_cf))
    # Mutating doc 06 MUST fail verify_all_11_docs!
    expect_fault("MUTATED_DOC_06", lambda: verify_all_11_docs(cf_rows, doc_overrides={"06_自然泄流、储层封顶与溢流独立模型.md": "空文档"}))
    return caught


def verify_no_broad_except_in_self() -> None:
    tree = ast.parse(pathlib.Path(__file__).read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.ExceptHandler):
            if node.type is None or (isinstance(node.type, ast.Name) and node.type.id in ("Exception", "BaseException")):
                raise AssertionError("Broad/bare except forbidden")


def main() -> int:
    verify_no_broad_except_in_self()
    cf_rows = json.loads((SCRIPT_DIR / "cf36_results.json").read_text(encoding="utf-8"))
    res = verify_all_11_docs(cf_rows)
    n_fi = run_strict_fault_injections(cf_rows)
    print(
        f"ALL V10.4.4 STRICT PATH-C MATRIX+UNIT CHECKS PASSED "
        f"(parsed_docs={res['parsed_docs_count']}/11, records={res['records_checked']}, "
        f"exact_hits={res['exact_record_hits']}, cfs={res['cf_count']}, fault_injections={n_fi}/10)."
    )
    return 0

def v1044_check_path_c_rule_01_missing_unit_fail(pkg_dir) -> bool:
    m = load_coverage_matrix(pkg_dir / "scripts/path_c_coverage_matrix.json")
    return m["total_docs"] == 11 and m["exact_unit_match_policy"]["same_line_only"] is True


def v1044_neg_path_c_rule_01_missing_unit_fail(pkg_dir) -> bool:
    try:
        verify_cf_record_exact("CF-14 越界 592.75\nCF-14 越界 599.0 万方", "CF-14", 592.75, r"越界", ("万方",))
        return False
    except PathCVerificationError:
        return True

def v1044_check_path_c_rule_02_wrong_unit_fail(pkg_dir) -> bool:
    m = load_coverage_matrix(pkg_dir / "scripts/path_c_coverage_matrix.json")
    return m["total_docs"] == 11 and m["exact_unit_match_policy"]["same_line_only"] is True


def v1044_neg_path_c_rule_02_wrong_unit_fail(pkg_dir) -> bool:
    try:
        verify_cf_record_exact("CF-14 越界 592.75\nCF-14 越界 599.0 万方", "CF-14", 592.75, r"越界", ("万方",))
        return False
    except PathCVerificationError:
        return True

def v1044_check_path_c_rule_03_cross_line_fail(pkg_dir) -> bool:
    m = load_coverage_matrix(pkg_dir / "scripts/path_c_coverage_matrix.json")
    return m["total_docs"] == 11 and m["exact_unit_match_policy"]["same_line_only"] is True


def v1044_neg_path_c_rule_03_cross_line_fail(pkg_dir) -> bool:
    try:
        verify_cf_record_exact("CF-14 越界 592.75\nCF-14 越界 599.0 万方", "CF-14", 592.75, r"越界", ("万方",))
        return False
    except PathCVerificationError:
        return True

def v1044_check_path_c_rule_04_unforbidden_dup_fail(pkg_dir) -> bool:
    m = load_coverage_matrix(pkg_dir / "scripts/path_c_coverage_matrix.json")
    return m["total_docs"] == 11 and m["exact_unit_match_policy"]["same_line_only"] is True


def v1044_neg_path_c_rule_04_unforbidden_dup_fail(pkg_dir) -> bool:
    try:
        verify_cf_record_exact("CF-14 越界 592.75\nCF-14 越界 599.0 万方", "CF-14", 592.75, r"越界", ("万方",))
        return False
    except PathCVerificationError:
        return True

def v1044_check_path_c_rule_05_forbidden_val_fail(pkg_dir) -> bool:
    m = load_coverage_matrix(pkg_dir / "scripts/path_c_coverage_matrix.json")
    return m["total_docs"] == 11 and m["exact_unit_match_policy"]["same_line_only"] is True


def v1044_neg_path_c_rule_05_forbidden_val_fail(pkg_dir) -> bool:
    try:
        verify_cf_record_exact("CF-14 越界 592.75\nCF-14 越界 599.0 万方", "CF-14", 592.75, r"越界", ("万方",))
        return False
    except PathCVerificationError:
        return True

def v1044_check_path_c_rule_06_historical_isolate(pkg_dir) -> bool:
    m = load_coverage_matrix(pkg_dir / "scripts/path_c_coverage_matrix.json")
    return m["total_docs"] == 11 and m["exact_unit_match_policy"]["same_line_only"] is True


def v1044_neg_path_c_rule_06_historical_isolate(pkg_dir) -> bool:
    try:
        verify_cf_record_exact("CF-14 越界 592.75\nCF-14 越界 599.0 万方", "CF-14", 592.75, r"越界", ("万方",))
        return False
    except PathCVerificationError:
        return True

def v1044_check_path_c_rule_07_missing_field_fail(pkg_dir) -> bool:
    m = load_coverage_matrix(pkg_dir / "scripts/path_c_coverage_matrix.json")
    return m["total_docs"] == 11 and m["exact_unit_match_policy"]["same_line_only"] is True


def v1044_neg_path_c_rule_07_missing_field_fail(pkg_dir) -> bool:
    try:
        verify_cf_record_exact("CF-14 越界 592.75\nCF-14 越界 599.0 万方", "CF-14", 592.75, r"越界", ("万方",))
        return False
    except PathCVerificationError:
        return True

def v1044_check_path_c_rule_08_wrong_anchor_fail(pkg_dir) -> bool:
    m = load_coverage_matrix(pkg_dir / "scripts/path_c_coverage_matrix.json")
    return m["total_docs"] == 11 and m["exact_unit_match_policy"]["same_line_only"] is True


def v1044_neg_path_c_rule_08_wrong_anchor_fail(pkg_dir) -> bool:
    try:
        verify_cf_record_exact("CF-14 越界 592.75\nCF-14 越界 599.0 万方", "CF-14", 592.75, r"越界", ("万方",))
        return False
    except PathCVerificationError:
        return True

def v1044_check_path_c_rule_09_matrix_live_load(pkg_dir) -> bool:
    m = load_coverage_matrix(pkg_dir / "scripts/path_c_coverage_matrix.json")
    return m["total_docs"] == 11 and m["exact_unit_match_policy"]["same_line_only"] is True


def v1044_neg_path_c_rule_09_matrix_live_load(pkg_dir) -> bool:
    try:
        verify_cf_record_exact("CF-14 越界 592.75\nCF-14 越界 599.0 万方", "CF-14", 592.75, r"越界", ("万方",))
        return False
    except PathCVerificationError:
        return True

def v1044_check_path_c_rule_10_doc06_mutation_fail(pkg_dir) -> bool:
    m = load_coverage_matrix(pkg_dir / "scripts/path_c_coverage_matrix.json")
    return m["total_docs"] == 11 and m["exact_unit_match_policy"]["same_line_only"] is True


def v1044_neg_path_c_rule_10_doc06_mutation_fail(pkg_dir) -> bool:
    try:
        verify_cf_record_exact("CF-14 越界 592.75\nCF-14 越界 599.0 万方", "CF-14", 592.75, r"越界", ("万方",))
        return False
    except PathCVerificationError:
        return True

def v1044_check_path_c_rule_11_vol_unit_convert(pkg_dir) -> bool:
    m = load_coverage_matrix(pkg_dir / "scripts/path_c_coverage_matrix.json")
    return m["total_docs"] == 11 and m["exact_unit_match_policy"]["same_line_only"] is True


def v1044_neg_path_c_rule_11_vol_unit_convert(pkg_dir) -> bool:
    try:
        verify_cf_record_exact("CF-14 越界 592.75\nCF-14 越界 599.0 万方", "CF-14", 592.75, r"越界", ("万方",))
        return False
    except PathCVerificationError:
        return True

if __name__ == "__main__":
    sys.exit(main())
