"""Provider contracts for ALPHA audio engines."""
from typing import Protocol

class SpeechProvider(Protocol):
    name: str

    def synthesize(
        self,
        text: str,
        *,
        voice: str,
        language: str,
        speed: float,
        response_format: str,
    ) -> bytes:
        """Return encoded audio bytes or raise a provider-specific error."""
