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
    assert data["capabilities"]["audio.speech"]["provider"] == "blue_tts_local"
    assert data["capabilities"]["audio.speech"]["runtime"] == "local"
    assert data["capabilities"]["audio.voice_cloning"]["available"] is False
    assert data["capabilities"]["audio.emotion_control"]["available"] is False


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


def test_local_speech_request_uses_local_provider(monkeypatch):
    import alpha_engine.main as main

    calls = {}

    class FakeLocalProvider:
        def synthesize(self, text, **kwargs):
            calls["text"] = text
            calls["kwargs"] = kwargs
            return b"RIFF-local-wav"

    monkeypatch.setattr(main, "BlueTTSLocalProvider", FakeLocalProvider)
    response = client.post(
        "/v1/audio/speech",
        json={"text": "שלום, זאת בדיקת קריינות.", "voice": "noa", "language": "he", "speed": 1.0, "response_format": "wav"},
    )
    assert response.status_code == 200
    assert response.content == b"RIFF-local-wav"
    assert response.headers["content-type"].startswith("audio/wav")
    assert calls["kwargs"]["language"] == "he"
    assert calls["kwargs"]["voice"] == "noa"


def test_local_speech_does_not_fallback_to_cloud_when_unavailable(monkeypatch):
    import alpha_engine.main as main
    from alpha_engine.providers.blue_tts_local import LocalTTSUnavailable

    class OfflineProvider:
        def synthesize(self, *args, **kwargs):
            raise LocalTTSUnavailable("offline")

    monkeypatch.setattr(main, "BlueTTSLocalProvider", OfflineProvider)
    response = client.post("/v1/audio/speech", json={"text": "שלום"})
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "local_tts_unavailable"


def test_voice_catalog_uses_local_provider(monkeypatch):
    import alpha_engine.main as main

    class FakeLocalProvider:
        def list_voices(self):
            return {"voices": ["noa", "adam"]}

    monkeypatch.setattr(main, "BlueTTSLocalProvider", FakeLocalProvider)
    response = client.get("/v1/audio/voices")
    assert response.status_code == 200
    assert response.json()["catalog"]["voices"] == ["noa", "adam"]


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
            tts_provider="blue_tts_local",
        ),
    )
    response = client.get("/v1/capabilities")
    assert response.status_code == 401
    response = client.get(
        "/v1/capabilities",
        headers={"Authorization": "Bearer test-secret"},
    )
    assert response.status_code == 200



def test_voiceover_mastering_endpoint_returns_wav(monkeypatch):
    import alpha_engine.main as main

    monkeypatch.setattr(main, "master_voiceover_audio", lambda content: b"RIFF-mastered")
    response = client.post(
        "/v1/audio/voiceover/master",
        files={"file": ("narration.wav", b"raw-audio", "audio/wav")},
    )
    assert response.status_code == 200
    assert response.content == b"RIFF-mastered"
    assert response.headers["content-type"].startswith("audio/wav")


def test_voiceover_mastering_rejects_non_audio(monkeypatch):
    response = client.post(
        "/v1/audio/voiceover/master",
        files={"file": ("notes.txt", b"text", "text/plain")},
    )
    assert response.status_code == 415


def test_responses_include_server_request_id_and_security_headers():
    response = client.get("/health")
    request_id = response.headers.get("x-request-id", "")
    assert len(request_id) == 32
    assert all(character in "0123456789abcdef" for character in request_id)
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["referrer-policy"] == "no-referrer"
    assert response.headers["x-frame-options"] == "DENY"


def test_request_id_is_server_generated_not_client_controlled():
    response = client.get("/health", headers={"X-Request-ID": "attacker-controlled"})
    assert response.headers["x-request-id"] != "attacker-controlled"

