"""Opt-in, development-only composition for the native S04 workspace."""
import os
import secrets
import time
from contextlib import asynccontextmanager
from threading import Lock
from uuid import UUID

from fastapi import Header, Request
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text

from s02.authorization import resolve_context
from s02.database import request_transaction
from s02.api import _actor_from_header
from sqlalchemy.exc import SQLAlchemyError
from s02_test_auth.app import create_test_app
from s02_test_auth.entitlements import MockEntitlementEvaluator
from s02_test_auth.identity import TestIdentity
from s04.demo_data import DEMO_ACTOR, ORGANIZATION_A, ORGANIZATION_B, configure_entitlements
from s04.dev_cloud_security import CloudRequestBudget, DevelopmentCloudSecrets, DevelopmentSecretError
from s04.dev_intelligence_simulator import DeterministicConversationSimulation
from s04.observability import emit_audit_event, emit_diagnostic, request_correlation_id
from intelligence.business_tools import create_business_tool_registry
from intelligence.contracts import DataRoutingPolicy, ProviderMode
from intelligence.openai_responses import OpenAIResponsesAdapter
from intelligence.orchestrator import CancellationSignal, ConversationCommand, ConversationOrchestrator
from intelligence.tools import ToolAccessError, ToolRegistry, TrustedExecutionContext


class SessionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class IntelligenceTurnRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    version: str = Field(default="1", pattern=r"^1$")
    user_message: str = Field(min_length=1, max_length=12_000)


def create_s04_demo_app(
    engine,
    signing_key: bytes,
    bootstrap_secret: str,
    *,
    cloud_adapter_override=None,
):
    if len(signing_key) < 32 or len(bootstrap_secret) < 32:
        raise ValueError("S04 development credentials must be at least 32 bytes")

    identity = TestIdentity(signing_key)
    entitlements = configure_entitlements(MockEntitlementEvaluator())
    cloud_adapter = cloud_adapter_override
    deterministic_simulation = os.environ.get("S03_DETERMINISTIC_PROVIDER") == "1"
    if cloud_adapter is None and deterministic_simulation:
        cloud_adapter = DeterministicConversationSimulation()
    if cloud_adapter is None:
        cloud_enabled = os.environ.get("S03_CLOUD_EXECUTION_ENABLED") == "1"
        model_id = os.environ.get("S03_OPENAI_MODEL")
        if cloud_enabled and model_id:
            secrets_store = DevelopmentCloudSecrets()
            try:
                api_key = secrets_store.load_credential()
            except DevelopmentSecretError:
                api_key = None
            if api_key:
                cloud_adapter = OpenAIResponsesAdapter(
                    api_key=api_key,
                    model_id=model_id,
                    budget=CloudRequestBudget(secrets_store),
                )
                del api_key
    cloud_model_id = cloud_adapter.descriptor.model_id if cloud_adapter is not None else None
    orchestrator = (
        ConversationOrchestrator(
            adapters={cloud_model_id: cloud_adapter},
            tools=(
                ToolRegistry(())
                if deterministic_simulation
                else create_business_tool_registry()
            ),
            include_evaluation_receipts=True,
        )
        if cloud_adapter is not None
        else None
    )

    @asynccontextmanager
    async def lifespan(_app):
        try:
            yield
        finally:
            if cloud_adapter is not None:
                await cloud_adapter.aclose()
            engine.dispose()

    app = create_test_app(engine, identity, entitlements, lifespan=lifespan)
    app.state.s04_demo_identity = identity
    app.state.s04_demo_entitlements = entitlements
    app.state.s04_bootstrap_secret = bootstrap_secret
    app.state.s03_cloud_enabled = orchestrator is not None
    app.state.s03_orchestrator = orchestrator
    app.state.s04_last_session_issue = 0.0
    app.state.s04_session_lock = Lock()

    @app.get("/health")
    def health(request: Request):
        try:
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))
        except SQLAlchemyError as error:
            emit_diagnostic(
                request,
                component="s04.health",
                error_code="database_unavailable",
                exception_type=type(error).__name__,
            )
            return JSONResponse(
                status_code=503,
                content={
                    "status": "unavailable",
                    "correlation_id": request_correlation_id(request),
                },
            )
        return {"status": "ok"}

    @app.post("/v1/organizations/{organization_id}/intelligence/conversation")
    def intelligence_conversation(
        organization_id: UUID,
        payload: IntelligenceTurnRequest,
        request: Request,
        authorization: str | None = Header(default=None),
    ):
        correlation_id = UUID(request_correlation_id(request))
        actor = _actor_from_header(authorization, identity)
        if actor is None:
            emit_audit_event(
                request, action="intelligence.turn", outcome="denied",
                reason="unauthenticated",
            )
            return JSONResponse(
                status_code=401,
                content={"error": "unauthenticated", "correlation_id": str(correlation_id)},
            )
        if orchestrator is None:
            return JSONResponse(
                status_code=503,
                content={"error": "intelligence_unavailable", "correlation_id": str(correlation_id)},
            )
        try:
            context = TrustedExecutionContext.resolve(
                engine=engine,
                entitlements=entitlements,
                verified_actor_id=actor,
                requested_organization_id=organization_id,
                correlation_id=correlation_id,
                routing_policy=DataRoutingPolicy.CLOUD_ALLOWED,
            )
        except ToolAccessError:
            return JSONResponse(
                status_code=404,
                content={"error": "not_found", "correlation_id": str(correlation_id)},
            )
        except Exception as error:
            emit_diagnostic(
                request, component="s03.context", error_code="context_resolution_failed",
                exception_type=type(error).__name__,
            )
            return JSONResponse(
                status_code=503,
                content={"error": "service_unavailable", "correlation_id": str(correlation_id)},
            )

        command = ConversationCommand(model_id=cloud_model_id, user_message=payload.user_message)

        async def stream_events():
            cancellation = CancellationSignal()
            try:
                async for event in orchestrator.execute(command, context, cancellation):
                    yield "data: " + event.model_dump_json() + "\n\n"
            finally:
                cancellation.cancel()

        emit_audit_event(
            request, action="intelligence.turn", outcome="allowed",
            actor_id=context.actor_id, organization_id=context.organization_id,
            reason="allowed",
        )
        return StreamingResponse(
            stream_events(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
        )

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
