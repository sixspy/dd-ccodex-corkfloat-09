"""corkfloat-09 · 乙路径与伪造分测：假双戳齐、假可入库、假库存已增。

主链路：入成品库缺浮选+蒸煮双戳必须拒收。
乙口径：入成品申请进「待双戳匣」，双戳齐前在库栏不生效；齐套后原子入库。
争用键「双戳入库锁」。
"""
from __future__ import annotations

import os
import tempfile

import pytest

_tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp.close()
os.environ["CORKFLOAT_DB"] = _tmp.name

from fastapi.testclient import TestClient  # noqa: E402

from app import app  # noqa: E402
from backend import identity  # noqa: E402
from backend.db import bootstrap, connect  # noqa: E402


@pytest.fixture(scope="module")
def client():
    identity.clear_sessions_for_tests()
    bootstrap()
    with TestClient(app) as c:
        yield c


def _login(client: TestClient, user="corker", password="float-demo") -> dict:
    r = client.post("/api/login", json={"username": user, "password": password})
    assert r.status_code == 200, r.text
    return {"X-Token": r.json()["token"]}


def _make_blank(client, h, code: str, grains: int = 800) -> int:
    r = client.post(
        "/api/blanks",
        headers=h,
        json={"batch_code": code, "forest_lot": "混交实验段-2024", "grain_count": grains, "nominal_mm": 24.0},
    )
    assert r.status_code == 200, r.text
    return r.json()["item"]["id"]


def _stamp_float(client, h, code: str, blank_id: int) -> None:
    r = client.post("/api/float/runs", headers=h, json={"run_code": f"FR-{code}", "blank_id": blank_id, "tank_id": 1})
    assert r.status_code == 200, r.text
    run_id = r.json()["item"]["id"]
    r = client.post(
        "/api/float/seals",
        headers=h,
        json={"seal_code": f"FS-{code}", "run_id": run_id, "measured_rd": 219.0, "density_grade": "中档"},
    )
    assert r.status_code == 200, r.text
    seal_id = r.json()["item"]["id"]
    assert client.post(f"/api/float/seals/{seal_id}/finalize", headers=h).status_code == 200


def _stamp_steam(client, h, code: str, blank_id: int) -> int:
    r = client.post(
        "/api/aperture/picks",
        headers=h,
        json={"pick_code": f"AP-{code}", "blank_id": blank_id, "target_mm": 24.0, "measured_mm": 24.02, "ovality_pct": 0.4},
    )
    assert r.status_code == 200, r.text
    pick_id = r.json()["item"]["id"]
    assert client.post(f"/api/aperture/picks/{pick_id}/formal", headers=h).status_code == 200
    r = client.post(
        "/api/steam/batches",
        headers=h,
        json={"batch_code": f"ST-{code}", "blank_id": blank_id, "pick_id": pick_id, "minutes": 45, "temp_c": 102},
    )
    assert r.status_code == 200, r.text
    batch_id = r.json()["item"]["id"]
    assert client.post(f"/api/steam/batches/{batch_id}/close", headers=h).status_code == 200
    return batch_id


def _stack_count(client, h) -> int:
    return len(client.get("/api/stacks", headers=h).json()["items"])


def _stack_has(client, h, code: str) -> bool:
    return any(s["stack_code"] == code for s in client.get("/api/stacks", headers=h).json()["items"])


# -------------------------------------------------- 乙：单戳申请进匣，在库不生效
def test_pending_request_without_float_stamp_not_visible_in_yard(client):
    """蒸煮戳在、浮选戳被撤回：申请可进匣，但在库行不出现；发布时被拒，匣保持待双戳。"""
    h = _login(client)
    blank_id = _make_blank(client, h, "CF09-M2-BLK-A")
    _stamp_float(client, h, "M2A", blank_id)
    steam_id = _stamp_steam(client, h, "M2A", blank_id)

    conn = connect()
    conn.execute("UPDATE float_seals SET sealed=0 WHERE blank_id=?", (blank_id,))
    conn.execute("UPDATE cork_blanks SET float_sealed=0 WHERE id=?", (blank_id,))
    conn.commit()
    conn.close()

    before = _stack_count(client, h)
    r = client.post(
        "/api/finish/requests",
        headers=h,
        json={"stack_code": "SK-CF09-M2-A", "blank_id": blank_id, "steam_batch_id": steam_id, "bay_code": "南垛-02", "grain_total": 500},
    )
    assert r.status_code == 200, r.text
    pending = r.json()["item"]
    assert pending["status"] == "待双戳"
    assert "浮选戳" in pending["missing"]
    # 匣阶段在库栏不生效
    assert _stack_count(client, h) == before
    assert not _stack_has(client, h, "SK-CF09-M2-A")

    # 齐前发布：拒绝，匣仍待双戳，在库不增
    r = client.post(f"/api/finish/requests/{pending['id']}/publish", headers=h)
    assert r.status_code == 400, r.text
    assert "浮选戳" in r.json()["error"]
    items = client.get("/api/finish/requests", headers=h).json()["items"]
    row = next(x for x in items if x["id"] == pending["id"])
    assert row["status"] == "待双戳"
    assert _stack_count(client, h) == before
    assert not _stack_has(client, h, "SK-CF09-M2-A")


