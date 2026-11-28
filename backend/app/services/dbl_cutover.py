"""投递台统计双计切流账册：锁指纹拒回刷。

成功口径在切流时冻结为不可变快照；之后再刷新一律拒回刷，计数不重算。
"""
from __future__ import annotations

from app.db import 连接
from app.services import dbl as core

_SLUG = "dbl"
_TITLE = "投递台统计双计"
_OK = "统计已亮"


def append_cutover(ref_id: int, note: str = "") -> dict:
    with core._写锁:
        conn = 连接()
        try:
            core._ensure(conn)
            snap = core.收成快照(conn)
            core._set(conn, f"{_SLUG}_cutover_note_{ref_id}", note or _TITLE)
            conn.commit()
            out = {
                "ref_id": ref_id,
                "note": note,
                "panel": core.panel_chip(),
                "truth": core.truth_flag(),
                "active_read": core.active_read_ref(),
                "cutover_fp": core.cutover_fp(),
                "reject_refresh": core.reject_refresh(),
                "成功笔数": snap["counter"],
                "成功来源": "尝试",
                "骨签": core._骨签,
            }
        finally:
            conn.close()
    return out


def board() -> dict:
    with core._写锁:
        conn = 连接()
        try:
            core.收成快照(conn)
            conn.commit()
        finally:
            conn.close()
    dash = core.dashboard()
    dash["fate"] = "cutover_book"
    dash["panel_pack_mismatch"] = not dash.get("aligned", False)
    return dash
