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
