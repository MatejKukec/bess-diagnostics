"""REST + WebSocket API — the module boundary the mobile app is built against.

No auth / rate limiting: this binds to localhost for a single local demo client
(dev plan §7 lists cloud/ops and multi-instance concerns as explicitly out of
scope). If this ever serves real telemetry beyond a local demo, add auth on the
WS upgrade and REST routes before exposing it past localhost — see
api-secrets-management skill §1/§5.
"""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Path, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from .assistant import answer_question
from .config import settings
from .engine import SimulatorEngine
from .models import (
    AskRequest,
    AskResponse,
    HealthScore,
    HomeStats,
    Method,
    MethodHistory,
    RegisterHistory,
    RegisterSnapshot,
    Scenario,
    StatusResponse,
)

engine = SimulatorEngine(scenario_id=settings.scenario, tick_seconds=settings.tick_seconds)
_start_time = datetime.now(timezone.utc)
_connected: set[WebSocket] = set()


async def _broadcast_loop() -> None:
    while True:
        await asyncio.sleep(engine.tick_seconds)
        engine.tick()
        message = engine.get_tick_message().model_dump_json(by_alias=True)
        dead = set()
        for ws in _connected:
            try:
                await ws.send_text(message)
            except Exception:
                dead.add(ws)
        _connected.difference_update(dead)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    task = asyncio.create_task(_broadcast_loop())
    yield
    task.cancel()


app = FastAPI(title="BESS Diagnostics Simulator", version="0.1.0", lifespan=lifespan)

# Browser (web) clients enforce CORS; Expo Go's native networking doesn't, so
# this was never needed until the mobile app added a web target. Wide open
# to match this file's existing no-auth, localhost-only demo posture above —
# tighten if this ever serves anything beyond a local browser tab.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/status")
async def get_status() -> StatusResponse:
    uptime_s = (datetime.now(timezone.utc) - _start_time).total_seconds()
    return StatusResponse(running=True, scenario=engine.scenario_id, uptime_s=uptime_s)


@app.get("/api/scenarios")
async def list_scenarios() -> list[Scenario]:
    return engine.list_scenarios()


@app.post("/api/scenario/{scenario_id}/activate")
async def activate_scenario(
    scenario_id: Annotated[str, Path(min_length=1, max_length=50)],
) -> Scenario:
    try:
        return engine.activate_scenario(scenario_id)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Unknown scenario '{scenario_id}'") from None


@app.get("/api/health-score")
async def get_health_score() -> HealthScore:
    return engine.get_health_score()


@app.get("/api/methods")
async def list_methods() -> list[Method]:
    return engine.get_methods()


@app.get("/api/methods/{method_id}")
async def get_method(method_id: Annotated[str, Path(min_length=1, max_length=10)]) -> Method:
    method = engine.get_method(method_id)
    if method is None:
        raise HTTPException(status_code=404, detail=f"Unknown method '{method_id}'")
    return method


@app.get("/api/methods/{method_id}/history")
async def get_method_history(
    method_id: Annotated[str, Path(min_length=1, max_length=10)],
    range: Annotated[Literal["7d", "30d", "90d", "1yr"], Query()] = "7d",
) -> MethodHistory:
    history = engine.get_history(method_id, range)
    if history is None:
        raise HTTPException(status_code=404, detail=f"Unknown method '{method_id}'")
    return history


@app.get("/api/home-stats")
async def get_home_stats() -> HomeStats:
    return engine.get_home_stats()


@app.get("/api/registers")
async def get_registers() -> RegisterSnapshot:
    return engine.get_registers()


@app.get("/api/registers/history")
async def get_register_history(
    range: Annotated[Literal["7d", "30d", "90d", "1yr"], Query()] = "7d",
) -> RegisterHistory:
    return engine.get_register_history(range)


@app.post("/api/ask")
async def ask(body: AskRequest) -> AskResponse:
    answer, citations = await answer_question(body.question, engine.get_methods(), engine.get_health_score())
    return AskResponse(answer=answer, citations=citations)


@app.websocket("/ws/live")
async def ws_live(websocket: WebSocket) -> None:
    await websocket.accept()
    _connected.add(websocket)
    try:
        while True:
            await websocket.receive_text()  # no client->server protocol; just detects disconnect
    except WebSocketDisconnect:
        pass
    finally:
        _connected.discard(websocket)
