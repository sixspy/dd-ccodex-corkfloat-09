"""外置密度计空桩：调用恒失败，禁止写业务密度。"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone

from backend.rules import RuleError


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


DEVICE_CODE = "RD-OUT-01"


def probe_live(conn: sqlite3.Connection) -> dict:
    msg = "密度计空桩未接通，禁止自动写入浮选封存"
    conn.execute(
        "INSERT INTO density_stub_log(device_code, requested_at, ok, message) VALUES(?,?,0,?)",
        (DEVICE_CODE, _now(), msg),
    )
    conn.commit()
    raise RuleError(msg)


def stub_status(conn: sqlite3.Connection) -> dict:
    last = conn.execute(
        "SELECT * FROM density_stub_log ORDER BY id DESC LIMIT 1"
    ).fetchone()
    return {
        "device": DEVICE_CODE,
        "wired": False,
        "last": dict(last) if last else None,
        "hint": "请人工录入 measured_rd 后走封存流程",
    }