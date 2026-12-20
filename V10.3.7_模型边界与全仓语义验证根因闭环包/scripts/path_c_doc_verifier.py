#!/usr/bin/env python3
"""
V10.3.7 路径 C：文档 / 配置 / 注册表 / 机器结果三方独立交叉校验器 (path_c_doc_verifier.py)
独立核验：
1. d07_config.json 与 registry.json 参数及公式方向一致，全域零 |ΔP| 残留；
2. 12_至少36项反事实总表与分组报告.md 表格数值与 cf36_results.json 及 independent_results.json 逐项 100% 相等；
3. 超线性区 (CF-13/CF-14) 在 JSON 与 Markdown 中均严格熔断，绝不伪装成有效确定性数值；
4. 29_风险登记、未决事项与作者终裁单.md 严格保持 25 项空白 / 0 项已勾选；
5. 内置故障注入自检（篡改 MD 数值、篡改 JSON 数值、伪装 CF-13 有效、勾选终裁单、注入 |ΔP|），验证必须真实失败。
"""

import json
import re
import tempfile
import shutil
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def verify_all(pkg_dir: Path) -> list[str]:
    errors = []
    scripts = pkg_dir / "scripts"
    cfg = json.loads((scripts / "d07_config.json").read_text(encoding="utf-8"))
    reg = json.loads((scripts / "registry.json").read_text(encoding="utf-8"))
    cf_rows = json.loads((scripts / "cf36_results.json").read_text(encoding="utf-8"))
    indep = json.loads((scripts / "independent_results.json").read_text(encoding="utf-8"))

    # 1. 公式符号与方向跨文件检查（禁止 |ΔP| / abs(ΔP)）
    formula_files = [
        scripts / "d07_config.json",
        scripts / "registry.json",
        pkg_dir / "02_全局设定注册表与ID完整性审计.md",
        pkg_dir / "04_D07变量字典、单位体系与模型边界.md",
        pkg_dir / "10_年度水文、冷脉倒灌与主潮因果耦合.md",
        pkg_dir / "25_工程后台规则与正文可表达信息分层.md",
    ]
    for fp in formula_files:
        txt = fp.read_text(encoding="utf-8")
        # 跳过专门记录“禁止写法列表”的字段值
        cleaned = re.sub(r'"forbidden_forms"\s*:\s*\[[^\]]*\]', '', txt)
        if "|ΔP|" in cleaned or "abs(ΔP)" in cleaned:
            errors.append(f"[E-FORMULA-ABS] {fp.name} 出现禁用绝对值写法 |ΔP|")

    # 2. 注册表 S-15 检查
    s15 = [x for x in reg.get("entries", []) if x.get("id") == "S-15"]
    if not s15 or "max(0" not in json.dumps(s15[0], ensure_ascii=False):
        errors.append("[E-REG-S15] registry.json S-15 缺少 max(0, ...) 负压单向公式")

    # 3. 36 项反事实 JSON vs Independent vs Markdown 12_ 逐项精确比对
    md12 = (pkg_dir / "12_至少36项反事实总表与分组报告.md").read_text(encoding="utf-8")
    md_rows = {}
    for line in md12.splitlines():
        m = re.match(r"^\|\s*(CF-\d{2})\s*\|([^|]+)\|([^|]+)\|([^|]+)\|([^|]+)\|([^|]+)\|([^|]+)\|", line)
        if m:
            md_rows[m.group(1)] = [m.group(i).strip() for i in range(2, 8)]

    if len(cf_rows) != 36:
        errors.append(f"[E-CF-COUNT] cf36_results.json 条数={len(cf_rows)} != 36")
    if len(md_rows) != 36:
        errors.append(f"[E-MD12-COUNT] 12_ 反事实总表行数={len(md_rows)} != 36")

    ind_cf = indep.get("cf36", {})
    for row in cf_rows:
        cid = row["cf_id"]
        po = row["primary_output"]
        if cid not in ind_cf:
            errors.append(f"[E-INDEP-MISSING] independent_results.json 缺少 {cid}")
            continue
        ir = ind_cf[cid]
        # 检查超线性区熔断
        if po["node9_v"] < 600.0:
            if po["model_valid"] is not False or po["tide_inflow_m3"] is not None or po["grades"] is not None:
                errors.append(f"[E-OOB-BREAKER] {cid} 储量 {po['node9_v']} < 600 未正确熔断")
            if ir.get("model_valid") is not False:
                errors.append(f"[E-INDEP-OOB] 独立模型 {cid} 未正确熔断")
        else:
            for k in ["node9_v", "node9_p", "tide_inflow_m3", "overflow_m3", "valley_settling_m3"]:
                if abs(po[k] - ir[k]) > 1e-6:
                    errors.append(f"[E-AB-MISMATCH] {cid} {k}: A={po[k]} vs B={ir[k]}")

        # 检查 Markdown 12_ 表格数值与 JSON 逐项一致
        if cid in md_rows:
            cols = md_rows[cid]
            # 列定义: | CF-ID | 情景 | 第9节点储量(万方) | 第9节点压头(LP) | 36h主潮(方) | 断河谷沉降(方) | 判定等级/状态 |
            md_v = float(cols[1])
            if abs(md_v - po["node9_v"]) > 1e-3:
                errors.append(f"[E-MD-JSON-V] {cid} 文档储量={md_v} vs JSON={po['node9_v']}")
            if po["model_valid"]:
                try:
                    md_p = float(cols[2])
                    md_tide = float(cols[3])
                    md_vs = float(cols[4])
                except ValueError:
                    errors.append(f"[E-MD-JSON-TYPE] {cid} JSON 标称有效但文档标示熔断/非数值: {cols[2:5]}")
                else:
                    if po["node9_p"] is not None and abs(md_p - po["node9_p"]) > 1e-3:
                        errors.append(f"[E-MD-JSON-P] {cid} 文档压头={md_p} vs JSON={po['node9_p']}")
                    if po["tide_inflow_m3"] is not None and abs(md_tide - po["tide_inflow_m3"]) > 0.2:
                        errors.append(f"[E-MD-JSON-TIDE] {cid} 文档主潮={md_tide} vs JSON={po['tide_inflow_m3']}")
                    if po["valley_settling_m3"] is not None and abs(md_vs - po["valley_settling_m3"]) > 0.2:
                        errors.append(f"[E-MD-JSON-VS] {cid} 文档谷沉={md_vs} vs JSON={po['valley_settling_m3']}")
            else:
                if "熔断" not in cols[2] or "熔断" not in cols[3] or "熔断" not in cols[4]:
                    errors.append(f"[E-MD-OOB-DISGUISE] {cid} 在文档中未标示熔断")

    # 4. 检查作者终裁单 25 项空白 / 0 项勾选
    signoff_txt = (pkg_dir / "29_风险登记、未决事项与作者终裁单.md").read_text(encoding="utf-8")
    blank = len(re.findall(r"^- \[ \]", signoff_txt, flags=re.MULTILINE))
    checked = len(re.findall(r"^- \[[xX]\]", signoff_txt, flags=re.MULTILINE))
    if blank != 25 or checked != 0:
        errors.append(f"[E-SIGNOFF] 29_ 终裁单勾选状态异常: blank={blank}, checked={checked}")


    # 5. 检查 21_ 覆盖全部 11 名关键人物，且 17_/18_/19_/20_ 均含至少 12 个规划节点
    t21 = (pkg_dir / "21_人物逐阶段知情矩阵与证据链.md").read_text(encoding="utf-8")
    for ch in ["沈梦天", "温见微", "周小满", "许知微", "苏泠", "曲红袖", "老石叔", "陆闻", "张平", "林岳", "顾衡"]:
        if ch not in t21:
            errors.append(f"[E-CHAR-MISSING] 21_ 缺少关键人物: {ch}")
    for vol_f in ["17_卷二剧情阶段与关键章节因果矩阵.md", "18_卷三剧情阶段与关键章节因果矩阵.md", "19_卷四剧情阶段与关键章节因果矩阵.md", "20_卷五剧情阶段与关键章节因果矩阵.md"]:
        cnt = len(re.findall(r"^\|\s*V[2-5]-N\d{2}", (pkg_dir / vol_f).read_text(encoding="utf-8"), flags=re.MULTILINE))
        if cnt < 12:
            errors.append(f"[E-VOL-NODES] {vol_f} 规划节点数={cnt} < 12")

    return errors


