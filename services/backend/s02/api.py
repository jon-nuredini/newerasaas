"""Protected context route. Identity verification is supplied by a composition root."""
from typing import Protocol
from uuid import UUID, uuid4

from fastapi import FastAPI, Header
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from .authorization import resolve_context
from .database import request_transaction


class IdentityVerifier(Protocol):
    def verify(self, token: str) -> UUID | None: ...


def install_context_route(app: FastAPI, engine, verifier: IdentityVerifier):
    @app.get("/v1/organizations/{organization_id}/context")
    def context(organization_id: UUID, authorization: str | None = Header(default=None)):
        correlation = str(uuid4())

        def error(status, code):
            return JSONResponse(status_code=status, content={"error": code, "correlation_id": correlation})

        if not authorization or not authorization.startswith("Bearer "):
            return error(401, "unauthenticated")
        token = authorization[7:]
        if not token or len(token.encode("utf-8")) > 4096:
            return error(401, "unauthenticated")
        actor = verifier.verify(token)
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
