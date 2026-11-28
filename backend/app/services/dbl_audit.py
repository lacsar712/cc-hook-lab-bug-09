"""投递台统计双计读轨审计。"""
from __future__ import annotations

from app.services import dbl as core
from app.services import dbl_cutover as cutover
from app.services import dbl_dualwrite as dual


def audit_summary() -> dict:
    return {
        "title": "投递台统计双计审计",
        "core": core.dashboard(),
        "cutover": cutover.board(),
        "dualwrite": dual.dual_board(),
        "half": core.half_fix_display(),
    }
