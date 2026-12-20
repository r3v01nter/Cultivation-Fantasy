#!/usr/bin/env python3
"""
V10.3.6 全包字节数、SHA-256 哈希与作者终裁单校验脚本 (verify_package_manifest.py)
--generate : 生成 30_最终验收、SHA256清单与上传批次说明.md
--verify   : 校验全部文件精确字节数、SHA-256、无重复/漏列路径，并验证 29_ 终裁单 25 项空白 / 0 已选
"""

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
CONFIG_PATH = Path(__file__).resolve().parent / "d07_config.json"


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def count_signoff(p: Path):
    txt = p.read_text(encoding="utf-8")
    b = sum(1 for ln in txt.splitlines() if re.match(r"^\s*-\s*\[\s\]\s+", ln))
    c = sum(1 for ln in txt.splitlines() if re.match(r"^\s*-\s*\[[xX]\]\s+", ln))
    return b, c


def collect_files(manifest_name: str):
    out = []
    for root, _, fns in os.walk(BASE_DIR):
        if "__pycache__" in root:
            continue
        for fn in fns:
            if fn.startswith(".") or fn.endswith(".pyc"):
                continue
            full = Path(root) / fn
            rel = full.relative_to(BASE_DIR).as_posix()
            if rel == manifest_name:
                continue
            out.append((rel, full))
    out.sort(key=lambda x: x[0])
    return out


def generate_manifest(cfg: dict):
    rules = cfg["package_manifest_rules"]
    manifest_name = rules["manifest_file"]
    signoff_name = rules["signoff_file"]
    expected_total = rules["expected_total_files"]
    expected_hashed = rules["expected_hashed_files"]
    expected_blank = rules["expected_blank_checkboxes"]

    files = collect_files(manifest_name)
    assert len(files) == expected_hashed, f"被哈希文件数={len(files)}, 预期={expected_hashed}"
    blank, checked = count_signoff(BASE_DIR / signoff_name)
    assert blank == expected_blank and checked == 0, f"终裁单异常: blank={blank}, checked={checked}"

    total_bytes = 0
    rows = []
    for i, (rel, full) in enumerate(files, 1):
        sz = full.stat().st_size
        total_bytes += sz
        rows.append(f"| {i:02d} | `{rel}` | {sz:,} | `{sha256_file(full)}` |")

    content = f"""# 30｜V10.3.6 最终验收、SHA-256 清单与上传批次说明

> **版本编号**：`V10.3.6`（交付目录：`V10.3.6_全卷设定基线重建与叙事因果压力测试包/`）
> **包件总规模**：全包共 **{expected_total} 份文件**（31 份 Markdown 文档 `00_`—`30_` + `scripts/` 下 11 份配置/脚本/结果 + `diffs/` 下 2 份 54 轮真实 Diff 索引与全文；本清单记录除自身外的 **{expected_hashed} 份文件** 精确字节数与 SHA-256，合计 **{total_bytes:,} 字节**）。
> **作者终裁单复核**：`{signoff_name}` 实测 **`{blank}` 项空白 / `{checked}` 项已选**（完整保留 V10.3.4 22 项 + V10.3.5/V10.3.6 暗阀三选一 3 项，100% 空白）。

## 一、{expected_hashed} 份文件精确字节数与 SHA-256 校验表

| 序号 | 相对路径 | 精确字节数 (Bytes) | SHA-256 哈希值 |
| ---: | :--- | ---: | :--- |
{chr(10).join(rows)}

## 二、全量独立复核命令（完全可移植）

```bash
cd V10.3.6_全卷设定基线重建与叙事因果压力测试包
python3 scripts/d07_primary_sim.py
python3 scripts/d07_independent_verifier.py
python3 scripts/cf_batch_runner.py
python3 scripts/calendar_age_audit.py
python3 scripts/repo_consistency_scanner.py --run-all
python3 scripts/verify_package_manifest.py --verify
```

## 三、云端硬盘原件交付与 GitHub MCP 推送批次说明

1. **云端原件备份（非 ZIP）**：全部 {expected_total} 份文件按 `根目录(31份.md)` + `scripts/(11份)` + `diffs/(2份)` 上传至 Google Drive `Cultivation-Fantasy/V10.3.6_全卷设定基线重建与叙事因果压力测试包/`。
2. **GitHub MCP 纯云端推送**：严禁使用远程浏览器，严禁触碰本地电脑文件，严禁修改或覆盖 `V10.3.5` 及任何历史版本目录。建议分 5 批提交：
   - 批次 1：`00_`—`09_`（10 份）
   - 批次 2：`10_`—`19_`（10 份）
   - 批次 3：`20_`—`30_`（11 份）
   - 批次 4：`scripts/`（11 份）
   - 批次 5：`diffs/`（2 份）
"""
    (BASE_DIR / manifest_name).write_text(content, encoding="utf-8")
    print(f"[GENERATE PASS] 已生成 {manifest_name}（记录 {len(files)} 份文件，总计 {total_bytes:,} 字节；终裁单 {blank} 空 / {checked} 已选）。")


