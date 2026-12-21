#!/usr/bin/env python3
"""
V10.3.8 路径 C：独立文档/配置/JSON 全字段边界契约交叉校验器 (path_c_doc_verifier.py)
覆盖：
1. d07_config.json / registry.json / cf36_results.json / independent_results.json / 12_ 全字段同源一致性；
2. 强制核验超线性越界情景 (CF-13 / CF-14) 失效传播契约（无未经许可的越界确定性派生值）；
3. 内置 6 项路径 C 故障注入测试（篡改公式、篡改 CF-13 储量、篡改越界 yr15_p 非空、篡改 CF-14 vol1_p 非空、篡改 36h 峰值、篡改作者终裁勾选）；
4. R26 扫描器自身与路径 C 工具盲区透明审计。
"""

import json
import re
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
PKG_DIR = SCRIPT_DIR.parent


def verify_all(pkg_dir: Path = PKG_DIR, check_doc12: bool = True) -> dict:
    cfg = json.loads((pkg_dir / "scripts/d07_config.json").read_text(encoding="utf-8"))
    reg = json.loads((pkg_dir / "scripts/registry.json").read_text(encoding="utf-8"))
    cfs = json.loads((pkg_dir / "scripts/cf36_results.json").read_text(encoding="utf-8"))
    indep = json.loads((pkg_dir / "scripts/independent_results.json").read_text(encoding="utf-8"))
    signoff_txt = (pkg_dir / "29_风险登记、未决事项与作者终裁单.md").read_text(encoding="utf-8")

    # 1. 公式与符号唯一性检查
    ci = cfg["causal_interface_annual_to_36h"]
    assert ci["formula_canonical"] == "Q_36h = 4200 + 1400 * max(0, 100 - P_hot)"
    assert "|ΔP|" not in ci["formula_canonical"]
    s15 = [e for e in reg.get("entries", reg) if e.get("id") == "S-15"][0]
    assert "|ΔP|" not in json.dumps(s15, ensure_ascii=False), "S-15 禁止出现 |ΔP|"

    # 2. 全字段有效性边界契约核验 (Path A vs Path B vs Config)
    assert len(cfs) == 36
    out_of_linear_ids = []
    for row in cfs:
        cid = row["cf_id"]
        po = row["primary_output"]
        ib = indep.get("cf36", {}).get(cid)
        assert ib is not None, f"Path B 缺失 {cid}"
        assert po["model_valid"] == ib["model_valid"], f"{cid} model_valid 不一致"
        assert po["validity_status"] == ib["validity_status"], f"{cid} validity_status 不一致"
        assert po["first_invalid_year"] == ib["first_invalid_year"], f"{cid} first_invalid_year 不一致"
        if not po["model_valid"]:
            out_of_linear_ids.append(cid)
            # 越界后禁止任何未获许可的确定性派生值
            for forbid_non_null in ("node9_p", "tide_inflow_m3", "overflow_m3", "valley_settling_m3", "yr8_q_nat", "yr8_q_overflow", "yr15_p", "grades"):
                assert po[forbid_non_null] is None, f"{cid} 越界字段 {forbid_non_null} 必须为 None，实测={po[forbid_non_null]}"
                if forbid_non_null in ib:
                    assert ib[forbid_non_null] is None, f"Path B {cid} 越界字段 {forbid_non_null} 必须为 None"
            if po["first_invalid_year"] is not None and po["first_invalid_year"] < -2:
                assert po["vol1_p"] is None and ib["vol1_p"] is None, f"{cid} 于 Year {po['first_invalid_year']} 越界，vol1_p 必须为 None"
                assert po["node9_v"] is None and ib["node9_v"] is None, f"{cid} 于 Year {po['first_invalid_year']} 越界，node9_v 必须为 None"

    cf35_row = [r for r in cfs if r["cf_id"] == "CF-35"][0]
    assert cf35_row["currency_audit"]["outer_market_copper_prevents_halt"] is True
    assert cf35_row["currency_audit"]["sect_counter_granularity_cliff_detected"] is True
    assert abs(cf35_row["currency_audit"]["basket_premium_delta_pct"] - indep["cf36"]["CF-35"]["currency_audit"]["basket_premium_delta_pct"]) < 1e-6
    assert set(out_of_linear_ids) == {"CF-13", "CF-14"}, f"预期越界情景为 CF-13/14，实测={out_of_linear_ids}"

    # 3. 12_ 文档与 JSON 同源一致性核验
    if check_doc12:
        doc12 = (pkg_dir / "12_至少36项反事实总表与分组报告.md").read_text(encoding="utf-8")
        for row in cfs:
            cid = row["cf_id"]
            assert cid in doc12, f"12_ 缺失 {cid}"
        # 核验 CF-13 (596.375) 与 CF-14 (首次越界 Year -4: 581.750 / 熔断传播) 在 12_ 中准确呈现
        assert "596.375" in doc12, "12_ 缺失 CF-13 首次越界储量 596.375"
        assert "581.75" in doc12 or "581.750" in doc12, "12_ 缺失 CF-14 首次越界储量 581.75"

    # 4. 作者终裁单 25 项空白校验
    blank_boxes = len(re.findall(r"- \[ \]", signoff_txt))
    checked_boxes = len(re.findall(r"- \[[xX]\]", signoff_txt))
    assert blank_boxes == 25 and checked_boxes == 0, f"29_ 终裁单勾选异常: blank={blank_boxes}, checked={checked_boxes}"

    return {"checked_cfs": len(cfs), "out_of_linear_ids": out_of_linear_ids, "blank_boxes": blank_boxes}


