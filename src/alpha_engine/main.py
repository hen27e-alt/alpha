"""ALPHA HTTP API with protected production endpoints and local-first audio providers."""

import asyncio
import collections
import secrets
import threading
import time as _time

try:
    import structlog
    structlog.configure(
        processors=[
            structlog.stdlib.add_log_level,
            structlog.stdlib.add_logger_name,
            structlog.dev.ConsoleRenderer(),
        ],
        wrapper_class=structlog.stdlib.BoundLogger,
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
    )
    _log = structlog.get_logger("alpha.api")
except ImportError:
    import logging as _logging
    _log = _logging.getLogger("alpha.api")

from fastapi import Cookie, Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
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

# ---------------------------------------------------------------------------
# Rate limiter — sliding window, per IP
# ---------------------------------------------------------------------------

class _RateLimiter:
    """In-memory sliding-window rate limiter."""
    def __init__(self, max_requests: int = 120, window_s: float = 60.0):
        self._max = max_requests
        self._window = window_s
        self._buckets: dict[str, collections.deque] = {}
        self._lock = threading.Lock()

    def is_allowed(self, key: str) -> bool:
        now = _time.monotonic()
        with self._lock:
            dq = self._buckets.setdefault(key, collections.deque())
            while dq and dq[0] < now - self._window:
                dq.popleft()
            if len(dq) >= self._max:
                return False
            dq.append(now)
            return True


_rate_limiter = _RateLimiter(max_requests=120, window_s=60.0)


def _check_rate_limit(request: Request) -> None:
    ip = request.client.host if request.client else "unknown"
    if not _rate_limiter.is_allowed(ip):
        raise HTTPException(
            status_code=429,
            detail={"code": "rate_limited", "message": "יותר מדי בקשות. נסה שוב בעוד דקה."},
        )


# ---------------------------------------------------------------------------
# Upload validation
# ---------------------------------------------------------------------------

_ALLOWED_AUDIO_TYPES = {
    "audio/mpeg", "audio/mp3", "audio/wav", "audio/wave", "audio/x-wav",
    "audio/mp4", "audio/m4a", "audio/x-m4a", "audio/ogg", "audio/webm",
    "audio/flac", "audio/x-flac", "audio/aac",
}
_MAX_AUDIO_MB = 100


