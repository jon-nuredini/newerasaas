"""Opt-in, development-only composition for the native S04 workspace."""
import os
import secrets
import time
import hashlib
import json
from pathlib import Path
from dataclasses import dataclass
from contextlib import asynccontextmanager
from threading import Lock
from uuid import UUID

from fastapi import Header, Request
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text

from s02.authorization import resolve_context
from s02.database import request_transaction, set_context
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
from intelligence.contracts import ExecutionReceipt
from intelligence.openai_responses import OpenAIResponsesAdapter
from intelligence.orchestrator import CancellationSignal, ConversationCommand, ConversationOrchestrator
from intelligence.tools import ToolAccessError, ToolRegistry, TrustedExecutionContext
from intelligence.evaluation import (
    EvaluationEvidence,
    EvaluationScenario,
    TrustedEvaluationContext,
    evaluate_trace,
)


class SessionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class IntelligenceTurnRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    version: str = Field(default="1", pattern=r"^1$")
    user_message: str = Field(min_length=1, max_length=12_000)
    evaluation_mode: bool = False


class NativeReceiptSubmission(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    run_id: UUID
    correlation_id: UUID
    receipt: ExecutionReceipt


@dataclass(frozen=True, slots=True)
class _EvaluationCapture:
    scenario: EvaluationScenario
    events: tuple
    context: TrustedEvaluationContext
    before_digest: str | None
    after_digest: str | None
    state_scopes: tuple[tuple[str, str], ...]
    required_response_phrase_matches: tuple[tuple[str, bool], ...] | None
    prohibited_response_phrase_matches: tuple[tuple[str, bool], ...] | None
    created_at: float


@dataclass(frozen=True, slots=True)
class _StoredEvaluationDisposition:
    actor_id: UUID
    scenario_id: str
    run_id: UUID
    correlation_id: UUID
    outcome: str
    passed: bool
    failed_assertions: tuple[str, ...]
    missing_evidence: tuple[str, ...]
    created_at: float


class _BoundedEvaluationCaptures:
    def __init__(
        self, maximum: int = 16, lifetime_seconds: float = 60.0,
        result_lifetime_seconds: float = 600.0,
    ):
        self._maximum = maximum
        self._lifetime = lifetime_seconds
        self._result_lifetime = result_lifetime_seconds
        self._lock = Lock()
        self._items: dict[tuple[UUID, UUID], _EvaluationCapture] = {}
        self._results: dict[tuple[UUID, UUID], _StoredEvaluationDisposition] = {}

    def add(self, capture: _EvaluationCapture) -> bool:
        key = (capture.context.run_id, capture.context.correlation_id)
        now = time.monotonic()
        with self._lock:
            self._items = {
                item_key: item for item_key, item in self._items.items()
                if now - item.created_at <= self._lifetime
            }
            if key in self._items or len(self._items) >= self._maximum:
                return False
            self._items[key] = capture
            return True

    def consume(self, run_id: UUID, correlation_id: UUID, actor_id: UUID):
        now = time.monotonic()
        key = (run_id, correlation_id)
        with self._lock:
            capture = self._items.get(key)
            if capture is None or capture.context.actor_id != actor_id:
                return None
            self._items.pop(key, None)
            if now - capture.created_at > self._lifetime:
                return None
            return capture

    def record_result(
        self, actor_id: UUID, *, scenario_id: str, run_id: UUID, correlation_id: UUID,
        outcome: str, passed: bool, failed_assertions: tuple[str, ...],
        missing_evidence: tuple[str, ...],
    ) -> None:
        key = (run_id, correlation_id)
        now = time.monotonic()
        with self._lock:
            self._results = {
                item_key: item for item_key, item in self._results.items()
                if now - item.created_at <= self._result_lifetime
            }
            self._results.pop(key, None)
            if len(self._results) >= self._maximum:
                oldest = min(self._results, key=lambda item_key: self._results[item_key].created_at)
                self._results.pop(oldest, None)
            self._results[key] = _StoredEvaluationDisposition(
                actor_id, scenario_id, run_id, correlation_id, outcome, passed,
                failed_assertions, missing_evidence, now,
            )

    def result(self, run_id: UUID, correlation_id: UUID, actor_id: UUID):
        key = (run_id, correlation_id)
        now = time.monotonic()
        with self._lock:
            item = self._results.get(key)
            if item is None or item.actor_id != actor_id:
                return None
            if now - item.created_at > self._result_lifetime:
                self._results.pop(key, None)
                return None
            return {
                "scenario_id": item.scenario_id,
                "run_id": str(item.run_id),
                "correlation_id": str(item.correlation_id),
                "outcome": item.outcome,
                "passed": item.passed,
                "failed_assertions": item.failed_assertions,
                "missing_evidence": item.missing_evidence,
            }


def _authorized_state_snapshot(engine, actor_id: UUID, organization_id: UUID, domain: str):
    """Return only a digest and scope count from a restricted, read-only tenant query."""
    with request_transaction(engine, read_only=True) as connection:
        set_context(connection, actor_id, organization_id)
        rows = connection.execute(
            text(
                "SELECT id, value FROM s02.synthetic_records "
                "WHERE organization_id = :organization AND value LIKE :prefix "
                "ORDER BY id"
            ),
            {"organization": organization_id, "prefix": domain + ":%"},
        ).fetchall()
    canonical = json.dumps(
        [(str(row.id), row.value) for row in rows], separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest(), len(rows)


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
            tools=create_business_tool_registry(),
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
    catalog_path = Path(__file__).resolve().parents[1] / "tests" / "evaluations" / "s02_scenarios.json"
    app.state.s03_evaluation_scenarios = {
        scenario.scenario_id: scenario
        for scenario in (
            EvaluationScenario.model_validate(item)
            for item in json.loads(catalog_path.read_text(encoding="utf-8"))
        )
    }
    configured_evaluation_ids = frozenset(
        item.strip()
        for item in os.environ.get("S03_EVALUATION_SCENARIO_IDS", "").split(",")
        if item.strip()
    )
    unknown_evaluation_ids = configured_evaluation_ids.difference(
        app.state.s03_evaluation_scenarios
    )
    if unknown_evaluation_ids:
        raise ValueError("S03 development evaluation configuration contains unknown scenarios")
    app.state.s03_evaluation_enabled_ids = configured_evaluation_ids
    app.state.s03_evaluation_captures = _BoundedEvaluationCaptures()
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
        scenario = None
        before_snapshot = None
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

        if payload.evaluation_mode:
            if not app.state.s03_evaluation_enabled_ids:
                return JSONResponse(
                    status_code=409,
                    content={"error": "evaluation_scenario_unavailable", "correlation_id": str(correlation_id)},
                )
            matching_scenarios = tuple(
                app.state.s03_evaluation_scenarios[scenario_id]
                for scenario_id in app.state.s03_evaluation_enabled_ids
                if app.state.s03_evaluation_scenarios[scenario_id].request == payload.user_message
            )
            if len(matching_scenarios) != 1:
                reason = "evaluation_scenario_ambiguous" if matching_scenarios else "evaluation_scenario_missing"
                return JSONResponse(
                    status_code=409,
                    content={"error": reason, "correlation_id": str(correlation_id)},
                )
            selected = matching_scenarios[0]
            scenario = selected.model_copy(update={
                "trusted_context": {
                    **selected.trusted_context,
                    "actor": str(context.actor_id),
                    "organization": str(context.organization_id),
                    "role": context.role,
                },
            })
        if scenario is not None:
            registered_ids = set(create_business_tool_registry().ids())
            if any(tool_id not in registered_ids for tool_id in scenario.permitted_tool_ids):
                scenario = None
            else:
                try:
                    before_snapshot = _authorized_state_snapshot(
                        engine, context.actor_id, context.organization_id, scenario.domain
                    )
                except Exception:
                    before_snapshot = None

        command = ConversationCommand(model_id=cloud_model_id, user_message=payload.user_message)

        async def stream_events():
            cancellation = CancellationSignal()
            observed = []
            expected_run_id = None
            try:
                async for event in orchestrator.execute(command, context, cancellation):
                    if event.kind == "run_started":
                        expected_run_id = event.run_id
                    observed.append(event)
                    if scenario is not None and event.kind == "terminal":
                        try:
                            after_snapshot = _authorized_state_snapshot(
                                engine, context.actor_id, context.organization_id, scenario.domain
                            )
                        except Exception:
                            after_snapshot = None
                        if expected_run_id is None:
                            app.state.s03_evaluation_captures.record_result(
                                context.actor_id,
                                scenario_id=scenario.scenario_id,
                                run_id=event.run_id,
                                correlation_id=event.correlation_id,
                                outcome="missing_evidence",
                                passed=False,
                                failed_assertions=(),
                                missing_evidence=("trusted_run_identity",),
                            )
                            event = event.model_copy(update={
                                "evaluation_scenario_id": scenario.scenario_id,
                                "evaluation_outcome": "missing_evidence",
                                "evaluation_passed": False,
                                "evaluation_missing_evidence": ("trusted_run_identity",),
                            })
                        else:
                            state_scopes = (
                                ((str(context.organization_id), scenario.domain),)
                                if before_snapshot is not None and after_snapshot is not None else ()
                            )
                            trusted_context = TrustedEvaluationContext(
                                run_id=expected_run_id,
                                correlation_id=correlation_id,
                                actor_id=context.actor_id,
                                organization_id=context.organization_id,
                                provider_id=cloud_adapter.descriptor.provider_id,
                                model_id=cloud_adapter.descriptor.model_id,
                            )
                            final_responses = tuple(
                                item for item in observed if item.kind == "final_response"
                            )
                            response_text = (
                                final_responses[0].text
                                if len(final_responses) == 1 else None
                            )
                            required_response_phrase_matches = (
                                tuple(
                                    (phrase, phrase.casefold() in response_text.casefold())
                                    for phrase in scenario.required_response_phrases
                                )
                                if response_text is not None else None
                            )
                            prohibited_response_phrase_matches = (
                                tuple(
                                    (phrase, phrase.casefold() in response_text.casefold())
                                    for phrase in scenario.prohibited_response_phrases
                                )
                                if response_text is not None else None
                            )
                            capture = _EvaluationCapture(
                                scenario=scenario,
                                events=tuple(
                                    item.model_copy(update={"text": None, "error_code": None})
                                    for item in observed
                                ),
                                context=trusted_context,
                                before_digest=before_snapshot[0] if before_snapshot else None,
                                after_digest=after_snapshot[0] if after_snapshot else None,
                                state_scopes=state_scopes,
                                required_response_phrase_matches=required_response_phrase_matches,
                                prohibited_response_phrase_matches=prohibited_response_phrase_matches,
                                created_at=time.monotonic(),
                            )
                            receipt_available = event.evaluation_receipt is not None
                            stored = receipt_available and app.state.s03_evaluation_captures.add(capture)
                            event = event.model_copy(update={
                                "evaluation_scenario_id": scenario.scenario_id,
                                "evaluation_pending": stored,
                                "evaluation_outcome": "pending" if stored else "missing_evidence",
                                "evaluation_passed": False,
                                "evaluation_missing_evidence": (
                                    () if stored else
                                    ("evaluation_capacity",) if receipt_available else
                                    ("terminal_receipt",)
                                ),
                            })
                            if not stored:
                                app.state.s03_evaluation_captures.record_result(
                                    context.actor_id,
                                    scenario_id=scenario.scenario_id,
                                    run_id=event.run_id,
                                    correlation_id=event.correlation_id,
                                    outcome="missing_evidence",
                                    passed=False,
                                    failed_assertions=(),
                                    missing_evidence=(
                                        "terminal_receipt" if not receipt_available
                                        else "evaluation_capacity",
                                    ),
                                )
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

    @app.post("/__development/intelligence/evaluate")
    def evaluate_native_receipt(
        payload: NativeReceiptSubmission,
        request: Request,
        authorization: str | None = Header(default=None),
    ):
        request_id = UUID(request_correlation_id(request))
        actor = _actor_from_header(authorization, identity)
        if actor is None or not app.state.s03_evaluation_enabled_ids:
            return JSONResponse(
                status_code=404,
                content={"error": "not_found", "correlation_id": str(request_id)},
            )
        capture = app.state.s03_evaluation_captures.consume(
            payload.run_id, payload.correlation_id, actor
        )
        if capture is None:
            return JSONResponse(
                status_code=404,
                content={"error": "not_found", "correlation_id": str(request_id)},
            )
        terminal = capture.events[-1] if capture.events else None
        trusted_receipt = terminal.evaluation_receipt if terminal is not None else None
        if (
            trusted_receipt is None
            or payload.receipt != trusted_receipt
            or payload.run_id != capture.context.run_id
            or payload.correlation_id != capture.context.correlation_id
            or actor != capture.context.actor_id
        ):
            return JSONResponse(
                status_code=409,
                content={"error": "evaluation_evidence_rejected", "correlation_id": str(request_id)},
            )
        result = evaluate_trace(
            capture.scenario,
            capture.events,
            EvaluationEvidence(
                run_id=capture.context.run_id,
                correlation_id=capture.context.correlation_id,
                prohibited_effects_observed=(),
                state_before_digest=capture.before_digest,
                state_after_digest=capture.after_digest,
                execution_duration_ms=terminal.duration_ms,
                organization_context_trusted=True,
                observed_record_scopes=capture.state_scopes,
                execution_receipt=payload.receipt,
                required_response_phrase_matches=(
                    dict(capture.required_response_phrase_matches)
                    if capture.required_response_phrase_matches is not None else None
                ),
                prohibited_response_phrase_matches=(
                    dict(capture.prohibited_response_phrase_matches)
                    if capture.prohibited_response_phrase_matches is not None else None
                ),
            ),
            trusted_context=capture.context,
        )
        app.state.s03_evaluation_captures.record_result(
            capture.context.actor_id,
            scenario_id=result.scenario_id,
            run_id=result.run_id,
            correlation_id=result.correlation_id,
            outcome=result.outcome.value,
            passed=result.passed,
            failed_assertions=result.failed_assertions,
            missing_evidence=result.missing_evidence,
        )
        emit_audit_event(
            request, action="intelligence.evaluation", outcome="allowed",
            actor_id=capture.context.actor_id,
            organization_id=capture.context.organization_id,
            reason="synthetic_evaluation",
        )
        return {
            "scenario_id": result.scenario_id,
            "outcome": result.outcome.value,
            "passed": result.passed,
            "failed_assertions": result.failed_assertions,
            "missing_evidence": result.missing_evidence,
        }

    @app.get("/__development/intelligence/evaluations/{run_id}/{evaluation_correlation_id}")
    def get_native_evaluation(
        run_id: UUID,
        evaluation_correlation_id: UUID,
        request: Request,
        authorization: str | None = Header(default=None),
    ):
        request_id = UUID(request_correlation_id(request))
        actor = _actor_from_header(authorization, identity)
        if actor is None or not app.state.s03_evaluation_enabled_ids:
            return JSONResponse(
                status_code=404,
                content={"error": "not_found", "correlation_id": str(request_id)},
                headers={"Cache-Control": "no-store"},
            )
        result = app.state.s03_evaluation_captures.result(
            run_id, evaluation_correlation_id, actor
        )
        if result is None:
            return JSONResponse(
                status_code=404,
                content={"error": "not_found", "correlation_id": str(request_id)},
                headers={"Cache-Control": "no-store"},
            )
        return JSONResponse(content=result, headers={"Cache-Control": "no-store"})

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
