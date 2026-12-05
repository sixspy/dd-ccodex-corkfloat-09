"""成品入库服务：双戳齐套后单一物化。

口径（corkfloat-09）：
- 甲：直接入成品请求 = 双戳齐套校验 + 在库行登记，同事务；缺任一戳则整体失败，不落半行。
- 乙：入成品申请先进「待双戳匣」，正式在库栏在双戳齐前不生效；齐套后由发布器原子转正。
- 两条入口共用同一个 `_materialize`——全系统唯一写入 `finish_stacks` 的地方。
- 争用键「双戳入库锁」：入成品临界区串行化，同一垛号 / 同一冲坯只允许一次物化。
- 伪造齐套（台账戳、改匣状态、改 missing 字段）都不影响判定：状态实时从浮选/蒸煮源表推导。
"""
from __future__ import annotations

import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Iterator

from backend import stamp_flow
from backend.policy import audit
from backend.rules import RuleError

# 进程内串行闸门；跨进程/重复实例仍有 DB 唯一键兜底。
_ADMIT_GUARD = threading.Lock()


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@contextmanager
def _admission_critical(conn: sqlite3.Connection, operator: str) -> Iterator[None]:
    """争用键「双戳入库锁」临界区，且整段处于同一 SQLite 事务。

    进程内线程闸串行化并发请求；跨连接靠 `BEGIN IMMEDIATE` 抢占写事务，
    再用 flow_locks 唯一键兜底：命中唯一约束即视为他人持有，直接拒绝。
    齐套校验与物化登记都发生在这一个事务里——成功则原子提交，失败则整体回滚，
    杜绝「检查—写入」间隙里的双入双成，也杜绝缺戳穿透后残留半行。
    """
    with _ADMIT_GUARD:
        _clear_stale_lock(conn)
        conn.commit()  # 结束任何隐式事务，确保 BEGIN 干净
        conn.execute("BEGIN IMMEDIATE")
        try:
            conn.execute(
                "INSERT INTO flow_locks(lock_key, holder, note, since) VALUES(?,?,?,?)",
                (stamp_flow.DUAL_STAMP_LOCK, operator, "成品入库临界区", _now()),
            )
        except sqlite3.IntegrityError as e:
            conn.rollback()
            holder = conn.execute(
                "SELECT holder FROM flow_locks WHERE lock_key=?", (stamp_flow.DUAL_STAMP_LOCK,)
            ).fetchone()
            who = holder["holder"] if holder else "他人"
            raise RuleError(f"双戳入库锁被 {who} 占用，禁止并发入成品") from e
        try:
            yield
        except BaseException:
            conn.rollback()  # 校验失败 / 物化异常：整事务（含戳锁行）回滚
            raise
        finally:
            # 成功路径已由 _materialize 提交；此处仅在未提交时补一次释放。
            if conn.in_transaction:
                conn.rollback()
            conn.execute(
                "DELETE FROM flow_locks WHERE lock_key=? AND holder=?",
                (stamp_flow.DUAL_STAMP_LOCK, operator),
            )
            conn.commit()


