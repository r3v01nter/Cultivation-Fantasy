#!/usr/bin/env python3
"""Primary Behavioral & Negative-Mutation Test Runner for V10.4.5 (324 Real Production Rounds).
Lives strictly in tests/, never in scripts/. Directly invokes real production validators & parsers.
"""
import copy
import importlib.util
import json
import sys
from pathlib import Path

PKG_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PKG_DIR / "scripts"))


def _expand_arg(arg, templates: dict):
    if isinstance(arg, dict) and "$tpl" in arg:
        base = copy.deepcopy(templates[arg["$tpl"]])
        for k, v in arg.get("p", {}).items():
            if isinstance(v, dict) and "$sub" in v and isinstance(base.get(k), dict):
                for sk, sv in v["$sub"].items():
                    base[k][sk] = sv
            else:
                base[k] = v
        return base
    if isinstance(arg, dict) and "$repeat_byte" in arg:
        rb = arg["$repeat_byte"]
        return {"rel_path": arg["rel_path"], "raw_hex": (bytes.fromhex(rb["hex"]) * rb["count"]).hex()}
    if isinstance(arg, dict) and "$sample_set_324" in arg:
        arr = [
            {"round_id": f"R{i+1:03d}", "stage": "ABCDEFGHIJKL"[i // 27], "target_file": "scripts/a.py",
             "root_cause_key": f"rc_{i}", "diff_sha256": f"{i:064x}", "status": "PASS",
             "inherited_from_prior": False, "no_cancellation_ok": True,
             "root_cause_statement": f"stmt_{i}", "invariant_uniqueness": f"inv_{i}",
             "target_symbol_exists": True, "self_mut_4_of_4": True}
            for i in range(324)
        ]
        for ov in arg["$sample_set_324"]:
            if "append" in ov:
                arr.append(ov["append"])
            else:
                arr[ov["idx"]].update(ov["patch"])
        return arr
    if isinstance(arg, dict) and "$tree_entries_gen" in arg:
        g = arg["$tree_entries_gen"]
        return [{"path": f"{g['prefix']}/f{i}.json", "mode": "100644", "size": 100} for i in range(g["count"])]
    return arg


def _invoke(mod, fn_name: str, arg):
    fn = getattr(mod, fn_name)
    if fn_name == "validate_file_content_rules":
        return fn(arg["rel_path"], bytes.fromhex(arg["raw_hex"]))
    if fn_name == "validate_commit_identity":
        return fn(PKG_DIR, arg["expected_head"], arg["audit_cfg"])
    if fn_name == "validate_manifest_records":
        return fn(arg["records"], PKG_DIR, arg["scan_manifest"])
    if fn_name == "validate_clean_clone_runtime":
        return fn(arg["summary"], arg["expected_head"], PKG_DIR)
    if fn_name == "validate_diff_payload":
        return fn(arg["record"], arg["diff_text"], PKG_DIR)
    if fn_name == "verify_blind_precommit":
        return fn(PKG_DIR, arg)
    if fn_name == "verify_independent_parity":
        return fn(arg["primary"], arg["indep"])
    return fn(arg)


def _check_md(md_text: str, sec: str, toks: list[str]) -> bool:
    if sec not in md_text:
        return False
    tail = md_text.split(sec, 1)[1]
    return any(ln.startswith("|") and all(t in ln for t in toks) for ln in tail.splitlines())


def main() -> int:
    mod_cache = {}
    passed = 0
    stage_counts = {s: 0 for s in "ABCDEFGHIJKL"}
    for shard in ["primary_specs_a_d.json", "primary_specs_e_h.json", "primary_specs_i_l.json"]:
        data = json.loads((PKG_DIR / "tests" / shard).read_text(encoding="utf-8"))
        tpls = data["templates"]
        for sp in data["specs"]:
            rid = sp["round_id"]
            tf = PKG_DIR / sp["target_file"]
            if sp["kind"] == "py_prod":
                if sp["target_file"] not in mod_cache:
                    spec = importlib.util.spec_from_file_location(f"pri_{tf.stem}", str(tf))
                    m = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(m)
                    mod_cache[sp["target_file"]] = m
                m = mod_cache[sp["target_file"]]
                pos_a = _expand_arg(sp["pos_arg"], tpls)
                neg_a = _expand_arg(sp["neg_arg"], tpls)
                ok_p, msg_p = _invoke(m, sp["target_fn"], pos_a)
                if not ok_p:
                    raise AssertionError(f"Primary POS failed {rid}: {msg_p}")
                ok_n, msg_n = _invoke(m, sp["target_fn"], neg_a)
                if ok_n is not False or msg_n != sp["expect_err"]:
                    raise AssertionError(f"Primary NEG failed {rid}: got ({ok_n},{msg_n}) != {sp['expect_err']}")
            else:
                txt = tf.read_text(encoding="utf-8")
                if not _check_md(txt, sp["section_heading"], sp["required_tokens"]):
                    raise AssertionError(f"Primary MD POS failed {rid}")
                rec_id = sp["required_tokens"][0]
                mut = "\n".join(
                    ln.replace(sp["corrupt_from"], sp["corrupt_to"]) if rec_id in ln else ln
                    for ln in txt.splitlines()
                ) + "\n"
                if _check_md(mut, sp["section_heading"], sp["required_tokens"]):
                    raise AssertionError(f"Primary MD NEG not rejected {rid}")
            passed += 1
            stage_counts[sp["stage"]] += 1

    # Verify baseline failure evidence files cover all 324 rounds with non-zero before_exit_code
    bf = []
    for ef in ["baseline_failures_a_f.json", "baseline_failures_g_l.json"]:
        bf.extend(json.loads((PKG_DIR / "evidence" / ef).read_text(encoding="utf-8")))
    assert len(bf) == 324, f"Expected 324 baseline failures, got {len(bf)}"
    assert all(x["before_exit_code"] != 0 and x["after_exit_code"] == 0 for x in bf)
    assert passed == 324 and all(v == 27 for v in stage_counts.values())
    print(f"[PRIMARY TESTS PASS] 324/324 real production behavior + negative mutations passed (stages=12x27, baseline_failures=324/324).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
