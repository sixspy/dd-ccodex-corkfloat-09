"""双戳服务：浮选戳 + 蒸煮戳，成品入库前的齐套口径。

口径：
- 浮选戳以「已封存浮选单」(float_seals.sealed=1) 为唯一来源；
- 蒸煮戳以「已结批且合格消毒批」(steam_batches.closed=1, grade!=不合格) 为唯一来源；
- 齐套状态每次实时从源表推导，不信任任何缓存的「已齐」标记；
- 单戳、伪戳、未结批一律不得进入正式成品库。
"""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Iterator

from backend.rules import RuleError

FLOAT_STAMP = "浮选戳"
STEAM_STAMP = "蒸煮戳"
DUAL_STAMP_LOCK = "双戳入库锁"


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def latest_float_stamp_source(conn: sqlite3.Connection, blank_id: int) -> dict[str, Any] | None:
    r = conn.execute(
        """
        SELECT * FROM float_seals
        WHERE blank_id=? AND sealed=1
        ORDER BY id DESC LIMIT 1
        """,
        (blank_id,),
    ).fetchone()
    return dict(r) if r else None


def steam_stamp_source(
    conn: sqlite3.Connection, blank_id: int, steam_batch_id: int | None = None
) -> dict[str, Any] | None:
    if steam_batch_id is not None:
        r = conn.execute(
            """
            SELECT * FROM steam_batches
            WHERE id=? AND blank_id=? AND closed=1 AND grade!='不合格'
            """,
            (steam_batch_id, blank_id),
        ).fetchone()
        return dict(r) if r else None
    r = conn.execute(
        """
        SELECT * FROM steam_batches
        WHERE blank_id=? AND closed=1 AND grade!='不合格'
        ORDER BY id DESC LIMIT 1
        """,
        (blank_id,),
    ).fetchone()
    return dict(r) if r else None


def dual_stamp_state(
    conn: sqlite3.Connection, blank_id: int, steam_batch_id: int | None = None
) -> dict[str, Any]:
    """实时推导双戳齐套状态；不看 stamp_ledger 的可信度。"""
    float_src = latest_float_stamp_source(conn, blank_id)
    steam_src = steam_stamp_source(conn, blank_id, steam_batch_id)
    missing: list[str] = []
    if not float_src:
        missing.append(FLOAT_STAMP)
    if not steam_src:
        missing.append(STEAM_STAMP)
    return {
        "blank_id": blank_id,
        "float": float_src,
        "steam": steam_src,
        "complete": bool(float_src and steam_src),
        "missing": missing,
    }


def assert_dual_stamp(
    conn: sqlite3.Connection, blank_id: int, steam_batch_id: int | None = None
) -> dict[str, Any]:
    state = dual_stamp_state(conn, blank_id, steam_batch_id)
    if not state["complete"]:
        raise RuleError(
            "缺" + "、".join(state["missing"]) + "，禁止进入成品库"
        )
    return state


def record_stamp(
    conn: sqlite3.Connection,
    *,
    blank_id: int,
    stamp_type: str,
    source_ref: str,
    operator: str,
    note: str = "",
    commit: bool = True,
) -> dict[str, Any]:
    """落戳台账。唯一来源号防重复落戳，仅作溯源展示用。"""
    stamp_code = f"{stamp_type}-{source_ref}"
    conn.execute(
        """
        INSERT OR IGNORE INTO stamp_ledger(stamp_code, blank_id, stamp_type, source_ref, issued_at, operator, note)
        VALUES(?,?,?,?,?,?,?)
        """,
        (stamp_code, blank_id, stamp_type, source_ref, _now(), operator, note),
    )
    if commit:
        conn.commit()
    return {
        "stamp_code": stamp_code,
        "blank_id": blank_id,
        "stamp_type": stamp_type,
        "source_ref": source_ref,
    }


def list_stamps(conn: sqlite3.Connection, blank_id: int | None = None) -> list[dict[str, Any]]:
    if blank_id:
        rows = conn.execute(
            "SELECT * FROM stamp_ledger WHERE blank_id=? ORDER BY id DESC", (blank_id,)
        ).fetchall()
    else:
        rows = conn.execute("SELECT * FROM stamp_ledger ORDER BY id DESC LIMIT 120").fetchall()
    return [dict(r) for r in rows]


