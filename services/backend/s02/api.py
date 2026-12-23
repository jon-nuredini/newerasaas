"""Protected context route. Identity verification is supplied by a composition root."""
from typing import Protocol
from uuid import UUID, uuid4

from fastapi import FastAPI, Header
from fastapi.requests import Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy import text

from .authorization import resolve_context
from .database import request_transaction
from .permissions import role_allows
from s04.observability import emit_audit_event, emit_diagnostic, request_correlation_id


class IdentityVerifier(Protocol):
    def verify(self, token: str) -> UUID | None: ...


class EntitlementEvaluator(Protocol):
    def evaluate(self, organization_id: UUID, capability: str) -> str: ...


class RecordCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    value: str = Field(min_length=1, max_length=200)


def _error(request, status, code):
    from fastapi.responses import JSONResponse

    return JSONResponse(
        status_code=status,
        content={"error": code, "correlation_id": request_correlation_id(request)},
    )


def _actor_from_header(authorization, verifier):
    if not authorization or not authorization.startswith("Bearer "):
        return None
    token = authorization[7:]
    if not token or len(token.encode("utf-8")) > 4096:
        return None
    return verifier.verify(token)


def authorize_execution(
    connection,
    actor,
    organization_id,
    permission,
    entitlements,
    *,
    entitlement="synthetic_records",
    decision_observer=None,
):
    """Resolve authority twice so committed membership changes before execution deny the operation."""

    def has_entitlement():
        try:
            return entitlements.evaluate(organization_id, entitlement) == "allow"
        except Exception:
            return False

    authority = resolve_context(connection, actor, organization_id)
    if authority is None:
        if decision_observer is not None:
            decision_observer("role", "denied")
        return None
    if not role_allows(authority.role, permission):
        if decision_observer is not None:
            decision_observer("role", "denied")
        return False
    if decision_observer is not None:
        decision_observer("role", "allowed")
    if not has_entitlement():
        if decision_observer is not None:
            decision_observer("entitlement", "denied")
        return False

    authority = resolve_context(connection, actor, organization_id)
    if authority is None:
        if decision_observer is not None:
            decision_observer("role", "denied")
        return None
    if not role_allows(authority.role, permission):
        if decision_observer is not None:
            decision_observer("role", "denied")
        return False
    if decision_observer is not None:
        decision_observer("role", "allowed")
    if not has_entitlement():
        if decision_observer is not None:
            decision_observer("entitlement", "denied")
        return False
    if decision_observer is not None:
        decision_observer("entitlement", "allowed")
    return authority


def install_context_route(app: FastAPI, engine, verifier: IdentityVerifier):
    @app.get("/v1/organizations/{organization_id}/context")
    def context(organization_id: UUID, request: Request,
                authorization: str | None = Header(default=None)):
        actor = _actor_from_header(authorization, verifier)
        if actor is None:
            emit_audit_event(request, action="organization.context", outcome="denied",
                             reason="unauthenticated")
            return _error(request, 401, "unauthenticated")
        try:
            with request_transaction(engine) as connection:
                authority = resolve_context(connection, actor, organization_id)
                if authority is None:
                    emit_audit_event(request, action="organization.context", outcome="denied",
                                     actor_id=actor, reason="not_found")
                    return _error(request, 404, "not_found")
                result = {"actor_id": str(authority.actor_id),
                          "organization_id": str(authority.organization_id), "role": authority.role}
            emit_audit_event(request, action="organization.context", outcome="allowed",
                             actor_id=authority.actor_id, organization_id=authority.organization_id,
                             reason="allowed")
            return result
        except SQLAlchemyError as exception:
            emit_diagnostic(request, component="s02.context", error_code="database_failure",
                            exception_type=type(exception).__name__)
            emit_audit_event(request, action="organization.context", outcome="failed",
                             actor_id=actor, reason="service_unavailable")
            return _error(request, 503, "service_unavailable")