def run_fault_injections():
    """路径 C 自身 5 项负向故障注入测试（验证篡改必败）"""
    cases = []
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td) / "pkg"
        shutil.copytree(BASE_DIR, tmp)

        # FI-C1: 篡改 Markdown 12_ 中 CF-13 储量 596.375 -> 592.000
        p12 = tmp / "12_至少36项反事实总表与分组报告.md"
        orig12 = p12.read_text(encoding="utf-8")
        p12.write_text(orig12.replace("| 596.375 |", "| 592.000 |", 1), encoding="utf-8")
        errs = verify_all(tmp)
        assert any("E-MD-JSON-V" in e for e in errs), f"FI-C1 failed to catch MD drift: {errs}"
        p12.write_text(orig12, encoding="utf-8")
        cases.append("FI-C1 (MD 储量篡改拦截): PASS")

        # FI-C2: 篡改 JSON 中 CF-13 伪装为 model_valid=True
        pcf = tmp / "scripts" / "cf36_results.json"
        orig_cf = pcf.read_text(encoding="utf-8")
        data = json.loads(orig_cf)
        for r in data:
            if r["cf_id"] == "CF-13":
                r["primary_output"]["model_valid"] = True
                r["primary_output"]["tide_inflow_m3"] = 32834.4
        pcf.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        errs = verify_all(tmp)
        assert any("E-OOB-BREAKER" in e for e in errs), f"FI-C2 failed to catch OOB disguise: {errs}"
        pcf.write_text(orig_cf, encoding="utf-8")
        cases.append("FI-C2 (CF-13 越界伪装有效拦截): PASS")

        # FI-C3: 在 25_ 中重新注入 |ΔP|
        p25 = tmp / "25_工程后台规则与正文可表达信息分层.md"
        orig25 = p25.read_text(encoding="utf-8")
        p25.write_text(orig25 + "\n错误测试公式: 4200 + 1400 × |ΔP|\n", encoding="utf-8")
        errs = verify_all(tmp)
        assert any("E-FORMULA-ABS" in e for e in errs), f"FI-C3 failed to catch |ΔP|: {errs}"
        p25.write_text(orig25, encoding="utf-8")
        cases.append("FI-C3 (|ΔP| 绝对值公式回归拦截): PASS")

        # FI-C4: 勾选 29_ 任意一项作者终裁单
        p29 = tmp / "29_风险登记、未决事项与作者终裁单.md"
        orig29 = p29.read_text(encoding="utf-8")
        p29.write_text(orig29.replace("- [ ]", "- [x]", 1), encoding="utf-8")
        errs = verify_all(tmp)
        assert any("E-SIGNOFF" in e for e in errs), f"FI-C4 failed to catch signoff tick: {errs}"
        p29.write_text(orig29, encoding="utf-8")
        cases.append("FI-C4 (作者终裁单代勾拦截): PASS")

        # FI-C5: 篡改 independent_results.json 制造路径 A/B 差异
        pind = tmp / "scripts" / "independent_results.json"
        orig_ind = pind.read_text(encoding="utf-8")
        idata = json.loads(orig_ind)
        idata["cf36"]["CF-01"]["tide_inflow_m3"] = 9999.0
        pind.write_text(json.dumps(idata, ensure_ascii=False, indent=2), encoding="utf-8")
        errs = verify_all(tmp)
        assert any("E-AB-MISMATCH" in e for e in errs), f"FI-C5 failed to catch A/B diff: {errs}"
        pind.write_text(orig_ind, encoding="utf-8")
        cases.append("FI-C5 (路径 A/B 反事实差异拦截): PASS")

    return cases


def main():
    errs = verify_all(BASE_DIR)
    if errs:
        for e in errs:
            print("ERROR:", e)
        raise SystemExit(1)
    cases = run_fault_injections()
    print(f"ALL PATH-C DOC/CONFIG/JSON CROSS-CHECKS & {len(cases)} FAULT INJECTIONS PASSED.")


if __name__ == "__main__":
    main()
