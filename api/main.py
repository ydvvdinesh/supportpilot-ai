"""Loopback dashboard and token-protected, queue review."""
import csv
import io
import hmac
import os
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from scripts.pilot import analyze, read
from .workspace import Workspace, Change, Conflict

store = Workspace(os.getenv('PILOT_DB') or ':memory:')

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
    history_csv: str = ""
    history: list[History] = Field(default_factory=list, max_length=500)


@app.middleware("http")
async def privacy(request, call_next):
    if request.url.path not in {"/", "/index.html", "/quick.html", "/desk.css", "/desk.js",
                                 "/app.js", "/style.css"} and not request.url.path.startswith("/api/"):
        return JSONResponse({"error": "Missing resource."}, 404)
    if request.url.path.startswith("/api/"):
        key = os.getenv("PILOT_TOKEN", "")
        auth = request.headers.get("authorization", "")
        if len(key) < 24 or not hmac.compare_digest(auth.encode(), ("Bearer " + key).encode()):
            return JSONResponse({"error": "Check your local access token."}, 401,
                                headers={"Cache-Control": "no-store"})
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["Content-Security-Policy"] = "default-src 'self'; frame-ancestors 'none'; form-action 'none'"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


async def parse(request, schema):
    payload = bytearray()
    async for chunk in request.stream():
        if len(payload) + len(chunk) > 1000000:
            raise OverflowError()
        payload.extend(chunk)
    return schema.model_validate_json(payload)


def error(status=422):
    messages = {413: "Queue too large.", 409: "Ticket changed. Refresh before editing.",
                404: "Ticket unavailable.", 422: "Check input. Resolving requires an owner and draft review."}
    return JSONResponse({"error": messages[status]}, status)


@app.get("/api/inbox")
def inbox():
    return store.snapshot()


@app.patch("/api/inbox/{number:int}")
async def edit(number: int, request: Request):
    try:
        store.change(number, await parse(request, Change))
        return store.snapshot()
    except Conflict:
        return error(409)
    except KeyError:
        return error(404)
    except OverflowError:
        return error(413)
    except Exception:
        return error()


@app.post("/api/inbox")
@app.post("/api/triage")
async def triage(request: Request):
    try:
        data = (await parse(request, Queue)).model_dump()
        if data["history_csv"]:
            if data["history"]:
                raise ValueError()
            reader = csv.DictReader(io.StringIO(data["history_csv"].lstrip("\ufeff")), strict=True)
            if not reader.fieldnames or len(reader.fieldnames) != len(set(reader.fieldnames)):
                raise ValueError()
            for item in reader:
                if len(data["history"]) >= 500:
                    raise ValueError()
                if item.get("hours") == "":
                    item.pop("hours")
                data["history"].append(History.model_validate(item).model_dump())
            if not data["history"]:
                raise ValueError()
        path = os.getenv("PILOT_KB")
        kb = read(path, {"id","text","team","action"}) if path else []
        rows = list(analyze(data["tickets"], data["history"], datetime.now(timezone.utc), knowledge=kb))
        if request.url.path == "/api/inbox":
            added = store.add(rows, [ticket["due_at"] for ticket in data["tickets"]])
            return dict(store.snapshot(), added=added)
        return {"tickets": rows}
    except OverflowError:
        return error(413)
    except Exception:
        return error()


app.mount("/", StaticFiles(directory=Path(__file__).resolve().parents[1] / "frontend", html=True))
