#!/usr/bin/env python3
"""V10.4.10 Independent Reviewer (Zero Primary Evaluator Imports; Shared Dependency Disclosed).

Explicitly declares SHARED_DEPENDENCIES = ["v10410_common"].
Never imports substantive_audit_evaluator, primary_round_tests, wired_production_gate,
production_collectors, or verify_package_manifest (neither statically nor dynamically).
"""
from __future__ import annotations

import argparse
import ast
import json
import pathlib
import re
import sys

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from v10410_common import VERSION, git_blob_sha1, sha256_bytes

SHARED_DEPENDENCIES = ["v10410_common"]


def review_package(pkg_dir: pathlib.Path) -> dict:
    checks = {}
    errors = []

    # 1. Independently verify 25 blank / 0 checked boxes in 13_
    doc13 = pkg_dir / "13_风险登记与作者终裁单.md"
    txt13 = doc13.read_text(encoding="utf-8") if doc13.is_file() else ""
    b13 = len(re.findall(r"^- \[ \]", txt13, flags=re.M))
    c13 = len(re.findall(r"^- \[[xX]\]", txt13, flags=re.M))
    checks["author_25_blank_0_checked"] = (b13 == 25 and c13 == 0)
    if not checks["author_25_blank_0_checked"]:
        errors.append(f"DOC13_BOXES:{b13}/{c13}")

    # 2. Independently verify verify_package_manifest.py has NO optional API Tree skip
    vpm_src = (pkg_dir / "scripts" / "verify_package_manifest.py").read_text(encoding="utf-8")
    checks["no_api_tree_optional_skip"] = ("api_tree_p is None or github_api_tree_verified" not in vpm_src)
    if not checks["no_api_tree_optional_skip"]:
        errors.append("API_TREE_OPTIONAL_SKIP_PRESENT")

    # 3. Independently verify production_collectors.py has NO string-proxy remote_head_binding_enforced
    pc_src = (pkg_dir / "scripts" / "production_collectors.py").read_text(encoding="utf-8")
    checks["no_string_proxy_remote_binding"] = ('"remote_head_binding_enforced": remote_enforced' not in pc_src)
    if not checks["no_string_proxy_remote_binding"]:
        errors.append("STRING_PROXY_REMOTE_BINDING_PRESENT")

    # 4. Independently verify docs/22_ marks cross-version conflicts as AUTHOR_DECISION_REQUIRED
    doc22 = (pkg_dir / "docs" / "22_人物动机、四女主独立事业与关系边界审计.md").read_text(encoding="utf-8")
    checks["heroine_conflicts_marked_author_decision"] = (
        "AUTHOR_DECISION_REQUIRED" in doc22 and "HEROINE-CONFLICT-01" in doc22 and "周小满" in doc22 and "纯战友" in doc22
    )
    if not checks["heroine_conflicts_marked_author_decision"]:
        errors.append("DOC22_CONFLICT_DISCLOSURE_MISSING")

    # 5. Independently verify all Python files parse cleanly via AST and have no BOM/CRLF
    py_ok = True
    for pf in sorted(pkg_dir.rglob("*.py")):
        raw = pf.read_bytes()
        if raw.startswith(b"\xef\xbb\xbf") or b"\r\n" in raw:
            py_ok = False
            errors.append(f"ENCODING_ERR:{pf.name}")
        try:
            ast.parse(raw.decode("utf-8"), filename=str(pf))
        except SyntaxError:
            py_ok = False
            errors.append(f"SYNTAX_ERR:{pf.name}")
    checks["all_python_ast_and_lf_clean"] = py_ok

    # 6. Independently verify manifest SHA-256 & blob SHA-1 parity
    mf_p = pkg_dir / "manifests" / "v10410_file_manifest.json"
    mf_ok = False
    if mf_p.is_file():
        mf = json.loads(mf_p.read_text(encoding="utf-8"))
        mf_ok = True
        for e in mf.get("files", []):
            fp = pkg_dir / e["path"]
            if not fp.is_file():
                mf_ok = False
                errors.append(f"MF_MISSING:{e['path']}")
                break
            b = fp.read_bytes()
            if sha256_bytes(b) != e["sha256"] or git_blob_sha1(b) != e["git_blob_sha1"]:
                mf_ok = False
                errors.append(f"MF_MISMATCH:{e['path']}")
                break
    checks["manifest_hash_parity"] = mf_ok

    return {
        "schema_version": VERSION,
        "shared_dependencies": SHARED_DEPENDENCIES,
        "checks": checks,
        "all_passed": (len(errors) == 0 and all(checks.values())),
        "errors": errors,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pkg-dir", default=str(pathlib.Path(__file__).resolve().parent.parent))
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    res = review_package(pathlib.Path(args.pkg_dir).resolve())
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"[INDEP REVIEW] all_passed={res['all_passed']} errors={res['errors']}")
    return 0 if res["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
