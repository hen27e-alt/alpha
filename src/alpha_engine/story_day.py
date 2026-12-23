"""STORY DAY engine — produce complete audio stories combining narration, music and video.

Pipeline:
  1. Write or receive a script.
  2. Generate narration (TTS or Piper).
  3. Add background music.
  4. Remove silence gaps.
  5. Normalize loudness.
  6. (Optional) Generate subtitles.
  7. (Optional) Merge with video footage.

Each step is independently callable so partial pipelines are supported.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from alpha_engine.config import settings
from alpha_engine.script_engine import Script, ScriptLine, write_story
from alpha_engine.ffmpeg_engine import (
    concatenate,
    mix_audio,
    normalize_loudness,
    remove_silence,
    merge_audio_video,
)
from alpha_engine.subtitle import build_subtitles


class StoryDayError(RuntimeError):
    pass


# ---------------------------------------------------------------------------
# TTS helper (uses configured provider)
# ---------------------------------------------------------------------------

def _tts(text: str, voice: str | None = None) -> bytes:
    """Synthesise speech for a single line, using whichever provider is configured."""
    provider = getattr(settings, "speech_provider", "openai")
    if provider == "local":
        from alpha_engine.providers.local_audio import synthesize_local
        return synthesize_local(text)
    from alpha_engine.providers.openai_audio import synthesize_speech, ProviderNotConfigured
    try:
        return synthesize_speech(text, voice or settings.speech_voice)
    except ProviderNotConfigured as exc:
        raise StoryDayError(
            "No TTS provider configured. Set OPENAI_API_KEY or configure a local Piper model."
        ) from exc


# ---------------------------------------------------------------------------
# Core production steps
# ---------------------------------------------------------------------------

def render_script_to_audio(script: Script, voice: str | None = None) -> bytes:
    """Render all script lines to audio and concatenate them."""
    if not script.lines:
        raise StoryDayError("Script has no lines to render.")

    segments: list[bytes] = []
    for line in script.lines:
        if not line.text.strip():
            continue
        audio = _tts(line.text, voice)
        segments.append(audio)
        # Insert pause (we approximate with silence by concatenating a short gap)
        if line.pause_after > 0:
            # FFmpeg silence generation would require a file; skip for now
            pass

    if not segments:
        raise StoryDayError("No audio segments were produced.")

    return concatenate(segments)


def produce_story(
    premise: str,
    genre: str = "drama",
    duration_minutes: int = 5,
    voice: str | None = None,
    background_music: bytes | None = None,
    music_volume: float = 0.12,
    language: str = "he",
    narrator: str = "קריין",
    video: bytes | None = None,
    subtitle_format: str | None = None,
) -> dict[str, Any]:
    """Full STORY DAY production pipeline.

    Args:
        premise: Story idea or brief description.
        genre: drama, comedy, horror, documentary, kids, etc.
        duration_minutes: Approximate target length.
        voice: TTS voice name (provider-dependent).
        background_music: Optional music bytes to mix under narration.
        music_volume: Music volume relative to voice (0.0–1.0).
        language: "he" or "en".
        narrator: Name of the narrator voice in the script.
        video: Optional video bytes to merge final audio into.
        subtitle_format: "srt", "vtt", or None to skip subtitles.

    Returns:
        dict with keys: audio (bytes), subtitles (str|None),
        video (bytes|None), script (dict), metadata (dict).
    """
    # Step 1 — Write script
    script = write_story(premise, genre, duration_minutes, narrator, language)

    # Step 2 — Render narration
    narration = render_script_to_audio(script, voice)

    # Step 3 — Remove silence
    cleaned = remove_silence(narration)

    # Step 4 — Mix with background music
    if background_music:
        mixed = mix_audio(cleaned, background_music, music_volume)
    else:
        mixed = cleaned

    # Step 5 — Normalize
    final_audio = normalize_loudness(mixed)

    # Step 6 — Subtitles (best-effort from script lines, no timestamps yet)
    subtitles: str | None = None
    if subtitle_format:
        # Build approximate segments from script lines
        char_rate = 7.0 if language == "he" else 8.0  # chars per second
        t = 0.0
        segs = []
        for line in script.lines:
            dur = max(1.5, len(line.text) / char_rate)
            segs.append({"start": t, "end": t + dur, "text": line.text, "speaker": line.speaker})
            t += dur + (line.pause_after or 0.3)
        subtitles = build_subtitles(segs, subtitle_format)

    # Step 7 — Merge with video
    output_video: bytes | None = None
    if video:
        output_video = merge_audio_video(video, final_audio)

    return {
        "audio": final_audio,
        "subtitles": subtitles,
        "video": output_video,
        "script": script.to_dict(),
        "metadata": {
            "premise": premise,
            "genre": genre,
            "language": language,
            "duration_minutes": duration_minutes,
            "has_music": background_music is not None,
            "has_video": video is not None,
        },
    }


def produce_story_from_script(
    script: Script,
    voice: str | None = None,
    background_music: bytes | None = None,
    music_volume: float = 0.12,
    video: bytes | None = None,
    subtitle_format: str | None = None,
) -> dict[str, Any]:
    """Same as produce_story but starting from an already-written script."""
    narration = render_script_to_audio(script, voice)
    cleaned = remove_silence(narration)
    mixed = mix_audio(cleaned, background_music, music_volume) if background_music else cleaned
    final_audio = normalize_loudness(mixed)

    subtitles: str | None = None
    if subtitle_format:
        char_rate = 7.0
        t = 0.0
        segs = []
        for line in script.lines:
            dur = max(1.5, len(line.text) / char_rate)
            segs.append({"start": t, "end": t + dur, "text": line.text, "speaker": line.speaker})
            t += dur + 0.3
        subtitles = build_subtitles(segs, subtitle_format)

    return {
        "audio": final_audio,
        "subtitles": subtitles,
        "video": merge_audio_video(video, final_audio) if video else None,
        "script": script.to_dict(),
        "metadata": {"has_music": background_music is not None, "has_video": video is not None},
    }
