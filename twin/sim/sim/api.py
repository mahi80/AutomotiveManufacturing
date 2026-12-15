"""HTTP service for the twin: plant records, rule checks, scoring and the camera feed.

Run:  uvicorn sim.api:app --port 8000
"""
from __future__ import annotations

import asyncio
import itertools
from functools import lru_cache

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel

from . import backhoe, car, core, fasteners, moulding, steel, tablets, tractor, vision

PLANTS = {"fasteners": fasteners, "moulding": moulding, "tablets": tablets, "steel": steel, "car": car, "tractor": tractor, "backhoe": backhoe}
PART = {"fasteners": "bolt", "moulding": "cover"}

app = FastAPI(title="Virtual plant simulator")
# Open CORS is for local demos only. Restrict origins before putting this on a network.
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET", "POST"], allow_headers=["*"])


def _module(plant: str):
    if plant not in PLANTS:
        raise HTTPException(404, f"Unknown plant. Choose one of: {', '.join(PLANTS)}")
    return PLANTS[plant]


@lru_cache(maxsize=16)
def _world(plant: str, seed: int, fault: str | None):
    module = _module(plant)
    try:
        return module.simulate(seed=seed, fault=fault) if fault else module.simulate(seed=seed)
    except ValueError as error:      # a fault this plant does not have
        raise HTTPException(400, str(error)) from error


class Run(BaseModel):
    """What an investigation concluded and what it cost."""
    cause: str
    cited: list[str] = []
    held: list[str] = []
    actions: list[str] = []
    pulls: int = 0
    tests: int = 0


@app.get("/health")
def health() -> dict:
    return {"ok": True, "plants": list(PLANTS)}


@app.get("/plants/{plant}/records")
def records(plant: str, seed: int = 7, fault: str | None = None) -> dict:
    """Everything the plant recorded. The true cause is never included."""
    return _module(plant).records(_world(plant, seed, fault))


@app.get("/plants/{plant}/breaches")
def breaches(plant: str, seed: int = 7, fault: str | None = None) -> list[dict]:
    """Control-plan rules checked against the records."""
    return _module(plant).rule_breaches(_world(plant, seed, fault))


@app.get("/plants/{plant}/twin")
def twin(plant: str, seed: int = 7) -> dict:
    """The snapshot the 3D twin displays (the same content as web/lib/plants/data/*.json)."""
    return _module(plant).snapshot(_world(plant, seed, None))


@app.post("/plants/{plant}/score")
def score(plant: str, run: Run, seed: int = 7, fault: str | None = None) -> dict:
    """Score an investigation against what the simulator knows."""
    truth = _world(plant, seed, fault)["truth"]
    if truth["cause"] is None:
        raise HTTPException(400, "This run of the plant has no fault to find")
    return core.score_run(truth, run.model_dump())


@app.get("/vision/frame.jpg")
def vision_frame(seed: int = 0, part: str = "bolt") -> Response:
    if part not in vision.DEFECTS:
        raise HTTPException(404, "part must be bolt or cover")
    jpg, _ = vision.frame(seed, part)
    return Response(jpg, media_type="image/jpeg")


@app.get("/vision/stream")
async def vision_stream(part: str = "bolt") -> StreamingResponse:
    if part not in vision.DEFECTS:
        raise HTTPException(404, "part must be bolt or cover")

    async def frames():
        for seed in itertools.count():
            jpg, _ = vision.frame(seed, part)
            yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + jpg + b"\r\n"
            await asyncio.sleep(1.2)
    return StreamingResponse(frames(), media_type="multipart/x-mixed-replace; boundary=frame")


@app.websocket("/events")
async def events(ws: WebSocket, part: str = "bolt") -> None:
    """Pushes one inspection result at a time, for live counters and reject animations."""
    await ws.accept()
    try:
        for seed in itertools.count():
            _, meta = vision.frame(seed, part if part in vision.DEFECTS else "bolt")
            await ws.send_json({"type": "inspection", **meta})
            await asyncio.sleep(1.2)
    except WebSocketDisconnect:
        return
