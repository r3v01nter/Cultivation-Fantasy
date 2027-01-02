#!/usr/bin/env python3
"""Strict reproducible automated self-check validator for V10.5 Vol 01 (Ch001-010 Act 1).

Upgraded for F-01..F-05 + real semantic POV verification:
- Supports multi-segment (1+) ordered POV delimiters per chapter
  * ch_005.md: Shen -> LinYue -> Zhang
  * ch_006.md: LaoShi -> Shen -> LaoShi
- Exact single-occurrence check for every delimiter (fails loudly if missing or duplicated)
- Exact sum invariant: sum(segment Hanzi) == chapter body Hanzi
- Full ledger cross-check against ledger_after_ch010.md:
  * Every chapter body Hanzi count
  * Every chapter's exact per-POV distribution (aggregated per character inside the chapter)
  * Cumulative total body Hanzi, Shen/Other Hanzi and percentages
- Enforces G-13 Act-1 (Ch01-Ch10) POV Gate: 62.0% <= Shen% <= 75.0%
- UTF-8 no-BOM, pure LF, <= 30 KB, Hanzi in [3000, 4000]
- Zero hits on C-11 forbidden terms, extended background numbers, stray ASCII words,
  old-draft bleed/outline-jump phrases, and Zhou Xiaoman romance terms
- Guards against zero-division when chapters are missing or empty
- Records script SHA-256, per-chapter SHA-256, Python version, and platform for traceability
"""

import hashlib
from pathlib import Path
import platform
import re
import sys

ROOT = Path(__file__).resolve().parents[3]
VOL1_DIR = ROOT / "manuscript" / "v10_5" / "vol01"

