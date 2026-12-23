"""Audio analysis engine — BPM, key, energy, spectral features.

Uses librosa when available. Falls back to basic RMS/duration analysis
using stdlib only. Never modifies the source file.
"""
from __future__ import annotations

import logging
import struct
import wave
from dataclasses import asdict, dataclass
from io import BytesIO
from typing import Optional

logger = logging.getLogger("alpha.analysis")


@dataclass
class AudioAnalysis:
    duration_seconds: float
    sample_rate: int
    channels: int
    rms_db: float
    peak_db: float
    bpm: Optional[float] = None
    bpm_confidence: Optional[float] = None
    key: Optional[str] = None
    key_confidence: Optional[float] = None
    spectral_centroid_hz: Optional[float] = None
    spectral_rolloff_hz: Optional[float] = None
    zero_crossing_rate: Optional[float] = None
    mfcc_summary: Optional[list[float]] = None
    provider: str = "basic"

    def to_dict(self) -> dict:
        return asdict(self)


def analyze(audio_bytes: bytes, filename: str = "") -> AudioAnalysis:
    """Analyze audio. Uses librosa when installed, falls back to basic."""
    try:
        import librosa
        import numpy as np
        return _librosa_analyze(audio_bytes, filename)
    except ImportError:
        logger.debug("librosa not installed — using basic analysis")
        return _basic_analyze(audio_bytes, filename)
    except Exception as exc:
        logger.warning("librosa analysis failed: %s — falling back to basic", exc)
        return _basic_analyze(audio_bytes, filename)


def _librosa_analyze(audio_bytes: bytes, filename: str) -> AudioAnalysis:
    import librosa
    import numpy as np

    buf = BytesIO(audio_bytes)
    y, sr = librosa.load(buf, sr=None, mono=True)

    duration = float(librosa.get_duration(y=y, sr=sr))
    rms = float(np.sqrt(np.mean(y ** 2)))
    rms_db = float(librosa.amplitude_to_db(np.array([rms]))[0]) if rms > 1e-9 else -120.0
    peak = float(np.max(np.abs(y)))
    peak_db = float(librosa.amplitude_to_db(np.array([peak]))[0]) if peak > 1e-9 else -120.0

    # BPM
    tempo, beats = librosa.beat.beat_track(y=y, sr=sr)
    bpm = float(tempo[0]) if hasattr(tempo, "__len__") else float(tempo)
    bpm_confidence: Optional[float] = None
    if len(beats) > 4:
        intervals = np.diff(librosa.frames_to_time(beats, sr=sr))
        cv = float(np.std(intervals) / (np.mean(intervals) + 1e-9))
        bpm_confidence = round(max(0.0, 1.0 - cv), 3)

    # Key
    chroma = librosa.feature.chroma_cqt(y=y, sr=sr)
    chroma_mean = np.mean(chroma, axis=1)
    note_names = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
    key_idx = int(np.argmax(chroma_mean))
    key = note_names[key_idx]
    key_confidence = round(float(chroma_mean[key_idx] / (np.sum(chroma_mean) + 1e-9)), 3)

    # Spectral
    spec_centroid = librosa.feature.spectral_centroid(y=y, sr=sr)
    spec_rolloff = librosa.feature.spectral_rolloff(y=y, sr=sr, roll_percent=0.85)
    zcr = librosa.feature.zero_crossing_rate(y)

    # MFCC (13 coefficients, mean per frame)
    mfcc = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=13)
    mfcc_summary = [round(float(v), 3) for v in np.mean(mfcc, axis=1).tolist()]

    return AudioAnalysis(
        duration_seconds=round(duration, 3),
        sample_rate=sr,
        channels=1,
        rms_db=round(rms_db, 2),
        peak_db=round(peak_db, 2),
        bpm=round(bpm, 1),
        bpm_confidence=bpm_confidence,
        key=key,
        key_confidence=key_confidence,
        spectral_centroid_hz=round(float(np.mean(spec_centroid)), 1),
        spectral_rolloff_hz=round(float(np.mean(spec_rolloff)), 1),
        zero_crossing_rate=round(float(np.mean(zcr)), 5),
        mfcc_summary=mfcc_summary,
        provider="librosa",
    )


def _basic_analyze(audio_bytes: bytes, filename: str) -> AudioAnalysis:
    """WAV-only basic analysis without external dependencies."""
    try:
        buf = BytesIO(audio_bytes)
        with wave.open(buf) as wf:
            sr = wf.getframerate()
            channels = wf.getnchannels()
            n_frames = wf.getnframes()
            sampwidth = wf.getsampwidth()
            duration = n_frames / sr if sr > 0 else 0.0

            raw = wf.readframes(n_frames)

        fmt = {1: "b", 2: "h", 4: "i"}.get(sampwidth, "h")
        samples = list(struct.unpack(f"{len(raw) // sampwidth}{fmt}", raw))
        if not samples:
            return _empty_analysis(0.0, sr, channels)

        import math
        max_val = (2 ** (8 * sampwidth - 1)) - 1 or 1
        normalized = [s / max_val for s in samples]
        rms = math.sqrt(sum(s * s for s in normalized) / len(normalized))
        peak = max(abs(s) for s in normalized)
        rms_db = 20 * math.log10(rms) if rms > 1e-9 else -120.0
        peak_db = 20 * math.log10(peak) if peak > 1e-9 else -120.0

        return AudioAnalysis(
            duration_seconds=round(duration, 3),
            sample_rate=sr,
            channels=channels,
            rms_db=round(rms_db, 2),
            peak_db=round(peak_db, 2),
            provider="basic",
        )
    except Exception as exc:
        logger.warning("basic analysis failed: %s", exc)
        return _empty_analysis(0.0, 0, 1)


def _empty_analysis(duration: float, sr: int, channels: int) -> AudioAnalysis:
    return AudioAnalysis(
        duration_seconds=duration,
        sample_rate=sr,
        channels=channels,
        rms_db=-120.0,
        peak_db=-120.0,
        provider="basic",
    )
