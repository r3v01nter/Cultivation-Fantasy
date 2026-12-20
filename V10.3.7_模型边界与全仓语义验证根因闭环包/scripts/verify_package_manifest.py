#!/usr/bin/env python3
"""
V10.3.7 全包完整性、SHA-256、终裁单空白与 54 轮实质修订证据校验脚本 (verify_package_manifest.py)
"""

import hashlib
import json
import re
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
CFG_PATH = BASE_DIR / "scripts" / "d07_config.json"


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    cfg = json.loads(CFG_PATH.read_text(encoding="utf-8"))
    rules = cfg["package_manifest_rules"]
    manifest_path = BASE_DIR / rules["manifest_file"]
    signoff_path = BASE_DIR / rules["signoff_file"]

    # 1. 核验全包文件数与 SHA-256 逐项一致
    all_files = sorted([
        p.relative_to(BASE_DIR).as_posix()
        for p in BASE_DIR.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts
    ])
    assert len(all_files) == rules["expected_total_files"], f"文件总数不符: 实测 {len(all_files)} vs 配置 {rules['expected_total_files']}"

    m_text = manifest_path.read_text(encoding="utf-8")
    # 解析 30_ 中的 | `filepath` | bytes | `64位sha256` |
    entries = {}
    for line in m_text.splitlines():
        m = re.match(r"^\|\s*`([^`]+)`\s*\|\s*(\d+)\s*\|\s*`([0-9a-f]{64})`\s*\|", line)
        if m:
            entries[m.group(1)] = (int(m.group(2)), m.group(3))

    assert len(entries) == rules["expected_hashed_files"], f"清单哈希条数不符: {len(entries)} vs {rules['expected_hashed_files']}"
    for rel in all_files:
        if rel == rules["manifest_file"]:
            continue
        assert rel in entries, f"清单缺失文件: {rel}"
        exp_size, exp_sha = entries[rel]
        fp = BASE_DIR / rel
        act_size = fp.stat().st_size
        act_sha = sha256_file(fp)
        assert act_size == exp_size, f"字节数不符 {rel}: {act_size} vs {exp_size}"
        assert act_sha == exp_sha, f"SHA-256 不符 {rel}: {act_sha} vs {exp_sha}"

    # 2. 核验 29_ 作者终裁单严格 25 项空白 / 0 项勾选
    s_text = signoff_path.read_text(encoding="utf-8")
    blank = len(re.findall(r"^- \[ \]", s_text, flags=re.MULTILINE))
    checked = len(re.findall(r"^- \[[xX]\]", s_text, flags=re.MULTILINE))
    assert blank == rules["expected_blank_checkboxes"] and checked == 0, f"终裁单异常: blank={blank}, checked={checked}"

    # 3. 核验 diffs/round_snapshots_index.json 严格 54 轮实质修订 + 完整 64 位前后 SHA-256
    idx_data = json.loads((BASE_DIR / "diffs" / "round_snapshots_index.json").read_text(encoding="utf-8"))
    rounds = idx_data["rounds"]
    assert len(rounds) == 54, f"实质修订轮数不为 54: {len(rounds)}"
    for i, r in enumerate(rounds, start=1):
        assert r["round_id"] == f"R{i:02d}" and r["substantive"] is True
        assert len(r["files"]) >= 1
        for fobj in r["files"]:
            assert re.fullmatch(r"[0-9a-f]{64}", fobj["before_sha256"]), f"{r['round_id']} before_sha256 非完整64位"
            assert re.fullmatch(r"[0-9a-f]{64}", fobj["after_sha256"]), f"{r['round_id']} after_sha256 非完整64位"
            assert fobj["before_sha256"] != fobj["after_sha256"]

    print(
        f"[VERIFY PASS] 全包 {len(all_files)} 份文件（{len(entries)} 份完整 64 位 SHA-256 逐项比对）100% 一致；"
        f"29_ 实测 {blank} 项空白 / {checked} 项已选；diffs/ 实测 54/54 轮有效实质修订（完整 64 位前后哈希）。"
    )


if __name__ == "__main__":
    main()
