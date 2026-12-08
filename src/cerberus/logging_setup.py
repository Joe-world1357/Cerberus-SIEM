"""Structured JSON logging with redaction (FR-P2-006).

Log records carry ``component``, ``operation``, and ``outcome`` fields. Messages and
structured details are redacted before serialization so paths, hashes, emails, and
credentials do not leak into log files.
"""

from __future__ import annotations

import json
import logging
import re
import sys
import time
from collections.abc import Callable, Mapping
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any

_SHA256_RE = re.compile(r"\b[0-9a-f]{64}\b")
_EMAIL_RE = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")
_SECRET_RE = re.compile(
    r"(?i)\b(password|passwd|secret|token|api[_-]?key|authorization)\b\s*[=:]\s*(\S+)"
)
_BEARER_RE = re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/=-]+")
_SENSITIVE_KEYS = ("password", "passwd", "secret", "token", "api_key", "apikey", "authorization")


def redact_text(text: str, home: Path | None = None) -> str:
    """Mask common sensitive values while keeping the message readable."""
    home_dir = Path.home() if home is None else home
    redacted = text.replace(str(home_dir), "~")
    redacted = _BEARER_RE.sub("Bearer <redacted>", redacted)
    redacted = _SECRET_RE.sub(lambda match: f"{match.group(1)}=<redacted>", redacted)
    redacted = _EMAIL_RE.sub("<email>", redacted)

    def _hash(match: re.Match[str]) -> str:
        return f"<sha256:{match.group(0)[:8]}>"

    return _SHA256_RE.sub(_hash, redacted)


def redact_value(value: Any) -> Any:
    """Recursively redact a structured value before logging."""
    if isinstance(value, str):
        return redact_text(value)
    if isinstance(value, Path):
        return redact_text(str(value))
    if isinstance(value, Mapping):
        return {
            str(key): (
                "<redacted>"
                if any(marker in str(key).lower() for marker in _SENSITIVE_KEYS)
                else redact_value(item)
            )
            for key, item in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [redact_value(item) for item in value]
    return value


class JsonFormatter(logging.Formatter):
    """Render one JSON object per line with stable operational fields."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": time.strftime(
                "%Y-%m-%dT%H:%M:%S", time.gmtime(record.created)
            )
            + f".{int(record.msecs):03d}Z",
            "level": record.levelname,
            "logger": record.name,
            "component": getattr(record, "component", record.name),
            "operation": getattr(record, "operation", None),
            "outcome": getattr(record, "outcome", None),
            "message": redact_text(record.getMessage()),
        }
        detail = getattr(record, "detail", None)
        if detail is not None:
            payload["detail"] = redact_value(detail)
        if record.exc_info:
            exception = self.formatException(record.exc_info)
            payload["error"] = {
                "type": record.exc_info[0].__name__ if record.exc_info[0] else "Exception",
                "detail": redact_text(exception),
            }
        return json.dumps(payload, ensure_ascii=False, sort_keys=False)


class _HandlerMarker(logging.Filter):
    """Mark Cerberus-installed handlers so repeated configuration is idempotent."""

    def filter(self, record: logging.LogRecord) -> bool:
        return True


def configure_logging(
    log_file: Path,
    *,
    level: str = "INFO",
    console: bool = False,
    max_bytes: int = 5 * 1024 * 1024,
    backup_count: int = 3,
) -> logging.Logger:
    """Configure the root logger once and return the ``cerberus`` logger."""
    root = logging.getLogger()
    root.setLevel(level.upper())
    for handler in list(root.handlers):
        if getattr(handler, "_cerberus", False):
            root.removeHandler(handler)
            handler.close()

    log_file.parent.mkdir(parents=True, exist_ok=True)
    file_handler = RotatingFileHandler(
        log_file,
        maxBytes=max_bytes,
        backupCount=backup_count,
        encoding="utf-8",
    )
    file_handler.setFormatter(JsonFormatter())
    file_handler._cerberus = True  # type: ignore[attr-defined]
    file_handler.addFilter(_HandlerMarker())
    root.addHandler(file_handler)

    if console:
        console_handler = logging.StreamHandler(sys.stderr)
        console_handler.setFormatter(JsonFormatter())
        console_handler._cerberus = True  # type: ignore[attr-defined]
        root.addHandler(console_handler)

    return logging.getLogger("cerberus")


def set_log_level(level: str) -> None:
    valid = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
    normalized = level.upper()
    if normalized not in valid:
        raise ValueError(f"log level must be one of {sorted(valid)}")
    logging.getLogger().setLevel(normalized)


def operation_logger(logger: logging.Logger, component: str) -> logging.LoggerAdapter[logging.Logger]:
    return logging.LoggerAdapter(logger, {"component": component})


def log_operation(
    logger: logging.Logger,
    component: str,
    operation: str,
    *,
    outcome: str = "ok",
    detail: Mapping[str, Any] | None = None,
    error: BaseException | None = None,
) -> None:
    logger.info(
        f"{component}.{operation} {outcome}",
        extra={
            "component": component,
            "operation": operation,
            "outcome": outcome,
            "detail": dict(detail) if detail is not None else None,
        },
        exc_info=error if error is not None else None,
    )


def install_excepthook(
    logger: logging.Logger,
    notify: Callable[[str], None] | None = None,
) -> None:
    """Log uncaught exceptions and surface a short message instead of dying silently."""
    previous = sys.excepthook

    def _hook(exc_type: type[BaseException], exc: BaseException, tb: Any) -> None:
        logger.critical(
            "unhandled exception",
            extra={"component": "application", "operation": "uncaught", "outcome": "error"},
            exc_info=(exc_type, exc, tb),
        )
        if notify is not None:
            notify("An unexpected error occurred. Details were written to the log.")
        previous(exc_type, exc, tb)

    sys.excepthook = _hook
