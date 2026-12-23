"""ALPHA HTTP API with protected production endpoints and local-first audio providers."""

import asyncio
import secrets

from fastapi import Cookie, Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from importlib.util import find_spec
from pathlib import Path
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from alpha_engine import __version__
from alpha_engine.config import settings
from alpha_engine.operations import router as operations_router
from alpha_engine.media_library import router as assets_router
from alpha_engine.recording import router as recording_router
from alpha_engine.jobs import router as jobs_router
from alpha_engine.worker import start_worker, stop_worker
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


from contextlib import asynccontextmanager

_is_production = getattr(settings, "environment", "development") == "production"


@asynccontextmanager
async def _lifespan(application):
    start_worker()
    yield
    stop_worker()


app = FastAPI(
    title="ALPHA",
    description="Independent audio, speech, and language engine",
    version=__version__,
    docs_url=None if _is_production else "/docs",
    redoc_url=None,
    openapi_url=None if _is_production else "/openapi.json",
    lifespan=_lifespan,
)
app.include_router(operations_router, dependencies=[Depends(require_api_access)])
app.include_router(assets_router, dependencies=[Depends(require_api_access)])
app.include_router(recording_router, dependencies=[Depends(require_api_access)])
app.include_router(jobs_router, dependencies=[Depends(require_api_access)])