def test_pending_request_with_mismatched_steam_batch_rejected(client):
    """消毒批不属该冲坯：申请入口即拒，不进匣。"""
    h = _login(client)
    blank_id = _make_blank(client, h, "CF09-M2-BLK-A2")
    _stamp_float(client, h, "M2A2", blank_id)
    r = client.post(
        "/api/finish/requests",
        headers=h,
        json={"stack_code": "SK-CF09-M2-A2", "blank_id": blank_id, "steam_batch_id": 1, "bay_code": "南垛-02", "grain_total": 500},
    )
    assert r.status_code == 400, r.text
    assert "消毒批次与冲坯不一致" in r.json()["error"]


def test_pending_request_with_full_stamps_goes_to_box_then_publishes(client):
    """双戳齐后才允许提出申请入匣；匣内在库栏不生效，发布出一行。"""
    h = _login(client)
    blank_id = _make_blank(client, h, "CF09-M2-BLK-B")
    _stamp_float(client, h, "M2B", blank_id)
    steam_id = _stamp_steam(client, h, "M2B", blank_id)

    before = _stack_count(client, h)
    r = client.post(
        "/api/finish/requests",
        headers=h,
        json={"stack_code": "SK-CF09-M2-B", "blank_id": blank_id, "steam_batch_id": steam_id, "bay_code": "南垛-02", "grain_total": 500},
    )
    assert r.status_code == 200, r.text
    pending = r.json()["item"]
    assert pending["status"] == "待双戳"
    # 匣阶段：在库行不增（正式在库栏未生效）
    assert _stack_count(client, h) == before
    assert not _stack_has(client, h, "SK-CF09-M2-B")

    r = client.post(f"/api/finish/requests/{pending['id']}/publish", headers=h)
    assert r.status_code == 200, r.text
    assert _stack_count(client, h) == before + 1
    assert _stack_has(client, h, "SK-CF09-M2-B")
    # 匣状态转正
    items = client.get("/api/finish/requests", headers=h).json()["items"]
    row = next(x for x in items if x["id"] == pending["id"])
    assert row["status"] == "已入库"


# -------------------------------------------------- 假双戳齐：伪造台账/匣字段不生效
def test_forged_stamp_ledger_does_not_make_it_ready(client):
    """伪造 stamp_ledger 里两条戳，不改变源表 → 直接入成品仍拒。"""
    h = _login(client)
    blank_id = _make_blank(client, h, "CF09-M2-BLK-C")
    _stamp_float(client, h, "M2C", blank_id)

    conn = connect()
    conn.execute(
        "INSERT OR IGNORE INTO stamp_ledger(stamp_code, blank_id, stamp_type, source_ref, issued_at, operator) VALUES(?,?,?,?,?,?)",
        ("浮选戳-FAKE-M2C", blank_id, "浮选戳", "FS-FAKE", "2024-01-01T00:00:00Z", "corker"),
    )
    conn.execute(
        "INSERT OR IGNORE INTO stamp_ledger(stamp_code, blank_id, stamp_type, source_ref, issued_at, operator) VALUES(?,?,?,?,?,?)",
        ("蒸煮戳-FAKE-M2C", blank_id, "蒸煮戳", "ST-FAKE", "2024-01-01T00:00:00Z", "corker"),
    )
    conn.commit()

    # 台账两条都在，但源表无蒸煮结批 → 状态仍缺蒸煮戳
    state = client.get("/api/finish/state", headers=h, params={"blank_id": blank_id}).json()["data"]
    assert state["complete"] is False
    assert "蒸煮戳" in state["missing"]

    r = client.post(
        "/api/finish/direct",
        headers=h,
        json={"stack_code": "SK-CF09-M2-FORGE", "blank_id": blank_id, "steam_batch_id": 1, "bay_code": "南垛-02", "grain_total": 500},
    )
    assert r.status_code == 400, r.text
    assert not _stack_has(client, h, "SK-CF09-M2-FORGE")


