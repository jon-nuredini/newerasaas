"""Windows development secret and Cloud budget controls, using synthetic credentials only."""

import asyncio
import os
from pathlib import Path
import subprocess
import sys
from uuid import uuid4

import pytest

from s04.dev_cloud_security import (
    MAX_ESTIMATED_COST_NANO_USD,
    MAX_INPUT_TOKEN_PROXY_BYTES,
    MAX_OUTPUT_TOKENS,
    MAX_OUTPUT_TOKENS_PER_REQUEST,
    MAX_REQUESTS,
    CloudBudgetExceeded,
    CloudRequestBudget,
    DevelopmentCloudSecrets,
    DevelopmentSecretError,
)


pytestmark = pytest.mark.skipif(os.name != "nt", reason="S03 credential storage uses Windows user-scoped DPAPI")


def test_dpapi_credential_store_replacement_removal_and_plaintext_exclusion(tmp_path):
    store = DevelopmentCloudSecrets(tmp_path / "synthetic-s03")
    original = "synthetic-cloud-credential-only"
    replacement = "synthetic-cloud-credential-replacement"
    store.store_credential(original)
    encrypted = store.credential_path.read_bytes()
    assert original.encode() not in encrypted
    assert store.load_credential() == original
    store.store_credential(replacement)
    assert store.load_credential() == replacement
    assert store.remove_credential() is True
    assert store.load_credential() is None
    assert store.remove_credential() is False


def test_corrupted_dpapi_credential_fails_closed_without_echoing_data(tmp_path):
    store = DevelopmentCloudSecrets(tmp_path / "synthetic-s03")
    store.store_credential("synthetic-cloud-credential-only")
    store.credential_path.write_bytes(b"invalid synthetic ciphertext")
    with pytest.raises(DevelopmentSecretError) as failure:
        store.load_credential()
    assert "synthetic-cloud-credential" not in str(failure.value)


def test_dpapi_budget_survives_backend_reconstruction_and_is_private(tmp_path):
    store = DevelopmentCloudSecrets(tmp_path / "synthetic-s03")
    first = CloudRequestBudget(store)
    reservation_id = asyncio.run(first.reserve(
        {"input": [{"role": "user", "content": "first context"}]}, 1200,
        run_id=uuid4(), correlation_id=uuid4(), provider_id="openai", model_id="gpt-test",
    ))
    asyncio.run(first.mark_dispatch_initiated(reservation_id))
    asyncio.run(first.finish_reservation(reservation_id, "completed", 23, 17))

    reconstructed = CloudRequestBudget(DevelopmentCloudSecrets(tmp_path / "synthetic-s03"))
    snapshot = reconstructed.snapshot()
    assert snapshot["requests_reserved"] == 1
    assert snapshot["input_bytes_reserved"] > len("first context")
    assert snapshot["output_tokens_reserved"] == 1200
    assert snapshot["provider_input_tokens_reported"] == 23
    assert snapshot["provider_output_tokens_reported"] == 17
    assert b"first context" not in store.budget_path.read_bytes()


def test_budget_enforces_request_input_output_and_estimated_cost_before_dispatch(tmp_path):
    assert MAX_REQUESTS == 44
    assert MAX_OUTPUT_TOKENS == 52_800
    budget = CloudRequestBudget(DevelopmentCloudSecrets(tmp_path / "synthetic-s03"))
    for index in range(MAX_REQUESTS):
        asyncio.run(budget.reserve({"message": f"full repeated context {index}"}, 1200))
    state = budget.snapshot()
    assert state["requests_reserved"] == MAX_REQUESTS
    assert state["output_tokens_reserved"] == MAX_OUTPUT_TOKENS
    assert state["estimated_cost_nano_usd"] <= MAX_ESTIMATED_COST_NANO_USD
    with pytest.raises(CloudBudgetExceeded):
        asyncio.run(budget.reserve({"message": "next request"}, 1200))


def test_budget_rejects_oversized_input_and_output_without_reserving(tmp_path):
    budget = CloudRequestBudget(DevelopmentCloudSecrets(tmp_path / "synthetic-s03"))
    with pytest.raises(CloudBudgetExceeded):
        asyncio.run(budget.reserve({"message": "x" * MAX_INPUT_TOKEN_PROXY_BYTES}, 1))
    with pytest.raises(CloudBudgetExceeded):
        asyncio.run(budget.reserve({"message": "small"}, MAX_OUTPUT_TOKENS_PER_REQUEST + 1))
    assert budget.snapshot()["requests_reserved"] == 0


def test_reset_budget_is_explicit_and_does_not_remove_credential(tmp_path):
    store = DevelopmentCloudSecrets(tmp_path / "synthetic-s03")
    store.store_credential("synthetic-cloud-credential-only")
    store.reserve(
        {"input": "one"}, 1200, run_id=uuid4(), correlation_id=uuid4(),
        provider_id="openai", model_id="gpt-test",
    )
    store.reset_budget()
    assert store.budget_snapshot()["requests_reserved"] == 0
    assert store.load_credential() == "synthetic-cloud-credential-only"


def test_documented_credential_cli_status_runs_from_clean_working_directory(tmp_path):
    environment = os.environ.copy()
    environment["LOCALAPPDATA"] = str(tmp_path / "local-app-data")
    script = Path(__file__).resolve().parents[1] / "tools" / "manage_s03_cloud_credential.py"
    result = subprocess.run(
        [sys.executable, str(script), "status"],
        cwd=tmp_path,
        env=environment,
        capture_output=True,
        text=True,
        timeout=10,
        check=True,
    )
    assert "Development credential configured: no" in result.stdout
    assert "0 requests" in result.stdout
