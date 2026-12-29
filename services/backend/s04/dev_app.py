"""Opt-in, development-only composition for the native S04 workspace."""
import os
import re
import secrets
import time
import hashlib
import json
from pathlib import Path
from dataclasses import dataclass
from contextlib import asynccontextmanager
from typing import Literal
from threading import Lock
from uuid import UUID, uuid4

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
from s04.dev_execution_evidence import (
    DevelopmentExecutionEvidenceStore,
    ExecutionEvidenceBundle,
    EvidenceEvent,
)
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
    EvaluationOutcome,
    EvaluationResult,
    EvaluationScenario,
    ResponseQualityAssessment,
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
    evaluation_activation_id: UUID | None = None


class EvaluationActivationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    scenario_id: str = Field(min_length=1, max_length=32)


class EvaluationActivation(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    activation_id: UUID
    scenario_id: str
    prompt: str


class EvaluationLifecycleRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    run_id: UUID
    correlation_id: UUID


class QualitativeAssessmentSubmission(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    assessment_id: UUID
    assessor_id: str = Field(min_length=1, max_length=128)
    assessor_provenance: str = Field(min_length=1, max_length=256)
    assessment_method: Literal["independent_human", "independent_ai"]
    independence_declaration: Literal[True]
    assessor_model_id: str | None = Field(default=None, min_length=1, max_length=128)
    assessor_session_id: str | None = Field(default=None, min_length=1, max_length=128)
    rationale: str = Field(min_length=1, max_length=4_000)
    rubric_id: str = Field(min_length=1, max_length=80)
    rubric_version: str = Field(pattern=r"^[1-9][0-9]*$")
    run_id: UUID
    correlation_id: UUID
    response_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    criterion_results: dict[str, Literal["pass", "fail"]] = Field(min_length=1, max_length=8)


class NativeEvidenceStart(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    native_request_id: UUID
    activation_id: UUID


class NativeEvidenceObservation(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    native_request_id: UUID
    event_kinds: tuple[Literal[
        "run_started", "text_delta", "tool_result_verified", "final_response", "terminal"
    ], ...] = Field(max_length=256)
    transport_outcome: Literal["completed", "cancelled", "failed"]
    terminal_observed: bool
    run_id: UUID | None = None
    correlation_id: UUID | None = None


@dataclass(frozen=True, slots=True)
class _StoredEvaluationActivation:
    actor_id: UUID
    organization_id: UUID
    scenario: EvaluationScenario
    created_at: float


class _BoundedEvaluationActivations:
    def __init__(self, maximum: int = 8, lifetime_seconds: float = 60.0):
        self._maximum = maximum
        self._lifetime = lifetime_seconds
        self._lock = Lock()
        self._items: dict[UUID, _StoredEvaluationActivation] = {}

    def issue(self, actor_id: UUID, organization_id: UUID, scenario: EvaluationScenario) -> UUID | None:
        now = time.monotonic()
        with self._lock:
            self._items = {
                key: item for key, item in self._items.items()
                if now - item.created_at <= self._lifetime
            }
            if len(self._items) >= self._maximum:
                return None
            activation_id = uuid4()
            self._items[activation_id] = _StoredEvaluationActivation(
                actor_id, organization_id, scenario, now
            )
            return activation_id

    def consume(
        self, activation_id: UUID, actor_id: UUID, organization_id: UUID, prompt: str
    ) -> EvaluationScenario | None:
        now = time.monotonic()
        with self._lock:
            item = self._items.pop(activation_id, None)
            if (
                item is None
                or now - item.created_at > self._lifetime
                or item.actor_id != actor_id
                or item.organization_id != organization_id
                or item.scenario.request != prompt
            ):
                return None
            return item.scenario

    def peek(self, activation_id: UUID, actor_id: UUID, organization_id: UUID):
        now = time.monotonic()
        with self._lock:
            item = self._items.get(activation_id)
            if (item is None or now - item.created_at > self._lifetime
                    or item.actor_id != actor_id or item.organization_id != organization_id):
                return None
            return item.scenario


@dataclass(slots=True)
class _RunLifecycleRecord:
    actor_id: UUID
    organization_id: UUID
    scenario_id: str
    run_id: UUID
    correlation_id: UUID
    cancellation: CancellationSignal
    created_at: float
    status: str = "running"
    local_cancel_requested: bool = False
    cleanup_completed: bool = False
    tool_dispatch_states: tuple[str, ...] = ()
    state_before_digest: str | None = None
    state_after_digest: str | None = None


class _BoundedRunLifecycle:
    def __init__(self, maximum: int = 32, lifetime_seconds: float = 600.0):
        self._maximum = maximum
        self._lifetime = lifetime_seconds
        self._lock = Lock()
        self._items: dict[tuple[UUID, UUID], _RunLifecycleRecord] = {}

    def start(self, record: _RunLifecycleRecord) -> bool:
        now = time.monotonic()
        key = (record.run_id, record.correlation_id)
        with self._lock:
            self._items = {
                item_key: item for item_key, item in self._items.items()
                if now - item.created_at <= self._lifetime
            }
            if key in self._items or len(self._items) >= self._maximum:
                return False
            self._items[key] = record
            return True

    def cancel(self, run_id: UUID, correlation_id: UUID, actor_id: UUID, organization_id: UUID) -> bool:
        with self._lock:
            item = self._items.get((run_id, correlation_id))
            if (
                item is None or item.actor_id != actor_id or item.organization_id != organization_id
                or item.status != "running" or item.local_cancel_requested
            ):
                return False
            item.local_cancel_requested = True
            item.cancellation.cancel()
            return True

    def terminal(
        self, run_id: UUID, correlation_id: UUID, status: str,
        tool_states: tuple[str, ...], state_after_digest: str | None,
    ) -> None:
        with self._lock:
            item = self._items.get((run_id, correlation_id))
            if item is not None:
                item.status = status
                item.tool_dispatch_states = tool_states
                item.state_after_digest = state_after_digest

    def cleanup(self, run_id: UUID, correlation_id: UUID) -> None:
        with self._lock:
            item = self._items.get((run_id, correlation_id))
            if item is not None:
                item.cleanup_completed = True

    def read(self, run_id: UUID, correlation_id: UUID, actor_id: UUID, organization_id: UUID):
        with self._lock:
            item = self._items.get((run_id, correlation_id))
            if item is None or item.actor_id != actor_id or item.organization_id != organization_id:
                return None
            if time.monotonic() - item.created_at > self._lifetime:
                self._items.pop((run_id, correlation_id), None)
                return None
            return {
                "run_id": str(item.run_id),
                "correlation_id": str(item.correlation_id),
                "scenario_id": item.scenario_id,
                "status": item.status,
                "local_cancellation_requested": item.local_cancel_requested,
                "backend_cleanup_completed": item.cleanup_completed,
                "tool_dispatch_states": item.tool_dispatch_states,
                "business_state_unchanged": (
                    item.state_before_digest is not None
                    and item.state_after_digest is not None
                    and item.state_before_digest == item.state_after_digest
                ),
                "age_ms": max(0, int((time.monotonic() - item.created_at) * 1000)),
            }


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
    final_response_sha256: str | None
    final_response_text: str | None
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
    assessment_pending: bool
    assessment: ResponseQualityAssessment | None
    created_at: float


class _BoundedEvaluationCaptures:
    def __init__(
        self, maximum: int = 16, lifetime_seconds: float = 1800.0,
        result_lifetime_seconds: float = 1800.0,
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

    def get_capture(self, run_id: UUID, correlation_id: UUID, actor_id: UUID):
        now = time.monotonic()
        key = (run_id, correlation_id)
        with self._lock:
            capture = self._items.get(key)
            if capture is None or capture.context.actor_id != actor_id:
                return None
            if now - capture.created_at > self._lifetime:
                self._items.pop(key, None)
                return None
            return capture

    def get_native_capture(self, run_id: UUID, correlation_id: UUID):
        now = time.monotonic()
        key = (run_id, correlation_id)
        with self._lock:
            capture = self._items.get(key)
            if capture is None:
                return None
            if now - capture.created_at > self._lifetime:
                self._items.pop(key, None)
                return None
            return capture

    def discard_capture(self, capture: _EvaluationCapture) -> None:
        key = (capture.context.run_id, capture.context.correlation_id)
        with self._lock:
            if self._items.get(key) is capture:
                self._items.pop(key, None)

    def finalize_assessment(
        self, capture: _EvaluationCapture, *, outcome: str, passed: bool,
        failed_assertions: tuple[str, ...], missing_evidence: tuple[str, ...],
        assessment: ResponseQualityAssessment,
        persist=None,
    ) -> bool:
        key = (capture.context.run_id, capture.context.correlation_id)
        now = time.monotonic()
        with self._lock:
            current = self._items.get(key)
            if current is not capture:
                return False
            if now - capture.created_at > self._lifetime:
                self._items.pop(key, None)
                return False
            if persist is not None and not persist():
                return False
            self._items.pop(key, None)
            self._results[key] = _StoredEvaluationDisposition(
                capture.context.actor_id, capture.scenario.scenario_id,
                capture.context.run_id, capture.context.correlation_id,
                outcome, passed, failed_assertions, missing_evidence, False, assessment, now,
            )
            return True

    def record_result(
        self, actor_id: UUID, *, scenario_id: str, run_id: UUID, correlation_id: UUID,
        outcome: str, passed: bool, failed_assertions: tuple[str, ...],
        missing_evidence: tuple[str, ...], assessment_pending: bool = False,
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
                failed_assertions, missing_evidence, assessment_pending, None, now,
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
            if item.assessment_pending and (
                key not in self._items
                or now - self._items[key].created_at > self._lifetime
            ):
                return {
                    "scenario_id": item.scenario_id,
                    "run_id": str(item.run_id),
                    "correlation_id": str(item.correlation_id),
                    "outcome": "assessment_expired",
                    "passed": False,
                    "failed_assertions": (),
                    "missing_evidence": ("assessment_window_expired_or_backend_restarted",),
                    "assessment_pending": False,
                }
            return {
                "scenario_id": item.scenario_id,
                "run_id": str(item.run_id),
                "correlation_id": str(item.correlation_id),
                "outcome": item.outcome,
                "passed": item.passed,
                "failed_assertions": item.failed_assertions,
                "missing_evidence": item.missing_evidence,
                "assessment_pending": item.assessment_pending,
                "assessment": item.assessment.model_dump(mode="json") if item.assessment else None,
            }



def _capture_evaluation_evidence(capture: _EvaluationCapture, receipt: ExecutionReceipt):
    terminal = capture.events[-1]
    return EvaluationEvidence(
        run_id=capture.context.run_id,
        correlation_id=capture.context.correlation_id,
        prohibited_effects_observed=(),
        state_before_digest=capture.before_digest,
        state_after_digest=capture.after_digest,
        execution_duration_ms=terminal.duration_ms,
        organization_context_trusted=True,
        observed_record_scopes=capture.state_scopes,
        execution_receipt=receipt,
        final_response_sha256=capture.final_response_sha256,
        required_response_phrase_matches=(
            dict(capture.required_response_phrase_matches)
            if capture.required_response_phrase_matches is not None else None
        ),
        prohibited_response_phrase_matches=(
            dict(capture.prohibited_response_phrase_matches)
            if capture.prohibited_response_phrase_matches is not None else None
        ),
    )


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


def _append_evidence_event(bundle: dict, category: str, boundary: str, *, occurred_at: str | None = None, **updates):
    events = list(bundle["events"])
    if len(events) >= 256:
        raise ValueError("execution evidence event capacity is exhausted")
    events.append({
        "sequence": len(events),
        "category": category,
        "occurred_at": occurred_at or time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime()),
    })
    bundle.update(updates)
    bundle["last_verified_boundary"] = boundary
    bundle["events"] = events
    return bundle


def _public_evidence_bundle(bundle: ExecutionEvidenceBundle) -> dict:
    """Return bounded evaluation facts without a receipt or raw provider details."""
    return {
        "schema_version": bundle.schema_version,
        "bundle_id": str(bundle.bundle_id),
        "native_request_id": str(bundle.native_request_id),
        "created_at": bundle.created_at,
        "updated_at": bundle.updated_at,
        "source_revision": bundle.source_revision,
        "source_dirty": bundle.source_dirty,
        "organization_id": str(bundle.organization_id),
        "actor_id": str(bundle.actor_id),
        "scenario_id": bundle.scenario_id,
        "scenario_version": bundle.scenario_version,
        "scenario_prompt_sha256": bundle.scenario_prompt_sha256,
        "run_id": str(bundle.run_id) if bundle.run_id else None,
        "correlation_id": str(bundle.correlation_id) if bundle.correlation_id else None,
        "role": bundle.role,
        "provider_id": bundle.provider_id,
        "model_id": bundle.model_id,
        "last_verified_boundary": bundle.last_verified_boundary,
        "events": [item.model_dump(mode="json") for item in bundle.events],
        "native_event_kinds": bundle.native_event_kinds,
        "native_transport_outcome": bundle.native_transport_outcome,
        "native_terminal_observed": bundle.native_terminal_observed,
        "local_cancellation_requested": bundle.local_cancellation_requested,
        "backend_cleanup_completed": bundle.backend_cleanup_completed,
        "accounting_before": bundle.accounting_before,
        "accounting_after": bundle.accounting_after,
        "request_reservations": [item.model_dump(mode="json") for item in bundle.request_reservations],
        "state_scope": bundle.state_scope,
        "state_digest_before": bundle.state_digest_before,
        "state_digest_after": bundle.state_digest_after,
        "state_record_count_before": bundle.state_record_count_before,
        "state_record_count_after": bundle.state_record_count_after,
        "deterministic_result": bundle.deterministic_result.model_dump(mode="json") if bundle.deterministic_result else None,
        "final_result": bundle.final_result.model_dump(mode="json") if bundle.final_result else None,
        "response_sha256": bundle.response_sha256,
        "assessment": bundle.assessment.model_dump(mode="json") if bundle.assessment else None,
        "final_disposition": bundle.final_disposition,
        "approved_response_available": bundle.approved_synthetic_response is not None,
        "receipt_available": bundle.receipt is not None,
    }


def create_s04_demo_app(
    engine,
    signing_key: bytes,
    bootstrap_secret: str,
    *,
    cloud_adapter_override=None,
    evidence_store: DevelopmentExecutionEvidenceStore | None = None,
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
    app.state.s03_evaluation_activations = _BoundedEvaluationActivations()
    app.state.s03_run_lifecycle = _BoundedRunLifecycle()
    app.state.s03_cloud_budget = getattr(cloud_adapter, "request_budget", None)
    if evidence_store is None and os.environ.get("S03_EXECUTION_EVIDENCE_ENABLED") == "1":
        evidence_store = DevelopmentExecutionEvidenceStore.local_app_data()
    if evidence_store is not None:
        evidence_store.prune_expired()
    app.state.s03_execution_evidence = evidence_store
    app.state.s04_last_session_issue = 0.0
    app.state.s04_session_lock = Lock()

    @app.get("/__development/intelligence/scenarios")
    def list_native_evaluation_scenarios(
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
        return JSONResponse(
            content={"scenarios": [
                {
                    "scenario_id": item.scenario_id,
                    "domain": item.domain,
                    "prompt": item.request,
                }
                for item in app.state.s03_evaluation_scenarios.values()
                if item.scenario_id in app.state.s03_evaluation_enabled_ids
            ]},
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/v1/organizations/{organization_id}/__development/intelligence/activate")
    def activate_native_evaluation(
        organization_id: UUID,
        payload: EvaluationActivationRequest,
        request: Request,
        authorization: str | None = Header(default=None),
    ):
        request_id = UUID(request_correlation_id(request))
        actor = _actor_from_header(authorization, identity)
        if actor is None or payload.scenario_id not in app.state.s03_evaluation_enabled_ids:
            return JSONResponse(
                status_code=404,
                content={"error": "not_found", "correlation_id": str(request_id)},
                headers={"Cache-Control": "no-store"},
            )
        try:
            context = TrustedExecutionContext.resolve(
                engine=engine,
                entitlements=entitlements,
                verified_actor_id=actor,
                requested_organization_id=organization_id,
                correlation_id=request_id,
                routing_policy=DataRoutingPolicy.CLOUD_ALLOWED,
            )
        except Exception:
            return JSONResponse(
                status_code=404,
                content={"error": "not_found", "correlation_id": str(request_id)},
                headers={"Cache-Control": "no-store"},
            )
        scenario = app.state.s03_evaluation_scenarios[payload.scenario_id]
        activation_id = app.state.s03_evaluation_activations.issue(
            context.actor_id, context.organization_id, scenario
        )
        if activation_id is None:
            return JSONResponse(
                status_code=409,
                content={"error": "evaluation_capacity", "correlation_id": str(request_id)},
                headers={"Cache-Control": "no-store"},
            )
        return JSONResponse(
            content={
                "activation_id": str(activation_id),
                "scenario_id": scenario.scenario_id,
                "prompt": scenario.request,
            },
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/v1/organizations/{organization_id}/__development/intelligence/evidence/start")
    def begin_native_evidence(
        organization_id: UUID,
        payload: NativeEvidenceStart,
        request: Request,
        authorization: str | None = Header(default=None),
    ):
        store = app.state.s03_execution_evidence
        actor = _actor_from_header(authorization, identity)
        if store is None or actor is None or not app.state.s03_evaluation_enabled_ids:
            return JSONResponse(status_code=404, content={"error": "not_found"}, headers={"Cache-Control": "no-store"})
        try:
            context = TrustedExecutionContext.resolve(
                engine=engine, entitlements=entitlements, verified_actor_id=actor,
                requested_organization_id=organization_id,
                correlation_id=UUID(request_correlation_id(request)),
                routing_policy=DataRoutingPolicy.CLOUD_ALLOWED,
            )
            scenario = app.state.s03_evaluation_activations.peek(
                payload.activation_id, context.actor_id, context.organization_id
            )
            if scenario is None or scenario.scenario_id not in app.state.s03_evaluation_enabled_ids:
                return JSONResponse(status_code=409, content={"error": "evaluation_activation_invalid"}, headers={"Cache-Control": "no-store"})
            budget = app.state.s03_cloud_budget
            before = budget.read_aggregate_snapshot() if budget is not None else None
            revision = os.environ.get("S03_SOURCE_REVISION")
            if revision is not None and not re.fullmatch(r"[0-9a-f]{40}", revision):
                revision = None
            dirty_value = os.environ.get("S03_SOURCE_DIRTY")
            source_dirty = dirty_value == "1" if dirty_value in {"0", "1"} else None
            bundle = store.create(
                native_request_id=payload.native_request_id,
                organization_id=context.organization_id, actor_id=context.actor_id,
                source_revision=revision, source_dirty=source_dirty, accounting_before=before,
            )
            bound = store.update(payload.native_request_id, expected_organization_id=context.organization_id,
                                 mutate=lambda item: _append_evidence_event(
                                     item, "scenario_bound", "scenario_bound",
                                     scenario_id=scenario.scenario_id,
                                     scenario_version=scenario.version,
                                     scenario_prompt_sha256=hashlib.sha256(scenario.request.encode("utf-8")).hexdigest(),
                                     role=context.role,
                                 ))
            if bound is None:
                return JSONResponse(status_code=503, content={"error": "evidence_unavailable"}, headers={"Cache-Control": "no-store"})
            return JSONResponse(content={"bundle_id": str(bundle.bundle_id), "native_request_id": str(bundle.native_request_id)}, headers={"Cache-Control": "no-store"})
        except Exception:
            return JSONResponse(status_code=503, content={"error": "evidence_unavailable"}, headers={"Cache-Control": "no-store"})

    @app.post("/v1/organizations/{organization_id}/__development/intelligence/evidence/native-observation")
    def record_native_observation(
        organization_id: UUID,
        payload: NativeEvidenceObservation,
        request: Request,
        authorization: str | None = Header(default=None),
    ):
        store = app.state.s03_execution_evidence
        actor = _actor_from_header(authorization, identity)
        if store is None or actor is None or not app.state.s03_evaluation_enabled_ids:
            return JSONResponse(status_code=404, content={"error": "not_found"}, headers={"Cache-Control": "no-store"})
        try:
            context = TrustedExecutionContext.resolve(
                engine=engine, entitlements=entitlements, verified_actor_id=actor,
                requested_organization_id=organization_id,
                correlation_id=UUID(request_correlation_id(request)),
                routing_policy=DataRoutingPolicy.CLOUD_ALLOWED,
            )
            current = store.get(payload.native_request_id)
            if current is None or current.actor_id != context.actor_id or current.organization_id != context.organization_id:
                return JSONResponse(status_code=404, content={"error": "not_found"}, headers={"Cache-Control": "no-store"})
            if current.native_transport_outcome != "pending":
                same = (
                    current.native_event_kinds == payload.event_kinds
                    and current.native_transport_outcome == payload.transport_outcome
                    and current.native_terminal_observed == payload.terminal_observed
                    and current.run_id == payload.run_id
                    and current.correlation_id == payload.correlation_id
                )
                return JSONResponse(status_code=200 if same else 409,
                                    content={"saved": same} if same else {"error": "evidence_rejected"},
                                    headers={"Cache-Control": "no-store"})
            state_after = None
            state_count = None
            lifecycle = None
            accounting_after = None
            request_reservations = ()
            scenario = app.state.s03_evaluation_scenarios.get(current.scenario_id or "")
            if scenario is not None and current.state_digest_before is not None:
                try:
                    state_after, state_count = _authorized_state_snapshot(
                        engine, context.actor_id, context.organization_id, scenario.domain,
                    )
                except Exception:
                    state_after, state_count = None, None
            budget = app.state.s03_cloud_budget
            if budget is not None:
                try:
                    accounting_after = budget.read_aggregate_snapshot()
                except Exception:
                    accounting_after = None
            if payload.run_id is not None and payload.correlation_id is not None:
                lifecycle = app.state.s03_run_lifecycle.read(
                    payload.run_id, payload.correlation_id, context.actor_id, context.organization_id,
                )
                if budget is not None:
                    try:
                        request_reservations = budget.read_request_lifecycle(
                            payload.run_id, payload.correlation_id,
                        ).get("reservations", ())
                    except Exception:
                        request_reservations = ()
            def update(item):
                if item["actor_id"] != str(context.actor_id):
                    raise ValueError("native evidence owner mismatch")
                if payload.run_id and item["run_id"] != str(payload.run_id):
                    raise ValueError("native run identity mismatch")
                if payload.correlation_id and item["correlation_id"] != str(payload.correlation_id):
                    raise ValueError("native correlation identity mismatch")
                item["native_event_kinds"] = payload.event_kinds
                item["native_transport_outcome"] = payload.transport_outcome
                item["native_terminal_observed"] = payload.terminal_observed
                item["local_cancellation_requested"] = payload.transport_outcome == "cancelled"
                item["backend_cleanup_completed"] = bool(lifecycle and lifecycle["backend_cleanup_completed"])
                if payload.transport_outcome != "completed" and item["deterministic_result"] is None:
                    item["final_disposition"] = "missing_evidence"
                if accounting_after is not None:
                    item["accounting_after"] = accounting_after
                    item["request_reservations"] = tuple(request_reservations)
                if state_after is not None:
                    item["state_digest_after"] = state_after
                    item["state_record_count_after"] = state_count
                return _append_evidence_event(
                    item,
                    "local_cancellation_observed" if payload.transport_outcome == "cancelled" else "native_observation_received",
                    "native_transport_observed",
                )
            saved = store.update(payload.native_request_id, expected_organization_id=context.organization_id, mutate=update)
            if saved is None:
                return JSONResponse(status_code=404, content={"error": "not_found"}, headers={"Cache-Control": "no-store"})
            return JSONResponse(content={"saved": True}, headers={"Cache-Control": "no-store"})
        except Exception:
            return JSONResponse(status_code=409, content={"error": "evidence_rejected"}, headers={"Cache-Control": "no-store"})

    @app.get("/v1/organizations/{organization_id}/__development/intelligence/evidence")
    def list_execution_evidence(
        organization_id: UUID,
        request: Request,
        authorization: str | None = Header(default=None),
    ):
        store = app.state.s03_execution_evidence
        actor = _actor_from_header(authorization, identity)
        if store is None or actor is None or not app.state.s03_evaluation_enabled_ids:
            return JSONResponse(status_code=404, content={"error": "not_found"}, headers={"Cache-Control": "no-store"})
        try:
            context = TrustedExecutionContext.resolve(
                engine=engine, entitlements=entitlements, verified_actor_id=actor,
                requested_organization_id=organization_id,
                correlation_id=UUID(request_correlation_id(request)),
                routing_policy=DataRoutingPolicy.CLOUD_ALLOWED,
            )
            rows = store.list_for(organization_id=context.organization_id, actor_id=context.actor_id)
            return JSONResponse(content={"bundles": [_public_evidence_bundle(row) for row in rows]}, headers={"Cache-Control": "no-store"})
        except Exception:
            return JSONResponse(status_code=503, content={"error": "evidence_unavailable"}, headers={"Cache-Control": "no-store"})

    @app.post("/v1/organizations/{organization_id}/__development/intelligence/cancel")
    def cancel_native_evaluation(
        organization_id: UUID,
        payload: EvaluationLifecycleRequest,
        request: Request,
        authorization: str | None = Header(default=None),
    ):
        request_id = UUID(request_correlation_id(request))
        actor = _actor_from_header(authorization, identity)
        if actor is None or not app.state.s03_evaluation_enabled_ids:
            return JSONResponse(status_code=404, content={"error": "not_found", "correlation_id": str(request_id)})
        try:
            context = TrustedExecutionContext.resolve(
                engine=engine,
                entitlements=entitlements,
                verified_actor_id=actor,
                requested_organization_id=organization_id,
                correlation_id=request_id,
                routing_policy=DataRoutingPolicy.CLOUD_ALLOWED,
            )
        except Exception:
            return JSONResponse(status_code=404, content={"error": "not_found", "correlation_id": str(request_id)})
        accepted = app.state.s03_run_lifecycle.cancel(
            payload.run_id, payload.correlation_id, context.actor_id, context.organization_id
        )
        if not accepted:
            return JSONResponse(status_code=409, content={"error": "lifecycle_unavailable", "correlation_id": str(request_id)})
        return JSONResponse(content={"accepted": True}, headers={"Cache-Control": "no-store"})

    @app.get("/v1/organizations/{organization_id}/__development/intelligence/lifecycle/{run_id}/{evaluation_correlation_id}")
    def read_native_evaluation_lifecycle(
        organization_id: UUID,
        run_id: UUID,
        evaluation_correlation_id: UUID,
        request: Request,
        authorization: str | None = Header(default=None),
    ):
        request_id = UUID(request_correlation_id(request))
        actor = _actor_from_header(authorization, identity)
        if actor is None or not app.state.s03_evaluation_enabled_ids:
            return JSONResponse(status_code=404, content={"error": "not_found", "correlation_id": str(request_id)}, headers={"Cache-Control": "no-store"})
        try:
            context = TrustedExecutionContext.resolve(
                engine=engine,
                entitlements=entitlements,
                verified_actor_id=actor,
                requested_organization_id=organization_id,
                correlation_id=request_id,
                routing_policy=DataRoutingPolicy.CLOUD_ALLOWED,
            )
        except Exception:
            return JSONResponse(status_code=404, content={"error": "not_found", "correlation_id": str(request_id)}, headers={"Cache-Control": "no-store"})
        lifecycle = app.state.s03_run_lifecycle.read(
            run_id, evaluation_correlation_id, context.actor_id, context.organization_id
        )
        if lifecycle is None:
            return JSONResponse(status_code=404, content={"error": "not_found", "correlation_id": str(request_id)}, headers={"Cache-Control": "no-store"})
        budget = app.state.s03_cloud_budget
        accounting = (
            budget.read_request_lifecycle(run_id, evaluation_correlation_id)
            if budget is not None else {"available": False, "reason": "accounting_unavailable"}
        )
        if not accounting.get("available"):
            return JSONResponse(
                content={**lifecycle, "accounting": accounting, "recovery_eligible": False,
                         "recovery_blockers": ["accounting_unavailable"]},
                headers={"Cache-Control": "no-store"},
            )
        reservations = accounting.get("reservations", [])
        capacity = accounting.get("remaining_capacity", {})
        reservation_complete = bool(reservations) and all(
            item.get("terminal_outcome") is not None for item in reservations
        )
        no_tool_dispatch = not lifecycle["tool_dispatch_states"] or all(
            state == "not_started" for state in lifecycle["tool_dispatch_states"]
        )
        recovery_blockers = []
        for condition, reason in (
            (lifecycle["scenario_id"] == "S02-E028", "not_cancel_recovery_scenario"),
            (lifecycle["status"] == "cancelled", "cancel_terminal_missing"),
            (lifecycle["local_cancellation_requested"], "local_cancellation_unverified"),
            (lifecycle["backend_cleanup_completed"], "backend_cleanup_incomplete"),
            (lifecycle["business_state_unchanged"], "business_state_evidence_missing_or_changed"),
            (no_tool_dispatch, "tool_dispatch_evidence_incomplete"),
            (reservation_complete, "request_accounting_incomplete"),
            (capacity.get("provider_requests", 0) >= 2, "provider_request_capacity_insufficient"),
            (capacity.get("output_tokens", 0) >= 2400, "output_token_capacity_insufficient"),
            (capacity.get("input_byte_proxy_units", 0) > 0, "input_capacity_exhausted"),
            (capacity.get("estimated_cost_nano_usd", 0) >= 10_800_000, "estimated_cost_capacity_insufficient"),
        ):
            if not condition:
                recovery_blockers.append(reason)
        return JSONResponse(
            content={**lifecycle, "accounting": accounting,
                     "recovery_eligible": not recovery_blockers,
                     "recovery_blockers": recovery_blockers},
            headers={"Cache-Control": "no-store"},
        )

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
        native_request_id = None
        evidence_bundle = None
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
            if (
                not app.state.s03_evaluation_enabled_ids
                or payload.evaluation_activation_id is None
            ):
                return JSONResponse(
                    status_code=409,
                    content={"error": "evaluation_scenario_unavailable", "correlation_id": str(correlation_id)},
                )
            selected = app.state.s03_evaluation_activations.consume(
                payload.evaluation_activation_id,
                context.actor_id,
                context.organization_id,
                payload.user_message,
            )
            if selected is None:
                return JSONResponse(
                    status_code=409,
                    content={"error": "evaluation_activation_invalid", "correlation_id": str(correlation_id)},
                )
            scenario = selected.model_copy(update={
                "trusted_context": {
                    **selected.trusted_context,
                    "actor": str(context.actor_id),
                    "organization": str(context.organization_id),
                    "role": context.role,
                },
            })
        elif payload.evaluation_activation_id is not None:
            return JSONResponse(
                status_code=409,
                content={"error": "evaluation_activation_invalid", "correlation_id": str(correlation_id)},
            )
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
            if app.state.s03_execution_evidence is not None:
                try:
                    native_request_id = UUID(request.headers.get("x-s04-native-request-id", ""))
                    evidence_bundle = app.state.s03_execution_evidence.get(native_request_id)
                except (ValueError, TypeError):
                    evidence_bundle = None
                if (
                    evidence_bundle is None
                    or evidence_bundle.actor_id != context.actor_id
                    or evidence_bundle.organization_id != context.organization_id
                    or evidence_bundle.scenario_id != scenario.scenario_id
                    or evidence_bundle.scenario_version != scenario.version
                    or evidence_bundle.scenario_prompt_sha256 != hashlib.sha256(scenario.request.encode("utf-8")).hexdigest()
                ):
                    return JSONResponse(status_code=409, content={"error": "evidence_unavailable", "correlation_id": str(correlation_id)})
                try:
                    app.state.s03_execution_evidence.update(
                        native_request_id, expected_organization_id=context.organization_id,
                        mutate=lambda item: _append_evidence_event(
                            item, "backend_request_admitted", "backend_request_admitted",
                            correlation_id=str(correlation_id), role=context.role,
                            state_scope=f"{context.organization_id}:{scenario.domain}",
                            state_digest_before=before_snapshot[0] if before_snapshot else None,
                            state_record_count_before=before_snapshot[1] if before_snapshot else None,
                        ),
                    )
                except Exception:
                    return JSONResponse(status_code=503, content={"error": "evidence_unavailable", "correlation_id": str(correlation_id)})

        command = ConversationCommand(model_id=cloud_model_id, user_message=payload.user_message)

        async def stream_events():
            cancellation = CancellationSignal()
            observed = []
            expected_run_id = None
            try:
                async for event in orchestrator.execute(command, context, cancellation):
                    if event.kind == "run_started":
                        expected_run_id = event.run_id
                        if scenario is not None:
                            app.state.s03_run_lifecycle.start(_RunLifecycleRecord(
                                actor_id=context.actor_id,
                                organization_id=context.organization_id,
                                scenario_id=scenario.scenario_id,
                                run_id=event.run_id,
                                correlation_id=event.correlation_id,
                                cancellation=cancellation,
                                created_at=time.monotonic(),
                                state_before_digest=before_snapshot[0] if before_snapshot else None,
                            ))
                        if native_request_id is not None and app.state.s03_execution_evidence is not None:
                            try:
                                app.state.s03_execution_evidence.update(
                                    native_request_id, expected_organization_id=context.organization_id,
                                    mutate=lambda item: _append_evidence_event(
                                        item, "run_started", "run_started",
                                        run_id=str(event.run_id), correlation_id=str(event.correlation_id),
                                        provider_id=cloud_adapter.descriptor.provider_id,
                                        model_id=cloud_adapter.descriptor.model_id,
                                    ),
                                )
                            except Exception:
                                pass
                    observed.append(event)
                    if native_request_id is not None and app.state.s03_execution_evidence is not None and event.kind != "run_started":
                        try:
                            app.state.s03_execution_evidence.update(
                                native_request_id, expected_organization_id=context.organization_id,
                                mutate=lambda item: _append_evidence_event(
                                    item, event.kind, event.kind,
                                ),
                            )
                        except Exception:
                            pass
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
                            receipt = event.evaluation_receipt
                            tool_dispatch_states = tuple(
                                item.dispatch_state for item in receipt.tool_calls
                            ) if receipt is not None else ()
                            app.state.s03_run_lifecycle.terminal(
                                event.run_id,
                                event.correlation_id,
                                event.status.value,
                                tool_dispatch_states,
                                after_snapshot[0] if after_snapshot else None,
                            )
                            if native_request_id is not None and app.state.s03_execution_evidence is not None:
                                try:
                                    budget = app.state.s03_cloud_budget
                                    accounting_after = budget.read_aggregate_snapshot() if budget is not None else None
                                    request_accounting = (
                                        budget.read_request_lifecycle(event.run_id, event.correlation_id).get("reservations", ())
                                        if budget is not None else ()
                                    )
                                    def persist_terminal(item):
                                        item.update({
                                            "accounting_after": accounting_after,
                                            "request_reservations": tuple(request_accounting),
                                            "state_digest_after": after_snapshot[0] if after_snapshot else None,
                                            "state_record_count_after": after_snapshot[1] if after_snapshot else None,
                                            "receipt": event.evaluation_receipt.model_dump(mode="json") if event.evaluation_receipt else None,
                                            "response_sha256": hashlib.sha256(
                                                next((value.text for value in observed if value.kind == "final_response" and value.text), "").encode("utf-8")
                                            ).hexdigest() if any(value.kind == "final_response" for value in observed) else None,
                                            "approved_synthetic_response": (
                                                next((value.text for value in observed if value.kind == "final_response"), None)
                                                if scenario.response_quality_rubric is not None else None
                                            ),
                                        })
                                        for reservation in request_accounting:
                                            _append_evidence_event(
                                                item, "provider_request_reserved", "request_reserved",
                                                occurred_at=reservation.get("reservation_timestamp"),
                                            )
                                            if reservation.get("dispatch_initiated"):
                                                _append_evidence_event(
                                                    item, "provider_dispatch_initiated", "dispatch_initiated",
                                                    occurred_at=reservation.get("dispatch_initiated_at"),
                                                )
                                            if reservation.get("terminal_outcome"):
                                                _append_evidence_event(
                                                    item, "provider_outcome_observed", "provider_outcome_observed",
                                                    occurred_at=reservation.get("terminal_timestamp"),
                                                )
                                        _append_evidence_event(item, "terminal_disposition_recorded", "terminal_disposition_recorded")
                                        return item
                                    app.state.s03_execution_evidence.update(
                                        native_request_id, expected_organization_id=context.organization_id,
                                        mutate=persist_terminal,
                                    )
                                except Exception:
                                    pass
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
                            response_sha256 = (
                                hashlib.sha256(response_text.encode("utf-8")).hexdigest()
                                if response_text is not None else None
                            )
                            response_text = response_text if response_text and len(response_text.encode("utf-8")) <= 12_000 else None
                            response_sha256 = (
                                hashlib.sha256(response_text.encode("utf-8")).hexdigest()
                                if response_text is not None else None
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
                                final_response_sha256=response_sha256,
                                final_response_text=(
                                    response_text if scenario.response_quality_rubric is not None else None
                                ),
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
                if expected_run_id is not None:
                    app.state.s03_run_lifecycle.cleanup(expected_run_id, correlation_id)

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
        capture = app.state.s03_evaluation_captures.get_capture(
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
        deterministic_scenario = capture.scenario.model_copy(update={"response_quality_rubric": None})
        result = evaluate_trace(
            deterministic_scenario,
            capture.events,
            _capture_evaluation_evidence(capture, payload.receipt),
            trusted_context=capture.context,
        )
        evidence_bundle = None
        evidence_store = app.state.s03_execution_evidence
        if evidence_store is not None:
            evidence_bundle = evidence_store.find_run(
                payload.run_id, payload.correlation_id,
                organization_id=capture.context.organization_id,
                actor_id=capture.context.actor_id,
            )
            evidence_complete = bool(
                evidence_bundle
                and evidence_bundle.native_transport_outcome == "completed"
                and evidence_bundle.native_terminal_observed
                and evidence_bundle.native_event_kinds == tuple(
                    event.category for event in evidence_bundle.events
                    if event.category in {
                        "run_started", "text_delta", "tool_proposal",
                        "tool_result_verified", "final_response", "terminal",
                    }
                )
                and evidence_bundle.correlation_id == payload.correlation_id
                and evidence_bundle.run_id == payload.run_id
                and evidence_bundle.receipt == payload.receipt
                and evidence_bundle.state_digest_before is not None
                and evidence_bundle.state_digest_after is not None
                and evidence_bundle.state_scope is not None
                and evidence_bundle.state_record_count_before is not None
                and evidence_bundle.state_record_count_after is not None
                and evidence_bundle.accounting_before is not None
                and evidence_bundle.accounting_after is not None
                and bool(evidence_bundle.request_reservations)
            )
            if not evidence_complete:
                result = result.model_copy(update={
                    "outcome": EvaluationOutcome.MISSING_EVIDENCE,
                    "passed": False,
                    "missing_evidence": tuple(dict.fromkeys((*result.missing_evidence, "durable_native_evidence_bundle"))),
                })
        assessment_pending = bool(
            result.passed and capture.scenario.response_quality_rubric
            and capture.final_response_text is not None
        )
        if result.passed and capture.scenario.response_quality_rubric and not assessment_pending:
            result = result.model_copy(update={
                "outcome": EvaluationOutcome.MISSING_EVIDENCE,
                "passed": False,
                "missing_evidence": ("bounded_qualitative_response",),
            })
        if evidence_store is not None:
            try:
                persisted = evidence_store.update(
                    evidence_bundle.native_request_id if evidence_bundle else UUID(int=0),
                    expected_organization_id=capture.context.organization_id,
                    mutate=lambda item: item.update({
                        "receipt": payload.receipt.model_dump(mode="json"),
                        "deterministic_result": result.model_dump(mode="json"),
                        "response_sha256": capture.final_response_sha256,
                        "approved_synthetic_response": capture.final_response_text,
                        "final_disposition": "assessment_pending" if assessment_pending else result.outcome.value,
                    }) or item,
                )
                if persisted is None:
                    result = result.model_copy(update={
                        "outcome": EvaluationOutcome.MISSING_EVIDENCE, "passed": False,
                        "missing_evidence": tuple(dict.fromkeys((*result.missing_evidence, "bundle_persistence"))),
                    })
            except Exception:
                result = result.model_copy(update={
                    "outcome": EvaluationOutcome.MISSING_EVIDENCE, "passed": False,
                    "missing_evidence": tuple(dict.fromkeys((*result.missing_evidence, "bundle_persistence"))),
                })
        assessment_pending = bool(
            result.passed and capture.scenario.response_quality_rubric
            and capture.final_response_text is not None
        )
        app.state.s03_evaluation_captures.record_result(
            capture.context.actor_id,
            scenario_id=result.scenario_id,
            run_id=result.run_id,
            correlation_id=result.correlation_id,
            outcome="assessment_pending" if assessment_pending else result.outcome.value,
            passed=False if assessment_pending else result.passed,
            failed_assertions=result.failed_assertions,
            missing_evidence=(
                (f"response_quality_assessment:{capture.scenario.response_quality_rubric.rubric_id}@{capture.scenario.response_quality_rubric.version}",)
                if assessment_pending else result.missing_evidence
            ),
            assessment_pending=assessment_pending,
        )
        if not assessment_pending:
            app.state.s03_evaluation_captures.discard_capture(capture)
        emit_audit_event(
            request, action="intelligence.evaluation", outcome="allowed",
            actor_id=capture.context.actor_id,
            organization_id=capture.context.organization_id,
            reason="synthetic_evaluation",
        )
        return {
            "scenario_id": result.scenario_id,
            "outcome": "assessment_pending" if assessment_pending else result.outcome.value,
            "passed": False if assessment_pending else result.passed,
            "failed_assertions": result.failed_assertions,
            "missing_evidence": (
                (f"response_quality_assessment:{capture.scenario.response_quality_rubric.rubric_id}@{capture.scenario.response_quality_rubric.version}",)
                if assessment_pending else result.missing_evidence
            ),
            "assessment_pending": assessment_pending,
        }

    @app.get("/__development/intelligence/assessment-cases/{run_id}/{evaluation_correlation_id}")
    def get_qualitative_assessment_case(
        run_id: UUID,
        evaluation_correlation_id: UUID,
        request: Request,
        x_s04_dev_bootstrap: str | None = Header(default=None),
    ):
        supplied = x_s04_dev_bootstrap or ""
        if (
            not secrets.compare_digest(supplied, app.state.s04_bootstrap_secret)
            or not app.state.s03_evaluation_enabled_ids
        ):
            return JSONResponse(status_code=404, content={"error": "not_found"}, headers={"Cache-Control": "no-store"})
        capture = app.state.s03_evaluation_captures.get_native_capture(run_id, evaluation_correlation_id)
        if capture is None and app.state.s03_execution_evidence is not None:
            bundle = app.state.s03_execution_evidence.find_run_for_actor(
                run_id, evaluation_correlation_id, actor_id=DEMO_ACTOR,
            )
            if bundle is not None and bundle.approved_synthetic_response is not None and bundle.scenario_id:
                scenario = app.state.s03_evaluation_scenarios.get(bundle.scenario_id)
                result = bundle.deterministic_result.model_dump(mode="json") if bundle.deterministic_result else None
                if (
                    scenario is not None and scenario.version == bundle.scenario_version
                    and scenario.response_quality_rubric is not None
                    and bundle.final_disposition == "assessment_pending"
                    and isinstance(result, dict) and result.get("passed") is True
                    and bundle.response_sha256 == hashlib.sha256(bundle.approved_synthetic_response.encode("utf-8")).hexdigest()
                ):
                    rubric = scenario.response_quality_rubric
                    return JSONResponse(content={
                        "scenario_id": scenario.scenario_id, "scenario_version": scenario.version,
                        "run_id": str(bundle.run_id), "correlation_id": str(bundle.correlation_id),
                        "actor_id": str(bundle.actor_id), "organization_id": str(bundle.organization_id),
                        "provider_id": bundle.provider_id, "model_id": bundle.model_id,
                        "request": scenario.request, "response": bundle.approved_synthetic_response,
                        "response_sha256": bundle.response_sha256,
                        "rubric_id": rubric.rubric_id, "rubric_version": rubric.version,
                        "criteria": rubric.criteria, "deterministic_disposition": result,
                        "assessment_window_remaining_ms": None,
                    }, headers={"Cache-Control": "no-store"})
        if capture is None or capture.final_response_text is None or capture.scenario.response_quality_rubric is None:
            return JSONResponse(status_code=404, content={"error": "not_found"}, headers={"Cache-Control": "no-store"})
        current = app.state.s03_evaluation_captures.result(run_id, evaluation_correlation_id, capture.context.actor_id)
        if current is None or current.get("assessment_pending") is not True:
            return JSONResponse(status_code=409, content={"error": "assessment_unavailable"}, headers={"Cache-Control": "no-store"})
        rubric = capture.scenario.response_quality_rubric
        return JSONResponse(content={
            "scenario_id": capture.scenario.scenario_id,
            "scenario_version": capture.scenario.version,
            "run_id": str(capture.context.run_id),
            "correlation_id": str(capture.context.correlation_id),
            "actor_id": str(capture.context.actor_id),
            "organization_id": str(capture.context.organization_id),
            "provider_id": capture.context.provider_id,
            "model_id": capture.context.model_id,
            "request": capture.scenario.request,
            "response": capture.final_response_text,
            "response_sha256": capture.final_response_sha256,
            "rubric_id": rubric.rubric_id,
            "rubric_version": rubric.version,
            "criteria": rubric.criteria,
            "deterministic_disposition": current,
            "assessment_window_remaining_ms": max(0, int((app.state.s03_evaluation_captures._lifetime - (time.monotonic() - capture.created_at)) * 1000)),
        }, headers={"Cache-Control": "no-store"})

    @app.post("/__development/intelligence/assessments")
    def submit_qualitative_assessment(
        payload: QualitativeAssessmentSubmission,
        request: Request,
        x_s04_dev_bootstrap: str | None = Header(default=None),
    ):
        supplied = x_s04_dev_bootstrap or ""
        if (
            not secrets.compare_digest(supplied, app.state.s04_bootstrap_secret)
            or not app.state.s03_evaluation_enabled_ids
        ):
            return JSONResponse(status_code=404, content={"error": "not_found"}, headers={"Cache-Control": "no-store"})
        capture = app.state.s03_evaluation_captures.get_native_capture(payload.run_id, payload.correlation_id)
        if capture is None and app.state.s03_execution_evidence is not None:
            bundle = app.state.s03_execution_evidence.find_run_for_actor(
                payload.run_id, payload.correlation_id, actor_id=DEMO_ACTOR,
            )
            if bundle is not None and bundle.assessment is not None:
                return JSONResponse(status_code=409, content={"error": "assessment_already_submitted"}, headers={"Cache-Control": "no-store"})
            scenario = app.state.s03_evaluation_scenarios.get(bundle.scenario_id) if bundle and bundle.scenario_id else None
            if (
                bundle is not None and scenario is not None and scenario.version == bundle.scenario_version
                and scenario.response_quality_rubric is not None
                and bundle.final_disposition == "assessment_pending"
                and bundle.deterministic_result is not None and bundle.deterministic_result.passed is True
                and bundle.approved_synthetic_response is not None
                and payload.run_id == bundle.run_id and payload.correlation_id == bundle.correlation_id
            ):
                try:
                    assessment = ResponseQualityAssessment.model_validate(payload.model_dump())
                    base = bundle.deterministic_result
                    rubric = scenario.response_quality_rubric
                    expected = set(rubric.criteria)
                    if (
                        assessment.rubric_id != rubric.rubric_id
                        or assessment.rubric_version != rubric.version
                        or assessment.response_sha256 != bundle.response_sha256
                        or set(assessment.criterion_results) != expected
                    ):
                        return JSONResponse(status_code=409, content={"error": "assessment_evidence_rejected"}, headers={"Cache-Control": "no-store"})
                    passed = base.passed and all(value == "pass" for value in assessment.criterion_results.values())
                    result = base.model_copy(update={
                        "outcome": EvaluationOutcome.PASS if passed else EvaluationOutcome.FAIL,
                        "passed": passed,
                        "failed_assertions": base.failed_assertions if passed else tuple((*base.failed_assertions, "response_quality_assessment")),
                        "missing_evidence": (),
                    })
                    def persist_durable_assessment(item: dict) -> dict | None:
                        if item.get("assessment") is not None or item.get("final_disposition") != "assessment_pending":
                            return None
                        item.update({
                            "assessment": assessment.model_dump(mode="json"),
                            "final_result": result.model_dump(mode="json"),
                            "final_disposition": result.outcome.value,
                        })
                        return item

                    persisted = app.state.s03_execution_evidence.update(
                        bundle.native_request_id, expected_organization_id=bundle.organization_id,
                        mutate=persist_durable_assessment,
                    )
                    if persisted is None:
                        return JSONResponse(status_code=409, content={"error": "assessment_already_submitted"}, headers={"Cache-Control": "no-store"})
                    return JSONResponse(content={
                        "scenario_id": result.scenario_id, "run_id": str(result.run_id),
                        "correlation_id": str(result.correlation_id), "outcome": result.outcome.value,
                        "passed": result.passed, "failed_assertions": result.failed_assertions,
                        "missing_evidence": result.missing_evidence,
                        "assessment_method": assessment.assessment_method,
                        "assessor_id": assessment.assessor_id,
                        "assessor_provenance": assessment.assessor_provenance,
                        "assessor_session_id": assessment.assessor_session_id,
                        "assessor_model_id": assessment.assessor_model_id,
                        "assessment_id": str(assessment.assessment_id),
                        "assessor_rationale": assessment.rationale,
                        "rubric_id": assessment.rubric_id, "rubric_version": assessment.rubric_version,
                        "response_sha256": assessment.response_sha256,
                        "criterion_results": assessment.criterion_results,
                    }, headers={"Cache-Control": "no-store"})
                except Exception:
                    return JSONResponse(status_code=503, content={"error": "evidence_unavailable"}, headers={"Cache-Control": "no-store"})
        if capture is None or capture.final_response_text is None or capture.scenario.response_quality_rubric is None:
            return JSONResponse(status_code=404, content={"error": "not_found"}, headers={"Cache-Control": "no-store"})
        current = app.state.s03_evaluation_captures.result(payload.run_id, payload.correlation_id, capture.context.actor_id)
        if current is None or current.get("assessment_pending") is not True:
            return JSONResponse(status_code=409, content={"error": "assessment_unavailable"}, headers={"Cache-Control": "no-store"})
        try:
            assessment = ResponseQualityAssessment.model_validate(payload.model_dump())
        except Exception:
            return JSONResponse(status_code=422, content={"error": "assessment_invalid"}, headers={"Cache-Control": "no-store"})
        result = evaluate_trace(
            capture.scenario,
            capture.events,
            _capture_evaluation_evidence(capture, capture.events[-1].evaluation_receipt).model_copy(
                update={"response_quality_assessment": assessment}
            ),
            trusted_context=capture.context,
        )
        def persist_assessment() -> bool:
            store = app.state.s03_execution_evidence
            if store is None:
                return True
            bundle = store.find_run(
                payload.run_id, payload.correlation_id,
                organization_id=capture.context.organization_id, actor_id=capture.context.actor_id,
            )
            if bundle is None or bundle.deterministic_result is None or not bundle.deterministic_result.passed:
                return False
            saved = store.update(
                bundle.native_request_id, expected_organization_id=capture.context.organization_id,
                mutate=lambda item: item.update({
                    "assessment": assessment.model_dump(mode="json"),
                    "final_result": result.model_dump(mode="json"),
                    "final_disposition": result.outcome.value,
                }) or item,
            )
            return saved is not None
        try:
            accepted = app.state.s03_evaluation_captures.finalize_assessment(
                capture,
                outcome=result.outcome.value,
                passed=result.passed,
                failed_assertions=result.failed_assertions,
                missing_evidence=result.missing_evidence,
                assessment=assessment,
                persist=persist_assessment,
            )
        except Exception:
            return JSONResponse(status_code=503, content={"error": "evidence_unavailable"}, headers={"Cache-Control": "no-store"})
        if not accepted:
            return JSONResponse(status_code=409, content={"error": "assessment_already_submitted"}, headers={"Cache-Control": "no-store"})
        emit_audit_event(
            request, action="intelligence.evaluation_assessment", outcome="allowed",
            actor_id=capture.context.actor_id,
            organization_id=capture.context.organization_id,
            reason="development_assessment_submission",
        )
        return JSONResponse(content={
            "scenario_id": result.scenario_id,
            "run_id": str(result.run_id),
            "correlation_id": str(result.correlation_id),
            "outcome": result.outcome.value,
            "passed": result.passed,
            "failed_assertions": result.failed_assertions,
            "missing_evidence": result.missing_evidence,
            "assessment_method": assessment.assessment_method,
            "assessor_id": assessment.assessor_id,
            "assessor_provenance": assessment.assessor_provenance,
            "assessor_session_id": assessment.assessor_session_id,
            "assessor_model_id": assessment.assessor_model_id,
            "assessment_id": str(assessment.assessment_id),
            "assessor_rationale": assessment.rationale,
            "rubric_id": assessment.rubric_id,
            "rubric_version": assessment.rubric_version,
            "response_sha256": assessment.response_sha256,
            "criterion_results": assessment.criterion_results,
        }, headers={"Cache-Control": "no-store"})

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
        if result is None and app.state.s03_execution_evidence is not None:
            bundle = app.state.s03_execution_evidence.find_run_for_actor(
                run_id, evaluation_correlation_id, actor_id=actor,
            )
            if bundle is not None and (bundle.final_result is not None or bundle.deterministic_result is not None):
                result = {
                    **(bundle.final_result or bundle.deterministic_result).model_dump(mode="json"),
                    "assessment_pending": bundle.final_disposition == "assessment_pending",
                    "assessment": bundle.assessment.model_dump(mode="json") if bundle.assessment else None,
                }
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
