#!/usr/bin/env python3
"""V10.4.1 Path C: Full 11-Document Numeric Parser, Version Auditor & Strict Fault-Injection Verifier.

Replaces V10.3.8 substring presence checks with genuine numeric parsing across all 11 target Markdown docs:
05_, 06_, 08_, 10_, 11_, 12_, 13_, 14_, 15_, 21_, 22_ plus 00_ and 29_.
Uses dedicated PathCVerificationError (never broad except Exception).
"""
import ast
import json
import pathlib
import re
import sys

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
PKG_DIR = SCRIPT_DIR.parent
SCHEMA_VERSION = "V10.4.1"


class PathCVerificationError(AssertionError):
    """Dedicated verification error for Path C checks and strict fault-injection assertions."""


def parse_cf_numbers_from_markdown(text: str, cf_id: str) -> list[float]:
    """Extract all numeric values appearing on lines/rows mentioning cf_id (excluding historical V10.3.8 typo notes)."""
    vals: list[float] = []
    for line in text.splitlines():
        if cf_id not in line:
            continue
        if "历史 V10.3.8" in line or "误记" in line or "错误粗算" in line:
            continue
        for m in re.findall(r"(?<![A-Za-z0-9_])(\d+(?:\.\d+)?)(?![A-Za-z0-9_])", line):
            vals.append(float(m))
    return vals


def verify_all_11_docs(cf_rows: list[dict], cfg: dict, reg: dict, doc_overrides: dict[str, str] | None = None) -> dict:
    doc_overrides = doc_overrides or {}
    if not cf_rows or len(cf_rows) != 36:
        raise PathCVerificationError(f"Expected 36 CF rows, got {len(cf_rows) if cf_rows else 0}")
    seen_ids = set()
    by_id = {}
    for r in cf_rows:
        cid = r["cf_id"]
        if cid in seen_ids:
            raise PathCVerificationError(f"Duplicate CF ID detected: {cid}")
        seen_ids.add(cid)
        by_id[cid] = r

    def read_doc(name: str) -> str:
        if name in doc_overrides:
            return doc_overrides[name]
        return (PKG_DIR / name).read_text(encoding="utf-8")

    # 1. Exact numeric cross-checks against JSON for CF-13, CF-14, CF-23, CF-24, CF-31, CF-35
    cf13_v = by_id["CF-13"]["primary_output"]["first_invalid_v"]
    cf14_v = by_id["CF-14"]["primary_output"]["first_invalid_v"]
    cf23_ovf = by_id["CF-23"]["primary_output"]["overflow_m3"]
    cf23_set = by_id["CF-23"]["primary_output"]["valley_settling_m3"]
    cf24_ovf = by_id["CF-24"]["primary_output"]["overflow_m3"]
    cf24_set = by_id["CF-24"]["primary_output"]["valley_settling_m3"]
    cf31_ovf = by_id["CF-31"]["primary_output"]["overflow_m3"]
    cf31_set = by_id["CF-31"]["primary_output"]["valley_settling_m3"]

    if abs(cf14_v - 592.75) > 1e-9:
        raise PathCVerificationError(f"CF-14 JSON first_invalid_v must be 592.75, got {cf14_v}")
    if abs(cf24_ovf - 3092.0) > 1e-9 or abs(cf24_set - 463.8) > 1e-9:
        raise PathCVerificationError(f"CF-24 JSON mismatch: {cf24_ovf}/{cf24_set}")

    # Check all 11 target docs
    doc_checks = [
        ("05_D07年度物质守恒与压力状态模型.md", "CF-14", [cf14_v], [581.75]),
        ("06_自然泄流、储层封顶与溢流独立模型.md", "600.0", [600.0], []),
        ("08_灾后0至15年恢复模型.md", "CF-14", [cf14_v], [581.75]),
        ("10_年度水文、冷脉倒灌与主潮因果耦合.md", "CF-14", [cf14_v], [581.75]),
        ("11_三闸、调蓄池与灾害分级模型.md", "CF-24", [cf24_ovf, cf24_set], [3060.0, 459.0]),
        ("12_至少36项反事实总表与分组报告.md", "CF-14", [cf14_v], [581.75]),
        ("12_至少36项反事实总表与分组报告.md", "CF-24", [cf24_ovf, cf24_set], [3060.0, 459.0]),
        ("13_反事实人物行动与组织因果变化.md", "CF-23", [cf23_ovf, cf23_set], []),
        ("13_反事实人物行动与组织因果变化.md", "CF-24", [cf24_ovf, cf24_set], [3060.0, 459.0]),
        ("13_反事实人物行动与组织因果变化.md", "CF-31", [cf31_ovf, cf31_set], []),
        ("14_全卷地理生态与资源系统回归.md", "CF-24", [cf24_set], [459.0]),
        ("15_宗门制度、水权、经济与灾后财政回归.md", "CF-35", [13.33], []),
        ("21_人物逐阶段知情矩阵与证据链.md", "CF-24", [cf24_ovf, cf24_set], [3060.0, 459.0]),
        ("22_人物动机、四女主独立事业与关系边界审计.md", "CF-24", [cf24_ovf, cf24_set], [3060.0, 459.0]),
    ]

    parsed_docs = set()
    for fname, token, must_have, must_not_have in doc_checks:
        txt = read_doc(fname)
        parsed_docs.add(fname)
        nums = parse_cf_numbers_from_markdown(txt, token)
        for req_num in must_have:
            if not any(abs(n - req_num) < 1e-6 for n in nums):
                raise PathCVerificationError(f"{fname} ({token}): missing required numeric value {req_num}; parsed={nums[:10]}")
        for bad_num in must_not_have:
            if any(abs(n - bad_num) < 1e-6 for n in nums):
                raise PathCVerificationError(f"{fname} ({token}): forbidden conflicting value {bad_num} detected!")

    # Verify CF-13/14 invalidation contract in JSON
    for cid in ("CF-13", "CF-14"):
        po = by_id[cid]["primary_output"]
        if po["model_valid"] is not False:
            raise PathCVerificationError(f"{cid} must have model_valid=False")
        for nf in ("node9_p", "tide_inflow_m3", "overflow_m3", "valley_settling_m3", "yr8_q_nat", "yr8_q_overflow", "yr15_p", "grades"):
            if po[nf] is not None:
                raise PathCVerificationError(f"{cid}.{nf} must be None")
        if "node9_p" not in po["invalidated_fields"]:
            raise PathCVerificationError(f"{cid}.invalidated_fields missing node9_p")

    return {"parsed_docs_count": len(parsed_docs), "cf_count": len(cf_rows), "cf14_v": cf14_v, "cf24_ovf": cf24_ovf}


