"""Local-first operational registry for departments, people, studios, equipment and bookings."""
from __future__ import annotations

import os
import sqlite3
from datetime import datetime, timezone
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

router = APIRouter(prefix="/v1/operations", tags=["operations"])

TABLES = {
    "departments": ("departments", ("name", "description", "manager", "status")),
    "staff": ("staff", ("full_name", "email", "role", "department_id", "phone", "status")),
    "studios": ("studios", ("name", "kind", "location", "capacity", "status")),
    "equipment": ("equipment", ("name", "category", "studio_id", "asset_tag", "status", "notes")),
    "bookings": ("bookings", ("title", "studio_id", "starts_at", "ends_at", "owner", "status", "notes")),
    "projects": ("projects", ("name", "client", "description", "status", "due_at")),
    "tasks": ("tasks", ("project_id", "title", "assignee_id", "status", "priority", "due_at", "notes")),
}


class DepartmentIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    manager: str | None = Field(default=None, max_length=120)
    status: str = Field(default="active", max_length=30)


class StaffIn(BaseModel):
    full_name: str = Field(min_length=1, max_length=160)
    email: str | None = Field(default=None, max_length=254)
    role: str = Field(min_length=1, max_length=120)
    department_id: int | None = Field(default=None, ge=1)
    phone: str | None = Field(default=None, max_length=40)
    status: str = Field(default="active", max_length=30)


class StudioIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    kind: str = Field(default="recording", max_length=60)
    location: str | None = Field(default=None, max_length=200)
    capacity: int = Field(default=1, ge=1, le=100)
    status: str = Field(default="active", max_length=30)


