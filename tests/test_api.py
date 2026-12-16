from fastapi.testclient import TestClient

from nexus_verify import api
from nexus_verify.store import JobStore


def client_for(tmp_path, monkeypatch):
    monkeypatch.setattr(api, "store", JobStore(str(tmp_path / "test.db")))
    return TestClient(api.app)


def create_job(client, task_id="demo"):
    response = client.post("/jobs", json={
        "task_id": task_id,
        "revision": "abc123",
        "acceptance_criteria": ["tests pass"],
    })
    assert response.status_code == 200
    return response.json()["id"]


def test_job_read_endpoints_and_summary(tmp_path, monkeypatch):
    client = client_for(tmp_path, monkeypatch)
    job_id = create_job(client)

    evidence = client.get(f"/jobs/{job_id}/evidence")
    history = client.get(f"/jobs/{job_id}/history")
    summary = client.get("/summary")

    assert evidence.status_code == 200
    assert evidence.json()["evidence"] == []
    assert history.status_code == 200
    assert history.json()["history"][0]["event"] == "JOB_CREATED"
    assert summary.json()["total"] == 1
    assert summary.json()["by_status"]["PROPOSED"] == 1


def test_job_list_filter_and_pagination(tmp_path, monkeypatch):
    client = client_for(tmp_path, monkeypatch)
    create_job(client, "first")
    create_job(client, "second")

    page = client.get("/jobs?limit=1&offset=1")
    filtered = client.get("/jobs?status=PROPOSED")

    assert page.status_code == 200
    assert page.json()["total"] == 2
    assert len(page.json()["items"]) == 1
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 2


def test_read_endpoints_return_404_for_unknown_job(tmp_path, monkeypatch):
    client = client_for(tmp_path, monkeypatch)
    assert client.get("/jobs/missing/evidence").status_code == 404
    assert client.get("/jobs/missing/history").status_code == 404


def test_invalid_pagination_is_rejected(tmp_path, monkeypatch):
    client = client_for(tmp_path, monkeypatch)
    assert client.get("/jobs?limit=0").status_code == 422
    assert client.get("/jobs?limit=201").status_code == 422


def test_evidence_integrity_endpoint(tmp_path, monkeypatch):
    client = client_for(tmp_path, monkeypatch)
    job_id = create_job(client)
    response = client.post(f"/jobs/{job_id}/evidence", json={
        "kind": "pytest", "passed": True, "summary": "All tests passed",
        "revision": "abc123",
    })
    assert response.status_code == 200
    check = client.get(f"/jobs/{job_id}/evidence/verify")
    assert check.status_code == 200
    assert check.json()["valid"] is True
    assert check.json()["checked"] == 1
