"""母仓冒烟：登录、种子、封存门禁、出库主链路。"""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

_tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp.close()
os.environ["CORKFLOAT_DB"] = _tmp.name

from app import app  # noqa: E402
from backend.db import bootstrap  # noqa: E402


@pytest.fixture(scope="module")
def client():
    bootstrap()
    with TestClient(app) as c:
        yield c


def _login(client: TestClient, user="corker", password="float-demo") -> dict:
    r = client.post("/api/login", json={"username": user, "password": password})
    assert r.status_code == 200, r.text
    return {"X-Token": r.json()["token"]}


def test_health_and_seed(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["blanks"] >= 1


def test_login_dashboard(client):
    h = _login(client)
    r = client.get("/api/dashboard", headers=h)
    assert r.status_code == 200
    assert r.json()["data"]["blanks"] >= 1


def test_formal_pick_requires_seal(client):
    h = _login(client)
    r = client.post(
        "/api/aperture/picks",
        headers=h,
        json={
            "pick_code": "AP-FAIL-02",
            "blank_id": 2,
            "target_mm": 18.5,
            "measured_mm": 18.6,
            "ovality_pct": 0.3,
        },
    )
    assert r.status_code == 200
    pick_id = r.json()["item"]["id"]
    r2 = client.post(f"/api/aperture/picks/{pick_id}/formal", headers=h)
    assert r2.status_code == 400
    assert "封存" in r2.json()["error"]


def test_ship_ok_on_seeded_stack(client):
    h = _login(client)
    r = client.post(
        "/api/ship/orders",
        headers=h,
        json={
            "order_code": "SH-TEST-99",
            "stack_id": 1,
            "grains_out": 50,
            "customer": "测试客户",
        },
    )
    assert r.status_code == 200, r.text


def test_density_stub_fail(client):
    h = _login(client)
    r = client.post("/api/stubs/density/probe", headers=h)
    assert r.status_code == 400
    assert "空桩" in r.json()["error"]


def test_viewer_cannot_write(client):
    h = _login(client, user="viewer", password="float-demo")
    r = client.post(
        "/api/blanks",
        headers=h,
        json={
            "batch_code": "BLK-VIEW-FAIL",
            "forest_lot": "x",
            "grain_count": 10,
            "nominal_mm": 20,
        },
    )
    assert r.status_code == 401