def _clear_stale_lock(conn: sqlite3.Connection, stale_seconds: int = 120) -> None:
    row = conn.execute(
        "SELECT since FROM flow_locks WHERE lock_key=?", (stamp_flow.DUAL_STAMP_LOCK,)
    ).fetchone()
    if not row:
        return
    try:
        held = datetime.strptime(row["since"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except (ValueError, TypeError):
        held = None
    if held is not None:
        age = (datetime.now(timezone.utc) - held).total_seconds()
        if age > stale_seconds:
            conn.execute("DELETE FROM flow_locks WHERE lock_key=?", (stamp_flow.DUAL_STAMP_LOCK,))
            conn.commit()


def _assert_entry_ready(
    conn: sqlite3.Connection,
    *,
    blank_id: int,
    steam_batch_id: int,
    grain_total: int,
) -> dict[str, Any]:
    """齐套与批次一致性校验；任一不满足即整体拒绝。"""
    blank = conn.execute("SELECT * FROM cork_blanks WHERE id=?", (blank_id,)).fetchone()
    if not blank:
        raise RuleError("冲坯批次不存在")
    if blank["status"] == "作废":
        raise RuleError("冲坯批次已作废")
    steam = conn.execute("SELECT * FROM steam_batches WHERE id=?", (steam_batch_id,)).fetchone()
    if not steam:
        raise RuleError("消毒批次不存在")
    if int(steam["blank_id"]) != int(blank_id):
        raise RuleError("消毒批次与冲坯不一致")
    if not int(steam["closed"] or 0):
        raise RuleError("消毒批次未结批，禁止入成品")
    if steam["grade"] == "不合格":
        raise RuleError("消毒批次不合格，禁止入成品")
    if grain_total <= 0:
        raise RuleError("入垛粒数须大于零")
    if grain_total > int(blank["grain_count"]):
        raise RuleError("入垛粒数超过冲坯登记粒数")
    # 双戳实时推导；伪造台账/缓存不能绕过。
    state = stamp_flow.assert_dual_stamp(conn, blank_id, steam_batch_id)
    return state


def _materialize(
    conn: sqlite3.Connection,
    *,
    stack_code: str,
    blank_id: int,
    steam_batch_id: int,
    bay_code: str,
    grain_total: int,
    operator: str,
    commit: bool = True,
) -> dict[str, Any]:
    """唯一物化点：写正式在库行。调用方必须已持「双戳入库锁」并通过齐套校验。"""
    dup = conn.execute("SELECT id FROM finish_stacks WHERE stack_code=?", (stack_code,)).fetchone()
    if dup:
        raise RuleError("垛号重复")
    live = conn.execute(
        "SELECT id FROM finish_stacks WHERE blank_id=? AND status='在垛'", (blank_id,)
    ).fetchone()
    if live:
        raise RuleError("该冲坯已有在垛成品，禁止重复入成品")
    conn.execute(
        """
        INSERT INTO finish_stacks(stack_code, blank_id, steam_batch_id, bay_code,
          grain_total, grain_remain, status, created_at)
        VALUES(?,?,?,?,?,?, '在垛', ?)
        """,
        (stack_code, blank_id, steam_batch_id, bay_code, grain_total, grain_total, _now()),
    )
    conn.execute("UPDATE cork_blanks SET status='在垛' WHERE id=?", (blank_id,))
    if commit:
        conn.commit()
    return dict(conn.execute("SELECT * FROM finish_stacks WHERE stack_code=?", (stack_code,)).fetchone())


def admit_direct(
    conn: sqlite3.Connection,
    *,
    stack_code: str,
    blank_id: int,
    steam_batch_id: int,
    bay_code: str,
    grain_total: int,
    operator: str,
) -> dict[str, Any]:
    """甲：直接入成品。缺任一戳则本次登记失败，不增在库行。

    校验与登记同处「双戳入库锁」的单一事务：成功原子提交，失败整体回滚。
    """
    with _admission_critical(conn, operator):
        _assert_entry_ready(
            conn, blank_id=blank_id, steam_batch_id=steam_batch_id, grain_total=grain_total
        )
        item = _materialize(
            conn,
            stack_code=stack_code,
            blank_id=blank_id,
            steam_batch_id=steam_batch_id,
            bay_code=bay_code,
            grain_total=grain_total,
            operator=operator,
            commit=False,
        )
        conn.commit()
    audit(conn, operator, "gate_admit_direct", stack_code, bay_code)
    return item


def request_entry(
    conn: sqlite3.Connection,
    *,
    stack_code: str,
    blank_id: int,
    steam_batch_id: int,
    bay_code: str,
    grain_total: int,
    operator: str,
) -> dict[str, Any]:
    """乙：入成品申请进待双戳匣；双戳齐前不产生任何在库行。"""
    pending = stamp_flow.open_gate_pending(
        conn,
        stack_code=stack_code,
        blank_id=blank_id,
        steam_batch_id=steam_batch_id,
        bay_code=bay_code,
        grain_total=grain_total,
        operator=operator,
    )
    audit(conn, operator, "gate_request", stack_code, pending.get("missing", ""))
    return pending


def publish_pending(conn: sqlite3.Connection, pending_id: int, operator: str) -> dict[str, Any]:
    """乙：齐套后原子入库；未齐套保持待双戳匣，绝不提前物化。

    匣转正、在库行物化与齐套校验同处单一「双戳入库锁」事务：
    未齐套 → 整体回滚，匣保持「待双戳」；齐套 → 一次提交，匣与在库行同时生效。
    """
    pending = conn.execute("SELECT * FROM finish_gate_pending WHERE id=?", (pending_id,)).fetchone()
    if not pending:
        raise RuleError("入成品申请不存在")
    if pending["status"] == "已入库":
        raise RuleError("申请已入库")
    if pending["status"] == "已驳回":
        raise RuleError("申请已驳回")
    with _admission_critical(conn, operator):
        # 重新读取，防止临界区内前一笔已把它转正。
        pending = conn.execute("SELECT * FROM finish_gate_pending WHERE id=?", (pending_id,)).fetchone()
        if not pending:
            raise RuleError("入成品申请不存在")
        if pending["status"] == "已入库":
            raise RuleError("申请已入库")
        _assert_entry_ready(
            conn,
            blank_id=int(pending["blank_id"]),
            steam_batch_id=int(pending["steam_batch_id"]),
            grain_total=int(pending["grain_total"]),
        )
        item = _materialize(
            conn,
            stack_code=pending["stack_code"],
            blank_id=int(pending["blank_id"]),
            steam_batch_id=int(pending["steam_batch_id"]),
            bay_code=pending["bay_code"],
            grain_total=int(pending["grain_total"]),
            operator=operator,
            commit=False,
        )
        conn.execute(
            "UPDATE finish_gate_pending SET status='已入库', missing='', admitted_at=? WHERE id=?",
            (_now(), pending_id),
        )
        conn.commit()
    audit(conn, operator, "gate_publish", pending["stack_code"], pending["bay_code"])
    return item


def reject_pending(conn: sqlite3.Connection, pending_id: int, operator: str, reason: str = "") -> dict[str, Any]:
    pending = conn.execute("SELECT * FROM finish_gate_pending WHERE id=?", (pending_id,)).fetchone()
    if not pending:
        raise RuleError("入成品申请不存在")
    if pending["status"] == "已入库":
        raise RuleError("申请已入库，禁止驳回")
    conn.execute(
        "UPDATE finish_gate_pending SET status='已驳回', missing=? WHERE id=?",
        (reason, pending_id),
    )
    conn.commit()
    audit(conn, operator, "gate_reject", pending["stack_code"], reason)
    return dict(conn.execute("SELECT * FROM finish_gate_pending WHERE id=?", (pending_id,)).fetchone())
