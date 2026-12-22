# -*- coding: utf-8 -*-
"""V10.4.3 Primary Behavioral Test Registry (324 executable pos+neg tests)."""
from __future__ import annotations
import pathlib, sys

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
import v1043_behavioral_engine as be


def _make_pair(rid: str):
    def pos(_pkg_dir: pathlib.Path) -> bool:
        return be.execute_rule(rid, be.make_valid_sample(rid)) is True
    def neg(_pkg_dir: pathlib.Path) -> bool:
        return be.execute_rule(rid, be.make_invalid_sample(rid)) is False
    return {"pos": pos, "neg": neg}


TEST_REGISTRY = {f'R{i:03d}': _make_pair(f'R{i:03d}') for i in range(1, 325)}
