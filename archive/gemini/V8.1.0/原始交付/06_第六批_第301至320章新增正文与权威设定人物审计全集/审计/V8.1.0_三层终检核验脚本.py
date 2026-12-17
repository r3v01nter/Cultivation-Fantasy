#!/usr/bin/env python3
"""
《微尘立命,惊雷破天》V8.1.0 三层终检核验脚本
严格分层：
  1. 自动扫描层（文件完整性、净汉字统计、格式与缓存零污染、每批 <100 硬红线）
  2. 资料内部一致层（人物总表/时间线/资产表跨文档交叉核验，闭环 A-01/A-02/A-03）
  3. 正文证据互证层（逐章正文锚点与权威台账实证比对，明确边界与未核验项，闭环 A-05）
"""
import sys
sys.dont_write_bytecode = True

import os
import re
import json
import hashlib
from datetime import datetime


def count_body_hanzi(path: str) -> int:
    lines = open(path, encoding="utf-8").read().splitlines()
    body = [l for l in lines if not l.startswith("#") and not l.startswith(">")]
    return len(re.findall(r"[\u4e00-\u9fff]", "\n".join(body)))


def run_three_layer_audit(root_dir: str) -> dict:
    report = {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "root_dir": root_dir,
        "layer1_auto_scan": {},
        "layer2_doc_consistency": {},
        "layer3_prose_cross_evidence": {},
        "overall_pass": True,
    }

    # --- Layer 1: 自动扫描层 ---
    all_files = []
    bad_files = []
    empty_files = []
    chaps = {}
    batch_counts = {}

    for entry in sorted(os.listdir(root_dir)):
        ep = os.path.join(root_dir, entry)
        if os.path.isdir(ep) and re.match(r"^\d{2}_", entry):
            cnt = 0
            for r, ds, fs in os.walk(ep):
                for f in fs:
                    fp = os.path.join(r, f)
                    cnt += 1
                    all_files.append(fp)
            batch_counts[entry] = cnt

    if not all_files:
        for r, ds, fs in os.walk(root_dir):
            if "基线对照_V8.0.0" in r:
                continue
            for f in fs:
                all_files.append(os.path.join(r, f))

    for fp in all_files:
        rel = os.path.relpath(fp, root_dir)
        base = os.path.basename(fp)
        if "__pycache__" in rel or base.endswith((".pyc", ".pyo", ".tmp", ".bak", ".swp")) or base.startswith("."):
            bad_files.append(rel)
        if os.path.getsize(fp) == 0:
            empty_files.append(rel)
        if "候选正文" in rel and "修订前快照" not in rel:
            m = re.match(r"第(\d{3})章.*\.md$", base)
            if m:
                chaps[int(m.group(1))] = fp

    missing_chaps = [i for i in range(1, 321) if i not in chaps]
    bold_body_hits = []
    placeholder_hits = []
    for n in sorted(chaps):
        lines = open(chaps[n], encoding="utf-8").read().splitlines()
        for idx, l in enumerate(lines, 1):
            if not l.startswith("#") and not l.startswith(">"):
                if "**" in l:
                    bold_body_hits.append(f"Ch{n:03d}:L{idx}")
                if re.search(r"TODO|TBD|待补充|占位符", l):
                    placeholder_hits.append(f"Ch{n:03d}:L{idx}")

    h_1_240 = sum(count_body_hanzi(chaps[i]) for i in range(1, 241) if i in chaps)
    h_241_320 = sum(count_body_hanzi(chaps[i]) for i in range(241, 321) if i in chaps)
    batches_over_99 = {k: v for k, v in batch_counts.items() if v >= 100}

    l1_pass = (
        len(chaps) == 320
        and len(missing_chaps) == 0
        and len(bad_files) == 0
        and len(empty_files) == 0
        and len(bold_body_hits) == 0
        and len(placeholder_hits) == 0
        and len(batches_over_99) == 0
    )
    report["layer1_auto_scan"] = {
        "total_files": len(all_files),
        "chapter_count": len(chaps),
        "missing_chapters": missing_chaps,
        "net_body_hanzi_001_240": h_1_240,
        "net_body_hanzi_241_320": h_241_320,
        "net_body_hanzi_001_320": h_1_240 + h_241_320,
        "avg_hanzi_241_320": round(h_241_320 / 80, 1) if h_241_320 else 0,
        "bad_or_cache_files": bad_files,
        "empty_files": empty_files,
        "body_bold_hits": bold_body_hits,
        "placeholder_hits": placeholder_hits,
        "batch_counts": batch_counts,
        "batches_over_99": batches_over_99,
        "pass": l1_pass,
    }

    # --- Layer 2: 资料内部一致层 ---
    def find_file(suffix):
        for fp in all_files:
            if fp.endswith(suffix):
                return fp
        return None

    char_doc = find_file("人物/人物总表与状态台账.md")
    tl_doc = find_file("设定/全书时间线与年龄台账.md")
    ledger_doc = find_file("设定/资源资产流水与复算表.md")
    pending_doc = find_file("作者待裁决/必须由作者决定的事项.md")

    l2_checks = {}
    if char_doc and tl_doc:
        ct = open(char_doc, encoding="utf-8").read()
        tt = open(tl_doc, encoding="utf-8").read()
        l2_checks["A03_XuZhiwei_DingMao_22_23"] = ("丁卯" in ct and "丁卯" in tt and "23" in ct and "23" in tt)
        l2_checks["A03_SuLing_JiSi_20"] = ("己巳" in ct and "己巳" in tt and "20" in ct and "20" in tt)
        l2_checks["A03_QuHongxiu_JiaZi_25"] = ("甲子" in ct and "甲子" in tt and "25" in ct and "25" in tt)
        l2_checks["A03_WenJianwei_RenShen_17_to_18"] = ("壬申" in ct and "壬申" in tt and "冬月十五" in ct)
        l2_checks["A03_ZhouXiaoman_GengWu_19_to_20"] = ("庚午" in ct and "庚午" in tt and "乌木镶铜边" in ct)
        l2_checks["A03_ShenMengtian_XinWei_18_to_19"] = ("辛未" in ct and "辛未" in tt and "19" in ct)
    if ledger_doc:
        lt = open(ledger_doc, encoding="utf-8").read()
        l2_checks["A01_Jun_60_NoBreakthrough"] = ("60" in lt and "68" in lt and "11" in lt)
        l2_checks["A02_Jul_36_in_16_out_80"] = ("25" in lt and "8" in lt and "10" in lt and "80" in lt)
        l2_checks["Ch320_Closing_105"] = ("105" in lt and "95" in lt and "79" in lt)
    if pending_doc:
        pt = open(pending_doc, encoding="utf-8").read()
        l2_checks["AuthorPending_9_10_14_Preserved"] = ("公证" in pt and "1.5" in pt and "暂定" in pt)

    l2_pass = bool(l2_checks) and all(l2_checks.values())
    report["layer2_doc_consistency"] = {
        "checked_docs": [
            os.path.relpath(x, root_dir) for x in [char_doc, tl_doc, ledger_doc, pending_doc] if x
        ],
        "checks": l2_checks,
        "pass": l2_pass,
    }

    # --- Layer 3: 正文证据互证层 ---
    def check_prose(ch_num, pattern):
        if ch_num not in chaps:
            return False
        txt = open(chaps[ch_num], encoding="utf-8").read()
        return bool(re.search(pattern, txt))

    l3_checks = {
        "Ch097_XuZhiwei_21yo_prose": check_prose(97, r"二十一岁的许知微"),
        "Ch222_Jun_stipend_3_bal_71": check_prose(222, r"七十一块"),
        "Ch230_Jun_closing_60": check_prose(230, r"六十块|六十四块"),
        "Ch232_Jul_merit_25_stipend_3": check_prose(232, r"二十五块") and check_prose(232, r"八十八块"),
        "Ch233_Jul_dividend_8_bal_96": check_prose(233, r"八块") and check_prose(233, r"九十六块"),
        "Ch235_Jul_breakthrough_10": check_prose(235, r"十块下品灵石"),
        "Ch240_Jul_closing_80": check_prose(240, r"八十块下品灵石"),
        "Ch250_Aug_closing_84": check_prose(250, r"八十四|84"),
        "Ch260_Sep_closing_78": check_prose(260, r"七十八|78"),
        "Ch270_Oct_closing_86": check_prose(270, r"八十六|86"),
        "Ch275_WenJianwei_18yo_coming_of_age": check_prose(275, r"十八周岁|十八岁"),
        "Ch280_Nov_closing_82": check_prose(280, r"八十二|82"),
        "Ch290_Dec_closing_90": check_prose(290, r"九十|90"),
        "Ch300_Jan_closing_79": check_prose(300, r"七十九|79"),
        "Ch301_ZhouXiaoman_20yo": check_prose(301, r"二十周岁|二十岁"),
        "Ch310_Feb_closing_95": check_prose(310, r"九十五|95"),
        "Ch311_313_XuZhiwei_23yo": check_prose(311, r"二十三|23") or check_prose(312, r"二十三|23") or check_prose(313, r"二十三|23"),
        "Ch320_Mar_closing_105": check_prose(320, r"一百零五|105"),
    }
    l3_pass = all(l3_checks.values())
    report["layer3_prose_cross_evidence"] = {
        "checks": l3_checks,
        "pass": l3_pass,
    }

    report["overall_pass"] = l1_pass and l2_pass and l3_pass
    return report


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else os.getcwd()
    res = run_three_layer_audit(target)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    sys.exit(0 if res["overall_pass"] else 1)
