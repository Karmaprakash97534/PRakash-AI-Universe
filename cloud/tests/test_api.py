from fastapi.testclient import TestClient

from control_plane.main import app, deployments

client = TestClient(app)


def setup_function():
    deployments.clear()


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_create_and_get_deployment():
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
