"""
Minimal app: ERROR / CRITICAL / FATAL on stdout for Fluent Bit → UniOps (see
``pipelines/fluent-bit-implementation.yaml`` and ``logging_config.py``).

No request/response schema validation, no custom exception handlers, no middleware.
"""

from __future__ import annotations

import json
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import Response

from logging_config import APP_LOGGER_NAME, FATAL, flush_app_log_streams, log_fatal, setup_logging

setup_logging()
logger = logging.getLogger(APP_LOGGER_NAME)


def emit_all_severity_logs() -> None:
    logger.error("External pipeline test: ERROR severity event.")
    logger.log(FATAL, "External pipeline test: FATAL severity event (logger.log).")
    log_fatal(logger, "External pipeline test: FATAL severity event (log_fatal).")
    flush_app_log_streams()


@asynccontextmanager
async def lifespan(_: FastAPI):
    setup_logging()
    emit_all_severity_logs()
    yield


app = FastAPI(title="Log test service example", lifespan=lifespan)

# Second emission after app object exists (covers import vs. uvicorn logging reorder).
emit_all_severity_logs()


def _json_response(obj: object, status_code: int = 200) -> Response:
    return Response(
        content=json.dumps(obj, default=str).encode("utf-8"),
        status_code=status_code,
        media_type="application/json",
    )


@app.get("/healthz")
def healthz():
    return _json_response({"status": "ok"})


@app.get("/log/emit")
def log_emit():
    emit_all_severity_logs()
    return _json_response({"ok": True})


@app.get("/log/error")
def log_error():
    logger.error("External pipeline test: ERROR only.")
    logger.fatal("External pipeline test: ERROR only.")
    flush_app_log_streams()
    return _json_response({"ok": True})


@app.get("/log/error1")
def log_critical():
    logger.error("External pipeline test1: CRITICAL only.")
    logger.error("External pipeline test1: CRITICAL only.")
    flush_app_log_streams()
    return _json_response({"ok": True})


@app.get("/log/fatal")
def log_fatal_route():
    logger.log(FATAL, "External pipeline test2: FATAL only (logger.log).")
    log_fatal(logger, "External pipeline test3: FATAL only (log_fatal).")
    flush_app_log_streams()
    return _json_response({"ok": True})


@app.post("/echo")
async def echo(request: Request):
    raw = await request.body()
    try:
        body = json.loads(raw or b"{}")
    except json.JSONDecodeError:
        body = {}
    if not isinstance(body, dict):
        body = {}
    val = body.get("user_input", "")
    if not isinstance(val, str):
        val = str(val)
    return _json_response({"output": val})
