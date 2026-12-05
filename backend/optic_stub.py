"""孔径光学仪空桩。"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone

from backend.rules import RuleError


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


DEVICE_CODE = "OPT-OUT-02"


def capture_aperture(conn: sqlite3.Connection) -> dict:
    msg = "光学孔径仪空桩未标定，禁止自动检选"
    conn.execute(
        "INSERT INTO optic_stub_log(device_code, requested_at, ok, message) VALUES(?,?,0,?)",
        (DEVICE_CODE, _now(), msg),
    )
    conn.commit()
    raise RuleError(msg)


def stub_status(conn: sqlite3.Connection) -> dict:
    last = conn.execute("SELECT * FROM optic_stub_log ORDER BY id DESC LIMIT 1").fetchone()
    return {
        "device": DEVICE_CODE,
        "wired": False,
        "last": dict(last) if last else None,
        "hint": "请人工录入 measured_mm 与椭圆度",
    }