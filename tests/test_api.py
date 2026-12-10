from types import SimpleNamespace

from fastapi.testclient import TestClient

from alpha_engine.main import app

client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["service"] == "alpha"


def test_capabilities_are_explicit():
    response = client.get("/v1/capabilities")
    assert response.status_code == 200
    data = response.json()
    assert data["defaults"]["language"] == "he"
    assert "audio.transcription" in data["capabilities"]
    assert "audio.speech" in data["capabilities"]
    assert data["capabilities"]["language.text"]["available"] is False


def test_transcription_rejects_empty_upload():
    response = client.post(
        "/v1/audio/transcriptions",
        files={"file": ("empty.wav", b"", "audio/wav")},
    )
    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "empty_audio"


def test_transcription_rejects_non_audio_upload():
    response = client.post(
        "/v1/audio/transcriptions",
        files={"file": ("notes.txt", b"not audio", "text/plain")},
    )
    assert response.status_code == 415
    assert response.json()["detail"]["code"] == "unsupported_media_type"


def test_transcription_requires_provider_configuration(monkeypatch):
    import alpha_engine.providers.openai_audio as provider

    monkeypatch.setattr(provider, "settings", SimpleNamespace(openai_api_key=""))
    response = client.post(
        "/v1/audio/transcriptions",
        files={"file": ("sample.wav", b"audio-data", "audio/wav")},
    )
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "provider_not_configured"


def test_protected_api_requires_bearer_token_when_configured(monkeypatch):
    import alpha_engine.main as main

    monkeypatch.setattr(
        main,
        "settings",
        SimpleNamespace(
            api_token="test-secret",
            openai_api_key="",
            default_language="he",
            max_upload_bytes=25 * 1024 * 1024,
        ),
    )
    response = client.get("/v1/capabilities")
    assert response.status_code == 401
    response = client.get(
        "/v1/capabilities",
        headers={"Authorization": "Bearer test-secret"},
    )
    assert response.status_code == 200
