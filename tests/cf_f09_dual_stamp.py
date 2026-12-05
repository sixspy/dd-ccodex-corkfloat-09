"""corkfloat-09 · 缺戳却入成品主测「甲」：缺任一戳仍要入成品必须被整体拒收。

事故编号：corkfloat-09
主链路口径：入成品库缺浮选+蒸煮双戳必须拒收。
夹具名：缺戳却入成品
"""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest

_tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp.close()
os.environ["CORKFLOAT_DB"] = _tmp.name

from fastapi.testclient import TestClient  # noqa: E402

from app import app  # noqa: E402
from backend import identity  # noqa: E402
from backend.db import bootstrap  # noqa: E402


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


def _seed_blank_through_steam(client, h, *, blank_code: str, pick_code: str, steam_code: str) -> dict:
    """走主链把某冲坯推至「浮选戳 + 蒸煮戳」齐套。返回 blank_id / steam_batch_id / pick_id。"""
    r = client.post(
        "/api/blanks",
        headers=h,
        json={
            "batch_code": blank_code,
            "forest_lot": "院系教学林-2024",
            "grain_count": 900,
            "nominal_mm": 24.0,
        },
    )
    assert r.status_code == 200, r.text
    blank_id = r.json()["item"]["id"]

    r = client.post("/api/float/runs", headers=h, json={"run_code": f"FR-{blank_code}", "blank_id": blank_id, "tank_id": 1})
    assert r.status_code == 200, r.text
    run_id = r.json()["item"]["id"]

    r = client.post(
        "/api/float/seals",
        headers=h,
        json={"seal_code": f"FS-{blank_code}", "run_id": run_id, "measured_rd": 219.0, "density_grade": "中档"},
    )
    assert r.status_code == 200, r.text
    seal_id = r.json()["item"]["id"]
    r = client.post(f"/api/float/seals/{seal_id}/finalize", headers=h)
    assert r.status_code == 200, r.text

    r = client.post(
        "/api/aperture/picks",
        headers=h,
        json={
            "pick_code": pick_code,
            "blank_id": blank_id,
            "target_mm": 24.0,
            "measured_mm": 24.02,
            "ovality_pct": 0.4,
        },
    )
    assert r.status_code == 200, r.text
    pick_id = r.json()["item"]["id"]
    r = client.post(f"/api/aperture/picks/{pick_id}/formal", headers=h)
    assert r.status_code == 200, r.text

    r = client.post(
        "/api/steam/batches",
        headers=h,
        json={
            "batch_code": steam_code,
            "blank_id": blank_id,
            "pick_id": pick_id,
            "minutes": 45,
            "temp_c": 102,
        },
    )
    assert r.status_code == 200, r.text
    batch_id = r.json()["item"]["id"]
    r = client.post(f"/api/steam/batches/{batch_id}/close", headers=h)
    assert r.status_code == 200, r.text
    return {"blank_id": blank_id, "steam_batch_id": batch_id, "pick_id": pick_id}


def _seeded_stack_count(client, h) -> int:
    return len(client.get("/api/stacks", headers=h).json()["items"])


