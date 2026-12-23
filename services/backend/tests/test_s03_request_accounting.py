"""Prospective request accounting invariants; all stores use disposable paths."""

from __future__ import annotations

import asyncio
import json
import multiprocessing
import os
from pathlib import Path
from uuid import uuid4

import pytest

from s04.dev_cloud_security import (
    CloudBudgetExceeded,
    CloudRequestBudget,
    CloudReservationError,
    DevelopmentCloudSecrets,
    _atomic_protected_write,
    _dpapi_unprotect,
)


def _reserve_from_process(directory: str, result_queue) -> None:
    budget = CloudRequestBudget(DevelopmentCloudSecrets(Path(directory)))
    try:
        asyncio.run(budget.reserve({"message": "synthetic concurrent reservation"}, 1200))
        result_queue.put("reserved")
    except CloudBudgetExceeded:
        result_queue.put("rejected")
    finally:
        result_queue.close()
        result_queue.join_thread()


def _leave_dispatched_request(directory: str, result_queue) -> None:
    budget = CloudRequestBudget(DevelopmentCloudSecrets(Path(directory)))
    reservation_id = asyncio.run(budget.reserve({"message": "synthetic interrupted request"}, 1200))
    asyncio.run(budget.mark_dispatch_initiated(reservation_id))
    result_queue.put(reservation_id)
    result_queue.close()
    result_queue.join_thread()


def test_memory_request_lifecycle_applies_usage_once_and_rejects_invalid_transitions():
    budget = CloudRequestBudget()
    reservation = asyncio.run(budget.reserve({"input": "synthetic"}, 1200))
    with pytest.raises(CloudReservationError):
        asyncio.run(budget.finish_reservation(reservation, "completed", 3, 2))
    asyncio.run(budget.mark_dispatch_initiated(reservation))
    assert asyncio.run(budget.finish_reservation(reservation, "completed", 3, 2)) is True
    assert asyncio.run(budget.finish_reservation(reservation, "completed", 3, 2)) is False
    with pytest.raises(CloudReservationError):
        asyncio.run(budget.finish_reservation(reservation, "completed", 4, 2))
    snapshot = budget.snapshot()
    assert snapshot["requests_reserved"] == 1
    assert snapshot["provider_input_tokens_reported"] == 3
    assert snapshot["provider_output_tokens_reported"] == 2


def test_memory_request_cancelled_before_dispatch_is_recorded_without_dispatch():
    budget = CloudRequestBudget()
    reservation = asyncio.run(budget.reserve({"message": "synthetic pre-dispatch cancellation"}, 1200))
    assert asyncio.run(budget.finish_reservation(reservation, "not_dispatched")) is True
    with pytest.raises(CloudReservationError):
        asyncio.run(budget.mark_dispatch_initiated(reservation))
    assert budget.snapshot()["requests_reserved"] == 1
    assert budget.snapshot()["provider_input_tokens_reported"] == 0


@pytest.mark.skipif(os.name != "nt", reason="persistent accounting uses user-scoped Windows DPAPI")
def test_v1_aggregate_migrates_without_fabricating_historical_request_rows(tmp_path):
    store = DevelopmentCloudSecrets(tmp_path / "legacy-copy")
    store._ensure_directory()
    legacy = {
        "version": 1,
        "requests_reserved": 5,
        "input_bytes_reserved": 7159,
        "output_tokens_reserved": 6000,
        "estimated_cost_nano_usd": 32369250,
        "provider_input_tokens_reported": 1605,
        "provider_output_tokens_reported": 314,
    }
    _atomic_protected_write(
        store.budget_path,
        json.dumps(legacy, separators=(",", ":")).encode("ascii"),
        secure_file=True,
    )
    budget = CloudRequestBudget(store)
    reservation_id = asyncio.run(budget.reserve({"message": "new synthetic request"}, 20))
    migrated = json.loads(_dpapi_unprotect(store.budget_path.read_bytes()))

    assert migrated["version"] == 2
    assert migrated["legacy_unattributed"] == legacy
    assert len(migrated["reservations"]) == 1
    assert migrated["reservations"][0]["reservation_id"] == reservation_id
    assert migrated["requests_reserved"] == 6
    assert migrated["input_bytes_reserved"] == legacy["input_bytes_reserved"] + len(
        json.dumps({"message": "new synthetic request"}, separators=(",", ":"), ensure_ascii=False).encode()
    )
    assert migrated["output_tokens_reserved"] == legacy["output_tokens_reserved"] + 20
    assert migrated["provider_input_tokens_reported"] == legacy["provider_input_tokens_reported"]
    assert migrated["provider_output_tokens_reported"] == legacy["provider_output_tokens_reported"]


@pytest.mark.skipif(os.name != "nt", reason="persistent accounting uses user-scoped Windows DPAPI")
def test_persistent_lifecycle_and_dead_dispatched_process_becomes_uncertain(tmp_path):
    root = tmp_path / "interruption-copy"
    queue = multiprocessing.get_context("spawn").Queue()
    process = multiprocessing.get_context("spawn").Process(
        target=_leave_dispatched_request, args=(str(root), queue)
    )
    process.start()
    reservation_id = queue.get(timeout=20)
    process.join(timeout=20)
    assert process.exitcode == 0
    queue.close()
    queue.join_thread()

    snapshot = CloudRequestBudget(DevelopmentCloudSecrets(root)).snapshot()
    assert snapshot["requests_reserved"] == 1
    state = json.loads(_dpapi_unprotect((root / "cloud-budget.dpapi").read_bytes()))
    request = next(item for item in state["reservations"] if item["reservation_id"] == reservation_id)
    assert request["dispatch_initiated_at"] is not None
    assert request["terminal_outcome"] == "uncertain"
    assert request["provider_input_tokens"] is None
    assert request["provider_output_tokens"] is None


@pytest.mark.skipif(os.name != "nt", reason="cross-process file locking uses Windows DPAPI and ACLs")
def test_cross_process_budget_reservations_remain_atomic(tmp_path):
    root = tmp_path / "multiprocess-copy"
    budget = CloudRequestBudget(DevelopmentCloudSecrets(root))
    for _ in range(35):
        asyncio.run(budget.reserve({"message": "synthetic prior reservation"}, 1200))

    context = multiprocessing.get_context("spawn")
    queue = context.Queue()
    processes = [context.Process(target=_reserve_from_process, args=(str(root), queue)) for _ in range(10)]
    for process in processes:
        process.start()
    results = [queue.get(timeout=30) for _ in processes]
    for process in processes:
        process.join(timeout=30)
        assert process.exitcode == 0
    queue.close()
    queue.join_thread()

    assert results.count("reserved") == 5
    assert results.count("rejected") == 5
    assert CloudRequestBudget(DevelopmentCloudSecrets(root)).snapshot()["requests_reserved"] == 40


@pytest.mark.skipif(os.name != "nt", reason="persistent accounting uses user-scoped Windows DPAPI")
def test_persistent_reservation_write_failure_is_fail_closed_and_atomic(tmp_path, monkeypatch):
    root = tmp_path / "write-failure-copy"
    store = DevelopmentCloudSecrets(root)
    original_write = store._write_budget_state

    def fail_write(_state):
        raise OSError("synthetic atomic persistence failure")

    monkeypatch.setattr(store, "_write_budget_state", fail_write)
    with pytest.raises(OSError):
        asyncio.run(CloudRequestBudget(store).reserve({"message": "synthetic"}, 100))
    monkeypatch.setattr(store, "_write_budget_state", original_write)
    assert CloudRequestBudget(store).snapshot()["requests_reserved"] == 0