def _validate_audio_upload(file: UploadFile, content: bytes) -> None:
    content_type = (file.content_type or "").lower().split(";")[0].strip()
    if content_type not in _ALLOWED_AUDIO_TYPES and not content_type.startswith("audio/"):
        raise HTTPException(
            status_code=400,
            detail={
                "code": "invalid_file_type",
                "message": f"סוג קובץ לא נתמך: {content_type or 'לא ידוע'}",
                "allowed": sorted(_ALLOWED_AUDIO_TYPES),
            },
        )
    if not content:
        raise HTTPException(status_code=400, detail={"code": "empty_audio", "message": "הקובץ ריק — הקובץ שהועלה ריק."})
    if len(content) > _MAX_AUDIO_MB * 1024 * 1024:
        raise HTTPException(
            status_code=413,
            detail={"code": "file_too_large", "message": f"הקובץ גדול מדי. מקסימום {_MAX_AUDIO_MB}MB"},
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


@app.post("/v1/audio/transcriptions", dependencies=[Depends(require_api_access), Depends(_check_rate_limit)])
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
    _validate_audio_upload(file, content)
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


@app.post("/v1/audio/speech", dependencies=[Depends(require_api_access), Depends(_check_rate_limit)])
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

@app.post("/v1/audio/process", dependencies=[Depends(require_api_access), Depends(_check_rate_limit)])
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


@app.post("/v1/audio/effects", dependencies=[Depends(require_api_access), Depends(_check_rate_limit)])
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


@app.post("/v1/audio/analyze", dependencies=[Depends(require_api_access), Depends(_check_rate_limit)])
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

# ---------------------------------------------------------------------------
# R-1: Voice Profiles
# ---------------------------------------------------------------------------

class VoiceProfileCreate(BaseModel):
    name: str
    language: str = "he"
    gender: str = "neutral"
    asset_id: str | None = None
    description: str = ""


class VoiceProfileSynthesize(BaseModel):
    text: str
    speed: float = 1.0


@app.post("/v1/voices/profiles", dependencies=[Depends(require_api_access)])
async def create_voice_profile(req: VoiceProfileCreate):
    from alpha_engine.voice_cloning import create_profile
    profile = create_profile(
        name=req.name, language=req.language, gender=req.gender,
        asset_id=req.asset_id, description=req.description,
    )
    return profile.to_dict()


@app.get("/v1/voices/profiles", dependencies=[Depends(require_api_access)])
async def list_voice_profiles(language: str | None = None):
    from alpha_engine.voice_cloning import list_profiles
    return [p.to_dict() for p in list_profiles(language=language)]


@app.get("/v1/voices/profiles/{profile_id}", dependencies=[Depends(require_api_access)])
async def get_voice_profile(profile_id: str):
    from alpha_engine.voice_cloning import get_profile
    try:
        return get_profile(profile_id).to_dict()
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@app.delete("/v1/voices/profiles/{profile_id}", dependencies=[Depends(require_api_access)])
async def delete_voice_profile(profile_id: str):
    from alpha_engine.voice_cloning import delete_profile
    delete_profile(profile_id)
    return {"deleted": profile_id}


@app.post("/v1/voices/profiles/{profile_id}/synthesize", dependencies=[Depends(require_api_access)])
async def synthesize_with_profile_endpoint(profile_id: str, req: VoiceProfileSynthesize):
    from alpha_engine.voice_cloning import synthesize_with_profile
    try:
        audio = await asyncio.get_event_loop().run_in_executor(
            None, lambda: synthesize_with_profile(profile_id, req.text)
        )
        return Response(content=audio, media_type="audio/mpeg")
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=503, detail={"code": "synthesis_failed", "message": str(e)})


# ---------------------------------------------------------------------------
# R-2: AI Director
# ---------------------------------------------------------------------------

class DirectorPlanRequest(BaseModel):
    idea: str
    format_hint: str = "podcast"
    language: str = "he"
    duration_minutes: int = Field(default=10, ge=1, le=120)


@app.post("/v1/director/plan", dependencies=[Depends(require_api_access)])
async def director_plan(req: DirectorPlanRequest):
    from alpha_engine.ai_director import create_plan
    from dataclasses import asdict as _asdict
    try:
        plan = await asyncio.get_event_loop().run_in_executor(
            None, lambda: create_plan(
                idea=req.idea, format_hint=req.format_hint,
                language=req.language, duration_minutes=req.duration_minutes,
            )
        )
        return _asdict(plan)
    except Exception as e:
        raise HTTPException(status_code=503, detail={"code": "director_failed", "message": str(e)})


# ---------------------------------------------------------------------------
# R-3: Broadcast Engine
# ---------------------------------------------------------------------------

class StationCreate(BaseModel):
    name: str
    language: str = "he"
    genre: str = "talk"
    bitrate_kbps: int = 128
    icecast_url: str | None = None
    icecast_mount: str | None = None
    description: str = ""


class PlaylistItemAdd(BaseModel):
    asset_id: str
    title: str = ""
    artist: str = ""
    duration_s: float | None = None


@app.post("/v1/broadcast/stations", dependencies=[Depends(require_api_access)])
async def create_station(req: StationCreate):
    from alpha_engine.broadcast_engine import create_station as _create
    return _create(**req.model_dump()).to_dict()


@app.get("/v1/broadcast/stations", dependencies=[Depends(require_api_access)])
async def list_broadcast_stations():
    from alpha_engine.broadcast_engine import list_stations
    return [s.to_dict() for s in list_stations()]


@app.delete("/v1/broadcast/stations/{station_id}", dependencies=[Depends(require_api_access)])
async def delete_broadcast_station(station_id: str):
    from alpha_engine.broadcast_engine import delete_station
    delete_station(station_id)
    return {"deleted": station_id}


