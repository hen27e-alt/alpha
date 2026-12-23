"""R-6: Emotion Analysis — detect emotional tone in speech transcripts."""
from __future__ import annotations
import json, logging
from dataclasses import dataclass, asdict

logger = logging.getLogger("alpha.emotion")

EMOTIONS = ["happy", "sad", "angry", "fearful", "surprised", "disgusted",
            "neutral", "excited", "calm", "anxious"]

_SYSTEM = """You are an expert audio emotion analyst. Analyze the emotional content of the given text.
Return ONLY valid JSON with this exact structure:
{
  "dominant_emotion": "one of: happy|sad|angry|fearful|surprised|disgusted|neutral|excited|calm|anxious",
  "confidence": 0.0-1.0,
  "emotions": {"happy": 0.0, "sad": 0.0, "angry": 0.0, "fearful": 0.0, "surprised": 0.0, "disgusted": 0.0, "neutral": 0.0, "excited": 0.0, "calm": 0.0, "anxious": 0.0},
  "sentiment": "positive|negative|neutral|mixed",
  "tone_description": "2-3 sentence description of the emotional tone",
  "recommendations": ["list of 2-3 production suggestions based on the emotion"]
}"""


@dataclass
class EmotionResult:
    dominant_emotion: str
    confidence: float
    emotions: dict
    sentiment: str
    tone_description: str
    recommendations: list
    provider: str = "openai"

    def to_dict(self):
        return asdict(self)


def analyze_emotion(text: str, language: str = "he") -> EmotionResult:
    from alpha_engine.config import settings
    if not settings.openai_api_key:
        return _fallback_emotion(text)
    from openai import OpenAI
    client = OpenAI(api_key=settings.openai_api_key)
    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": _SYSTEM},
            {"role": "user", "content": f"Language: {language}\n\nText:\n{text[:3000]}"},
        ],
        temperature=0.3,
        response_format={"type": "json_object"},
    )
    raw = response.choices[0].message.content or "{}"
    data = json.loads(raw)
    return EmotionResult(
        dominant_emotion=data.get("dominant_emotion", "neutral"),
        confidence=float(data.get("confidence", 0.5)),
        emotions=data.get("emotions", {e: 0.0 for e in EMOTIONS}),
        sentiment=data.get("sentiment", "neutral"),
        tone_description=data.get("tone_description", ""),
        recommendations=data.get("recommendations", []),
        provider="openai",
    )


def _fallback_emotion(text: str) -> EmotionResult:
    text_l = text.lower()
    scores = {e: 0.0 for e in EMOTIONS}
    keyword_map = {
        "happy": ["שמח", "שמחה", "נהדר", "מעולה", "אהבה", "happy", "great", "love", "wonderful", "joy"],
        "sad": ["עצוב", "עצבות", "בוכה", "sad", "cry", "grief", "sorrow", "tears"],
        "angry": ["כועס", "כעס", "מתוסכל", "angry", "furious", "rage", "hate"],
        "excited": ["מרגש", "נרגש", "excited", "amazing", "incredible", "wow"],
        "calm": ["שקט", "רגוע", "calm", "peaceful", "quiet", "relaxed"],
        "anxious": ["חרדה", "דאגה", "מפחד", "anxious", "worried", "scared", "fear"],
    }
    for emotion, keywords in keyword_map.items():
        scores[emotion] = sum(1 for k in keywords if k in text_l) / max(len(keywords), 1)
    dominant = max(scores, key=scores.get)
    if scores[dominant] < 0.05:
        dominant = "neutral"
        scores["neutral"] = 0.6
    return EmotionResult(
        dominant_emotion=dominant,
        confidence=round(scores[dominant], 2),
        emotions=scores,
        sentiment="neutral",
        tone_description="ניתוח בסיסי ללא מפתח API.",
        recommendations=["הוסף OPENAI_API_KEY לניתוח מדויק"],
        provider="keyword-fallback",
    )
