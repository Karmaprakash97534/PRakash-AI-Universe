import pytest
from fastapi.testclient import TestClient

from control_plane import database
from control_plane.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def isolated_database(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DATABASE_PATH", str(tmp_path / "test.db"))
    database.init_db()


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_create_list_and_get_deployment():
    response = client.post(
        "/api/v1/deployments",
        json={
            "project_name": "demo-app",
            "repository_url": "https://github.com/example/demo-app",
            "branch": "main",
        },
    )
    assert response.status_code == 202
    created = response.json()
    assert created["state"] == "queued"

    detail = client.get(f"/api/v1/deployments/{created['id']}")
    assert detail.status_code == 200
    assert detail.json()["id"] == created["id"]

    listing = client.get("/api/v1/deployments")
    assert listing.status_code == 200
    assert len(listing.json()) == 1


def test_deployment_survives_database_reinitialization():
    response = client.post(
        "/api/v1/deployments",
        json={
            "project_name": "persist-app",
            "repository_url": "https://github.com/example/persist-app",
        },
    )
    deployment_id = response.json()["id"]

    # Reopening/initializing the database must not erase existing records.
    database.init_db()
    detail = client.get(f"/api/v1/deployments/{deployment_id}")
    assert detail.status_code == 200
    assert detail.json()["project_name"] == "persist-app"


def test_reject_non_github_repository():
    response = client.post(
        "/api/v1/deployments",
        json={
            "project_name": "demo-app",
            "repository_url": "https://gitlab.com/example/demo-app",
            "branch": "main",
        },
    )
    assert response.status_code == 422


def test_unknown_deployment_returns_404():
    response = client.get("/api/v1/deployments/not-a-real-id")
    assert response.status_code == 404
