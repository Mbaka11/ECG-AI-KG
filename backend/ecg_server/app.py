"""HTTP layer of docs/contracts/analysis-v1.md. All the logic is in pipeline.py and safety.py."""

from __future__ import annotations

import logging
import threading
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

import cv2
from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, Response
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException
from starlette.formparsers import MultiPartParser
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.staticfiles import StaticFiles

from . import API_VERSION, __version__, schemas, settings
from .access import MAX_REQUESTS, Access, Gate
from .digitiser import NetworkProcess, NotReady
from .page import flatten
from .photo_io import PhotoError, decode_photo, parse_corners
from .pipeline import RULES_VERSION, Pipeline

log = logging.getLogger("ecg_server")

# Starlette writes uploads above 1 MB to a temporary file. BodyLimit already bounds the size: stay in memory.
MultiPartParser.spool_max_size = settings.MAX_BODY_BYTES

_ERRORS = {400: "Unreadable image or corners", 413: "Too large", 503: "Model not ready, or too many requests"}

Photo = Annotated[UploadFile, File(description="JPEG or PNG, at most 20 MB")]
Corners = Annotated[str | None, Form(description=(
    "JSON list of four [x, y] points in the upright photo, clockwise from the top-left of the grid"))]


def _error(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse({"error": {"code": code, "message": message}}, status)


class BodyLimit:
    """Read the request body into memory, and answer 413 as soon as it passes the limit."""

    def __init__(self, app, limit: int):
        self.app, self.limit = app, limit

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] not in ("POST", "PUT", "PATCH"):
            return await self.app(scope, receive, send)
        body = bytearray()
        while True:
            msg = await receive()
            if msg["type"] == "http.disconnect":
                return
            body += msg.get("body", b"")
            if len(body) > self.limit:
                return await _error(413, "too_large", "The photo is larger than 20 MB.")(scope, receive, send)
            if not msg.get("more_body"):
                break
        sent = False

        async def replay():
            nonlocal sent
            if sent:
                return await receive()
            sent = True
            return {"type": "http.request", "body": bytes(body), "more_body": False}

        await self.app(scope, replay, send)


def create_app(network=None, quality=None, access: Access | None = None) -> FastAPI:
    """`network` and `quality` can be replaced in tests. `access` turns on the test-access mode (access.py)."""
    network = network or NetworkProcess()
    pipeline = Pipeline(network, quality)
    slots = threading.BoundedSemaphore(min(settings.MAX_REQUESTS, MAX_REQUESTS) if access else settings.MAX_REQUESTS)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        network.start()
        threading.Thread(target=pipeline.warm_up, daemon=True).start()
        yield
        network.stop()

    app = FastAPI(title="ECG-AI KG local analysis server", version=__version__, lifespan=lifespan,
                  docs_url=None, redoc_url=None,  # both pages load scripts from the internet
                  openapi_url=None if access else "/openapi.json",
                  # FastAPI could report addresses and paths of visitors to a collector named in the environment.
                  telemetry=dict.fromkeys(("tracing", "metrics", "logs", "auto_configure"), False) if access else None,
                  description="Proof of concept. Decision support only, not a diagnosis.")
    app.add_middleware(BodyLimit, limit=settings.MAX_BODY_BYTES)
    if access:
        app.add_middleware(Gate, access=access)  # host, login, limits; one origin, so no CORS
    else:
        # Host check: stops a web page from reaching us through a DNS name that points to 127.0.0.1.
        # 10.0.2.2 is how the Android emulator calls this computer.
        app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "10.0.2.2"])
        app.add_middleware(CORSMiddleware, allow_origin_regex=r"https?://(localhost|127\.0\.0\.1)(:\d+)?",
                           allow_methods=["GET", "POST"], allow_headers=["*"])

    @app.exception_handler(PhotoError)
    async def photo_error(_: Request, e: PhotoError):
        return _error(e.status, e.code, e.message)

    @app.exception_handler(RequestValidationError)
    async def bad_request(_: Request, e: RequestValidationError):
        return _error(400, "bad_request", "Send a multipart form with a file field `photo`.")

    @app.exception_handler(HTTPException)
    async def http_error(_: Request, e: HTTPException):
        return _error(e.status_code, "http_error", str(e.detail))

    errors = {k: {"model": schemas.Error, "description": v} for k, v in _ERRORS.items()}

    @app.post("/v1/analyses", response_model=schemas.Analysis, responses=errors, summary="Analyse one photo")
    async def analyse(photo: Photo, corners: Corners = None):
        if network.state != "ready":
            return _error(503, "model_not_ready", "The digitiser is not loaded. See /v1/health.")
        if not slots.acquire(blocking=False):
            return _error(503, "busy", "Too many analyses are waiting. Try again in a few seconds.")
        try:
            data = await photo.read()
            return await run_in_threadpool(work, data, corners)
        except NotReady:
            return _error(503, "model_not_ready", "The digitiser is restarting. Try again in a minute.")
        finally:
            slots.release()

    def work(data: bytes, corners: str | None) -> schemas.Analysis:
        bgr = decode_photo(data)
        return pipeline.run(bgr, parse_corners(corners, bgr.shape[1], bgr.shape[0]))

    @app.get("/v1/health", response_model=schemas.Health, summary="Which parts are loaded")
    def health():
        ready = network.state == "ready"
        real = ready and network.has_classifier
        gpu = f", {network.gpu_mb:.0f} MB of GPU memory at most so far" if network.gpu_mb else ""
        q = pipeline.quality
        return {
            "status": network.state, "api_version": API_VERSION,
            "parts": {
                "digitiser": {"loaded": ready, "source": network.source, "version": network.version,
                              "detail": network.detail or f"{network.device}{gpu}"},
                "quality": {"loaded": True, "source": q.source, "detail": q.detail},
                "rules": {"loaded": True, "source": "ml/ecg_rules", "version": RULES_VERSION},
                "classifier": {"loaded": real, "source": "ml/classify" if real else "none",
                               "version": network.classifier_detail if real else "",
                               "detail": "" if real else network.classifier_detail},
            },
        }

    if access:  # the web app instead of the developer page; last, because it takes every other address
        app.mount("/", StaticFiles(directory=access.web, html=True))
        return app

    # Developer page, not part of the contract.
    @app.get("/", response_class=HTMLResponse, include_in_schema=False)
    def dev_page():
        csp = "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src blob:; connect-src 'self'"
        return HTMLResponse(Path(__file__).with_name("dev.html").read_text(encoding="utf-8"),
                            headers={"Content-Security-Policy": csp})

    @app.post("/dev/flatten", include_in_schema=False)
    def dev_flatten(photo: Photo, corners: Annotated[str, Form()]):
        """The page as the network saw it. The answer has the corners, so nothing is kept between the two calls."""
        bgr = decode_photo(photo.file.read())
        quad = parse_corners(corners, bgr.shape[1], bgr.shape[0])
        if quad is None:
            raise PhotoError(400, "bad_corners", "corners is required.")
        return Response(cv2.imencode(".jpg", flatten(bgr, quad))[1].tobytes(), media_type="image/jpeg")

    return app
