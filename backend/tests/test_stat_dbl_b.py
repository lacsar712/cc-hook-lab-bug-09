"""失败测乙：首页对账把回执影子误标成另一次成功（次红）。

尝试表与回执表跨表核对：同一尝试号只能计一遍，回执是只读影子。
先见红（成功笔数=2），修后为 1。
"""
from __future__ import annotations

import tempfile
from pathlib import Path

import pytest


def _新库(monkeypatch):
    import app.db as db

    tmp = Path(tempfile.mkdtemp())
    monkeypatch.setattr(db, "数据目录", tmp)
    monkeypatch.setattr(db, "库路径", tmp / "投递台.db")
    from app import seed

    seed.初始化库()
    return tmp


def test_回执影子不另计(monkeypatch):
    _新库(monkeypatch)
    from app.services import 签名目录

    o = 签名目录.概览()
    rows = 签名目录.投递列表()
    尝试成功 = [r for r in rows if r["状态"] == "成功"]
    回执 = [r for r in rows if int(r["响应码"] or 0) == 200]

    assert len(尝试成功) == 1
    assert len(回执) == 1
    # 跨表看：回执与尝试是同一行同一尝试号，不是第二笔成功
    assert {r["尝试号"] for r in 回执} == {r["尝试号"] for r in 尝试成功}
    assert o["成功笔数"] == len(尝试成功) == 1
    assert o["成功笔数"] != len(尝试成功) + len(回执), "回执影子被另加了一遍"
    assert o["成功来源"] == "尝试"
    assert o["回执计入"] is False
    assert o["跨表一致"] is True
    assert o["骨签"] == "一次成功只能计一遍"

    # 展示灯不得假绿：真相紧跟真实加总
    b = 签名目录.dbl_齐套灯()
    assert b["真相"] == "统计已亮"
    assert b["对齐实值"] is True
    assert b["panel_pack_mismatch"] is False
