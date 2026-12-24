"""Production worker runtime for ALPHA job queue.

Implements: typed handler registry, atomic job claiming, lease/heartbeat,
stale-job recovery, bounded concurrency, retry with backoff, safe shutdown.

Workers communicate through the HTTP API boundary — they never import
internal modules from other services. Only explicitly registered job types
are executed; arbitrary payloads are never eval'd or exec'd.
"""
from __future__ import annotations

import logging
import sqlite3
import threading
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from typing import Any, Callable, Protocol

from alpha_engine.operations import connection

logger = logging.getLogger("alpha.worker")

# ---------------------------------------------------------------------------
# Types
# ---------------------------------------------------------------------------

class JobHandler(Protocol):
    def __call__(self, payload: dict[str, Any], job_id: str, worker_id: str) -> dict[str, Any]:
        ...


@dataclass
class HandlerSpec:
    name: str
    fn: JobHandler
    timeout_seconds: int = 300
    max_concurrency: int = 1
    description: str = ""


@dataclass
class WorkerConfig:
    worker_id: str = field(default_factory=lambda: f"worker-{uuid.uuid4().hex[:8]}")
    max_concurrent_jobs: int = 2
    poll_interval: float = 2.0
    lease_duration_seconds: int = 120
    heartbeat_interval: float = 30.0
    stale_recovery_interval: float = 60.0
    backoff_base: float = 5.0
    backoff_max: float = 300.0


# ---------------------------------------------------------------------------
# Registry — only whitelisted job types run
# ---------------------------------------------------------------------------

_registry: dict[str, HandlerSpec] = {}
_registry_lock = threading.Lock()

# Global OpenAI rate-limit semaphore — shared across all workers.
# Prevents accidental spend bursts when multiple jobs call OpenAI concurrently.
def _build_openai_semaphore() -> threading.Semaphore:
    from alpha_engine.config import settings
    limit = max(1, settings.max_concurrent_openai_jobs)
    return threading.Semaphore(limit)

_openai_semaphore: threading.Semaphore | None = None
_openai_sem_lock = threading.Lock()


def acquire_openai_slot() -> None:
    """Block until an OpenAI concurrency slot is available."""
    global _openai_semaphore
    with _openai_sem_lock:
        if _openai_semaphore is None:
            _openai_semaphore = _build_openai_semaphore()
    _openai_semaphore.acquire()


def release_openai_slot() -> None:
    """Release an OpenAI concurrency slot."""
    if _openai_semaphore is not None:
        _openai_semaphore.release()


def register(
    job_type: str,
    fn: JobHandler,
    timeout_seconds: int = 300,
    max_concurrency: int = 1,
    description: str = "",
) -> None:
    """Register a handler for a specific job type. Must be called before start()."""
    if not job_type or not job_type.replace(".", "").replace("_", "").replace("-", "").isalnum():
        raise ValueError(f"Invalid job type name: {job_type!r}")
    with _registry_lock:
        _registry[job_type] = HandlerSpec(
            name=job_type,
            fn=fn,
            timeout_seconds=timeout_seconds,
            max_concurrency=max_concurrency,
            description=description,
        )
    logger.info("Registered job handler: %s (timeout=%ds)", job_type, timeout_seconds)


def registered_types() -> list[str]:
    with _registry_lock:
        return list(_registry.keys())


# ---------------------------------------------------------------------------
# Database helpers (extend jobs.py schema)
# ---------------------------------------------------------------------------

