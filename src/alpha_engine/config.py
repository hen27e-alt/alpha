"""Environment-based configuration for ALPHA."""

from dataclasses import dataclass
import os

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    app_name: str = "ALPHA"
    environment: str = os.getenv("ALPHA_ENV", "development").strip().lower()
    log_level: str = os.getenv("ALPHA_LOG_LEVEL", "INFO").strip().upper()
    host: str = os.getenv("ALPHA_HOST", "127.0.0.1")
    port: int = int(os.getenv("ALPHA_PORT", "8101"))
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    api_token: str = os.getenv("ALPHA_API_TOKEN", "").strip()
    max_upload_bytes: int = int(os.getenv("ALPHA_MAX_UPLOAD_BYTES", str(25 * 1024 * 1024)))
    default_language: str = os.getenv("ALPHA_DEFAULT_LANGUAGE", "he").strip().lower()
    transcription_model: str = os.getenv("ALPHA_TRANSCRIPTION_MODEL", "gpt-4o-mini-transcribe")
    speech_model: str = os.getenv("ALPHA_SPEECH_MODEL", "gpt-4o-mini-tts")
    speech_voice: str = os.getenv("ALPHA_SPEECH_VOICE", "alloy")
    transcription_provider: str = os.getenv("ALPHA_TRANSCRIPTION_PROVIDER", "openai").lower()
    speech_provider: str = os.getenv("ALPHA_SPEECH_PROVIDER", "openai").lower()
    local_whisper_model: str = os.getenv("ALPHA_LOCAL_WHISPER_MODEL", "models/whisper-large-v3")
    local_whisper_device: str = os.getenv("ALPHA_LOCAL_WHISPER_DEVICE", "cuda")
    local_whisper_compute_type: str = os.getenv("ALPHA_LOCAL_WHISPER_COMPUTE_TYPE", "float16")
    piper_model_path: str = os.getenv("ALPHA_PIPER_MODEL", "")
    huggingface_token: str = os.getenv("HUGGINGFACE_TOKEN", "").strip()
    # Cost controls — prevent accidental OpenAI spend
    max_concurrent_openai_jobs: int = int(os.getenv("ALPHA_MAX_CONCURRENT_OPENAI_JOBS", "2"))
    openai_monthly_budget_usd: float = float(os.getenv("ALPHA_OPENAI_MONTHLY_BUDGET_USD", "0"))
    # Worker
    worker_max_concurrent: int = int(os.getenv("ALPHA_WORKER_MAX_CONCURRENT", "4"))
    worker_poll_interval: float = float(os.getenv("ALPHA_WORKER_POLL_INTERVAL", "2.0"))
    # Media storage
    media_root: str = os.getenv("ALPHA_MEDIA_ROOT", "media/assets")


settings = Settings()
