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
