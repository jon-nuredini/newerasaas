"""Bounded, encrypted evidence bundles for the isolated S03 development evaluator."""

from __future__ import annotations

import json
import os
import tempfile
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from intelligence.contracts import ExecutionReceipt
from intelligence.evaluation import EvaluationResult, ResponseQualityAssessment
from s04.dev_cloud_security import (
    DevelopmentSecretError,
    _atomic_protected_write,
    _dpapi_unprotect,
    _reject_reparse_point,
    _set_private_acl,
)

MAX_BUNDLES = 64
MAX_BUNDLE_BYTES = 96 * 1024
MAX_STORE_BYTES = 4 * 1024 * 1024
MAX_EVENTS = 256
RETENTION_DAYS = 30


class EvidenceEvent(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    sequence: int = Field(ge=0, lt=MAX_EVENTS)
    category: str = Field(pattern=r"^[a-z][a-z0-9_]{1,63}$")
    occurred_at: str = Field(min_length=20, max_length=40)


class EvidenceReservation(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    reservation_id: UUID
    provider_id: str = Field(min_length=1, max_length=64)
    model_id: str = Field(min_length=1, max_length=256)
    reserved_input_bytes: int = Field(ge=0)
    reserved_output_tokens: int = Field(ge=0, le=1200)
    reserved_cost_nano_usd: int = Field(ge=0)
    reservation_timestamp: str = Field(min_length=20, max_length=40)
    dispatch_initiated: bool
    dispatch_initiated_at: str | None = Field(default=None, min_length=20, max_length=40)
    terminal_outcome: Literal["completed", "provider_failed", "cancelled_uncertain", "uncertain", "not_dispatched"] | None = None
    terminal_timestamp: str | None = Field(default=None, min_length=20, max_length=40)
    provider_input_tokens_reported: int | None = Field(default=None, ge=0)
    provider_output_tokens_reported: int | None = Field(default=None, ge=0)


class ExecutionEvidenceBundle(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    schema_version: Literal["1"] = "1"
    bundle_id: UUID
    native_request_id: UUID
    created_at: str = Field(min_length=20, max_length=40)
    updated_at: str = Field(min_length=20, max_length=40)
    source_revision: str | None = Field(default=None, pattern=r"^[0-9a-f]{40}$")
    source_dirty: bool | None = None
    organization_id: UUID
    actor_id: UUID
    scenario_id: str | None = Field(default=None, pattern=r"^S02-E[0-9]{3}$")
    scenario_version: str | None = Field(default=None, pattern=r"^[1-9][0-9]*$")
    scenario_prompt_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    run_id: UUID | None = None
    correlation_id: UUID | None = None
    role: Literal["owner", "employee", "denied"] | None = None
    provider_id: str | None = Field(default=None, min_length=1, max_length=64)
    model_id: str | None = Field(default=None, min_length=1, max_length=256)
    last_verified_boundary: str = Field(pattern=r"^[a-z][a-z0-9_]{1,63}$")
    events: tuple[EvidenceEvent, ...] = Field(max_length=MAX_EVENTS)
    native_event_kinds: tuple[str, ...] = Field(default=(), max_length=MAX_EVENTS)
    native_transport_outcome: Literal["pending", "completed", "cancelled", "failed"] = "pending"
    native_terminal_observed: bool = False
    local_cancellation_requested: bool = False
    backend_cleanup_completed: bool = False
    accounting_before: dict[str, int] | None = None
    accounting_after: dict[str, int] | None = None
    request_reservations: tuple[EvidenceReservation, ...] = Field(default=(), max_length=4)
    state_scope: str | None = Field(default=None, max_length=96)
    state_digest_before: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    state_digest_after: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    state_record_count_before: int | None = Field(default=None, ge=0, le=10_000_000)
    state_record_count_after: int | None = Field(default=None, ge=0, le=10_000_000)
    receipt: ExecutionReceipt | None = None
    deterministic_result: EvaluationResult | None = None
    final_result: EvaluationResult | None = None
    response_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    approved_synthetic_response: str | None = Field(default=None, max_length=12_000)
    assessment: ResponseQualityAssessment | None = None
    final_disposition: Literal["pending", "pass", "fail", "missing_evidence", "assessment_pending"] = "pending"

    @classmethod
    def parse_bounded(cls, value: object) -> "ExecutionEvidenceBundle":
        bundle = cls.model_validate(value)
        raw = json.dumps(bundle.model_dump(mode="json"), separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        if len(raw) > MAX_BUNDLE_BYTES or len(bundle.events) > MAX_EVENTS:
            raise ValueError("execution evidence bundle exceeds its bounded format")
        if any(item.sequence != index for index, item in enumerate(bundle.events)):
            raise ValueError("execution evidence event order is invalid")
        return bundle


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


class DevelopmentExecutionEvidenceStore:
    """Single protected artifact; stores evidence only and never authorizes execution."""

    def __init__(self, path: Path, *, protect=None, unprotect=None, secure_acl=True):
        self.path = path
        self.lock_path = path.with_suffix(path.suffix + ".lock")
        self._protect = protect or _require_windows_protection
        self._unprotect = unprotect or _dpapi_unprotect
        self._secure_acl = secure_acl

    @classmethod
    def local_app_data(cls) -> "DevelopmentExecutionEvidenceStore":
        base = Path(os.environ.get("LOCALAPPDATA", ""))
        if os.name != "nt" or not base.is_absolute():
            raise DevelopmentSecretError("Protected development evidence is unavailable")
        return cls(base / "NewEraSaaS" / "S03" / "execution-evidence.dpapi")

    def create(self, *, native_request_id: UUID, organization_id: UUID, actor_id: UUID,
               source_revision: str | None, source_dirty: bool | None,
               accounting_before: dict[str, int] | None) -> ExecutionEvidenceBundle:
        stamp = _now()
        bundle = ExecutionEvidenceBundle.parse_bounded({
            "bundle_id": str(uuid4()), "native_request_id": str(native_request_id),
            "created_at": stamp, "updated_at": stamp,
            "source_revision": source_revision, "source_dirty": source_dirty,
            "organization_id": str(organization_id), "actor_id": str(actor_id),
            "last_verified_boundary": "native_submission_started", "events": [],
            "accounting_before": accounting_before,
        })
        with self._locked():
            entries = self._read_unlocked()
            if any(item.native_request_id == native_request_id for item in entries):
                raise ValueError("native evidence request already exists")
            entries.append(bundle)
            self._write_unlocked(entries)
        return bundle

    def prune_expired(self) -> None:
        if not self.path.exists():
            return
        with self._locked():
            self._write_unlocked(self._read_unlocked())

    @staticmethod
    def _is_retained(item: ExecutionEvidenceBundle) -> bool:
        created = datetime.fromisoformat(item.created_at)
        if created.tzinfo is None:
            raise DevelopmentSecretError("Protected development evidence is invalid")
        return created >= datetime.now(timezone.utc) - timedelta(days=RETENTION_DAYS)

    def get(self, native_request_id: UUID) -> ExecutionEvidenceBundle | None:
        with self._locked():
            return next((item for item in self._read_unlocked()
                         if item.native_request_id == native_request_id and self._is_retained(item)), None)

    def find_run(self, run_id: UUID, correlation_id: UUID, *, organization_id: UUID,
                 actor_id: UUID) -> ExecutionEvidenceBundle | None:
        with self._locked():
            return next((item for item in self._read_unlocked()
                         if item.run_id == run_id and item.correlation_id == correlation_id
                         and item.organization_id == organization_id and item.actor_id == actor_id
                         and self._is_retained(item)), None)

    def find_run_for_actor(self, run_id: UUID, correlation_id: UUID, *, actor_id: UUID) -> ExecutionEvidenceBundle | None:
        with self._locked():
            return next((item for item in self._read_unlocked()
                         if item.run_id == run_id and item.correlation_id == correlation_id
                         and item.actor_id == actor_id and self._is_retained(item)), None)

    def update(self, native_request_id: UUID, *, expected_organization_id: UUID,
               mutate) -> ExecutionEvidenceBundle | None:
        with self._locked():
            entries = self._read_unlocked()
            for index, current in enumerate(entries):
                if current.native_request_id != native_request_id:
                    continue
                if current.organization_id != expected_organization_id:
                    return None
                changed = mutate(current.model_dump(mode="json"))
                if changed is None:
                    return None
                changed["updated_at"] = _now()
                bundle = ExecutionEvidenceBundle.parse_bounded(changed)
                entries[index] = bundle
                self._write_unlocked(entries)
                return bundle
            return None

    def list_for(self, *, organization_id: UUID, actor_id: UUID, limit: int = 20) -> tuple[ExecutionEvidenceBundle, ...]:
        if not 1 <= limit <= 20:
            raise ValueError("evidence list limit is invalid")
        with self._locked():
            entries = self._read_unlocked()
            cutoff = datetime.now(timezone.utc) - timedelta(days=RETENTION_DAYS)
            return tuple(item for item in reversed(entries)
                         if self._is_retained(item) and datetime.fromisoformat(item.created_at) >= cutoff
                         and item.organization_id == organization_id and item.actor_id == actor_id)[:limit]

    @contextmanager
    def _locked(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        _reject_reparse_point(self.path.parent)
        _reject_reparse_point(self.path)
        _reject_reparse_point(self.lock_path)
        if self._secure_acl:
            _set_private_acl(self.path.parent, directory=True)
        with self.lock_path.open("a+b") as stream:
            if self._secure_acl:
                _set_private_acl(self.lock_path, directory=False)
            stream.seek(0, os.SEEK_END)
            if stream.tell() == 0:
                stream.write(b"0")
                stream.flush()
            stream.seek(0)
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(stream.fileno(), msvcrt.LK_LOCK, 1)
            else:
                import fcntl
                fcntl.flock(stream.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                if os.name == "nt":
                    stream.seek(0)
                    msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    fcntl.flock(stream.fileno(), fcntl.LOCK_UN)

    def _read_unlocked(self) -> list[ExecutionEvidenceBundle]:
        if not self.path.exists():
            return []
        if self.path.stat().st_size > MAX_STORE_BYTES:
            raise DevelopmentSecretError("Protected development evidence is unavailable")
        try:
            raw = self._unprotect(self.path.read_bytes())
            data = json.loads(raw)
            if set(data) != {"schema_version", "bundles"} or data["schema_version"] != "1":
                raise ValueError
            bundles = [ExecutionEvidenceBundle.parse_bounded(item) for item in data["bundles"]]
            if len(bundles) > MAX_BUNDLES or len({item.native_request_id for item in bundles}) != len(bundles):
                raise ValueError
            return bundles
        except (OSError, ValueError, TypeError, KeyError, ValidationError, json.JSONDecodeError) as error:
            raise DevelopmentSecretError("Protected development evidence is invalid or unavailable") from error

    def _write_unlocked(self, bundles: list[ExecutionEvidenceBundle]) -> None:
        cutoff = datetime.now(timezone.utc) - timedelta(days=RETENTION_DAYS)
        retained = []
        for item in bundles:
            try:
                created = datetime.fromisoformat(item.created_at)
            except ValueError:
                raise DevelopmentSecretError("Protected development evidence is invalid")
            if created >= cutoff:
                retained.append(item)
        if len(retained) > MAX_BUNDLES:
            raise DevelopmentSecretError("Development evidence capacity is exhausted")
        clear = json.dumps({"schema_version": "1", "bundles": [item.model_dump(mode="json") for item in retained]},
                           separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        if len(clear) > MAX_STORE_BYTES:
            raise DevelopmentSecretError("Development evidence capacity is exhausted")
        if self._secure_acl:
            _atomic_protected_write(self.path, clear, secure_file=not self.path.exists())
            return
        protected = self._protect(clear)
        descriptor, temporary_name = tempfile.mkstemp(prefix=".s03-evidence-", dir=self.path.parent)
        try:
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(protected)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary_name, self.path)
        finally:
            if os.path.exists(temporary_name):
                os.unlink(temporary_name)


def _require_windows_protection(clear: bytes) -> bytes:
    from s04.dev_cloud_security import _dpapi_protect
    return _dpapi_protect(clear)