class SpeechRequest(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    voice: str | None = Field(default=None, max_length=64)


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
            "audio.diarization": {
                "available": True,
                "quality": "neural" if settings.huggingface_token else "heuristic",
                "status": "neural (pyannote)" if settings.huggingface_token else "heuristic (energy-based, low accuracy)",
                "note": "" if settings.huggingface_token else "Set HUGGINGFACE_TOKEN for high-quality neural diarization",
            },
            "audio.processing": {
                "available": True,
                "provider": "ffmpeg",
                "status": "ready",
            },
            "script.generation": {
                "available": bool(settings.openai_api_key),
                "provider": "openai",
                "status": "ready" if settings.openai_api_key else "requires OPENAI_API_KEY",
            },
            "language.text": {"available": False, "status": "planned"},
        },
        "cost_controls": {
            "max_concurrent_openai_jobs": settings.max_concurrent_openai_jobs,
            "monthly_budget_usd": settings.openai_monthly_budget_usd,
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


# ---------------------------------------------------------------------------
# Audio processing endpoint (FFmpeg-backed)
# ---------------------------------------------------------------------------

@app.post("/v1/audio/process", dependencies=[Depends(require_api_access)])
async def process_audio(
    file: UploadFile = File(...),
    normalize: bool = Form(default=True),
    remove_noise: bool = Form(default=False),
    remove_silence_gaps: bool = Form(default=False),
    target_lufs: float = Form(default=-16.0),
) -> Response:
    max_upload_bytes = getattr(settings, "max_upload_bytes", 25 * 1024 * 1024)
    content = await file.read(max_upload_bytes + 1)
    if not content:
        raise HTTPException(status_code=400, detail={"code": "empty_audio"})
    try:
        from alpha_engine.ffmpeg_engine import (
            normalize_loudness, reduce_noise, remove_silence, FFmpegUnavailable,
        )
    except ImportError:
        raise HTTPException(status_code=503, detail={"code": "ffmpeg_unavailable", "message": "FFmpeg not installed."})
    try:
        audio = content
        if remove_noise:
            audio = reduce_noise(audio)
        if remove_silence_gaps:
            audio = remove_silence(audio)
        if normalize:
            audio = normalize_loudness(audio, target_lufs)
    except FFmpegUnavailable as exc:
        raise HTTPException(status_code=503, detail={"code": "ffmpeg_unavailable", "message": str(exc)})
    except Exception as exc:
        raise HTTPException(status_code=502, detail={"code": "processing_failed", "message": str(exc)})
    return Response(
        content=audio, media_type="audio/mpeg",
        headers={"Content-Disposition": 'attachment; filename="processed.mp3"'},
    )


@app.post("/v1/audio/effects", dependencies=[Depends(require_api_access)])
async def apply_effects(
    file: UploadFile = File(...),
    eq_low_db: float = Form(default=0.0),
    eq_mid_db: float = Form(default=0.0),
    eq_high_db: float = Form(default=0.0),
    compress: bool = Form(default=False),
    compress_threshold_db: float = Form(default=-20.0),
    compress_ratio: float = Form(default=4.0),
    reverb: bool = Form(default=False),
    reverb_room: float = Form(default=0.5),
    reverb_wet: float = Form(default=0.3),
    gate: bool = Form(default=False),
    gate_threshold_db: float = Form(default=-40.0),
) -> Response:
    """Apply EQ, compression, reverb and noise gate."""
    max_upload_bytes = getattr(settings, "max_upload_bytes", 25 * 1024 * 1024)
    content = await file.read(max_upload_bytes + 1)
    if not content:
        raise HTTPException(status_code=400, detail={"code": "empty_audio"})
    try:
        from alpha_engine.ffmpeg_engine import (
            equalize, compress_dynamics, add_reverb, noise_gate, FFmpegUnavailable,
        )
    except ImportError:
        raise HTTPException(status_code=503, detail={"code": "ffmpeg_unavailable"})
    try:
        audio = content
        if any(abs(v) > 0.01 for v in [eq_low_db, eq_mid_db, eq_high_db]):
            audio = equalize(audio, eq_low_db, eq_mid_db, eq_high_db)
        if gate:
            audio = noise_gate(audio, gate_threshold_db)
        if compress:
            audio = compress_dynamics(audio, compress_threshold_db, compress_ratio)
        if reverb:
            audio = add_reverb(audio, reverb_room, reverb_wet)
    except FFmpegUnavailable as exc:
        raise HTTPException(status_code=503, detail={"code": "ffmpeg_unavailable", "message": str(exc)})
    except Exception as exc:
        raise HTTPException(status_code=502, detail={"code": "effects_failed", "message": str(exc)})
    return Response(
        content=audio, media_type="audio/wav",
        headers={"Content-Disposition": 'attachment; filename="processed.wav"'},
    )


# ---------------------------------------------------------------------------
# Speaker diarization (transcription + speaker labels)
# ---------------------------------------------------------------------------

@app.post("/v1/audio/diarize", dependencies=[Depends(require_api_access)])
async def diarize_audio(
    file: UploadFile = File(...),
    language: str = Form(default="he"),
    num_speakers: int | None = Form(default=None),
) -> dict:
    max_upload_bytes = getattr(settings, "max_upload_bytes", 25 * 1024 * 1024)
    content = await file.read(max_upload_bytes + 1)
    if not content:
        raise HTTPException(status_code=400, detail={"code": "empty_audio"})
    try:
        from alpha_engine.diarization import diarize, merge_transcript_with_speakers
    except ImportError as exc:
        raise HTTPException(status_code=503, detail={"code": "engine_unavailable", "message": str(exc)})
    try:
        transcription = transcribe_audio(
            file.filename or "audio.bin", content, file.content_type or "audio/mpeg", language,
        )
        speaker_segments = diarize(content, file.filename or "audio.bin", num_speakers)
        segments_with_speakers = merge_transcript_with_speakers(
            transcription.get("segments", []), speaker_segments,
        )
        return {**transcription, "segments": segments_with_speakers, "speakers": speaker_segments}
    except ProviderNotConfigured:
        raise HTTPException(status_code=503, detail={"code": "provider_not_configured"})
    except Exception as exc:
        raise HTTPException(status_code=502, detail={"code": "diarization_failed", "message": str(exc)})


# ---------------------------------------------------------------------------
# Subtitle generation
# ---------------------------------------------------------------------------

@app.post("/v1/audio/subtitles", dependencies=[Depends(require_api_access)])
async def generate_subtitles(
    file: UploadFile = File(...),
    format: str = Form(default="srt"),
    language: str = Form(default="he"),
) -> Response:
    if format not in ("srt", "vtt", "json"):
        raise HTTPException(status_code=422, detail={"code": "invalid_format"})
    max_upload_bytes = getattr(settings, "max_upload_bytes", 25 * 1024 * 1024)
    content = await file.read(max_upload_bytes + 1)
    if not content:
        raise HTTPException(status_code=400, detail={"code": "empty_audio"})
    try:
        from alpha_engine.subtitle import build_subtitles
        transcription = transcribe_audio(
            file.filename or "audio.bin", content, file.content_type or "audio/mpeg", language,
        )
        subtitles = build_subtitles(transcription.get("segments", []), format)
        media_types = {"srt": "text/plain", "vtt": "text/vtt", "json": "application/json"}
        return Response(
            content=subtitles.encode("utf-8"),
            media_type=media_types[format],
            headers={"Content-Disposition": f'attachment; filename="subtitles.{format}"'},
        )
    except ProviderNotConfigured:
        raise HTTPException(status_code=503, detail={"code": "provider_not_configured"})
    except Exception as exc:
        raise HTTPException(status_code=502, detail={"code": "subtitle_generation_failed", "message": str(exc)})


# ---------------------------------------------------------------------------
# Script generation
# ---------------------------------------------------------------------------

class ScriptRequest(BaseModel):
    type: str = Field(description="voiceover | podcast | radio | story | advertisement")
    topic: str = Field(min_length=2, max_length=1000)
    language: str = Field(default="he")
    duration_minutes: int = Field(default=5, ge=1, le=120)
    hosts: list[str] = Field(default_factory=list)
    guest: str | None = None
    genre: str = Field(default="drama")
    tone: str = Field(default="professional")
    audience: str = Field(default="כללי")


@app.post("/v1/scripts/generate", dependencies=[Depends(require_api_access)])
def generate_script(req: ScriptRequest) -> dict:
    try:
        from alpha_engine.script_engine import (
            write_voiceover, write_podcast_episode, write_radio_show,
            write_story, write_advertisement, ScriptEngineUnavailable,
        )
    except ImportError as exc:
        raise HTTPException(status_code=503, detail={"code": "engine_unavailable"}) from exc
    try:
        if req.type == "voiceover":
            script = write_voiceover(req.topic, req.duration_minutes * 60, req.language, req.tone)
        elif req.type == "podcast":
            script = write_podcast_episode(req.topic, req.hosts or ["מנחה"], req.duration_minutes, req.language, req.guest)
        elif req.type == "radio":
            script = write_radio_show(req.topic, req.hosts or ["מגיש"], req.duration_minutes, None, req.language)
        elif req.type == "story":
            script = write_story(req.topic, req.genre, req.duration_minutes, "קריין", req.language)
        elif req.type == "advertisement":
            script = write_advertisement(req.topic, req.audience, req.duration_minutes * 60, req.tone, req.language)
        else:
            raise HTTPException(status_code=422, detail={"code": "invalid_type", "message": f"Unknown script type: {req.type}"})
        return script.to_dict()
    except ScriptEngineUnavailable as exc:
        raise HTTPException(status_code=503, detail={"code": "script_engine_unavailable", "message": str(exc)})
    except Exception as exc:
        raise HTTPException(status_code=502, detail={"code": "script_generation_failed", "message": str(exc)})


# ---------------------------------------------------------------------------
# Hardware / system status
# ---------------------------------------------------------------------------

@app.get("/v1/system/hardware", dependencies=[Depends(require_api_access)])
def system_hardware() -> dict:
    try:
        from alpha_engine.hardware import detect, engine_status
        return {"hardware": detect(), "engines": engine_status()}
    except Exception as exc:
        return {"error": str(exc)}


@app.post("/v1/audio/analyze", dependencies=[Depends(require_api_access)])
async def analyze_audio(file: UploadFile = File(...)) -> dict:
    """Analyze audio: BPM, key, loudness, spectral features."""
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail={"code": "empty_file", "message": "הקובץ ריק."})
    try:
        from alpha_engine.analysis_engine import analyze
        result = analyze(content, filename=file.filename or "")
        return {"analysis": result.to_dict()}
    except Exception as exc:
        logger.warning("audio analysis failed: %s", exc)
        raise HTTPException(status_code=502, detail={"code": "analysis_failed", "message": str(exc)})


