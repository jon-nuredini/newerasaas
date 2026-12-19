"""Resolve current authority from PostgreSQL after identity verification."""
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import text

from .database import set_context


@dataclass(frozen=True)
class AuthorizationContext:
    actor_id: UUID
    organization_id: UUID
    role: str


def resolve_context(connection, actor_id: UUID, organization_id: UUID):
    set_context(connection, actor_id)
    actor = connection.execute(
        text("SELECT id FROM s02.actors WHERE id = :actor AND active"),
        {"actor": actor_id},
    ).first()
    if actor is None:
        return None
    membership = connection.execute(
        text("SELECT m.role FROM s02.memberships m JOIN s02.organizations o "
             "ON o.id = m.organization_id WHERE m.organization_id = :org "
             "AND m.actor_id = :actor AND m.active AND o.active"),
        {"org": organization_id, "actor": actor_id},
    ).first()
    if membership is None:
        return None
    set_context(connection, actor_id, organization_id)
    return AuthorizationContext(actor_id, organization_id, membership.role)
