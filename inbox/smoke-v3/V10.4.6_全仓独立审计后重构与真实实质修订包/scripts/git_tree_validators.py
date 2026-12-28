#!/usr/bin/env python3
"""V10.4.6 Stage A: Fail-closed Git Tree, path, encoding & security validators."""
from __future__ import annotations

from typing import Any
from v1046_common import VERSION, require_bool, require_finite_float, require_int, require_key, require_list, require_str


def validate_git_tree_entry(state: dict[str, Any]) -> tuple[bool, str]:
    """Fail-closed contract validator (populated by real production rounds)."""
    if not isinstance(state, dict):
        return False, "INVALID_STATE_TYPE"
    p = require_str(state, 'path')
    if '\\' in p: return False, 'GT_BACKSLASH'
    if p.startswith('/'): return False, 'GT_ABS_PATH'
    if '..' in p.split('/'): return False, 'GT_TRAVERSAL'
    if '.' in p.split('/'): return False, 'GT_DOT_SEG'
    if '//' in p: return False, 'GT_DBL_SLASH'
    if p.endswith('/'): return False, 'GT_TRAIL_SLASH'
    if any(seg.split('.')[0].upper() in {'CON','PRN','AUX','NUL','COM1','LPT1'} for seg in p.split('/')): return False, 'GT_WIN_RES'
    if any(seg.endswith((' ', '.')) for seg in p.split('/')): return False, 'GT_WIN_TRAIL'
    if any(ord(c) < 32 or ord(c) == 127 for c in p): return False, 'GT_CTRL_CHAR'
    if any(c in '<>:"|?*' for c in p): return False, 'GT_WIN_CHAR'
    if '.git' in p.split('/'): return False, 'GT_GIT_INJ'
    mode = require_str(state, 'mode')
    if mode == '120000': return False, 'GT_SYMLINK'
    if mode == '160000': return False, 'GT_SUBMOD'
    if mode not in {'100644', '100755'}: return False, 'GT_BAD_MODE'
    sz = require_int(state, 'size')
    if sz < 0: return False, 'GT_NEG_SIZE'
    if sz > 61440: return False, 'GT_GT_60KB'
    if require_bool(state, 'has_bom'): return False, 'GT_UTF8_BOM'
    if require_bool(state, 'has_crlf'): return False, 'GT_CRLF'
    if not require_bool(state, 'ends_with_lf'): return False, 'GT_NO_EOF_LF'
    if require_bool(state, 'has_nul_byte'): return False, 'GT_NUL_BYTE'
    if not require_bool(state, 'utf8_valid'): return False, 'GT_BAD_UTF8'
    bsha = require_str(state, 'blob_sha1')
    if len(bsha) != 40 or any(c not in '0123456789abcdef' for c in bsha): return False, 'GT_BAD_SHA1'
    if require_bool(state, 'case_collision'): return False, 'GT_CASE_COL'
    if require_bool(state, 'duplicate_path'): return False, 'GT_DUP_PATH'
    if '__pycache__' in p.split('/') or p.endswith('.pyc'): return False, 'GT_PYCACHE'
    if p.lower().endswith(('.zip', '.tar', '.gz', '.7z')): return False, 'GT_ZIP_REJECT'
    if len(p.encode('utf-8')) > 240: return False, 'GT_PATH_LONG'
    return True, "OK"