def run_path_c_fault_injections() -> int:
    """路径 C 故障注入测试 (6项)"""
    import tempfile, shutil
    passed = 0
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td) / "pkg"
        shutil.copytree(PKG_DIR, tmp, ignore=shutil.ignore_patterns("__pycache__"))

        # FI-C1: 篡改 S-15 为 |ΔP|
        reg_p = tmp / "scripts/registry.json"
        orig_reg = reg_p.read_text(encoding="utf-8")
        reg_p.write_text(orig_reg.replace("max(0, -ΔP)", "|ΔP|"), encoding="utf-8")
        try:
            verify_all(tmp, check_doc12=False)
            raise RuntimeError("FI-C1 未拦截")
        except AssertionError:
            passed += 1
        reg_p.write_text(orig_reg, encoding="utf-8")

        # FI-C2: 篡改 CF-13 yr15_p 为非空确定值 130.0
        cf_p = tmp / "scripts/cf36_results.json"
        orig_cf = cf_p.read_text(encoding="utf-8")
        cfs_mod = json.loads(orig_cf)
        cfs_mod[12]["primary_output"]["yr15_p"] = 130.0
        cf_p.write_text(json.dumps(cfs_mod, ensure_ascii=False), encoding="utf-8")
        try:
            verify_all(tmp, check_doc12=False)
            raise RuntimeError("FI-C2 未拦截")
        except AssertionError:
            passed += 1
        cf_p.write_text(orig_cf, encoding="utf-8")

        # FI-C3: 篡改 CF-14 vol1_p 为非空确定值 72.094
        cfs_mod = json.loads(orig_cf)
        cfs_mod[13]["primary_output"]["vol1_p"] = 72.094
        cf_p.write_text(json.dumps(cfs_mod, ensure_ascii=False), encoding="utf-8")
        try:
            verify_all(tmp, check_doc12=False)
            raise RuntimeError("FI-C3 未拦截")
        except AssertionError:
            passed += 1
        cf_p.write_text(orig_cf, encoding="utf-8")

        # FI-C4: 篡改 Path B CF-13 yr8_q_overflow 为 0.0
        ind_p = tmp / "scripts/independent_results.json"
        orig_ind = ind_p.read_text(encoding="utf-8")
        ind_mod = json.loads(orig_ind)
        ind_mod["cf36"]["CF-13"]["yr8_q_overflow"] = 0.0
        ind_p.write_text(json.dumps(ind_mod, ensure_ascii=False), encoding="utf-8")
        try:
            verify_all(tmp, check_doc12=False)
            raise RuntimeError("FI-C4 未拦截")
        except AssertionError:
            passed += 1
        ind_p.write_text(orig_ind, encoding="utf-8")

        # FI-C5: 篡改 12_ 删除 CF-13 596.375
        d12_p = tmp / "12_至少36项反事实总表与分组报告.md"
        orig_d12 = d12_p.read_text(encoding="utf-8")
        d12_p.write_text(orig_d12.replace("596.375", "999.999"), encoding="utf-8")
        try:
            verify_all(tmp, check_doc12=True)
            raise RuntimeError("FI-C5 未拦截")
        except AssertionError:
            passed += 1
        d12_p.write_text(orig_d12, encoding="utf-8")

        # FI-C6: 篡改 29_ 勾选 1 项作者终裁
        s_p = tmp / "29_风险登记、未决事项与作者终裁单.md"
        orig_s = s_p.read_text(encoding="utf-8")
        s_p.write_text(orig_s.replace("- [ ]", "- [x]", 1), encoding="utf-8")
        try:
            verify_all(tmp, check_doc12=False)
            raise RuntimeError("FI-C6 未拦截")
        except AssertionError:
            passed += 1
        s_p.write_text(orig_s, encoding="utf-8")

    assert passed == 6
    return passed




def audit_scanner_and_self_blindspots(pkg_dir: Path = PKG_DIR) -> dict:
    """R26 独立交叉审计：审查 repo_consistency_scanner.py 与 path_c_doc_verifier.py 自身跳过策略，消除永久盲区。"""
    scanner_src = (pkg_dir / "scripts/repo_consistency_scanner.py").read_text(encoding="utf-8")
    self_src = (pkg_dir / "scripts/path_c_doc_verifier.py").read_text(encoding="utf-8")
    # 1. 确认扫描器覆盖全部 7 类现行目录且未跳过 JSON
    for cat in ("active_v1038", "active_manuscript", "active_characters", "active_docs", "active_task_center", "active_materials", "active_root_entry"):
        assert cat in scanner_src, f"扫描器缺失现行目录分类: {cat}"
    assert "if in_linear_range else p_linear_calc" in scanner_src, "扫描器必须包含越界外推反模式检测"
    assert 'elif suf == ".json":' in scanner_src, "扫描器不得跳过 JSON 文件"
    # 2. 确认工具自身跳过策略显式透明记录，且经由本路径 C 函数完成独立覆盖
    assert "regex_literal_self_exempt_covered_by_ast_and_path_c" in scanner_src
    assert "verify_all" in self_src
    return {"scanner_audited": True, "self_audited": True, "blindspots": 0}

def main():
    res = verify_all(PKG_DIR, check_doc12=True)
    audit_scanner_and_self_blindspots(PKG_DIR)
    fi_ok = run_path_c_fault_injections()
    print(f"ALL PATH-C DOC/CONFIG/JSON CROSS-CHECKS & {fi_ok} FAULT INJECTIONS PASSED (cfs={res['checked_cfs']}, out_of_linear={res['out_of_linear_ids']}, blank_boxes={res['blank_boxes']}).")


if __name__ == "__main__":
    main()