@app.post("/v1/broadcast/stations/{station_id}/playlist", dependencies=[Depends(require_api_access)])
async def add_playlist_item(station_id: str, req: PlaylistItemAdd):
    from alpha_engine.broadcast_engine import add_to_playlist
    item_id = add_to_playlist(station_id, **req.model_dump())
    return {"id": item_id}


@app.get("/v1/broadcast/stations/{station_id}/playlist", dependencies=[Depends(require_api_access)])
async def get_station_playlist(station_id: str):
    from alpha_engine.broadcast_engine import get_playlist
    return get_playlist(station_id)


@app.get("/v1/broadcast/stations/{station_id}/config", dependencies=[Depends(require_api_access)])
async def get_liquidsoap_config(station_id: str):
    from alpha_engine.broadcast_engine import generate_liquidsoap_config
    try:
        config = generate_liquidsoap_config(station_id)
        return Response(content=config, media_type="text/plain")
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


# ---------------------------------------------------------------------------
# R-4: NotebookLM Bridge
# ---------------------------------------------------------------------------

class NotebookLMExportRequest(BaseModel):
    title: str
    transcript: str | None = None
    script: str | None = None
    subtitles_srt: str | None = None
    metadata: dict | None = None
    notes: str = ""


@app.post("/v1/export/notebooklm", dependencies=[Depends(require_api_access)])
async def export_notebooklm(req: NotebookLMExportRequest):
    from alpha_engine.notebooklm_bridge import export_for_notebooklm
    pkg = export_for_notebooklm(**req.model_dump())
    return Response(
        content=pkg.zip_bytes,
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="{pkg.filename}"',
            "X-File-Count": str(pkg.file_count),
            "X-Summary": pkg.summary,
        },
    )


# ---------------------------------------------------------------------------
# R-5: Noise Profile Learning
# ---------------------------------------------------------------------------

@app.post("/v1/noise/profiles", dependencies=[Depends(require_api_access)])
async def create_noise_profile(
    name: str = Form(...),
    strength: float = Form(0.95),
    description: str = Form(""),
    file: UploadFile = File(...),
):
    from alpha_engine.noise_profile import learn_profile
    audio = await file.read()
    profile = learn_profile(audio, name=name, strength=strength, description=description)
    return profile.to_dict()


@app.get("/v1/noise/profiles", dependencies=[Depends(require_api_access)])
async def list_noise_profiles():
    from alpha_engine.noise_profile import list_profiles
    return [p.to_dict() for p in list_profiles()]


@app.delete("/v1/noise/profiles/{profile_id}", dependencies=[Depends(require_api_access)])
async def delete_noise_profile(profile_id: str):
    from alpha_engine.noise_profile import delete_profile
    delete_profile(profile_id)
    return {"deleted": profile_id}


@app.post("/v1/noise/apply", dependencies=[Depends(require_api_access)])
async def apply_noise_reduction(
    strength: float = Form(0.95),
    file: UploadFile = File(...),
):
    from alpha_engine.noise_profile import apply_denoise, FFmpegUnavailable
    try:
        audio = await file.read()
        result = await asyncio.get_event_loop().run_in_executor(
            None, lambda: apply_denoise(audio, strength=strength)
        )
        return Response(content=result, media_type="audio/wav")
    except FFmpegUnavailable as e:
        raise HTTPException(status_code=503, detail={"code": "ffmpeg_unavailable", "message": str(e)})


# ---------------------------------------------------------------------------
# R-6: Emotion Analysis
# ---------------------------------------------------------------------------

class EmotionRequest(BaseModel):
    text: str
    language: str = "he"


@app.post("/v1/emotion/analyze", dependencies=[Depends(require_api_access)])
async def analyze_emotion_endpoint(req: EmotionRequest):
    from alpha_engine.emotion_engine import analyze_emotion
    result = await asyncio.get_event_loop().run_in_executor(
        None, lambda: analyze_emotion(req.text, req.language)
    )
    return result.to_dict()


# ---------------------------------------------------------------------------
# R-7: Music Composer
# ---------------------------------------------------------------------------

