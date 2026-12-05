"""成品垛位入垛。"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from typing import Any

from backend.policy import audit, require_stack_entry
from backend.rules import RuleError


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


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
    require_stack_entry(conn, blank_id)
    steam = conn.execute("SELECT * FROM steam_batches WHERE id=?", (steam_batch_id,)).fetchone()
    if not steam or not steam["closed"]:
        raise RuleError("消毒批次未结批")
    if int(steam["blank_id"]) != blank_id:
        raise RuleError("消毒批次与冲坯不一致")
    blank = conn.execute("SELECT * FROM cork_blanks WHERE id=?", (blank_id,)).fetchone()
    if grain_total > int(blank["grain_count"]):
        raise RuleError("入垛粒数超过冲坯登记粒数")
    dup = conn.execute("SELECT id FROM finish_stacks WHERE stack_code=?", (stack_code,)).fetchone()
    if dup:
        raise RuleError("垛号重复")
    conn.execute(
        """
        INSERT INTO finish_stacks(stack_code, blank_id, steam_batch_id, bay_code,
          grain_total, grain_remain, status, created_at)
        VALUES(?,?,?,?,?,?, '在垛', ?)
        """,
        (stack_code, blank_id, steam_batch_id, bay_code, grain_total, grain_total, _now()),
    )
    conn.execute("UPDATE cork_blanks SET status='在垛' WHERE id=?", (blank_id,))
    conn.commit()
    audit(conn, operator, "stack_place", stack_code, bay_code)
    return dict(conn.execute("SELECT * FROM finish_stacks WHERE stack_code=?", (stack_code,)).fetchone())


def adjust_stack_note(conn: sqlite3.Connection, stack_id: int, bay_code: str, operator: str) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM finish_stacks WHERE id=?", (stack_id,)).fetchone()
    if not row:
        raise RuleError("垛位不存在")
    conn.execute("UPDATE finish_stacks SET bay_code=? WHERE id=?", (bay_code, stack_id))
    conn.commit()
    audit(conn, operator, "stack_bay", row["stack_code"], bay_code)
    return dict(conn.execute("SELECT * FROM finish_stacks WHERE id=?", (stack_id,)).fetchone())