"""Opt-in, development-only composition for the native S04 workspace."""
import secrets
import time
from contextlib import asynccontextmanager
from threading import Lock
from uuid import UUID

from fastapi import Header, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict

from s02.authorization import resolve_context
from s02.database import request_transaction
from s02.api import _actor_from_header
from sqlalchemy.exc import SQLAlchemyError
from s02_test_auth.app import create_test_app
from s02_test_auth.entitlements import MockEntitlementEvaluator
from s02_test_auth.identity import TestIdentity
from s04.demo_data import DEMO_ACTOR, ORGANIZATION_A, ORGANIZATION_B, configure_entitlements
from s04.observability import emit_audit_event, emit_diagnostic, request_correlation_id


class SessionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


def create_s04_demo_app(engine, signing_key: bytes, bootstrap_secret: str):
    if len(signing_key) < 32 or len(bootstrap_secret) < 32:
        raise ValueError("S04 development credentials must be at least 32 bytes")

    identity = TestIdentity(signing_key)
    entitlements = configure_entitlements(MockEntitlementEvaluator())
    @asynccontextmanager
    async def lifespan(_app):
        try:
            yield
        finally:
            engine.dispose()

    app = create_test_app(engine, identity, entitlements, lifespan=lifespan)
    app.state.s04_demo_identity = identity
    app.state.s04_demo_entitlements = entitlements
    app.state.s04_bootstrap_secret = bootstrap_secret
    app.state.s04_last_session_issue = 0.0
    app.state.s04_session_lock = Lock()

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.post("/__development/session")
    def issue_session(
        payload: SessionRequest,
        request: Request,
        x_s04_dev_bootstrap: str | None = Header(default=None),
    ):
        supplied = x_s04_dev_bootstrap or ""
        if not secrets.compare_digest(supplied, app.state.s04_bootstrap_secret):
            emit_audit_event(
                request,
                action="development.session",
                outcome="denied",
                reason="unauthenticated",
            )
            return JSONResponse(
                status_code=401,
                content={"error": "unauthenticated", "correlation_id": request_correlation_id(request)},
            )

        now = time.monotonic()
        with app.state.s04_session_lock:
            if now - app.state.s04_last_session_issue < 1:
                return JSONResponse(
                    status_code=429,
                    content={"error": "request_failed", "correlation_id": request_correlation_id(request)},
                )
            app.state.s04_last_session_issue = now

        token = identity.issue(DEMO_ACTOR, lifetime=600)
        emit_audit_event(
            request,
            action="development.session",
            outcome="allowed",
            actor_id=DEMO_ACTOR,
            reason="allowed",
        )
        return {"access_token": token, "expires_in": 600}

    @app.get("/v1/organizations/{organization_id}/development/entitlements/forecasting")
    def check_demo_entitlement(
        organization_id: UUID,
        request: Request,
        authorization: str | None = Header(default=None),
    ):
        actor = _actor_from_header(authorization, identity)
        if actor is None:
            emit_audit_event(
                request, action="entitlement.check", outcome="denied", reason="unauthenticated"
            )
            return JSONResponse(
                status_code=401,
                content={"error": "unauthenticated", "correlation_id": request_correlation_id(request)},
            )
        try:
            with request_transaction(engine) as connection:
                authority = resolve_context(connection, actor, organization_id)
            if authority is None:
                emit_audit_event(
                    request, action="entitlement.check", outcome="denied",
                    actor_id=actor, reason="not_found",
                )
                return JSONResponse(
                    status_code=404,
                    content={"error": "not_found", "correlation_id": request_correlation_id(request)},
                )
            decision = entitlements.evaluate(organization_id, "forecasting")
            if decision != "allow":
                emit_audit_event(
                    request, action="entitlement.check", outcome="denied",
                    actor_id=authority.actor_id, organization_id=authority.organization_id,
                    reason="forbidden",
                )
                return JSONResponse(
                    status_code=403,
                    content={"error": "forbidden", "correlation_id": request_correlation_id(request)},
                )
            emit_audit_event(
                request, action="entitlement.check", outcome="allowed",
                actor_id=authority.actor_id, organization_id=authority.organization_id,
                reason="allowed",
            )
            return {"allowed": True}
        except SQLAlchemyError as exception:
            emit_diagnostic(
                request, component="s04.entitlement", error_code="database_failure",
                exception_type=type(exception).__name__,
            )
            emit_audit_event(
                request, action="entitlement.check", outcome="failed",
                actor_id=actor, reason="service_unavailable",
            )
            return JSONResponse(
                status_code=503,
                content={"error": "service_unavailable", "correlation_id": request_correlation_id(request)},
            )

    return app
