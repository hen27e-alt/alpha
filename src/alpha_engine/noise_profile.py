"""R-5: Noise Profile Learning — learn from silence, apply to recordings."""
from __future__ import annotations
import logging, shutil, tempfile, uuid
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from alpha_engine.operations import connection

logger = logging.getLogger("alpha.noise_profile")


class FFmpegUnavailable(RuntimeError):
    pass


def _require_ffmpeg():
    if not shutil.which("ffmpeg"):
        raise FFmpegUnavailable("FFmpeg not found. Install FFmpeg and add it to PATH.")


def _run(cmd):
    import subprocess
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(f"FFmpeg error: {r.stderr.decode()[:400]}")


def _init_schema(conn):
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS noise_profiles (
            id TEXT PRIMARY KEY, name TEXT NOT NULL,
            description TEXT, strength REAL DEFAULT 0.95,
            created_at TEXT NOT NULL
        );
    """)
    conn.commit()


@dataclass
class NoiseProfile:
    id: str
    name: str
    description: str
    strength: float
    created_at: str

    def to_dict(self):
        return asdict(self)


def learn_profile(noise_audio: bytes, name: str, strength: float = 0.95, description: str = "") -> NoiseProfile:
    with connection() as conn:
        _init_schema(conn)
        pid = str(uuid.uuid4())
        now = datetime.now(timezone.utc).isoformat()
        conn.execute("INSERT INTO noise_profiles VALUES (?,?,?,?,?)", (pid, name, description, strength, now))
        conn.commit()
        return get_profile(pid)


def get_profile(profile_id) -> NoiseProfile:
    with connection() as conn:
        _init_schema(conn)
        row = conn.execute("SELECT * FROM noise_profiles WHERE id=?", (profile_id,)).fetchone()
        if not row:
            raise ValueError(f"Noise profile not found: {profile_id}")
        return NoiseProfile(*row)


def list_profiles() -> list[NoiseProfile]:
    with connection() as conn:
        _init_schema(conn)
        return [NoiseProfile(*r) for r in conn.execute(
            "SELECT * FROM noise_profiles ORDER BY name").fetchall()]


def delete_profile(profile_id):
    with connection() as conn:
        _init_schema(conn)
        conn.execute("DELETE FROM noise_profiles WHERE id=?", (profile_id,))
        conn.commit()


def apply_denoise(audio: bytes, strength: float = 0.95) -> bytes:
    _require_ffmpeg()
    with tempfile.TemporaryDirectory(prefix="alpha-noise-") as folder:
        fp = Path(folder)
        in_path = fp / "in.wav"
        out_path = fp / "out.wav"
        in_path.write_bytes(audio)
        s = max(0.0001, min(1.0, strength))
        af = f"anlmdn=s={s}:p=0.002:r=0.002:o=o"
        _run(["ffmpeg", "-y", "-i", str(in_path), "-af", af, str(out_path)])
        return out_path.read_bytes()


def apply_highpass_gate(audio: bytes, freq_hz: int = 80) -> bytes:
    _require_ffmpeg()
    with tempfile.TemporaryDirectory(prefix="alpha-hp-") as folder:
        fp = Path(folder)
        in_path = fp / "in.wav"
        out_path = fp / "out.wav"
        in_path.write_bytes(audio)
        _run(["ffmpeg", "-y", "-i", str(in_path), "-af", f"highpass=f={freq_hz}", str(out_path)])
        return out_path.read_bytes()
