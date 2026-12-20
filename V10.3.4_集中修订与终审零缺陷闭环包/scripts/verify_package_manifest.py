#!/usr/bin/env python3
"""
V10.3.4 交付包完整性、SHA-256对照校验与空白作者终裁单核验脚本
完全可移植：基于 Path(__file__).resolve().parent.parent 自动定位包根目录，无任何硬编码容器路径。

用法：
  python3 scripts/verify_package_manifest.py           # 默认 --verify：逐项比对 19_ 清单中的预期大小与 SHA-256
  python3 scripts/verify_package_manifest.py --generate # 重新生成 19_ 清单，并立即执行一轮 --verify 自检
"""

import argparse
import hashlib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFEST_NAME = "19_交付清单、批次清单、SHA-256与上传说明.md"
SIGNOFF_NAME = "18_终检、版本说明、风险登记与作者裁决包.md"
EXPECTED_TOTAL_FILES = 23      # 20 份 Markdown + 3 份 Python
EXPECTED_HASHED_FILES = 22     # 排除 19_ 自身
EXPECTED_BLANK_BOXES = 22      # 18_ 第二节中精确的独立 Markdown 空白勾选项数量


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def collect_files(root: Path):
    files = []
    for p in sorted(root.rglob("*")):
        if p.is_dir():
            continue
        rel = p.relative_to(root).as_posix()
        # 卫生拦截：严禁隐藏文件、缓存或压缩包
        parts = rel.split("/")
        assert not any(part.startswith(".") for part in parts), f"发现隐藏文件: {rel}"
        assert "__pycache__" not in parts, f"发现缓存目录: {rel}"
        assert not rel.endswith(".zip"), f"禁止包含压缩包: {rel}"
        size = p.stat().st_size
        assert size > 0, f"发现空文件: {rel}"
        files.append((rel, p, size))
    return files


def audit_signoff_boxes(root: Path):
    signoff_path = root / SIGNOFF_NAME
    assert signoff_path.exists(), f"缺少终裁单文件: {SIGNOFF_NAME}"
    text = signoff_path.read_text(encoding="utf-8")

    # 仅解析第二节《作者终裁签署单》内的真正 Markdown 列表勾选项 (^- [ ] / ^- [x])
    # 明确排除说明引文块 (> ...) 中的示例符号
    m = re.search(r"^## 二、.*", text, flags=re.MULTILINE)
    assert m is not None, "未找到 18_ 第二节作者终裁签署单标题"
    section_text = text[m.start():]

    blank_count = 0
    checked_count = 0
    for line in section_text.splitlines():
        if line.lstrip().startswith(">"):
            continue
        m_box = re.match(r"^\s*-\s*\[([ xX])\]\s+", line)
        if m_box:
            if m_box.group(1) == " ":
                blank_count += 1
            else:
                checked_count += 1

    assert checked_count == 0, f"红线违规：检测到 {checked_count} 个已勾选的作者终裁项！"
    assert blank_count == EXPECTED_BLANK_BOXES, (
        f"终裁单空白勾选项数量不符：实测 {blank_count} != 预期 {EXPECTED_BLANK_BOXES}"
    )
    return blank_count, checked_count


