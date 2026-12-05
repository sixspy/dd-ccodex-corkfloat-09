"""孔径与外观检选（正式升正须浮选封存）。"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from typing import Any

from backend.policy import audit, latest_float_seal, require_formal_aperture_path
from backend.rules import RuleError, assert_blank_exists, assert_float_sealed, grade_aperture


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def list_picks(conn: sqlite3.Connection, blank_id: int | None = None) -> list[dict[str, Any]]:
    if blank_id:
        rows = conn.execute(
            "SELECT * FROM aperture_picks WHERE blank_id=? ORDER BY id DESC", (blank_id,)
        ).fetchall()
    else:
        rows = conn.execute("SELECT * FROM aperture_picks ORDER BY id DESC LIMIT 80").fetchall()
    return [dict(r) for r in rows]


def create_pick_draft(
    conn: sqlite3.Connection,
    *,
    pick_code: str,
    blank_id: int,
    target_mm: float,
    measured_mm: float,
    ovality_pct: float,
    operator: str,
) -> dict[str, Any]:
    blank = conn.execute("SELECT * FROM cork_blanks WHERE id=?", (blank_id,)).fetchone()
    assert_blank_exists(dict(blank) if blank else None)
    dup = conn.execute("SELECT id FROM aperture_picks WHERE pick_code=?", (pick_code,)).fetchone()
    if dup:
        raise RuleError("检选单号重复")
    delta = abs(measured_mm - target_mm)
    grade = grade_aperture(delta, ovality_pct)
    seal = latest_float_seal(conn, blank_id)
    density = float(seal["measured_rd"]) if seal else 0.0
    conn.execute(
        """
        INSERT INTO aperture_picks(pick_code, blank_id, mode, target_mm, measured_mm, ovality_pct,
          grade, sealed_density, operator, created_at)
        VALUES(?,?,'草稿',?,?,?,?,?,?,?)
        """,
        (pick_code, blank_id, target_mm, measured_mm, ovality_pct, grade, density, operator, _now()),
    )
    conn.commit()
    audit(conn, operator, "aperture_draft", pick_code, grade)
    return dict(conn.execute("SELECT * FROM aperture_picks WHERE pick_code=?", (pick_code,)).fetchone())


def promote_pick_formal(conn: sqlite3.Connection, pick_id: int, operator: str) -> dict[str, Any]:
    pick = conn.execute("SELECT * FROM aperture_picks WHERE id=?", (pick_id,)).fetchone()
    if not pick:
        raise RuleError("检选记录不存在")
    if pick["mode"] == "正式":
        raise RuleError("已是正式检选")
    blank = conn.execute("SELECT * FROM cork_blanks WHERE id=?", (pick["blank_id"],)).fetchone()
    assert_blank_exists(dict(blank) if blank else None)
    assert_float_sealed(dict(blank))
    require_formal_aperture_path(conn, int(pick["blank_id"]))
    if pick["grade"] in ("报废", "待返工"):
        raise RuleError("等级不足，禁止升正式")
    conn.execute("UPDATE aperture_picks SET mode='正式' WHERE id=?", (pick_id,))
    conn.execute("UPDATE cork_blanks SET status='已检选' WHERE id=?", (pick["blank_id"],))
    conn.commit()
    audit(conn, operator, "aperture_formal", pick["pick_code"], pick["grade"])
    return dict(conn.execute("SELECT * FROM aperture_picks WHERE id=?", (pick_id,)).fetchone())