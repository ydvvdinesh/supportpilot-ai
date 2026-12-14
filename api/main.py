"""Loopback dashboard and token-protected, stateless analysis."""
import hmac
import os
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from scripts.pilot import analyze

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


class Ticket(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    id: str = Field(min_length=1, max_length=120)
    text: str = Field(min_length=1, max_length=6000)
    due_at: str = Field(default="", max_length=60)


class History(Ticket):
    solution: str = Field(min_length=1, max_length=3000)
    hours: float | None = Field(default=None, gt=0, le=87600)


class Queue(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tickets: list[Ticket] = Field(min_length=1, max_length=100)
    history: list[History] = Field(default_factory=list, max_length=500)


@app.middleware("http")
async def privacy(request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["Content-Security-Policy"] = "default-src 'self'; frame-ancestors 'none'; form-action 'none'"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


@app.post("/api/triage")
async def triage(request: Request):
    key = os.getenv("PILOT_TOKEN", "")
    auth = request.headers.get("authorization", "")
    if len(key) < 24 or not hmac.compare_digest(auth.encode(), ("Bearer " + key).encode()):
        return JSONResponse({"error": "Check your local access token."}, 401)
    try:
        payload = bytearray()
        async for chunk in request.stream():
            if len(payload) + len(chunk) > 1000000:
                return JSONResponse({"error": "Queue too large."}, 413)
            payload.extend(chunk)
        body = Queue.model_validate_json(payload)
        data = body.model_dump()
        rows = list(analyze(data["tickets"], data["history"], datetime.now(timezone.utc)))
        return {"tickets": rows}
    except Exception:
        return JSONResponse({"error": "Check the queue format, unique IDs and dates."}, 422)


app.mount("/", StaticFiles(directory=Path(__file__).resolve().parents[1] / "frontend", html=True))
