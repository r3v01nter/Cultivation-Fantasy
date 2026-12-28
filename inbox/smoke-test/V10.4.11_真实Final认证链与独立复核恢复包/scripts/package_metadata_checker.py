#!/usr/bin/env python3
"""V10.4.11 Package Metadata & Format Checker (V410-03).
Explicitly scoped ONLY to file count, max file size, report presence, and 25 blank author checkboxes.
NEVER claims substantive defect closure.
"""
import argparse
import json
import pathlib
import re
import sys

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from v10411_common import MAX_FILE_BYTES, MAX_FILES_LIMIT, VERSION, list_package_files

REQUIRED_ROOT_REPORTS = [
    "00_执行摘要与真实签收状态.md",
    "01_V410缺陷关闭台账.md",
    "02_私有仓库认证与新克隆证明设计.md",
    "03_Commit与GitHub Tree绑定报告.md",
    "04_真实Final原始证据索引.md",
    "05_324轮历史独立复核恢复报告.md",
    "06_变异测试真实执行等级与M18修复报告.md",
    "07_动态导入别名边界报告.md",
    "08_人物语义审阅证据与作者待裁决事项.md",
    "09_历史冻结与最终风险清单.md",
    "13_风险登记与作者终裁单.md",
]


def check_package_metadata(pkg_dir: pathlib.Path) -> dict:
    files = list_package_files(pkg_dir)
    oversized = []
    for f in files:
        sz = f.stat().st_size
        if sz > MAX_FILE_BYTES:
            oversized.append({"path": f.relative_to(pkg_dir).as_posix(), "size": sz})
    missing_reports = [r for r in REQUIRED_ROOT_REPORTS if not (pkg_dir / r).is_file()]
    r13 = pkg_dir / "13_风险登记与作者终裁单.md"
    unchecked = 0
    checked = 0
    if r13.is_file():
        txt = r13.read_text(encoding="utf-8")
        unchecked = len(re.findall(r"^- \[ \]", txt, flags=re.MULTILINE))
        checked = len(re.findall(r"^- \[[xX]\]", txt, flags=re.MULTILINE))
    passed = (
        len(files) <= MAX_FILES_LIMIT
        and len(oversized) == 0
        and len(missing_reports) == 0
        and unchecked == 25
        and checked == 0
    )
    return {
        "schema_version": VERSION,
        "checker_scope": "PACKAGE_METADATA_ONLY_NOT_SUBSTANTIVE_EVALUATION",
        "total_files": len(files),
        "max_files_limit": MAX_FILES_LIMIT,
        "oversized_files": oversized,
        "missing_root_reports": missing_reports,
        "author_checkboxes_unchecked": unchecked,
        "author_checkboxes_checked": checked,
        "passed": passed,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pkg-dir", default=str(SCRIPT_DIR.parent))
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    res = check_package_metadata(pathlib.Path(args.pkg_dir).resolve())
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"Package Metadata Checker: files={res['total_files']}/{res['max_files_limit']} PASS={res['passed']}")
    return 0 if res["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
