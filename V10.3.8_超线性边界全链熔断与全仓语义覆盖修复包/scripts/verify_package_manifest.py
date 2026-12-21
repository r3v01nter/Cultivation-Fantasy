#!/usr/bin/env python3
"""
V10.3.8 交付包完整清单、作者终裁空白与 54 轮加密 Diff/哈希链验收器 (verify_package_manifest.py)
根因修复 (F-21-03 / R52):
1. 逐字节核验全包 46 份文件（45 份完整 64 位 SHA-256 与 30_ 清单 100% 一致）。
2. 强制核验 29_ 作者终裁单严格保持 25 项空白 (`- [ ]`) / 0 项已选 (`- [x]`)。
3. 真正的 54 轮修订证据链验证（不再只看 substantive=true）：
   - 校验 R01—R54 连续编号、40位 Git Commit SHA、父子 Commit 链连续性、64位 diff_sha256；
   - 禁止任何维护/扫描/测试报告/日志/清单文件 (26_/27_/28_/30_/diffs/*) 计入 54 轮；
   - 从磁盘最终文件出发，沿 R54 -> R01 反向解析并内存重放 diffs/rounds_01_to_54_unified.diff 的每一个 hunk，
     逐轮重新计算 before_sha256 与 after_sha256 并验证同一文件跨轮哈希链 100% 闭合！
"""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
PKG_DIR = SCRIPT_DIR.parent

FORBIDDEN_SUBSTANTIVE_FILES = {
    "26_递归全仓扫描结果与冲突处置清单.md",
    "27_54轮实质修订日志与逐轮Diff索引.md",
    "28_自动化测试、故障注入与独立复核报告.md",
    "30_最终验收、SHA256清单与上传批次说明.md",
    "diffs/round_snapshots_index.json",
    "diffs/rounds_01_to_54_unified.diff",
}


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def parse_round_diff_blocks(unified_diff_text: str) -> dict[str, str]:
    """按 `# === ROUND Rxx | commit=... ===` 切分每轮原始 git diff 块。"""
    blocks = {}
    cur_id = None
    buf = []
    header_re = re.compile(r"^# === ROUND (R\d{2}) \| commit=([0-9a-f]{40}) ===$")
    for line in unified_diff_text.splitlines(keepends=True):
        m = header_re.match(line.rstrip("\r\n"))
        if m:
            if cur_id is not None:
                blocks[cur_id] = "".join(buf)
            cur_id = m.group(1)
            buf = []
        else:
            if cur_id is not None:
                buf.append(line)
    if cur_id is not None:
        blocks[cur_id] = "".join(buf)
    return blocks


def split_git_diff_by_file(round_diff: str) -> dict[str, list[str]]:
    """将单轮 git diff 按文件切分，返回 {rel_path: diff_lines}。"""
    files = {}
    cur_path = None
    cur_lines = []
    for line in round_diff.splitlines(keepends=True):
        if line.startswith("diff --git "):
            if cur_path is not None:
                files[cur_path] = cur_lines
            # 格式: diff --git a/<path> b/<path>
            m = re.match(r"^diff --git a/(.+?) b/(.+?)\r?\n?$", line)
            if not m:
                raise AssertionError(f"无法解析 diff --git 头: {line}")
            cur_path = m.group(2)
            cur_lines = [line]
        else:
            if cur_path is not None:
                cur_lines.append(line)
    if cur_path is not None:
        files[cur_path] = cur_lines
    return files


