"""冲坯批次登记与状态维护。"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from typing import Any

from backend.policy import audit
from backend.rules import RuleError, assert_blank_exists


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def list_blanks(conn: sqlite3.Connection, status: str | None = None) -> list[dict[str, Any]]:
    if status:
        rows = conn.execute(
            "SELECT * FROM cork_blanks WHERE status=? ORDER BY id DESC", (status,)
        ).fetchall()
    else:
        rows = conn.execute("SELECT * FROM cork_blanks ORDER BY id DESC").fetchall()
    return [dict(r) for r in rows]


def register_blank(
    conn: sqlite3.Connection,
    *,
    batch_code: str,
    forest_lot: str,
    grain_count: int,
    nominal_mm: float,
    operator: str,
    note: str = "",
    origin_year: int = 2024,
) -> dict[str, Any]:
    if grain_count <= 0:
        raise RuleError("粒数必须大于零")
    if nominal_mm <= 0:
        raise RuleError("标称孔径无效")
    dup = conn.execute("SELECT id FROM cork_blanks WHERE batch_code=?", (batch_code,)).fetchone()
    if dup:
        raise RuleError("冲坯批次号已存在")
    conn.execute(
        """
        INSERT INTO cork_blanks(batch_code, forest_lot, grain_count, nominal_mm, status,
          float_sealed, note, created_at, operator, origin_year)
        VALUES(?,?,?,?, '登记', 0, ?, ?, ?, ?)
        """,
        (batch_code, forest_lot, grain_count, nominal_mm, note, _now(), operator, origin_year),
    )
    conn.commit()
    row = conn.execute("SELECT * FROM cork_blanks WHERE batch_code=?", (batch_code,)).fetchone()
    audit(conn, operator, "blank_register", batch_code, f"粒数{grain_count}")
    return dict(row)


def update_blank_note(conn: sqlite3.Connection, blank_id: int, note: str, operator: str) -> dict[str, Any]:
    blank = conn.execute("SELECT * FROM cork_blanks WHERE id=?", (blank_id,)).fetchone()
    assert_blank_exists(dict(blank) if blank else None)
    if int(blank["float_sealed"]):
        raise RuleError("已浮选封存，禁止改冲坯备注以外字段请走作废")
    conn.execute("UPDATE cork_blanks SET note=? WHERE id=?", (note, blank_id))
    conn.commit()
    audit(conn, operator, "blank_note", blank["batch_code"], note[:80])
    return dict(conn.execute("SELECT * FROM cork_blanks WHERE id=?", (blank_id,)).fetchone())


def void_blank(conn: sqlite3.Connection, blank_id: int, operator: str, reason: str) -> dict[str, Any]:
    blank = conn.execute("SELECT * FROM cork_blanks WHERE id=?", (blank_id,)).fetchone()
    assert_blank_exists(dict(blank) if blank else None)
    active_run = conn.execute(
        "SELECT id FROM float_runs WHERE blank_id=? AND status='浮选中'", (blank_id,)
    ).fetchone()
    if active_run:
        raise RuleError("仍有浮选运行中，禁止作废冲坯")
    conn.execute("UPDATE cork_blanks SET status='作废', note=note||' |作废:'||? WHERE id=?", (reason, blank_id))
    conn.commit()
    audit(conn, operator, "blank_void", blank["batch_code"], reason)
    return dict(conn.execute("SELECT * FROM cork_blanks WHERE id=?", (blank_id,)).fetchone())


def promote_blank_status(conn: sqlite3.Connection, blank_id: int, operator: str) -> dict[str, Any]:
    """登记 → 待浮选（仅当粒数与孔径合法）。"""
    blank = conn.execute("SELECT * FROM cork_blanks WHERE id=?", (blank_id,)).fetchone()
    assert_blank_exists(dict(blank) if blank else None)
    if blank["status"] not in ("登记", "待浮选"):
        raise RuleError("当前状态不允许晋级待浮选")
    conn.execute("UPDATE cork_blanks SET status='待浮选' WHERE id=?", (blank_id,))
    conn.commit()
    audit(conn, operator, "blank_ready_float", blank["batch_code"], "")
    return dict(conn.execute("SELECT * FROM cork_blanks WHERE id=?", (blank_id,)).fetchone())