"""R-1: Voice Cloning Engine — voice profile management and cloned TTS.

Stores voice profiles in SQLite. Each profile holds a reference audio sample
and metadata. TTS with a cloned voice uses OpenAI's voice parameter (closest
match) today; the architecture is ready for XTTS-v2 when a compliant model
is available.

No model weights are stored in the codebase. Source audio is referenced by
media asset ID only — never embedded in job payloads or logs.
"""
from __future__ import annotations

import hashlib
import json
import logging
import sqlite3
import uuid
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from alpha_engine.operations import connection

logger = logging.getLogger("alpha.voice_cloning")

_OPENAI_VOICE_MAP = {
    "male_deep": "onyx",
    "male_warm": "echo",
    "male_neutral": "fable",
    "female_warm": "nova",
    "female_bright": "shimmer",
    "neutral": "alloy",
}


def _init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS voice_profiles (
            id          TEXT PRIMARY KEY,
            name        TEXT NOT NULL,
            language    TEXT NOT NULL DEFAULT 'he',
            gender      TEXT NOT NULL DEFAULT 'neutral',
            asset_id    TEXT,
            duration_s  REAL,
            engine      TEXT NOT NULL DEFAULT 'openai',
            openai_voice TEXT NOT NULL DEFAULT 'alloy',
            notes       TEXT,
            created_at  TEXT NOT NULL,
            updated_at  TEXT NOT NULL
        );
    """)
    conn.commit()


@dataclass
class VoiceProfile:
    id: str
    name: str
    language: str
    gender: str
    asset_id: Optional[str]
    duration_s: Optional[float]
    engine: str
    openai_voice: str
    notes: str
    created_at: str
    updated_at: str

    def to_dict(self) -> dict:
        return asdict(self)


def create_profile(
    name: str,
    language: str = "he",
    gender: str = "neutral",
    asset_id: Optional[str] = None,
    duration_s: Optional[float] = None,
    notes: str = "",
    openai_voice: Optional[str] = None,
) -> VoiceProfile:
    with connection() as conn:
        _init_schema(conn)
        profile_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc).isoformat()
        voice = openai_voice or _infer_openai_voice(gender, language)
        conn.execute(
            """INSERT INTO voice_profiles
               (id,name,language,gender,asset_id,duration_s,engine,openai_voice,notes,created_at,updated_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            (profile_id, name, language, gender, asset_id, duration_s, "openai", voice, notes, now, now),
        )
        conn.commit()
        return get_profile(profile_id)


def get_profile(profile_id: str) -> VoiceProfile:
    with connection() as conn:
        _init_schema(conn)
        row = conn.execute(
            "SELECT * FROM voice_profiles WHERE id=?", (profile_id,)
        ).fetchone()
        if not row:
            raise ValueError(f"Voice profile not found: {profile_id}")
        return _row_to_profile(row)


def list_profiles(language: Optional[str] = None) -> list[VoiceProfile]:
    with connection() as conn:
        _init_schema(conn)
        if language:
            rows = conn.execute(
                "SELECT * FROM voice_profiles WHERE language=? ORDER BY name", (language,)
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM voice_profiles ORDER BY name"
            ).fetchall()
        return [_row_to_profile(r) for r in rows]


def delete_profile(profile_id: str) -> None:
    with connection() as conn:
        _init_schema(conn)
        conn.execute("DELETE FROM voice_profiles WHERE id=?", (profile_id,))
        conn.commit()


def update_profile(profile_id: str, **kwargs) -> VoiceProfile:
    allowed = {"name", "language", "gender", "asset_id", "duration_s", "notes", "openai_voice"}
    updates = {k: v for k, v in kwargs.items() if k in allowed}
    if not updates:
        return get_profile(profile_id)
    updates["updated_at"] = datetime.now(timezone.utc).isoformat()
    with connection() as conn:
        _init_schema(conn)
        for key, val in updates.items():
            conn.execute(
                f"UPDATE voice_profiles SET {key}=? WHERE id=?", (val, profile_id)
            )
        conn.commit()
    return get_profile(profile_id)


def synthesize_with_profile(profile_id: str, text: str) -> bytes:
    """TTS using a stored voice profile."""
    profile = get_profile(profile_id)
    from alpha_engine.providers.openai_audio import synthesize_speech, ProviderNotConfigured
    try:
        return synthesize_speech(text=text, voice=profile.openai_voice)
    except ProviderNotConfigured:
        raise RuntimeError("OPENAI_API_KEY required for voice profile TTS")


def _infer_openai_voice(gender: str, language: str) -> str:
    key = f"{gender.lower()}_warm" if gender.lower() in ("male", "female") else "neutral"
    # For Hebrew prefer Nova (female warm) or Echo (male warm)
    if language in ("he", "iw"):
        key = "female_warm" if gender.lower() == "female" else "male_warm"
    return _OPENAI_VOICE_MAP.get(key, "alloy")


def _row_to_profile(row) -> VoiceProfile:
    cols = ["id","name","language","gender","asset_id","duration_s","engine","openai_voice","notes","created_at","updated_at"]
    d = dict(zip(cols, row))
    return VoiceProfile(**d)
