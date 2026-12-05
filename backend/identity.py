"""登录态与角色鉴别（corker 可写 / viewer 只读）。"""
from __future__ import annotations

import secrets
import sqlite3
from typing import Any

_SESSIONS: dict[str, dict[str, Any]] = {}


def login(conn: sqlite3.Connection, username: str, password: str) -> dict[str, Any]:
    row = conn.execute(
        "SELECT id, username, display_name, role FROM users WHERE username=? AND password=?",
        (username, password),
    ).fetchone()
    if not row:
        raise PermissionError("账号或口令错误")
    token = secrets.token_urlsafe(24)
    user = {
        "id": row["id"],
        "username": row["username"],
        "display_name": row["display_name"],
        "role": row["role"],
    }
    _SESSIONS[token] = user
    return {"token": token, "user": user}


def logout(token: str | None) -> None:
    if token and token in _SESSIONS:
        del _SESSIONS[token]


def current(token: str | None) -> dict[str, Any] | None:
    if not token:
        return None
    return _SESSIONS.get(token)


def require(token: str | None, *, write: bool = False) -> dict[str, Any]:
    user = current(token)
    if not user:
        raise PermissionError("未登录")
    if write and user["role"] not in ("corker", "admin"):
        raise PermissionError("只读账号禁止写入")
    return user


def clear_sessions_for_tests() -> None:
    _SESSIONS.clear()