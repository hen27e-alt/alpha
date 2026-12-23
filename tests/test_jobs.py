from fastapi.testclient import TestClient

from alpha_engine.main import app

client = TestClient(app)


def test_job_lifecycle_claim_progress_and_complete(tmp_path, monkeypatch):
    monkeypatch.setenv("ALPHA_DATABASE_PATH", str(tmp_path / "jobs.db"))
    created = client.post("/v1/jobs", json={
        "job_type": "audio.render",
        "payload": {"asset_id": "asset-1", "format": "wav"},
        "idempotency_key": "render-request-0001",
    })
    assert created.status_code == 202
    job = created.json()
    assert job["status"] == "queued"
    assert job["payload"]["asset_id"] == "asset-1"

    claim = client.post("/v1/jobs/claim-next")
    assert claim.status_code == 200
    assert claim.json()["job"]["id"] == job["id"]
    assert claim.json()["job"]["status"] == "running"
    assert claim.json()["job"]["attempt"] == 1

    progress = client.patch(f"/v1/jobs/{job['id']}/progress", json={"progress": 45, "message": "Rendering"})
    assert progress.status_code == 200
    assert progress.json()["progress"] == 45

    complete = client.post(f"/v1/jobs/{job['id']}/complete", json={"result": {"asset_id": "output-1"}})
    assert complete.status_code == 200
    stored = client.get(f"/v1/jobs/{job['id']}").json()
    assert stored["status"] == "completed"
    assert stored["result"] == {"asset_id": "output-1"}
    assert stored["progress"] == 100


def test_job_idempotency_reuses_existing_job(tmp_path, monkeypatch):
    monkeypatch.setenv("ALPHA_DATABASE_PATH", str(tmp_path / "jobs-idempotency.db"))
    payload = {"job_type": "audio.transcribe", "payload": {"asset_id": "a-1"}, "idempotency_key": "transcribe-request-01"}
    first = client.post("/v1/jobs", json=payload)
    second = client.post("/v1/jobs", json=payload)
    assert first.status_code == second.status_code == 202
    assert first.json()["id"] == second.json()["id"]
    assert second.json()["reused"] is True


def test_job_failure_retries_until_attempt_limit(tmp_path, monkeypatch):
    monkeypatch.setenv("ALPHA_DATABASE_PATH", str(tmp_path / "jobs-retry.db"))
    created = client.post("/v1/jobs", json={"job_type": "video.render", "max_attempts": 2})
    job_id = created.json()["id"]

    first_claim = client.post("/v1/jobs/claim-next").json()["job"]
    assert first_claim["id"] == job_id
    failed_once = client.post(f"/v1/jobs/{job_id}/fail", json={
        "error_code": "temporary_failure", "error_message": "Retry this job.", "retryable": True,
    })
    assert failed_once.json()["status"] == "queued"
    assert failed_once.json()["will_retry"] is True

    second_claim = client.post("/v1/jobs/claim-next").json()["job"]
    assert second_claim["attempt"] == 2
    failed_twice = client.post(f"/v1/jobs/{job_id}/fail", json={
        "error_code": "render_failed", "error_message": "Final failure.", "retryable": True,
    })
    assert failed_twice.json()["status"] == "failed"
    assert failed_twice.json()["will_retry"] is False


def test_job_cancel_and_invalid_transitions(tmp_path, monkeypatch):
    monkeypatch.setenv("ALPHA_DATABASE_PATH", str(tmp_path / "jobs-cancel.db"))
    created = client.post("/v1/jobs", json={"job_type": "audio.export"})
    job_id = created.json()["id"]
    cancelled = client.post(f"/v1/jobs/{job_id}/cancel")
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"
    assert client.post(f"/v1/jobs/{job_id}/complete", json={"result": {}}).status_code == 409
    assert client.post(f"/v1/jobs/{job_id}/cancel").status_code == 409


def test_job_list_filters_and_missing_job(tmp_path, monkeypatch):
    monkeypatch.setenv("ALPHA_DATABASE_PATH", str(tmp_path / "jobs-list.db"))
    client.post("/v1/jobs", json={"job_type": "audio.mix"})
    response = client.get("/v1/jobs?status=queued")
    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert client.get("/v1/jobs/missing-job").status_code == 404
    assert client.get("/v1/jobs?status=unknown").status_code == 422
