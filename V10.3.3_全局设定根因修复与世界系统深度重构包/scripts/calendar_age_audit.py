#!/usr/bin/env python3
"""
V10.3.3 Calendar, Sexagenary Cycle (干支), 108-Year Tai-Sui 10-Node Table,
and 11-Character Age Verification Engine.
Note: C-09 Synodic Epoch (己丑冬月二十 04:30) is explicitly an author-configured
epoch parameter; Winter Solstice (10:30) is computed from an independent solar
longitude epoch. This script verifies arithmetic consistency, NOT real-world astronomy.
"""

STEMS = "甲乙丙丁戊己庚辛壬癸"
BRANCHES = "子丑寅卯辰巳午未申酉戌亥"
GZ = [STEMS[i % 10] + BRANCHES[i % 12] for i in range(60)]

def gz_index(gz_str):
    return GZ.index(gz_str) + 1  # 1-indexed (甲子=1 .. 癸亥=60)

def calc_age(birth_year_abs, birth_month, birth_day, cur_year_abs, cur_month, cur_day):
    """Exact full-year age (周岁) and nominal age (虚岁)."""
    passed = (cur_month, cur_day) >= (birth_month, birth_day)
    full_age = (cur_year_abs - birth_year_abs) - (0 if passed else 1)
    nominal_age = (cur_year_abs - birth_year_abs) + 1
    return full_age, nominal_age, passed

def main():
    # Anchor absolute year index: 戊子[25] = Year 25 (so previous cycle 丙申[33] = 33 - 60 = -27)
    # Wait: let's set 庚寅[27] (Vol 3 climax) = Year 27; then 戊子[25] = 25, 己丑[26] = 26, 辛卯[28] = 28.
    # Previous 60-year cycle: offset -60.
    checkpoints = [
        ("D0_开篇白露", 25, 8, 3, "戊子[25]年八月初三"),
        ("D_north_春分竖井", 26, 2, 16, "己丑[26]年二月十六"),
        ("D_show_冬至合朔", 26, 11, 20, "己丑[26]年冬月二十"),
        ("D_vol3_三闸主潮", 27, 11, 15, "庚寅[27]年冬月十五"),
    ]

    chars = [
        ("沈梦天(R1候选)", 5, 9, 8, "戊辰[05]年九月初八"),
        ("沈梦天(R2候选)", 6, 9, 8, "己巳[06]年九月初八"),
        ("沈梦天(R3候选)", 9, 1, 10, "壬申[09]年正月初十"),
        ("温见微(候选)", 8, 6, 15, "辛未[08]年六月十五"),
        ("周小满(候选)", 8, 2, 12, "辛未[08]年二月十二"),
        ("许知微(候选)", 4, 3, 6, "丁卯[04]年三月初六"),
        ("苏泠(候选)", 6, 4, 18, "己巳[06]年四月十八"),
        ("曲红袖(候选)", 2, 6, 12, "乙丑[02]年六月十二"),
        ("老石叔(候选)", 33 - 60, 10, 10, "前丙申[33]年十月初十"),
        ("陆闻(甲子候选)", 1, 11, 3, "甲子[01]年冬月初三"),
        ("陆闻(乙丑候选)", 2, 11, 3, "乙丑[02]年冬月初三"),
        ("张平(候选)", 3, 5, 20, "丙寅[03]年五月二十"),
        ("林岳(候选)", 6, 7, 9, "己巳[06]年七月初九"),
        ("顾衡(已故)", 2, 3, 15, "乙丑[02]年三月十五"),
    ]

    print("=== 11-CHARACTER 4-CHECKPOINT AGE AUDIT ===")
    for name, by, bm, bd, bstr in chars:
        ages = []
        for cname, cy, cm, cd, _ in checkpoints:
            fa, na, passed = calc_age(by, bm, bd, cy, cm, cd)
            ages.append(f"{fa}({na})")
        print(f"{name:14s} | {bstr:18s} | " + " | ".join(ages))

    # Verify Old Shi at 6th node 甲寅[51] winter (prev cycle: 51 - 60 = -9)
    fa_shi6, na_shi6, passed_shi6 = calc_age(33 - 60, 10, 10, 51 - 60, 11, 15)
    print(f"\n=== OLD SHI AT 6TH NODE 甲寅[51] WINTER ===")
    print(f"Birth: 前丙申[33]十月初十 (-27) -> Node 6: 前甲寅[51]冬月十五 (-9) -> Full Age = {fa_shi6} (Nominal {na_shi6}, Birthday Passed={passed_shi6})")
    assert fa_shi6 == 18

    # Verify 108-year 9-interval / 10-node sequence ending at 庚寅[27] (Year 27)
    print("\n=== 108-YEAR (9 INTERVALS / 10 NODES) TAI-SUI SEQUENCE ===")
    for node_idx in range(10):
        offset = -108 + node_idx * 12
        y_abs = 27 + offset
        gz = GZ[(y_abs - 1) % 60]
        idx60 = ((y_abs - 1) % 60) + 1
        print(f"  第{node_idx:d}节点 (距卷三 {offset:+4d}年): {gz}[{idx60:02d}]年冬月")

if __name__ == "__main__":
    main()
