"""Structured JSON logging with sensitive-field redaction."""

from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timezone
from typing import Any

REDACTED_KEYS = frozenset(
    {
        "password",
        "current_password",
        "new_password",
        "hashed_password",
        "token",
        "access_token",
        "secret",
        "jwt_secret_key",
        "bootstrap_secret",
        "bootstrap_admin_password",
        "bootstrap_operator_password",
        "bootstrap_reviewer_password",
        "bootstrap_auditor_password",
        "api_key",
        "groq_api_key",
        "narrative_summary",
        "additional_context",
    }
)


def sanitize_log_data(data: Any) -> Any:
    """Recursively redact sensitive keys from structured log payloads."""
    if isinstance(data, dict):
        return {
            k: ("[REDACTED]" if k.lower() in REDACTED_KEYS else sanitize_log_data(v))
            for k, v in data.items()
        }
    if isinstance(data, list):
        return [sanitize_log_data(item) for item in data]
    return data


class StructuredJsonFormatter(logging.Formatter):
    """Formats log records as single-line JSON for local and cloud log collectors."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        extra = getattr(record, "extra_data", None)
        if isinstance(extra, dict):
            payload["data"] = sanitize_log_data(extra)
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def configure_logging(level: str = "INFO") -> None:
    """Configure root logger with structured JSON output."""
    root = logging.getLogger()
    root.setLevel(getattr(logging, level.upper(), logging.INFO))
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(StructuredJsonFormatter())
    root.handlers.clear()
    root.addHandler(handler)


def get_logger(name: str) -> logging.Logger:
    """Return a module-scoped logger."""
    return logging.getLogger(name)