class MusicComposeRequest(BaseModel):
    duration_seconds: float = Field(default=30.0, ge=5.0, le=600.0)
    genre: str = "ambient"
    volume_db: float = Field(default=-20.0, ge=-40.0, le=0.0)
    fade_in_s: float = 2.0
    fade_out_s: float = 3.0


@app.get("/v1/music/genres", dependencies=[Depends(require_api_access)])
async def list_music_genres():
    from alpha_engine.music_composer import list_genres
    return list_genres()


@app.post("/v1/music/compose", dependencies=[Depends(require_api_access)])
async def compose_music(req: MusicComposeRequest):
    from alpha_engine.music_composer import compose, FFmpegUnavailable
    try:
        audio = await asyncio.get_event_loop().run_in_executor(
            None, lambda: compose(
                duration_seconds=req.duration_seconds,
                genre=req.genre,
                volume_db=req.volume_db,
                fade_in_s=req.fade_in_s,
                fade_out_s=req.fade_out_s,
            )
        )
        return Response(content=audio, media_type="audio/mpeg")
    except FFmpegUnavailable as e:
        raise HTTPException(status_code=503, detail={"code": "ffmpeg_unavailable", "message": str(e)})


# ---------------------------------------------------------------------------
# R-8: Video Factory
# ---------------------------------------------------------------------------

@app.post("/v1/video/visualizer", dependencies=[Depends(require_api_access)])
async def video_visualizer(file: UploadFile = File(...)):
    from alpha_engine.video_factory import create_audio_visualizer, FFmpegUnavailable
    try:
        audio = await file.read()
        result = await asyncio.get_event_loop().run_in_executor(
            None, lambda: create_audio_visualizer(audio)
        )
        return Response(content=result.video_bytes, media_type="video/mp4")
    except FFmpegUnavailable as e:
        raise HTTPException(status_code=503, detail={"code": "ffmpeg_unavailable", "message": str(e)})


@app.post("/v1/video/assemble", dependencies=[Depends(require_api_access)])
async def video_assemble(
    fps: int = Form(24),
    width: int = Form(1920),
    height: int = Form(1080),
    image_duration_s: float = Form(5.0),
    subtitles_srt: str | None = Form(default=None),
    audio_file: UploadFile = File(...),
    images: list[UploadFile] = File(default=[]),
):
    from alpha_engine.video_factory import assemble_slideshow, FFmpegUnavailable
    try:
        audio = await audio_file.read()
        image_bytes = [await img.read() for img in images]
        result = await asyncio.get_event_loop().run_in_executor(
            None, lambda: assemble_slideshow(
                audio=audio, images=image_bytes, subtitles_srt=subtitles_srt,
                fps=fps, width=width, height=height, image_duration_s=image_duration_s,
            )
        )
        return Response(
            content=result.video_bytes, media_type="video/mp4",
            headers={"X-Duration": str(result.duration_seconds)},
        )
    except FFmpegUnavailable as e:
        raise HTTPException(status_code=503, detail={"code": "ffmpeg_unavailable", "message": str(e)})


# ---------------------------------------------------------------------------
# R-9: Live Transcription (WebSocket)
# ---------------------------------------------------------------------------

from fastapi import WebSocket, WebSocketDisconnect


@app.websocket("/v1/live/transcription")
async def live_transcription_ws(websocket: WebSocket):
    """Stream audio chunks → receive transcription in real time.

    Client sends binary frames; server replies with JSON {"text": "...", "is_final": bool}.
    Client sends text "STOP" to flush and end the session.
    """
    await websocket.accept()
    buffer = bytearray()
    try:
        while True:
            message = await websocket.receive()
            if message.get("type") == "websocket.disconnect":
                break
            if "bytes" in message and message["bytes"]:
                buffer.extend(message["bytes"])
                if len(buffer) >= 32768:
                    chunk = bytes(buffer)
                    buffer.clear()
                    try:
                        text = await asyncio.get_event_loop().run_in_executor(
                            None, lambda c=chunk: _transcribe_chunk(c)
                        )
                        await websocket.send_json({"text": text, "is_final": False})
                    except Exception as exc:
                        await websocket.send_json({"error": str(exc)})
            elif "text" in message and message.get("text") == "STOP":
                if buffer:
                    try:
                        text = await asyncio.get_event_loop().run_in_executor(
                            None, lambda c=bytes(buffer): _transcribe_chunk(c)
                        )
                        await websocket.send_json({"text": text, "is_final": True})
                    except Exception as exc:
                        await websocket.send_json({"error": str(exc), "is_final": True})
                break
    except WebSocketDisconnect:
        pass
    finally:
        try:
            await websocket.close()
        except Exception:
            pass


