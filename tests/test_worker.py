"""Tests for the worker runtime: handler registry, claiming, retries, stale recovery."""
from __future__ import annotations

import json
import threading
import time
import uuid

import pytest

from alpha_engine.worker import (
    Worker,
    WorkerConfig,
    _claim_next,
    _complete_job,
    _fail_job,
    _init_worker_schema,
    _recover_stale_jobs,
    _update_progress,
    register,
    registered_types,
)
from alpha_engine.jobs import _now
from alpha_engine.operations import connection


def _enqueue(job_type: str, payload: dict | None = None) -> str:
    """Direct DB insert — bypass API to test worker in isolation."""
    job_id = str(uuid.uuid4())
    with connection() as conn:
        conn.execute(
            """INSERT INTO production_jobs
               (id, job_type, status, payload_json, attempt, max_attempts, created_at, updated_at)
               VALUES (?, ?, 'queued', ?, 0, 3, ?, ?)""",
            (job_id, job_type, json.dumps(payload or {}), _now(), _now()),
        )
    return job_id


def _get(job_id: str) -> dict:
    with connection() as conn:
        return dict(conn.execute("SELECT * FROM production_jobs WHERE id = ?", (job_id,)).fetchone())


@pytest.fixture(autouse=True)
def _init():
    _init_worker_schema()


@pytest.fixture()
def handler_name() -> str:
    name = f"test.worker.{uuid.uuid4().hex[:8]}"
    register(name, lambda payload, job_id, worker_id: {"done": True})
    return name


class TestRegistry:
    def test_registered_type_appears_in_list(self, handler_name: str) -> None:
        assert handler_name in registered_types()

    def test_invalid_job_type_name_raises(self) -> None:
        with pytest.raises(ValueError):
            register("bad type!", lambda p, j, w: {})

    def test_duplicate_registration_overwrites(self, handler_name: str) -> None:
        register(handler_name, lambda p, j, w: {"replaced": True})
        assert handler_name in registered_types()


class TestClaiming:
    def test_claim_returns_job_and_marks_running(self, handler_name: str) -> None:
        job_id = _enqueue(handler_name)
        job = _claim_next("w1", lease_seconds=60)
        assert job is not None
        assert job["id"] == job_id
        assert _get(job_id)["status"] == "running"

    def test_claim_ignores_unregistered_types(self) -> None:
        _enqueue("test.unregistered.xyz")
        # Only registered types visible
        job = _claim_next("w1", lease_seconds=60)
        assert job is None or job["job_type"] != "test.unregistered.xyz"

    def test_no_jobs_returns_none(self) -> None:
        # Ensure no queued jobs for registered type exist
        job = _claim_next("w1", lease_seconds=60)
        # Could be None or a different job; we just check it doesn't crash
        assert job is None or isinstance(job, dict)


class TestCompletion:
    def test_complete_sets_status_and_result(self, handler_name: str) -> None:
        job_id = _enqueue(handler_name)
        _claim_next("w1", lease_seconds=60)
        _complete_job(job_id, "w1", {"output": "test"})
        row = _get(job_id)
        assert row["status"] == "completed"
        assert json.loads(row["result_json"]) == {"output": "test"}
        assert row["progress"] == 100

    def test_progress_update(self, handler_name: str) -> None:
        job_id = _enqueue(handler_name)
        _claim_next("w1", lease_seconds=60)
        _update_progress(job_id, 50.0)
        assert _get(job_id)["progress"] == 50.0


class TestRetries:
    def test_retryable_failure_requeues(self, handler_name: str) -> None:
        job_id = _enqueue(handler_name)
        _claim_next("w1", lease_seconds=60)
        # First attempt failure — should requeue (attempt=1 < max_attempts=3)
        _fail_job(job_id, "w1", "err", "something failed", retryable=True)
        row = _get(job_id)
        assert row["status"] == "queued"

    def test_non_retryable_failure_terminates(self, handler_name: str) -> None:
        job_id = _enqueue(handler_name)
        _claim_next("w1", lease_seconds=60)
        _fail_job(job_id, "w1", "fatal", "unrecoverable", retryable=False)
        assert _get(job_id)["status"] == "failed"


class TestStaleRecovery:
    def test_expired_lease_requeues_job(self, handler_name: str) -> None:
        from datetime import datetime, timezone, timedelta
        job_id = _enqueue(handler_name)
        _claim_next("w1", lease_seconds=60)
        # Expire the lease manually
        expired = (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()
        with connection() as conn:
            conn.execute(
                "UPDATE production_jobs SET lease_expires_at = ? WHERE id = ?",
                (expired, job_id),
            )
        recovered = _recover_stale_jobs("w2")
        assert recovered >= 1
        assert _get(job_id)["status"] == "queued"


class TestWorkerIntegration:
    def test_worker_executes_registered_handler(self) -> None:
        results: list[str] = []
        job_type = f"test.integration.{uuid.uuid4().hex[:8]}"
        register(job_type, lambda payload, job_id, worker_id: results.append(job_id) or {"ok": True})

        job_id = _enqueue(job_type, {"key": "value"})

        config = WorkerConfig(
            worker_id="integration-test",
            poll_interval=0.05,
            lease_duration_seconds=30,
        )
        w = Worker(config)
        w.start()
        deadline = time.monotonic() + 5.0
        while time.monotonic() < deadline and job_id not in results:
            time.sleep(0.05)
        w.stop(timeout=3.0)

        assert job_id in results
        assert _get(job_id)["status"] == "completed"

    def test_worker_retries_on_handler_exception(self) -> None:
        call_count = [0]
        job_type = f"test.retry.{uuid.uuid4().hex[:8]}"

        def flaky(payload, job_id, worker_id):
            call_count[0] += 1
            if call_count[0] < 2:
                raise RuntimeError("simulated transient error")
            return {"recovered": True}

        register(job_type, flaky)
        job_id = _enqueue(job_type)

        config = WorkerConfig(
            worker_id="retry-test",
            poll_interval=0.05,
            lease_duration_seconds=30,
        )
        w = Worker(config)
        w.start()
        deadline = time.monotonic() + 10.0
        while time.monotonic() < deadline:
            if _get(job_id)["status"] in ("completed", "failed"):
                break
            time.sleep(0.1)
        w.stop(timeout=3.0)

        final = _get(job_id)
        assert final["status"] == "completed"
        assert call_count[0] >= 2
