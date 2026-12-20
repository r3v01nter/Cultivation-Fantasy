#!/usr/bin/env python3
"""
V10.3.5 交付包字节数、SHA-256 哈希与作者终裁单空白项双模式校验脚本 (verify_package_manifest.py)
完全可移植，读取 scripts/d07_config.json 作为配置源：
  --generate : 基于包内除 19_ 外的全部 24 份文件生成最新 19_交付清单、SHA256与上传批次说明.md
  --verify   : 逐文件校验 24 份文件的真实字节数与 SHA-256 是否与 19_ 清单完全一致，并校验 17_ 终裁单 25 项空白 / 0 已选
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


def load_config():
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def count_signoff_boxes(signoff_path: Path):
    text = signoff_path.read_text(encoding="utf-8")
    blank = 0
    checked = 0
    for line in text.splitlines():
        if re.match(r"^\s*-\s*\[\s\]\s+", line):
            blank += 1
        elif re.match(r"^\s*-\s*\[[xX]\]\s+", line):
            checked += 1
    return blank, checked


def collect_target_files(manifest_name: str):
    files = []
    for root, _, filenames in os.walk(BASE_DIR):
        for fn in filenames:
            if fn == ".DS_Store" or fn.endswith(".pyc") or "__pycache__" in root:
                continue
            full = Path(root) / fn
            rel = full.relative_to(BASE_DIR).as_posix()
            if rel == manifest_name:
                continue
            files.append((rel, full))
    files.sort(key=lambda x: x[0])
    return files


def generate_manifest(cfg: dict):
    rules = cfg["package_manifest_rules"]
    manifest_name = rules["manifest_file"]
    signoff_name = rules["signoff_file"]
    expected_total = rules["expected_total_files"]
    expected_hashed = rules["expected_hashed_files"]
    expected_blank = rules["expected_blank_checkboxes"]

    files = collect_target_files(manifest_name)
    assert len(files) == expected_hashed, f"预期纳入哈希文件 {expected_hashed} 份，实际发现 {len(files)} 份"

    blank_cnt, checked_cnt = count_signoff_boxes(BASE_DIR / signoff_name)
    assert blank_cnt == expected_blank and checked_cnt == 0, (
        f"作者终裁单校验失败: blank={blank_cnt} (预期{expected_blank}), checked={checked_cnt} (预期0)"
    )

    total_bytes = 0
    rows = []
    for idx, (rel, full) in enumerate(files, start=1):
        sz = full.stat().st_size
        total_bytes += sz
        h = sha256_file(full)
        rows.append(f"| {idx:02d} | `{rel}` | {sz:,} | `{h}` |")

    manifest_content = f"""# 19｜V10.3.5 交付清单、SHA-256 校验与上传批次说明

> **版本编号**：`V10.3.5`（对应 `V10.3.5_暗阀参数根因统一与D07全链回归包/`）
> **生成方式**：由 `scripts/verify_package_manifest.py --generate` 在全部 24 份前置文件完成最终实质定稿与测试后自动生成。
> **包件总规模**：全包共 **{expected_total} 份文件**（20 份 Markdown 文档 + 5 份 `scripts/` 配置与脚本；本清单记录除自身外的 **{expected_hashed} 份文件** 精确字节数与 SHA-256 哈希，合计 **{total_bytes:,} 字节**）。
> **作者终裁保护复核**：`{signoff_name}` 实测包含 **{blank_cnt} 项空白待勾选项 / {checked_cnt} 项已勾选项**（完整保留 V10.3.4 全部 22 项 + 新增 V10.3.5 暗阀三选一裁决 3 项，100% 空白未替作者做决定）。

## 一、24 份文件精确字节数与 SHA-256 清单

| 序号 | 相对路径 | 精确字节数 (Bytes) | SHA-256 哈希值 |
| :--- | :--- | ---: | :--- |
{chr(10).join(rows)}

## 二、本地与远端复核命令（完全可移植）

```bash
cd V10.3.5_暗阀参数根因统一与D07全链回归包
python3 scripts/d07_hydro_thermal_sim.py
python3 scripts/calendar_age_audit.py
python3 scripts/d07_consistency_scanner.py --run-tests
python3 scripts/verify_package_manifest.py --verify
```

## 三、云端交付与 GitHub MCP 推送批次说明

