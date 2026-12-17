"""Environment-based configuration for ALPHA."""

from dataclasses import dataclass
import os

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    app_name: str = "ALPHA"
    environment: str = os.getenv("ALPHA_ENV", "development")
    log_level: str = os.getenv("ALPHA_LOG_LEVEL", "INFO")
    host: str = os.getenv("ALPHA_HOST", "127.0.0.1")
    port: int = int(os.getenv("ALPHA_PORT", "8101"))
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    transcription_model: str = os.getenv("ALPHA_TRANSCRIPTION_MODEL", "gpt-4o-mini-transcribe")
    speech_model: str = os.getenv("ALPHA_SPEECH_MODEL", "gpt-4o-mini-tts")
    speech_voice: str = os.getenv("ALPHA_SPEECH_VOICE", "alloy")


settings = Settings()
