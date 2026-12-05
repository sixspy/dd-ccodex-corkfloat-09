"""corkfloat · 软木塞浮选分选台 FastAPI 入口。"""
from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend import (
    aperture_flow,
    blank_flow,
    cork_ref,
    density_stub,
    finish_gate_flow,
    float_seal_flow,
    identity,
    mutex,
    optic_stub,
    reports_svc,
    ship_flow,
    stack_flow,
    stamp_flow,
    steam_flow,
    store,
)
from backend.db import bootstrap
from backend.rules import RuleError

ROOT = Path(__file__).resolve().parent
FRONTEND = ROOT / "frontend"

app = FastAPI(title="软木塞浮选分选台", version="1.0.0")
_conn: sqlite3.Connection | None = None


def conn() -> sqlite3.Connection:
    global _conn
    if _conn is None:
        _conn = bootstrap()
    return _conn


@app.on_event("startup")
def _startup() -> None:
    conn()


def _token(authorization: str | None = None, x_token: str | None = None) -> str | None:
    if x_token:
        return x_token
    if authorization and authorization.lower().startswith("bearer "):
        return authorization.split(" ", 1)[1].strip()
    return None


def _user(authorization: str | None = None, x_token: str | None = None, write: bool = False):
    try:
        return identity.require(_token(authorization, x_token), write=write)
    except PermissionError as e:
        raise HTTPException(401, str(e)) from e


@app.exception_handler(RuleError)
async def _rule_err(_: Request, exc: RuleError):
    return JSONResponse({"ok": False, "error": str(exc)}, status_code=400)


@app.exception_handler(PermissionError)
async def _perm_err(_: Request, exc: PermissionError):
    return JSONResponse({"ok": False, "error": str(exc)}, status_code=401)


class LoginBody(BaseModel):
    username: str
    password: str


@app.post("/api/login")
def api_login(body: LoginBody):
    try:
        return {"ok": True, **identity.login(conn(), body.username, body.password)}
    except PermissionError as e:
        raise HTTPException(401, str(e)) from e


@app.post("/api/logout")
def api_logout(authorization: str | None = Header(None), x_token: str | None = Header(None)):
    identity.logout(_token(authorization, x_token))
    return {"ok": True}


@app.get("/api/me")
def api_me(authorization: str | None = Header(None), x_token: str | None = Header(None)):
    u = identity.current(_token(authorization, x_token))
    if not u:
        raise HTTPException(401, "未登录")
    return {"ok": True, "user": u}


@app.get("/api/health")
def api_health():
    n = conn().execute("SELECT COUNT(*) AS c FROM cork_blanks").fetchone()["c"]
    return {"ok": True, "blanks": n, "product": "corkfloat", "port_hint": 13540}


@app.get("/api/dashboard")
def api_dashboard(authorization: str | None = Header(None), x_token: str | None = Header(None)):
    _user(authorization, x_token)
    return {"ok": True, "data": reports_svc.dashboard(conn())}


@app.get("/api/handbook")
def api_handbook(authorization: str | None = Header(None), x_token: str | None = Header(None)):
    _user(authorization, x_token)
    return {"ok": True, "data": reports_svc.handbook(conn())}


@app.get("/api/ref/density")
def api_ref_density(authorization: str | None = Header(None), x_token: str | None = Header(None)):
    _user(authorization, x_token)
    return {"ok": True, "bands": cork_ref.DENSITY_BANDS}


@app.get("/api/ref/aperture")
def api_ref_aperture(authorization: str | None = Header(None), x_token: str | None = Header(None)):
    _user(authorization, x_token)
    return {"ok": True, "table": cork_ref.NOMINAL_APERTURE_TABLE[:60]}


@app.get("/api/blanks")
def api_list_blanks(authorization: str | None = Header(None), x_token: str | None = Header(None), status: str | None = None):
    _user(authorization, x_token)
    return {"ok": True, "items": blank_flow.list_blanks(conn(), status)}


class BlankRegister(BaseModel):
    batch_code: str
    forest_lot: str
    grain_count: int
    nominal_mm: float
    note: str = ""
    origin_year: int = 2024


@app.post("/api/blanks")
def api_register_blank(
    body: BlankRegister,
    authorization: str | None = Header(None),
    x_token: str | None = Header(None),
):
    u = _user(authorization, x_token, write=True)
    item = blank_flow.register_blank(
        conn(),
        batch_code=body.batch_code,
        forest_lot=body.forest_lot,
        grain_count=body.grain_count,
        nominal_mm=body.nominal_mm,
        operator=u["username"],
        note=body.note,
        origin_year=body.origin_year,
    )
    return {"ok": True, "item": item}


