"""HTTP adapter for a local BlueTTS OpenAI-compatible server.

The model runs in a separate local process so API workers never load GPU/ONNX
weights. The adapter deliberately has no cloud fallback.
"""
from __future__ import annotations

import httpx

from alpha_engine.config import settings

class LocalTTSUnavailable(RuntimeError):
    """The configured local speech engine cannot be reached or is not ready."""

class LocalTTSRejected(RuntimeError):
    """The local speech engine rejected a synthesis request."""

class BlueTTSLocalProvider:
    name = "blue_tts_local"

    def __init__(self, base_url: str | None = None, api_key: str | None = None, timeout: float | None = None):
        self.base_url = (base_url or settings.local_tts_base_url).rstrip("/")
        self.api_key = settings.local_tts_api_key if api_key is None else api_key
        self.timeout = timeout or settings.local_tts_timeout_seconds

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    def synthesize(
        self,
        text: str,
        *,
        voice: str = "noa",
        language: str = "he",
        speed: float = 1.0,
        response_format: str = "wav",
    ) -> bytes:
        payload = {
            "model": "bluev3",
            "input": text,
            "voice": voice,
            "language": language,
            "speed": speed,
            "response_format": response_format,
        }
        try:
            response = httpx.post(
                f"{self.base_url}/audio/speech",
                json=payload,
                headers=self._headers(),
                timeout=self.timeout,
            )
        except httpx.HTTPError as exc:
            raise LocalTTSUnavailable("The local BlueTTS service is unavailable.") from exc
        if response.status_code >= 500:
            raise LocalTTSUnavailable(f"The local BlueTTS service returned {response.status_code}.")
        if response.status_code >= 400:
            raise LocalTTSRejected(f"The local BlueTTS service rejected the request ({response.status_code}).")
        if not response.content:
            raise LocalTTSUnavailable("The local BlueTTS service returned an empty audio response.")
        return response.content

    def list_voices(self) -> dict:
        try:
            response = httpx.get(
                f"{self.base_url}/audio/voices",
                headers=self._headers(),
                timeout=min(self.timeout, 15.0),
            )
        except httpx.HTTPError as exc:
            raise LocalTTSUnavailable("The local BlueTTS service is unavailable.") from exc
        if response.status_code >= 400:
            raise LocalTTSUnavailable(f"The local BlueTTS voice catalog returned {response.status_code}.")
        return response.json()
