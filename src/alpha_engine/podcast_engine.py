"""Podcast engine — produce full podcast episodes from concept to final audio.

Pipeline:
  1. Write episode script (via script_engine).
  2. Render each host/guest voice (TTS).
  3. Add intro/outro jingles.
  4. Mix background ambience.
  5. Normalize and export.
  6. Generate episode metadata (title, description, chapters, show notes).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from alpha_engine.config import settings
from alpha_engine.script_engine import Script, write_podcast_episode
from alpha_engine.ffmpeg_engine import (
    concatenate,
    normalize_loudness,
    remove_silence,
    mix_audio,
)


class PodcastEngineError(RuntimeError):
    pass


# ---------------------------------------------------------------------------
# Voice assignment
# ---------------------------------------------------------------------------

_DEFAULT_VOICES = {
    "he": ["alloy", "echo", "fable", "onyx", "nova", "shimmer"],
    "en": ["alloy", "echo", "fable", "onyx", "nova", "shimmer"],
}


def _assign_voices(participants: list[str], language: str = "he") -> dict[str, str]:
    """Map each participant name to a TTS voice (round-robin)."""
    voices = _DEFAULT_VOICES.get(language, _DEFAULT_VOICES["he"])
    return {name: voices[i % len(voices)] for i, name in enumerate(participants)}


# ---------------------------------------------------------------------------
# TTS helper
# ---------------------------------------------------------------------------

def _tts(text: str, voice: str) -> bytes:
    provider = getattr(settings, "speech_provider", "openai")
    if provider == "local":
        from alpha_engine.providers.local_audio import synthesize_local
        return synthesize_local(text)
    from alpha_engine.providers.openai_audio import synthesize_speech, ProviderNotConfigured
    try:
        return synthesize_speech(text, voice)
    except ProviderNotConfigured as exc:
        raise PodcastEngineError("No TTS provider available.") from exc


# ---------------------------------------------------------------------------
# Episode rendering
# ---------------------------------------------------------------------------

@dataclass
class PodcastEpisode:
    title: str
    description: str
    show_notes: str
    duration_estimate: int  # seconds
    audio: bytes
    chapters: list[dict[str, Any]] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


def _render_script(
    script: Script,
    voice_map: dict[str, str],
    default_voice: str = "alloy",
) -> bytes:
    """Render all script lines to audio."""
    segments: list[bytes] = []
    for line in script.lines:
        if not line.text.strip():
            continue
        voice = voice_map.get(line.speaker, default_voice)
        audio = _tts(line.text, voice)
        segments.append(audio)
    if not segments:
        raise PodcastEngineError("No audio segments were produced from the script.")
    return concatenate(segments)


def _build_show_notes(script: Script, topic: str) -> str:
    """Generate show notes from the script."""
    hosts_meta = script.metadata.get("hosts", [])
    guest_meta = script.metadata.get("guest")
    lines = [
        f"# {script.title}",
        "",
        f"**נושא:** {topic}",
        "",
    ]
    if hosts_meta:
        lines.append(f"**מנחים:** {', '.join(hosts_meta)}")
    if guest_meta:
        lines.append(f"**אורח:** {guest_meta}")
    lines += [
        "",
        "---",
        "",
        "## תקציר",
        f"פרק זה עוסק ב{topic}.",
        "",
        "## פרקי הפרק",
    ]
    speakers = list({line.speaker for line in script.lines})
    for i, speaker in enumerate(speakers, 1):
        lines.append(f"{i}. {speaker}")
    return "\n".join(lines)


def produce_episode(
    topic: str,
    hosts: list[str],
    duration_minutes: int = 20,
    language: str = "he",
    guest: str | None = None,
    intro_jingle: bytes | None = None,
    outro_jingle: bytes | None = None,
    background_ambience: bytes | None = None,
    ambience_volume: float = 0.05,
    voice_map: dict[str, str] | None = None,
) -> PodcastEpisode:
    """Produce a complete podcast episode.

    Args:
        topic: What the episode is about.
        hosts: List of host names.
        duration_minutes: Approximate episode length.
        language: "he" or "en".
        guest: Optional guest name.
        intro_jingle: Audio bytes for intro music/jingle.
        outro_jingle: Audio bytes for outro music/jingle.
        background_ambience: Optional low-volume background audio.
        ambience_volume: Volume of background ambience (0.0–0.3 recommended).
        voice_map: Optional dict mapping host/guest names to TTS voice IDs.

    Returns:
        PodcastEpisode with final audio and metadata.
    """
    participants = hosts + ([guest] if guest else [])
    resolved_voice_map = voice_map or _assign_voices(participants, language)

    # Step 1 — Write script
    script = write_podcast_episode(topic, hosts, duration_minutes, language, guest)

    # Step 2 — Render voices
    body_audio = _render_script(script, resolved_voice_map)

    # Step 3 — Assemble with jingles
    all_parts: list[bytes] = []
    if intro_jingle:
        all_parts.append(intro_jingle)
    all_parts.append(body_audio)
    if outro_jingle:
        all_parts.append(outro_jingle)
    full_audio = concatenate(all_parts) if len(all_parts) > 1 else body_audio

    # Step 4 — Remove silence
    cleaned = remove_silence(full_audio)

    # Step 5 — Mix background ambience
    if background_ambience:
        cleaned = mix_audio(cleaned, background_ambience, ambience_volume)

    # Step 6 — Normalize
    final_audio = normalize_loudness(cleaned)

    # Step 7 — Build metadata
    show_notes = _build_show_notes(script, topic)

    return PodcastEpisode(
        title=script.title,
        description=f"פרק על {topic}",
        show_notes=show_notes,
        duration_estimate=duration_minutes * 60,
        audio=final_audio,
        metadata={
            "topic": topic,
            "hosts": hosts,
            "guest": guest,
            "language": language,
            "script": script.to_dict(),
        },
    )


def produce_episode_from_script(
    script: Script,
    voice_map: dict[str, str] | None = None,
    intro_jingle: bytes | None = None,
    outro_jingle: bytes | None = None,
) -> PodcastEpisode:
    """Produce episode from an already-written Script object."""
    participants = list({line.speaker for line in script.lines})
    resolved_voice_map = voice_map or _assign_voices(participants, script.language)

    body_audio = _render_script(script, resolved_voice_map)

    parts: list[bytes] = []
    if intro_jingle:
        parts.append(intro_jingle)
    parts.append(body_audio)
    if outro_jingle:
        parts.append(outro_jingle)

    full_audio = concatenate(parts) if len(parts) > 1 else body_audio
    final_audio = normalize_loudness(remove_silence(full_audio))

    return PodcastEpisode(
        title=script.title,
        description=script.title,
        show_notes="",
        duration_estimate=script.duration_estimate,
        audio=final_audio,
        metadata={"script": script.to_dict()},
    )