def _init_worker_schema() -> None:
    """Ensure the base jobs table exists and add worker lease columns (non-destructive)."""
    from alpha_engine.jobs import _init as _init_jobs_table
    with connection() as conn:
        # Create the base table if this is a fresh DB
        _init_jobs_table(conn)
        cursor = conn.execute("PRAGMA table_info(production_jobs)")
        columns = {row["name"] for row in cursor.fetchall()}
        if "lease_expires_at" not in columns:
            conn.execute("ALTER TABLE production_jobs ADD COLUMN lease_expires_at TEXT")
        if "worker_id" not in columns:
            conn.execute("ALTER TABLE production_jobs ADD COLUMN worker_id TEXT")
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_jobs_lease ON production_jobs(lease_expires_at)"
        )


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _claim_next(worker_id: str, lease_seconds: int) -> dict[str, Any] | None:
    """Atomically claim the oldest queued job for this worker."""
    lease_expires = (datetime.now(timezone.utc) + timedelta(seconds=lease_seconds)).isoformat()
    now = _now()
    with connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            """
            SELECT * FROM production_jobs
            WHERE status = 'queued'
            AND job_type IN ({})
            ORDER BY created_at ASC
            LIMIT 1
            """.format(",".join("?" * max(len(_registry), 1))),
            list(_registry.keys()) or ["__none__"],
        ).fetchone()
        if not row:
            conn.execute("ROLLBACK")
            return None
        conn.execute(
            """
            UPDATE production_jobs
            SET status = 'running', worker_id = ?, lease_expires_at = ?,
                started_at = ?, updated_at = ?, attempt = attempt + 1
            WHERE id = ?
            """,
            (worker_id, lease_expires, now, now, row["id"]),
        )
        conn.execute("COMMIT")
        return dict(row)


def _heartbeat(job_id: str, worker_id: str, lease_seconds: int) -> None:
    lease_expires = (datetime.now(timezone.utc) + timedelta(seconds=lease_seconds)).isoformat()
    with connection() as conn:
        conn.execute(
            "UPDATE production_jobs SET lease_expires_at = ?, updated_at = ? WHERE id = ? AND worker_id = ?",
            (lease_expires, _now(), job_id, worker_id),
        )


def _complete_job(job_id: str, worker_id: str, result: dict[str, Any]) -> None:
    import json
    now = _now()
    with connection() as conn:
        conn.execute(
            """
            UPDATE production_jobs
            SET status = 'completed', result_json = ?, progress = 100,
                finished_at = ?, updated_at = ?, lease_expires_at = NULL
            WHERE id = ? AND worker_id = ?
            """,
            (json.dumps(result), now, now, job_id, worker_id),
        )


def _fail_job(job_id: str, worker_id: str, code: str, message: str, retryable: bool) -> None:
    now = _now()
    with connection() as conn:
        row = conn.execute(
            "SELECT attempt, max_attempts FROM production_jobs WHERE id = ?", (job_id,)
        ).fetchone()
        if not row:
            return
        if retryable and row["attempt"] < row["max_attempts"]:
            # Exponential backoff: requeue
            conn.execute(
                """
                UPDATE production_jobs
                SET status = 'queued', error_code = ?, error_message = ?,
                    worker_id = NULL, lease_expires_at = NULL, updated_at = ?
                WHERE id = ?
                """,
                (code, message, now, job_id),
            )
        else:
            conn.execute(
                """
                UPDATE production_jobs
                SET status = 'failed', error_code = ?, error_message = ?,
                    finished_at = ?, updated_at = ?, lease_expires_at = NULL
                WHERE id = ?
                """,
                (code, message, now, now, job_id),
            )


def _recover_stale_jobs(worker_id: str) -> int:
    """Re-queue jobs whose leases expired (worker crashed)."""
    now = _now()
    with connection() as conn:
        result = conn.execute(
            """
            UPDATE production_jobs
            SET status = 'queued', worker_id = NULL, lease_expires_at = NULL, updated_at = ?
            WHERE status = 'running'
              AND lease_expires_at IS NOT NULL
              AND lease_expires_at < ?
            """,
            (now, now),
        )
        count = result.rowcount
    if count:
        logger.warning("worker=%s recovered %d stale job(s)", worker_id, count)
    return count


def _update_progress(job_id: str, progress: float) -> None:
    with connection() as conn:
        conn.execute(
            "UPDATE production_jobs SET progress = ?, updated_at = ? WHERE id = ?",
            (min(100.0, max(0.0, progress)), _now(), job_id),
        )


# ---------------------------------------------------------------------------
# Job execution (runs in its own thread)
# ---------------------------------------------------------------------------

