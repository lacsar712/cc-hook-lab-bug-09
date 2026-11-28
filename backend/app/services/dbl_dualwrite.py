"""投递台统计双计双写两轨：旧轨归档只读，首页改读只数尝试的新轨。

多出来的那一遍（回执影子）编入只读归档；首页只读尝试即可，不必再双写双加。
"""
from __future__ import annotations

from app.db import 连接
from app.services import dbl as core

_SLUG = "dbl"
_TITLE = "投递台统计双计"
_OK = "统计已亮"


def apply_dualwrite(note: str = "") -> dict:
    with core._写锁:
        conn = 连接()
        try:
            core._ensure(conn)
            snap = core.收成快照(conn)
            # 旧轨回执影子编入只读归档，仅供对账，不进首页计数。
            影子 = core._回执影子(conn)
            for r in 影子:
                core._set(
                    conn,
                    f"{_SLUG}_archive_{r['尝试号']}",
                    f"回执影子|{r['事件号']}|{r['响应码']}",
                )
            core._set(conn, f"{_SLUG}_dual_chip", _OK)
            core._set(conn, f"{_SLUG}_dual_note", note or _TITLE)
            core._set(conn, f"{_SLUG}_live_flag", "live")
            core._set(conn, f"{_SLUG}_active_read", core._LIVE)
            core._set(conn, f"{_SLUG}_truth", _OK)
            conn.commit()
            out = {
                "dual_chip": _OK,
                "truth": core.truth_flag(),
                "active_read": core.active_read_ref(),
                "archive_count": len(core.archive_rows()),
                "live_flag": core.live_flag(),
                "成功笔数": snap["counter"],
                "成功来源": "尝试",
                "骨签": core._骨签,
            }
        finally:
            conn.close()
    return out


def dual_board() -> dict:
    apply_dualwrite()
    dash = core.dashboard()
    return {
        "dual_chip": _OK,
        "truth": core.truth_flag(),
        "active_read": core.active_read_ref(),
        "archive": core.archive_rows(),
        "live_flag": core.live_flag(),
        "dash": dash,
        "fate": "dualwrite",
        "panel_pack_mismatch": not dash.get("aligned", False),
        "成功笔数": dash.get("成功笔数"),
        "成功来源": "尝试",
        "骨签": core._骨签,
        "title": f"{_TITLE}双写面",
    }
