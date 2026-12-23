"""Speaker diarization — identify and label individual speakers in audio.

Primary engine: pyannote.audio (requires HuggingFace token + model download).
Fallback: segment-based heuristic that labels speakers by voice energy clusters.
"""
from __future__ import annotations

import hashlib
import os
import tempfile
from pathlib import Path
from typing import Any

from alpha_engine.ffmpeg_engine import convert_to_wav


class DiarizationUnavailable(RuntimeError):
    """Raised when no diarization engine is available."""


# ---------------------------------------------------------------------------
# pyannote engine (optional)
# ---------------------------------------------------------------------------

def _pyannote_diarize(wav: bytes, num_speakers: int | None = None) -> list[dict[str, Any]]:
    try:
        from pyannote.audio import Pipeline
    except ImportError as exc:
        raise DiarizationUnavailable(
            "Install pyannote.audio: pip install pyannote.audio\n"
            "Also set HUGGINGFACE_TOKEN and accept pyannote model terms at huggingface.co"
        ) from exc

    hf_token = os.getenv("HUGGINGFACE_TOKEN", "")
    if not hf_token:
        raise DiarizationUnavailable(
            "HUGGINGFACE_TOKEN is required for pyannote speaker diarization. "
            "Get a token at huggingface.co and accept pyannote/speaker-diarization-3.1 terms."
        )

    pipeline = Pipeline.from_pretrained(
        "pyannote/speaker-diarization-3.1",
        use_auth_token=hf_token,
    )

    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        tmp.write(wav)
        tmp_path = tmp.name

    try:
        kwargs: dict[str, Any] = {}
        if num_speakers:
            kwargs["num_speakers"] = num_speakers
        diarization = pipeline(tmp_path, **kwargs)
        segments = []
        for turn, _, speaker in diarization.itertracks(yield_label=True):
            segments.append({
                "start": round(turn.start, 3),
                "end": round(turn.end, 3),
                "speaker": speaker,
            })
        return segments
    finally:
        Path(tmp_path).unlink(missing_ok=True)


# ---------------------------------------------------------------------------
# Heuristic fallback — energy-based speaker clustering
# ---------------------------------------------------------------------------

def _heuristic_diarize(wav: bytes) -> list[dict[str, Any]]:
    """Assign speaker labels based on RMS energy clusters (rough approximation)."""
    try:
        import wave, struct, math
        import io

        with wave.open(io.BytesIO(wav)) as wf:
            n_frames = wf.getnframes()
            framerate = wf.getframerate()
            n_channels = wf.getnchannels()
            raw = wf.readframes(n_frames)

        samples = struct.unpack(f"<{n_frames * n_channels}h", raw)
        # Mono-ify
        if n_channels > 1:
            samples = [sum(samples[i:i+n_channels]) // n_channels
                       for i in range(0, len(samples), n_channels)]

        window = framerate // 2  # 500 ms windows
        segments = []
        speaker_energies = []

        for i in range(0, len(samples) - window, window):
            chunk = samples[i:i + window]
            rms = math.sqrt(sum(s * s for s in chunk) / len(chunk))
            speaker_energies.append((i / framerate, (i + window) / framerate, rms))

        # K-means style: 2 clusters by energy
        if not speaker_energies:
            return []
        energies = [e[2] for e in speaker_energies]
        mean_e = sum(energies) / len(energies)
        threshold = mean_e

        prev_label = None
        seg_start = 0.0
        for start, end, rms in speaker_energies:
            label = "SPEAKER_A" if rms >= threshold else "SPEAKER_B"
            if label != prev_label:
                if prev_label is not None:
                    segments.append({"start": round(seg_start, 3), "end": round(start, 3), "speaker": prev_label})
                seg_start = start
                prev_label = label
        if prev_label:
            segments.append({"start": round(seg_start, 3), "end": round(speaker_energies[-1][1], 3), "speaker": prev_label})

        return segments
    except Exception:
        return []


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def diarize(
    audio: bytes,
    filename: str = "audio.bin",
    num_speakers: int | None = None,
) -> list[dict[str, Any]]:
    """Return speaker segments [{start, end, speaker}, ...].

    Tries pyannote.audio first; falls back to heuristic if unavailable.
    """
    wav = convert_to_wav(audio)

    try:
        return _pyannote_diarize(wav, num_speakers)
    except DiarizationUnavailable:
        pass
    except Exception:
        pass

    return _heuristic_diarize(wav)


def merge_transcript_with_speakers(
    transcript_segments: list[dict[str, Any]],
    speaker_segments: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Assign speaker labels to transcript segments by time overlap."""
    result = []
    for seg in transcript_segments:
        seg_start = float(seg.get("start", 0))
        seg_end = float(seg.get("end", seg_start + 1))
        seg_mid = (seg_start + seg_end) / 2
        speaker = None
        for sp in speaker_segments:
            if float(sp["start"]) <= seg_mid <= float(sp["end"]):
                speaker = sp["speaker"]
                break
        result.append({**seg, "speaker": speaker})
    return result
