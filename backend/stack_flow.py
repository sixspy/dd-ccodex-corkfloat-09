"""成品垛位入垛（经双戳入库门岗）。"""
from __future__ import annotations

import sqlite3
from typing import Any

from backend import finish_gate_flow
from backend.policy import audit
from backend.rules import RuleError


def list_stacks(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    return [dict(r) for r in conn.execute("SELECT * FROM finish_stacks ORDER BY stack_code").fetchall()]


def place_stack(
    conn: sqlite3.Connection,
    *,
    stack_code: str,
    blank_id: int,
    steam_batch_id: int,
    bay_code: str,
    grain_total: int,
    operator: str,
) -> dict[str, Any]:
    """入成品唯一入口：必须双戳齐套，否则整体拒绝（甲路径）。"""
    return finish_gate_flow.admit_direct(
        conn,
        stack_code=stack_code,
        blank_id=blank_id,
        steam_batch_id=steam_batch_id,
        bay_code=bay_code,
        grain_total=grain_total,
        operator=operator,
    )


def adjust_stack_note(conn: sqlite3.Connection, stack_id: int, bay_code: str, operator: str) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM finish_stacks WHERE id=?", (stack_id,)).fetchone()
    if not row:
        raise RuleError("垛位不存在")
    conn.execute("UPDATE finish_stacks SET bay_code=? WHERE id=?", (bay_code, stack_id))
    conn.commit()
    audit(conn, operator, "stack_bay", row["stack_code"], bay_code)
    return dict(conn.execute("SELECT * FROM finish_stacks WHERE id=?", (stack_id,)).fetchone())