def reverse_apply_unified_diff(after_bytes: bytes, file_diff_lines: list[str]) -> bytes:
    """
    将标准 git unified diff 反向应用到 after_bytes，精确重建 before_bytes。
    支持多 hunk 与文末无换行符标记 (`\\ No newline at end of file`)。
    """
    after_lines = after_bytes.decode("utf-8").splitlines(keepends=True)
    hunk_re = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")

    # 解析所有 hunk
    hunks = []
    i = 0
    while i < len(file_diff_lines):
        m = hunk_re.match(file_diff_lines[i])
        if m:
            old_start = int(m.group(1))
            old_cnt = int(m.group(2)) if m.group(2) is not None else 1
            new_start = int(m.group(3))
            new_cnt = int(m.group(4)) if m.group(4) is not None else 1
            i += 1
            body = []
            while i < len(file_diff_lines) and not hunk_re.match(file_diff_lines[i]) and not file_diff_lines[i].startswith("diff --git "):
                body.append(file_diff_lines[i])
                i += 1
            hunks.append((old_start, old_cnt, new_start, new_cnt, body))
        else:
            i += 1

    if not hunks:
        raise AssertionError("Unified Diff 不包含任何实质 hunk")

    out = []
    cur_new_idx = 0  # 0-based index into after_lines

    for old_start, old_cnt, new_start, new_cnt, body in hunks:
        target_new_idx = (new_start - 1) if new_cnt > 0 else new_start
        if target_new_idx < cur_new_idx:
            raise AssertionError(f"Hunk 位置重叠: target={target_new_idx} < cur={cur_new_idx}")
        # 复制 hunk 之前未变行
        out.extend(after_lines[cur_new_idx:target_new_idx])
        cur_new_idx = target_new_idx

        k = 0
        while k < len(body):
            ln = body[k]
            if ln.startswith("\\ No newline at end of file"):
                k += 1
                continue
            tag = ln[0]
            content = ln[1:]
            next_no_nl = (k + 1 < len(body) and body[k + 1].startswith("\\ No newline at end of file"))
            if next_no_nl:
                content = content.rstrip("\r\n")

            if tag == " ":
                actual = after_lines[cur_new_idx]
                if actual != content:
                    raise AssertionError(f"上下文行不匹配:\n  expected={content!r}\n  actual  ={actual!r}")
                out.append(actual)
                cur_new_idx += 1
            elif tag == "+":
                actual = after_lines[cur_new_idx]
                if actual != content:
                    raise AssertionError(f"新增行反向匹配失败:\n  expected={content!r}\n  actual  ={actual!r}")
                # 反向重放时移除新增行
                cur_new_idx += 1
            elif tag == "-":
                # 反向重放时恢复删除行
                out.append(content)
            else:
                raise AssertionError(f"未知 Diff 行前缀: {ln!r}")
            k += 1

    out.extend(after_lines[cur_new_idx:])
    return "".join(out).encode("utf-8")


def verify_54_rounds_cryptographically(pkg_dir: Path) -> dict:
    idx_path = pkg_dir / "diffs/round_snapshots_index.json"
    diff_path = pkg_dir / "diffs/rounds_01_to_54_unified.diff"
    idx_data = json.loads(idx_path.read_text(encoding="utf-8"))
    rounds = idx_data["rounds"]
    assert len(rounds) == 54, f"预期 54 轮实质修订，实测 {len(rounds)}"

    diff_blocks = parse_round_diff_blocks(diff_path.read_text(encoding="utf-8"))
    assert len(diff_blocks) == 54, f"Diff 档案轮数不符: {len(diff_blocks)}"

    # 1. 验证编号连续、Git Commit 链连续、禁止维护文件计入实质修订
    prev_commit = idx_data["baseline_commit"]
    assert re.fullmatch(r"[0-9a-f]{40}", prev_commit), "baseline_commit 非 40 位 SHA"
    for i, r in enumerate(rounds, start=1):
        expected_id = f"R{i:02d}"
        assert r["round_id"] == expected_id, f"轮次编号错位: {r['round_id']} != {expected_id}"
        assert r["substantive"] is True and r["counted_in_54"] is True
        assert re.fullmatch(r"[0-9a-f]{40}", r["git_commit_sha"]), f"{expected_id} commit SHA 格式错误"
        assert r["parent_commit_sha"] == prev_commit, f"{expected_id} Git 父子链断裂"
        prev_commit = r["git_commit_sha"]
        assert len(r.get("not_maintenance_reason", "").strip()) >= 8, f"{expected_id} 缺少非维护理由"
        assert len(r["files"]) >= 1
        for fentry in r["files"]:
            assert fentry["path"] not in FORBIDDEN_SUBSTANTIVE_FILES, f"{expected_id} 违规将维护/报告文件计入实质修订: {fentry['path']}"

        # 校验每轮 diff 块完整 64 位 SHA-256
        blk = diff_blocks[expected_id]
        assert sha256_bytes(blk.encode("utf-8")) == r["diff_sha256"], f"{expected_id} Diff 哈希不匹配"

    # 2. 从磁盘最终文件出发，沿 R54 -> R01 反向重放全部 Unified Diff 并核验完整 64 位哈希链
    mem_files: dict[str, bytes] = {}
    replayed_file_steps = 0

    for r in reversed(rounds):
        rid = r["round_id"]
        per_file_diffs = split_git_diff_by_file(diff_blocks[rid])
        for fentry in r["files"]:
            rel = fentry["path"]
            assert rel in per_file_diffs, f"{rid} Diff 中缺少文件 {rel}"
            assert re.fullmatch(r"[0-9a-f]{64}", fentry["before_sha256"])
            assert re.fullmatch(r"[0-9a-f]{64}", fentry["after_sha256"])
            assert fentry["before_sha256"] != fentry["after_sha256"]

            if rel not in mem_files:
                disk_path = pkg_dir / rel
                assert disk_path.exists(), f"最终包中缺失修订目标文件: {rel}"
                mem_files[rel] = disk_path.read_bytes()

            cur_sha = sha256_bytes(mem_files[rel])
            assert cur_sha == fentry["after_sha256"], (
                f"{rid} 文件 {rel} 哈希链断裂: 当前={cur_sha} != 索引after={fentry['after_sha256']}"
            )

            before_bytes = reverse_apply_unified_diff(mem_files[rel], per_file_diffs[rel])
            reconstructed_before_sha = sha256_bytes(before_bytes)
            assert reconstructed_before_sha == fentry["before_sha256"], (
                f"{rid} 文件 {rel} Diff 反向重放哈希不匹配: 重建={reconstructed_before_sha} != 索引before={fentry['before_sha256']}"
            )
            mem_files[rel] = before_bytes
            replayed_file_steps += 1

    return {"rounds": len(rounds), "replayed_file_steps": replayed_file_steps, "unique_files_replayed": len(mem_files)}


