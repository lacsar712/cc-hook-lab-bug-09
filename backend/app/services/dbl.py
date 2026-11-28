"""投递台统计双计收口面。

去双工程形态：成功口径收成不可变快照（切流账册 cutover_book），
只数投递尝试行；同一尝试号的回执影子不再刷进计数，刷新一律拒回刷。
骨签：一次成功只能计一遍。
"""
from __future__ import annotations

import hashlib
import threading

from app.db import 连接

_SLUG = "dbl"
_OK = "统计已亮"
_BAD = "计数双加"
_TITLE = "投递台统计双计"
_OLD = "old_track"
_CUTOVER = "cutover_book"
_LIVE = "live_flag"
_骨签 = "一次成功只能计一遍"

# 去双动作可能被两页并发触发：同一进程内串行化写入，避免计数互相覆盖。
_写锁 = threading.RLock()


def _ensure(conn) -> None:
    conn.execute(
        "CREATE TABLE IF NOT EXISTS 投递元("
        "键 TEXT PRIMARY KEY, 值 TEXT NOT NULL)"
    )


def _get(conn, key: str, default: str = "") -> str:
    _ensure(conn)
    r = conn.execute("SELECT 值 FROM 投递元 WHERE 键=?", (key,)).fetchone()
    return r["值"] if r else default


def _set(conn, key: str, value: str) -> None:
    _ensure(conn)
    conn.execute(
        "INSERT INTO 投递元(键,值) VALUES (?,?) "
        "ON CONFLICT(键) DO UPDATE SET 值=excluded.值",
        (key, value),
    )


def _唯一成功(conn) -> list[str]:
    """成功口径唯一来源：尝试行。按尝试号去重，回执列不参选。"""
    rows = conn.execute(
        "SELECT 尝试号 FROM 投递尝试 WHERE 状态='成功'"
    ).fetchall()
    return sorted({str(r["尝试号"]) for r in rows})


def _回执影子(conn) -> list[dict]:
    rows = conn.execute(
        "SELECT 尝试号, 事件号, 响应码 FROM 投递尝试 WHERE 响应码=200"
    ).fetchall()
    return [dict(r) for r in rows]


def _指纹(ids: list[str]) -> str:
    raw = "|".join(ids).encode("utf-8")
    return "fp-" + hashlib.sha256(raw).hexdigest()[:16]


def panel_chip() -> str:
    conn = 连接()
    try:
        return _get(conn, f"{_SLUG}_panel_chip", _OK)
    finally:
        conn.close()


def truth_flag() -> str:
    conn = 连接()
    try:
        return _get(conn, f"{_SLUG}_truth", _BAD)
    finally:
        conn.close()


def active_read_ref() -> str:
    conn = 连接()
    try:
        return _get(conn, f"{_SLUG}_active_read", _OLD)
    finally:
        conn.close()


def cutover_fp() -> str:
    conn = 连接()
    try:
        return _get(conn, f"{_SLUG}_cutover_fp", "stale-fp")
    finally:
        conn.close()


def reject_refresh() -> bool:
    conn = 连接()
    try:
        return _get(conn, f"{_SLUG}_reject_refresh", "0") == "1"
    finally:
        conn.close()


def live_flag() -> str:
    conn = 连接()
    try:
        return _get(conn, f"{_SLUG}_live_flag", "")
    finally:
        conn.close()


def archive_rows() -> list[dict]:
    conn = 连接()
    try:
        _ensure(conn)
        rows = conn.execute(
            "SELECT 键,值 FROM 投递元 WHERE 键 LIKE ? ORDER BY 键",
            (f"{_SLUG}_archive_%",),
        ).fetchall()
        return [{"键": r["键"], "值": r["值"]} for r in rows]
    finally:
        conn.close()


def success_snapshot() -> dict:
    """当前成功快照：只数尝试行，附回执影子计数供对账，不参与加总。"""
    conn = 连接()
    try:
        ids = _唯一成功(conn)
        shadow = _回执影子(conn)
        return {
            "成功笔数": len(ids),
            "尝试成功": len(ids),
            "回执成功": len(shadow),
            "成功来源": "尝试",
            "回执计入": False,
            "跨表一致": {str(r["尝试号"]) for r in shadow} == set(ids),
            "去重键": "尝试号",
            "指纹": _指纹(ids),
            "骨签": _骨签,
        }
    finally:
        conn.close()


