#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""V8.2.0 三层终检核验脚本（纯相对路径，可在仓库交付目录下独立重放）"""
import os, re, sys, hashlib
sys.dont_write_bytecode = True

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DELIVERY_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))

def net_hanzi(text):
    body = "\n".join(
        ln for ln in text.splitlines()
        if not (ln.startswith("# ") or ln.startswith("> ") or ln.startswith("---"))
    )
    return len(re.findall(r"[\u4e00-\u9fff]", body))

def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()

def main():
    all_files = []
    batch_counts = {}
    chapters = {}
    bad_files = []
    empty_files = []

    for entry in sorted(os.listdir(DELIVERY_ROOT)):
        full = os.path.join(DELIVERY_ROOT, entry)
        if os.path.isdir(full):
            cnt = 0
            for root, dirs, files in os.walk(full):
                if "__pycache__" in dirs:
                    bad_files.append(os.path.join(root, "__pycache__"))
                for fn in sorted(files):
                    fp = os.path.join(root, fn)
                    rel = os.path.relpath(fp, DELIVERY_ROOT).replace("\\", "/")
                    cnt += 1
                    all_files.append((rel, fp))
                    if fn.endswith((".pyc", ".tmp", ".bak", ".DS_Store")) or fn.startswith("."):
                        bad_files.append(rel)
                    if os.path.getsize(fp) == 0:
                        empty_files.append(rel)
                    if "修订前快照" not in rel:
                        m = re.match(r"^第(\d{3})章_.*\.md$", fn)
                        if m:
                            chapters[int(m.group(1))] = (rel, fp)
            batch_counts[entry] = cnt

    # Layer 1: Auto scan
    missing_ch = [i for i in range(1, 401) if i not in chapters]
    over_limit = {b: c for b, c in batch_counts.items() if c >= 100}
    bold_hits, ph_hits = [], []
    tot_1_320 = tot_321_400 = 0
    for n in sorted(chapters):
        rel, fp = chapters[n]
        with open(fp, encoding="utf-8") as f:
            txt = f.read()
        c = net_hanzi(txt)
        if n <= 320:
            tot_1_320 += c
        else:
            tot_321_400 += c
        for idx, ln in enumerate(txt.splitlines(), 1):
            if "**" in ln and not ln.startswith("> "):
                bold_hits.append((n, idx))
            if any(p in ln for p in ["TBD", "[Insert", "待补充", "待定稿"]):
                ph_hits.append((n, idx))

    # Layer 2: Authoritative docs internal consistency
    doc_texts = {}
    for rel, fp in all_files:
        if rel.startswith("06_第六批_") and rel.endswith(".md"):
            with open(fp, encoding="utf-8") as f:
                doc_texts[rel] = f.read()
    has_124_in_docs = any("124" in t for t in doc_texts.values())
    has_pending_9_10 = any(("王管事" in t and "待作者" in t) for t in doc_texts.values())

    # Layer 3: Prose evidence cross-verification
    m01_bad, m02_bad = [], []
    ch001_ok = ch104_ok = ch108_ok = False
    for n, (rel, fp) in sorted(chapters.items()):
        with open(fp, encoding="utf-8") as f:
            txt = f.read()
        if n == 1:
            if "年十九" in txt:
                m01_bad.append(rel)
            if "年十七" in txt:
                ch001_ok = True
        if "黄铜腰牌" in txt:
            m02_bad.append(rel)
        if n == 104 and "乌木镶铜边核算司书腰牌" in txt:
            ch104_ok = True
        if n == 108 and "乌木镶铜边核算司书腰牌" in txt:
            ch108_ok = True

    ledger_map = {330: "一百一十二", 340: "一百零六", 350: "一百一十六", 360: "一百零二", 370: "一百一十", 380: "九十八", 390: "一百一十四", 400: "一百二十四"}
    ledger_ok = {}
    for ch_n, zh in ledger_map.items():
        with open(chapters[ch_n][1], encoding="utf-8") as f:
            ledger_ok[ch_n] = (zh in f.read())

    print("=== V8.2.0 三层终检核验结果 ===")
    print(f"[Layer 1] 总文件数(含各批): {len(all_files)} | 各批计数: {batch_counts}")
    print(f"[Layer 1] 超限批次(>=100): {over_limit} | 禁入文件: {bad_files} | 空文件: {empty_files}")
    print(f"[Layer 1] 唯一章节: {len(chapters)}/400 | 缺章: {missing_ch}")
    print(f"[Layer 1] 净汉字: Ch001-320={tot_1_320:,} | Ch321-400={tot_321_400:,} | 全书合计={tot_1_320+tot_321_400:,}")
    print(f"[Layer 1] 正文粗体残留: {len(bold_hits)} | 占位符残留: {len(ph_hits)}")
    print(f"[Layer 2] 权威资料/报告数: {len(doc_texts)} | 124灵石一致: {has_124_in_docs} | #9/#10待作者边界保留: {has_pending_9_10}")
    print(f"[Layer 3] M-01(Ch001年十七={ch001_ok}, 年十九残留={len(m01_bad)}) | M-02(Ch104={ch104_ok}, Ch108={ch108_ok}, 黄铜腰牌残留={len(m02_bad)})")
    print(f"[Layer 3] Ch330-Ch400 月底账目锚点互证: {ledger_ok}")

    passed = (
        len(chapters) == 400 and not missing_ch and not over_limit and not bad_files and not empty_files
        and len(bold_hits) == 0 and len(ph_hits) == 0
        and has_124_in_docs and has_pending_9_10
        and ch001_ok and ch104_ok and ch108_ok and len(m01_bad) == 0 and len(m02_bad) == 0
        and all(ledger_ok.values())
    )
    print(f"\nFINAL VERDICT: {'ALL_THREE_LAYERS_PASS' if passed else 'FAILED'}")
    sys.exit(0 if passed else 1)

if __name__ == "__main__":
    main()