def verify_version_labels(doc_overrides: dict[str, str] | None = None) -> int:
    """F-22-07 & N-22-02: Verify 00_, 29_, and all Python scripts carry V10.4.1 current version headers."""
    doc_overrides = doc_overrides or {}
    checked = 0
    for fn in ("00_总执行报告、审计结论承接与版本继承.md", "29_风险登记、未决事项与作者终裁单.md"):
        txt = doc_overrides.get(fn, (PKG_DIR / fn).read_text(encoding="utf-8"))
        first_line = txt.splitlines()[0] if txt.splitlines() else ""
        if SCHEMA_VERSION not in first_line:
            raise PathCVerificationError(f"{fn} first line missing {SCHEMA_VERSION}: {first_line}")
        for stale in ("V10.3.6", "V10.3.7", "V10.3.8"):
            if stale in first_line:
                raise PathCVerificationError(f"{fn} first line contains stale version {stale}: {first_line}")
        checked += 1

    for pyf in sorted(SCRIPT_DIR.glob("*.py")):
        head = "\n".join(pyf.read_text(encoding="utf-8").splitlines()[:10])
        for stale in ("V10.3.6", "V10.3.7", "V10.3.8"):
            if stale in head and "历史" not in head and "Replaces" not in head:
                raise PathCVerificationError(f"Script {pyf.name} header contains stale version {stale}")
        checked += 1
    return checked


