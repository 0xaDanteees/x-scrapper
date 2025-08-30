"""
logger.py

Provides a reusable logger with:
- Real-time console logs (human-readable)
- Structured JSON logs to a rotating file

Usage:
    from logger import get_logger, log_json
    log = get_logger("scraper")
    log.info("Launching browser", headless=False)
    log_json(log, "info", "Tweet parsed", id="123", author="0xaDanteees")
"""

import json
import logging
import os
import sys
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler
from typing import Any, Dict


DEFAULT_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
DEFAULT_LOG_PATH = os.getenv("LOG_FILE", os.path.join("logs", "app.log"))
MAX_BYTES = int(os.getenv("LOG_MAX_BYTES", 2 * 1024 * 1024))  # 2MB
BACKUP_COUNT = int(os.getenv("LOG_BACKUP_COUNT", 3))


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        ts = datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat()
        base: Dict[str, Any] = {
            "ts": ts,
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
            "module": record.module,
            "func": record.funcName,
            "line": record.lineno,
            "pid": record.process,
            "thread": record.threadName,
        }

        # Include structured extras (fields passed via extra=...)
        extras: Dict[str, Any] = {}
        for k, v in record.__dict__.items():
            if k in (
                "name",
                "msg",
                "args",
                "levelname",
                "levelno",
                "pathname",
                "filename",
                "module",
                "exc_info",
                "exc_text",
                "stack_info",
                "lineno",
                "funcName",
                "created",
                "msecs",
                "relativeCreated",
                "thread",
                "threadName",
                "processName",
                "process",
            ):
                continue
            # capture only json-serializable values
            try:
                json.dumps(v)
                extras[k] = v
            except TypeError:
                extras[k] = str(v)

        if extras:
            base["fields"] = extras

        if record.exc_info:
            base["exc_info"] = self.formatException(record.exc_info)

        return json.dumps(base, ensure_ascii=False)


class ConsoleFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        time_local = datetime.fromtimestamp(record.created).strftime("%H:%M:%S")
        base = f"[{time_local}] {record.levelname:<8} {record.name}: {record.getMessage()}"
        # Render extras as key=value pairs
        parts = []
        for k, v in record.__dict__.items():
            if k in (
                "name",
                "msg",
                "args",
                "levelname",
                "levelno",
                "pathname",
                "filename",
                "module",
                "exc_info",
                "exc_text",
                "stack_info",
                "lineno",
                "funcName",
                "created",
                "msecs",
                "relativeCreated",
                "thread",
                "threadName",
                "processName",
                "process",
            ):
                continue
            parts.append(f"{k}={v}")
        if parts:
            base += " | " + " ".join(parts)
        if record.exc_info:
            base += "\n" + self.formatException(record.exc_info)
        return base


def _ensure_dir(path: str) -> None:
    d = os.path.dirname(path)
    if d and not os.path.exists(d):
        os.makedirs(d, exist_ok=True)


def get_logger(name: str = "app", level: str = DEFAULT_LEVEL, json_path: str = DEFAULT_LOG_PATH) -> logging.Logger:
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger

    logger.setLevel(getattr(logging, level, logging.INFO))
    logger.propagate = False

    ch = logging.StreamHandler(stream=sys.stdout)
    ch.setLevel(logger.level)
    ch.setFormatter(ConsoleFormatter())
    logger.addHandler(ch)

    _ensure_dir(json_path)
    fh = RotatingFileHandler(json_path, maxBytes=MAX_BYTES, backupCount=BACKUP_COUNT, encoding="utf-8")
    fh.setLevel(logger.level)
    fh.setFormatter(JsonFormatter())
    logger.addHandler(fh)

    return logger


def log_json(logger: logging.Logger, level: str, msg: str, **fields: Any) -> None:
    lvl = getattr(logging, level.upper(), logging.INFO)
    logger.log(lvl, msg, extra=fields)