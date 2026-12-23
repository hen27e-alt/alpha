"""Persistent SQLite-backed job queue for long-running ALPHA production tasks.

This module provides durable job state and atomic worker claiming. It deliberately
does not execute arbitrary payloads: concrete handlers are registered by workers.
"""
from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from alpha_engine.operations import connection

router = APIRouter(prefix="/v1/jobs", tags=["jobs"])
JobStatus = Literal["queued", "running", "waiting_for_approval", "completed", "failed", "cancelled"]
ACTIVE = {"queued", "running", "waiting_for_approval"}
TERMINAL = {"completed", "failed", "cancelled"}
TRANSITIONS = {
    "queued": {"running", "cancelled"},
    "running": {"waiting_for_approval", "completed", "failed", "cancelled", "queued"},
    "waiting_for_approval": {"queued", "cancelled"},
    "completed": set(), "failed": {"queued"}, "cancelled": set(),
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _init(conn: sqlite3.Connection) -> None:
    conn.execute("""
    CREATE TABLE IF NOT EXISTS production_jobs (
      id TEXT PRIMARY KEY,
      job_type TEXT NOT NULL,
      status TEXT NOT NULL,
      payload_json TEXT NOT NULL,
      result_json TEXT,
      error_code TEXT,
      error_message TEXT,
      progress REAL NOT NULL DEFAULT 0,
      attempt INTEGER NOT NULL DEFAULT 0,
      max_attempts INTEGER NOT NULL DEFAULT 3,
      idempotency_key TEXT UNIQUE,
      created_at TEXT NOT NULL,
      updated_at TEXT NOT NULL,
      started_at TEXT,
      finished_at TEXT
    )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_jobs_status_created ON production_jobs(status, created_at)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_jobs_type_created ON production_jobs(job_type, created_at)")


def _decode(row: sqlite3.Row | None) -> dict[str, Any] | None:
    if row is None:
        return None
    item = dict(row)
    item["payload"] = json.loads(item.pop("payload_json"))
    raw_result = item.pop("result_json")
    item["result"] = json.loads(raw_result) if raw_result else None
    return item


class JobCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    job_type: str = Field(min_length=2, max_length=80, pattern=r"^[a-z][a-z0-9_.-]+$")
    payload: dict[str, Any] = Field(default_factory=dict)
    idempotency_key: str | None = Field(default=None, min_length=8, max_length=128)
    max_attempts: int = Field(default=3, ge=1, le=10)


class JobProgress(BaseModel):
    model_config = ConfigDict(extra="forbid")
    progress: float = Field(ge=0, le=100)
    message: str | None = Field(default=None, max_length=500)


class JobFinish(BaseModel):
    model_config = ConfigDict(extra="forbid")
    result: dict[str, Any] = Field(default_factory=dict)


class JobFailure(BaseModel):
    model_config = ConfigDict(extra="forbid")
    error_code: str = Field(min_length=2, max_length=80)
    error_message: str = Field(min_length=1, max_length=1000)
    retryable: bool = True


@router.post("", status_code=202)
def create_job(body: JobCreate) -> dict:
    now = _now()
    job_id = uuid.uuid4().hex
    with connection() as conn:
        _init(conn)
        if body.idempotency_key:
            existing = conn.execute("SELECT * FROM production_jobs WHERE idempotency_key=?", (body.idempotency_key,)).fetchone()
            if existing:
                return {**_decode(existing), "reused": True}
        try:
            conn.execute(
                """INSERT INTO production_jobs
                (id,job_type,status,payload_json,idempotency_key,max_attempts,created_at,updated_at)
                VALUES (?,?,?,?,?,?,?,?)""",
                (job_id, body.job_type, "queued", json.dumps(body.payload, ensure_ascii=False), body.idempotency_key, body.max_attempts, now, now),
            )
        except sqlite3.IntegrityError:
            existing = conn.execute("SELECT * FROM production_jobs WHERE idempotency_key=?", (body.idempotency_key,)).fetchone()
            if existing:
                return {**_decode(existing), "reused": True}
            raise
        row = conn.execute("SELECT * FROM production_jobs WHERE id=?", (job_id,)).fetchone()
        return {**_decode(row), "reused": False}


@router.get("")
def list_jobs(status: str | None = None, limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0)) -> dict:
    if status and status not in ACTIVE | TERMINAL:
        raise HTTPException(422, detail={"code": "invalid_job_status", "message": "Unknown job status."})
    with connection() as conn:
        _init(conn)
        if status:
            rows = conn.execute("SELECT * FROM production_jobs WHERE status=? ORDER BY created_at DESC LIMIT ? OFFSET ?", (status, limit, offset)).fetchall()
            total = conn.execute("SELECT COUNT(*) FROM production_jobs WHERE status=?", (status,)).fetchone()[0]
        else:
            rows = conn.execute("SELECT * FROM production_jobs ORDER BY created_at DESC LIMIT ? OFFSET ?", (limit, offset)).fetchall()
            total = conn.execute("SELECT COUNT(*) FROM production_jobs").fetchone()[0]
        return {"items": [_decode(row) for row in rows], "total": total, "limit": limit, "offset": offset}


@router.get("/{job_id}")
def get_job(job_id: str) -> dict:
    with connection() as conn:
        _init(conn)
        row = conn.execute("SELECT * FROM production_jobs WHERE id=?", (job_id,)).fetchone()
        if row is None:
            raise HTTPException(404, detail={"code": "job_not_found", "message": "Job not found."})
        return _decode(row)


@router.post("/claim-next")
def claim_next_job() -> dict:
    """Atomically claim one queued job. Worker must be authenticated by API middleware."""
    now = _now()
    with connection() as conn:
        _init(conn)
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute("SELECT id FROM production_jobs WHERE status='queued' ORDER BY created_at,id LIMIT 1").fetchone()
        if row is None:
            return {"job": None}
        job_id = row["id"]
        conn.execute(
            """UPDATE production_jobs SET status='running', attempt=attempt+1,
            started_at=COALESCE(started_at,?), updated_at=? WHERE id=? AND status='queued'""",
            (now, now, job_id),
        )
        claimed = conn.execute("SELECT * FROM production_jobs WHERE id=?", (job_id,)).fetchone()
        return {"job": _decode(claimed)}


@router.patch("/{job_id}/progress")
def update_progress(job_id: str, body: JobProgress) -> dict:
    with connection() as conn:
        _init(conn)
        row = conn.execute("SELECT status FROM production_jobs WHERE id=?", (job_id,)).fetchone()
        if row is None:
            raise HTTPException(404, detail={"code": "job_not_found", "message": "Job not found."})
        if row["status"] != "running":
            raise HTTPException(409, detail={"code": "invalid_job_transition", "message": "Only running jobs can report progress."})
        conn.execute("UPDATE production_jobs SET progress=?,updated_at=? WHERE id=?", (body.progress, _now(), job_id))
        return {"id": job_id, "status": "running", "progress": body.progress, "message": body.message}


@router.post("/{job_id}/complete")
def complete_job(job_id: str, body: JobFinish) -> dict:
    with connection() as conn:
        _init(conn)
        row = conn.execute("SELECT status FROM production_jobs WHERE id=?", (job_id,)).fetchone()
        if row is None:
            raise HTTPException(404, detail={"code": "job_not_found", "message": "Job not found."})
        if row["status"] != "running":
            raise HTTPException(409, detail={"code": "invalid_job_transition", "message": "Only running jobs can complete."})
        now = _now()
        conn.execute("UPDATE production_jobs SET status='completed',progress=100,result_json=?,updated_at=?,finished_at=? WHERE id=?", (json.dumps(body.result, ensure_ascii=False), now, now, job_id))
        return {"id": job_id, "status": "completed", "progress": 100}


@router.post("/{job_id}/fail")
def fail_job(job_id: str, body: JobFailure) -> dict:
    with connection() as conn:
        _init(conn)
        row = conn.execute("SELECT status,attempt,max_attempts FROM production_jobs WHERE id=?", (job_id,)).fetchone()
        if row is None:
            raise HTTPException(404, detail={"code": "job_not_found", "message": "Job not found."})
        if row["status"] != "running":
            raise HTTPException(409, detail={"code": "invalid_job_transition", "message": "Only running jobs can fail."})
        retry = body.retryable and row["attempt"] < row["max_attempts"]
        status = "queued" if retry else "failed"
        now = _now()
        conn.execute("UPDATE production_jobs SET status=?,error_code=?,error_message=?,updated_at=?,finished_at=? WHERE id=?", (status, body.error_code, body.error_message, now, None if retry else now, job_id))
        return {"id": job_id, "status": status, "will_retry": retry}


@router.post("/{job_id}/cancel")
def cancel_job(job_id: str) -> dict:
    with connection() as conn:
        _init(conn)
        row = conn.execute("SELECT status FROM production_jobs WHERE id=?", (job_id,)).fetchone()
        if row is None:
            raise HTTPException(404, detail={"code": "job_not_found", "message": "Job not found."})
        if row["status"] in TERMINAL:
            raise HTTPException(409, detail={"code": "job_already_finished", "message": "A finished job cannot be cancelled."})
        conn.execute("UPDATE production_jobs SET status='cancelled',updated_at=?,finished_at=? WHERE id=?", (_now(), _now(), job_id))
        return {"id": job_id, "status": "cancelled"}
