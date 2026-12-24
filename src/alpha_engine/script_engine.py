"""Script engine — AI-powered script writing for voiceovers, podcasts, radio and stories.

Uses OpenAI Chat completions. All prompts are Hebrew-first with English fallback.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from alpha_engine.config import settings


class ScriptEngineUnavailable(RuntimeError):
    pass


def _client():
    if not settings.openai_api_key:
        raise ScriptEngineUnavailable("OPENAI_API_KEY is required for script generation.")
    try:
        from openai import OpenAI
        return OpenAI(api_key=settings.openai_api_key)
    except ImportError as exc:
        raise ScriptEngineUnavailable("openai package not installed.") from exc


def _chat(messages: list[dict], model: str = "gpt-4o-mini", temperature: float = 0.8) -> str:
    client = _client()
    response = client.chat.completions.create(
        model=model,
        messages=messages,
        temperature=temperature,
    )
    return response.choices[0].message.content or ""


# ---------------------------------------------------------------------------
# Script types
# ---------------------------------------------------------------------------

@dataclass
class ScriptLine:
    speaker: str
    text: str
    emotion: str = "neutral"
    speed: float = 1.0
    pause_after: float = 0.0
    notes: str = ""


@dataclass
class Script:
    title: str
    language: str
    duration_estimate: float  # seconds
    lines: list[ScriptLine] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "title": self.title,
            "language": self.language,
            "duration_estimate": self.duration_estimate,
            "lines": [vars(l) for l in self.lines],
            "metadata": self.metadata,
        }


def _parse_script_json(raw: str) -> list[ScriptLine]:
    """Parse LLM JSON output into ScriptLine objects."""
    text = raw.strip()
    if text.startswith("```"):
        text = text.split("```")[1]
        if text.startswith("json"):
            text = text[4:]
    try:
        data = json.loads(text)
        lines = data if isinstance(data, list) else data.get("lines", [])
        return [
            ScriptLine(
                speaker=item.get("speaker", "קריין"),
                text=item.get("text", ""),
                emotion=item.get("emotion", "neutral"),
                speed=float(item.get("speed", 1.0)),
                pause_after=float(item.get("pause_after", 0.0)),
                notes=item.get("notes", ""),
            )
            for item in lines
            if item.get("text", "").strip()
        ]
    except (json.JSONDecodeError, KeyError):
        # Fallback: treat as plain text, one line per paragraph
        paragraphs = [p.strip() for p in raw.split("\n\n") if p.strip()]
        return [ScriptLine(speaker="קריין", text=p) for p in paragraphs]


SCRIPT_FORMAT = """Return a JSON array of script lines. Each line:
{
  "speaker": "שם הדובר",
  "text": "הטקסט לאמירה",
  "emotion": "neutral|happy|serious|warm|dramatic",
  "speed": 1.0,
  "pause_after": 0.0
}
Write in the requested language. Output only valid JSON, no markdown."""


def write_voiceover(
    topic: str,
    duration_seconds: int = 60,
    language: str = "he",
    tone: str = "professional",
) -> Script:
    """Write a single-narrator voiceover script."""
    lang_name = "Hebrew" if language == "he" else "English"
    prompt = (
        f"Write a {tone} voiceover script in {lang_name} about: {topic}.\n"
        f"Target duration: {duration_seconds} seconds (~{duration_seconds * 2.5:.0f} words).\n"
        f"One speaker: 'קריין'.\n{SCRIPT_FORMAT}"
    )
    raw = _chat([{"role": "user", "content": prompt}])
    lines = _parse_script_json(raw)
    return Script(
        title=f"קריינות: {topic}",
        language=language,
        duration_estimate=duration_seconds,
        lines=lines,
    )


def write_podcast_episode(
    topic: str,
    hosts: list[str],
    duration_minutes: int = 20,
    language: str = "he",
    guest: str | None = None,
) -> Script:
    """Write a podcast episode script with multiple hosts."""
    participants = hosts + ([guest] if guest else [])
    lang_name = "Hebrew" if language == "he" else "English"
    prompt = (
        f"Write a {duration_minutes}-minute podcast episode in {lang_name} about: {topic}.\n"
        f"Participants: {', '.join(participants)}.\n"
        f"Include: opening, discussion, key points, closing. Natural conversation style.\n"
        f"{SCRIPT_FORMAT}"
    )
    raw = _chat([{"role": "user", "content": prompt}], temperature=0.9)
    lines = _parse_script_json(raw)
    return Script(
        title=f"פודקאסט: {topic}",
        language=language,
        duration_estimate=duration_minutes * 60,
        lines=lines,
        metadata={"hosts": hosts, "guest": guest},
    )


def write_radio_show(
    topic: str,
    hosts: list[str],
    duration_minutes: int = 30,
    segments: list[str] | None = None,
    language: str = "he",
) -> Script:
    """Write a radio show script with intros, segments and music cues."""
    seg_list = segments or ["פתיחה", "נושא מרכזי", "פינה מוזיקלית", "סיכום"]
    lang_name = "Hebrew" if language == "he" else "English"
    prompt = (
        f"Write a {duration_minutes}-minute radio show script in {lang_name} about: {topic}.\n"
        f"Hosts: {', '.join(hosts)}.\n"
        f"Segments: {', '.join(seg_list)}.\n"
        f"Include [MUSIC] and [JINGLE] markers where appropriate.\n"
        f"{SCRIPT_FORMAT}"
    )
    raw = _chat([{"role": "user", "content": prompt}], temperature=0.85)
    lines = _parse_script_json(raw)
    return Script(
        title=f"תוכנית רדיו: {topic}",
        language=language,
        duration_estimate=duration_minutes * 60,
        lines=lines,
        metadata={"hosts": hosts, "segments": seg_list},
    )


def write_story(
    premise: str,
    genre: str = "drama",
    duration_minutes: int = 10,
    narrator: str = "קריין",
    language: str = "he",
) -> Script:
    """Write a narrative audio story."""
    lang_name = "Hebrew" if language == "he" else "English"
    prompt = (
        f"Write an audio {genre} story in {lang_name}.\n"
        f"Premise: {premise}\n"
        f"Duration: ~{duration_minutes} minutes.\n"
        f"Main narrator: {narrator}. Include dialogue with named characters.\n"
        f"Build tension, include a climax and resolution.\n"
        f"{SCRIPT_FORMAT}"
    )
    raw = _chat([{"role": "user", "content": prompt}], temperature=0.95)
    lines = _parse_script_json(raw)
    return Script(
        title=f"סיפור: {premise[:50]}",
        language=language,
        duration_estimate=duration_minutes * 60,
        lines=lines,
        metadata={"genre": genre, "premise": premise},
    )


def write_advertisement(
    product: str,
    audience: str,
    duration_seconds: int = 30,
    tone: str = "energetic",
    language: str = "he",
) -> Script:
    """Write a radio/podcast advertisement."""
    lang_name = "Hebrew" if language == "he" else "English"
    prompt = (
        f"Write a {duration_seconds}-second {tone} advertisement in {lang_name}.\n"
        f"Product/service: {product}\n"
        f"Target audience: {audience}\n"
        f"Include a strong opening, benefit, and clear call to action.\n"
        f"{SCRIPT_FORMAT}"
    )
    raw = _chat([{"role": "user", "content": prompt}], temperature=0.8)
    lines = _parse_script_json(raw)
    return Script(
        title=f"פרסומת: {product}",
        language=language,
        duration_estimate=duration_seconds,
        lines=lines,
        metadata={"product": product, "audience": audience},
    )


def adapt_text_to_duration(
    text: str,
    target_seconds: int,
    language: str = "he",
) -> str:
    """Expand or compress text to match a target spoken duration."""
    words_per_min = 150 if language == "he" else 130
    target_words = int(target_seconds / 60 * words_per_min)
    current_words = len(text.split())
    direction = "expand" if target_words > current_words else "shorten"
    lang_name = "Hebrew" if language == "he" else "English"
    prompt = (
        f"Rewrite the following {lang_name} text to {direction} it to approximately {target_words} words "
        f"(currently {current_words} words). Preserve the meaning and tone.\n\n{text}"
    )
    return _chat([{"role": "user", "content": prompt}], temperature=0.5)
