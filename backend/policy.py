"""全局策略：正式/草稿口径与链路校验。"""
from __future__ import annotations

import sqlite3
from typing import Any

from backend.rules import (
    RuleError,
    assert_aperture_promoted,
    assert_blank_exists,
    assert_float_sealed,
    assert_stack_has_grains,
    assert_steam_closed,
)


def blank_row(conn: sqlite3.Connection, blank_id: int) -> dict[str, Any] | None:
    r = conn.execute("SELECT * FROM cork_blanks WHERE id=?", (blank_id,)).fetchone()
    return dict(r) if r else None


def latest_float_seal(conn: sqlite3.Connection, blank_id: int) -> dict[str, Any] | None:
    r = conn.execute(
        """
        SELECT * FROM float_seals
        WHERE blank_id=? AND sealed=1
        ORDER BY id DESC LIMIT 1
        """,
        (blank_id,),
    ).fetchone()
    return dict(r) if r else None


def latest_aperture_formal(conn: sqlite3.Connection, blank_id: int) -> dict[str, Any] | None:
    r = conn.execute(
        """
        SELECT * FROM aperture_picks
        WHERE blank_id=? AND mode='正式' AND grade NOT IN ('报废','待返工')
        ORDER BY id DESC LIMIT 1
        """,
        (blank_id,),
    ).fetchone()
    return dict(r) if r else None


def steam_for_blank(conn: sqlite3.Connection, blank_id: int) -> dict[str, Any] | None:
    r = conn.execute(
        """
        SELECT * FROM steam_batches
        WHERE blank_id=? AND closed=1
        ORDER BY id DESC LIMIT 1
        """,
        (blank_id,),
    ).fetchone()
    return dict(r) if r else None


def require_formal_aperture_path(conn: sqlite3.Connection, blank_id: int) -> None:
    blank = blank_row(conn, blank_id)
    assert_blank_exists(blank)
    assert_float_sealed(blank)
    seal = latest_float_seal(conn, blank_id)
    if not seal:
        raise RuleError("无封存浮选记录，禁止正式孔径检选")


def require_steam_entry(conn: sqlite3.Connection, blank_id: int) -> None:
    aperture = latest_aperture_formal(conn, blank_id)
    assert_aperture_promoted(aperture)


def require_stack_entry(conn: sqlite3.Connection, blank_id: int) -> None:
    steam = steam_for_blank(conn, blank_id)
    assert_steam_closed(steam)


def require_ship_from_stack(conn: sqlite3.Connection, stack_id: int, grains: int) -> None:
    stack = conn.execute("SELECT * FROM finish_stacks WHERE id=?", (stack_id,)).fetchone()
    stack_d = dict(stack) if stack else None
    assert_stack_has_grains(stack_d, grains)
    if not stack_d:
        raise RuleError("垛位不存在")
    blank_id = int(stack_d["blank_id"])
    steam = steam_for_blank(conn, blank_id)
    assert_steam_closed(steam)
    aperture = latest_aperture_formal(conn, blank_id)
    assert_aperture_promoted(aperture)
    # corkfloat-09：在垛行须来自双戳齐套物化；源表任一戳被撤回即禁止出库。
    from backend import stamp_flow

    stamp_flow.assert_dual_stamp(conn, blank_id, int(stack_d["steam_batch_id"]))


def sync_blank_float_flag(conn: sqlite3.Connection, blank_id: int) -> None:
    seal = latest_float_seal(conn, blank_id)
    conn.execute(
        "UPDATE cork_blanks SET float_sealed=? WHERE id=?",
        (1 if seal else 0, blank_id),
    )
    conn.commit()


def audit(conn: sqlite3.Connection, actor: str, action: str, ref: str, detail: str = "") -> None:
    from datetime import datetime, timezone

    ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    conn.execute(
        "INSERT INTO policy_audit(actor, action, ref_key, detail, at) VALUES(?,?,?,?,?)",
        (actor, action, ref, detail, ts),
    )
    conn.commit()