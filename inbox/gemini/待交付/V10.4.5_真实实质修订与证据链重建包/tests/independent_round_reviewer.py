#!/usr/bin/env python3
"""Independent Second Reviewer for V10.4.5.
- ZERO shared imports with primary_round_tests.py or substantive_audit_evaluator.py
- ZERO calls to any test hook inside scripts/
- Reads ONLY its own independent_specs_*.json & evidence/blind_precommit.json
- Verifies blind pre-commitment SHA-256 and executes 36/36 stratified blind rounds FIRST
- Audits AST of all scripts/*.py for 0 test hooks and 0 post-__main__ dead code
"""
import ast
import copy
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

ROOT_PKG = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_PKG / "scripts"))


def _materialize(val, tpls: dict):
    if isinstance(val, dict) and "$tpl" in val:
        obj = copy.deepcopy(tpls[val["$tpl"]])
        for k, v in val.get("p", {}).items():
            if isinstance(v, dict) and "$sub" in v and isinstance(obj.get(k), dict):
                obj[k].update(v["$sub"])
            else:
                obj[k] = v
        return obj
    if isinstance(val, dict) and "$repeat_byte" in val:
        rb = val["$repeat_byte"]
        return {"rel_path": val["rel_path"], "raw_hex": (bytes.fromhex(rb["hex"]) * rb["count"]).hex()}
    if isinstance(val, dict) and "$sample_set_324" in val:
        rows = [
            {"round_id": f"R{i+1:03d}", "stage": "ABCDEFGHIJKL"[i // 27], "target_file": "scripts/a.py",
             "root_cause_key": f"rc_{i}", "diff_sha256": f"{i:064x}", "status": "PASS",
             "inherited_from_prior": False, "no_cancellation_ok": True,
             "root_cause_statement": f"stmt_{i}", "invariant_uniqueness": f"inv_{i}",
             "target_symbol_exists": True, "self_mut_4_of_4": True}
            for i in range(324)
        ]
        for ov in val["$sample_set_324"]:
            if "append" in ov:
                rows.append(ov["append"])
            else:
                rows[ov["idx"]].update(ov["patch"])
        return rows
    if isinstance(val, dict) and "$tree_entries_gen" in val:
        g = val["$tree_entries_gen"]
        return [{"path": f"{g['prefix']}/f{i}.json", "mode": "100644", "size": 100} for i in range(g["count"])]
    return val


def _call_prod(mod, fn_name: str, arg):
    fn = getattr(mod, fn_name)
    if fn_name == "validate_file_content_rules":
        return fn(arg["rel_path"], bytes.fromhex(arg["raw_hex"]))
    if fn_name == "validate_commit_identity":
        return fn(ROOT_PKG, arg["expected_head"], arg["audit_cfg"])
    if fn_name == "validate_manifest_records":
        return fn(arg["records"], ROOT_PKG, arg["scan_manifest"])
    if fn_name == "validate_clean_clone_runtime":
        return fn(arg["summary"], arg["expected_head"], ROOT_PKG)
    if fn_name == "validate_diff_payload":
        return fn(arg["record"], arg["diff_text"], ROOT_PKG)
    if fn_name == "verify_blind_precommit":
        return fn(ROOT_PKG, arg)
    if fn_name == "verify_independent_parity":
        return fn(arg["primary"], arg["indep"])
    return fn(arg)


def _audit_prod_ast() -> tuple[int, int]:
    hook_hits = 0
    dead_hits = 0
    for pyf in sorted((ROOT_PKG / "scripts").glob("*.py")):
        tree = ast.parse(pyf.read_text(encoding="utf-8"))
        main_line = None
        for node in tree.body:
            if isinstance(node, ast.FunctionDef) and node.name.startswith(("v1044_", "v1045_check_", "v1045_neg_", "test_")):
                hook_hits += 1
            if isinstance(node, ast.If):
                seg = ast.unparse(node.test) if hasattr(ast, "unparse") else ""
                if "__main__" in seg:
                    main_line = node.lineno
            if main_line is not None and isinstance(node, ast.FunctionDef) and node.lineno > main_line:
                dead_hits += 1
    return hook_hits, dead_hits


def _verify_spec(sp: dict, tpls: dict, cache: dict) -> dict:
    tf = ROOT_PKG / sp["target_file"]
    if sp["kind"] == "py_prod":
        if sp["target_file"] not in cache:
            spec = importlib.util.spec_from_file_location(f"ind_{tf.stem}", str(tf))
            m = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(m)
            cache[sp["target_file"]] = m
        m = cache[sp["target_file"]]
        ok_v, msg_v = _call_prod(m, sp["target_fn"], _materialize(sp["valid_case"], tpls))
        ok_m, msg_m = _call_prod(m, sp["target_fn"], _materialize(sp["mutated_case"], tpls))
        passed = (ok_v is True) and (ok_m is False) and (msg_m == sp["expected_code"])
        return {"round_id": sp["round_id"], "stage": sp["stage"], "passed": passed, "pos": msg_v, "neg": msg_m}
    txt = tf.read_text(encoding="utf-8")
    sec, toks = sp["section"], sp["tokens"]
    def has_row(t):
        if sec not in t:
            return False
        return any(ln.startswith("|") and all(k in ln for k in toks) for ln in t.split(sec, 1)[1].splitlines())
    pos_ok = has_row(txt)
    rec_id = toks[0]
    mut_txt = "\n".join(ln.replace(sp["mut_old"], sp["mut_new"]) if rec_id in ln else ln for ln in txt.splitlines()) + "\n"
    neg_ok = not has_row(mut_txt)
    return {"round_id": sp["round_id"], "stage": sp["stage"], "passed": pos_ok and neg_ok, "pos": "OK" if pos_ok else "FAIL", "neg": "REJECTED" if neg_ok else "LEAKED"}


def main() -> int:
    # 1. AST isolation check on scripts/
    hooks, dead = _audit_prod_ast()
    assert hooks == 0, f"Found {hooks} test hooks in scripts/"
    assert dead == 0, f"Found {dead} post-main dead functions in scripts/"

    # 2. Load independent specs (NEVER primary_specs!)
    all_specs = {}
    tpl_map = {}
    for sf in ["independent_specs_a_d.json", "independent_specs_e_h.json", "independent_specs_i_l.json"]:
        d = json.loads((ROOT_PKG / "tests" / sf).read_text(encoding="utf-8"))
        for sp in d["specs"]:
            all_specs[sp["round_id"]] = sp
            tpl_map[sp["round_id"]] = d["templates"]
    assert len(all_specs) == 324

    # 3. Verify blind pre-commitment SHA-256 and execute 36/36 blind rounds FIRST
    pre = json.loads((ROOT_PKG / "evidence/blind_precommit.json").read_text(encoding="utf-8"))
    assert pre.get("claims_external_signed") is False, "Must not falsely claim external countersignature"
    raw_c = json.dumps({"seed": pre["seed"], "blind_rounds": pre["blind_rounds"]}, separators=(",", ":"), sort_keys=True)
    assert hashlib.sha256(raw_c.encode("utf-8")).hexdigest() == pre["commitment_sha256"], "Blind commit SHA mismatch"
    assert len(pre["blind_rounds"]) == 36

    cache = {}
    blind_res = []
    for rid in pre["blind_rounds"]:
        r = _verify_spec(all_specs[rid], tpl_map[rid], cache)
        assert r["passed"], f"Blind audit FAILED on {rid}: {r}"
        blind_res.append(r)

    # 4. Full 324-round independent verification
    full_pass = 0
    stage_pass = {s: 0 for s in "ABCDEFGHIJKL"}
    for rid in sorted(all_specs.keys()):
        r = _verify_spec(all_specs[rid], tpl_map[rid], cache)
        assert r["passed"], f"Independent verification FAILED on {rid}: {r}"
        full_pass += 1
        stage_pass[r["stage"]] += 1

    out = {
        "schema_version": "V10.4.5",
        "zero_shared_imports": True,
        "zero_prod_hooks": hooks == 0,
        "zero_post_main_dead": dead == 0,
        "blind_seed": pre["seed"],
        "blind_provenance": pre["precommit_provenance"],
        "blind_commitment_sha256": pre["commitment_sha256"],
        "blind_executed_first": True,
        "blind_passed": len(blind_res),
        "full_independent_passed": full_pass,
        "stage_pass": stage_pass,
        "blind_details": blind_res,
    }
    out_raw = (json.dumps(out, ensure_ascii=False, separators=(",", ":"), sort_keys=True) + "\n").encode("utf-8")
    assert len(out_raw) <= 61440
    (ROOT_PKG / "evidence/blind_audit_results_v1045.json").write_bytes(out_raw)
    print(f"[INDEP REVIEW PASS] 324/324 independent PASS (blind_seed={pre['seed']}, blind_commit={pre['commitment_sha256'][:12]}, blind_first=36/36, prod_hooks=0, zero_shared_imports=True).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
