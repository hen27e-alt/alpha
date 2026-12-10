"""Deterministic FFmpeg-based voice-over finishing chain."""
from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

class AudioProcessingUnavailable(RuntimeError):
    """Required local audio processing binary is unavailable."""

class AudioProcessingFailed(RuntimeError):
    """The local audio processing command failed."""

VOICEOVER_FILTER = (
    "highpass=f=75,"
    "lowpass=f=16000,"
    "acompressor=threshold=-18dB:ratio=2.5:attack=15:release=120:makeup=2,"
    "loudnorm=I=-16:TP=-1.5:LRA=11"
)

def ffmpeg_available() -> bool:
    return shutil.which("ffmpeg") is not None

def master_voiceover_audio(content: bytes, *, timeout_seconds: int = 180) -> bytes:
    """Create a non-destructive 48 kHz mono PCM voice-over master."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise AudioProcessingUnavailable("FFmpeg was not found on PATH.")
    if not content:
        raise AudioProcessingFailed("The source audio is empty.")

    with tempfile.TemporaryDirectory(prefix="alpha-voiceover-") as temp_dir:
        source = Path(temp_dir) / "source-audio"
        target = Path(temp_dir) / "voiceover-master.wav"
        source.write_bytes(content)
        command = [
            ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
            "-i", str(source),
            "-vn", "-af", VOICEOVER_FILTER,
            "-ar", "48000", "-ac", "1",
            "-c:a", "pcm_s24le",
            str(target),
        ]
        try:
            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=timeout_seconds,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise AudioProcessingFailed("Voice-over mastering exceeded its time limit.") from exc
        if result.returncode != 0 or not target.exists():
            detail = (result.stderr or "FFmpeg did not produce an output file.")[-1200:]
            raise AudioProcessingFailed(detail)
        mastered = target.read_bytes()
        if not mastered:
            raise AudioProcessingFailed("FFmpeg produced an empty master.")
        return mastered
