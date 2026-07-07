"""
Logging aligned with ``pipelines/fluent-bit-implementation.yaml`` (Fluent Bit → UniOps).

Fluent Bit tails container stdout, applies the ``kubernetes`` filter (``Merge_Log On``),
then ``pack-uniops.lua`` builds ingest payloads. Severity is derived by:

1. **Pipe-delimited** ``| LEVEL |`` in the log line (UniOps/custom).
2. **Word-boundary** match for CRITICAL / FATAL / ERROR / … in the message.
3. Optional explicit **log_level** / **level** on the record when the log line is JSON
   and merged into the record.

**Text mode** (``APP_LOG_FORMAT=text``): emits ``| %(levelname)-8s |`` so strategy (1) matches.

**JSON mode** (``APP_LOG_FORMAT=json``, default in Kubernetes): one JSON object per line with
``message``, ``log_level``, ``tenant_id``, ``repo_id``, ``build_id`` so ``Merge_Log`` exposes
fields to Lua and strategy (3) applies.

Env (optional): ``APP_LOG_FORMAT``, ``TENANT_ID``, ``REPO_ID``, ``BUILD_ID``, ``SERVICE_NAME``,
``DEPLOYMENT_NAME`` (maps to Lua ``record["deployment_name"]`` before label fallback).
Default format: ``json`` if ``KUBERNETES_SERVICE_HOST`` is set, else ``text``.
"""

from __future__ import annotations

import json
import logging
import os
import sys
from typing import Any

APP_LOGGER_NAME = "fast_app"

FATAL = 60
logging.addLevelName(FATAL, "FATAL")


def log_fatal(logger: logging.Logger, msg: str, *args: Any, **kwargs: Any) -> None:
    kwargs.setdefault("stacklevel", 2)
    logger.log(FATAL, msg, *args, **kwargs)


def flush_app_log_streams() -> None:
    for h in logging.getLogger(APP_LOGGER_NAME).handlers:
        h.flush()
    sys.stdout.flush()


def _effective_log_format() -> str:
    explicit = (os.environ.get("APP_LOG_FORMAT") or "").strip().lower()
    if explicit in ("json", "text"):
        return explicit
    if os.environ.get("KUBERNETES_SERVICE_HOST"):
        print("KUBERNETES_SERVICE_HOST is set, defaulting to JSON mode")
        return "json"
    return "text"


class UniOpsPipeFormatter(logging.Formatter):
    """
    Pipe-delimited line format expected by ``infer_level_from_message`` in pack-uniops.lua
    (pattern ``|%s*LEVEL%s*|``).
    """

    def __init__(self) -> None:
        super().__init__(datefmt="%Y-%m-%dT%H:%M:%S%z")

    def format(self, record: logging.LogRecord) -> str:
        ts = self.formatTime(record, self.datefmt)
        level = f"{record.levelname:<8}"
        msg = record.getMessage()
        if record.exc_info:
            msg = f"{msg}\n{self.formatException(record.exc_info)}"
        return f"{ts} | {level} | {record.name} | {record.filename}:{record.lineno} | {msg}"


class UniOpsJsonFormatter(logging.Formatter):
    """
    Single-line JSON for CRI/docker + Fluent Bit ``Merge_Log On``.
    Lua reads ``record[\"log_level\"]`` / ``record[\"level\"]`` and ``record[\"message\"]``.
    """

    def __init__(self) -> None:
        super().__init__(datefmt="%Y-%m-%dT%H:%M:%S%z")

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": self.formatTime(record, self.datefmt),
            "log_level": record.levelname,
            "level": record.levelname,
            "message": record.getMessage(),
            "logger": record.name,
            "file": record.filename,
            "line": record.lineno,
            "tenant_id": os.environ.get("TENANT_ID", "default"),
            "repo_id": os.environ.get("REPO_ID", ""),
            "build_id": os.environ.get("BUILD_ID", ""),
            "service": os.environ.get("SERVICE_NAME", "fast-app"),
        }
        dep = os.environ.get("DEPLOYMENT_NAME", "").strip()
        if dep:
            payload["deployment_name"] = dep
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info).strip()
        return json.dumps(payload, ensure_ascii=False)


def setup_logging() -> None:
    app_logger = logging.getLogger(APP_LOGGER_NAME)
    app_logger.setLevel(logging.DEBUG)
    app_logger.propagate = False
    for h in list(app_logger.handlers):
        app_logger.removeHandler(h)

    fmt_mode = _effective_log_format()
    if fmt_mode == "json":
        formatter: logging.Formatter = UniOpsJsonFormatter()
    else:
        formatter = UniOpsPipeFormatter()

    handler = logging.StreamHandler(sys.stdout)
    handler.setLevel(logging.DEBUG)
    handler.setFormatter(formatter)
    app_logger.addHandler(handler)
