"""ALPHA HTTP API."""

import secrets

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from alpha_engine import __version__
from alpha_engine.config import settings
from alpha_engine.providers.openai_audio import (
    ProviderNotConfigured,
    synthesize_speech,
    transcribe_audio,
)

_bearer = HTTPBearer(auto_error=False)
_AUDIO_TYPES = {"application/octet-stream"}
_MAX_TEXT_LENGTH = 4000

app = FastAPI(
    title="ALPHA",
    description="Independent audio, speech, and language engine",
    version=__version__,
    docs_url="/docs" if settings.environment != "production" else None,
    redoc_url=None,
)


class SpeechRequest(BaseModel):
    text: str = Field(min_length=1, max_length=_MAX_TEXT_LENGTH)
    voice: str | None = Field(default=None, min_length=1, max_length=64)


def require_api_access(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> None:
    """Require a constant-time checked bearer token when configured.

    Local development can run without a token. Production fails closed if the
    server token is missing, rather than accidentally exposing the API.
    """
    expected = settings.api_token
    if not expected:
        if settings.environment == "production":
            raise HTTPException(
                status_code=503,
                detail={"code": "api_auth_not_configured", "message": "ALPHA API authentication is not configured."},
            )
        return

    supplied = credentials.credentials if credentials else ""
    if not secrets.compare_digest(supplied, expected):
        raise HTTPException(
            status_code=401,
            detail={"code": "unauthorized", "message": "A valid bearer token is required."},
            headers={"WWW-Authenticate": "Bearer"},
        )


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "alpha", "version": __version__}


@app.get("/v1/capabilities", dependencies=[Depends(require_api_access)])
def capabilities() -> dict:
    configured = bool(settings.openai_api_key)
    return {
        "service": "alpha",
        "version": __version__,
        "defaults": {"language": settings.default_language},
        "limits": {"max_upload_bytes": settings.max_upload_bytes},
        "capabilities": {
            "audio.transcription": {"available": configured, "provider": "openai"},
            "audio.speech": {"available": configured, "provider": "openai"},
            "language.text": {"available": False, "status": "planned"},
            "audio.diarization": {"available": False, "status": "planned"},
            "audio.voice_conversion": {"available": False, "status": "planned"},
        },
    }


@app.post("/v1/audio/transcriptions", dependencies=[Depends(require_api_access)])
async def create_transcription(
    file: UploadFile = File(...),
    language: str | None = Form(default=None),
) -> dict:
    content_type = (file.content_type or "").lower()
    if not (content_type.startswith("audio/") or content_type in _AUDIO_TYPES):
        raise HTTPException(
            status_code=415,
            detail={"code": "unsupported_media_type", "message": "Upload an audio file."},
        )

    content = await file.read(settings.max_upload_bytes + 1)
    if not content:
        raise HTTPException(status_code=400, detail={"code": "empty_audio", "message": "The uploaded audio file is empty."})
    if len(content) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=413,
            detail={"code": "audio_too_large", "message": "The audio upload exceeds ALPHA_MAX_UPLOAD_BYTES."},
        )

    selected_language = (language or settings.default_language).strip().lower()
    if not selected_language or len(selected_language) > 12:
        raise HTTPException(status_code=422, detail={"code": "invalid_language", "message": "Provide a valid language code."})

    try:
        result = transcribe_audio(
            file.filename or "audio.bin",
            content,
            content_type,
            selected_language,
        )
    except ProviderNotConfigured:
        raise HTTPException(status_code=503, detail={"code": "provider_not_configured", "message": "Configure OPENAI_API_KEY on the ALPHA server."})
    except Exception as exc:
        raise HTTPException(status_code=502, detail={"code": "transcription_failed", "message": "The audio provider could not complete the transcription."}) from exc
    return {**result, "language": selected_language}


@app.post("/v1/audio/speech", dependencies=[Depends(require_api_access)])
def create_speech(request: SpeechRequest) -> Response:
    if not request.text.strip():
        raise HTTPException(status_code=422, detail={"code": "empty_text", "message": "Text must contain non-whitespace characters."})
    try:
        audio = synthesize_speech(request.text, request.voice)
    except ProviderNotConfigured:
        raise HTTPException(status_code=503, detail={"code": "provider_not_configured", "message": "Configure OPENAI_API_KEY on the ALPHA server."})
    except Exception as exc:
        raise HTTPException(status_code=502, detail={"code": "speech_generation_failed", "message": "The audio provider could not generate speech."}) from exc
    return Response(
        content=audio,
        media_type="audio/mpeg",
        headers={"Content-Disposition": 'attachment; filename="alpha-speech.mp3"'},
    )
