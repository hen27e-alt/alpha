"""OpenAI Audio API adapter. Credentials are read only from environment configuration."""

from io import BytesIO

from openai import OpenAI

from alpha_engine.config import settings


class ProviderNotConfigured(RuntimeError):
    """Raised when an endpoint is called without provider credentials."""


def _client() -> OpenAI:
    if not settings.openai_api_key:
        raise ProviderNotConfigured("OPENAI_API_KEY is not configured")
    return OpenAI(api_key=settings.openai_api_key)


def transcribe_audio(
    filename: str,
    content: bytes,
    content_type: str | None,
    language: str | None = None,
) -> dict:
    client = _client()
    audio_file = (filename, BytesIO(content), content_type or "application/octet-stream")
    options = {
        "model": settings.transcription_model,
        "file": audio_file,
        "response_format": "json",
    }
    if language:
        options["language"] = language
    result = client.audio.transcriptions.create(**options)
    return {"text": result.text, "model": settings.transcription_model}


def synthesize_speech(text: str, voice: str | None = None) -> bytes:
    client = _client()
    response = client.audio.speech.create(
        model=settings.speech_model,
        voice=voice or settings.speech_voice,
        input=text,
        response_format="mp3",
    )
    return response.read()
