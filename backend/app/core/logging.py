"""Structured logging with correlation IDs and PII/phone masking."""

import contextvars
import logging
import re
import sys
from typing import Any

import structlog

correlation_id_ctx: contextvars.ContextVar[str] = contextvars.ContextVar(
    "correlation_id", default="-"
)

PHONE_FIELD_NAMES = {
    "phone",
    "phone_number",
    "destination",
    "source",
    "caller_id",
    "from_number",
    "to_number",
}
SECRET_FIELD_NAMES = {
    "api_key",
    "api_token",
    "secret",
    "password",
    "token",
    "authorization",
    "jwt_secret_key",
}
PHONE_PATTERN = re.compile(r"(\+?\d[\d\s\-]{5,}\d)")


def mask_phone(phone: str | None) -> str:
    """Mask middle digits of a phone number for safe logging."""
    if not phone:
        return ""
    cleaned = re.sub(r"[\s\-]", "", phone)
    if len(cleaned) <= 4:
        return "*" * len(cleaned)
    prefix = cleaned[:3] if cleaned.startswith("+") else cleaned[:2]
    suffix = cleaned[-4:]
    masked_len = max(2, len(cleaned) - len(prefix) - len(suffix))
    return f"{prefix}{'*' * masked_len}{suffix}"


def _scrub_value(key: str, value: Any) -> Any:
    lowered = key.lower()
    if any(secret_key in lowered for secret_key in SECRET_FIELD_NAMES):
        return "***REDACTED***"
    if lowered in PHONE_FIELD_NAMES and isinstance(value, str):
        return mask_phone(value)
    if isinstance(value, dict):
        return {k: _scrub_value(str(k), v) for k, v in value.items()}
    if isinstance(value, list):
        return [_scrub_value(key, item) for item in value]
    if isinstance(value, str) and lowered in {"message", "detail", "error"}:
        return PHONE_PATTERN.sub(lambda m: mask_phone(m.group(1)), value)
    return value


def pii_scrubber_processor(
    _logger: Any, _method_name: str, event_dict: dict[str, Any]
) -> dict[str, Any]:
    """Structlog processor to mask phone numbers and secrets in log records."""
    return {k: _scrub_value(str(k), v) for k, v in event_dict.items()}


def add_correlation_id(
    _logger: Any, _method_name: str, event_dict: dict[str, Any]
) -> dict[str, Any]:
    """Attach current request/task correlation ID to every log entry."""
    cid = correlation_id_ctx.get()
    if cid and cid != "-":
        event_dict.setdefault("correlation_id", cid)
    return event_dict


def configure_logging(log_level: str = "INFO", json_logs: bool = True) -> None:
    """Configure structlog and stdlib logging."""
    level = getattr(logging, log_level.upper(), logging.INFO)
    shared_processors: list[Any] = [
        structlog.contextvars.merge_contextvars,
        add_correlation_id,
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        pii_scrubber_processor,
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
    ]

    renderer: Any = (
        structlog.processors.JSONRenderer()
        if json_logs
        else structlog.dev.ConsoleRenderer()
    )

    structlog.configure(
        processors=[*shared_processors, renderer],
        wrapper_class=structlog.stdlib.BoundLogger,
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )

    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=level,
        force=True,
    )


def get_logger(name: str) -> structlog.stdlib.BoundLogger:
    """Return a structured logger bound to module name."""
    return structlog.get_logger(name)
