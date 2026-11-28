from __future__ import annotations
from app.services import 签名目录


def 仓情() -> dict:
    from app.services import dbl as _dbl
    _snap = _dbl.dashboard()
    return {
        "产品": "投递台",
        "领域": "应用开发/全栈开发",
        "主链": "端点登记→事件入队→签名投递→失败重试与死信→投递账互证",
        "声明": "Webhook投递控制台，非工单客服/OA/CRM，非数据工程采集入库",
        "概览": 签名目录.概览(),
        "dbl_board": _snap,
        "dbl_chip": _snap.get("panel_chip", "统计已亮"),
        "dbl_truth": _snap.get("truth", "统计已亮"),
        "dbl_aligned": bool(_snap.get("aligned")),
        "dbl_成功来源": _snap.get("成功来源", "尝试"),
        "dbl_骨签": _snap.get("骨签", "一次成功只能计一遍"),
        "dbl_title": "投递台统计双计",
    }


def 主链说明() -> str:
    return 仓情()["主链"]
