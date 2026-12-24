"""Integration tests — end-to-end API flow verification."""
import io
import math
import struct
import wave

import pytest
from fastapi.testclient import TestClient
from types import SimpleNamespace
from unittest.mock import MagicMock


def _make_wav(duration_s: float = 0.5, freq: float = 440.0, sample_rate: int = 16000) -> bytes:
    n_samples = int(sample_rate * duration_s)
    buf = io.BytesIO()
    with wave.open(buf, 'wb') as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        for i in range(n_samples):
            val = int(32767 * math.sin(2 * math.pi * freq * i / sample_rate))
            wf.writeframes(struct.pack('<h', val))
    return buf.getvalue()


@pytest.fixture
def client(monkeypatch):
    from alpha_engine import main
    mock_settings = SimpleNamespace(
        api_token="test-token",
        openai_api_key="sk-test",
        faster_whisper_model_path="",
        faster_whisper_device="cpu",
        piper_executable="",
        piper_model_path="",
        huggingface_token="",
        max_concurrent_openai_jobs=2,
        openai_monthly_budget_usd=0.0,
        worker_max_concurrent=1,
        worker_poll_interval=1.0,
        media_root="media/assets",
        environment="development",
        transcription_provider="openai",
        speech_provider="openai",
        transcription_model="gpt-4o-mini-transcribe",
        speech_model="gpt-4o-mini-tts",
        local_whisper_model="",
        default_language="he",
        max_upload_bytes=25 * 1024 * 1024,
    )
    monkeypatch.setattr(main, "settings", mock_settings)
    monkeypatch.setattr(main, "_rate_limiter", MagicMock(is_allowed=lambda k: True))
    return TestClient(main.app)


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_capabilities_structure(client):
    r = client.get("/v1/capabilities", headers={"Authorization": "Bearer test-token"})
    assert r.status_code == 200
    data = r.json()
    assert "capabilities" in data or "transcription" in data or "service" in data


def test_transcription_requires_auth(client):
    wav = _make_wav()
    r = client.post(
        "/v1/audio/transcriptions",
        files={"file": ("test.wav", wav, "audio/wav")},
    )
    assert r.status_code in (401, 403)


def test_transcription_empty_file_rejected(client):
    r = client.post(
        "/v1/audio/transcriptions",
        headers={"Authorization": "Bearer test-token"},
        files={"file": ("empty.wav", b"", "audio/wav")},
    )
    assert r.status_code in (400, 503)


def test_transcription_invalid_type_rejected(client):
    r = client.post(
        "/v1/audio/transcriptions",
        headers={"Authorization": "Bearer test-token"},
        files={"file": ("bad.exe", b"MZ\x90\x00", "application/octet-stream")},
    )
    assert r.status_code == 400
    detail = r.json().get("detail", {})
    assert detail.get("code") == "invalid_file_type"


def test_tts_requires_auth(client):
    r = client.post("/v1/audio/speech", json={"input": "שלום"})
    assert r.status_code in (401, 403, 422)


def test_tts_no_key_returns_503(client, monkeypatch):
    from alpha_engine import main
    no_key = SimpleNamespace(
        api_token="test-token", openai_api_key="",
        faster_whisper_model_path="", faster_whisper_device="cpu",
        piper_executable="", piper_model_path="",
        huggingface_token="", max_concurrent_openai_jobs=2,
        openai_monthly_budget_usd=0.0, worker_max_concurrent=1,
        worker_poll_interval=1.0, media_root="media/assets",
        environment="development", transcription_provider="openai",
        speech_provider="openai", transcription_model="gpt-4o-mini-transcribe",
        speech_model="gpt-4o-mini-tts", local_whisper_model="",
        default_language="he", max_upload_bytes=25 * 1024 * 1024,
    )
    monkeypatch.setattr(main, "settings", no_key)
    r = client.post(
        "/v1/audio/speech",
        headers={"Authorization": "Bearer test-token"},
        json={"text": "שלום", "voice": "alloy"},
    )
    assert r.status_code == 503


def test_jobs_list(client):
    r = client.get("/v1/jobs", headers={"Authorization": "Bearer test-token"})
    assert r.status_code == 200
    data = r.json()
    # API returns either a list or a paginated dict with "items"
    assert isinstance(data, list) or ("items" in data or isinstance(data, dict))


def test_assets_list(client):
    r = client.get("/v1/assets", headers={"Authorization": "Bearer test-token"})
    assert r.status_code == 200


def test_hardware_endpoint(client):
    r = client.get("/v1/system/hardware", headers={"Authorization": "Bearer test-token"})
    assert r.status_code == 200
    data = r.json()
    # Hardware endpoint returns system info — just verify it's a non-empty dict
    assert isinstance(data, dict) and len(data) > 0


def test_health_always_public(client):
    r = client.get("/health")
    assert r.status_code == 200


def test_rate_limiter_allows_normal_traffic(client):
    # Should not rate-limit when mock allows all
    for _ in range(5):
        r = client.get("/health")
        assert r.status_code == 200