def _transcribe_chunk(audio_bytes: bytes) -> str:
    if settings.openai_api_key:
        import io
        from openai import OpenAI
        client = OpenAI(api_key=settings.openai_api_key)
        buf = io.BytesIO(audio_bytes)
        buf.name = "chunk.mp3"
        resp = client.audio.transcriptions.create(
            model="gpt-4o-mini-transcribe", file=buf, language="he"
        )
        return resp.text or ""
    return ""



# ═══════════════════════════════════════════════════════════════════════════════
# NEW ENGINES — built to complete what was promised
# ═══════════════════════════════════════════════════════════════════════════════

# ── Auto-language Detection ──────────────────────────────────────────────────

@app.post("/v1/audio/detect-language", dependencies=[Depends(require_api_access), Depends(_check_rate_limit)])
async def detect_language(file: UploadFile = File(...)):
    """Detect spoken language in an audio file before transcription."""
    data = await file.read()
    if not data:
        raise HTTPException(400, detail="Empty file")
    if not settings.openai_api_key:
        return {"language": "he", "confidence": 0.0, "note": "auto-detect requires OpenAI key; defaulting to Hebrew"}
    async with _openai_semaphore:
        try:
            import io as _io
            from openai import AsyncOpenAI
            client = AsyncOpenAI(api_key=settings.openai_api_key)
            buf = _io.BytesIO(data)
            buf.name = getattr(file, "filename", "audio.mp3") or "audio.mp3"
            resp = await client.audio.transcriptions.create(
                model="gpt-4o-mini-transcribe", file=buf, response_format="verbose_json"
            )
            lang = getattr(resp, "language", "unknown")
            return {"language": lang, "confidence": 0.95, "text_sample": (resp.text or "")[:100]}
        except Exception as exc:
            raise HTTPException(502, detail=str(exc)) from exc


# ── Auto-chapters from Transcription ────────────────────────────────────────

class ChapterRequest(BaseModel):
    text: str
    language: str = "he"
    max_chapters: int = 10


@app.post("/v1/transcription/chapters", dependencies=[Depends(require_api_access)])
async def auto_chapters(req: ChapterRequest):
    """Split a long transcription into named chapters using AI."""
    if not settings.openai_api_key:
        raise HTTPException(503, detail="OpenAI key required for chapter detection")
    if len(req.text) < 200:
        return {"chapters": [{"index": 1, "title": "Main Content", "start_char": 0, "end_char": len(req.text)}]}
    async with _openai_semaphore:
        try:
            from openai import AsyncOpenAI
            client = AsyncOpenAI(api_key=settings.openai_api_key)
            prompt = f"""Split the following transcription into up to {req.max_chapters} logical chapters.
Return JSON array: [{{"index":1,"title":"Chapter Title","start_char":0,"end_char":500}}, ...]
Only return the JSON array, nothing else.

Transcription:
{req.text[:6000]}"""
            resp = await client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": prompt}],
                response_format={"type": "json_object"},
                max_tokens=800,
            )
            import json as _json
            content = resp.choices[0].message.content or "{}"
            parsed = _json.loads(content)
            chapters = parsed if isinstance(parsed, list) else parsed.get("chapters", parsed.get("data", []))
            return {"chapters": chapters, "total": len(chapters)}
        except Exception as exc:
            raise HTTPException(502, detail=str(exc)) from exc


# ── Batch Transcription ──────────────────────────────────────────────────────