def generate_manifest(root: Path):
    blank_count, checked_count = audit_signoff_boxes(root)
    files = collect_files(root)
    hashed = [(rel, p, size, sha256_file(p)) for rel, p, size in files if rel != MANIFEST_NAME]
    assert len(hashed) == EXPECTED_HASHED_FILES, (
        f"待哈希文件数不符：实测 {len(hashed)} != 预期 {EXPECTED_HASHED_FILES}"
    )

    lines = [
        "# 19｜V10.3.4 交付清单、批次清单、SHA-256 核验与上传说明",
        "",
        "> **文档状态**：由便携版 `scripts/verify_package_manifest.py --generate` 在全部实质修订完成后自动生成，并经 `--verify` 逐项复核通过。",
        "> **可移植性声明**：本脚本使用相对路径自动定位包根目录，不含任何容器绝对路径，可在作者或审计方本地直接运行复验。",
        "",
        "## 一、四方一致核心统计核验",
        "",
        f"- **全包文件总数**：`{EXPECTED_TOTAL_FILES}` 份（`20` 份主题 Markdown + `3` 份可运行 Python 核验脚本；含本清单 `19_`）",
        f"- **清单哈希覆盖数**：`{len(hashed)}` 份（排除 `19_` 自身避免自引用循环）",
        "- **卫生审计结果**：`0` 空文件、`0` 隐藏文件、`0` `__pycache__`、`0` `.zip` 压缩包",
        f"- **作者终裁单核验（`18_` 第二节）**：精确解析 Markdown 列表勾选项，共 **`{blank_count}` 项空白（`[ ]`）**、**`{checked_count}` 项已选（`[x]`）**（已严格排除说明文字示例符号）",
        "",
        "## 二、全量文件字节大小与 SHA-256 摘要表（逐项可验证）",
        "",
        "| 序号 | 相对路径 | 建议批次 | 字节大小 (Bytes) | SHA-256 摘要 |",
        "| :--- | :--- | :--- | ---: | :--- |",
    ]

    for idx, (rel, _, size, digest) in enumerate(hashed, 1):
        if rel.startswith("scripts/"):
            batch = "Batch 03 (Scripts)"
        elif rel[:2].isdigit() and int(rel[:2]) <= 9:
            batch = "Batch 01 (00-09)"
        else:
            batch = "Batch 02 (10-18)"
        lines.append(f"| {idx:02d} | `{rel}` | {batch} | {size:,} | `{digest}` |")

    lines.extend([
        "",
        "## 三、第三方独立复验命令（支持本地任意目录运行）",
        "",
        "```bash",
        "python3 scripts/d07_hydro_thermal_sim.py",
        "python3 scripts/calendar_age_audit.py",
        "python3 scripts/verify_package_manifest.py --verify",
        "```",
        "",
        "## 四、云端归档与仓库同步规范",
        "",
        "- 仅上传原始 `.md` 与 `.py` 文件，严禁打包 `.zip`；",
        "- 严禁覆盖或删除历史 `V8.3.0`、`V10.3.1`、`V10.3.2`、`V10.3.3` 及 `GPT作者思想与总纲审查/`、`任务中心/` 目录；",
        "- 同步至 GitHub `main` 后，建议拉取远端原始文件再次运行 `--verify` 确认字节与 SHA-256 100% 一致。",
        "",
    ])

    manifest_path = root / MANIFEST_NAME
    manifest_path.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    print(f"[GENERATE] 已写入 {MANIFEST_NAME} ({manifest_path.stat().st_size:,} Bytes, 覆盖 {len(hashed)} 份文件)")


def verify_manifest(root: Path):
    blank_count, checked_count = audit_signoff_boxes(root)
    files = collect_files(root)
    assert len(files) == EXPECTED_TOTAL_FILES, (
        f"全包文件总数不符：实测 {len(files)} != 预期 {EXPECTED_TOTAL_FILES}"
    )

    manifest_path = root / MANIFEST_NAME
    assert manifest_path.exists(), f"缺少清单文件: {MANIFEST_NAME}"
    manifest_text = manifest_path.read_text(encoding="utf-8")

    row_pat = re.compile(
        r"^\|\s*(\d+)\s*\|\s*`([^`]+)`\s*\|\s*[^|]+\|\s*([\d,]+)\s*\|\s*`([0-9a-f]{64})`\s*\|$"
    )
    recorded = {}
    for line in manifest_text.splitlines():
        m = row_pat.match(line.strip())
        if m:
            rel = m.group(2)
            size = int(m.group(3).replace(",", ""))
            digest = m.group(4)
            recorded[rel] = (size, digest)

    assert len(recorded) == EXPECTED_HASHED_FILES, (
        f"清单解析条目数不符：解析 {len(recorded)} != 预期 {EXPECTED_HASHED_FILES}"
    )

    actual_map = {rel: (p, size) for rel, p, size in files if rel != MANIFEST_NAME}
    assert set(recorded.keys()) == set(actual_map.keys()), (
        f"文件集合不一致: 缺少={set(recorded) - set(actual_map)}, 多余={set(actual_map) - set(recorded)}"
    )

    for rel, (exp_size, exp_hash) in sorted(recorded.items()):
        p, act_size = actual_map[rel]
        act_hash = sha256_file(p)
        assert act_size == exp_size, f"字节大小不匹配 [{rel}]: 实际 {act_size} != 清单 {exp_size}"
        assert act_hash == exp_hash, f"SHA-256不匹配 [{rel}]: 实际 {act_hash} != 清单 {exp_hash}"

    print(
        f"[VERIFY PASS] 全包 {len(files)} 份文件（{len(recorded)} 份哈希逐项比对）100% 字节与 SHA-256 一致；"
        f"18_ 作者终裁单 {blank_count} 项空白 / {checked_count} 项已选。"
    )


def main():
    parser = argparse.ArgumentParser(description="V10.3.4 交付包清单生成与 SHA-256 对照校验器")
    parser.add_argument("--generate", action="store_true", help="重新生成 19_ 清单并立即复验")
    parser.add_argument("--verify", action="store_true", help="仅验证现有 19_ 清单与磁盘文件一致性（默认）")
    parser.add_argument("--root", type=str, default=None, help="可选指定包根目录（默认相对脚本上层目录）")
    args = parser.parse_args()

    target_root = Path(args.root).resolve() if args.root else ROOT
    if args.generate:
        generate_manifest(target_root)
        verify_manifest(target_root)
    else:
        verify_manifest(target_root)


if __name__ == "__main__":
    main()
