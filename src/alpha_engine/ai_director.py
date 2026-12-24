"""R-2: AI Director — idea → full production plan.

Takes a free-text idea and returns a structured production plan:
title, synopsis, script outline, voice casting, timing, resources needed,
estimated cost tier, and a phased execution roadmap.
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass, asdict
from typing import Optional

logger = logging.getLogger("alpha.ai_director")


@dataclass
class ProductionPlan:
    title: str
    format: str          # podcast | radio | story | advertisement | documentary | series
    language: str
    total_duration_minutes: float
    synopsis: str
    target_audience: str
    tone: str
    segments: list[dict]        # [{title, duration_s, description, voice_role}]
    voice_cast: list[dict]      # [{role, gender, style, suggested_openai_voice}]
    music_direction: str
    production_steps: list[str]
    resources: dict             # {openai_calls_estimate, ffmpeg_steps, assets_needed}
    cost_tier: str              # free | low | medium
    notes: str

    def to_dict(self) -> dict:
        return asdict(self)


_SYSTEM_PROMPT = """
You are ALPHA AI Director — an expert audio production planner for Hebrew and English content.
Given a user's idea, produce a detailed, structured production plan in JSON.
The plan must be realistic and immediately actionable using ALPHA's engines:
- TTS via OpenAI gpt-4o-mini-tts (voices: alloy, echo, fable, nova, onyx, shimmer)
- Transcription via Whisper
- FFmpeg for audio processing, mixing, normalization
- Script generation
- Subtitle export (SRT/VTT)

Respond ONLY with valid JSON matching this exact structure:
{
  "title": "string",
  "format": "podcast|radio|story|advertisement|documentary|series",
  "language": "he|en",
  "total_duration_minutes": number,
  "synopsis": "string",
  "target_audience": "string",
  "tone": "string",
  "segments": [
    {"title": "string", "duration_s": number, "description": "string", "voice_role": "string"}
  ],
  "voice_cast": [
    {"role": "string", "gender": "male|female|neutral", "style": "string", "suggested_openai_voice": "string"}
  ],
  "music_direction": "string",
  "production_steps": ["string"],
  "resources": {
    "openai_calls_estimate": number,
    "ffmpeg_steps": number,
    "assets_needed": ["string"]
  },
  "cost_tier": "free|low|medium",
  "notes": "string"
}
"""


def create_plan(
    idea: str,
    format_hint: Optional[str] = None,
    language: str = "he",
    duration_minutes: Optional[float] = None,
) -> ProductionPlan:
    """Generate a full production plan from a free-text idea."""
    from alpha_engine.config import settings
    if not settings.openai_api_key:
        raise RuntimeError("OPENAI_API_KEY required for AI Director")

    from openai import OpenAI
    client = OpenAI(api_key=settings.openai_api_key)

    user_msg = f"Idea: {idea}"
    if format_hint:
        user_msg += f"\nFormat: {format_hint}"
    if duration_minutes:
        user_msg += f"\nTarget duration: {duration_minutes} minutes"
    user_msg += f"\nLanguage: {language}"

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": user_msg},
        ],
        temperature=0.7,
        response_format={"type": "json_object"},
    )

    raw = response.choices[0].message.content or "{}"
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"AI Director returned invalid JSON: {exc}") from exc

    return ProductionPlan(
        title=data.get("title", "ללא שם"),
        format=data.get("format", "story"),
        language=data.get("language", language),
        total_duration_minutes=float(data.get("total_duration_minutes", 5)),
        synopsis=data.get("synopsis", ""),
        target_audience=data.get("target_audience", ""),
        tone=data.get("tone", ""),
        segments=data.get("segments", []),
        voice_cast=data.get("voice_cast", []),
        music_direction=data.get("music_direction", ""),
        production_steps=data.get("production_steps", []),
        resources=data.get("resources", {}),
        cost_tier=data.get("cost_tier", "low"),
        notes=data.get("notes", ""),
    )
