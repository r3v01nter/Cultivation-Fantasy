#!/usr/bin/env python3
"""Reproducible automated self-check script for V10.5 Vol 01 Ch001-003 sample chapters."""

from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[3]
CHAPTERS = [
    ROOT / "manuscript" / "v10_5" / "vol01" / "ch_001.md",
    ROOT / "manuscript" / "v10_5" / "vol01" / "ch_002.md",
    ROOT / "manuscript" / "v10_5" / "vol01" / "ch_003.md",
]

C11_PATTERNS = [
    (r"\bLP\b", "LP"),
    (r"\bLH\b", "LH"),
    (r"k_P", "k_P"),
    (r"η_ground", "η_ground"),
    (r"h_geo", "h_geo"),
    (r"C_eff", "C_eff"),
    (r"Atkinson", "Atkinson"),
    (r"Q_overflow", "Q_overflow"),
    (r"Q_nat", "Q_nat"),
    (r"scheme_a_13", "scheme_a_13"),
    (r"d07_config\.json", "d07_config.json"),
    (r"\[研究假设\]", "[研究假设]"),
    (r"S-ID", "S-ID"),
    (r"\bCF-\d*", "CF-"),
    (r"\bSRC-", "SRC-"),
    (r"\bGATE-", "GATE-"),
    (r"\bBOUND-", "BOUND-"),
    (r"\bJSON\b", "JSON"),
    (r"\bSHA\b", "SHA"),
    (r"INVALID_", "INVALID_"),
    (r"max\(0", "max(0"),
    (r"ΔP", "ΔP"),
    (r"592\.75", "592.75"),
    (r"596\.375", "596.375"),
    (r"3092\.0", "3092.0"),
    (r"463\.8", "463.8"),
    (r"12,?600", "12,600/12600"),
    (r"6960\.0", "6960.0"),
    (r"6300\.0", "6300.0"),
    (r"\+13\.33%", "+13.33%"),
    (r"580\.0", "580.0"),
    (r"600\s*万方", "600万方"),
    (r"万方", "万方"),
    (r"百分比|谐振|阻尼|流体分馏|弱碱性|参数|系统|数据|毫米|厘米|公斤", "modern_eng_word"),
]

OLD_BLEED_PATTERNS = [
    r"青云宗",
    r"陈副管事",
    r"陆副执事",
    r"数日后",
    r"一番激战后",
    r"众人寒暄片刻",
    r"转眼数天",
]

ZHOU_ROMANCE_PATTERNS = [
    r"暧昧",
    r"脸红",
    r"害羞",
    r"心动",
    r"情愫",
    r"恋爱",
    r"温柔",
    r"娇羞",
    r"脸颊微红",
    r"爱意",
    r"亲昵",
    r"羞赧",
    r"情意",
    r"暗恋",
    r"羞涩",
    r"芳心",
]


def hanzi_count(text: str) -> int:
    return len(re.findall(r"[\u4e00-\u9fff]", text))


def non_ws_count(text: str) -> int:
    return len(re.sub(r"\s+", "", text))


def main() -> int:
    all_ok = True
    print("=== V10.5 SAMPLE CHAPTERS AUTOMATED CHECK (REPRODUCIBLE) ===")
    for path in CHAPTERS:
        raw = path.read_bytes()
        has_bom = raw.startswith(b"\xef\xbb\xbf")
        has_cr = b"\r" in raw
        size_b = len(raw)
        text = raw.decode("utf-8")
        lines = text.splitlines()
        body = "\n".join(lines[1:])
        hz_all = hanzi_count(text)
        hz_body = hanzi_count(body)
        nws_body = non_ws_count(body)
        ascii_words = re.findall(r"[A-Za-z]+", text)

        print(f"\n[{path.name}]")
        print(f"  Bytes: {size_b} (<=30720: {size_b <= 30720})")
        print(f"  UTF-8 no-BOM: {not has_bom} | Pure LF: {not has_cr}")
        print(f"  Hanzi (body): {hz_body} | Hanzi (incl title): {hz_all} | Non-ws chars (body): {nws_body}")
        print(f"  Hanzi in [3000, 4000]: {3000 <= hz_body <= 4000}")
        print(f"  ASCII words count: {len(ascii_words)} {ascii_words}")

        if has_bom or has_cr or size_b > 30720 or not (3000 <= hz_body <= 4000) or ascii_words:
            all_ok = False

        c11_hits = []
        for pat, label in C11_PATTERNS:
            m = re.findall(pat, text)
            if m:
                c11_hits.append((label, m))
        print(f"  C-11 hits: {len(c11_hits)} {c11_hits}")
        if c11_hits:
            all_ok = False

        bleed_hits = [p for p in OLD_BLEED_PATTERNS if re.search(p, text)]
        print(f"  Old-bleed / outline-jump hits: {len(bleed_hits)} {bleed_hits}")
        if bleed_hits:
            all_ok = False

        rom_hits = [p for p in ZHOU_ROMANCE_PATTERNS if re.search(p, text)]
        print(f"  Zhou-Xiaoman romance prescreen hits: {len(rom_hits)} {rom_hits}")
        if rom_hits:
            all_ok = False

    ch1_text = CHAPTERS[0].read_text(encoding="utf-8")
    ch2_text = CHAPTERS[1].read_text(encoding="utf-8")
    ch3_text = CHAPTERS[2].read_text(encoding="utf-8")

    ch1_body_hz = hanzi_count("\n".join(ch1_text.splitlines()[1:]))
    ch2_parts = ch2_text.split("……\n\n铁铺里的炉火微微暗了下来。")
    ch2_shen = hanzi_count("\n".join(ch2_parts[0].splitlines()[1:]))
    ch2_zhou = hanzi_count("铁铺里的炉火微微暗了下来。" + ch2_parts[1]) if len(ch2_parts) > 1 else 0

    ch3_parts = ch3_text.split("……\n\n酉时末，天色彻底黑透。")
    ch3_shen = hanzi_count("\n".join(ch3_parts[0].splitlines()[1:]))
    ch3_lu = hanzi_count("酉时末，天色彻底黑透。" + ch3_parts[1]) if len(ch3_parts) > 1 else 0

    total_shen = ch1_body_hz + ch2_shen + ch3_shen
    total_other = ch2_zhou + ch3_lu
    total_all = total_shen + total_other

    print("\n=== POV SPLIT (EXACT BODY HANZI, CH01-03 ONLY) ===")
    print(f"  Ch01: Shen={ch1_body_hz} (100.0%) | Other=0 (0.0%)")
    print(f"  Ch02: Shen={ch2_shen} ({ch2_shen / (ch2_shen + ch2_zhou) * 100:.1f}%) | Zhou={ch2_zhou} ({ch2_zhou / (ch2_shen + ch2_zhou) * 100:.1f}%)")
    print(f"  Ch03: Shen={ch3_shen} ({ch3_shen / (ch3_shen + ch3_lu) * 100:.1f}%) | Lu={ch3_lu} ({ch3_lu / (ch3_shen + ch3_lu) * 100:.1f}%)")
    print(f"  Ch01-03 Total: Shen={total_shen} ({total_shen / total_all * 100:.2f}%) | Other={total_other} ({total_other / total_all * 100:.2f}%)")
    print("  Full-Act (Ch01-10) POV Gate Status: PENDING_ACTUAL_CH04_10_MEASUREMENT")

    print(f"\nOVERALL_PASS: {all_ok}")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
