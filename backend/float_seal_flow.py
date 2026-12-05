"""密度浮选运行与封存。"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from typing import Any

from backend.policy import audit, sync_blank_float_flag
from backend import stamp_flow
from backend.rules import RuleError, assert_blank_exists, density_band_ok, float_window_for_grade


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def list_tanks(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    return [dict(r) for r in conn.execute("SELECT * FROM float_tanks ORDER BY tank_code").fetchall()]


def open_float_run(
    conn: sqlite3.Connection,
    *,
    run_code: str,
    blank_id: int,
    tank_id: int,
    operator: str,
) -> dict[str, Any]:
    blank = conn.execute("SELECT * FROM cork_blanks WHERE id=?", (blank_id,)).fetchone()
    assert_blank_exists(dict(blank) if blank else None)
    if blank["status"] == "作废":
        raise RuleError("冲坯已作废")
    tank = conn.execute("SELECT * FROM float_tanks WHERE id=?", (tank_id,)).fetchone()
    if not tank:
        raise RuleError("浮选槽不存在")
    if tank["status"] != "待机":
        raise RuleError("浮选槽非待机")
    dup = conn.execute("SELECT id FROM float_runs WHERE run_code=?", (run_code,)).fetchone()
    if dup:
        raise RuleError("浮选运行号重复")
    other = conn.execute(
        "SELECT id FROM float_runs WHERE blank_id=? AND status='浮选中'", (blank_id,)
    ).fetchone()
    if other:
        raise RuleError("该冲坯已有浮选运行中")
    conn.execute(
        """
        INSERT INTO float_runs(run_code, blank_id, tank_id, status, started_at)
        VALUES(?, ?, ?, '浮选中', ?)
        """,
        (run_code, blank_id, tank_id, _now()),
    )
    conn.execute("UPDATE float_tanks SET status='占用' WHERE id=?", (tank_id,))
    conn.execute("UPDATE cork_blanks SET status='浮选中' WHERE id=?", (blank_id,))
    conn.commit()
    audit(conn, operator, "float_open", run_code, blank["batch_code"])
    return dict(conn.execute("SELECT * FROM float_runs WHERE run_code=?", (run_code,)).fetchone())


def record_seal_draft(
    conn: sqlite3.Connection,
    *,
    seal_code: str,
    run_id: int,
    measured_rd: float,
    density_grade: str,
    operator: str,
    note: str = "",
) -> dict[str, Any]:
    run = conn.execute("SELECT * FROM float_runs WHERE id=?", (run_id,)).fetchone()
    if not run:
        raise RuleError("浮选运行不存在")
    lo, hi = float_window_for_grade(density_grade)
    if not (lo <= measured_rd <= hi):
        raise RuleError(f"实测密度不在{density_grade}浮选窗内")
    dup = conn.execute("SELECT id FROM float_seals WHERE seal_code=?", (seal_code,)).fetchone()
    if dup:
        raise RuleError("封存单号重复")
    conn.execute(
        """
        INSERT INTO float_seals(seal_code, run_id, blank_id, measured_rd, density_grade, sealed, operator, note)
        VALUES(?,?,?,?,?,0,?,?)
        """,
        (seal_code, run_id, run["blank_id"], measured_rd, density_grade, operator, note),
    )
    conn.commit()
    audit(conn, operator, "float_seal_draft", seal_code, f"rd={measured_rd}")
    return dict(conn.execute("SELECT * FROM float_seals WHERE seal_code=?", (seal_code,)).fetchone())


def finalize_seal(conn: sqlite3.Connection, seal_id: int, operator: str) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM float_seals WHERE id=?", (seal_id,)).fetchone()
    if not row:
        raise RuleError("封存记录不存在")
    if row["sealed"]:
        raise RuleError("已封存")
    run = conn.execute("SELECT * FROM float_runs WHERE id=?", (row["run_id"],)).fetchone()
    tank = conn.execute("SELECT * FROM float_tanks WHERE id=?", (run["tank_id"],)).fetchone()
    if not density_band_ok(float(row["measured_rd"]), float(tank["target_density"]), tol=22.0):
        raise RuleError("封存密度与槽目标偏离过大")
    conn.execute(
        "UPDATE float_seals SET sealed=1, sealed_at=? WHERE id=?",
        (_now(), seal_id),
    )
    conn.execute(
        "UPDATE float_runs SET status='已封存', ended_at=? WHERE id=?",
        (_now(), row["run_id"]),
    )
    conn.execute("UPDATE float_tanks SET status='待机' WHERE id=?", (run["tank_id"],))
    conn.execute("UPDATE cork_blanks SET status='已封存', float_sealed=1 WHERE id=?", (row["blank_id"],))
    conn.commit()
    sync_blank_float_flag(conn, int(row["blank_id"]))
    stamp_flow.record_dual_stamps_for_blank(conn, int(row["blank_id"]), operator)
    audit(conn, operator, "float_seal_final", row["seal_code"], row["density_grade"])
    return dict(conn.execute("SELECT * FROM float_seals WHERE id=?", (seal_id,)).fetchone())


def list_seals(conn: sqlite3.Connection, blank_id: int | None = None) -> list[dict[str, Any]]:
    if blank_id:
        rows = conn.execute(
            "SELECT * FROM float_seals WHERE blank_id=? ORDER BY id DESC", (blank_id,)
        ).fetchall()
    else:
        rows = conn.execute("SELECT * FROM float_seals ORDER BY id DESC LIMIT 100").fetchall()
    return [dict(r) for r in rows]