def verify_manifest(pkg_dir: Path) -> None:
    cfg = json.loads((pkg_dir / "scripts/d07_config.json").read_text(encoding="utf-8"))
    rules = cfg["package_manifest_rules"]
    manifest_path = pkg_dir / rules["manifest_file"]
    signoff_path = pkg_dir / rules["signoff_file"]

    # 1. 盘点实际文件（排除 __pycache__）
    actual_files = sorted(
        p.relative_to(pkg_dir).as_posix()
        for p in pkg_dir.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts
    )
    assert len(actual_files) == rules["expected_total_files"], (
        f"文件总数不符: 实测={len(actual_files)} vs 预期={rules['expected_total_files']}"
    )

    # 2. 解析 30_ 中的 45 份完整 64 位 SHA-256 并逐项核验
    m_txt = manifest_path.read_text(encoding="utf-8")
    row_re = re.compile(r"^\|\s*`([^`]+)`\s*\|\s*(\d+)\s*\|\s*`([0-9a-f]{64})`\s*\|", re.MULTILINE)
    listed = {m.group(1): (int(m.group(2)), m.group(3)) for m in row_re.finditer(m_txt)}
    assert len(listed) == rules["expected_hashed_files"], (
        f"清单哈希行数不符: 实测={len(listed)} vs 预期={rules['expected_hashed_files']}"
    )
    for rel, (exp_size, exp_sha) in listed.items():
        p = pkg_dir / rel
        assert p.exists(), f"清单文件缺失: {rel}"
        raw = p.read_bytes()
        assert len(raw) == exp_size, f"{rel} 字节数不符: {len(raw)} vs {exp_size}"
        act_sha = sha256_bytes(raw)
        assert act_sha == exp_sha, f"{rel} SHA-256 不符: {act_sha} vs {exp_sha}"

    # 3. 核验 29_ 作者终裁单 25 项空白 / 0 项已选
    s_txt = signoff_path.read_text(encoding="utf-8")
    blank = len(re.findall(r"- \[ \]", s_txt))
    checked = len(re.findall(r"- \[[xX]\]", s_txt))
    assert blank == rules["expected_blank_checkboxes"] and checked == 0, (
        f"作者终裁单勾选异常: blank={blank}, checked={checked}"
    )

    # 4. 54 轮加密反向 Diff 重放与哈希链校验
    rep = verify_54_rounds_cryptographically(pkg_dir)
    print(
        f"[VERIFY PASS] 全包 {len(actual_files)} 份文件（{len(listed)} 份完整 64 位 SHA-256 逐项比对）100% 一致；"
        f"29_ 实测 {blank} 项空白 / {checked} 项已选；"
        f"diffs/ 54/54 轮加密反向重放与哈希链 100% 闭合（{rep['replayed_file_steps']} 次文件步 / {rep['unique_files_replayed']} 份唯一文件，0 维护报告混入）。"
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    verify_manifest(PKG_DIR)


if __name__ == "__main__":
    main()
