from fastapi.testclient import TestClient

from alpha_engine.main import app

client = TestClient(app)


def test_recording_session_and_takes_lifecycle(tmp_path, monkeypatch):
    monkeypatch.setenv("ALPHA_DATABASE_PATH", str(tmp_path / "recording.db"))
    project = client.post("/v1/operations/projects", json={"name": "Hebrew campaign"})
    studio = client.post("/v1/operations/studios", json={"name": "Voice booth"})
    staff = client.post("/v1/operations/staff", json={"full_name": "Noa", "role": "Engineer"})
    session = client.post("/v1/recording-sessions", json={
        "title": "Narration session", "project_id": project.json()["id"],
        "studio_id": studio.json()["id"], "engineer_id": staff.json()["id"],
        "status": "in_progress", "started_at": "2026-12-12T09:00:00Z"
    })
    assert session.status_code == 201
    session_id = session.json()["id"]

    take_one = client.post(f"/v1/recording-sessions/{session_id}/takes", json={"notes": "First read"})
    take_two = client.post(f"/v1/recording-sessions/{session_id}/takes", json={"status": "review"})
    assert take_one.status_code == 201
    assert take_two.status_code == 201
    assert [take_one.json()["take_number"], take_two.json()["take_number"]] == [1, 2]

    updated = client.patch(f"/v1/recording-sessions/{session_id}/takes/{take_one.json()['id']}",
                           json={"values": {"status": "approved"}})
    assert updated.status_code == 200
    assert updated.json()["status"] == "approved"

    detail = client.get(f"/v1/recording-sessions/{session_id}")
    assert detail.status_code == 200
    assert len(detail.json()["takes"]) == 2

    assert client.delete(f"/v1/recording-sessions/{session_id}").json() == {"deleted": True}
    assert client.get("/v1/recording-sessions").json() == []
    assert client.delete(f"/v1/recording-sessions/{session_id}/takes/{take_one.json()['id']}").status_code == 404


def test_recording_session_validates_relations_and_time_range(tmp_path, monkeypatch):
    monkeypatch.setenv("ALPHA_DATABASE_PATH", str(tmp_path / "recording-invalid.db"))
    missing = client.post("/v1/recording-sessions", json={"title": "Invalid", "project_id": 900})
    assert missing.status_code == 409
    invalid_range = client.post("/v1/recording-sessions", json={
        "title": "Invalid time", "started_at": "2026-12-12T11:00:00Z",
        "ended_at": "2026-12-12T10:00:00Z"
    })
    assert invalid_range.status_code == 422
    assert invalid_range.json()["detail"]["code"] == "invalid_session_range"


def test_take_rejects_missing_session(tmp_path, monkeypatch):
    monkeypatch.setenv("ALPHA_DATABASE_PATH", str(tmp_path / "recording-missing.db"))
    response = client.post("/v1/recording-sessions/404/takes", json={})
    assert response.status_code == 404
