"""Bounded correlation, safe errors, and structured security audit output."""

from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timezone
from typing import Literal
from uuid import UUID, uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


AuditAction = Literal[
    "organization.context",
    "records.list",
    "records.read",
    "records.create",
    "entitlement.check",
    "development.session",
    "intelligence.turn",
    "request.invalid",
]
AuditOutcome = Literal["allowed", "denied", "failed"]
AuditReason = Literal[
    "allowed",
    "unauthenticated",
    "forbidden",
    "not_found",
    "invalid_request",
    "service_unavailable",
    "internal_error",
]

_SECRET_ASSIGNMENT = re.compile(
    r"(?i)\b(authorization|proxy-authorization|password|passwd|secret|token|"
    r"api[_-]?key|database[_-]?url|dsn|cookie)\b(\s*[:=]\s*)"
    r"(?:bearer\s+)?(?:\"[^\"]*\"|'[^']*'|[^\s,;]+)"
)
_BEARER_VALUE = re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/-]+=*")
_CONNECTION_URL = re.compile(r"(?i)\b(?:postgres(?:ql)?|mysql)\+?[^\s'\"]+://[^\s'\"]+")

_audit_logger = logging.getLogger("foundation.security.audit")
_diagnostic_logger = logging.getLogger("foundation.diagnostic")


def redact_text(value: str) -> str:
    """Redact credential values in text before it reaches application log handlers."""
    value = _BEARER_VALUE.sub("Bearer [REDACTED]", value)
    value = _SECRET_ASSIGNMENT.sub(lambda match: match.group(1) + match.group(2) + "[REDACTED]", value)
    return _CONNECTION_URL.sub("[REDACTED_CONNECTION_URL]", value)


class RedactingFilter(logging.Filter):
    """Redact formatted application log messages and suppress unsafe tracebacks."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            record.msg = redact_text(record.getMessage())
            record.args = ()
            record.exc_info = None
            record.exc_text = None
        except Exception:
            record.msg = "[REDACTED_LOG_RECORD]"
            record.args = ()
            record.exc_info = None
            record.exc_text = None
        return True


for _logger in (_audit_logger, _diagnostic_logger):
    if not any(isinstance(item, RedactingFilter) for item in _logger.filters):
        _logger.addFilter(RedactingFilter())


class CorrelationIdMiddleware:
    """Generate a server-owned request ID and attach it to every HTTP response."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        correlation_id = str(uuid4())
        scope.setdefault("state", {})["correlation_id"] = correlation_id
        response_started = False

        async def send_correlated(message):
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
                headers = [
                    (name, value)
                    for name, value in message.get("headers", [])
                    if name.lower() != b"x-request-id"
                ]
                headers.append((b"x-request-id", correlation_id.encode("ascii")))
                message = {**message, "headers": headers}
            await send(message)

        try:
            await self.app(scope, receive, send_correlated)
        except Exception as exception:
            request = Request(scope, receive=receive)
            emit_diagnostic(
                request,
                component="backend",
                error_code="unexpected_failure",
                exception_type=type(exception).__name__,
            )
            emit_audit_event(
                request,
                action=action_for_request(request),
                outcome="failed",
                reason="internal_error",
            )
            if response_started:
                raise
            body = json.dumps(
                {"error": "internal_error", "correlation_id": correlation_id},
                separators=(",", ":"),
            ).encode("utf-8")
            await send_correlated(
                {
                    "type": "http.response.start",
                    "status": 500,
                    "headers": [
                        (b"content-type", b"application/json"),
                        (b"content-length", str(len(body)).encode("ascii")),
                    ],
                }
            )
            await send_correlated({"type": "http.response.body", "body": body, "more_body": False})


def request_correlation_id(request: Request) -> str:
    value = getattr(request.state, "correlation_id", None)
    return value if isinstance(value, str) else str(uuid4())


def action_for_request(request: Request) -> AuditAction:
    path = request.url.path.rstrip("/")
    method = request.method.upper()
    if method == "GET" and path.endswith("/context"):
        return "organization.context"
    if method == "GET" and path.endswith("/development/entitlements/forecasting"):
        return "entitlement.check"
    if method == "POST" and "/intelligence/conversation" in path:
        return "intelligence.turn"
    if "/records" in path:
        suffix = path.rsplit("/records", 1)[1]
        if method == "GET":
            return "records.read" if suffix.startswith("/") else "records.list"
        if method == "POST" and not suffix:
            return "records.create"
    return "request.invalid"


def emit_audit_event(
    request: Request,
    *,
    action: AuditAction,
    outcome: AuditOutcome,
    actor_id: UUID | None = None,
    organization_id: UUID | None = None,
    reason: AuditReason,
) -> None:
    """Emit only server-verified identity and bounded operation metadata."""
    event = {
        "schema_version": 1,
        "event_id": str(uuid4()),
        "occurred_at": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
        "correlation_id": request_correlation_id(request),
        "actor_id": str(actor_id) if actor_id is not None else None,
        "organization_id": str(organization_id) if organization_id is not None else None,
        "action": action,
        "outcome": outcome,
        "reason": reason,
    }
    _audit_logger.info(json.dumps(event, sort_keys=True, separators=(",", ":")))


def emit_diagnostic(
    request: Request,
    *,
    component: Literal["backend", "s02.context", "s02.records"],
    error_code: Literal["database_failure", "unexpected_failure"],
    exception_type: str | None = None,
) -> None:
    """Record bounded diagnostic metadata without exception text or request data."""
    event = {
        "schema_version": 1,
        "occurred_at": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
        "correlation_id": request_correlation_id(request),
        "component": component,
        "error_code": error_code,
        "exception_type": exception_type if exception_type and exception_type.isidentifier() else None,
    }
    _diagnostic_logger.error(json.dumps(event, sort_keys=True, separators=(",", ":")))


def install_observability(app: FastAPI) -> None:
    """Install server-owned correlation and safe framework error responses."""
    app.add_middleware(CorrelationIdMiddleware)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, exception: RequestValidationError):
        correlation_id = request_correlation_id(request)
        emit_audit_event(
            request,
            action=action_for_request(request),
            outcome="denied",
            reason="invalid_request",
        )
        return JSONResponse(
            status_code=422,
            content={"error": "invalid_request", "correlation_id": correlation_id},
        )

    @app.exception_handler(StarletteHTTPException)
    async def safe_http_error(request: Request, exception: StarletteHTTPException):
        correlation_id = request_correlation_id(request)
        code = "not_found" if exception.status_code == 404 else "request_failed"
        if exception.status_code in (404, 405):
            emit_audit_event(
                request,
                action=action_for_request(request),
                outcome="denied",
                reason="not_found" if exception.status_code == 404 else "invalid_request",
            )
        return JSONResponse(
            status_code=exception.status_code,
            content={"error": code, "correlation_id": correlation_id},
        )
