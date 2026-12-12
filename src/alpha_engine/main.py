"""ALPHA HTTP API."""

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from importlib.util import find_spec
from pathlib import Path
from fastapi.responses import Response
from pydantic import BaseModel, Field

from alpha_engine import __version__
from alpha_engine.config import settings
from alpha_engine.operations import router as operations_router
from alpha_engine.media_library import router as assets_router
from alpha_engine.recording import router as recording_router
from alpha_engine.providers.local_audio import LocalEngineUnavailable, synthesize_local, transcribe_local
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
app.include_router(operations_router)
app.include_router(assets_router)
app.include_router(recording_router)


class SpeechRequest(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    voice: str | None = Field(default=None, max_length=64)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "alpha", "version": __version__}


@app.get("/v1/capabilities")
def capabilities() -> dict:
    transcription_provider = settings.transcription_provider
    speech_provider = settings.speech_provider
    whisper_installed = find_spec("faster_whisper") is not None
    whisper_model_ready = Path(settings.local_whisper_model).expanduser().exists()
    piper_installed = find_spec("piper") is not None
    piper_model_ready = bool(settings.piper_model_path and Path(settings.piper_model_path).expanduser().is_file())
    transcription_available = (
        whisper_installed and whisper_model_ready if transcription_provider == "local" else bool(settings.openai_api_key)
    )
    speech_available = (
        piper_installed and piper_model_ready if speech_provider == "piper" else bool(settings.openai_api_key)
    )
    return {
        "service": "alpha",
        "version": __version__,
        "capabilities": {
            "audio.transcription": {
                "available": transcription_available,
                "provider": "faster-whisper" if transcription_provider == "local" else "openai",
                "model": settings.local_whisper_model if transcription_provider == "local" else settings.transcription_model,
                "status": "ready" if transcription_available else "not_configured",
            },
            "audio.speech": {
                "available": speech_available,
                "provider": "piper" if speech_provider == "piper" else "openai",
                "model": settings.piper_model_path if speech_provider == "piper" else settings.speech_model,
                "status": "ready" if speech_available else "not_configured",
            },
            "language.text": {"available": False, "status": "planned"},
        },
    }


@app.post("/v1/audio/transcriptions")
async def create_transcription(
    file: UploadFile = File(...),
    language: str | None = Form(default=None),
) -> dict:
    content = await file.read(100 * 1024 * 1024 + 1)
    if not content:
        raise HTTPException(status_code=400, detail={"code": "empty_audio", "message": "The uploaded audio file is empty."})
    if len(content) > 100 * 1024 * 1024:
        raise HTTPException(status_code=413, detail={"code": "audio_too_large", "message": "Maximum upload size is 100 MB."})
    try:
        if settings.transcription_provider == "local":
            result = transcribe_local(content, language)
        else:
            result = transcribe_audio(file.filename or "audio.bin", content, file.content_type, language)
    except LocalEngineUnavailable as exc:
        raise HTTPException(status_code=503, detail={"code": "local_engine_unavailable", "message": str(exc)}) from exc
    except ProviderNotConfigured:
        raise HTTPException(status_code=503, detail={"code": "provider_not_configured", "message": "Configure OPENAI_API_KEY or select a configured local provider."})
    except Exception as exc:
        raise HTTPException(status_code=502, detail={"code": "transcription_failed", "message": "The audio provider could not complete the transcription."}) from exc
    return result


@app.post("/v1/audio/speech")
def create_speech(request: SpeechRequest) -> Response:
    try:
        local_piper = settings.speech_provider == "piper"
        audio = synthesize_local(request.text) if local_piper else synthesize_speech(request.text, request.voice)
    except LocalEngineUnavailable as exc:
        raise HTTPException(status_code=503, detail={"code": "local_engine_unavailable", "message": str(exc)}) from exc
    except ProviderNotConfigured:
        raise HTTPException(status_code=503, detail={"code": "provider_not_configured", "message": "Configure OPENAI_API_KEY or select a configured local provider."})
    except Exception as exc:
        raise HTTPException(status_code=502, detail={"code": "speech_generation_failed", "message": "The audio provider could not generate speech."}) from exc
    extension = "wav" if settings.speech_provider == "piper" else "mp3"
    media_type = "audio/wav" if extension == "wav" else "audio/mpeg"
    return Response(content=audio, media_type=media_type, headers={"Content-Disposition": f'attachment; filename="alpha-speech.{extension}"'})
