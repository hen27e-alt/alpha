from fastapi.testclient import TestClient

from alpha_engine.main import app

client = TestClient(app)


def test_department_staff_studio_and_equipment_crud(tmp_path, monkeypatch):
    monkeypatch.setenv("ALPHA_DATABASE_PATH", str(tmp_path / "alpha-test.db"))

    department = client.post("/v1/operations/departments", json={"name": "Voice", "manager": "Dana"})
    assert department.status_code == 201
    department_id = department.json()["id"]

    staff = client.post("/v1/operations/staff", json={
        "full_name": "Noa Cohen", "role": "Voice Director", "department_id": department_id
    })
    assert staff.status_code == 201
    assert staff.json()["department_id"] == department_id

    studio = client.post("/v1/operations/studios", json={"name": "Studio A", "capacity": 3})
    assert studio.status_code == 201
    studio_id = studio.json()["id"]

    equipment = client.post("/v1/operations/equipment", json={
        "name": "Condenser Mic", "category": "microphone", "studio_id": studio_id, "asset_tag": "MIC-001"
    })
    assert equipment.status_code == 201
    assert equipment.json()["asset_tag"] == "MIC-001"

    listed = client.get("/v1/operations/staff")
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    patched = client.patch(f"/v1/operations/studios/{studio_id}", json={"values": {"location": "Room 2"}})
    assert patched.status_code == 200
    assert patched.json()["location"] == "Room 2"

    deleted = client.delete(f"/v1/operations/equipment/{equipment.json()['id']}")
    assert deleted.status_code == 200
    assert deleted.json() == {"deleted": True}


def test_booking_prevents_overlapping_studio_reservations(tmp_path, monkeypatch):
    monkeypatch.setenv("ALPHA_DATABASE_PATH", str(tmp_path / "bookings.db"))
    studio = client.post("/v1/operations/studios", json={"name": "Main Studio"})
    studio_id = studio.json()["id"]
    first = {
        "title": "Narration session", "studio_id": studio_id,
        "starts_at": "2026-12-14T10:00:00Z", "ends_at": "2026-12-14T11:00:00Z"
    }
    created = client.post("/v1/operations/bookings", json=first)
    assert created.status_code == 201

    overlap = {**first, "title": "Second session", "starts_at": "2026-12-14T10:30:00Z"}
    conflict = client.post("/v1/operations/bookings", json=overlap)
    assert conflict.status_code == 409
    assert conflict.json()["detail"]["code"] == "studio_conflict"

    adjacent = {**first, "title": "Next session", "starts_at": "2026-12-14T11:00:00Z", "ends_at": "2026-12-14T12:00:00Z"}
    assert client.post("/v1/operations/bookings", json=adjacent).status_code == 201


def test_booking_rejects_invalid_time_range(tmp_path, monkeypatch):
    monkeypatch.setenv("ALPHA_DATABASE_PATH", str(tmp_path / "invalid.db"))
    studio = client.post("/v1/operations/studios", json={"name": "Studio"})
    response = client.post("/v1/operations/bookings", json={
        "title": "Invalid", "studio_id": studio.json()["id"],
        "starts_at": "2026-12-14T12:00:00Z", "ends_at": "2026-12-14T11:00:00Z"
    })
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "invalid_booking_range"


def test_unknown_resource_record_returns_404(tmp_path, monkeypatch):
    monkeypatch.setenv("ALPHA_DATABASE_PATH", str(tmp_path / "missing.db"))
    response = client.patch("/v1/operations/departments/999", json={"values": {"name": "Missing"}})
    assert response.status_code == 404



def test_booking_compares_timestamps_across_timezones(tmp_path, monkeypatch):
    monkeypatch.setenv("ALPHA_DATABASE_PATH", str(tmp_path / "timezone.db"))
    studio = client.post("/v1/operations/studios", json={"name": "Timezone Studio"})
    studio_id = studio.json()["id"]
    first = client.post("/v1/operations/bookings", json={
        "title": "First", "studio_id": studio_id,
        "starts_at": "2026-12-14T10:00:00+02:00", "ends_at": "2026-12-14T11:00:00+02:00"
    })
    assert first.status_code == 201
    overlap = client.post("/v1/operations/bookings", json={
        "title": "Overlap", "studio_id": studio_id,
        "starts_at": "2026-12-14T08:30:00Z", "ends_at": "2026-12-14T09:30:00Z"
    })
    assert overlap.status_code == 409


def test_booking_requires_timezone(tmp_path, monkeypatch):
    monkeypatch.setenv("ALPHA_DATABASE_PATH", str(tmp_path / "timezone-required.db"))
    studio = client.post("/v1/operations/studios", json={"name": "Timezone Required"})
    response = client.post("/v1/operations/bookings", json={
        "title": "No timezone", "studio_id": studio.json()["id"],
        "starts_at": "2026-12-14T10:00:00", "ends_at": "2026-12-14T11:00:00"
    })
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "timezone_required"


def test_partial_booking_patch_does_not_change_end_time(tmp_path, monkeypatch):
    monkeypatch.setenv("ALPHA_DATABASE_PATH", str(tmp_path / "partial-patch.db"))
    studio = client.post("/v1/operations/studios", json={"name": "Patch Studio"})
    booking = client.post("/v1/operations/bookings", json={
        "title": "Original", "studio_id": studio.json()["id"],
        "starts_at": "2026-12-14T10:00:00Z", "ends_at": "2026-12-14T11:00:00Z"
    })
    response = client.patch(f"/v1/operations/bookings/{booking.json()['id']}", json={"values": {"title": "Renamed"}})
    assert response.status_code == 200
    assert response.json()["title"] == "Renamed"
    assert response.json()["ends_at"] == booking.json()["ends_at"]


def test_projects_and_tasks_crud_with_cascade(tmp_path, monkeypatch):
    monkeypatch.setenv("ALPHA_DATABASE_PATH", str(tmp_path / "projects.db"))
    staff = client.post("/v1/operations/staff", json={"full_name": "Maya", "role": "Producer"})
    project = client.post("/v1/operations/projects", json={"name": "Hebrew Audio Series", "client": "Studio"})
    assert project.status_code == 201
    task = client.post("/v1/operations/tasks", json={
        "project_id": project.json()["id"], "title": "Record episode 1",
        "assignee_id": staff.json()["id"], "priority": "high"
    })
    assert task.status_code == 201
    assert task.json()["assignee_id"] == staff.json()["id"]

    updated = client.patch(f"/v1/operations/tasks/{task.json()['id']}", json={"values": {"status": "done"}})
    assert updated.status_code == 200
    assert updated.json()["status"] == "done"

    deleted = client.delete(f"/v1/operations/projects/{project.json()['id']}")
    assert deleted.status_code == 200
    assert client.get("/v1/operations/tasks").json() == []
