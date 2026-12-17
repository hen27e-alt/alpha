"""ALPHA HTTP API with protected production endpoints and local-first audio providers."""

import secrets

from fastapi import Cookie, Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from importlib.util import find_spec
from pathlib import Path
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from fastapi.staticfiles import StaticFiles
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

_bearer = HTTPBearer(auto_error=False)


def require_api_access(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    alpha_session: str | None = Cookie(default=None),
) -> None:
    """Protect all production APIs with a constant-time checked bearer token.

    /health remains public for process monitoring. Development can run without
    a token; production fails closed if the token is not configured.
    """
    expected = getattr(settings, "api_token", "")
    environment = getattr(settings, "environment", "development")
    if not expected:
        if environment == "production":
            raise HTTPException(
                status_code=503,
                detail={"code": "api_auth_not_configured", "message": "ALPHA API authentication is not configured."},
            )
        return

    supplied = credentials.credentials if credentials else (alpha_session or "")
    if not secrets.compare_digest(supplied, expected):
        raise HTTPException(
            status_code=401,
            detail={"code": "unauthorized", "message": "A valid bearer token is required."},
            headers={"WWW-Authenticate": "Bearer"},
        )


_is_production = getattr(settings, "environment", "development") == "production"
app = FastAPI(
    title="ALPHA",
    description="Independent audio, speech, and language engine",
    version=__version__,
    docs_url=None if _is_production else "/docs",
    redoc_url=None,
    openapi_url=None if _is_production else "/openapi.json",
)
app.include_router(operations_router, dependencies=[Depends(require_api_access)])
app.include_router(assets_router, dependencies=[Depends(require_api_access)])
app.include_router(recording_router, dependencies=[Depends(require_api_access)])


class SpeechRequest(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    voice: str | None = Field(default=None, max_length=64)


class SessionRequest(BaseModel):
    token: str = Field(min_length=1, max_length=512)


class SessionRequest(BaseModel):
    token: str = Field(min_length=1, max_length=512)


@app.get("/auth/status")
def auth_status(alpha_session: str | None = Cookie(default=None)) -> dict:
    expected = getattr(settings, "api_token", "")
    environment = getattr(settings, "environment", "development")
    if not expected:
        return {
            "auth_required": environment == "production",
            "authenticated": environment != "production",
            "configuration_error": environment == "production",
        }
    authenticated = bool(alpha_session and secrets.compare_digest(alpha_session, expected))
    return {"auth_required": True, "authenticated": authenticated, "configuration_error": False}


@app.post("/auth/session")
def create_session(payload: SessionRequest, response: Response) -> dict:
    expected = getattr(settings, "api_token", "")
    environment = getattr(settings, "environment", "development")
    if not expected:
        if environment == "production":
            raise HTTPException(
                status_code=503,
                detail={"code": "api_auth_not_configured", "message": "ALPHA API authentication is not configured."},
            )
        return {"authenticated": True, "auth_required": False}
    if not secrets.compare_digest(payload.token, expected):
        raise HTTPException(
            status_code=401,
            detail={"code": "unauthorized", "message": "The access token is incorrect."},
        )
    response.set_cookie(
        key="alpha_session",
        value=expected,
        httponly=True,
        secure=environment == "production",
        samesite="strict",
        path="/",
        max_age=8 * 60 * 60,
    )
    return {"authenticated": True, "auth_required": True}


@app.post("/auth/logout")
def logout(response: Response) -> dict:
    response.delete_cookie(key="alpha_session", path="/", httponly=True, samesite="strict")
    return {"authenticated": False}


@app.get("/auth/status")
def auth_status(alpha_session: str | None = Cookie(default=None)) -> dict:
    expected = getattr(settings, "api_token", "")
    environment = getattr(settings, "environment", "development")
    if not expected:
        return {"auth_required": environment == "production", "authenticated": environment != "production", "configuration_error": environment == "production"}
    authenticated = bool(alpha_session and secrets.compare_digest(alpha_session, expected))
    return {"auth_required": True, "authenticated": authenticated, "configuration_error": False}


@app.post("/auth/session")
def create_session(payload: SessionRequest, response: Response) -> dict:
    expected = getattr(settings, "api_token", "")
    environment = getattr(settings, "environment", "development")
    if not expected:
        if environment == "production":
            raise HTTPException(status_code=503, detail={"code": "api_auth_not_configured", "message": "ALPHA API authentication is not configured."})
        return {"authenticated": True, "auth_required": False}
    if not secrets.compare_digest(payload.token, expected):
        raise HTTPException(status_code=401, detail={"code": "unauthorized", "message": "The access token is incorrect."})
    response.set_cookie(key="alpha_session", value=expected, httponly=True, secure=environment == "production", samesite="strict", path="/", max_age=8 * 60 * 60)
    return {"authenticated": True, "auth_required": True}


@app.post("/auth/logout")
def logout(response: Response) -> dict:
    response.delete_cookie(key="alpha_session", path="/", httponly=True, samesite="strict")
    return {"authenticated": False}


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "alpha", "version": __version__}


