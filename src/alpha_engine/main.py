"""ALPHA HTTP API."""
import secrets
from uuid import uuid4
from typing import Literal

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from starlette.middleware.base import BaseHTTPMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from alpha_engine import __version__
from alpha_engine.audio_processing import (
    AudioProcessingFailed,
    AudioProcessingUnavailable,
    ffmpeg_available,
    master_voiceover_audio,
)
from alpha_engine.config import settings
from alpha_engine.providers.blue_tts_local import (
    BlueTTSLocalProvider,
    LocalTTSRejected,
    LocalTTSUnavailable,
)
from alpha_engine.providers.openai_audio import ProviderNotConfigured, transcribe_audio

_bearer = HTTPBearer(auto_error=False)
_AUDIO_TYPES = {"application/octet-stream"}
_MAX_TEXT_LENGTH = 4000
_FORMATS = {"wav": "audio/wav", "mp3": "audio/mpeg", "opus": "audio/opus", "flac": "audio/flac"}

class RequestSafetyMiddleware(BaseHTTPMiddleware):
    """Attach a server-generated request ID and baseline security headers."""

    async def dispatch(self, request, call_next):
        request_id = uuid4().hex
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Cache-Control"] = "no-store"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Frame-Options"] = "DENY"
        return response


app = FastAPI(
    title="ALPHA",
    description="Independent local-first audio, speech, and language engine",
    version=__version__,
    docs_url="/docs" if settings.environment != "production" else None,
    redoc_url=None,
)

app.add_middleware(RequestSafetyMiddleware)


class SpeechRequest(BaseModel):
    text: str = Field(min_length=1, max_length=_MAX_TEXT_LENGTH)
    voice: str = Field(default="noa", min_length=1, max_length=64, pattern=r"^[a-zA-Z0-9_-]+$")
    language: str = Field(default="he", min_length=2, max_length=12)
    speed: float = Field(default=1.0, ge=0.5, le=2.0)
    response_format: Literal["wav", "mp3", "opus", "flac"] = "wav"


def require_api_access(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> None:
    """Require a constant-time checked bearer token when configured."""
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
    local_tts_selected = settings.tts_provider == "blue_tts_local"
    return {
        "service": "alpha",
        "version": __version__,
        "defaults": {"language": settings.default_language, "speech_provider": settings.tts_provider},
        "limits": {"max_upload_bytes": settings.max_upload_bytes},
        "capabilities": {
            "audio.transcription": {
                "available": bool(settings.openai_api_key),
                "provider": "openai",
                "mode": "optional_external",
            },
            "audio.speech": {
                "available": local_tts_selected,
                "provider": settings.tts_provider,
                "runtime": "local",
                "status": "configured_not_health_checked" if local_tts_selected else "not_configured",
            },
            "audio.voice_catalog": {"available": local_tts_selected, "provider": settings.tts_provider},
            "audio.voiceover_mastering": {"available": ffmpeg_available(), "engine": "ffmpeg", "profile": "voiceover_clean"},
            "audio.voice_cloning": {"available": False, "status": "planned_consent_workflow_required"},
            "audio.emotion_control": {"available": False, "status": "planned_model_evaluation_required"},
            "audio.voice_conversion": {"available": False, "status": "planned"},
            "audio.diarization": {"available": False, "status": "planned"},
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
        raise HTTPException(status_code=503, detail={"code": "provider_not_configured", "message": "The optional transcription provider is not configured."})
    except Exception as exc:
        raise HTTPException(status_code=502, detail={"code": "transcription_failed", "message": "The audio provider could not complete the transcription."}) from exc
    return {**result, "language": selected_language}


@app.get("/v1/audio/voices", dependencies=[Depends(require_api_access)])
def list_audio_voices() -> dict:
    if settings.tts_provider != "blue_tts_local":
        raise HTTPException(status_code=503, detail={"code": "local_tts_not_configured", "message": "The local speech provider is not configured."})
    try:
        voices = BlueTTSLocalProvider().list_voices()
    except LocalTTSUnavailable as exc:
        raise HTTPException(status_code=503, detail={"code": "local_tts_unavailable", "message": str(exc)}) from exc
    return {"provider": "blue_tts_local", "language_default": "he", "catalog": voices}


@app.post("/v1/audio/speech", dependencies=[Depends(require_api_access)])
def create_speech(request: SpeechRequest) -> Response:
    if not request.text.strip():
        raise HTTPException(status_code=422, detail={"code": "empty_text", "message": "Text must contain non-whitespace characters."})
    if settings.tts_provider != "blue_tts_local":
        raise HTTPException(status_code=503, detail={"code": "local_tts_not_configured", "message": "ALPHA is configured for local-first speech and has no automatic cloud fallback."})

    try:
        audio = BlueTTSLocalProvider().synthesize(
            request.text,
            voice=request.voice,
            language=request.language,
            speed=request.speed,
            response_format=request.response_format,
        )
    except LocalTTSUnavailable as exc:
        raise HTTPException(status_code=503, detail={"code": "local_tts_unavailable", "message": str(exc)}) from exc
    except LocalTTSRejected as exc:
        raise HTTPException(status_code=422, detail={"code": "local_tts_rejected", "message": str(exc)}) from exc

    media_type = _FORMATS[request.response_format]
    return Response(
        content=audio,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="alpha-speech.{request.response_format}"'},
    )


@app.post("/v1/audio/voiceover/master", dependencies=[Depends(require_api_access)])
async def master_voiceover(file: UploadFile = File(...)) -> Response:
    content_type = (file.content_type or "").lower()
    if not (content_type.startswith("audio/") or content_type == "application/octet-stream"):
        raise HTTPException(
            status_code=415,
            detail={"code": "unsupported_media_type", "message": "Upload an audio file."},
        )
    content = await file.read(settings.max_upload_bytes + 1)
    if not content:
        raise HTTPException(status_code=400, detail={"code": "empty_audio", "message": "The uploaded audio file is empty."})
    if len(content) > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail={"code": "audio_too_large", "message": "The audio upload exceeds ALPHA_MAX_UPLOAD_BYTES."})
    try:
        mastered = master_voiceover_audio(content)
    except AudioProcessingUnavailable as exc:
        raise HTTPException(status_code=503, detail={"code": "audio_processing_unavailable", "message": str(exc)}) from exc
    except AudioProcessingFailed as exc:
        raise HTTPException(status_code=422, detail={"code": "audio_processing_failed", "message": str(exc)}) from exc
    return Response(
        content=mastered,
        media_type="audio/wav",
        headers={"Content-Disposition": 'attachment; filename="alpha-voiceover-master.wav"'},
    )
