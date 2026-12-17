"""ALPHA HTTP API."""

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field

from alpha_engine import __version__
from alpha_engine.config import settings
from alpha_engine.providers.openai_audio import (
    ProviderNotConfigured,
    synthesize_speech,
    transcribe_audio,
)

app = FastAPI(
    title="ALPHA",
    description="Independent audio, speech, and language engine",
    version=__version__,
)

# Bound request memory before passing user uploads to the provider.
MAX_AUDIO_UPLOAD_BYTES = 25 * 1024 * 1024


class SpeechRequest(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    voice: str | None = Field(default=None, max_length=64)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "alpha", "version": __version__}


@app.get("/v1/capabilities")
def capabilities() -> dict:
    configured = bool(settings.openai_api_key)
    return {
        "service": "alpha",
        "version": __version__,
        "capabilities": {
            "audio.transcription": {"available": configured, "provider": "openai"},
            "audio.speech": {"available": configured, "provider": "openai"},
            "language.text": {"available": False, "status": "planned"},
        },
    }


@app.post("/v1/audio/transcriptions")
async def create_transcription(
    file: UploadFile = File(...),
    language: str | None = Form(default=None),
) -> dict:
    content = await file.read(MAX_AUDIO_UPLOAD_BYTES + 1)
    if len(content) > MAX_AUDIO_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail={
                "code": "audio_too_large",
                "message": f"Audio upload exceeds the {MAX_AUDIO_UPLOAD_BYTES // (1024 * 1024)} MiB limit.",
            },
        )
    if not content:
        raise HTTPException(status_code=400, detail={"code": "empty_audio", "message": "The uploaded audio file is empty."})
    try:
        result = transcribe_audio(file.filename or "audio.bin", content, file.content_type, language)
    except ProviderNotConfigured:
        raise HTTPException(status_code=503, detail={"code": "provider_not_configured", "message": "Configure OPENAI_API_KEY on the ALPHA server."})
    except Exception as exc:
        raise HTTPException(status_code=502, detail={"code": "transcription_failed", "message": "The audio provider could not complete the transcription."}) from exc
    return result


@app.post("/v1/audio/speech")
def create_speech(request: SpeechRequest) -> Response:
    try:
        audio = synthesize_speech(request.text, request.voice)
    except ProviderNotConfigured:
        raise HTTPException(status_code=503, detail={"code": "provider_not_configured", "message": "Configure OPENAI_API_KEY on the ALPHA server."})
    except Exception as exc:
        raise HTTPException(status_code=502, detail={"code": "speech_generation_failed", "message": "The audio provider could not generate speech."}) from exc
    return Response(content=audio, media_type="audio/mpeg", headers={"Content-Disposition": 'attachment; filename="alpha-speech.mp3"'})
