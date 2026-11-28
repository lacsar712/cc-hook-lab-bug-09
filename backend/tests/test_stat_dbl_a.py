"""失败测甲：单次成功被算成两次（倍红）。

复现夹具键：seed 预置的 TRY-demo-01，一笔成功尝试、一条同号回执。
骨签：一次成功只能计一遍。
先见红（成功笔数=2），修后减半为 1，才准改加总。
"""
from __future__ import annotations

import tempfile
from pathlib import Path

import pytest


def _新库(monkeypatch):
    """每个用例一套独立库，避免与其他用例互相覆盖。"""
    import app.db as db

    tmp = Path(tempfile.mkdtemp())
    monkeypatch.setattr(db, "数据目录", tmp)
    monkeypatch.setattr(db, "库路径", tmp / "投递台.db")
    from app import seed

    seed.初始化库()
    return tmp


def test_单次成功只计一遍(monkeypatch):
    _新库(monkeypatch)
    from app.services import 投递, 签名目录, 入队

    src = 投递.成功来源()
    assert src["尝试成功"] == 1
    assert src["回执成功"] == 1
    assert src["回执计入"] is False
    # 骨签：一次成功只能计一遍。修前此处为 2，倍红。
    assert src["成功笔数"] == 1, f"单次成功被算成 {src['成功笔数']} 次"

    概览 = 签名目录.概览()
    assert 概览["成功笔数"] == 1
    assert 概览["成功笔数"] == 概览["尝试成功"]
    assert 概览["回执计入"] is False
    assert 概览["成功来源"] == "尝试"
    assert 概览["骨签"] == "一次成功只能计一遍"

    # 真投一笔：成功笔数只 +1，不是 +2
    前 = 投递.成功来源()["成功笔数"]
    ev = 入队.建事件({"事件类型": "invoice.paid", "端点键": "ep-partner", "载荷摘要": "dbl-a"})
    投递.投递一次(ev["事件号"])
    后 = 投递.成功来源()["成功笔数"]
    assert 后 - 前 == 1, f"单次投递使成功笔数增加 {后 - 前}"


def test_首页卡片写明来源只有尝试():
    html = (Path(__file__).resolve().parents[1] / "app/static/index.html").read_text(encoding="utf-8")
    assert "本次计入的来源只有尝试" in html
    # 页面不得再把尝试+回执二次加总写回成功笔数
    assert "if (k === '成功笔数') v =" not in html
    assert "Number(o['尝试成功'] || 0) + Number(o['回执成功']" not in html