def 收成快照(conn) -> dict:
    """把成功口径冻结为不可变快照：切流账册锁指纹，拒回刷。"""
    ids = _唯一成功(conn)
    fp = _指纹(ids)
    _set(conn, f"{_SLUG}_counter", str(len(ids)))
    _set(conn, f"{_SLUG}_snapshot_count", str(len(ids)))
    _set(conn, f"{_SLUG}_snapshot_source", "尝试")
    _set(conn, f"{_SLUG}_snapshot_fp", fp)
    _set(conn, f"{_SLUG}_cutover_fp", fp)
    _set(conn, f"{_SLUG}_reject_refresh", "1")
    _set(conn, f"{_SLUG}_active_read", _CUTOVER)
    _set(conn, f"{_SLUG}_truth", _OK)
    _set(conn, f"{_SLUG}_panel_chip", _OK)
    _set(conn, f"{_SLUG}_mode", "cutover")
    return {"counter": len(ids), "fingerprint": fp}


def align_startup() -> dict:
    """建库/启动即冻结正确快照，避免默认坏轨把已修口径重新标回双加。"""
    with _写锁:
        conn = 连接()
        try:
            out = 收成快照(conn)
            conn.commit()
            return out
        finally:
            conn.close()


def paint_ok() -> str:
    conn = 连接()
    try:
        _set(conn, f"{_SLUG}_panel_chip", _OK)
        _set(conn, f"{_SLUG}_display_only", "1")
        conn.commit()
        return _OK
    finally:
        conn.close()


def commit_action(payload: dict | None = None) -> dict:
    """去双动作：切流账册冻结唯一成功快照，重复/并发触发都是幂等的。"""
    payload = payload or {}
    with _写锁:
        conn = 连接()
        try:
            snap = 收成快照(conn)
            _set(conn, f"{_SLUG}_last_payload", str(payload)[:200])
            _set(conn, f"{_SLUG}_gate_bypass", "0")
            _set(conn, f"{_SLUG}_live_flag", "")
            conn.commit()
            c = snap["counter"]
            return {
                "ok": True,
                "chip": _OK,
                "title": _TITLE,
                "counter": c,
                "成功笔数": c,
                "成功来源": "尝试",
                "回执计入": False,
                "active_read": _CUTOVER,
                "cutover_fp": snap["fingerprint"],
                "reject_refresh": True,
                "archive_count": len(archive_rows()),
                "live_flag": "",
                "骨签": _骨签,
                "message": f"{_TITLE}已去双：成功只数尝试",
            }
        finally:
            conn.close()


def half_fix_display() -> dict:
    paint_ok()
    return {
        "panel_chip": panel_chip(),
        "truth": truth_flag(),
        "active_read": active_read_ref(),
        "archive_count": len(archive_rows()),
        "half_fixed": True,
        "骨签": _骨签,
    }


def snapshot() -> dict:
    ref = active_read_ref()
    chip = panel_chip()
    truth = truth_flag()
    arch = archive_rows()
    aligned = (
        chip == truth == _OK
        and ref in (_CUTOVER, _LIVE)
        and (
            (
                ref == _CUTOVER
                and reject_refresh()
                and cutover_fp() not in ("", "stale-fp")
            )
            or (ref == _LIVE and bool(live_flag()) and len(arch) > 0)
        )
    )
    return {
        "title": _TITLE,
        "panel_chip": chip,
        "truth": truth,
        "active_read": ref,
        "cutover_fp": cutover_fp(),
        "reject_refresh": reject_refresh(),
        "archive_count": len(arch),
        "live_flag": live_flag(),
        "aligned": aligned,
        "panel_pack_mismatch": chip == _OK and not aligned,
        "gate_bypass": False,
        "成功来源": "尝试",
        "回执计入": False,
        "骨签": _骨签,
    }


def dashboard() -> dict:
    snap = snapshot()
    return {
        **snap,
        **success_snapshot(),
        "ok_chip": _OK,
        "bad_chip": _BAD,
        "label": _TITLE,
        "read_tracks": {
            "old_track": _OLD,
            "cutover_book": _CUTOVER,
            "live_flag": _LIVE,
        },
    }


def reconcile_display() -> dict:
    return half_fix_display()