@app.post("/api/blanks/{blank_id}/ready")
def api_blank_ready(
    blank_id: int,
    authorization: str | None = Header(None),
    x_token: str | None = Header(None),
):
    u = _user(authorization, x_token, write=True)
    return {"ok": True, "item": blank_flow.promote_blank_status(conn(), blank_id, u["username"])}


@app.get("/api/blanks/{blank_id}")
def api_blank_detail(
    blank_id: int,
    authorization: str | None = Header(None),
    x_token: str | None = Header(None),
):
    _user(authorization, x_token)
    return {"ok": True, "data": reports_svc.blank_report(conn(), blank_id)}


@app.get("/api/tanks")
def api_tanks(authorization: str | None = Header(None), x_token: str | None = Header(None)):
    _user(authorization, x_token)
    return {"ok": True, "items": float_seal_flow.list_tanks(conn())}


class FloatOpen(BaseModel):
    run_code: str
    blank_id: int
    tank_id: int


@app.post("/api/float/runs")
def api_float_open(
    body: FloatOpen,
    authorization: str | None = Header(None),
    x_token: str | None = Header(None),
):
    u = _user(authorization, x_token, write=True)
    item = float_seal_flow.open_float_run(
        conn(), run_code=body.run_code, blank_id=body.blank_id, tank_id=body.tank_id, operator=u["username"]
    )
    return {"ok": True, "item": item}


class SealDraft(BaseModel):
    seal_code: str
    run_id: int
    measured_rd: float
    density_grade: str
    note: str = ""


@app.post("/api/float/seals")
def api_seal_draft(
    body: SealDraft,
    authorization: str | None = Header(None),
    x_token: str | None = Header(None),
):
    u = _user(authorization, x_token, write=True)
    item = float_seal_flow.record_seal_draft(
        conn(),
        seal_code=body.seal_code,
        run_id=body.run_id,
        measured_rd=body.measured_rd,
        density_grade=body.density_grade,
        operator=u["username"],
        note=body.note,
    )
    return {"ok": True, "item": item}


@app.post("/api/float/seals/{seal_id}/finalize")
def api_seal_final(
    seal_id: int,
    authorization: str | None = Header(None),
    x_token: str | None = Header(None),
):
    u = _user(authorization, x_token, write=True)
    return {"ok": True, "item": float_seal_flow.finalize_seal(conn(), seal_id, u["username"])}


@app.get("/api/float/seals")
def api_list_seals(
    authorization: str | None = Header(None),
    x_token: str | None = Header(None),
    blank_id: int | None = None,
):
    _user(authorization, x_token)
    return {"ok": True, "items": float_seal_flow.list_seals(conn(), blank_id)}


class PickDraft(BaseModel):
    pick_code: str
    blank_id: int
    target_mm: float
    measured_mm: float
    ovality_pct: float


@app.post("/api/aperture/picks")
def api_pick_draft(
    body: PickDraft,
    authorization: str | None = Header(None),
    x_token: str | None = Header(None),
):
    u = _user(authorization, x_token, write=True)
    item = aperture_flow.create_pick_draft(
        conn(),
        pick_code=body.pick_code,
        blank_id=body.blank_id,
        target_mm=body.target_mm,
        measured_mm=body.measured_mm,
        ovality_pct=body.ovality_pct,
        operator=u["username"],
    )
    return {"ok": True, "item": item}


@app.post("/api/aperture/picks/{pick_id}/formal")
def api_pick_formal(
    pick_id: int,
    authorization: str | None = Header(None),
    x_token: str | None = Header(None),
):
    u = _user(authorization, x_token, write=True)
    return {"ok": True, "item": aperture_flow.promote_pick_formal(conn(), pick_id, u["username"])}


@app.get("/api/aperture/picks")
def api_list_picks(
    authorization: str | None = Header(None),
    x_token: str | None = Header(None),
    blank_id: int | None = None,
):
    _user(authorization, x_token)
    return {"ok": True, "items": aperture_flow.list_picks(conn(), blank_id)}


class SteamOpen(BaseModel):
    batch_code: str
    blank_id: int
    pick_id: int
    minutes: int = Field(ge=15)
    temp_c: float = Field(ge=95)
    note: str = ""


