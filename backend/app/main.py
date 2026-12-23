"""Same-origin dashboard and API. No command, environment or path inputs."""
import json
import mimetypes
import secrets
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from typing import Literal
from uuid import UUID

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from filelock import FileLock
from pydantic import ValidationError

from . import bugdna, driftscan, runner, replay
from .contracts import Strict
from .guardcheck import unique
from .store import Store

HOST = "127.0.0.1:8765"
PREFIX = "/api/v1"


class Start(Strict):
    fixture_id: Literal["checkout"]


def create_app(path=bugdna.ROOT / "artifacts/drift.sqlite3", run=runner.run, *,
               dist=bugdna.ROOT / "frontend/dist"):
    token = secrets.token_urlsafe(32)

    @asynccontextmanager
    async def lifecycle(app):
        path.parent.mkdir(exist_ok=True, parents=True)
        with FileLock(str(path) + ".lock", timeout=0), ThreadPoolExecutor(1) as worker:
            app.state.store = Store(path)
            app.state.worker = worker
            yield

    app = FastAPI(lifespan=lifecycle, docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def protect(request: Request, call_next):
        headers = request.headers
        origin = "http://" + HOST
        if (headers.get("host") != HOST or headers.get("origin", origin) != origin
                or headers.get("sec-fetch-site", "none") not in ("same-origin", "none")):
            return JSONResponse({"detail": "FORBIDDEN"}, 403)
        if request.url.path.startswith(PREFIX):
            if request.url.path == PREFIX + "/session":
                allowed = headers.get("x-drift-bootstrap") == "1"
            else:
                allowed = secrets.compare_digest(headers.get("x-drift-token", "").encode(), token.encode())
            if not allowed or (request.method == "POST" and headers.get("origin") != origin):
                return JSONResponse({"detail": "FORBIDDEN"}, 403)
            if request.query_params:
                return JSONResponse({"detail": "INVALID_INPUT"}, 422)
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'")
        return response

    @app.exception_handler(sqlite3.Error)
    async def storage_error(request, exc):
        return JSONResponse({"detail": "STORAGE_UNAVAILABLE"}, 503)

    @app.get(PREFIX + "/session")
    def session():
        return {"token": token}

    @app.get(PREFIX + "/health")
    def health():
        return {"status": "ok"}

    @app.get(PREFIX + "/fixtures")
    def fixtures():
        return [{"id": "checkout", "name": "Checkout", "snapshot": driftscan.checkout(),
                 "keys": driftscan.compare(driftscan.checkout()), "confirmations": 2}]

    @app.get(PREFIX + "/runs")
    def history():
        return app.state.store.history()

    @app.post(PREFIX + "/runs", status_code=202)
    async def start(request: Request):
        if request.headers.get("content-type", "").split(";")[0] != "application/json":
            raise HTTPException(415, "MEDIA_TYPE")
        body = bytearray()
        async for chunk in request.stream():
            if len(body) + len(chunk) > 4096:
                raise HTTPException(413, "TOO_LARGE")
            body.extend(chunk)
        try:
            Start.model_validate(json.loads(body.decode(), object_pairs_hook=unique))
        except (ValueError, ValidationError, RecursionError):
            raise HTTPException(422, "INVALID_INPUT")
        return enqueue()

    def enqueue(parent=None):
        try:
            uid = app.state.store.reserve(bugdna.manifest(), parent)
        except sqlite3.IntegrityError:
            raise HTTPException(409, "BUSY")
        except (OSError, ValueError):
            raise HTTPException(503, "FIXTURE_UNAVAILABLE")
        app.state.worker.submit(app.state.store.execute, uid, run)
        return JSONResponse({"id": uid}, 202, headers={"Location": PREFIX + "/runs/" + uid})

    @app.get(PREFIX + "/runs/{uid}")
    def read(uid: UUID):
        record = app.state.store.read(str(uid))
        if not record:
            raise HTTPException(404, "NOT_FOUND")
        return record

    @app.get(PREFIX + "/runs/{uid}/bugdna")
    def download(uid: UUID):
        record = read(uid)
        if not record["ended"]:
            raise HTTPException(409, "NOT_TERMINAL")
        if record["state"] == "COMPLETE":
            verified(uid)
        return JSONResponse(bugdna.export(record), headers={
            "Content-Disposition": f'attachment; filename="bugdna-{uid}.json"'})

    def verified(uid):
        record = read(uid)
        try:
            if not app.state.store.sealed(record):
                raise ValueError("missing reference digest")
            replay.verify(bugdna.export(record))
        except (ValueError, OSError, TypeError, KeyError, AttributeError, IndexError, RecursionError):
            raise HTTPException(409, "REPLAY_UNAVAILABLE")
        return record

    @app.post(PREFIX + "/runs/{uid}/replays")
    async def rerun(uid: UUID, request: Request):
        if request.headers.get("content-type","").split(";")[0] != "application/json":
            raise HTTPException(415, "MEDIA_TYPE")
        body = bytearray()
        async for chunk in request.stream():
            if len(body) + len(chunk) > 4096:
                raise HTTPException(413, "TOO_LARGE")
            body.extend(chunk)
        if body.strip() != b"{}":
            raise HTTPException(422, "INVALID_INPUT")
        verified(uid)
        return enqueue(str(uid))

    @app.get(PREFIX + "/runs/{uid}/comparison")
    def comparison(uid: UUID):
        child = read(uid)
        parent = app.state.store.parent(str(uid))
        if not parent:
            raise HTTPException(409, "NOT_REPLAY")
        if not child["ended"]:
            raise HTTPException(409, "NOT_TERMINAL")
        if child["state"] == "COMPLETE":
            verified(uid)
        try:
            return replay.compare(verified(parent), child)
        except ValueError:
            raise HTTPException(409, "PARENT_MISMATCH")

    @app.get(PREFIX + "/benchmarks/wide/{format}")
    @app.get(PREFIX + "/benchmarks/{format}")
    def benchmarks(request: Request, format: Literal["json", "csv"]):
        stage = "S007" if "/wide/" in request.url.path else "S006"
        path = bugdna.ROOT / "evidence" / ("driftbench-" + stage + "." + format)
        if not path.is_file():
            raise HTTPException(404, "NOT_EVALUATED")
        return FileResponse(path, media_type="application/json" if format=="json" else "text/csv")

    if dist.is_dir():
        # Windows registry associations can map JavaScript modules to text/plain.
        mimetypes.add_type("text/javascript", ".js")
        mimetypes.add_type("text/css", ".css")
        app.mount("/", StaticFiles(directory=dist, html=True))
    return app


app = create_app()