1. **云端硬盘原件备份（非 ZIP）**：全部 25 份原始文件按目录结构（根目录 20 份 `.md` + `scripts/` 5 份配置与脚本）上传至 Google Drive 文件夹 `Cultivation-Fantasy/V10.3.5_暗阀参数根因统一与D07全链回归包/`。
2. **GitHub 云端推送规范**：由操作窗口通过 **GitHub MCP 云端推送**至 `r3v01nter/Cultivation-Fantasy` 的 `main` 分支新建目录 `V10.3.5_暗阀参数根因统一与D07全链回归包/`，**严禁使用远程浏览器**，**严禁覆盖或修改 `V10.3.4_集中修订与终审零缺陷闭环包/` 及任何历史目录**。
3. **建议推送批次（4 批原子提交或按 MCP 上限分批）**：
   - 批次 1：`00_` 至 `06_`（总执行报告、证据谱系、D-07 模型、方案比较、总账、阈值生态、反事实测试）
   - 批次 2：`07_` 至 `12_`（全卷映射、知情矩阵、卷一回归、卷二至五回归、经济水权、地理矿坑）
   - 批次 3：`13_` 至 `19_`（三层表达、全仓冲突清单、扫描器说明、18轮修订日志、终裁单、回归报告、SHA-256 清单）
   - 批次 4：`scripts/` 下全部 5 份文件（`d07_config.json` 与 4 份 `.py` 脚本）
"""
    (BASE_DIR / manifest_name).write_text(manifest_content, encoding="utf-8")
    print(f"[GENERATE PASS] 已生成 {manifest_name}（记录 {len(files)} 份文件，总计 {total_bytes:,} 字节；作者终裁单 {blank_cnt} 空 / {checked_cnt} 已选）。")


def verify_manifest(cfg: dict):
    rules = cfg["package_manifest_rules"]
    manifest_name = rules["manifest_file"]
    signoff_name = rules["signoff_file"]
    expected_total = rules["expected_total_files"]
    expected_hashed = rules["expected_hashed_files"]
    expected_blank = rules["expected_blank_checkboxes"]

    manifest_path = BASE_DIR / manifest_name
    if not manifest_path.exists():
        print(f"[VERIFY FAIL] 缺少清单文件: {manifest_name}")
        sys.exit(1)

    text = manifest_path.read_text(encoding="utf-8")
    pat = re.compile(r"^\|\s*\d+\s*\|\s*`([^`]+)`\s*\|\s*([\d,]+)\s*\|\s*`([0-9a-f]{64})`\s*\|$", re.MULTILINE)
    listed = pat.findall(text)
    if len(listed) != expected_hashed:
        print(f"[VERIFY FAIL] 清单记录文件数={len(listed)}，预期={expected_hashed}")
        sys.exit(1)

    actual_files = collect_target_files(manifest_name)
    if len(actual_files) != expected_hashed:
        print(f"[VERIFY FAIL] 目录实有被哈希文件数={len(actual_files)}，预期={expected_hashed}")
        sys.exit(1)

    actual_map = {rel: full for rel, full in actual_files}
    mismatches = 0
    for rel, sz_str, exp_hash in listed:
        if rel not in actual_map:
            print(f"[VERIFY FAIL] 缺少文件: {rel}")
            mismatches += 1
            continue
        full = actual_map[rel]
        real_sz = full.stat().st_size
        exp_sz = int(sz_str.replace(",", ""))
        real_hash = sha256_file(full)
        if real_sz != exp_sz or real_hash != exp_hash:
            print(f"[VERIFY FAIL] 校验不一致: {rel} (size {real_sz} vs {exp_sz}, hash {real_hash[:12]} vs {exp_hash[:12]})")
            mismatches += 1

    blank_cnt, checked_cnt = count_signoff_boxes(BASE_DIR / signoff_name)
    if blank_cnt != expected_blank or checked_cnt != 0:
        print(f"[VERIFY FAIL] 作者终裁单异常: blank={blank_cnt} (预期{expected_blank}), checked={checked_cnt} (预期0)")
        mismatches += 1

    if mismatches == 0:
        print(
            f"[VERIFY PASS] 全包 {expected_total} 份文件（{expected_hashed} 份哈希逐项比对）100% 字节与 SHA-256 一致；"
            f"{signoff_name} 实测 {blank_cnt} 项空白 / {checked_cnt} 项已选。"
        )
        sys.exit(0)
    else:
        print(f"[VERIFY FAIL] 共有 {mismatches} 项校验失败。")
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(description="V10.3.5 交付包清单生成与校验脚本")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--generate", action="store_true", help="生成 19_ 清单文件")
    group.add_argument("--verify", action="store_true", help="校验全包字节数、SHA-256 与作者终裁单")
    args = parser.parse_args()

    cfg = load_config()
    if args.generate:
        generate_manifest(cfg)
    else:
        verify_manifest(cfg)


if __name__ == "__main__":
    main()