# Ordered list: (filename, initial_label, [(delimiter, next_label), ...])
CHAPTER_SPECS = [
    ("ch_001.md", "Shen", []),
    ("ch_002.md", "Shen", [("……\n\n铁铺里的炉火微微暗了下来。", "Zhou")]),
    ("ch_003.md", "Shen", [("……\n\n酉时末，天色彻底黑透。", "Lu")]),
    ("ch_004.md", "Shen", []),
    (
        "ch_005.md",
        "Shen",
        [
            ("……\n\n申时收工前，执事堂偏屋。", "LinYue"),
            ("……\n\n傍晚的风带着寒露吹进外门西区通铺棚屋。", "Zhang"),
        ],
    ),
    (
        "ch_006.md",
        "LaoShi",
        [
            ("……\n\n沈梦天心里很清楚：", "Shen"),
            ("……\n\n背后，老石叔依旧如一座被风霜风化了半个世纪的哑石像", "LaoShi"),
        ],
    ),
    ("ch_007.md", "Wen", []),
    ("ch_008.md", "Shen", [("……\n\n东街尾角，一间招牌被烟熏得发黑的灰市茶铺二楼。", "Qu")]),
    ("ch_009.md", "Shen", [("……\n\n酉时末，天色彻底暗透。", "Xu")]),
    ("ch_010.md", "Shen", [("……\n\n周小满背贴着刺骨冰凉的斜缝石壁", "Zhou")]),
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

LABEL_ZH = {
    "Shen": "沈",
    "Zhou": "周",
    "Lu": "陆",
    "LinYue": "林岳",
    "Zhang": "张",
    "LaoShi": "老石叔",
    "Wen": "温见微",
    "Qu": "曲红袖",
    "Xu": "许知微",
}


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def hanzi_count(text: str) -> int:
    return len(re.findall(r"[\u4e00-\u9fff]", text))


def non_ws_count(text: str) -> int:
    return len(re.sub(r"\s+", "", text))


def split_segments(body: str, initial_label: str, transitions: list[tuple[str, str]]) -> tuple[bool, list[tuple[str, int]], str]:
    segments: list[tuple[str, int]] = []
    remaining = body
    current_label = initial_label

    for delim, next_label in transitions:
        total_occ = body.count(delim)
        if total_occ != 1:
            return False, [], f"delimiter '{delim[:20]}...' expected 1 occurrence in body, found {total_occ}"
        if remaining.count(delim) != 1:
            return False, [], f"delimiter '{delim[:20]}...' is out of order"
        left, right = remaining.split(delim, 1)
        segments.append((current_label, hanzi_count(left)))
        remaining = delim + right
        current_label = next_label

    segments.append((current_label, hanzi_count(remaining)))
    return True, segments, ""


def cross_check_ledger(
    ledger_path: Path,
    chapter_rows: list[tuple[str, int, list[tuple[str, int]]]],
    total_hz: int,
    shen_hz: int,
    other_hz: int,
) -> tuple[bool, list[str]]:
    errors = []
    if not ledger_path.exists():
        return False, [f"ledger missing: {ledger_path.name}"]
    text = ledger_path.read_text(encoding="utf-8")

    for fname, hz, agg_list in chapter_rows:
        if hz == 0:
            errors.append(f"chapter {fname} has zero Hanzi")
            continue
        parts = [f"{LABEL_ZH[lbl]} `{cnt:,}` (`{cnt / hz * 100:.1f}%`)" for lbl, cnt in agg_list]
        expected_pov = " / ".join(parts)
        row_pat = rf"\|\s*`{re.escape(fname)}`\s*\|\s*`{hz:,}`\s*\|\s*`[\d,]+ B`\s*\|\s*{re.escape(expected_pov)}\s*\|"
        if not re.search(row_pat, text):
            errors.append(f"ledger per-chapter POV row mismatch for {fname}: expected body={hz:,}, pov='{expected_pov}'")

    if total_hz > 0:
        shen_pct = f"{shen_hz / total_hz * 100:.2f}%"
        other_pct = f"{other_hz / total_hz * 100:.2f}%"
        for label, token in [
            ("total_body_hz", f"**`{total_hz:,}`**"),
            ("shen_hz_pct", f"沈 `{shen_hz:,}` (`{shen_pct}`)"),
            ("other_hz_pct", f"配角与四女主 `{other_hz:,}` (`{other_pct}`)"),
        ]:
            if token not in text:
                errors.append(f"ledger summary missing exact token for {label}: {token}")
    else:
        errors.append("total_body_hz is 0; cannot verify cumulative ledger percentages")

    return len(errors) == 0, errors


def main() -> int:
    script_path = Path(__file__).resolve()
    ledger_path = ROOT / "state_ledgers" / "vol01" / "ledger_after_ch010.md"
    all_ok = True
    total_body_hz = 0
    pov_totals: dict[str, int] = {}
    chapter_rows: list[tuple[str, int, list[tuple[str, int]]]] = []

    print("=== V10.5 VOL01 ACT-1 (CH001-010) STRICT AUTOMATED CHECK (SEMANTIC POV v2) ===")
    print(f"Environment: Python {platform.python_version()} | {platform.platform()}")
    print(f"Script SHA-256: {sha256_file(script_path)}")

    for fname, initial_label, transitions in CHAPTER_SPECS:
        path = VOL1_DIR / fname
        if not path.exists():
            print(f"\n[{fname}] MISSING!")
            all_ok = False
            continue
        raw = path.read_bytes()
        has_bom = raw.startswith(b"\xef\xbb\xbf")
        has_cr = b"\r" in raw
        size_b = len(raw)
        digest = hashlib.sha256(raw).hexdigest()
        text = raw.decode("utf-8")
        lines = text.splitlines()
        body = "\n".join(lines[1:])
        hz_all = hanzi_count(text)
        hz_body = hanzi_count(body)
        nws_body = non_ws_count(body)
        ascii_words = re.findall(r"[A-Za-z]+", text)

        print(f"\n[{fname}] SHA-256: {digest}")
        print(f"  Bytes: {size_b} (<=30720: {size_b <= 30720}) | UTF-8 no-BOM: {not has_bom} | Pure LF: {not has_cr}")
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

        ok_seg, segments, seg_err = split_segments(body, initial_label, transitions)
        if not ok_seg or hz_body == 0:
            print(f"  POV DELIMITER ERROR: {seg_err or 'zero body Hanzi'}")
            all_ok = False
        else:
            seg_sum = sum(cnt for _, cnt in segments)
            sum_ok = (seg_sum == hz_body)
            if not sum_ok:
                all_ok = False
            # Aggregate per unique character preserving first-appearance order
            agg: dict[str, int] = {}
            for lbl, cnt in segments:
                agg[lbl] = agg.get(lbl, 0) + cnt
                pov_totals[lbl] = pov_totals.get(lbl, 0) + cnt
            agg_list = list(agg.items())
            seg_str = " -> ".join(f"{lbl}:{cnt}" for lbl, cnt in segments)
            agg_str = " | ".join(f"{lbl}={cnt} ({cnt / hz_body * 100:.1f}%)" for lbl, cnt in agg_list)
            print(f"  POV segments: [{seg_str}] | Agg: {agg_str} | DelimOcc=1 each | SumOK: {sum_ok}")
            chapter_rows.append((fname, hz_body, agg_list))

        total_body_hz += hz_body

    shen_hz = pov_totals.get("Shen", 0)
    other_hz = total_body_hz - shen_hz
    print("\n=== ACT-1 FINAL POV SPLIT (EXACT BODY HANZI, CH01-10, SEMANTIC v2) ===")
    print(f"  Total body Hanzi: {total_body_hz}")
    g13_pass = False
    if total_body_hz == 0:
        print("  ERROR: Total body Hanzi is 0; skipping percentages.")
        all_ok = False
    else:
        shen_ratio = shen_hz / total_body_hz * 100.0
        other_ratio = other_hz / total_body_hz * 100.0
        g13_pass = (62.0 <= shen_ratio <= 75.0) and (len(chapter_rows) == 10)
        print(f"  Shen: {shen_hz} ({shen_ratio:.2f}%)")
        print(f"  Supporting/Heroines: {other_hz} ({other_ratio:.2f}%)")
        print(f"  Breakdown: {pov_totals}")
        print(f"  G-13 Act-1 POV Gate [62.0%-75.0% Shen]: {'PASS' if g13_pass else 'FAIL'}")
        if not g13_pass:
            all_ok = False

    ledger_ok, ledger_errs = cross_check_ledger(ledger_path, chapter_rows, total_body_hz, shen_hz, other_hz)
    print(f"\n=== FULL LEDGER CROSS-CHECK ({ledger_path.name}) ===")
    print(f"  LedgerMatch (per-chapter POV table + cumulative): {ledger_ok}")
    if ledger_errs:
        for e in ledger_errs:
            print(f"  LEDGER ERROR: {e}")
        all_ok = False

    print(f"\nOVERALL_PASS: {all_ok}")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
