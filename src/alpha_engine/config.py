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
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    api_token: str = os.getenv("ALPHA_API_TOKEN", "")
    max_upload_bytes: int = int(os.getenv("ALPHA_MAX_UPLOAD_BYTES", str(25 * 1024 * 1024)))
    default_language: str = os.getenv("ALPHA_DEFAULT_LANGUAGE", "he").strip().lower()
    transcription_model: str = os.getenv("ALPHA_TRANSCRIPTION_MODEL", "gpt-4o-mini-transcribe")
    speech_model: str = os.getenv("ALPHA_SPEECH_MODEL", "gpt-4o-mini-tts")
    speech_voice: str = os.getenv("ALPHA_SPEECH_VOICE", "alloy")
    # Local TTS is the default. No cloud fallback is performed when it is offline.
    tts_provider: str = os.getenv("ALPHA_TTS_PROVIDER", "blue_tts_local").strip().lower()
    local_tts_base_url: str = os.getenv("ALPHA_LOCAL_TTS_BASE_URL", "http://127.0.0.1:8200/v1").rstrip("/")
    local_tts_api_key: str = os.getenv("ALPHA_LOCAL_TTS_API_KEY", "")
    local_tts_timeout_seconds: float = float(os.getenv("ALPHA_LOCAL_TTS_TIMEOUT_SECONDS", "180"))

settings = Settings()
