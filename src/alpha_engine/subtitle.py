"""Subtitle engine — SRT, VTT and JSON export from transcription segments."""
from __future__ import annotations

from typing import Any


def _ts_srt(seconds: float) -> str:
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    ms = int(round((seconds % 1) * 1000))
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _ts_vtt(seconds: float) -> str:
    return _ts_srt(seconds).replace(",", ".")


def segments_to_srt(segments: list[dict[str, Any]]) -> str:
    """Convert transcription segments to SRT format."""
    lines = []
    for i, seg in enumerate(segments, start=1):
        start = float(seg.get("start", 0))
        end = float(seg.get("end", start + 1))
        text = str(seg.get("text", "")).strip()
        speaker = seg.get("speaker")
        label = f"[{speaker}] " if speaker else ""
        lines.append(str(i))
        lines.append(f"{_ts_srt(start)} --> {_ts_srt(end)}")
        lines.append(f"{label}{text}")
        lines.append("")
    return "\n".join(lines)


def segments_to_vtt(segments: list[dict[str, Any]], title: str = "") -> str:
    """Convert transcription segments to WebVTT format."""
    lines = ["WEBVTT"]
    if title:
        lines.append(f"NOTE {title}")
    lines.append("")
    for i, seg in enumerate(segments, start=1):
        start = float(seg.get("start", 0))
        end = float(seg.get("end", start + 1))
        text = str(seg.get("text", "")).strip()
        speaker = seg.get("speaker")
        label = f"<v {speaker}>" if speaker else ""
        lines.append(str(i))
        lines.append(f"{_ts_vtt(start)} --> {_ts_vtt(end)}")
        lines.append(f"{label}{text}")
        lines.append("")
    return "\n".join(lines)


def split_long_segments(
    segments: list[dict[str, Any]],
    max_chars: int = 80,
    max_duration: float = 7.0,
) -> list[dict[str, Any]]:
    """Split segments that are too long for comfortable reading."""
    out = []
    for seg in segments:
        text = str(seg.get("text", "")).strip()
        start = float(seg.get("start", 0))
        end = float(seg.get("end", start + 1))
        duration = end - start

        if len(text) <= max_chars and duration <= max_duration:
            out.append(seg)
            continue

        words = text.split()
        if not words:
            out.append(seg)
            continue

        chunk_size = max(1, len(words) // max(1, (len(text) // max_chars + 1)))
        per_word = duration / max(len(words), 1)
        word_idx = 0
        while word_idx < len(words):
            chunk = words[word_idx: word_idx + chunk_size]
            chunk_start = start + word_idx * per_word
            chunk_end = chunk_start + len(chunk) * per_word
            out.append({
                **seg,
                "text": " ".join(chunk),
                "start": round(chunk_start, 3),
                "end": round(min(chunk_end, end), 3),
            })
            word_idx += chunk_size

    return out


def build_subtitles(
    segments: list[dict[str, Any]],
    format: str = "srt",
    split: bool = True,
    title: str = "",
) -> str:
    """Build subtitle file from transcription segments.

    Args:
        segments: List of {start, end, text, speaker?} dicts.
        format: "srt", "vtt", or "json".
        split: Whether to split long segments for readability.
        title: Optional VTT NOTE title.
    """
    if split:
        segments = split_long_segments(segments)
    if format == "vtt":
        return segments_to_vtt(segments, title)
    if format == "json":
        import json
        return json.dumps(segments, ensure_ascii=False, indent=2)
    return segments_to_srt(segments)
