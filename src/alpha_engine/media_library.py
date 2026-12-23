"""Local-first media asset library with bounded uploads and safe file handling."""
from __future__ import annotations

import hashlib
import os
import re
import sqlite3
import uuid
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import FileResponse

router = APIRouter(prefix="/v1/assets", tags=["assets"])
MAX_UPLOAD_BYTES = 100 * 1024 * 1024
ALLOWED_EXTENSIONS = {".wav", ".mp3", ".m4a", ".aac", ".flac", ".ogg", ".opus", ".mp4", ".webm"}
CHUNK_SIZE = 1024 * 1024


def _paths() -> tuple[Path, Path]:
    db = Path(os.getenv("ALPHA_DATABASE_PATH", "data/alpha.db")).expanduser()
    root = Path(os.getenv("ALPHA_MEDIA_ROOT", "media/assets")).expanduser()
    return db, root


def _connect() -> sqlite3.Connection:
    db, _ = _paths()
    db.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db), timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("""
      CREATE TABLE IF NOT EXISTS media_assets (
        id TEXT PRIMARY KEY, filename TEXT NOT NULL, stored_name TEXT NOT NULL UNIQUE,
        content_type TEXT, size_bytes INTEGER NOT NULL, sha256 TEXT NOT NULL,
        created_at TEXT NOT NULL
      )
    """)
    conn.commit()
    return conn


def _safe_filename(filename: str | None) -> str:
    name = Path((filename or "audio").replace("\\", "/")).name
    name = re.sub(r"[^A-Za-z0-9._ -]", "_", name).strip(" .")
    return (name or "audio")[:180]


@router.get("")
def list_assets(limit: int = 100, offset: int = 0) -> list[dict]:
    if not 1 <= limit <= 500 or offset < 0:
        raise HTTPException(422, detail="Invalid pagination.")
    with closing(_connect()) as conn:
        rows = conn.execute(
            "SELECT id, filename, content_type, size_bytes, sha256, created_at FROM media_assets ORDER BY created_at DESC LIMIT ? OFFSET ?",
            (limit, offset),
        ).fetchall()
    return [dict(row) for row in rows]


@router.post("", status_code=201)
async def upload_asset(file: UploadFile = File(...)) -> dict:
    filename = _safe_filename(file.filename)
    suffix = Path(filename).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(415, detail={"code": "unsupported_media_type", "message": "Upload an audio or video file in a supported format."})
    _, root = _paths()
    root.mkdir(parents=True, exist_ok=True)
    asset_id = uuid.uuid4().hex
    stored_name = f"{asset_id}{suffix}"
    target = root / stored_name
    temporary = root / f".{asset_id}.upload"
    digest = hashlib.sha256()
    size = 0
    try:
        with temporary.open("xb") as stream:
            while chunk := await file.read(CHUNK_SIZE):
                size += len(chunk)
                if size > MAX_UPLOAD_BYTES:
                    raise HTTPException(413, detail={"code": "asset_too_large", "message": "Maximum upload size is 100 MB."})
                digest.update(chunk)
                stream.write(chunk)
        if size == 0:
            raise HTTPException(400, detail={"code": "empty_asset", "message": "The uploaded file is empty."})
        os.replace(temporary, target)
        created_at = datetime.now(timezone.utc).isoformat()
        with closing(_connect()) as conn:
            conn.execute(
                "INSERT INTO media_assets(id, filename, stored_name, content_type, size_bytes, sha256, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (asset_id, filename, stored_name, file.content_type, size, digest.hexdigest(), created_at),
            )
            conn.commit()
        return {"id": asset_id, "filename": filename, "content_type": file.content_type, "size_bytes": size, "sha256": digest.hexdigest(), "created_at": created_at}
    except Exception:
        temporary.unlink(missing_ok=True)
        target.unlink(missing_ok=True)
        raise
    finally:
        await file.close()


@router.get("/{asset_id}/verify")
def verify_asset(asset_id: str) -> dict:
    """Verify the stored bytes against the checksum recorded at upload time."""
    with closing(_connect()) as conn:
        row = conn.execute(
            "SELECT stored_name, size_bytes, sha256 FROM media_assets WHERE id=?", (asset_id,)
        ).fetchone()
    if row is None:
        raise HTTPException(404, detail={"code": "asset_not_found", "message": "Asset not found."})
    _, root = _paths()
    path = root / row["stored_name"]
    if not path.is_file():
        return {"id": asset_id, "verified": False, "reason": "file_missing"}
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as stream:
        while chunk := stream.read(CHUNK_SIZE):
            size += len(chunk)
            digest.update(chunk)
    verified = size == row["size_bytes"] and digest.hexdigest() == row["sha256"]
    return {"id": asset_id, "verified": verified, "reason": None if verified else "checksum_mismatch"}


@router.get("/{asset_id}/download")
def download_asset(asset_id: str):
    with closing(_connect()) as conn:
        row = conn.execute("SELECT filename, stored_name, content_type FROM media_assets WHERE id=?", (asset_id,)).fetchone()
    if row is None:
        raise HTTPException(404, detail={"code": "asset_not_found", "message": "Asset not found."})
    _, root = _paths()
    path = root / row["stored_name"]
    if not path.is_file():
        raise HTTPException(410, detail={"code": "asset_file_missing", "message": "The stored asset file is missing."})
    return FileResponse(path, media_type=row["content_type"] or "application/octet-stream", filename=row["filename"])


@router.delete("/{asset_id}")
def delete_asset(asset_id: str) -> dict:
    """Delete metadata transactionally and retain a recoverable file until commit."""
    with closing(_connect()) as conn:
        row = conn.execute("SELECT stored_name FROM media_assets WHERE id=?", (asset_id,)).fetchone()
        if row is None:
            raise HTTPException(404, detail={"code": "asset_not_found", "message": "Asset not found."})
        _, root = _paths()
        source = root / row["stored_name"]
        quarantine = root / f".{row['stored_name']}.{uuid.uuid4().hex}.deleting"
        moved = False
        try:
            if source.exists():
                os.replace(source, quarantine)
                moved = True
            conn.execute("DELETE FROM media_assets WHERE id=?", (asset_id,))
            conn.commit()
        except Exception:
            conn.rollback()
            if moved and quarantine.exists():
                os.replace(quarantine, source)
            raise
        if moved:
            try:
                quarantine.unlink(missing_ok=True)
            except OSError:
                # The database deletion is committed; a leftover quarantine file
                # is safe and can be cleaned by a later maintenance task.
                pass
    return {"deleted": True}