# ---------------------------------------------------------------- 甲：缺戳直接入成品必须失败
def test_direct_admit_without_steam_stamp_rejected(client):
    """只有浮选戳、蒸煮未结批 → 直接入成品整体失败，且在库行不增。"""
    h = _login(client)
    r = client.post(
        "/api/blanks",
        headers=h,
        json={"batch_code": "CF09-BLK-1", "forest_lot": "混交实验段-2024", "grain_count": 800, "nominal_mm": 24.0},
    )
    assert r.status_code == 200, r.text
    blank_id = r.json()["item"]["id"]

    # 浮选封存（浮选戳成立）
    r = client.post("/api/float/runs", headers=h, json={"run_code": "FR-CF09-1", "blank_id": blank_id, "tank_id": 1})
    assert r.status_code == 200, r.text
    run_id = r.json()["item"]["id"]
    r = client.post(
        "/api/float/seals",
        headers=h,
        json={"seal_code": "FS-CF09-1", "run_id": run_id, "measured_rd": 219.0, "density_grade": "中档"},
    )
    assert r.status_code == 200, r.text
    seal_id = r.json()["item"]["id"]
    assert client.post(f"/api/float/seals/{seal_id}/finalize", headers=h).status_code == 200

    # 造一个已结批的“空壳”消毒批不合法入口：蒸煮必须正式检选 → 这条冲坯没有消毒批。
    before = _seeded_stack_count(client, h)
    r = client.post(
        "/api/finish/direct",
        headers=h,
        json={
            "stack_code": "SK-CF09-NO-STEAM",
            "blank_id": blank_id,
            "steam_batch_id": 1,  # 别冲坯的消毒批，交叉引用
            "bay_code": "南垛-09",
            "grain_total": 500,
        },
    )
    assert r.status_code == 400, r.text
    assert "消毒批次与冲坯不一致" in r.json()["error"] or "禁止" in r.json()["error"]
    # 在库行不增——缺戳未穿透
    assert _seeded_stack_count(client, h) == before
    # 该垛号不应存在
    stacks = client.get("/api/stacks", headers=h).json()["items"]
    assert all(s["stack_code"] != "SK-CF09-NO-STEAM" for s in stacks)


def test_direct_admit_missing_float_stamp_rejected(client):
    """蒸煮戳存在、浮选戳缺失：伪造一条已结批消毒批与该冲坯绑定，直接入成品仍须失败。

    甲口径不允许单戳入正式成品；即便蒸煮批齐，浮选源表无 sealed 封存即拒。
    """
    h = _login(client)
    # 新冲坯，直接开蒸煮需要正式检选，正式检选需要浮选封存——主链天然堵住。
    # 这里用主链跑到蒸煮结批，然后**抹掉浮选戳来源**（把封存置回草稿），模拟源撤回。
    info = _seed_blank_through_steam(
        client, h, blank_code="CF09-BLK-2", pick_code="AP-CF09-2", steam_code="ST-CF09-2"
    )
    blank_id = info["blank_id"]

    from backend.db import connect

    conn = connect()
    conn.execute("UPDATE float_seals SET sealed=0 WHERE blank_id=?", (blank_id,))
    conn.execute("UPDATE cork_blanks SET float_sealed=0 WHERE id=?", (blank_id,))
    conn.commit()

    before = _seeded_stack_count(client, h)
    r = client.post(
        "/api/finish/direct",
        headers=h,
        json={
            "stack_code": "SK-CF09-NO-FLOAT",
            "blank_id": blank_id,
            "steam_batch_id": info["steam_batch_id"],
            "bay_code": "南垛-09",
            "grain_total": 500,
        },
    )
    assert r.status_code == 400, r.text
    assert "浮选戳" in r.json()["error"]
    assert _seeded_stack_count(client, h) == before


# ---------------------------------------------------------------- 齐套后成功物化
def test_direct_admit_full_stamps_succeeds(client):
    h = _login(client)
    info = _seed_blank_through_steam(
        client, h, blank_code="CF09-BLK-3", pick_code="AP-CF09-3", steam_code="ST-CF09-3"
    )
    r = client.post(
        "/api/finish/direct",
        headers=h,
        json={
            "stack_code": "SK-CF09-OK",
            "blank_id": info["blank_id"],
            "steam_batch_id": info["steam_batch_id"],
            "bay_code": "北垛-09",
            "grain_total": 700,
        },
    )
    assert r.status_code == 200, r.text
    item = r.json()["item"]
    assert item["status"] == "在垛"
    assert item["grain_remain"] == 700
    # 双戳台账已落
    stamps = client.get("/api/stamps", headers=h, params={"blank_id": info["blank_id"]}).json()["items"]
    types = {s["stamp_type"] for s in stamps}
    assert {"浮选戳", "蒸煮戳"} <= types


# ---------------------------------------------------------------- 鉴权沿用
def test_viewer_cannot_admit(client):
    h = _login(client, user="viewer", password="float-demo")
    r = client.post(
        "/api/finish/direct",
        headers=h,
        json={
            "stack_code": "SK-CF09-VIEW",
            "blank_id": 2,
            "steam_batch_id": 1,
            "bay_code": "南垛-09",
            "grain_total": 10,
        },
    )
    assert r.status_code == 401
