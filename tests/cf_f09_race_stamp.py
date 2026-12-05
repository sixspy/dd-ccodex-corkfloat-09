"""corkfloat-09 · 争用键「双戳入库锁」竞态分测：双入双成必须收敛为单行。

主链路：入成品库缺浮选+蒸煮双戳必须拒收。
争用键：双戳入库锁。多线程同时入成品，只允许一个成功物化，
另一路要么被锁拒绝，要么在临界区里撞上「已有在垛」逻辑拒绝。
夹具名：缺戳却入成品 / 双入双成。
"""
from __future__ import annotations

import os
import tempfile
import threading

import pytest

_tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp.close()
os.environ["CORKFLOAT_DB"] = _tmp.name

from fastapi.testclient import TestClient  # noqa: E402

from app import app  # noqa: E402
from backend import finish_gate_flow, identity, stamp_flow  # noqa: E402
from backend.db import bootstrap, connect  # noqa: E402
from backend.rules import RuleError  # noqa: E402


@pytest.fixture(scope="module")
def client():
    identity.clear_sessions_for_tests()
    bootstrap()
    with TestClient(app) as c:
        yield c


def _login(client: TestClient) -> dict:
    r = client.post("/api/login", json={"username": "corker", "password": "float-demo"})
    assert r.status_code == 200, r.text
    return {"X-Token": r.json()["token"]}


def _ready_blank(client, h, code: str, grains: int = 600) -> dict:
    r = client.post(
        "/api/blanks",
        headers=h,
        json={"batch_code": code, "forest_lot": "混交实验段-2024", "grain_count": grains, "nominal_mm": 24.0},
    )
    assert r.status_code == 200, r.text
    blank_id = r.json()["item"]["id"]

    r = client.post("/api/float/runs", headers=h, json={"run_code": f"FR-{code}", "blank_id": blank_id, "tank_id": 1})
    run_id = r.json()["item"]["id"]
    r = client.post(
        "/api/float/seals",
        headers=h,
        json={"seal_code": f"FS-{code}", "run_id": run_id, "measured_rd": 219.0, "density_grade": "中档"},
    )
    seal_id = r.json()["item"]["id"]
    assert client.post(f"/api/float/seals/{seal_id}/finalize", headers=h).status_code == 200

    r = client.post(
        "/api/aperture/picks",
        headers=h,
        json={"pick_code": f"AP-{code}", "blank_id": blank_id, "target_mm": 24.0, "measured_mm": 24.02, "ovality_pct": 0.4},
    )
    pick_id = r.json()["item"]["id"]
    assert client.post(f"/api/aperture/picks/{pick_id}/formal", headers=h).status_code == 200
    r = client.post(
        "/api/steam/batches",
        headers=h,
        json={"batch_code": f"ST-{code}", "blank_id": blank_id, "pick_id": pick_id, "minutes": 45, "temp_c": 102},
    )
    batch_id = r.json()["item"]["id"]
    assert client.post(f"/api/steam/batches/{batch_id}/close", headers=h).status_code == 200
    return {"blank_id": blank_id, "steam_batch_id": batch_id}


def _yard_count(conn) -> int:
    return conn.execute("SELECT COUNT(*) AS c FROM finish_stacks").fetchone()["c"]


def test_race_double_admit_same_stack_single_materialization(client):
    """同一垛号双路并发直接入成品：只允许一次物化。"""
    h = _login(client)
    info = _ready_blank(client, h, "CF09-RACE-A")

    setup = connect()
    baseline = _yard_count(setup)
    setup.close()

    barrier = threading.Barrier(2)
    results: list[tuple[str, str]] = []
    lock = threading.Lock()

    def worker(tag: str) -> None:
        c = connect()
        try:
            barrier.wait(timeout=5)
            try:
                finish_gate_flow.admit_direct(
                    c,
                    stack_code="SK-CF09-RACE-A",
                    blank_id=info["blank_id"],
                    steam_batch_id=info["steam_batch_id"],
                    bay_code="南垛-02",
                    grain_total=400,
                    operator=tag,
                )
                with lock:
                    results.append((tag, "ok"))
            except RuleError as e:
                with lock:
                    results.append((tag, f"拒收:{e}"))
        finally:
            c.close()

    t1 = threading.Thread(target=worker, args=("corker-1",))
    t2 = threading.Thread(target=worker, args=("corker-2",))
    t1.start(); t2.start(); t1.join(timeout=10); t2.join(timeout=10)
    assert not t1.is_alive() and not t2.is_alive()

    check = connect()
    yard = check.execute(
        "SELECT COUNT(*) AS c FROM finish_stacks WHERE stack_code='SK-CF09-RACE-A'"
    ).fetchone()["c"]
    total = _yard_count(check)
    check.close()

    assert yard == 1, f"双入双成：出现 {yard} 行，结果={results}"
    assert total == baseline + 1
    oks = [r for r in results if r[1] == "ok"]
    assert len(oks) == 1
    # 另一路必须被明确拒绝（锁占用或已有在垛）
    assert any(r[1] != "ok" for r in results)


def test_race_double_admit_diff_stacks_same_blank_single_yard(client):
    """同一冲坯、不同垛号的两路并发：仍只允许一行在垛（禁止重复入成品）。"""
    h = _login(client)
    info = _ready_blank(client, h, "CF09-RACE-B")

    setup = connect()
    baseline = _yard_count(setup)
    setup.close()

    barrier = threading.Barrier(2)
    results: list[tuple[str, str]] = []
    lock = threading.Lock()

    def worker(stack_code: str, tag: str) -> None:
        c = connect()
        try:
            barrier.wait(timeout=5)
            try:
                finish_gate_flow.admit_direct(
                    c,
                    stack_code=stack_code,
                    blank_id=info["blank_id"],
                    steam_batch_id=info["steam_batch_id"],
                    bay_code="南垛-02",
                    grain_total=300,
                    operator=tag,
                )
                with lock:
                    results.append((tag, "ok"))
            except RuleError as e:
                with lock:
                    results.append((tag, f"拒收:{e}"))
        finally:
            c.close()

    t1 = threading.Thread(target=worker, args=("SK-CF09-RACE-B1", "corker-b1"))
    t2 = threading.Thread(target=worker, args=("SK-CF09-RACE-B2", "corker-b2"))
    t1.start(); t2.start(); t1.join(timeout=10); t2.join(timeout=10)
    assert not t1.is_alive() and not t2.is_alive()

    check = connect()
    rows = check.execute(
        "SELECT COUNT(*) AS c FROM finish_stacks WHERE blank_id=?", (info["blank_id"],)
    ).fetchone()["c"]
    total = _yard_count(check)
    check.close()

    assert rows == 1, f"同一冲坯重复入成品：{rows} 行，结果={results}"
    assert total == baseline + 1


def test_lock_row_settles_after_admission(client):
    """一次入成品完成后，锁行必须释放，不残留「假占用」。"""
    h = _login(client)
    info = _ready_blank(client, h, "CF09-RACE-C")
    finish_gate_flow.admit_direct(
        connect(),
        stack_code="SK-CF09-RACE-C",
        blank_id=info["blank_id"],
        steam_batch_id=info["steam_batch_id"],
        bay_code="南垛-02",
        grain_total=200,
        operator="corker",
    )
    check = connect()
    row = check.execute(
        "SELECT * FROM flow_locks WHERE lock_key=?", (stamp_flow.DUAL_STAMP_LOCK,)
    ).fetchone()
    check.close()
    assert row is None