# -------------------------------------------------- 假可入库 / 假库存已增：匣伪造不生效
def test_forged_pending_box_fields_do_not_materialize(client):
    """把匣行 status 直接改「已入库」并清空 missing，也不产生正式在库行。"""
    h = _login(client)
    blank_id = _make_blank(client, h, "CF09-M2-BLK-D")
    _stamp_float(client, h, "M2D", blank_id)
    steam_id = _stamp_steam(client, h, "M2D", blank_id)
    r = client.post(
        "/api/finish/requests",
        headers=h,
        json={"stack_code": "SK-CF09-M2-D", "blank_id": blank_id, "steam_batch_id": steam_id, "bay_code": "南垛-02", "grain_total": 400},
    )
    assert r.status_code == 200, r.text
    pid = r.json()["item"]["id"]
    before = _stack_count(client, h)

    conn = connect()
    conn.execute("UPDATE finish_gate_pending SET status='已入库', missing='' WHERE id=?", (pid,))
    conn.commit()

    # 伪造后：列表里为已入库，但实际在库行并未生成——「假库存已增」
    assert _stack_count(client, h) == before
    assert not _stack_has(client, h, "SK-CF09-M2-D")
    # 尝试"发布"该伪匣行：应拒绝（已入库 或 无对应物化）
    r = client.post(f"/api/finish/requests/{pid}/publish", headers=h)
    assert r.status_code == 400, r.text
    assert "已入库" in r.json()["error"]


def test_idempotent_publish_does_not_double_materialize(client):
    """重复发布同一个匣号只物化一次。"""
    h = _login(client)
    blank_id = _make_blank(client, h, "CF09-M2-BLK-E")
    _stamp_float(client, h, "M2E", blank_id)
    steam_id = _stamp_steam(client, h, "M2E", blank_id)
    r = client.post(
        "/api/finish/requests",
        headers=h,
        json={"stack_code": "SK-CF09-M2-E", "blank_id": blank_id, "steam_batch_id": steam_id, "bay_code": "南垛-02", "grain_total": 300},
    )
    assert r.status_code == 200, r.text
    pid = r.json()["item"]["id"]
    assert client.post(f"/api/finish/requests/{pid}/publish", headers=h).status_code == 200
    after_first = _stack_count(client, h)
    r2 = client.post(f"/api/finish/requests/{pid}/publish", headers=h)
    assert r2.status_code == 400, r2.text
    assert _stack_count(client, h) == after_first


# -------------------------------------------------- 假库存已增：直插在库行，出库必拒
def test_forged_yard_row_cannot_ship(client):
    """绕过门岗直接向 finish_stacks 插一行「缺浮选戳」，出库扣粒必须被拒。"""
    h = _login(client)
    blank_id = _make_blank(client, h, "CF09-M2-BLK-F")
    _stamp_float(client, h, "M2F", blank_id)
    steam_id = _stamp_steam(client, h, "M2F", blank_id)

    # 伪造在库行：把蒸煮批绑在冲坯上，但把浮选封存撤回，制造「假库存已增」
    conn = connect()
    conn.execute(
        """
        INSERT INTO finish_stacks(stack_code, blank_id, steam_batch_id, bay_code, grain_total, grain_remain, status, created_at)
        VALUES('SK-CF09-M2-FORGE-YARD', ?, ?, '南垛-02', 600, 600, '在垛', '2024-01-01T00:00:00Z')
        """,
        (blank_id, steam_id),
    )
    conn.execute("UPDATE float_seals SET sealed=0 WHERE blank_id=?", (blank_id,))
    conn.execute("UPDATE cork_blanks SET float_sealed=0 WHERE id=?", (blank_id,))
    conn.commit()
    stack_id = conn.execute(
        "SELECT id FROM finish_stacks WHERE stack_code='SK-CF09-M2-FORGE-YARD'"
    ).fetchone()["id"]
    conn.close()

    r = client.post(
        "/api/ship/orders",
        headers=h,
        json={"order_code": "SH-CF09-M2-FORGE", "stack_id": stack_id, "grains_out": 50, "customer": "测试"},
    )
    assert r.status_code == 400, r.text
    assert "浮选戳" in r.json()["error"]