class EquipmentIn(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    category: str = Field(min_length=1, max_length=80)
    studio_id: int | None = Field(default=None, ge=1)
    asset_tag: str | None = Field(default=None, max_length=80)
    status: str = Field(default="available", max_length=30)
    notes: str | None = Field(default=None, max_length=1000)


class BookingIn(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    studio_id: int = Field(ge=1)
    starts_at: str = Field(min_length=10, max_length=40)
    ends_at: str = Field(min_length=10, max_length=40)
    owner: str | None = Field(default=None, max_length=160)
    status: str = Field(default="confirmed", max_length=30)
    notes: str | None = Field(default=None, max_length=1000)


class ProjectIn(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    client: str | None = Field(default=None, max_length=160)
    description: str | None = Field(default=None, max_length=2000)
    status: str = Field(default="planning", max_length=30)
    due_at: str | None = Field(default=None, max_length=40)


class TaskIn(BaseModel):
    project_id: int = Field(ge=1)
    title: str = Field(min_length=1, max_length=200)
    assignee_id: int | None = Field(default=None, ge=1)
    status: str = Field(default="todo", max_length=30)
    priority: str = Field(default="normal", max_length=20)
    due_at: str | None = Field(default=None, max_length=40)
    notes: str | None = Field(default=None, max_length=1000)


class PatchBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    values: dict[str, Any]


@contextmanager
def connection() -> Iterator[sqlite3.Connection]:
    db_path = Path(os.getenv("ALPHA_DATABASE_PATH", "data/alpha.db")).expanduser()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    try:
        _initialize(conn)
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _initialize(conn: sqlite3.Connection) -> None:
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS departments (
      id INTEGER PRIMARY KEY, name TEXT NOT NULL, description TEXT, manager TEXT,
      status TEXT NOT NULL DEFAULT 'active', created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS staff (
      id INTEGER PRIMARY KEY, full_name TEXT NOT NULL, email TEXT, role TEXT NOT NULL,
      department_id INTEGER REFERENCES departments(id) ON DELETE SET NULL, phone TEXT,
      status TEXT NOT NULL DEFAULT 'active', created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS studios (
      id INTEGER PRIMARY KEY, name TEXT NOT NULL, kind TEXT NOT NULL DEFAULT 'recording',
      location TEXT, capacity INTEGER NOT NULL DEFAULT 1, status TEXT NOT NULL DEFAULT 'active',
      created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS equipment (
      id INTEGER PRIMARY KEY, name TEXT NOT NULL, category TEXT NOT NULL,
      studio_id INTEGER REFERENCES studios(id) ON DELETE SET NULL, asset_tag TEXT UNIQUE,
      status TEXT NOT NULL DEFAULT 'available', notes TEXT,
      created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS bookings (
      id INTEGER PRIMARY KEY, title TEXT NOT NULL,
      studio_id INTEGER NOT NULL REFERENCES studios(id) ON DELETE RESTRICT,
      starts_at TEXT NOT NULL, ends_at TEXT NOT NULL, owner TEXT,
      status TEXT NOT NULL DEFAULT 'confirmed', notes TEXT,
      created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
      CHECK (ends_at > starts_at)
    );
    CREATE INDEX IF NOT EXISTS idx_bookings_studio_time ON bookings(studio_id, starts_at, ends_at);
    CREATE TABLE IF NOT EXISTS projects (
      id INTEGER PRIMARY KEY, name TEXT NOT NULL, client TEXT, description TEXT,
      status TEXT NOT NULL DEFAULT 'planning', due_at TEXT,
      created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS tasks (
      id INTEGER PRIMARY KEY,
      project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
      title TEXT NOT NULL,
      assignee_id INTEGER REFERENCES staff(id) ON DELETE SET NULL,
      status TEXT NOT NULL DEFAULT 'todo', priority TEXT NOT NULL DEFAULT 'normal',
      due_at TEXT, notes TEXT,
      created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );
    CREATE INDEX IF NOT EXISTS idx_tasks_project_status ON tasks(project_id, status);
    """)
    conn.commit()


def _serialize(row: sqlite3.Row) -> dict[str, Any]:
    return dict(row)


def _normalize_timestamp(value: str) -> str:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise HTTPException(422, detail={"code": "invalid_timestamp", "message": "Use an ISO 8601 date-time."}) from exc
    if parsed.tzinfo is None:
        raise HTTPException(422, detail={"code": "timezone_required", "message": "Booking timestamps must include a timezone."})
    return parsed.astimezone(timezone.utc).isoformat()


def _create(resource: str, payload: BaseModel) -> dict[str, Any]:
    table, allowed = TABLES[resource]
    values = payload.model_dump()
    columns = [key for key in allowed if key in values]
    placeholders = ", ".join("?" for _ in columns)
    names = ", ".join(columns)
    with connection() as conn:
        try:
            if resource == "bookings":
                conn.execute("BEGIN IMMEDIATE")
                values["starts_at"] = _normalize_timestamp(values["starts_at"])
                values["ends_at"] = _normalize_timestamp(values["ends_at"])
                if values["ends_at"] <= values["starts_at"]:
                    raise HTTPException(422, detail={"code": "invalid_booking_range", "message": "End time must be later than start time."})
                conflict = conn.execute(
                    "SELECT id FROM bookings WHERE studio_id=? AND status!='cancelled' AND starts_at < ? AND ends_at > ?",
                    (values["studio_id"], values["ends_at"], values["starts_at"]),
                ).fetchone()
                if conflict:
                    raise HTTPException(409, detail={"code": "studio_conflict", "message": "The studio already has a booking in this time range."})
            cursor = conn.execute(f"INSERT INTO {table} ({names}) VALUES ({placeholders})", [values[k] for k in columns])
        except sqlite3.IntegrityError as exc:
            raise HTTPException(409, detail={"code": "integrity_conflict", "message": "A related record or unique asset tag conflicts with this request."}) from exc
        row = conn.execute(f"SELECT * FROM {table} WHERE id=?", (cursor.lastrowid,)).fetchone()
        return _serialize(row)


def _list(resource: str, limit: int, offset: int) -> list[dict[str, Any]]:
    table, _ = TABLES[resource]
    with connection() as conn:
        rows = conn.execute(f"SELECT * FROM {table} ORDER BY id DESC LIMIT ? OFFSET ?", (limit, offset)).fetchall()
        return [_serialize(row) for row in rows]


def _patch(resource: str, item_id: int, body: PatchBody) -> dict[str, Any]:
    table, allowed = TABLES[resource]
    values = body.values
    if not values or any(key not in allowed for key in values):
        raise HTTPException(422, detail={"code": "invalid_fields", "message": "Provide at least one allowed field."})
    with connection() as conn:
        if resource == "bookings":
            conn.execute("BEGIN IMMEDIATE")
        existing = conn.execute(f"SELECT * FROM {table} WHERE id=?", (item_id,)).fetchone()
        if existing is None:
            raise HTTPException(404, detail={"code": "not_found", "message": "Record not found."})
        merged = dict(existing)
        merged.update(values)
        if resource == "bookings":
            merged["starts_at"] = _normalize_timestamp(merged["starts_at"])
            merged["ends_at"] = _normalize_timestamp(merged["ends_at"])
            for key in ("starts_at", "ends_at"):
                if key in values:
                    values[key] = merged[key]
            if merged["ends_at"] <= merged["starts_at"]:
                raise HTTPException(422, detail={"code": "invalid_booking_range", "message": "End time must be later than start time."})
            conflict = conn.execute(
                "SELECT id FROM bookings WHERE studio_id=? AND id!=? AND status!='cancelled' AND starts_at < ? AND ends_at > ?",
                (merged["studio_id"], item_id, merged["ends_at"], merged["starts_at"]),
            ).fetchone()
            if conflict:
                raise HTTPException(409, detail={"code": "studio_conflict", "message": "The studio already has a booking in this time range."})
        assignments = ", ".join(f"{key}=?" for key in values)
        try:
            conn.execute(f"UPDATE {table} SET {assignments} WHERE id=?", [*values.values(), item_id])
        except sqlite3.IntegrityError as exc:
            raise HTTPException(409, detail={"code": "integrity_conflict", "message": "A related record or unique value conflicts with this update."}) from exc
        return _serialize(conn.execute(f"SELECT * FROM {table} WHERE id=?", (item_id,)).fetchone())


def _delete(resource: str, item_id: int) -> dict[str, bool]:
    table, _ = TABLES[resource]
    with connection() as conn:
        cursor = conn.execute(f"DELETE FROM {table} WHERE id=?", (item_id,))
        if cursor.rowcount == 0:
            raise HTTPException(404, detail={"code": "not_found", "message": "Record not found."})
        return {"deleted": True}


def _register(resource: str, model: type[BaseModel]) -> None:
    def list_endpoint(limit: int = Query(100, ge=1, le=500), offset: int = Query(0, ge=0)):
        return _list(resource, limit, offset)

    def create_endpoint(payload):
        return _create(resource, payload)

    def patch_endpoint(item_id: int, body: PatchBody):
        return _patch(resource, item_id, body)

    def delete_endpoint(item_id: int):
        return _delete(resource, item_id)

    create_endpoint.__annotations__["payload"] = model
    router.add_api_route(f"/{resource}", list_endpoint, methods=["GET"], name=f"list_{resource}")
    router.add_api_route(f"/{resource}", create_endpoint, methods=["POST"], response_model=None, name=f"create_{resource}", status_code=201)
    router.add_api_route(f"/{resource}/{{item_id}}", patch_endpoint, methods=["PATCH"], name=f"patch_{resource}")
    router.add_api_route(f"/{resource}/{{item_id}}", delete_endpoint, methods=["DELETE"], name=f"delete_{resource}")


# Explicit resource schemas keep request validation and OpenAPI predictable.
for _resource, _model in (
    ("departments", DepartmentIn), ("staff", StaffIn), ("studios", StudioIn),
    ("equipment", EquipmentIn), ("bookings", BookingIn),
    ("projects", ProjectIn), ("tasks", TaskIn),
):
    _register(_resource, _model)