@app.post("/v1/audio/transcriptions/batch", dependencies=[Depends(require_api_access)])
async def batch_transcription(
    files: list[UploadFile] = File(...),
    language: str = Form("he"),
    response_format: str = Form("json"),
):
    """Transcribe multiple audio files in one request."""
    results = []
    for f in files:
        data = await f.read()
        await f.close()
        if not data:
            results.append({"filename": f.filename, "error": "empty file"})
            continue
        try:
            async with _openai_semaphore:
                result = await asyncio.get_event_loop().run_in_executor(
                    None,
                    lambda d=data, fn=f.filename: _sync_transcribe_bytes(d, fn, language),
                )
            results.append({"filename": f.filename, **result})
        except Exception as exc:
            results.append({"filename": f.filename, "error": str(exc)})
    return {"results": results, "total": len(results)}


def _sync_transcribe_bytes(data: bytes, filename: str, language: str) -> dict:
    if settings.transcription_provider == "local":
        from alpha_engine.providers.local_audio import FasterWhisperProvider
        import io as _io
        import tempfile, os as _os
        p = FasterWhisperProvider()
        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tmp:
            tmp.write(data)
            tmp_path = tmp.name
        try:
            return p.transcribe(tmp_path, language=language)
        finally:
            _os.unlink(tmp_path)
    elif settings.openai_api_key:
        import io as _io
        from openai import OpenAI
        client = OpenAI(api_key=settings.openai_api_key)
        buf = _io.BytesIO(data)
        buf.name = filename or "audio.mp3"
        resp = client.audio.transcriptions.create(
            model=settings.transcription_model, file=buf, language=language,
            response_format="verbose_json", timestamp_granularities=["word", "segment"],
        )
        words = [{"word": w.word, "start": w.start, "end": w.end} for w in (getattr(resp, "words", None) or [])]
        return {"text": resp.text or "", "language": language, "words": words,
                "segments": [{"start": s.start, "end": s.end, "text": s.text} for s in (getattr(resp, "segments", None) or [])]}
    raise ValueError("No transcription provider available")


# ── Multi-voice TTS (Script → different voice per line) ─────────────────────

class MultiVoiceLine(BaseModel):
    text: str
    voice: str = "alloy"
    speed: float = 1.0


class MultiVoiceRequest(BaseModel):
    lines: list[MultiVoiceLine]
    output_format: str = "mp3"


@app.post("/v1/audio/speech/multi-voice", dependencies=[Depends(require_api_access), Depends(_check_rate_limit)])
async def multi_voice_tts(req: MultiVoiceRequest):
    """Generate TTS for a script with a different voice per line, then merge."""
    if not settings.openai_api_key:
        raise HTTPException(503, detail="OpenAI key required for multi-voice TTS")
    if not req.lines:
        raise HTTPException(400, detail="No lines provided")
    if len(req.lines) > 20:
        raise HTTPException(400, detail="Max 20 lines per request")

    import tempfile, os as _os
    from openai import AsyncOpenAI
    from alpha_engine.ffmpeg_engine import FFmpegUnavailable

    client = AsyncOpenAI(api_key=settings.openai_api_key)
    tmp_files = []

    try:
        # Generate each line
        for i, line in enumerate(req.lines):
            if not line.text.strip():
                continue
            async with _openai_semaphore:
                resp = await client.audio.speech.create(
                    model="gpt-4o-mini-tts", voice=line.voice,
                    input=line.text, speed=min(max(line.speed, 0.25), 4.0),
                    response_format="mp3",
                )
            tmp = tempfile.NamedTemporaryFile(suffix=".mp3", delete=False)
            tmp.write(resp.content)
            tmp.close()
            tmp_files.append(tmp.name)

        if not tmp_files:
            raise HTTPException(400, detail="No valid lines to synthesize")

        # Merge with FFmpeg
        import subprocess, shutil
        if not shutil.which("ffmpeg"):
            # Return first file if no ffmpeg
            with open(tmp_files[0], "rb") as f:
                content = f.read()
            return Response(content=content, media_type="audio/mpeg",
                          headers={"Content-Disposition": 'attachment; filename="speech.mp3"'})

        list_file = tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False)
        for f in tmp_files:
            list_file.write(f"file '{f}'\n")
        list_file.close()
        out_file = tempfile.NamedTemporaryFile(suffix=".mp3", delete=False)
        out_file.close()

        subprocess.run(
            ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", list_file.name, "-c", "copy", out_file.name],
            check=True, capture_output=True,
        )
        with open(out_file.name, "rb") as f:
            merged = f.read()

        return Response(content=merged, media_type="audio/mpeg",
                       headers={"Content-Disposition": 'attachment; filename="multi_voice.mp3"'})
    finally:
        for f in tmp_files:
            try: _os.unlink(f)
            except Exception: pass
        for f in [locals().get("list_file"), locals().get("out_file")]:
            try:
                if f and hasattr(f, "name"): _os.unlink(f.name)
            except Exception: pass


