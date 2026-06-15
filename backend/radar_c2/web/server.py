"""FastAPI server — local browser dashboard."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import List, Optional

from fastapi import FastAPI, Header, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from radar_c2.analysis.monte_carlo import run_monte_carlo
from radar_c2.config import BACKEND_ROOT
from radar_c2.scenario.serializer import save_scenario, scenario_to_dict
from radar_c2.web.models import (
    AlertActionRequest,
    FramePayload,
    GuardZoneRequest,
    MarkRequest,
    MonteCarloResultPayload,
    ScenarioSaveRequest,
    SimConfigUpdate,
    SimStartRequest,
    SimStatus,
    TrackActionRequest,
)
from radar_c2.web.runner import SimulationRunner

STATIC_DIR = Path(__file__).parent / "static"
REPLAY_DIR = BACKEND_ROOT / "data/replay"
SCENARIO_DIR = BACKEND_ROOT / "scenarios"

app = FastAPI(title="Radar C2 Simulator", version="0.3.0")
runner = SimulationRunner()


def _role(x_operator_role: Optional[str]) -> str:
    return (x_operator_role or "controller").lower()


def _require_controller(x_operator_role: Optional[str]) -> None:
    if _role(x_operator_role) == "viewer":
        raise HTTPException(status_code=403, detail="Viewer role is read-only")


@app.get("/api/health")
async def health() -> dict:
    return {
        "status": "ok",
        "running": runner.status.running,
        "version": app.version,
    }


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/status", response_model=SimStatus)
async def get_status() -> SimStatus:
    return runner.status


@app.get("/api/profiles")
async def list_profiles() -> List[str]:
    pdir = BACKEND_ROOT / "config/profiles"
    return sorted(f.stem for f in pdir.glob("*.yaml")) if pdir.exists() else ["dev"]


@app.get("/api/scenarios")
async def list_scenarios() -> List[str]:
    SCENARIO_DIR.mkdir(parents=True, exist_ok=True)
    return sorted(p.name for p in SCENARIO_DIR.glob("*.yaml"))


@app.get("/api/scenarios/{name}")
async def get_scenario(name: str) -> dict:
    path = SCENARIO_DIR / name
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Scenario not found")
    return scenario_to_dict(path)


@app.put("/api/scenarios/{name}")
async def put_scenario(
    name: str,
    body: ScenarioSaveRequest,
    x_operator_role: Optional[str] = Header(None, alias="X-Operator-Role"),
) -> dict:
    _require_controller(x_operator_role)
    if not name.endswith(".yaml"):
        name = name + ".yaml"
    path = SCENARIO_DIR / name
    try:
        save_scenario(path, body.data)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    runner._push_audit("scenario_save", {"file": name})
    return {"ok": True, "file": name}


@app.post("/api/sim/start", response_model=SimStatus)
async def start_sim(
    req: SimStartRequest,
    x_operator_role: Optional[str] = Header(None, alias="X-Operator-Role"),
) -> SimStatus:
    _require_controller(x_operator_role)
    try:
        await runner.start(req)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return runner.status


@app.post("/api/sim/stop", response_model=SimStatus)
async def stop_sim(
    x_operator_role: Optional[str] = Header(None, alias="X-Operator-Role"),
) -> SimStatus:
    _require_controller(x_operator_role)
    await runner.stop()
    return runner.status


@app.patch("/api/sim/config", response_model=SimStatus)
async def update_sim_config(
    req: SimConfigUpdate,
    x_operator_role: Optional[str] = Header(None, alias="X-Operator-Role"),
) -> SimStatus:
    _require_controller(x_operator_role)
    runner.update_config(
        detection_threshold=req.detection_threshold,
        mti_enabled=req.mti_enabled,
        sector_start_deg=req.sector_start_deg,
        sector_end_deg=req.sector_end_deg,
        stc_enabled=req.stc_enabled,
        cfar_pfa=req.cfar_pfa,
        track_init_m=req.track_init_m,
        track_init_n=req.track_init_n,
        mti_blind_speed_mps=req.mti_blind_speed_mps,
        asterix_udp_enabled=req.asterix_udp_enabled,
        asterix_udp_host=req.asterix_udp_host,
        asterix_udp_port=req.asterix_udp_port,
        json_feed_enabled=req.json_feed_enabled,
        webhook_url=req.webhook_url,
    )
    return runner.status


@app.post("/api/tracks/action")
async def track_action(
    req: TrackActionRequest,
    x_operator_role: Optional[str] = Header(None, alias="X-Operator-Role"),
) -> dict:
    _require_controller(x_operator_role)
    try:
        return runner.track_action(
            req.action,
            track_id=req.track_id,
            classification=req.classification,
            held=req.held,
            range_m=req.range_m,
            azimuth_deg=req.azimuth_deg,
        )
    except (ValueError, PermissionError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/marks")
async def add_mark(
    req: MarkRequest,
    x_operator_role: Optional[str] = Header(None, alias="X-Operator-Role"),
) -> dict:
    _require_controller(x_operator_role)
    mp = runner.add_mark(req.range_m, req.azimuth_deg, req.label)
    return mp.model_dump()


@app.delete("/api/marks")
async def clear_marks(
    x_operator_role: Optional[str] = Header(None, alias="X-Operator-Role"),
) -> dict:
    _require_controller(x_operator_role)
    runner.operator.clear_marks()
    return {"ok": True}


@app.post("/api/guard-zones")
async def add_guard_zone(
    req: GuardZoneRequest,
    x_operator_role: Optional[str] = Header(None, alias="X-Operator-Role"),
) -> dict:
    _require_controller(x_operator_role)
    gz = runner.add_guard_zone(req.center_x_m, req.center_y_m, req.radius_m, req.label)
    return gz.model_dump()


@app.post("/api/alerts/action")
async def alert_action(
    req: AlertActionRequest,
    x_operator_role: Optional[str] = Header(None, alias="X-Operator-Role"),
) -> dict:
    _require_controller(x_operator_role)
    ok = runner.alert_action(req.track_id, req.message, req.action, req.operator_id)
    return {"ok": ok}


@app.post("/api/alerts/ack-all")
async def ack_all_alerts(
    x_operator_role: Optional[str] = Header(None, alias="X-Operator-Role"),
    x_operator_id: Optional[str] = Header("OP1", alias="X-Operator-Id"),
) -> dict:
    _require_controller(x_operator_role)
    n = 0
    for rec in list(runner.alerts.history):
        if rec.state in ("active", "investigating"):
            runner.alerts.ack(rec.track_id, rec.message, x_operator_id or "OP1")
            n += 1
    runner._push_audit("alert_ack_all", {"count": n})
    return {"acked": n}


@app.get("/api/audit")
async def get_audit(limit: int = 100) -> dict:
    events = runner._audit_buffer[-limit:]
    return {"events": [e.model_dump() for e in events]}


@app.get("/api/replays")
async def list_replays() -> List[str]:
    REPLAY_DIR.mkdir(parents=True, exist_ok=True)
    return sorted(p.name for p in REPLAY_DIR.glob("*.json"))


@app.get("/api/replays/{filename}")
async def get_replay(filename: str) -> FileResponse:
    path = REPLAY_DIR / filename
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Replay not found")
    return FileResponse(path, media_type="application/json")


@app.get("/api/session/export")
async def export_session() -> Response:
    data = runner.export_session_zip()
    return Response(
        content=data,
        media_type="application/zip",
        headers={"Content-Disposition": "attachment; filename=radar_session.zip"},
    )


@app.get("/api/tracks/json")
async def tracks_json_snapshot() -> dict:
    return runner.streamer.get_json_snapshot()


@app.get("/api/monte-carlo")
async def monte_carlo(runs: int = 5, duration: float = 3.0) -> dict:
    result = await asyncio.to_thread(run_monte_carlo, runs, duration)
    payload = MonteCarloResultPayload(
        runs=result.runs,
        avg_range_rmse_m=result.avg_range_rmse_m,
        avg_detection_rate=result.avg_detection_rate,
        per_run=result.per_run,
        status="complete",
    )
    runner.set_monte_carlo_result(payload)
    return payload.model_dump()


@app.get("/api/monte-carlo/last")
async def monte_carlo_last() -> dict:
    r = runner.monte_carlo_result
    if not r:
        return {"status": "none"}
    return r.model_dump()


@app.get("/api/hil")
async def hil_status() -> dict:
    if not runner._engine:
        return {"bridge_status": "STBY"}
    return runner._hil_status(runner._engine).model_dump()


@app.get("/api/asterix/export")
async def export_asterix() -> Response:
    if runner._engine and runner._engine.last_asterix:
        return Response(
            content=runner._engine.last_asterix,
            media_type="application/octet-stream",
            headers={"Content-Disposition": "attachment; filename=tracks.ast"},
        )
    return Response(content=b"", media_type="application/octet-stream")


@app.websocket("/ws/live")
async def ws_live(websocket: WebSocket) -> None:
    await websocket.accept()
    queue: asyncio.Queue[FramePayload] = asyncio.Queue(maxsize=120)

    def on_frame(frame: FramePayload) -> None:
        if queue.full():
            try:
                queue.get_nowait()
            except asyncio.QueueEmpty:
                pass
        queue.put_nowait(frame)

    runner.subscribe(on_frame)
    try:
        while True:
            frame = await queue.get()
            await websocket.send_text(frame.model_dump_json())
    except WebSocketDisconnect:
        pass
    finally:
        runner.unsubscribe(on_frame)


@app.websocket("/ws/replay/{filename}")
async def ws_replay(websocket: WebSocket, filename: str) -> None:
    await websocket.accept()
    path = REPLAY_DIR / filename
    if not path.exists():
        await websocket.send_text(json.dumps({"error": "file not found"}))
        await websocket.close()
        return

    start_index = 0
    try:
        init = await asyncio.wait_for(websocket.receive_text(), timeout=1.0)
        data = json.loads(init)
        start_index = int(data.get("start_index", 0))
    except (asyncio.TimeoutError, json.JSONDecodeError, ValueError):
        start_index = 0

    runner._running = True
    try:
        async for frame in runner.replay_frames(path, start_index=start_index):
            await websocket.send_text(frame.model_dump_json())
    except WebSocketDisconnect:
        pass
    finally:
        runner._running = False


app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


def create_app() -> FastAPI:
    return app
