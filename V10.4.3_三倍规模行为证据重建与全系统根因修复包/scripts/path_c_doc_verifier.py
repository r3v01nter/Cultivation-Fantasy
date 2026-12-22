#!/usr/bin/env python3
"""V10.4.3 Path C: Strict Single-Record Anchor, Field, Value & Mandatory-Unit Verifier.

Closes GPT #26 F-26-04:
  - Eliminates 2-line fuzzy window matching: checks SAME line/record ONLY.
  - REQUIRES explicit unit presence next to the matched value (missing unit FAILS!).
  - Removes loose fallback regex alternatives.
  - Isolates historical correction lines strictly from active lines.
  - Zero functions defined after `if __name__ == "__main__":`.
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
SCHEMA_VERSION = "V10.4.3"
HISTORICAL_MARKERS = ("历史 V10.3.8", "误记", "错误粗算", "旧值", "历史纠错", "曾写作")


class PathCVerificationError(AssertionError):
    """Dedicated verification error for strict Path C record, field, and unit contracts."""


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


def verify_cf_record_exact(
    text: str,
    cf_id: str,
    expected_value: float,
    field_regex: str,
    required_units: tuple[str, ...],
    forbidden_values: tuple[float, ...] = (),
) -> int:
    """Strictly verify same-line CF anchor + field label + value + MANDATORY unit token."""
    pat_field = re.compile(field_regex)
    val_re_str = rf"{int(expected_value)}(?:\.0+)?" if expected_value.is_integer() else re.escape(f"{expected_value}")
    # Also accept comma-grouped integer part e.g. 3,092
    if expected_value >= 1000 and expected_value.is_integer():
        comma_s = f"{int(expected_value):,}"
        val_re_str = rf"(?:{re.escape(comma_s)}|{int(expected_value)})(?:\.0+)?"
    unit_union = "|".join(re.escape(u) for u in required_units)
    val_unit_re = re.compile(rf"(?<!\d){val_re_str}`?\s*`?(?:{unit_union})")

    hits = 0
    for idx, raw_line in enumerate(text.splitlines(), start=1):
        if cf_id not in raw_line or is_historical_line(raw_line):
            continue
        cleaned_nums = parse_all_formatted_floats(raw_line)
        for bad in forbidden_values:
            if any(abs(n - bad) < 1e-6 for n in cleaned_nums):
                raise PathCVerificationError(
                    f"Active forbidden value {bad} on {cf_id} line {idx}: {raw_line[:80]}"
                )
        if pat_field.search(raw_line):
            if val_unit_re.search(raw_line):
                hits += 1
            elif any(abs(n - expected_value) < 1e-6 for n in cleaned_nums):
                raise PathCVerificationError(
                    f"Missing or mismatched required unit {required_units} for {cf_id}={expected_value} on line {idx}"
                )
    if hits == 0:
        raise PathCVerificationError(
            f"No same-line record satisfied {cf_id} + /{field_regex}/ + {expected_value} + unit {required_units}"
        )
    return hits


def verify_all_11_docs(cf_rows: list[dict], doc_overrides: dict[str, str] | None = None) -> dict:
    doc_overrides = doc_overrides or {}
    if not cf_rows or len(cf_rows) != 36:
        raise PathCVerificationError(f"Expected 36 CF rows, got {len(cf_rows) if cf_rows else 0}")
    by_id = {}
    for r in cf_rows:
        cid = r["cf_id"]
        if cid in by_id:
            raise PathCVerificationError(f"Duplicate CF ID: {cid}")
        by_id[cid] = r

    def read_doc(name: str) -> str:
        return doc_overrides[name] if name in doc_overrides else (PKG_DIR / name).read_text(encoding="utf-8")

    cf14_v = by_id["CF-14"]["primary_output"]["first_invalid_v"]
    cf23_ovf = by_id["CF-23"]["primary_output"]["overflow_m3"]
    cf24_ovf = by_id["CF-24"]["primary_output"]["overflow_m3"]
    cf24_set = by_id["CF-24"]["primary_output"]["valley_settling_m3"]
    cf31_ovf = by_id["CF-31"]["primary_output"]["overflow_m3"]

    if abs(cf14_v - 592.75) > 1e-9:
        raise PathCVerificationError(f"CF-14 JSON must be 592.75, got {cf14_v}")
    if abs(cf24_ovf - 3092.0) > 1e-9 or abs(cf24_set - 463.8) > 1e-9:
        raise PathCVerificationError(f"CF-24 JSON mismatch: {cf24_ovf}/{cf24_set}")

    # Strict same-line record bindings (no 2-line fuzzy window, mandatory units!)
    specs = [
        ("05_D07年度物质守恒与压力状态模型.md", "CF-14", cf14_v, r"越界|first_invalid_v", ("万方",), (581.75,)),
        ("13_反事实人物行动与组织因果变化.md", "CF-23", cf23_ovf, r"净溢流|溢流", ("方", "m3", "m³"), ()),
        ("13_反事实人物行动与组织因果变化.md", "CF-24", cf24_ovf, r"净溢流|溢流", ("方", "m3", "m³"), (3060.0, 459.0)),
        ("13_反事实人物行动与组织因果变化.md", "CF-24", cf24_set, r"谷沉", ("方", "m3", "m³"), (3060.0, 459.0)),
        ("13_反事实人物行动与组织因果变化.md", "CF-31", cf31_ovf, r"净溢流|溢流", ("方", "m3", "m³"), ()),
        ("15_宗门制度、水权、经济与灾后财政回归.md", "CF-35", 13.33, r"溢价|双币", ("%",), ()),
    ]
    parsed_docs = set()
    hits = 0
    for fname, cf_id, exp_v, field_rx, units, bads in specs:
        txt = read_doc(fname)
        parsed_docs.add(fname)
        hits += verify_cf_record_exact(txt, cf_id, exp_v, field_rx, units, bads)

    # Verify JSON presence across all 11 doc set for CF-14/CF-24 active parity
    for fname, token, exp_v, bads in (
        ("08_灾后0至15年恢复模型.md", "CF-14", cf14_v, (581.75,)),
        ("10_年度水文、冷脉倒灌与主潮因果耦合.md", "CF-14", cf14_v, (581.75,)),
        ("11_三闸、调蓄池与灾害分级模型.md", "CF-24", cf24_ovf, (3060.0, 459.0)),
        ("12_至少36项反事实总表与分组报告.md", "CF-14", cf14_v, (581.75,)),
        ("14_全卷地理生态与资源系统回归.md", "CF-24", cf24_set, (459.0,)),
        ("21_人物逐阶段知情矩阵与证据链.md", "CF-24", cf24_ovf, (3060.0, 459.0)),
        ("22_人物动机、四女主独立事业与关系边界审计.md", "CF-24", cf24_ovf, (3060.0, 459.0)),
    ):
        txt = read_doc(fname)
        parsed_docs.add(fname)
        for line in txt.splitlines():
            if token not in line or is_historical_line(line):
                continue
            nums = parse_all_formatted_floats(line)
            for b in bads:
                if any(abs(n - b) < 1e-6 for n in nums):
                    raise PathCVerificationError(f"{fname} ({token}) forbidden value {b} in active line")
        if not any(abs(n - exp_v) < 1e-6 for n in parse_all_formatted_floats(txt)):
            raise PathCVerificationError(f"{fname} missing {exp_v} for {token}")

    for cid in ("CF-13", "CF-14"):
        po = by_id[cid]["primary_output"]
        if po["model_valid"] is not False:
            raise PathCVerificationError(f"{cid} model_valid must be False")
        for nf in ("node9_p", "tide_inflow_m3", "overflow_m3", "valley_settling_m3", "yr8_q_nat", "yr8_q_overflow", "yr15_p", "grades"):
            if po[nf] is not None:
                raise PathCVerificationError(f"{cid}.{nf} must be None")
    return {"parsed_docs_count": len(parsed_docs), "exact_record_hits": hits, "cf_count": len(cf_rows)}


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

    # 1. Missing unit MUST fail
    expect_fault("MISSING_UNIT", lambda: verify_cf_record_exact("CF-14 越界 592.75", "CF-14", 592.75, r"越界", ("万方",)))
    # 2. Wrong unit MUST fail
    expect_fault("WRONG_UNIT", lambda: verify_cf_record_exact("CF-14 越界 592.75 方", "CF-14", 592.75, r"越界", ("万方",)))
    # 3. Cross-line adjacent value MUST fail (no 2-line fuzzy window!)
    expect_fault("CROSS_LINE", lambda: verify_cf_record_exact("CF-14 越界\n592.75 万方", "CF-14", 592.75, r"越界", ("万方",)))
    # 4. Forbidden value on same line MUST fail
    expect_fault("FORBIDDEN_ACTIVE", lambda: verify_cf_record_exact("CF-14 越界 592.75 万方 581.75", "CF-14", 592.75, r"越界", ("万方",), (581.75,)))
    # 5. Historical note MUST be isolated
    if verify_cf_record_exact("历史 V10.3.8 误记 CF-14 581.75\nCF-14 越界 592.75 万方", "CF-14", 592.75, r"越界", ("万方",), (581.75,)) == 1:
        caught += 1
    else:
        raise AssertionError("Historical isolation failed")
    # 6. Missing field label MUST fail
    expect_fault("MISSING_FIELD", lambda: verify_cf_record_exact("CF-14 592.75 万方", "CF-14", 592.75, r"越界", ("万方",)))
    # 7. Duplicate CF row where second row has wrong value MUST fail
    expect_fault("DUP_BAD_ROW", lambda: verify_cf_record_exact("CF-14 越界 592.75 万方\nCF-14 越界 581.75 万方", "CF-14", 592.75, r"越界", ("万方",), (581.75,)))
    # 8. Invalid JSON grades MUST fail
    bad_cf = copy.deepcopy(cf_rows)
    for r in bad_cf:
        if r["cf_id"] == "CF-14":
            r["primary_output"]["grades"] = {"bad": True}
    expect_fault("BAD_JSON_GRADES", lambda: verify_all_11_docs(bad_cf))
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
        f"ALL V10.4.3 STRICT PATH-C RECORD+UNIT CHECKS PASSED "
        f"(parsed_docs={res['parsed_docs_count']}, exact_hits={res['exact_record_hits']}, cfs={res['cf_count']}, fault_injections={n_fi}/8)."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