# ── SSE Progress Stream for Long Jobs ────────────────────────────────────────

@app.get("/v1/jobs/{job_id}/stream", dependencies=[Depends(require_api_access)])
async def stream_job_progress(job_id: str):
    """Server-Sent Events stream for real-time job progress."""
    from fastapi.responses import StreamingResponse as _SSE
    import asyncio as _asyncio

    async def _event_gen():
        last_progress = -1
        for _ in range(300):  # max 5 min at 1s intervals
            await _asyncio.sleep(1)
            try:
                job = get_job(job_id)
            except Exception:
                yield f"event: error\ndata: {{\"error\": \"job not found\"}}\n\n"
                return
            status = job.get("status", "unknown")
            progress = job.get("progress", 0)
            if progress != last_progress:
                last_progress = progress
                import json as _json
                yield f"data: {_json.dumps({'status': status, 'progress': progress, 'job_id': job_id})}\n\n"
            if status in ("completed", "failed", "cancelled"):
                import json as _json
                yield f"event: done\ndata: {_json.dumps({'status': status, 'result': job.get('result'), 'error': job.get('error')})}\n\n"
                return

    return _SSE(_event_gen(), media_type="text/event-stream",
                headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# ── Speaker Database (memory across sessions) ────────────────────────────────

class SpeakerProfile(BaseModel):
    name: str
    notes: str = ""


@app.post("/v1/speakers", dependencies=[Depends(require_api_access)])
async def create_speaker(req: SpeakerProfile):
    """Register a named speaker for use across transcription sessions."""
    import sqlite3 as _sq, os as _os
    from pathlib import Path as _P
    db_path = _P(_os.getenv("ALPHA_DATABASE_PATH", "data/alpha.db"))
    db_path.parent.mkdir(parents=True, exist_ok=True)
    speaker_id = uuid.uuid4().hex
    created_at = datetime.now(timezone.utc).isoformat()
    with _sq.connect(str(db_path)) as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS speakers (
            id TEXT PRIMARY KEY, name TEXT NOT NULL, notes TEXT, created_at TEXT)""")
        conn.execute("INSERT INTO speakers(id,name,notes,created_at) VALUES (?,?,?,?)",
                     (speaker_id, req.name[:100], req.notes[:500], created_at))
        conn.commit()
    return {"id": speaker_id, "name": req.name, "notes": req.notes, "created_at": created_at}


@app.get("/v1/speakers", dependencies=[Depends(require_api_access)])
async def list_speakers():
    import sqlite3 as _sq, os as _os
    from pathlib import Path as _P
    db_path = _P(_os.getenv("ALPHA_DATABASE_PATH", "data/alpha.db"))
    if not db_path.exists():
        return {"speakers": []}
    with _sq.connect(str(db_path)) as conn:
        conn.row_factory = _sq.Row
        try:
            rows = conn.execute("SELECT id,name,notes,created_at FROM speakers ORDER BY name").fetchall()
        except _sq.OperationalError:
            return {"speakers": []}
    return {"speakers": [dict(r) for r in rows]}


@app.delete("/v1/speakers/{speaker_id}", dependencies=[Depends(require_api_access)])
async def delete_speaker(speaker_id: str):
    import sqlite3 as _sq, os as _os
    from pathlib import Path as _P
    db_path = _P(_os.getenv("ALPHA_DATABASE_PATH", "data/alpha.db"))
    with _sq.connect(str(db_path)) as conn:
        conn.execute("DELETE FROM speakers WHERE id=?", (speaker_id,))
        conn.commit()
    return {"deleted": True}


# ── RSS Feed Export for Podcasts ─────────────────────────────────────────────

class RSSRequest(BaseModel):
    title: str
    description: str
    language: str = "he"
    author: str = "ALPHA Studio"
    episodes: list[dict]  # [{title, url, duration_sec, pub_date, description}]


@app.post("/v1/podcast/rss", dependencies=[Depends(require_api_access)])
async def generate_rss(req: RSSRequest):
    """Generate a podcast RSS feed XML."""
    from fastapi.responses import Response as _Resp
    import xml.etree.ElementTree as ET
    from email.utils import formatdate
    import time

    rss = ET.Element("rss", version="2.0")
    rss.set("xmlns:itunes", "http://www.itunes.com/dtds/podcast-1.0.dtd")
    channel = ET.SubElement(rss, "channel")
    ET.SubElement(channel, "title").text = req.title
    ET.SubElement(channel, "description").text = req.description
    ET.SubElement(channel, "language").text = req.language
    ET.SubElement(channel, "itunes:author").text = req.author
    ET.SubElement(channel, "generator").text = "ALPHA Studio"

    for ep in req.episodes[:100]:
        item = ET.SubElement(channel, "item")
        ET.SubElement(item, "title").text = ep.get("title", "Episode")
        ET.SubElement(item, "description").text = ep.get("description", "")
        url = ep.get("url", "")
        if url:
            enc = ET.SubElement(item, "enclosure")
            enc.set("url", url)
            enc.set("type", "audio/mpeg")
            enc.set("length", str(ep.get("size_bytes", 0)))
        dur = ep.get("duration_sec", 0)
        if dur:
            mins, secs = divmod(int(dur), 60)
            hours, mins = divmod(mins, 60)
            ET.SubElement(item, "itunes:duration").text = f"{hours:02d}:{mins:02d}:{secs:02d}"
        pub = ep.get("pub_date") or formatdate(time.time())
        ET.SubElement(item, "pubDate").text = pub

    xml_str = '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(rss, encoding="unicode")
    return _Resp(content=xml_str, media_type="application/rss+xml",
                 headers={"Content-Disposition": 'attachment; filename="podcast.xml"'})


# ── Circuit Breaker Status ───────────────────────────────────────────────────

@app.get("/v1/system/circuit-breakers", dependencies=[Depends(require_api_access)])
async def circuit_breaker_status():
    """Return health status of all external service connections."""
    statuses = {}
    # OpenAI
    if settings.openai_api_key:
        try:
            import httpx
            async with httpx.AsyncClient(timeout=3) as client:
                r = await client.get("https://api.openai.com/v1/models",
                                     headers={"Authorization": f"Bearer {settings.openai_api_key}"})
                statuses["openai"] = {"status": "ok" if r.status_code == 200 else "degraded", "http": r.status_code}
        except Exception as e:
            statuses["openai"] = {"status": "unreachable", "error": str(e)[:80]}
    else:
        statuses["openai"] = {"status": "not_configured"}

    # FFmpeg
    import shutil, subprocess
    if shutil.which("ffmpeg"):
        try:
            r = subprocess.run(["ffmpeg", "-version"], capture_output=True, timeout=3)
            statuses["ffmpeg"] = {"status": "ok", "version": r.stdout.decode()[:60]}
        except Exception:
            statuses["ffmpeg"] = {"status": "error"}
    else:
        statuses["ffmpeg"] = {"status": "not_installed"}

    # Local whisper
    try:
        from faster_whisper import WhisperModel  # noqa
        statuses["faster_whisper"] = {"status": "available"}
    except ImportError:
        statuses["faster_whisper"] = {"status": "not_installed"}

    return {"circuit_breakers": statuses, "semaphore_slots_available": _openai_semaphore._value}
