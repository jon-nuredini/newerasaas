"""Protected context route. Identity verification is supplied by a composition root."""
from typing import Protocol
from uuid import UUID, uuid4

from fastapi import FastAPI, Header
from fastapi.exceptions import RequestValidationError
from fastapi.requests import Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy import text

from .authorization import resolve_context
from .database import request_transaction
from .permissions import role_allows


class IdentityVerifier(Protocol):
    def verify(self, token: str) -> UUID | None: ...


class EntitlementEvaluator(Protocol):
    def evaluate(self, organization_id: UUID, capability: str) -> str: ...


class RecordCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID
    value: str = Field(min_length=1, max_length=200)


def _error(correlation, status, code):
    return JSONResponse(status_code=status, content={"error": code, "correlation_id": correlation})


def _actor_from_header(authorization, verifier):
    if not authorization or not authorization.startswith("Bearer "):
        return None
    token = authorization[7:]
    if not token or len(token.encode("utf-8")) > 4096:
        return None
    return verifier.verify(token)


def authorize_execution(connection, actor, organization_id, permission, entitlements):
    """Resolve authority twice so committed membership changes before execution deny the operation."""

    def has_entitlement():
        try:
            return entitlements.evaluate(organization_id, "synthetic_records") == "allow"
        except Exception:
            return False

    authority = resolve_context(connection, actor, organization_id)
    if authority is None:
        return None
    if not role_allows(authority.role, permission):
        return False
    if not has_entitlement():
        return False

    authority = resolve_context(connection, actor, organization_id)
    if authority is None:
        return None
    if not role_allows(authority.role, permission):
        return False
    if not has_entitlement():
        return False
    return authority


def install_context_route(app: FastAPI, engine, verifier: IdentityVerifier):
    @app.get("/v1/organizations/{organization_id}/context")
    def context(organization_id: UUID, authorization: str | None = Header(default=None)):
        correlation = str(uuid4())

        def error(status, code):
            return JSONResponse(status_code=status, content={"error": code, "correlation_id": correlation})

        actor = _actor_from_header(authorization, verifier)
        if actor is None:
            return error(401, "unauthenticated")
        try:
            with request_transaction(engine) as connection:
                authority = resolve_context(connection, actor, organization_id)
                if authority is None:
                    return error(404, "not_found")
                return {"actor_id": str(authority.actor_id),
                        "organization_id": str(authority.organization_id), "role": authority.role}
        except SQLAlchemyError:
            return error(503, "service_unavailable")


def install_record_routes(app: FastAPI, engine, verifier: IdentityVerifier,
                          entitlements: EntitlementEvaluator):
    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, exception: RequestValidationError):
        return _error(str(uuid4()), 422, "invalid_request")

    @app.get("/v1/organizations/{organization_id}/records")
    def list_records(organization_id: UUID, authorization: str | None = Header(default=None)):
        correlation = str(uuid4())
        actor = _actor_from_header(authorization, verifier)
        if actor is None:
            return _error(correlation, 401, "unauthenticated")
        try:
            with request_transaction(engine) as connection:
                authority = authorize_execution(connection, actor, organization_id, "records.read", entitlements)
                if authority is None:
                    return _error(correlation, 404, "not_found")
                if authority is False:
                    return _error(correlation, 403, "forbidden")
                rows = connection.execute(
                    text("SELECT id,value FROM s02.synthetic_records WHERE organization_id=:organization "
                         "ORDER BY id"), {"organization": authority.organization_id}
                ).fetchall()
                return {"records": [{"id": str(row.id), "value": row.value} for row in rows]}
        except SQLAlchemyError:
            return _error(correlation, 503, "service_unavailable")

    @app.get("/v1/organizations/{organization_id}/records/{record_id}")
    def get_record(organization_id: UUID, record_id: UUID,
                   authorization: str | None = Header(default=None)):
        correlation = str(uuid4())
        actor = _actor_from_header(authorization, verifier)
        if actor is None:
            return _error(correlation, 401, "unauthenticated")
        try:
            with request_transaction(engine) as connection:
                authority = authorize_execution(connection, actor, organization_id, "records.read", entitlements)
                if authority is None:
                    return _error(correlation, 404, "not_found")
                if authority is False:
                    return _error(correlation, 403, "forbidden")
                row = connection.execute(
                    text("SELECT id,value FROM s02.synthetic_records WHERE organization_id=:organization "
                         "AND id=:id"), {"organization": authority.organization_id, "id": record_id}
                ).first()
                if row is None:
                    return _error(correlation, 404, "not_found")
                return {"id": str(row.id), "value": row.value}
        except SQLAlchemyError:
            return _error(correlation, 503, "service_unavailable")

    @app.post("/v1/organizations/{organization_id}/records", status_code=201)
    def create_record(organization_id: UUID, payload: RecordCreate,
                      authorization: str | None = Header(default=None)):
        correlation = str(uuid4())
        actor = _actor_from_header(authorization, verifier)
        if actor is None:
            return _error(correlation, 401, "unauthenticated")
        try:
            with request_transaction(engine) as connection:
                authority = authorize_execution(connection, actor, organization_id, "records.create", entitlements)
                if authority is None:
                    return _error(correlation, 404, "not_found")
                if authority is False:
                    return _error(correlation, 403, "forbidden")
                row = connection.execute(
                    text("INSERT INTO s02.synthetic_records (id,organization_id,value) "
                         "VALUES (:id,:organization,:value) RETURNING id,value"),
                    {"id": payload.id, "organization": authority.organization_id, "value": payload.value},
                ).one()
                return {"id": str(row.id), "value": row.value}
        except SQLAlchemyError:
            return _error(correlation, 503, "service_unavailable")
