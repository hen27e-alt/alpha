"""Local-first media asset library — upload, tag, search, batch, export."""
from __future__ import annotations

import hashlib
import io
import json
import os
import re
import sqlite3
import uuid
import zipfile
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, StreamingResponse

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
        id TEXT PRIMARY KEY,
        filename TEXT NOT NULL,
        stored_name TEXT NOT NULL UNIQUE,
        content_type TEXT,
        size_bytes INTEGER NOT NULL,
        sha256 TEXT NOT NULL,
        created_at TEXT NOT NULL,
        tags TEXT DEFAULT '[]',
        duration_sec REAL,
        transcription TEXT,
        notes TEXT
      )
    """)
    for col, default in [("tags","'[]'"),("duration_sec","NULL"),("transcription","NULL"),("notes","NULL")]:
        try:
            conn.execute(f"ALTER TABLE media_assets ADD COLUMN {col} TEXT DEFAULT {default}")
        except sqlite3.OperationalError:
            pass
    conn.commit()
    return conn


def _safe_filename(filename: str | None) -> str:
    name = Path((filename or "audio").replace("\\", "/")).name
    name = re.sub(r"[^A-Za-z0-9._ -]", "_", name).strip(" .")
    return (name or "audio")[:180]


def _row_to_dict(row) -> dict:
    d = dict(row)
    try:
        d["tags"] = json.loads(d.get("tags") or "[]")
    except Exception:
        d["tags"] = []
    return d


@router.get("")
def list_assets(
    limit: int = 100,
    offset: int = 0,
    q: Optional[str] = Query(None),
    tag: Optional[str] = Query(None),
) -> list[dict]:
    if not 1 <= limit <= 500 or offset < 0:
        raise HTTPException(422, detail="Invalid pagination.")
    with closing(_connect()) as conn:
        base = "SELECT id,filename,content_type,size_bytes,sha256,created_at,tags,duration_sec,notes FROM media_assets"
        conditions, params = [], []
        if q:
            conditions.append("(filename LIKE ? OR notes LIKE ? OR transcription LIKE ?)")
            like = f"%{q}%"
            params.extend([like, like, like])
        if tag:
            conditions.append("tags LIKE ?")
            params.append(f'%"{tag}"%')
        where = (" WHERE " + " AND ".join(conditions)) if conditions else ""
        rows = conn.execute(f"{base}{where} ORDER BY created_at DESC LIMIT ? OFFSET ?", params + [limit, offset]).fetchall()
    return [_row_to_dict(r) for r in rows]


@router.post("", status_code=201)
async def upload_asset(file: UploadFile = File(...), tags: str = Form("[]"), notes: str = Form("")) -> dict:
    filename = _safe_filename(file.filename)
    suffix = Path(filename).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(415, detail={"code": "unsupported_media_type", "message": "Upload an audio or video file."})
    try:
        tag_list = json.loads(tags)
        if not isinstance(tag_list, list):
            tag_list = []
    except Exception:
        tag_list = []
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
                    raise HTTPException(413, detail="Max 100 MB.")
                digest.update(chunk)
                stream.write(chunk)
        if size == 0:
            raise HTTPException(400, detail={"code": "empty_asset", "message": "File is empty."})
        os.replace(temporary, target)
        created_at = datetime.now(timezone.utc).isoformat()
        with closing(_connect()) as conn:
            conn.execute(
                "INSERT INTO media_assets(id,filename,stored_name,content_type,size_bytes,sha256,created_at,tags,notes) VALUES (?,?,?,?,?,?,?,?,?)",
                (asset_id, filename, stored_name, file.content_type, size, digest.hexdigest(), created_at, json.dumps(tag_list), notes),
            )
            conn.commit()
        return {"id": asset_id, "filename": filename, "content_type": file.content_type,
                "size_bytes": size, "sha256": digest.hexdigest(), "created_at": created_at,
                "tags": tag_list, "notes": notes}
    except Exception:
        temporary.unlink(missing_ok=True)
        target.unlink(missing_ok=True)
        raise
    finally:
        await file.close()


@router.post("/batch", status_code=201)
async def batch_upload(files: List[UploadFile] = File(...)) -> dict:
    results, errors = [], []
    for f in files:
        try:
            filename = _safe_filename(f.filename)
            suffix = Path(filename).suffix.lower()
            if suffix not in ALLOWED_EXTENSIONS:
                errors.append({"filename": f.filename, "error": "unsupported format"})
                continue
            _, root = _paths()
            root.mkdir(parents=True, exist_ok=True)
            asset_id = uuid.uuid4().hex
            stored_name = f"{asset_id}{suffix}"
            target = root / stored_name
            tmp = root / f".{asset_id}.upload"
            digest = hashlib.sha256()
            size = 0
            with tmp.open("xb") as stream:
                while chunk := await f.read(CHUNK_SIZE):
                    size += len(chunk)
                    if size > MAX_UPLOAD_BYTES:
                        raise ValueError("too large")
                    digest.update(chunk)
                    stream.write(chunk)
            if size == 0:
                tmp.unlink(missing_ok=True)
                errors.append({"filename": f.filename, "error": "empty file"})
                continue
            os.replace(tmp, target)
            created_at = datetime.now(timezone.utc).isoformat()
            with closing(_connect()) as conn:
                conn.execute(
                    "INSERT INTO media_assets(id,filename,stored_name,content_type,size_bytes,sha256,created_at,tags) VALUES (?,?,?,?,?,?,?,'[]')",
                    (asset_id, filename, stored_name, f.content_type, size, digest.hexdigest(), created_at),
                )
                conn.commit()
            results.append({"id": asset_id, "filename": filename, "size_bytes": size})
        except Exception as e:
            errors.append({"filename": getattr(f, "filename", "?"), "error": str(e)})
        finally:
            await f.close()
    return {"uploaded": results, "errors": errors, "total": len(results), "failed": len(errors)}


@router.put("/{asset_id}/tags")
def set_tags(asset_id: str, body: dict) -> dict:
    tags = body.get("tags", [])
    if not isinstance(tags, list):
        raise HTTPException(422, detail="tags must be a list")
    tags = [str(t)[:50] for t in tags[:20]]
    with closing(_connect()) as conn:
        if not conn.execute("SELECT id FROM media_assets WHERE id=?", (asset_id,)).fetchone():
            raise HTTPException(404, detail="Asset not found")
        conn.execute("UPDATE media_assets SET tags=? WHERE id=?", (json.dumps(tags), asset_id))
        conn.commit()
    return {"id": asset_id, "tags": tags}


@router.get("/tags/all")
def all_tags() -> dict:
    with closing(_connect()) as conn:
        rows = conn.execute("SELECT tags FROM media_assets WHERE tags IS NOT NULL AND tags != '[]'").fetchall()
    counts: dict[str, int] = {}
    for row in rows:
        try:
            for tag in json.loads(row["tags"]):
                counts[tag] = counts.get(tag, 0) + 1
        except Exception:
            pass
    return {"tags": [{"tag": k, "count": v} for k, v in sorted(counts.items(), key=lambda x: -x[1])]}


@router.put("/{asset_id}/notes")
def set_notes(asset_id: str, body: dict) -> dict:
    notes = str(body.get("notes", ""))[:2000]
    with closing(_connect()) as conn:
        if not conn.execute("SELECT id FROM media_assets WHERE id=?", (asset_id,)).fetchone():
            raise HTTPException(404, detail="Asset not found")
        conn.execute("UPDATE media_assets SET notes=? WHERE id=?", (notes, asset_id))
        conn.commit()
    return {"id": asset_id, "notes": notes}


@router.get("/{asset_id}/verify")
def verify_asset(asset_id: str) -> dict:
    with closing(_connect()) as conn:
        row = conn.execute("SELECT stored_name,size_bytes,sha256 FROM media_assets WHERE id=?", (asset_id,)).fetchone()
    if row is None:
        raise HTTPException(404, detail="Asset not found")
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
        row = conn.execute("SELECT filename,stored_name,content_type FROM media_assets WHERE id=?", (asset_id,)).fetchone()
    if row is None:
        raise HTTPException(404, detail="Asset not found")
    _, root = _paths()
    path = root / row["stored_name"]
    if not path.is_file():
        raise HTTPException(410, detail="File missing")
    return FileResponse(path, media_type=row["content_type"] or "application/octet-stream", filename=row["filename"])


@router.post("/export/zip")
def export_zip(body: dict) -> StreamingResponse:
    asset_ids: list[str] = body.get("asset_ids", [])
    include_transcription: bool = body.get("include_transcription", True)
    with closing(_connect()) as conn:
        if asset_ids:
            placeholders = ",".join("?" * len(asset_ids))
            rows = conn.execute(f"SELECT * FROM media_assets WHERE id IN ({placeholders})", asset_ids).fetchall()
        else:
            rows = conn.execute("SELECT * FROM media_assets ORDER BY created_at DESC LIMIT 100").fetchall()
    if not rows:
        raise HTTPException(404, detail="No assets found")
    _, root = _paths()

    def _generate():
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            manifest = []
            for row in rows:
                d = _row_to_dict(row)
                path = root / row["stored_name"]
                if path.is_file():
                    zf.write(path, f"media/{row['filename']}")
                    entry = {k: d[k] for k in ("id","filename","content_type","size_bytes","sha256","created_at","tags","notes") if k in d}
                    if include_transcription and d.get("transcription"):
                        entry["transcription"] = d["transcription"]
                        zf.writestr(f"transcriptions/{row['id']}.txt", d["transcription"])
                    manifest.append(entry)
            zf.writestr("manifest.json", json.dumps({"exported_at": datetime.now(timezone.utc).isoformat(), "assets": manifest}, ensure_ascii=False, indent=2))
        buf.seek(0)
        yield buf.read()

    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    return StreamingResponse(_generate(), media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="alpha_export_{ts}.zip"'})


@router.delete("/{asset_id}")
def delete_asset(asset_id: str) -> dict:
    with closing(_connect()) as conn:
        row = conn.execute("SELECT stored_name FROM media_assets WHERE id=?", (asset_id,)).fetchone()
        if row is None:
            raise HTTPException(404, detail="Asset not found")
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
            quarantine.unlink(missing_ok=True)
    return {"deleted": True}