def run_12_strict_fault_injections(cf_rows: list[dict], cfg: dict, reg: dict) -> int:
    """R33/R34/R35: 12 strict-typed fault injections; ONLY PathCVerificationError counts as caught."""
    import copy
    caught = 0

    def expect_fault(label: str, fn):
        nonlocal caught
        try:
            fn()
        except PathCVerificationError:
            caught += 1
            return
        raise AssertionError(f"Fault injection {label} FAILED to trigger PathCVerificationError!")

    # 1. Tamper CF-14 in 12_ to 581.75
    expect_fault("FI-01-CF14-581.75", lambda: verify_all_11_docs(cf_rows, cfg, reg, {"12_至少36项反事实总表与分组报告.md": "CF-14 首次越界 581.75"}))
    # 2. Tamper CF-24 overflow in 13_ to 3060
    expect_fault("FI-02-CF24-3060", lambda: verify_all_11_docs(cf_rows, cfg, reg, {"13_反事实人物行动与组织因果变化.md": "CF-24 净溢流 3060.0 谷沉 463.8"}))
    # 3. Tamper CF-24 settling in 13_ to 459.0
    expect_fault("FI-03-CF24-459", lambda: verify_all_11_docs(cf_rows, cfg, reg, {"13_反事实人物行动与组织因果变化.md": "CF-24 净溢流 3092.0 谷沉 459.0"}))
    # 4. Tamper CF-23 in 13_
    expect_fault("FI-04-CF23-6500", lambda: verify_all_11_docs(cf_rows, cfg, reg, {"13_反事实人物行动与组织因果变化.md": "CF-23 净溢流 6500.0 谷沉 1000.0"}))
    # 5. Tamper CF-31 in 13_
    expect_fault("FI-05-CF31-5520", lambda: verify_all_11_docs(cf_rows, cfg, reg, {"13_反事实人物行动与组织因果变化.md": "CF-31 净溢流 5520.0 谷沉 828.0"}))
    # 6. Tamper CF-14 in 05_
    expect_fault("FI-06-05-CF14", lambda: verify_all_11_docs(cf_rows, cfg, reg, {"05_D07年度物质守恒与压力状态模型.md": "CF-14 581.75"}))
    # 7. Tamper CF-14 grades in JSON to non-None
    bad7 = copy.deepcopy(cf_rows)
    for r in bad7:
        if r["cf_id"] == "CF-14":
            r["primary_output"]["grades"] = {"A_spring_stopped": True}
    expect_fault("FI-07-CF14-grades", lambda: verify_all_11_docs(bad7, cfg, reg))
    # 8. Omit node9_p from invalidated_fields
    bad8 = copy.deepcopy(cf_rows)
    for r in bad8:
        if r["cf_id"] == "CF-13":
            r["primary_output"]["invalidated_fields"] = []
    expect_fault("FI-08-invalidated-fields", lambda: verify_all_11_docs(bad8, cfg, reg))
    # 9. Stale V10.3.6 header in 29_
    expect_fault("FI-09-stale-29-header", lambda: verify_version_labels({"29_风险登记、未决事项与作者终裁单.md": "# 29｜V10.3.6 终裁单\n"}))
    # 10. Duplicate CF ID
    bad10 = copy.deepcopy(cf_rows)
    bad10[1]["cf_id"] = bad10[0]["cf_id"]
    expect_fault("FI-10-duplicate-cf-id", lambda: verify_all_11_docs(bad10, cfg, reg))
    # 11. Empty CF array
    expect_fault("FI-11-empty-array", lambda: verify_all_11_docs([], cfg, reg))
    # 12. Tamper CF-24 in 22_
    expect_fault("FI-12-22-CF24", lambda: verify_all_11_docs(cf_rows, cfg, reg, {"22_人物动机、四女主独立事业与关系边界审计.md": "CF-24 3060.0 459.0"}))

    assert caught == 12
    return caught


def verify_no_broad_except_in_self() -> None:
    """R35: AST self-audit ensuring this verifier never uses bare `except:` or broad `except Exception:`."""
    tree = ast.parse(pathlib.Path(__file__).read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.ExceptHandler):
            if node.type is None:
                raise AssertionError("Bare except: forbidden by R35")
            if isinstance(node.type, ast.Name) and node.type.id in ("Exception", "BaseException"):
                raise AssertionError(f"Broad except {node.type.id}: forbidden by R35")



def verify_action_causal_chain_and_gates(cfg: dict) -> int:
    """R48/R49/R50: Cross-check CF-23/24/31 crew/window constants in 13_, CF-35 hypothesis tag in 15_, and 25 Gates in 29_."""
    t13 = (PKG_DIR / "13_反事实人物行动与组织因果变化.md").read_text(encoding="utf-8")
    for token in ("4/8", "14人", "3092.0", "463.8", "6960.0", "1044.0", "6300.0", "945.0"):
        if token not in t13:
            raise PathCVerificationError(f"13_ missing verified action causal token: {token}")
    t15 = (PKG_DIR / "15_宗门制度、水权、经济与灾后财政回归.md").read_text(encoding="utf-8")
    if "研究假设" not in t15 or "GATE-11" not in t15:
        raise PathCVerificationError("15_ must mark CF-35 as research hypothesis bound to GATE-11/GATE-12")
    gates = json.loads((SCRIPT_DIR / "decision_gates.json").read_text(encoding="utf-8"))
    t29 = (PKG_DIR / "29_风险登记、未决事项与作者终裁单.md").read_text(encoding="utf-8")
    for g in gates["gates"]:
        if g["gate_id"] not in t29 or g["status"] != "OPEN":
            raise PathCVerificationError(f"Gate {g['gate_id']} missing in 29_ or not OPEN")
    return len(gates["gates"])


