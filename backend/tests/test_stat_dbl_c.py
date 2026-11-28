"""争用失败测：前后两页并发刷新首页，双倍计数互相覆盖成更大的数（刷红）。

两页同时刷新首页、并同时点去双动作；成功笔数必须恒为尝试成功数，不得累加。
"""
from __future__ import annotations

import tempfile
from concurrent.futures import ThreadPoolExecutor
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


def test_并发双页刷新笔数不翻倍(monkeypatch):
    _新库(monkeypatch)
    from app.factory import create_app

    app = create_app()
    页甲, 页乙 = app.test_client(), app.test_client()
    for c in (页甲, 页乙):
        r = c.post("/api/登录", json={"账号": "admin", "密码": "123456"})
        assert r.status_code == 200

    def 刷首页(i):
        c = 页甲 if i % 2 == 0 else 页乙
        r = c.get("/api/概览")
        assert r.status_code == 200
        return r.get_json()

    with ThreadPoolExecutor(max_workers=8) as ex:
        outs = list(ex.map(刷首页, range(24)))

    counts = {o["成功笔数"] for o in outs}
    assert counts == {1}, f"并发刷新出现互相覆盖的计数 {counts}"
    assert all(o["成功笔数"] == o["尝试成功"] for o in outs)
    assert all(o["成功笔数"] <= 1 for o in outs)

    def 去双(c):
        r = c.post("/api/dbl/动作", json={"来源": "并发双页"})
        assert r.status_code == 200
        return r.get_json()

    with ThreadPoolExecutor(max_workers=4) as ex:
        acts = list(ex.map(去双, [页甲, 页乙, 页甲, 页乙]))

    # 动作不累加计数：不管点几次、并发几次，counter 都等于唯一成功笔数
    assert {a["counter"] for a in acts} <= {1}, f"去双动作把计数累加成 {[a['counter'] for a in acts]}"

    board = 页甲.get("/api/dbl/看板").get_json()
    assert board["aligned"] is True
    assert board["truth"] == "统计已亮"
    assert board["panel_pack_mismatch"] is False
    assert board["active_read"] == "cutover_book"
    assert board["reject_refresh"] is True
    assert board["cutover_fp"] not in ("", "stale-fp")