# ---------------------------------------------------------------------------
# STORY DAY — full production pipeline
# ---------------------------------------------------------------------------

class StoryDayRequest(BaseModel):
    premise: str = Field(description="רעיון הסיפור")
    genre: str = Field(default="drama", description="drama | comedy | horror | documentary | kids")
    duration_minutes: int = Field(default=5, ge=1, le=30)
    voice: str | None = Field(default=None)
    language: str = Field(default="he")
    subtitle_format: str | None = Field(default=None, description="srt | vtt | None")


@app.post("/v1/story/produce", dependencies=[Depends(require_api_access)])
async def produce_story_endpoint(req: StoryDayRequest) -> Response:
    """Full STORY DAY pipeline: write script → TTS → silence removal → normalize → subtitles."""
    try:
        from alpha_engine.story_day import produce_story, StoryDayError
        result: dict = await asyncio.get_event_loop().run_in_executor(
            None,
            lambda: produce_story(
                premise=req.premise,
                genre=req.genre,
                duration_minutes=req.duration_minutes,
                voice=req.voice,
                language=req.language,
                subtitle_format=req.subtitle_format,
            ),
        )
        audio: bytes = result["audio"]
        headers: dict[str, str] = {}
        if result.get("subtitles"):
            import base64
            headers["X-Subtitles-B64"] = base64.b64encode(result["subtitles"].encode()).decode()
            headers["X-Subtitle-Format"] = req.subtitle_format or "srt"
        headers["X-Script-Title"] = result.get("metadata", {}).get("title", "story")
        return Response(content=audio, media_type="audio/mpeg", headers=headers)
    except Exception as exc:
        code = "story_day_failed"
        if "ffmpeg" in str(exc).lower():
            code = "ffmpeg_unavailable"
        elif "openai" in str(exc).lower() or "api_key" in str(exc).lower():
            code = "openai_unavailable"
        raise HTTPException(status_code=503, detail={"code": code, "message": str(exc)})


# Serve the production-built React application from the same origin as the API.
_ui_dist = Path(__file__).resolve().parents[2] / "ui" / "dist"
if _ui_dist.is_dir():
    app.mount("/", StaticFiles(directory=str(_ui_dist), html=True), name="alpha-studio")