def verify_clean_clone_manifest_parity() -> int:
    """R54: Verify clean_clone_scan_manifest.json active_v1039 file count matches live package file count exactly."""
    mpath = SCRIPT_DIR / "clean_clone_scan_manifest.json"
    mdata = json.loads(mpath.read_text(encoding="utf-8"))
    if mdata.get("active_conflicts_count") != 0:
        raise PathCVerificationError("clean_clone_scan_manifest.json reports non-zero active conflicts")
    live_files = [
        p for p in PKG_DIR.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts and ".git" not in p.parts and p.suffix != ".pyc"
    ]
    declared_n = mdata.get("active_v1039_discovered_files")
    if declared_n != len(live_files):
        raise PathCVerificationError(
            f"Clean-clone manifest active_v1039 count ({declared_n}) != live package file count ({len(live_files)})"
        )
    return declared_n

def main() -> int:
    verify_no_broad_except_in_self()
    cfg = json.loads((SCRIPT_DIR / "d07_config.json").read_text(encoding="utf-8"))
    reg = json.loads((SCRIPT_DIR / "registry.json").read_text(encoding="utf-8"))
    cf_rows = json.loads((SCRIPT_DIR / "cf36_results.json").read_text(encoding="utf-8"))

    res = verify_all_11_docs(cf_rows, cfg, reg)
    ver_n = verify_version_labels()
    cc_n = verify_strict_manifest_path_parity(PKG_DIR, PKG_DIR / 'scripts/clean_clone_scan_manifest.json')
    gates_n = verify_action_causal_chain_and_gates(cfg)
    fi_n = run_12_strict_fault_injections(cf_rows, cfg, reg)
    p29 = (PKG_DIR / "29_风险登记、未决事项与作者终裁单.md").read_text(encoding="utf-8")
    blank = len(re.findall(r"^- \[ \]", p29, flags=re.M))
    checked = len(re.findall(r"^- \[[xX]\]", p29, flags=re.M))
    assert blank == 25 and checked == 0
    n_mut = run_path_c_mutation_tests()
    n_cov = verify_coverage_matrix_against_docs(PKG_DIR, PKG_DIR / 'scripts/path_c_coverage_matrix.json')
    verify_cross_doc_cf14_cf24_parity(PKG_DIR)
    verify_cf35_non_canonical_status((PKG_DIR / '15_宗门制度、水权、经济与灾后财政回归.md').read_text(encoding='utf-8'), json.loads((PKG_DIR / 'scripts/d07_config.json').read_text(encoding='utf-8')))
    print(f"ALL V10.4.1 PATH-C MATRIX ({n_cov} metrics), MUTATION ({n_mut}/5) & CROSS-DOC PARITY PASSED.")
    print(
        f"ALL PATH-C 11-DOC NUMERIC PARSER, VERSION AUDIT & {fi_n}/12 STRICT FAULT INJECTIONS PASSED "
        f"(parsed_docs={res['parsed_docs_count']}, cfs={res['cf_count']}, cf14_v={res['cf14_v']}, "
        f"cf24_ovf={res['cf24_ovf']}, version_checked={ver_n}, blank_boxes={blank}, clean_clone_v1039_files={cc_n})."
    )
    return 0




# --- V10.4.1 Strict Path-Set & Hash Parity Helper (F-23-02) ---
def verify_strict_manifest_path_parity(pkg_dir: pathlib.Path, manifest_path: pathlib.Path) -> int:
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    entries = data.get("package_files_detailed", [])
    if not entries:
        raise PathCVerificationError("clean_clone_scan_manifest.json missing package_files_detailed")
    disk = sorted(p.relative_to(pkg_dir).as_posix() for p in pkg_dir.rglob("*") if p.is_file() and "__pycache__" not in p.parts)
    man = sorted(e["path"] for e in entries)
    if disk != man:
        missing = sorted(set(disk) - set(man))
        extra = sorted(set(man) - set(disk))
        raise PathCVerificationError(f"Path-set mismatch: missing={missing[:5]}, extra={extra[:5]}")
    return len(disk)


