"""Focused persistence and fail-closed validation for development evidence bundles."""

import base64
import json
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from s04.dev_cloud_security import DevelopmentSecretError
from s04.dev_execution_evidence import DevelopmentExecutionEvidenceStore, ExecutionEvidenceBundle


def _store(path):
    return DevelopmentExecutionEvidenceStore(
        path,
        protect=lambda value: base64.b64encode(value),
        unprotect=lambda value: base64.b64decode(value, validate=True),
        secure_acl=False,
    )


def test_bundle_persists_and_reloads_with_actor_and_organization_scope(tmp_path):
    path = tmp_path / "evidence.dpapi"
    actor, organization, request = uuid4(), uuid4(), uuid4()
    store = _store(path)
    created = store.create(
        native_request_id=request,
        organization_id=organization,
        actor_id=actor,
        source_revision="a" * 40,
        source_dirty=False,
        accounting_before={"version": 2, "requests_reserved": 0},
    )
    updated = store.update(
        request,
        expected_organization_id=organization,
        mutate=lambda item: item.update({"last_verified_boundary": "backend_request_admitted"}) or item,
    )
    assert updated is not None
    assert _store(path).get(request).bundle_id == created.bundle_id
    assert _store(path).list_for(organization_id=organization, actor_id=actor)[0].last_verified_boundary == "backend_request_admitted"
    assert _store(path).list_for(organization_id=uuid4(), actor_id=actor) == ()
    assert _store(path).list_for(organization_id=organization, actor_id=uuid4()) == ()
    assert request.bytes not in path.read_bytes()


def test_bundle_rejects_unknown_unbounded_or_mismatched_evidence(tmp_path):
    request, organization, actor = uuid4(), uuid4(), uuid4()
    store = _store(tmp_path / "evidence.dpapi")
    store.create(
        native_request_id=request, organization_id=organization, actor_id=actor,
        source_revision=None, source_dirty=None, accounting_before=None,
    )
    with pytest.raises(ValueError):
        store.update(
            request, expected_organization_id=organization,
            mutate=lambda item: item.update({"raw_provider_payload": "must be rejected"}) or item,
        )
    assert store.update(request, expected_organization_id=uuid4(), mutate=lambda item: item) is None
    with pytest.raises(ValueError):
        ExecutionEvidenceBundle.parse_bounded({
            "bundle_id": str(uuid4()), "native_request_id": str(uuid4()),
            "created_at": "2026-12-27T00:00:00+00:00", "updated_at": "2026-12-27T00:00:00+00:00",
            "organization_id": str(organization), "actor_id": str(actor),
            "last_verified_boundary": "native_submission_started", "events": [],
            "approved_synthetic_response": "x" * 12_001,
        })


def test_corrupt_protected_artifact_fails_closed(tmp_path):
    path = tmp_path / "evidence.dpapi"
    path.write_bytes(b"not-protected-evidence")
    with pytest.raises(DevelopmentSecretError):
        _store(path).list_for(organization_id=uuid4(), actor_id=uuid4())


def test_protection_failure_does_not_create_a_bundle(tmp_path):
    path = tmp_path / "evidence.dpapi"
    store = DevelopmentExecutionEvidenceStore(
        path,
        protect=lambda _: (_ for _ in ()).throw(DevelopmentSecretError("protected store unavailable")),
        unprotect=lambda value: value,
        secure_acl=False,
    )
    request = uuid4()
    with pytest.raises(DevelopmentSecretError):
        store.create(
            native_request_id=request, organization_id=uuid4(), actor_id=uuid4(),
            source_revision=None, source_dirty=None, accounting_before=None,
        )
    assert store.get(request) is None


def test_conditional_update_abort_preserves_the_persisted_bundle(tmp_path):
    path = tmp_path / "evidence.dpapi"
    store = _store(path)
    request, organization = uuid4(), uuid4()
    store.create(
        native_request_id=request, organization_id=organization, actor_id=uuid4(),
        source_revision=None, source_dirty=None, accounting_before=None,
    )
    before = path.read_bytes()
    assert store.update(request, expected_organization_id=organization, mutate=lambda _item: None) is None
    assert path.read_bytes() == before


def test_expired_bundle_is_not_available_and_is_pruned(tmp_path):
    path = tmp_path / "evidence.dpapi"
    store = _store(path)
    request, organization, actor = uuid4(), uuid4(), uuid4()
    store.create(
        native_request_id=request, organization_id=organization, actor_id=actor,
        source_revision=None, source_dirty=None, accounting_before=None,
    )
    protected = json.loads(base64.b64decode(path.read_bytes(), validate=True))
    protected["bundles"][0]["created_at"] = (datetime.now(timezone.utc) - timedelta(days=31)).isoformat()
    path.write_bytes(base64.b64encode(json.dumps(protected).encode()))
    assert store.get(request) is None
    assert store.list_for(organization_id=organization, actor_id=actor) == ()
    store.prune_expired()
    assert store.get(request) is None
    protected = json.loads(base64.b64decode(path.read_bytes(), validate=True))
    assert protected["bundles"] == []
