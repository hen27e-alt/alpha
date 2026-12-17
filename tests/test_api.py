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
    data = response.json()["capabilities"]
    assert "audio.transcription" in data
    assert "audio.speech" in data
    assert data["language.text"]["available"] is False


def test_transcription_rejects_empty_upload():
    response = client.post(
        "/v1/audio/transcriptions",
        files={"file": ("empty.wav", b"", "audio/wav")},
    )
    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "empty_audio"


def test_capabilities_report_selected_provider_and_status():
    data = client.get("/v1/capabilities").json()["capabilities"]
    assert data["audio.transcription"]["provider"] in {"openai", "faster-whisper"}
    assert data["audio.speech"]["provider"] in {"openai", "piper"}
    assert data["audio.transcription"]["status"] in {"ready", "not_configured"}
    assert data["audio.speech"]["status"] in {"ready", "not_configured"}


def test_local_transcription_unavailable_returns_actionable_503(monkeypatch):
    from types import SimpleNamespace
    from alpha_engine import main

    def unavailable(*args, **kwargs):
        raise main.LocalEngineUnavailable("Install local transcription support.")

    monkeypatch.setattr(main, "settings", SimpleNamespace(transcription_provider="local"))
    monkeypatch.setattr(main, "transcribe_local", unavailable)
    response = client.post(
        "/v1/audio/transcriptions",
        files={"file": ("sample.wav", b"not-empty", "audio/wav")},
    )
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "local_engine_unavailable"


def test_local_whisper_requires_preinstalled_model_path(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from alpha_engine.providers import local_audio
    from alpha_engine.providers.local_audio import LocalEngineUnavailable, transcribe_local

    monkeypatch.setattr(local_audio, "settings", SimpleNamespace(
        local_whisper_model=str(tmp_path / "missing-model"),
        local_whisper_device="cuda",
        local_whisper_compute_type="float16",
    ))
    try:
        transcribe_local(b"sample audio bytes")
    except LocalEngineUnavailable as exc:
        assert "model not found" in str(exc)
    else:
        raise AssertionError("Missing local model should not trigger an implicit download.")


def test_local_capability_requires_both_runtime_and_model_path(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from alpha_engine import main

    monkeypatch.setattr(main, "settings", SimpleNamespace(
        transcription_provider="local",
        speech_provider="openai",
        local_whisper_model=str(tmp_path / "missing-model"),
        piper_model_path="",
        openai_api_key="",
        transcription_model="gpt-4o-mini-transcribe",
        speech_model="gpt-4o-mini-tts",
    ))
    response = client.get("/v1/capabilities")
    assert response.status_code == 200
    assert response.json()["capabilities"]["audio.transcription"]["available"] is False
    assert response.json()["capabilities"]["audio.transcription"]["status"] == "not_configured"



def test_production_api_fails_closed_without_token(monkeypatch):
    from types import SimpleNamespace
    from alpha_engine import main

    monkeypatch.setattr(main, "settings", SimpleNamespace(api_token="", environment="production"))
    response = client.get("/v1/capabilities")
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "api_auth_not_configured"


def test_bearer_token_protects_all_api_routers_but_not_health(monkeypatch, tmp_path):
    from types import SimpleNamespace
    from alpha_engine import main

    monkeypatch.setattr(main, "settings", SimpleNamespace(api_token="test-secret", environment="production"))
    monkeypatch.setenv("ALPHA_DATABASE_PATH", str(tmp_path / "alpha.db"))

    assert client.get("/health").status_code == 200
    assert client.get("/v1/capabilities").status_code == 401
    assert client.get("/v1/operations/departments").status_code == 401
    assert client.get("/v1/operations/departments", headers={"Authorization": "Bearer wrong"}).status_code == 401
    authorized = client.get("/v1/operations/departments", headers={"Authorization": "Bearer test-secret"})
    assert authorized.status_code == 200


def test_transcription_rejects_non_audio_upload():
    response = client.post(
        "/v1/audio/transcriptions",
        files={"file": ("notes.txt", b"not audio", "text/plain")},
    )
    assert response.status_code == 415
    assert response.json()["detail"]["code"] == "unsupported_media_type"


def test_transcription_enforces_configured_upload_limit(monkeypatch):
    from types import SimpleNamespace
    from alpha_engine import main

    monkeypatch.setattr(main, "settings", SimpleNamespace(
        api_token="",
        environment="development",
        max_upload_bytes=8,
        default_language="he",
    ))
    response = client.post(
        "/v1/audio/transcriptions",
        files={"file": ("sample.wav", b"x" * 9, "audio/wav")},
    )
    assert response.status_code == 413
    assert response.json()["detail"]["code"] == "audio_too_large"



def test_auth_session_cookie_unlocks_api_and_can_be_revoked(monkeypatch, tmp_path):
    from types import SimpleNamespace
    from alpha_engine import main

    monkeypatch.setattr(main, "settings", SimpleNamespace(api_token="session-secret", environment="production"))
    monkeypatch.setenv("ALPHA_DATABASE_PATH", str(tmp_path / "alpha.db"))

    assert client.get("/auth/status").json()["authenticated"] is False
    rejected = client.post("/auth/session", json={"token": "wrong"})
    assert rejected.status_code == 401

    accepted = client.post("/auth/session", json={"token": "session-secret"})
    assert accepted.status_code == 200
    assert accepted.json()["authenticated"] is True
    assert client.get("/auth/status").json()["authenticated"] is True
    assert client.get("/v1/operations/departments").status_code == 200

    client.post("/auth/logout")
    assert client.get("/auth/status").json()["authenticated"] is False
    assert client.get("/v1/operations/departments").status_code == 401



def test_auth_session_cookie_unlocks_api_and_can_be_revoked(monkeypatch, tmp_path):
    from types import SimpleNamespace
    from alpha_engine import main

    monkeypatch.setattr(main, "settings", SimpleNamespace(api_token="session-secret", environment="production"))
    monkeypatch.setenv("ALPHA_DATABASE_PATH", str(tmp_path / "alpha.db"))

    secure_client = TestClient(main.app, base_url="https://testserver")
    assert secure_client.get("/auth/status").json()["authenticated"] is False
    assert secure_client.post("/auth/session", json={"token": "wrong"}).status_code == 401
    accepted = secure_client.post("/auth/session", json={"token": "session-secret"})
    assert accepted.status_code == 200
    assert secure_client.get("/auth/status").json()["authenticated"] is True
    assert secure_client.get("/v1/operations/departments").status_code == 200

    secure_client.post("/auth/logout")
    assert secure_client.get("/auth/status").json()["authenticated"] is False
    assert secure_client.get("/v1/operations/departments").status_code == 401