def stamp_overview(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """按冲坯汇总双戳状态，供戳页展示。"""
    rows = conn.execute("SELECT id, batch_code, status FROM cork_blanks ORDER BY id DESC").fetchall()
    out: list[dict[str, Any]] = []
    for r in rows:
        state = dual_stamp_state(conn, int(r["id"]))
        out.append(
            {
                "blank_id": r["id"],
                "batch_code": r["batch_code"],
                "status": r["status"],
                "float_stamped": bool(state["float"]),
                "steam_stamped": bool(state["steam"]),
                "complete": state["complete"],
                "missing": state["missing"],
                "float_ref": state["float"]["seal_code"] if state["float"] else "",
                "steam_ref": state["steam"]["batch_code"] if state["steam"] else "",
            }
        )
    return out


def record_dual_stamps_for_blank(conn: sqlite3.Connection, blank_id: int, operator: str, commit: bool = True) -> None:
    """源状态变更后补落台账（浮选封存 / 蒸煮结批各一次）。"""
    fs = latest_float_stamp_source(conn, blank_id)
    if fs:
        record_stamp(
            conn,
            blank_id=blank_id,
            stamp_type=FLOAT_STAMP,
            source_ref=fs["seal_code"],
            operator=operator,
            commit=False,
        )
    sb = steam_stamp_source(conn, blank_id)
    if sb:
        record_stamp(
            conn,
            blank_id=blank_id,
            stamp_type=STEAM_STAMP,
            source_ref=sb["batch_code"],
            operator=operator,
            commit=False,
        )
    if commit:
        conn.commit()


# ---------------------------------------------------------------- 待双戳匣（乙）
def open_gate_pending(
    conn: sqlite3.Connection,
    *,
    stack_code: str,
    blank_id: int,
    steam_batch_id: int,
    bay_code: str,
    grain_total: int,
    operator: str,
) -> dict[str, Any]:
    blank = conn.execute("SELECT * FROM cork_blanks WHERE id=?", (blank_id,)).fetchone()
    if not blank:
        raise RuleError("冲坯批次不存在")
    steam = conn.execute("SELECT * FROM steam_batches WHERE id=?", (steam_batch_id,)).fetchone()
    if not steam or int(steam["blank_id"]) != int(blank_id):
        raise RuleError("消毒批次与冲坯不一致")
    if grain_total <= 0:
        raise RuleError("入垛粒数须大于零")
    dup = conn.execute(
        "SELECT id FROM finish_gate_pending WHERE stack_code=? OR (blank_id=? AND status!='已驳回')",
        (stack_code, blank_id),
    ).fetchone()
    if dup:
        raise RuleError("入成品申请重复")
    state = dual_stamp_state(conn, blank_id, steam_batch_id)
    conn.execute(
        """
        INSERT INTO finish_gate_pending(stack_code, blank_id, steam_batch_id, bay_code,
          grain_total, status, missing, requested_at, operator)
        VALUES(?,?,?,?,?, '待双戳', ?, ?, ?)
        """,
        (
            stack_code,
            blank_id,
            steam_batch_id,
            bay_code,
            grain_total,
            "、".join(state["missing"]),
            _now(),
            operator,
        ),
    )
    conn.commit()
    return dict(conn.execute("SELECT * FROM finish_gate_pending WHERE stack_code=?", (stack_code,)).fetchone())


def list_pending(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = conn.execute("SELECT * FROM finish_gate_pending ORDER BY id DESC LIMIT 80").fetchall()
    out = []
    for r in rows:
        d = dict(r)
        if d["status"] != "已入库":
            state = dual_stamp_state(conn, int(d["blank_id"]), int(d["steam_batch_id"]))
            d["complete"] = state["complete"]
            d["missing_now"] = state["missing"]
        else:
            d["complete"] = True
            d["missing_now"] = []
        out.append(d)
    return out
