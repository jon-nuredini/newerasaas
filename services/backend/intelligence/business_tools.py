"""Small shared-path read tools backed by P01 restricted synthetic records."""

from __future__ import annotations

from typing import Literal
from uuid import UUID

from pydantic import Field
from sqlalchemy import text

from intelligence.contracts import ToolDefinition
from intelligence.tools import (
    ToolArguments,
    ToolAuthorization,
    ToolLimits,
    ToolRegistry,
    ToolResult,
    ToolSpec,
)


class RentalReadArguments(ToolArguments):
    record_id: UUID | None = None
    limit: int = Field(default=20, ge=1, le=50, strict=True)


class AgencyReadArguments(ToolArguments):
    record_id: UUID | None = None
    limit: int = Field(default=20, ge=1, le=50, strict=True)


class BusinessRecord(ToolResult):
    id: UUID
    value: str = Field(max_length=200)


class BusinessReadResult(ToolResult):
    domain: Literal["rental", "agency"]
    records: tuple[BusinessRecord, ...]


def _read_handler(domain: Literal["rental", "agency"]):
    prefix = f"{domain}:"

    def read_records(connection, authority, arguments):
        identifier_clause = ""
        parameters = {
            "organization": authority.organization_id,
            "prefix": prefix + "%",
            "limit": arguments.limit,
        }
        if arguments.record_id is not None:
            identifier_clause = "AND id = :record_id "
            parameters["record_id"] = arguments.record_id
        rows = connection.execute(
            text(
                "SELECT id, value FROM s02.synthetic_records "
                "WHERE organization_id = :organization "
                "AND value LIKE :prefix "
                + identifier_clause
                + "ORDER BY id LIMIT :limit"
            ),
            parameters,
        ).fetchall()
        return BusinessReadResult(
            domain=domain,
            records=tuple(BusinessRecord(id=row.id, value=row.value) for row in rows),
        )

    return read_records


def create_business_tool_registry() -> ToolRegistry:
    """Create the trusted allowlist; rental and agency share the same mechanism."""

    common_authorization = ToolAuthorization(
        permission="records.read",
        entitlement="synthetic_records",
    )
    specs = []
    for domain, model in (("rental", RentalReadArguments), ("agency", AgencyReadArguments)):
        tool_id = f"{domain}.records.read"
        specs.append(
            ToolSpec(
                definition=ToolDefinition(
                    tool_id=tool_id,
                    schema_version="1",
                    description=(
                        f"Read-only {domain} record lookup in the server-authorized current organization. "
                        "Use record_id only for an exact record lookup; without it, list up to limit "
                        "matching records. This tool cannot search by renter, customer, property, "
                        "project or other attributes. It cannot calculate availability or create "
                        "or modify business records, and cannot create, confirm, update or cancel reservations. "
                        "Ask for an exact record identifier "
                        "when the requested record is ambiguous."
                    ),
                    operation="read",
                    input_schema=model.model_json_schema(),
                ),
                argument_model=model,
                result_model=BusinessReadResult,
                authorization=common_authorization,
                handler=_read_handler(domain),
                limits=ToolLimits(timeout_ms=2_000, maximum_result_bytes=12_000),
            )
        )
    return ToolRegistry(tuple(specs))
