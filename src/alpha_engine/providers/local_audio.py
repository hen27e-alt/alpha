"""Optional local speech adapters: faster-whisper and Piper CLI.

Models are never downloaded implicitly. Operators supply model paths and choose
the provider explicitly through environment configuration.
"""
from __future__ import annotations

from functools import lru_cache
from io import BytesIO
from pathlib import Path
import subprocess
import sys
import tempfile

from alpha_engine.config import settings


class LocalEngineUnavailable(RuntimeError):
    """Raised when an optional local engine or its model is not installed."""


@lru_cache(maxsize=2)
def _whisper_model(model_name: str, device: str, compute_type: str):
    model_path = Path(model_name).expanduser()
    if not model_path.exists():
        raise LocalEngineUnavailable(
            f"Local Whisper model not found at {model_path}. Run scripts/install-whisper-model.ps1 first."
        )
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise LocalEngineUnavailable(
            'Install local transcription support with: pip install -e ".[local-audio]"'
        ) from exc
    try:
        return WhisperModel(str(model_path), device=device, compute_type=compute_type)
    except Exception as exc:
        raise LocalEngineUnavailable(
            "The configured faster-whisper model could not be loaded. Check the model path, CUDA runtime, and device settings."
        ) from exc


def transcribe_local(content: bytes, language: str | None = None) -> dict:
    model = _whisper_model(
        settings.local_whisper_model,
        settings.local_whisper_device,
        settings.local_whisper_compute_type,
    )
    try:
        segments, info = model.transcribe(
            BytesIO(content),
            language=language,
            beam_size=5,
            vad_filter=True,
            word_timestamps=True,
            condition_on_previous_text=True,
        )
        parts = []
        all_words = []
        for segment in segments:
            word_list = []
            if hasattr(segment, "words") and segment.words:
                for w in segment.words:
                    word_entry = {
                        "word": w.word.strip(),
                        "start": round(float(w.start), 3),
                        "end": round(float(w.end), 3),
                        "probability": round(float(w.probability), 4),
                    }
                    word_list.append(word_entry)
                    all_words.append(word_entry)
            parts.append({
                "start": round(float(segment.start), 3),
                "end": round(float(segment.end), 3),
                "text": segment.text.strip(),
                "words": word_list,
            })
        return {
            "text": " ".join(part["text"] for part in parts).strip(),
            "language": info.language,
            "language_probability": round(float(info.language_probability), 4),
            "duration": round(float(info.duration), 3),
            "segments": parts,
            "words": all_words,
            "provider": "faster-whisper",
            "model": settings.local_whisper_model,
        }
    except LocalEngineUnavailable:
        raise
    except Exception as exc:
        raise RuntimeError("Local transcription failed.") from exc


def synthesize_local(text: str) -> bytes:
    try:
        from piper import PiperVoice  # noqa: F401
    except ImportError as exc:
        raise LocalEngineUnavailable(
            'Install local speech support with: pip install -e ".[piper]"'
        ) from exc
    model_path = Path(settings.piper_model_path).expanduser() if settings.piper_model_path else None
    if model_path is None or not model_path.is_file():
        raise LocalEngineUnavailable(
            "Set ALPHA_PIPER_MODEL to a downloaded Piper .onnx voice model. Voice models are not bundled."
        )
    with tempfile.TemporaryDirectory(prefix="alpha-piper-") as folder:
        output = Path(folder) / "speech.wav"
        result = subprocess.run(
            [sys.executable, "-m", "piper", "-m", str(model_path), "-f", str(output), "--", text],
            text=True,
            encoding="utf-8",
            capture_output=True,
            timeout=180,
            check=False,
        )
        if result.returncode != 0 or not output.is_file():
            raise RuntimeError("Piper did not produce an audio file.")
        return output.read_bytes()