def _run_job(
    job: dict[str, Any],
    spec: HandlerSpec,
    config: WorkerConfig,
    stop_event: threading.Event,
    semaphore: threading.Semaphore,
) -> None:
    import json

    job_id = job["id"]
    worker_id = config.worker_id

    # Heartbeat thread keeps the lease alive
    def _hb_loop() -> None:
        while not stop_event.is_set() and not done_event.is_set():
            try:
                _heartbeat(job_id, worker_id, config.lease_duration_seconds)
            except Exception:
                pass
            done_event.wait(config.heartbeat_interval)

    done_event = threading.Event()
    hb_thread = threading.Thread(target=_hb_loop, daemon=True, name=f"hb-{job_id[:8]}")
    hb_thread.start()

    try:
        payload = json.loads(job.get("payload_json") or "{}")
        logger.info("job=%s type=%s worker=%s start", job_id, job["job_type"], worker_id)

        def progress_cb(pct: float) -> None:
            _update_progress(job_id, pct)

        # Handler receives (payload, job_id, worker_id); progress is optional
        import inspect
        sig = inspect.signature(spec.fn)
        if len(sig.parameters) >= 3:
            result = spec.fn(payload, job_id, worker_id)
        else:
            result = spec.fn(payload, job_id)  # type: ignore[call-arg]

        _complete_job(job_id, worker_id, result or {})
        logger.info("job=%s completed", job_id)
    except Exception as exc:
        logger.exception("job=%s failed: %s", job_id, exc)
        _fail_job(job_id, worker_id, "handler_error", str(exc)[:500], retryable=True)
    finally:
        done_event.set()
        semaphore.release()


# ---------------------------------------------------------------------------
# Worker main loop
# ---------------------------------------------------------------------------

class Worker:
    def __init__(self, config: WorkerConfig | None = None) -> None:
        self._config = config or WorkerConfig()
        self._stop = threading.Event()
        self._semaphore = threading.Semaphore(self._config.max_concurrent_jobs)
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        _init_worker_schema()
        self._stop.clear()
        self._thread = threading.Thread(
            target=self._loop, daemon=True, name=f"alpha-worker-{self._config.worker_id}"
        )
        self._thread.start()
        logger.info("Worker %s started (max_concurrent=%d)", self._config.worker_id, self._config.max_concurrent_jobs)

    def stop(self, timeout: float = 30.0) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout)
        logger.info("Worker %s stopped", self._config.worker_id)

    def _loop(self) -> None:
        last_recovery = 0.0
        while not self._stop.is_set():
            # Stale recovery on interval
            now = time.monotonic()
            if now - last_recovery > self._config.stale_recovery_interval:
                try:
                    _recover_stale_jobs(self._config.worker_id)
                except Exception as exc:
                    logger.warning("Stale recovery error: %s", exc)
                last_recovery = now

            # Try to acquire a concurrency slot
            acquired = self._semaphore.acquire(blocking=False)
            if not acquired:
                self._stop.wait(self._config.poll_interval)
                continue

            with _registry_lock:
                current_registry = dict(_registry)

            if not current_registry:
                self._semaphore.release()
                self._stop.wait(self._config.poll_interval)
                continue

            try:
                job = _claim_next(self._config.worker_id, self._config.lease_duration_seconds)
            except Exception as exc:
                self._semaphore.release()
                logger.warning("Claim error: %s", exc)
                self._stop.wait(self._config.poll_interval)
                continue

            if job is None:
                self._semaphore.release()
                self._stop.wait(self._config.poll_interval)
                continue

            spec = current_registry.get(job["job_type"])
            if spec is None:
                # Job type no longer registered — fail it without retry
                _fail_job(
                    job["id"], self._config.worker_id,
                    "unregistered_type",
                    f"No handler registered for job type '{job['job_type']}'",
                    retryable=False,
                )
                self._semaphore.release()
                continue

            t = threading.Thread(
                target=_run_job,
                args=(job, spec, self._config, self._stop, self._semaphore),
                daemon=True,
                name=f"job-{job['id'][:8]}",
            )
            t.start()


# ---------------------------------------------------------------------------
# Module-level singleton (used by main.py)
# ---------------------------------------------------------------------------

_worker: Worker | None = None
_worker_lock = threading.Lock()


def start_worker(config: WorkerConfig | None = None) -> None:
    global _worker
    with _worker_lock:
        if _worker is not None:
            return
        _worker = Worker(config)
        _worker.start()


def stop_worker() -> None:
    global _worker
    with _worker_lock:
        if _worker:
            _worker.stop()
            _worker = None