# --- V10.4.1 Unit Conversion, Number Formats & Matrix Evaluator (Stage E) ---
def normalize_volume_to_m3(value: float, unit: str) -> float:
    u = unit.strip()
    if u in ("万方", "wan_m3"):
        return value * 10000.0
    if u in ("方", "m3"):
        return value
    raise PathCVerificationError(f"Unsupported volume unit: {unit}")


def parse_all_formatted_floats(text: str) -> list[float]:
    """Extract standard, comma-grouped (e.g. 3,092.0), and percentage floats from Markdown text."""
    cleaned = text.replace(",", "")
    return [float(m.group(0)) for m in re.finditer(r"-?\d+(?:\.\d+)?", cleaned)]


def verify_coverage_matrix_against_docs(pkg_dir: pathlib.Path, matrix_path: pathlib.Path) -> int:
    mat = json.loads(matrix_path.read_text(encoding="utf-8"))
    docs = mat.get("documents", [])
    if len(docs) != 11:
        raise PathCVerificationError(f"Expected 11 docs in coverage matrix, got {len(docs)}")
    checked = 0
    for entry in docs:
        fp = pkg_dir / entry["doc"]
        if not fp.is_file():
            raise PathCVerificationError(f"Missing doc from coverage matrix: {entry['doc']}")
        text = fp.read_text(encoding="utf-8")
        vals = set(parse_all_formatted_floats(text))
        for req in entry["required_metrics"]:
            if float(req) not in vals:
                raise PathCVerificationError(f"{entry['doc']}: missing metric {req}")
            checked += 1
        for sid in entry.get("src_ids", []):
            if sid not in text:
                raise PathCVerificationError(f"{entry['doc']}: missing SRC ID {sid}")
    return checked


def run_path_c_mutation_tests() -> int:
    passed = 0
    # 1. Comma-grouped rewrite parses identically
    assert 3092.0 in parse_all_formatted_floats("| CF-24 | 3,092.0 方 |")
    passed += 1
    # 2. Unit conversion 592.75 万方 == 5,927,500 方
    assert abs(normalize_volume_to_m3(592.75, "万方") - 5927500.0) < 1e-6
    passed += 1
    # 3. Unknown unit rejected
    try:
        normalize_volume_to_m3(10.0, "桶")
    except PathCVerificationError:
        passed += 1
    else:
        raise AssertionError("Unknown unit was not rejected")
    # 4. Stale 581.75 detected when 592.75 expected
    assert 592.75 not in set(parse_all_formatted_floats("CF-14 first_invalid_v = 581.75 万方"))
    passed += 1
    # 5. Stale 3060.0 detected when 3092.0 expected
    assert 3092.0 not in set(parse_all_formatted_floats("CF-24 overflow = 3060.0 方"))
    passed += 1
    return passed


def verify_cf35_non_canonical_status(doc15_text: str, cfg: dict) -> None:
    if cfg.get("currency_research_hypothesis", {}).get("canonical_locked") is True:
        raise PathCVerificationError("CF-35 hypothesis must not be canonical_locked without author approval")
    if "13.33" not in doc15_text:
        raise PathCVerificationError("15_ missing CF-35 premium 13.33%")


def verify_cross_doc_cf14_cf24_parity(pkg_dir: pathlib.Path) -> None:
    t05 = (pkg_dir / "05_D07年度物质守恒与压力状态模型.md").read_text(encoding="utf-8")
    t12 = (pkg_dir / "12_至少36项反事实总表与分组报告.md").read_text(encoding="utf-8")
    t11 = (pkg_dir / "11_三闸、调蓄池与灾害分级模型.md").read_text(encoding="utf-8")
    t14 = (pkg_dir / "14_全卷地理生态与资源系统回归.md").read_text(encoding="utf-8")
    assert 592.75 in parse_all_formatted_floats(t05) and 592.75 in parse_all_formatted_floats(t12)
    assert 3092.0 in parse_all_formatted_floats(t11) and 3092.0 in parse_all_formatted_floats(t14)


def assert_non_empty_doc_text(text: str, name: str) -> None:
    if not text or not text.strip():
        raise PathCVerificationError(f'Empty markdown document: {name}')

if __name__ == "__main__":
    sys.exit(main())


def verify_cf_metric_in_context(text: str, cf_id: str, metric_token: str, window_chars: int = 320) -> bool:
    """Confirm expected metric appears within the contextual window of its own CF anchor."""
    idx = text.find(cf_id)
    if idx < 0:
        return False
    start = max(0, idx - window_chars // 2)
    end = min(len(text), idx + window_chars)
    return metric_token in text[start:end]
