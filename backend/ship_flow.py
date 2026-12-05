"""出库发运扣垛粒数。"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from typing import Any

from backend.policy import audit, require_ship_from_stack
from backend.rules import RuleError


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def list_orders(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    return [dict(r) for r in conn.execute("SELECT * FROM ship_orders ORDER BY id DESC").fetchall()]


def ship_deduct(
    conn: sqlite3.Connection,
    *,
    order_code: str,
    stack_id: int,
    grains_out: int,
    customer: str,
    operator: str,
) -> dict[str, Any]:
    if grains_out <= 0:
        raise RuleError("出库粒数须大于零")
    require_ship_from_stack(conn, stack_id, grains_out)
    dup = conn.execute("SELECT id FROM ship_orders WHERE order_code=?", (order_code,)).fetchone()
    if dup:
        raise RuleError("出库单号重复")
    stack = conn.execute("SELECT * FROM finish_stacks WHERE id=?", (stack_id,)).fetchone()
    new_remain = int(stack["grain_remain"]) - grains_out
    conn.execute(
        """
        INSERT INTO ship_orders(order_code, stack_id, grains_out, customer, status, created_at, operator)
        VALUES(?,?,?,?, '已扣垛', ?, ?)
        """,
        (order_code, stack_id, grains_out, customer, _now(), operator),
    )
    status = "在垛" if new_remain > 0 else "已空"
    conn.execute(
        "UPDATE finish_stacks SET grain_remain=?, status=? WHERE id=?",
        (new_remain, status, stack_id),
    )
    if new_remain == 0:
        conn.execute(
            "UPDATE cork_blanks SET status='已发运' WHERE id=?",
            (stack["blank_id"],),
        )
    conn.commit()
    audit(conn, operator, "ship_deduct", order_code, f"-{grains_out}粒→{customer}")
    return dict(conn.execute("SELECT * FROM ship_orders WHERE order_code=?", (order_code,)).fetchone())