@app.post("/api/steam/batches")
def api_steam_open(
    body: SteamOpen,
    authorization: str | None = Header(None),
    x_token: str | None = Header(None),
):
    u = _user(authorization, x_token, write=True)
    item = steam_flow.open_steam_batch(
        conn(),
        batch_code=body.batch_code,
        blank_id=body.blank_id,
        pick_id=body.pick_id,
        minutes=body.minutes,
        temp_c=body.temp_c,
        operator=u["username"],
        note=body.note,
    )
    return {"ok": True, "item": item}


@app.post("/api/steam/batches/{batch_id}/close")
def api_steam_close(
    batch_id: int,
    authorization: str | None = Header(None),
    x_token: str | None = Header(None),
):
    u = _user(authorization, x_token, write=True)
    return {"ok": True, "item": steam_flow.close_steam_batch(conn(), batch_id, u["username"])}


@app.get("/api/steam/batches")
def api_list_steam(authorization: str | None = Header(None), x_token: str | None = Header(None)):
    _user(authorization, x_token)
    return {"ok": True, "items": steam_flow.list_steam(conn())}


class StackPlace(BaseModel):
    stack_code: str
    blank_id: int
    steam_batch_id: int
    bay_code: str
    grain_total: int


@app.post("/api/stacks")
def api_stack_place(
    body: StackPlace,
    authorization: str | None = Header(None),
    x_token: str | None = Header(None),
):
    u = _user(authorization, x_token, write=True)
    item = stack_flow.place_stack(
        conn(),
        stack_code=body.stack_code,
        blank_id=body.blank_id,
        steam_batch_id=body.steam_batch_id,
        bay_code=body.bay_code,
        grain_total=body.grain_total,
        operator=u["username"],
    )
    return {"ok": True, "item": item}


@app.get("/api/stacks")
def api_list_stacks(authorization: str | None = Header(None), x_token: str | None = Header(None)):
    _user(authorization, x_token)
    return {"ok": True, "items": stack_flow.list_stacks(conn())}


# ---------------------------------------------------------------- 双戳门岗（corkfloat-09）
class GateDirect(BaseModel):
    stack_code: str
    blank_id: int
    steam_batch_id: int
    bay_code: str
    grain_total: int


@app.post("/api/finish/direct")
def api_finish_direct(
    body: GateDirect,
    authorization: str | None = Header(None),
    x_token: str | None = Header(None),
):
    """甲：双戳齐套校验与入成品登记同事务；缺任一戳整体失败。"""
    u = _user(authorization, x_token, write=True)
    item = finish_gate_flow.admit_direct(
        conn(),
        stack_code=body.stack_code,
        blank_id=body.blank_id,
        steam_batch_id=body.steam_batch_id,
        bay_code=body.bay_code,
        grain_total=body.grain_total,
        operator=u["username"],
    )
    return {"ok": True, "item": item}


class GateRequest(BaseModel):
    stack_code: str
    blank_id: int
    steam_batch_id: int
    bay_code: str
    grain_total: int


@app.post("/api/finish/requests")
def api_finish_request(
    body: GateRequest,
    authorization: str | None = Header(None),
    x_token: str | None = Header(None),
):
    """乙：入成品申请进待双戳匣；齐套前不产生在库行。"""
    u = _user(authorization, x_token, write=True)
    item = finish_gate_flow.request_entry(
        conn(),
        stack_code=body.stack_code,
        blank_id=body.blank_id,
        steam_batch_id=body.steam_batch_id,
        bay_code=body.bay_code,
        grain_total=body.grain_total,
        operator=u["username"],
    )
    return {"ok": True, "item": item}


@app.get("/api/finish/requests")
def api_finish_requests(authorization: str | None = Header(None), x_token: str | None = Header(None)):
    _user(authorization, x_token)
    return {"ok": True, "items": stamp_flow.list_pending(conn())}


@app.post("/api/finish/requests/{pending_id}/publish")
def api_finish_publish(
    pending_id: int,
    authorization: str | None = Header(None),
    x_token: str | None = Header(None),
):
    """乙：齐套后原子入库；未齐套保持待双戳匣。"""
    u = _user(authorization, x_token, write=True)
    item = finish_gate_flow.publish_pending(conn(), pending_id, u["username"])
    return {"ok": True, "item": item}