@app.get("/v1/capabilities", dependencies=[Depends(require_api_access)])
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


@app.post("/v1/audio/transcriptions", dependencies=[Depends(require_api_access)])
async def create_transcription(
    file: UploadFile = File(...),
    language: str | None = Form(default=None),
) -> dict:
    content_type = (file.content_type or "").lower()
    if not (content_type.startswith("audio/") or content_type == "application/octet-stream"):
        raise HTTPException(
            status_code=415,
            detail={"code": "unsupported_media_type", "message": "Upload an audio file."},
        )

    max_upload_bytes = getattr(settings, "max_upload_bytes", 25 * 1024 * 1024)
    content = await file.read(max_upload_bytes + 1)
    if not content:
        raise HTTPException(status_code=400, detail={"code": "empty_audio", "message": "The uploaded audio file is empty."})
    if len(content) > max_upload_bytes:
        raise HTTPException(
            status_code=413,
            detail={"code": "audio_too_large", "message": "The audio upload exceeds ALPHA_MAX_UPLOAD_BYTES."},
        )
    selected_language = (language or getattr(settings, "default_language", "he")).strip().lower()
    if not selected_language or len(selected_language) > 12:
        raise HTTPException(status_code=422, detail={"code": "invalid_language", "message": "Provide a valid language code."})
    try:
        if settings.transcription_provider == "local":
            result = transcribe_local(content, selected_language)
        else:
            result = transcribe_audio(file.filename or "audio.bin", content, content_type, selected_language)
    except LocalEngineUnavailable as exc:
        raise HTTPException(status_code=503, detail={"code": "local_engine_unavailable", "message": str(exc)}) from exc
    except ProviderNotConfigured:
        raise HTTPException(status_code=503, detail={"code": "provider_not_configured", "message": "Configure OPENAI_API_KEY or select a configured local provider."})
    except Exception as exc:
        raise HTTPException(status_code=502, detail={"code": "transcription_failed", "message": "The audio provider could not complete the transcription."}) from exc
    return {**result, "language": result.get("language") or selected_language}


@app.post("/v1/audio/speech", dependencies=[Depends(require_api_access)])
def create_speech(request: SpeechRequest) -> Response:
    if not request.text.strip():
        raise HTTPException(status_code=422, detail={"code": "empty_text", "message": "Text must contain non-whitespace characters."})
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


# Serve the production-built React application from the same origin as the API.
_ui_dist = Path(__file__).resolve().parents[2] / "ui" / "dist"
if _ui_dist.is_dir():
    app.mount("/", StaticFiles(directory=str(_ui_dist), html=True), name="alpha-studio")


# Serve the production-built React application from the same origin as the API.
_ui_dist = Path(__file__).resolve().parents[2] / "ui" / "dist"
if _ui_dist.is_dir():
    app.mount("/", StaticFiles(directory=str(_ui_dist), html=True), name="alpha-studio")
