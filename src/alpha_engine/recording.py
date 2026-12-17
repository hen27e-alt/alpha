"""Recording session and take management, linked to ALPHA projects and media assets."""
from __future__ import annotations

import sqlite3
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from alpha_engine.operations import connection

router = APIRouter(prefix="/v1/recording-sessions", tags=["recording"])


class SessionIn(BaseModel):
    title: str = Field(min_length=1, max_length=180)
    project_id: int | None = Field(default=None, ge=1)
    studio_id: int | None = Field(default=None, ge=1)
    engineer_id: int | None = Field(default=None, ge=1)
    status: str = Field(default="planned", max_length=30)
    started_at: str | None = Field(default=None, max_length=40)
    ended_at: str | None = Field(default=None, max_length=40)
    notes: str | None = Field(default=None, max_length=3000)


class TakeIn(BaseModel):
    asset_id: str | None = Field(default=None, min_length=1, max_length=64)
    status: str = Field(default="recorded", max_length=30)
    notes: str | None = Field(default=None, max_length=2000)


class PatchBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    values: dict[str, Any]


def _init(conn: sqlite3.Connection) -> None:
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS media_assets (\n      id TEXT PRIMARY KEY, filename TEXT NOT NULL, stored_name TEXT NOT NULL UNIQUE,\n      content_type TEXT, size_bytes INTEGER NOT NULL, sha256 TEXT NOT NULL,\n      created_at TEXT NOT NULL\n    );\n    CREATE TABLE IF NOT EXISTS recording_sessions (
      id INTEGER PRIMARY KEY,
      title TEXT NOT NULL,
      project_id INTEGER REFERENCES projects(id) ON DELETE SET NULL,
      studio_id INTEGER REFERENCES studios(id) ON DELETE SET NULL,
      engineer_id INTEGER REFERENCES staff(id) ON DELETE SET NULL,
      status TEXT NOT NULL DEFAULT 'planned',
      started_at TEXT, ended_at TEXT, notes TEXT,
      created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
      CHECK (ended_at IS NULL OR started_at IS NULL OR ended_at >= started_at)
    );
    CREATE INDEX IF NOT EXISTS idx_recording_sessions_project ON recording_sessions(project_id, created_at);
    CREATE TABLE IF NOT EXISTS recording_takes (
      id INTEGER PRIMARY KEY,
      session_id INTEGER NOT NULL REFERENCES recording_sessions(id) ON DELETE CASCADE,
      take_number INTEGER NOT NULL,
      asset_id TEXT REFERENCES media_assets(id) ON DELETE SET NULL,
      status TEXT NOT NULL DEFAULT 'recorded',
      notes TEXT,
      created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
      UNIQUE(session_id, take_number)
    );
    CREATE INDEX IF NOT EXISTS idx_recording_takes_session ON recording_takes(session_id, take_number);
    """)


def _row(row: sqlite3.Row | None):
    return dict(row) if row is not None else None


@router.get("")
def list_sessions():
    with connection() as conn:
        _init(conn)
        rows = conn.execute("""
          SELECT s.*, (SELECT COUNT(*) FROM recording_takes t WHERE t.session_id=s.id) AS take_count
          FROM recording_sessions s ORDER BY s.id DESC
        """).fetchall()
        return [_row(row) for row in rows]


@router.post("", status_code=201)
def create_session(payload: SessionIn):
    values = payload.model_dump()
    if values["started_at"] and values["ended_at"] and values["ended_at"] < values["started_at"]:
        raise HTTPException(422, detail={"code": "invalid_session_range", "message": "End time must not precede start time."})
    with connection() as conn:
        _init(conn)
        try:
            cursor = conn.execute("""
              INSERT INTO recording_sessions(title, project_id, studio_id, engineer_id, status, started_at, ended_at, notes)
              VALUES (:title, :project_id, :studio_id, :engineer_id, :status, :started_at, :ended_at, :notes)
            """, values)
        except sqlite3.IntegrityError as exc:
            raise HTTPException(409, detail={"code": "invalid_relation", "message": "A selected project, studio, or engineer does not exist."}) from exc
        return _row(conn.execute("SELECT * FROM recording_sessions WHERE id=?", (cursor.lastrowid,)).fetchone())


@router.get("/{session_id}")
def get_session(session_id: int):
    with connection() as conn:
        _init(conn)
        session = conn.execute("SELECT * FROM recording_sessions WHERE id=?", (session_id,)).fetchone()
        if session is None:
            raise HTTPException(404, detail={"code": "session_not_found", "message": "Recording session not found."})
        takes = conn.execute("SELECT * FROM recording_takes WHERE session_id=? ORDER BY take_number", (session_id,)).fetchall()
        return {"session": _row(session), "takes": [_row(take) for take in takes]}


@router.patch("/{session_id}")
def patch_session(session_id: int, body: PatchBody):
    allowed = set(SessionIn.model_fields)
    if not body.values or not set(body.values).issubset(allowed):
        raise HTTPException(422, detail={"code": "invalid_fields", "message": "Provide one or more supported session fields."})
    with connection() as conn:
        _init(conn)
        existing = conn.execute("SELECT * FROM recording_sessions WHERE id=?", (session_id,)).fetchone()
        if existing is None:
            raise HTTPException(404, detail={"code": "session_not_found", "message": "Recording session not found."})
        merged = dict(existing); merged.update(body.values)
        if merged["started_at"] and merged["ended_at"] and merged["ended_at"] < merged["started_at"]:
            raise HTTPException(422, detail={"code": "invalid_session_range", "message": "End time must not precede start time."})
        try:
            conn.execute("UPDATE recording_sessions SET " + ", ".join(f"{key}=?" for key in body.values) + " WHERE id=?",
                         [*body.values.values(), session_id])
        except sqlite3.IntegrityError as exc:
            raise HTTPException(409, detail={"code": "invalid_relation", "message": "A selected project, studio, or engineer does not exist."}) from exc
        return _row(conn.execute("SELECT * FROM recording_sessions WHERE id=?", (session_id,)).fetchone())


@router.delete("/{session_id}")
def delete_session(session_id: int):
    with connection() as conn:
        _init(conn)
        cursor = conn.execute("DELETE FROM recording_sessions WHERE id=?", (session_id,))
        if not cursor.rowcount:
            raise HTTPException(404, detail={"code": "session_not_found", "message": "Recording session not found."})
        return {"deleted": True}


@router.post("/{session_id}/takes", status_code=201)
def create_take(session_id: int, payload: TakeIn):
    with connection() as conn:
        _init(conn)
        if conn.execute("SELECT 1 FROM recording_sessions WHERE id=?", (session_id,)).fetchone() is None:
            raise HTTPException(404, detail={"code": "session_not_found", "message": "Recording session not found."})
        if payload.asset_id and conn.execute("SELECT 1 FROM media_assets WHERE id=?", (payload.asset_id,)).fetchone() is None:
            raise HTTPException(404, detail={"code": "asset_not_found", "message": "The selected media asset does not exist."})
        number = conn.execute("SELECT COALESCE(MAX(take_number), 0)+1 FROM recording_takes WHERE session_id=?", (session_id,)).fetchone()[0]
        try:
            cursor = conn.execute("""
              INSERT INTO recording_takes(session_id, take_number, asset_id, status, notes)
              VALUES (?, ?, ?, ?, ?)
            """, (session_id, number, payload.asset_id, payload.status, payload.notes))
        except sqlite3.IntegrityError as exc:
            raise HTTPException(409, detail={"code": "take_conflict", "message": "The take could not be saved."}) from exc
        return _row(conn.execute("SELECT * FROM recording_takes WHERE id=?", (cursor.lastrowid,)).fetchone())


@router.patch("/{session_id}/takes/{take_id}")
def patch_take(session_id: int, take_id: int, body: PatchBody):
    allowed = {"asset_id", "status", "notes"}
    if not body.values or not set(body.values).issubset(allowed):
        raise HTTPException(422, detail={"code": "invalid_fields", "message": "Provide supported take fields."})
    with connection() as conn:
        _init(conn)
        if conn.execute("SELECT 1 FROM recording_takes WHERE id=? AND session_id=?", (take_id, session_id)).fetchone() is None:
            raise HTTPException(404, detail={"code": "take_not_found", "message": "Take not found."})
        if body.values.get("asset_id") and conn.execute("SELECT 1 FROM media_assets WHERE id=?", (body.values["asset_id"],)).fetchone() is None:
            raise HTTPException(404, detail={"code": "asset_not_found", "message": "The selected media asset does not exist."})
        try:
            conn.execute("UPDATE recording_takes SET " + ", ".join(f"{key}=?" for key in body.values) + " WHERE id=?",
                         [*body.values.values(), take_id])
        except sqlite3.IntegrityError as exc:
            raise HTTPException(409, detail={"code": "invalid_relation", "message": "The selected asset does not exist."}) from exc
        return _row(conn.execute("SELECT * FROM recording_takes WHERE id=?", (take_id,)).fetchone())


@router.delete("/{session_id}/takes/{take_id}")
def delete_take(session_id: int, take_id: int):
    with connection() as conn:
        _init(conn)
        cursor = conn.execute("DELETE FROM recording_takes WHERE id=? AND session_id=?", (take_id, session_id))
        if not cursor.rowcount:
            raise HTTPException(404, detail={"code": "take_not_found", "message": "Take not found."})
        return {"deleted": True}