@app.post("/api/finish/requests/{pending_id}/reject")
def api_finish_reject(
    pending_id: int,
    authorization: str | None = Header(None),
    x_token: str | None = Header(None),
    reason: str = "",
):
    u = _user(authorization, x_token, write=True)
    item = finish_gate_flow.reject_pending(conn(), pending_id, u["username"], reason)
    return {"ok": True, "item": item}


@app.get("/api/stamps")
def api_stamps(
    authorization: str | None = Header(None),
    x_token: str | None = Header(None),
    blank_id: int | None = None,
):
    _user(authorization, x_token)
    return {"ok": True, "items": stamp_flow.list_stamps(conn(), blank_id)}


@app.get("/api/stamps/overview")
def api_stamps_overview(authorization: str | None = Header(None), x_token: str | None = Header(None)):
    _user(authorization, x_token)
    return {"ok": True, "items": stamp_flow.stamp_overview(conn())}


@app.get("/api/finish/state")
def api_finish_state(
    blank_id: int,
    authorization: str | None = Header(None),
    x_token: str | None = Header(None),
    steam_batch_id: int | None = None,
):
    _user(authorization, x_token)
    state = stamp_flow.dual_stamp_state(conn(), blank_id, steam_batch_id)
    return {"ok": True, "data": state}


class ShipBody(BaseModel):
    order_code: str
    stack_id: int
    grains_out: int
    customer: str


@app.post("/api/ship/orders")
def api_ship(
    body: ShipBody,
    authorization: str | None = Header(None),
    x_token: str | None = Header(None),
):
    u = _user(authorization, x_token, write=True)
    item = ship_flow.ship_deduct(
        conn(),
        order_code=body.order_code,
        stack_id=body.stack_id,
        grains_out=body.grains_out,
        customer=body.customer,
        operator=u["username"],
    )
    return {"ok": True, "item": item}


@app.get("/api/ship/orders")
def api_ship_list(authorization: str | None = Header(None), x_token: str | None = Header(None)):
    _user(authorization, x_token)
    return {"ok": True, "items": ship_flow.list_orders(conn())}


@app.get("/api/stubs/density")
def api_stub_density(authorization: str | None = Header(None), x_token: str | None = Header(None)):
    _user(authorization, x_token)
    return {"ok": True, "data": density_stub.stub_status(conn())}


@app.post("/api/stubs/density/probe")
def api_stub_density_probe(authorization: str | None = Header(None), x_token: str | None = Header(None)):
    _user(authorization, x_token, write=True)
    density_stub.probe_live(conn())
    return {"ok": True}


@app.get("/api/stubs/optic")
def api_stub_optic(authorization: str | None = Header(None), x_token: str | None = Header(None)):
    _user(authorization, x_token)
    return {"ok": True, "data": optic_stub.stub_status(conn())}


@app.post("/api/stubs/optic/capture")
def api_stub_optic_cap(authorization: str | None = Header(None), x_token: str | None = Header(None)):
    _user(authorization, x_token, write=True)
    optic_stub.capture_aperture(conn())
    return {"ok": True}


@app.get("/api/locks")
def api_locks(authorization: str | None = Header(None), x_token: str | None = Header(None)):
    _user(authorization, x_token)
    return {"ok": True, "items": mutex.list_locks(conn())}


class LockBody(BaseModel):
    lock_key: str
    note: str = ""


@app.post("/api/locks/acquire")
def api_lock_acquire(
    body: LockBody,
    authorization: str | None = Header(None),
    x_token: str | None = Header(None),
):
    u = _user(authorization, x_token, write=True)
    return {"ok": True, "item": mutex.acquire(conn(), body.lock_key, u["username"], body.note)}


@app.post("/api/locks/release")
def api_lock_release(
    body: LockBody,
    authorization: str | None = Header(None),
    x_token: str | None = Header(None),
):
    u = _user(authorization, x_token, write=True)
    mutex.release(conn(), body.lock_key, u["username"])
    return {"ok": True}


@app.get("/api/search")
def api_search(q: str, authorization: str | None = Header(None), x_token: str | None = Header(None)):
    _user(authorization, x_token)
    return {"ok": True, "items": store.search_blanks(conn(), q)}


@app.get("/api/yard/summary")
def api_yard(authorization: str | None = Header(None), x_token: str | None = Header(None)):
    _user(authorization, x_token)
    return {"ok": True, "items": reports_svc.yard_summary(conn())}


@app.get("/")
def index_page():
    return FileResponse(FRONTEND / "index.html")


app.mount("/static", StaticFiles(directory=FRONTEND), name="static")