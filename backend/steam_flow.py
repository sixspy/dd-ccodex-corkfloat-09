"""蒸煮消毒结批。"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from typing import Any

from backend.policy import audit, latest_aperture_formal, require_steam_entry
from backend import stamp_flow
from backend.rules import RuleError, assert_aperture_promoted


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def open_steam_batch(
    conn: sqlite3.Connection,
    *,
    batch_code: str,
    blank_id: int,
    pick_id: int,
    minutes: int,
    temp_c: float,
    operator: str,
    note: str = "",
) -> dict[str, Any]:
    require_steam_entry(conn, blank_id)
    pick = conn.execute("SELECT * FROM aperture_picks WHERE id=?", (pick_id,)).fetchone()
    assert_aperture_promoted(dict(pick) if pick else None)
    if int(pick["blank_id"]) != int(blank_id):
        raise RuleError("检选与冲坯不匹配")
    dup = conn.execute("SELECT id FROM steam_batches WHERE batch_code=?", (batch_code,)).fetchone()
    if dup:
        raise RuleError("消毒批次号重复")
    open_row = conn.execute(
        "SELECT id FROM steam_batches WHERE blank_id=? AND closed=0", (blank_id,)
    ).fetchone()
    if open_row:
        raise RuleError("该冲坯已有未结批消毒单")
    if minutes < 15 or temp_c < 95:
        raise RuleError("蒸煮参数不足")
    conn.execute(
        """
        INSERT INTO steam_batches(batch_code, blank_id, pick_id, minutes, temp_c, grade, closed, operator, note)
        VALUES(?,?,?,?,?, '合格', 0, ?, ?)
        """,
        (batch_code, blank_id, pick_id, minutes, temp_c, operator, note),
    )
    conn.execute("UPDATE cork_blanks SET status='消毒中' WHERE id=?", (blank_id,))
    conn.commit()
    audit(conn, operator, "steam_open", batch_code, f"{minutes}min/{temp_c}C")
    return dict(conn.execute("SELECT * FROM steam_batches WHERE batch_code=?", (batch_code,)).fetchone())


def close_steam_batch(conn: sqlite3.Connection, batch_id: int, operator: str, grade: str = "合格") -> dict[str, Any]:
    batch = conn.execute("SELECT * FROM steam_batches WHERE id=?", (batch_id,)).fetchone()
    if not batch:
        raise RuleError("消毒批次不存在")
    if batch["closed"]:
        raise RuleError("已结批")
    formal = latest_aperture_formal(conn, int(batch["blank_id"]))
    assert_aperture_promoted(formal)
    conn.execute(
        "UPDATE steam_batches SET closed=1, closed_at=?, grade=? WHERE id=?",
        (_now(), grade, batch_id),
    )
    conn.execute("UPDATE cork_blanks SET status='已消毒' WHERE id=?", (batch["blank_id"],))
    conn.commit()
    stamp_flow.record_dual_stamps_for_blank(conn, int(batch["blank_id"]), operator)
    audit(conn, operator, "steam_close", batch["batch_code"], grade)
    return dict(conn.execute("SELECT * FROM steam_batches WHERE id=?", (batch_id,)).fetchone())


def list_steam(conn: sqlite3.Connection, closed: int | None = None) -> list[dict[str, Any]]:
    if closed is None:
        rows = conn.execute("SELECT * FROM steam_batches ORDER BY id DESC").fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM steam_batches WHERE closed=? ORDER BY id DESC", (closed,)
        ).fetchall()
    return [dict(r) for r in rows]