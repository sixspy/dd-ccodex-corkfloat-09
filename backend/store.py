"""通用查询与列表分页。"""
from __future__ import annotations

import sqlite3
from typing import Any


def rows_to_dicts(rows: list[sqlite3.Row]) -> list[dict[str, Any]]:
    return [dict(r) for r in rows]


def paginate(
    conn: sqlite3.Connection,
    sql: str,
    params: tuple[Any, ...],
    *,
    limit: int = 50,
    offset: int = 0,
) -> dict[str, Any]:
    limit = max(1, min(limit, 200))
    offset = max(0, offset)
    items = rows_to_dicts(conn.execute(f"{sql} LIMIT ? OFFSET ?", (*params, limit, offset)).fetchall())
    total = conn.execute(f"SELECT COUNT(*) AS c FROM ({sql}) _t", params).fetchone()["c"]
    return {"items": items, "total": total, "limit": limit, "offset": offset}


def blank_with_flags(conn: sqlite3.Connection, blank_id: int) -> dict[str, Any] | None:
    r = conn.execute(
        """
        SELECT b.*,
          (SELECT COUNT(*) FROM float_seals fs WHERE fs.blank_id=b.id AND fs.sealed=1) AS seal_count,
          (SELECT COUNT(*) FROM aperture_picks ap WHERE ap.blank_id=b.id AND ap.mode='正式') AS formal_picks,
          (SELECT COUNT(*) FROM steam_batches sb WHERE sb.blank_id=b.id AND sb.closed=1) AS closed_steam
        FROM cork_blanks b WHERE b.id=?
        """,
        (blank_id,),
    ).fetchone()
    return dict(r) if r else None


def stack_detail(conn: sqlite3.Connection, stack_id: int) -> dict[str, Any] | None:
    r = conn.execute(
        """
        SELECT s.*, b.batch_code, b.nominal_mm, sb.batch_code AS steam_code
        FROM finish_stacks s
        JOIN cork_blanks b ON b.id=s.blank_id
        JOIN steam_batches sb ON sb.id=s.steam_batch_id
        WHERE s.id=?
        """,
        (stack_id,),
    ).fetchone()
    return dict(r) if r else None


def timeline_for_blank(conn: sqlite3.Connection, blank_id: int) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    b = conn.execute("SELECT * FROM cork_blanks WHERE id=?", (blank_id,)).fetchone()
    if b:
        events.append({"at": b["created_at"], "kind": "冲坯", "ref": b["batch_code"], "detail": b["status"]})
    for fs in conn.execute(
        "SELECT * FROM float_seals WHERE blank_id=? ORDER BY id", (blank_id,)
    ):
        events.append(
            {
                "at": fs["sealed_at"] or "",
                "kind": "浮选封存",
                "ref": fs["seal_code"],
                "detail": f"密度{fs['measured_rd']} 档{fs['density_grade']}",
            }
        )
    for ap in conn.execute(
        "SELECT * FROM aperture_picks WHERE blank_id=? ORDER BY id", (blank_id,)
    ):
        events.append(
            {
                "at": ap["created_at"],
                "kind": "孔径检选",
                "ref": ap["pick_code"],
                "detail": f"{ap['mode']}/{ap['grade']}",
            }
        )
    for sb in conn.execute(
        "SELECT * FROM steam_batches WHERE blank_id=? ORDER BY id", (blank_id,)
    ):
        events.append(
            {
                "at": sb["closed_at"] or "",
                "kind": "蒸煮消毒",
                "ref": sb["batch_code"],
                "detail": "结批" if sb["closed"] else "进行中",
            }
        )
    for st in conn.execute(
        "SELECT * FROM finish_stacks WHERE blank_id=? ORDER BY id", (blank_id,)
    ):
        events.append(
            {
                "at": st["created_at"],
                "kind": "成品垛",
                "ref": st["stack_code"],
                "detail": f"余{st['grain_remain']}/{st['grain_total']}",
            }
        )
    return sorted(events, key=lambda e: e.get("at") or "")


def search_blanks(conn: sqlite3.Connection, q: str, limit: int = 30) -> list[dict[str, Any]]:
    like = f"%{q.strip()}%"
    return rows_to_dicts(
        conn.execute(
            """
            SELECT * FROM cork_blanks
            WHERE batch_code LIKE ? OR forest_lot LIKE ? OR note LIKE ?
            ORDER BY id DESC LIMIT ?
            """,
            (like, like, like, limit),
        ).fetchall()
    )