from fastapi.testclient import TestClient

from alpha_engine.main import app

client = TestClient(app)


def test_asset_upload_list_download_and_delete(tmp_path, monkeypatch):
    monkeypatch.setenv("ALPHA_DATABASE_PATH", str(tmp_path / "alpha.db"))
    monkeypatch.setenv("ALPHA_MEDIA_ROOT", str(tmp_path / "assets"))

    uploaded = client.post(
        "/v1/assets",
        files={"file": ("voice take.wav", b"RIFF-test-audio", "audio/wav")},
    )
    assert uploaded.status_code == 201
    asset = uploaded.json()
    assert asset["filename"] == "voice take.wav"
    assert asset["size_bytes"] == len(b"RIFF-test-audio")
    assert len(asset["sha256"]) == 64

    listed = client.get("/v1/assets")
    assert listed.status_code == 200
    assert listed.json()[0]["id"] == asset["id"]

    downloaded = client.get(f"/v1/assets/{asset['id']}/download")
    assert downloaded.status_code == 200
    assert downloaded.content == b"RIFF-test-audio"

    deleted = client.delete(f"/v1/assets/{asset['id']}")
    assert deleted.status_code == 200
    assert deleted.json() == {"deleted": True}
    assert client.get(f"/v1/assets/{asset['id']}/download").status_code == 404


def test_asset_upload_rejects_unsupported_extension(tmp_path, monkeypatch):
    monkeypatch.setenv("ALPHA_DATABASE_PATH", str(tmp_path / "alpha.db"))
    monkeypatch.setenv("ALPHA_MEDIA_ROOT", str(tmp_path / "assets"))
    response = client.post("/v1/assets", files={"file": ("payload.exe", b"nope", "application/octet-stream")})
    assert response.status_code == 415
    assert response.json()["detail"]["code"] == "unsupported_media_type"


def test_asset_upload_rejects_empty_file(tmp_path, monkeypatch):
    monkeypatch.setenv("ALPHA_DATABASE_PATH", str(tmp_path / "alpha.db"))
    monkeypatch.setenv("ALPHA_MEDIA_ROOT", str(tmp_path / "assets"))
    response = client.post("/v1/assets", files={"file": ("empty.wav", b"", "audio/wav")})
    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "empty_asset"


def test_asset_delete_missing_returns_404(tmp_path, monkeypatch):
    monkeypatch.setenv("ALPHA_DATABASE_PATH", str(tmp_path / "alpha.db"))
    monkeypatch.setenv("ALPHA_MEDIA_ROOT", str(tmp_path / "assets"))
    response = client.delete("/v1/assets/not-a-real-id")
    assert response.status_code == 404


def test_asset_verify_detects_intact_and_corrupted_files(tmp_path, monkeypatch):
    monkeypatch.setenv("ALPHA_DATABASE_PATH", str(tmp_path / "verify.db"))
    monkeypatch.setenv("ALPHA_MEDIA_ROOT", str(tmp_path / "verify-assets"))
    uploaded = client.post(
        "/v1/assets",
        files={"file": ("voice.wav", b"RIFF-valid-test-data", "audio/wav")},
    )
    assert uploaded.status_code == 201
    asset_id = uploaded.json()["id"]

    intact = client.get(f"/v1/assets/{asset_id}/verify")
    assert intact.status_code == 200
    assert intact.json() == {"id": asset_id, "verified": True, "reason": None}

    asset_path = tmp_path / "verify-assets" / f"{asset_id}.wav"
    asset_path.write_bytes(b"tampered-audio")
    corrupted = client.get(f"/v1/assets/{asset_id}/verify")
    assert corrupted.status_code == 200
    assert corrupted.json() == {"id": asset_id, "verified": False, "reason": "checksum_mismatch"}


def test_asset_verify_reports_missing_file(tmp_path, monkeypatch):
    monkeypatch.setenv("ALPHA_DATABASE_PATH", str(tmp_path / "verify-missing.db"))
    monkeypatch.setenv("ALPHA_MEDIA_ROOT", str(tmp_path / "verify-missing-assets"))
    uploaded = client.post(
        "/v1/assets",
        files={"file": ("voice.wav", b"RIFF-valid-test-data", "audio/wav")},
    )
    asset_id = uploaded.json()["id"]
    (tmp_path / "verify-missing-assets" / f"{asset_id}.wav").unlink()

    response = client.get(f"/v1/assets/{asset_id}/verify")
    assert response.status_code == 200
    assert response.json() == {"id": asset_id, "verified": False, "reason": "file_missing"}
