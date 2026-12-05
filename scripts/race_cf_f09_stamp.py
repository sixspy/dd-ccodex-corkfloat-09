"""corkfloat-09 · 竞态脚本：双戳入库锁下的「双入双成」压测。

用法：
    python scripts/race_cf_f09_stamp.py [--rounds N] [--workers W]

每轮：新冲坯走主链齐双戳 → W 个线程同时直接入成品同一垛号。
期望：每轮仅 1 行物化，其余全部被「双戳入库锁 / 已有在垛」拒收。
"""
from __future__ import annotations

import argparse
import os
import sys
import tempfile
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

_tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp.close()
os.environ["CORKFLOAT_DB"] = _tmp.name

from fastapi.testclient import TestClient  # noqa: E402

from app import app  # noqa: E402
from backend import finish_gate_flow, identity  # noqa: E402
from backend.db import bootstrap, connect  # noqa: E402
from backend.rules import RuleError  # noqa: E402


def _login(c: TestClient) -> dict:
    r = c.post("/api/login", json={"username": "corker", "password": "float-demo"})
    r.raise_for_status()
    return {"X-Token": r.json()["token"]}


def _ready_blank(c: TestClient, h: dict, tag: str) -> dict:
    r = c.post(
        "/api/blanks",
        headers=h,
        json={"batch_code": tag, "forest_lot": "压测段-2024", "grain_count": 600, "nominal_mm": 24.0},
    )
    assert r.status_code == 200, r.text
    blank_id = r.json()["item"]["id"]
    r = c.post("/api/float/runs", headers=h, json={"run_code": f"FR-{tag}", "blank_id": blank_id, "tank_id": 1})
    run_id = r.json()["item"]["id"]
    r = c.post(
        "/api/float/seals",
        headers=h,
        json={"seal_code": f"FS-{tag}", "run_id": run_id, "measured_rd": 219.0, "density_grade": "中档"},
    )
    seal_id = r.json()["item"]["id"]
    assert c.post(f"/api/float/seals/{seal_id}/finalize", headers=h).status_code == 200
    r = c.post(
        "/api/aperture/picks",
        headers=h,
        json={"pick_code": f"AP-{tag}", "blank_id": blank_id, "target_mm": 24.0, "measured_mm": 24.02, "ovality_pct": 0.4},
    )
    pick_id = r.json()["item"]["id"]
    assert c.post(f"/api/aperture/picks/{pick_id}/formal", headers=h).status_code == 200
    r = c.post(
        "/api/steam/batches",
        headers=h,
        json={"batch_code": f"ST-{tag}", "blank_id": blank_id, "pick_id": pick_id, "minutes": 45, "temp_c": 102},
    )
    batch_id = r.json()["item"]["id"]
    assert c.post(f"/api/steam/batches/{batch_id}/close", headers=h).status_code == 200
    return {"blank_id": blank_id, "steam_batch_id": batch_id}


def run_round(c: TestClient, h: dict, idx: int, workers: int) -> tuple[int, list[str]]:
    info = _ready_blank(c, h, f"CF09-RACE-{idx}")
    stack_code = f"SK-CF09-RACE-{idx}"
    barrier = threading.Barrier(workers)
    results: list[str] = []
    guard = threading.Lock()

    def worker(n: int) -> None:
        conn = connect()
        try:
            barrier.wait(timeout=10)
            try:
                finish_gate_flow.admit_direct(
                    conn,
                    stack_code=stack_code,
                    blank_id=info["blank_id"],
                    steam_batch_id=info["steam_batch_id"],
                    bay_code="压测垛",
                    grain_total=400,
                    operator=f"racer-{n}",
                )
                with guard:
                    results.append("ok")
            except RuleError as e:
                with guard:
                    results.append(f"拒:{e}")
        finally:
            conn.close()

    threads = [threading.Thread(target=worker, args=(n,)) for n in range(workers)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=15)

    check = connect()
    rows = check.execute(
        "SELECT COUNT(*) AS c FROM finish_stacks WHERE stack_code=?", (stack_code,)
    ).fetchone()["c"]
    check.close()
    return rows, results


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rounds", type=int, default=8)
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()

    identity.clear_sessions_for_tests()
    bootstrap()
    failures = 0
    with TestClient(app) as c:
        h = _login(c)
        for i in range(args.rounds):
            rows, results = run_round(c, h, i, args.workers)
            oks = sum(1 for r in results if r == "ok")
            status = "PASS" if rows == 1 and oks == 1 else "FAIL"
            if status == "FAIL":
                failures += 1
            print(f"round {i:02d} {status} rows={rows} ok={oks} total={len(results)}")
            if status == "FAIL":
                for r in results:
                    print("   ", r)
    print("RESULT", "PASS" if failures == 0 else f"FAIL ({failures} rounds)")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