def install_record_routes(app: FastAPI, engine, verifier: IdentityVerifier,
                          entitlements: EntitlementEvaluator):
    @app.get("/v1/organizations/{organization_id}/records")
    def list_records(organization_id: UUID, request: Request,
                     authorization: str | None = Header(default=None)):
        actor = _actor_from_header(authorization, verifier)
        if actor is None:
            emit_audit_event(request, action="records.list", outcome="denied",
                             reason="unauthenticated")
            return _error(request, 401, "unauthenticated")
        try:
            with request_transaction(engine) as connection:
                authority = authorize_execution(connection, actor, organization_id, "records.read", entitlements)
                if authority is None:
                    emit_audit_event(request, action="records.list", outcome="denied",
                                     actor_id=actor, reason="not_found")
                    return _error(request, 404, "not_found")
                if authority is False:
                    emit_audit_event(request, action="records.list", outcome="denied",
                                     actor_id=actor, reason="forbidden")
                    return _error(request, 403, "forbidden")
                rows = connection.execute(
                    text("SELECT id,value FROM s02.synthetic_records WHERE organization_id=:organization "
                         "ORDER BY id"), {"organization": authority.organization_id}
                ).fetchall()
                result = {"records": [{"id": str(row.id), "value": row.value} for row in rows]}
            emit_audit_event(request, action="records.list", outcome="allowed",
                             actor_id=authority.actor_id, organization_id=authority.organization_id,
                             reason="allowed")
            return result
        except SQLAlchemyError as exception:
            emit_diagnostic(request, component="s02.records", error_code="database_failure",
                            exception_type=type(exception).__name__)
            emit_audit_event(request, action="records.list", outcome="failed",
                             actor_id=actor, reason="service_unavailable")
            return _error(request, 503, "service_unavailable")

    @app.get("/v1/organizations/{organization_id}/records/{record_id}")
    def get_record(organization_id: UUID, record_id: UUID, request: Request,
                   authorization: str | None = Header(default=None)):
        actor = _actor_from_header(authorization, verifier)
        if actor is None:
            emit_audit_event(request, action="records.read", outcome="denied",
                             reason="unauthenticated")
            return _error(request, 401, "unauthenticated")
        try:
            with request_transaction(engine) as connection:
                authority = authorize_execution(connection, actor, organization_id, "records.read", entitlements)
                if authority is None:
                    emit_audit_event(request, action="records.read", outcome="denied",
                                     actor_id=actor, reason="not_found")
                    return _error(request, 404, "not_found")
                if authority is False:
                    emit_audit_event(request, action="records.read", outcome="denied",
                                     actor_id=actor, reason="forbidden")
                    return _error(request, 403, "forbidden")
                row = connection.execute(
                    text("SELECT id,value FROM s02.synthetic_records WHERE organization_id=:organization "
                         "AND id=:id"), {"organization": authority.organization_id, "id": record_id}
                ).first()
                if row is None:
                    emit_audit_event(request, action="records.read", outcome="denied",
                                     actor_id=authority.actor_id, organization_id=authority.organization_id,
                                     reason="not_found")
                    return _error(request, 404, "not_found")
                result = {"id": str(row.id), "value": row.value}
            emit_audit_event(request, action="records.read", outcome="allowed",
                             actor_id=authority.actor_id, organization_id=authority.organization_id,
                             reason="allowed")
            return result
        except SQLAlchemyError as exception:
            emit_diagnostic(request, component="s02.records", error_code="database_failure",
                            exception_type=type(exception).__name__)
            emit_audit_event(request, action="records.read", outcome="failed",
                             actor_id=actor, reason="service_unavailable")
            return _error(request, 503, "service_unavailable")

    @app.post("/v1/organizations/{organization_id}/records", status_code=201)
    def create_record(organization_id: UUID, payload: RecordCreate, request: Request,
                      authorization: str | None = Header(default=None)):
        actor = _actor_from_header(authorization, verifier)
        if actor is None:
            emit_audit_event(request, action="records.create", outcome="denied",
                             reason="unauthenticated")
            return _error(request, 401, "unauthenticated")
        try:
            with request_transaction(engine) as connection:
                authority = authorize_execution(connection, actor, organization_id, "records.create", entitlements)
                if authority is None:
                    emit_audit_event(request, action="records.create", outcome="denied",
                                     actor_id=actor, reason="not_found")
                    return _error(request, 404, "not_found")
                if authority is False:
                    emit_audit_event(request, action="records.create", outcome="denied",
                                     actor_id=actor, reason="forbidden")
                    return _error(request, 403, "forbidden")
                row = connection.execute(
                    text("INSERT INTO s02.synthetic_records (id,organization_id,value) "
                         "VALUES (:id,:organization,:value) RETURNING id,value"),
                    {"id": uuid4(), "organization": authority.organization_id, "value": payload.value},
                ).one()
                result = {"id": str(row.id), "value": row.value}
            emit_audit_event(request, action="records.create", outcome="allowed",
                             actor_id=authority.actor_id, organization_id=authority.organization_id,
                             reason="allowed")
            return result
        except SQLAlchemyError as exception:
            emit_diagnostic(request, component="s02.records", error_code="database_failure",
                            exception_type=type(exception).__name__)
            emit_audit_event(request, action="records.create", outcome="failed",
                             actor_id=actor, reason="service_unavailable")
            return _error(request, 503, "service_unavailable")
