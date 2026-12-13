#!/usr/bin/env python3
"""V8.0.0 全书第001—240章自动化全局核验脚本（可复现）"""
import os, re, glob, sys

def net_hanzi(path):
    lines = open(path, encoding="utf-8").read().splitlines()
    body = "\n".join(l for l in lines if not l.startswith("#") and not l.startswith(">"))
    return len(re.findall(r"[\u4e00-\u9fff]", body))

def run_audit(root_dir):
    all_md = []
    for r, _, files in os.walk(root_dir):
        if "修改前快照" in r:
            continue
        for f in sorted(files):
            if f.endswith(".md") and re.match(r"第\d{3}章_", f):
                all_md.append(os.path.join(r, f))
    all_md.sort(key=lambda p: int(re.match(r"第(\d{3})章", os.path.basename(p)).group(1)))
    assert len(all_md) == 240, f"Expected 240 chapters, found {len(all_md)}"

    c1_180 = [p for p in all_md if int(re.match(r"第(\d{3})章", os.path.basename(p)).group(1)) <= 180]
    c181_240 = [p for p in all_md if int(re.match(r"第(\d{3})章", os.path.basename(p)).group(1)) >= 181]
    hz_1_180 = sum(net_hanzi(p) for p in c1_180)
    hz_181_240 = sum(net_hanzi(p) for p in c181_240)

    rules = {
        "C01_六月廿一误称夏至": [],
        "C02_腊月廿四误称小年": [],
        "C03_过时V7版本头残留": [],
        "C04_周小满腰牌或春末考入残留": [],
        "正文加粗残留": [],
        "占位符残留": [],
        "幽泉旧3年5年口径残留": [],
        "温见微七月刚满17误写": [],
    }
    xiazhi_hits = []

    for p in all_md:
        bn = os.path.basename(p)
        n = int(re.match(r"第(\d{3})章", bn).group(1))
        for ln_no, l in enumerate(open(p, encoding="utf-8").read().splitlines(), 1):
            is_body = not l.startswith("#") and not l.startswith(">")
            if re.search(r"夏至|六月廿一|五月十五", l):
                xiazhi_hits.append((n, ln_no, l.strip()))
            if n >= 110 and re.search(r"夏至夜|夏至之夜|北坡夏至|夏至北坡|夏至寒潮|夏至大潮|夏至已至", l):
                rules["C01_六月廿一误称夏至"].append((n, ln_no, l.strip()))
            if "腊月廿四小年" in l or (n == 59 and "小年围炉" in l):
                rules["C02_腊月廿四误称小年"].append((n, ln_no, l.strip()))
            if re.search(r"V7\.\d\.\d", l) and "不覆盖" not in l:
                rules["C03_过时V7版本头残留"].append((n, ln_no, l.strip()))
            if "黄铜司书腰牌" in l or "春末考入" in l or ("乌木腰牌" in l and "乌木镶铜边" not in l):
                rules["C04_周小满腰牌或春末考入残留"].append((n, ln_no, l.strip()))
            if is_body and "**" in l:
                rules["正文加粗残留"].append((n, ln_no, l.strip()))
            if re.search(r"TODO|TBD|待补|占位符|\[待填\]", l):
                rules["占位符残留"].append((n, ln_no, l.strip()))
            if re.search(r"三年二百中品|三年.*二百.*中品|五年.*暗网", l):
                rules["幽泉旧3年5年口径残留"].append((n, ln_no, l.strip()))
            if "今年七月刚满十七周岁" in l:
                rules["温见微七月刚满17误写"].append((n, ln_no, l.strip()))

    print(f"Total chapters: {len(all_md)} (Ch001-180: {hz_1_180:,} hanzi; Ch181-240: {hz_181_240:,} hanzi; All: {hz_1_180+hz_181_240:,} hanzi)")
    for k, v in rules.items():
        print(f"  [PASS if 0] {k}: {len(v)}")
    print(f"  [INFO] 夏至/六月廿一/五月十五 total contextual hits: {len(xiazhi_hits)}")
    return hz_1_180, hz_181_240, rules, xiazhi_hits

if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else "."
    run_audit(target)
