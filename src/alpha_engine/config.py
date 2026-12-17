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


settings = Settings()
