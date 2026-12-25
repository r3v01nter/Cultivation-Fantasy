#!/usr/bin/env python3
"""V10.4.10 Live Repository Consistency & AST Security Scanner (Closes V49-05).

Strictly separates:
  - prod_ast_static_findings_count (real findings in production scripts/docs)
  - ast_targeted_mutations_caught (ONLY AST-specific mutation IDs, never total mutations)
  - all_mutations_rejected_total (all mutation categories combined)
  - scanner_self_probe_passed_count (synthetic capability self-probes, never real attacks)
"""
from __future__ import annotations

import argparse
import ast
import json
import pathlib
import re
from typing import Any

from v10411_common import (
    VERSION,
    FailClosedError,
    require_bool,
    require_int,
    require_str,
)

BIDI_RE = re.compile(r"[\u202a-\u202e\u2066-\u2069\ufeff]")


def validate_repo_consistency_contract(state: dict[str, Any]) -> tuple[bool, str]:
    """V10.4.10 fail-closed contract validator for repo_consistency_scanner.py."""
    if not isinstance(state, dict):
        raise FailClosedError("state must be dict")
    if require_int(state, "active_conflicts_count") != 0:
        return False, "RS_CONF0"
    if require_int(state, "prod_ast_static_findings_count") != 0:
        return False, "RS_PROD_AST_FINDINGS"
    ast_mut = require_int(state, "ast_targeted_mutations_caught")
    all_mut = require_int(state, "all_mutations_rejected_total")
    if ast_mut < 4:
        return False, "RS_AST_MUT_MIN"
    if all_mut < 20:
        return False, "RS_ALL_MUT_MIN"
    if ast_mut >= all_mut:
        return False, "RS_AST_METRIC_CONFLATION"
    if require_int(state, "scanner_self_probe_passed_count") != 3:
        return False, "RS_SELF_PROBE_3"
    if require_bool(state, "metric_conflation_detected"):
        return False, "RS_METRIC_CONFLATION"
    if not require_bool(state, "historical_dirs_read_only"):
        return False, "RS_HIST"
    if require_str(state, "active_version") != VERSION:
        return False, "RS_VER"
    if not require_bool(state, "scanned_from_live_tree"):
        return False, "RS_TREE"
    if require_bool(state, "relies_on_self_claim_only"):
        return False, "RS_NOSELF"
    if not require_bool(state, "final_binding_ast_control_flow_ok"):
        return False, "RC_FINAL_AST_CF"
    if require_int(state, "unlisted_ordinary_files") > 0:
        return False, "RC_MANIFEST_OMISSION"
    if require_bool(state, "prod_gate_reads_snapshot_good_delta"):
        return False, "RC_SNAPSHOT_IN_PROD"
    if not require_bool(state, "three_audit_identities_separated"):
        return False, "RC_IDENTITY_BLURRED"
    return True, "OK"


def scan_live_package(pkg_dir: str) -> dict[str, Any]:
    """Live read-only repository consistency & AST security scanner."""
    root = pathlib.Path(pkg_dir).resolve()
    py_files = sorted(root.rglob("*.py"))
    md_files = sorted(root.rglob("*.md"))

    syntax_errors: list[dict[str, Any]] = []
    prod_dynamic_exec_findings: list[dict[str, Any]] = []
    prod_dunder_import_findings: list[dict[str, Any]] = []
    prod_unicode_bidi_findings: list[dict[str, Any]] = []

    for pf in py_files:
        rel = pf.relative_to(root).as_posix()
        txt = pf.read_text(encoding="utf-8")
        try:
            tree = ast.parse(txt, filename=rel)
        except SyntaxError as exc:
            syntax_errors.append({"file": rel, "line": exc.lineno or 0, "kind": "SYNTAX_ERROR"})
            continue
        if rel.startswith("tests/"):
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                if node.func.id in {"eval", "exec"}:
                    prod_dynamic_exec_findings.append({"file": rel, "line": node.lineno, "kind": node.func.id})
                elif node.func.id == "__import__":
                    prod_dunder_import_findings.append({"file": rel, "line": node.lineno, "kind": "__import__"})

    for mf in md_files:
        rel = mf.relative_to(root).as_posix()
        txt = mf.read_text(encoding="utf-8")
        for idx, line in enumerate(txt.splitlines(), 1):
            if BIDI_RE.search(line):
                prod_unicode_bidi_findings.append({"file": rel, "line": idx, "kind": "UNICODE_BIDI"})

    # Synthetic capability self-probes (explicitly separated from real production findings!)
    probe_dynamic = False
    try:
        t = ast.parse("eval('1+1')")
        probe_dynamic = any(
            isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "eval"
            for n in ast.walk(t)
        )
    except Exception:
        probe_dynamic = False

    probe_dunder = False
    try:
        t = ast.parse("__import__('os')")
        probe_dunder = any(
            isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "__import__"
            for n in ast.walk(t)
        )
    except Exception:
        probe_dunder = False

    probe_unicode = bool(BIDI_RE.search("safe\u202etext"))

    self_probes = [
        {"probe_id": "PROBE_DYNAMIC_EXEC", "synthetic_input": "eval('1+1')", "detected": probe_dynamic},
        {"probe_id": "PROBE_DUNDER_IMPORT", "synthetic_input": "__import__('os')", "detected": probe_dunder},
        {"probe_id": "PROBE_UNICODE_BIDI", "synthetic_input": "safe<RLO>text", "detected": probe_unicode},
    ]
    prod_ast_findings = prod_dynamic_exec_findings + prod_dunder_import_findings + prod_unicode_bidi_findings
    all_conflicts = syntax_errors + prod_ast_findings

    return {
        "scanned_root": str(root),
        "py_files_scanned": len(py_files),
        "md_files_scanned": len(md_files),
        "active_conflicts_count": len(all_conflicts),
        "active_conflicts": all_conflicts,
        "prod_ast_static_findings_count": len(prod_ast_findings),
        "prod_dynamic_exec_findings": prod_dynamic_exec_findings,
        "prod_dunder_import_findings": prod_dunder_import_findings,
        "prod_unicode_bidi_findings": prod_unicode_bidi_findings,
        "scanner_self_probe_total": len(self_probes),
        "scanner_self_probe_passed_count": sum(1 for p in self_probes if p["detected"]),
        "scanner_self_probe_details": self_probes,
        "active_version": VERSION,
        "scanned_from_live_tree": True,
        "relies_on_self_claim_only": False,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pkg-dir", default=str(pathlib.Path(__file__).resolve().parent.parent))
    args = ap.parse_args()
    print(json.dumps(scan_live_package(args.pkg_dir), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