def verify_manifest(cfg: dict):
    rules = cfg["package_manifest_rules"]
    manifest_name = rules["manifest_file"]
    signoff_name = rules["signoff_file"]
    expected_total = rules["expected_total_files"]
    expected_hashed = rules["expected_hashed_files"]
    expected_blank = rules["expected_blank_checkboxes"]

    mp = BASE_DIR / manifest_name
    if not mp.exists():
        print(f"[VERIFY FAIL] 缺少 {manifest_name}")
        sys.exit(1)
    txt = mp.read_text(encoding="utf-8")
    listed = re.findall(r"^\|\s*\d+\s*\|\s*`([^`]+)`\s*\|\s*([\d,]+)\s*\|\s*`([0-9a-f]{64})`\s*\|$", txt, re.MULTILINE)
    paths = [x[0] for x in listed]
    if len(paths) != len(set(paths)):
        print("[VERIFY FAIL] 清单存在重复路径")
        sys.exit(1)
    if len(listed) != expected_hashed:
        print(f"[VERIFY FAIL] 清单记录={len(listed)}, 预期={expected_hashed}")
        sys.exit(1)
    actual = dict(collect_files(manifest_name))
    if len(actual) != expected_hashed:
        print(f"[VERIFY FAIL] 目录实有={len(actual)}, 预期={expected_hashed}")
        sys.exit(1)

    mismatches = 0
    for rel, sz_s, h_exp in listed:
        if rel not in actual:
            print(f"[VERIFY FAIL] 缺失文件: {rel}")
            mismatches += 1
            continue
        sz_real = actual[rel].stat().st_size
        h_real = sha256_file(actual[rel])
        if sz_real != int(sz_s.replace(",", "")) or h_real != h_exp:
            print(f"[VERIFY FAIL] 不一致: {rel}")
            mismatches += 1

    blank, checked = count_signoff(BASE_DIR / signoff_name)
    if blank != expected_blank or checked != 0:
        print(f"[VERIFY FAIL] 终裁单异常: blank={blank}, checked={checked}")
        mismatches += 1

    if mismatches == 0:
        print(f"[VERIFY PASS] 全包 {expected_total} 份文件（{expected_hashed} 份哈希逐项比对）100% 字节与 SHA-256 一致；{signoff_name} 实测 {blank} 项空白 / {checked} 项已选。")
        sys.exit(0)
    sys.exit(1)


def main():
    parser = argparse.ArgumentParser()
    g = parser.add_mutually_exclusive_group(required=True)
    g.add_argument("--generate", action="store_true")
    g.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    if args.generate:
        generate_manifest(cfg)
    else:
        verify_manifest(cfg)


if __name__ == "__main__":
    main()
