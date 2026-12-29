import pytest
from fastapi.testclient import TestClient

from control_plane import database
from control_plane.main import app, get_customer_id

client = TestClient(app)


@pytest.fixture(autouse=True)
def isolated_database(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DATABASE_PATH", str(tmp_path / "test.db"))
    database.init_db()
    monkeypatch.delenv("PRAKASH_CLOUD_WORKER_TOKEN", raising=False)
    app.dependency_overrides[get_customer_id] = lambda: "test-customer"
    yield
    app.dependency_overrides.pop(get_customer_id, None)


def create_deployment():
    return client.post(
        "/api/v1/deployments",
        json={
            "project_name": "demo-app",
            "repository_url": "https://github.com/example/demo-app",
            "branch": "main",
        },
    ).json()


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
    created = create_deployment()
    database.init_db()
    detail = client.get(f"/api/v1/deployments/{created['id']}")
    assert detail.status_code == 200
    assert detail.json()["project_name"] == "demo-app"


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


def test_worker_state_update_requires_configuration():
    created = create_deployment()
    response = client.patch(
        f"/internal/v1/deployments/{created['id']}/state",
        json={"worker_id": "worker-a", "state": "building", "message": "Worker picked up job"},
    )
    assert response.status_code == 503


def test_worker_can_finish_its_claimed_deployment(monkeypatch):
    monkeypatch.setenv("PRAKASH_CLOUD_WORKER_TOKEN", "test-only-secret")
    created = create_deployment()
    client.post(
        "/internal/v1/worker/claim",
        headers={"X-Worker-Token": "test-only-secret"},
        json={"worker_id": "worker-a", "lease_seconds": 120},
    )
    response = client.patch(
        f"/internal/v1/deployments/{created['id']}/state",
        headers={"X-Worker-Token": "test-only-secret"},
        json={"worker_id": "worker-a", "state": "live", "message": "Deployment completed"},
    )
    assert response.status_code == 200
    assert response.json()["state"] == "live"


def test_worker_cannot_skip_building_state(monkeypatch):
    monkeypatch.setenv("PRAKASH_CLOUD_WORKER_TOKEN", "test-only-secret")
    created = create_deployment()
    response = client.patch(
        f"/internal/v1/deployments/{created['id']}/state",
        headers={"X-Worker-Token": "test-only-secret"},
        json={"worker_id": "worker-a", "state": "live", "message": "Pretend deployment succeeded"},
    )
    assert response.status_code == 409


def test_worker_rejects_invalid_token(monkeypatch):
    monkeypatch.setenv("PRAKASH_CLOUD_WORKER_TOKEN", "test-only-secret")
    created = create_deployment()
    response = client.patch(
        f"/internal/v1/deployments/{created['id']}/state",
        headers={"X-Worker-Token": "wrong-token"},
        json={"worker_id": "worker-a", "state": "building", "message": "Worker picked up job"},
    )
    assert response.status_code == 401


def test_worker_claims_oldest_queued_deployment(monkeypatch):
    monkeypatch.setenv("PRAKASH_CLOUD_WORKER_TOKEN", "test-only-secret")
    created = create_deployment()
    response = client.post(
        "/internal/v1/worker/claim",
        headers={"X-Worker-Token": "test-only-secret"},
        json={"worker_id": "worker-a", "lease_seconds": 120},
    )
    assert response.status_code == 200
    claimed = response.json()
    assert claimed["id"] == created["id"]
    assert claimed["state"] == "building"
    assert claimed["claimed_by"] == "worker-a"
    assert claimed["lease_expires_at"] is not None
    assert claimed["attempt_count"] == 1
    assert claimed["max_attempts"] == 3


def test_worker_claim_returns_null_when_queue_is_empty(monkeypatch):
    monkeypatch.setenv("PRAKASH_CLOUD_WORKER_TOKEN", "test-only-secret")
    response = client.post(
        "/internal/v1/worker/claim",
        headers={"X-Worker-Token": "test-only-secret"},
        json={"worker_id": "worker-a"},
    )
    assert response.status_code == 200
    assert response.json() is None


def test_worker_claim_requires_valid_token(monkeypatch):
    monkeypatch.setenv("PRAKASH_CLOUD_WORKER_TOKEN", "test-only-secret")
    response = client.post(
        "/internal/v1/worker/claim",
        headers={"X-Worker-Token": "bad-token"},
        json={"worker_id": "worker-a"},
    )
    assert response.status_code == 401


def test_worker_claim_validates_lease_bounds(monkeypatch):
    monkeypatch.setenv("PRAKASH_CLOUD_WORKER_TOKEN", "test-only-secret")
    response = client.post(
        "/internal/v1/worker/claim",
        headers={"X-Worker-Token": "test-only-secret"},
        json={"worker_id": "worker-a", "lease_seconds": 5},
    )
    assert response.status_code == 422


def test_worker_heartbeat_extends_owned_lease(monkeypatch):
    monkeypatch.setenv("PRAKASH_CLOUD_WORKER_TOKEN", "test-only-secret")
    created = create_deployment()
    claim = client.post(
        "/internal/v1/worker/claim",
        headers={"X-Worker-Token": "test-only-secret"},
        json={"worker_id": "worker-a", "lease_seconds": 60},
    )
    original_expiry = claim.json()["lease_expires_at"]
    response = client.post(
        f"/internal/v1/deployments/{created['id']}/heartbeat",
        headers={"X-Worker-Token": "test-only-secret"},
        json={"worker_id": "worker-a", "lease_seconds": 300},
    )
    assert response.status_code == 200
    assert response.json()["lease_expires_at"] > original_expiry


def test_worker_cannot_heartbeat_another_workers_lease(monkeypatch):
    monkeypatch.setenv("PRAKASH_CLOUD_WORKER_TOKEN", "test-only-secret")
    created = create_deployment()
    client.post(
        "/internal/v1/worker/claim",
        headers={"X-Worker-Token": "test-only-secret"},
        json={"worker_id": "worker-a", "lease_seconds": 60},
    )
    response = client.post(
        f"/internal/v1/deployments/{created['id']}/heartbeat",
        headers={"X-Worker-Token": "test-only-secret"},
        json={"worker_id": "worker-b", "lease_seconds": 60},
    )
    assert response.status_code == 409


def test_expired_worker_lease_is_requeued_and_reclaimed(monkeypatch):
    monkeypatch.setenv("PRAKASH_CLOUD_WORKER_TOKEN", "test-only-secret")
    created = create_deployment()
    client.post(
        "/internal/v1/worker/claim",
        headers={"X-Worker-Token": "test-only-secret"},
        json={"worker_id": "worker-a", "lease_seconds": 60},
    )
    with database.get_connection() as connection:
        connection.execute(
            "UPDATE deployments SET lease_expires_at = ? WHERE id = ?",
            ("2000-01-01T00:00:00+00:00", created["id"]),
        )
    response = client.post(
        "/internal/v1/worker/claim",
        headers={"X-Worker-Token": "test-only-secret"},
        json={"worker_id": "worker-b", "lease_seconds": 90},
    )
    assert response.status_code == 200
    assert response.json()["id"] == created["id"]
    assert response.json()["claimed_by"] == "worker-b"
    assert response.json()["state"] == "building"


def test_terminal_state_clears_worker_lease(monkeypatch):
    monkeypatch.setenv("PRAKASH_CLOUD_WORKER_TOKEN", "test-only-secret")
    created = create_deployment()
    client.post(
        "/internal/v1/worker/claim",
        headers={"X-Worker-Token": "test-only-secret"},
        json={"worker_id": "worker-a", "lease_seconds": 60},
    )
    response = client.patch(
        f"/internal/v1/deployments/{created['id']}/state",
        headers={"X-Worker-Token": "test-only-secret"},
        json={"worker_id": "worker-a", "state": "failed", "message": "Build failed safely."},
    )
    assert response.status_code == 200
    assert response.json()["claimed_by"] is None
    assert response.json()["lease_expires_at"] is None


def test_expired_claim_fails_after_maximum_attempts(monkeypatch):
    monkeypatch.setenv("PRAKASH_CLOUD_WORKER_TOKEN", "test-only-secret")
    created = create_deployment()
    first = client.post(
        "/internal/v1/worker/claim",
        headers={"X-Worker-Token": "test-only-secret"},
        json={"worker_id": "worker-a", "lease_seconds": 60},
    )
    assert first.json()["attempt_count"] == 1
    with database.get_connection() as connection:
        connection.execute(
            "UPDATE deployments SET attempt_count = 3, lease_expires_at = ? WHERE id = ?",
            ("2000-01-01T00:00:00+00:00", created["id"]),
        )
    response = client.post(
        "/internal/v1/worker/claim",
        headers={"X-Worker-Token": "test-only-secret"},
        json={"worker_id": "worker-b", "lease_seconds": 90},
    )
    assert response.status_code == 200
    assert response.json() is None
    detail = client.get(f"/api/v1/deployments/{created['id']}").json()
    assert detail["state"] == "failed"
    assert detail["claimed_by"] is None
    assert detail["lease_expires_at"] is None


def test_expired_claim_below_limit_is_requeued(monkeypatch):
    monkeypatch.setenv("PRAKASH_CLOUD_WORKER_TOKEN", "test-only-secret")
    created = create_deployment()
    client.post(
        "/internal/v1/worker/claim",
        headers={"X-Worker-Token": "test-only-secret"},
        json={"worker_id": "worker-a", "lease_seconds": 60},
    )
    with database.get_connection() as connection:
        connection.execute(
            "UPDATE deployments SET lease_expires_at = ? WHERE id = ?",
            ("2000-01-01T00:00:00+00:00", created["id"]),
        )
    response = client.post(
        "/internal/v1/worker/claim",
        headers={"X-Worker-Token": "test-only-secret"},
        json={"worker_id": "worker-b", "lease_seconds": 90},
    )
    assert response.json()["attempt_count"] == 2
    assert response.json()["claimed_by"] == "worker-b"


def test_worker_cannot_finish_another_workers_deployment(monkeypatch):
    monkeypatch.setenv("PRAKASH_CLOUD_WORKER_TOKEN", "test-only-secret")
    created = create_deployment()
    client.post(
        "/internal/v1/worker/claim",
        headers={"X-Worker-Token": "test-only-secret"},
        json={"worker_id": "worker-a", "lease_seconds": 120},
    )
    response = client.patch(
        f"/internal/v1/deployments/{created['id']}/state",
        headers={"X-Worker-Token": "test-only-secret"},
        json={"worker_id": "worker-b", "state": "failed", "message": "Unauthorized update"},
    )
    assert response.status_code == 409


def test_worker_cannot_mark_queued_deployment_as_building(monkeypatch):
    monkeypatch.setenv("PRAKASH_CLOUD_WORKER_TOKEN", "test-only-secret")
    created = create_deployment()
    response = client.patch(
        f"/internal/v1/deployments/{created['id']}/state",
        headers={"X-Worker-Token": "test-only-secret"},
        json={"worker_id": "worker-a", "state": "building", "message": "Bypass claim"},
    )
    assert response.status_code == 409


@pytest.mark.parametrize(
    "repository_url",
    [
        "http://github.com/example/demo-app",
        "https://user:password@github.com/example/demo-app",
        "https://github.com:8443/example/demo-app",
        "https://github.com/example/demo-app?download=1",
        "https://github.com/example/demo-app#readme",
        "https://github.com/example/demo-app/tree/main",
        "https://github.com/",
    ],
)
def test_rejects_unsafe_or_non_repository_github_urls(repository_url):
    response = client.post(
        "/api/v1/deployments",
        json={"project_name": "demo-app", "repository_url": repository_url, "branch": "main"},
    )
    assert response.status_code == 422


@pytest.mark.parametrize("branch", [" bad", "bad ", "feature//oops", "feature..oops", "bad\\nbranch", "release.lock"])
def test_rejects_invalid_git_branch_names(branch):
    response = client.post(
        "/api/v1/deployments",
        json={
            "project_name": "demo-app",
            "repository_url": "https://github.com/example/demo-app",
            "branch": branch,
        },
    )
    assert response.status_code == 422


def test_accepts_github_git_suffix():
    response = client.post(
        "/api/v1/deployments",
        json={
            "project_name": "demo-app",
            "repository_url": "https://github.com/example/demo-app.git",
            "branch": "feature/cloud-mvp",
        },
    )
    assert response.status_code == 202


def test_customer_api_requires_bearer_key_when_dependency_is_not_overridden():
    app.dependency_overrides.pop(get_customer_id, None)
    response = client.get("/api/v1/deployments")
    assert response.status_code == 401


def test_admin_can_provision_customer_and_key_is_hashed(monkeypatch):
    monkeypatch.setenv("PRAKASH_CLOUD_ADMIN_TOKEN", "admin-test-token")
    response = client.post(
        "/internal/v1/customers",
        headers={"X-Admin-Token": "admin-test-token"},
        json={"name": "Example Tenant"},
    )
    assert response.status_code == 201
    result = response.json()
    assert result["api_key"].startswith("pk_live_")
    digest = __import__("hashlib").sha256(result["api_key"].encode()).hexdigest()
    stored = database.find_active_customer_by_key_hash(digest)
    assert stored["id"] == result["customer_id"]
    assert result["api_key"] not in str(stored)


def test_customer_api_key_cannot_read_other_tenant_records():
    app.dependency_overrides[get_customer_id] = lambda: "tenant-a"
    created = create_deployment()
    app.dependency_overrides[get_customer_id] = lambda: "tenant-b"
    assert client.get(f"/api/v1/deployments/{created['id']}").status_code == 404
    assert client.get("/api/v1/deployments").json() == []


def test_real_customer_api_key_is_accepted_and_tenant_scoped(monkeypatch):
    monkeypatch.setenv("PRAKASH_CLOUD_ADMIN_TOKEN", "admin-test-token")
    app.dependency_overrides.pop(get_customer_id, None)
    customer = client.post(
        "/internal/v1/customers",
        headers={"X-Admin-Token": "admin-test-token"},
        json={"name": "API Key Tenant"},
    ).json()
    headers = {"Authorization": "Bearer " + customer["api_key"]}
    created = client.post(
        "/api/v1/deployments",
        headers=headers,
        json={
            "project_name": "tenant-app",
            "repository_url": "https://github.com/example/tenant-app",
            "branch": "main",
        },
    )
    assert created.status_code == 202
    assert created.json()["customer_id"] == customer["customer_id"]
    assert client.get("/api/v1/deployments", headers=headers).json()[0]["id"] == created.json()["id"]


def test_admin_can_revoke_customer_api_key(monkeypatch):
    import hashlib

    monkeypatch.setenv("PRAKASH_CLOUD_ADMIN_TOKEN", "admin-test-token")
    app.dependency_overrides.pop(get_customer_id, None)
    customer = client.post(
        "/internal/v1/customers",
        headers={"X-Admin-Token": "admin-test-token"},
        json={"name": "Revocation Tenant"},
    ).json()
    api_headers = {"Authorization": "Bearer " + customer["api_key"]}
    assert client.get("/api/v1/deployments", headers=api_headers).status_code == 200

    revoked = client.post(
        f"/internal/v1/customers/{customer['customer_id']}/revoke",
        headers={"X-Admin-Token": "admin-test-token"},
    )
    assert revoked.status_code == 200
    assert revoked.json()["active"] is False
    assert client.get("/api/v1/deployments", headers=api_headers).status_code == 401

    digest = hashlib.sha256(customer["api_key"].encode()).hexdigest()
    assert database.find_active_customer_by_key_hash(digest) is None


def test_customer_key_revocation_requires_admin_token(monkeypatch):
    monkeypatch.setenv("PRAKASH_CLOUD_ADMIN_TOKEN", "admin-test-token")
    response = client.post("/internal/v1/customers/not-a-customer/revoke")
    assert response.status_code == 401


def test_admin_can_rotate_customer_api_key(monkeypatch):
    monkeypatch.setenv("PRAKASH_CLOUD_ADMIN_TOKEN", "admin-test-token")
    app.dependency_overrides.pop(get_customer_id, None)
    customer = client.post(
        "/internal/v1/customers",
        headers={"X-Admin-Token": "admin-test-token"},
        json={"name": "Rotation Tenant"},
    ).json()
    old_headers = {"Authorization": "Bearer " + customer["api_key"]}
    assert client.get("/api/v1/deployments", headers=old_headers).status_code == 200

    rotated = client.post(
        f"/internal/v1/customers/{customer['customer_id']}/rotate",
        headers={"X-Admin-Token": "admin-test-token"},
    )
    assert rotated.status_code == 200
    new_key = rotated.json()["api_key"]
    assert new_key.startswith("pk_live_")
    assert new_key != customer["api_key"]

    assert client.get("/api/v1/deployments", headers=old_headers).status_code == 401
    new_headers = {"Authorization": "Bearer " + new_key}
    assert client.get("/api/v1/deployments", headers=new_headers).status_code == 200


def test_customer_key_rotation_requires_admin_token(monkeypatch):
    monkeypatch.setenv("PRAKASH_CLOUD_ADMIN_TOKEN", "admin-test-token")
    response = client.post("/internal/v1/customers/not-a-customer/rotate")
    assert response.status_code == 401


def test_customer_key_rotation_rejects_revoked_customer(monkeypatch):
    monkeypatch.setenv("PRAKASH_CLOUD_ADMIN_TOKEN", "admin-test-token")
    app.dependency_overrides.pop(get_customer_id, None)
    customer = client.post(
        "/internal/v1/customers",
        headers={"X-Admin-Token": "admin-test-token"},
        json={"name": "Revoked Rotation Tenant"},
    ).json()
    client.post(
        f"/internal/v1/customers/{customer['customer_id']}/revoke",
        headers={"X-Admin-Token": "admin-test-token"},
    )
    response = client.post(
        f"/internal/v1/customers/{customer['customer_id']}/rotate",
        headers={"X-Admin-Token": "admin-test-token"},
    )
    assert response.status_code == 404

def test_customer_active_deployment_quota_blocks_fourth_request(monkeypatch):
    monkeypatch.setenv("PRAKASH_CLOUD_MAX_ACTIVE_DEPLOYMENTS", "3")
    assert client.post("/api/v1/deployments", json={
        "project_name": "app-one",
        "repository_url": "https://github.com/example/app-one",
        "branch": "main",
    }).status_code == 202
    assert client.post("/api/v1/deployments", json={
        "project_name": "app-two",
        "repository_url": "https://github.com/example/app-two",
        "branch": "main",
    }).status_code == 202
    assert client.post("/api/v1/deployments", json={
        "project_name": "app-three",
        "repository_url": "https://github.com/example/app-three",
        "branch": "main",
    }).status_code == 202
    blocked = client.post("/api/v1/deployments", json={
        "project_name": "app-four",
        "repository_url": "https://github.com/example/app-four",
        "branch": "main",
    })
    assert blocked.status_code == 429
    assert len(client.get("/api/v1/deployments").json()) == 3


def test_terminal_deployment_releases_active_quota(monkeypatch):
    monkeypatch.setenv("PRAKASH_CLOUD_MAX_ACTIVE_DEPLOYMENTS", "1")
    created = create_deployment()
    monkeypatch.setenv("PRAKASH_CLOUD_WORKER_TOKEN", "quota-worker-secret")
    claim = client.post(
        "/internal/v1/worker/claim",
        headers={"X-Worker-Token": "quota-worker-secret"},
        json={"worker_id": "quota-worker", "lease_seconds": 60},
    )
    assert claim.status_code == 200
    finished = client.patch(
        f"/internal/v1/deployments/{created['id']}/state",
        headers={"X-Worker-Token": "quota-worker-secret"},
        json={"worker_id": "quota-worker", "state": "live", "message": "Completed"},
    )
    assert finished.status_code == 200
    assert client.post("/api/v1/deployments", json={
        "project_name": "next-app",
        "repository_url": "https://github.com/example/next-app",
        "branch": "main",
    }).status_code == 202


def test_deployment_quota_rejects_invalid_configuration(monkeypatch):
    monkeypatch.setenv("PRAKASH_CLOUD_MAX_ACTIVE_DEPLOYMENTS", "zero")
    response = client.post("/api/v1/deployments", json={
        "project_name": "quota-app",
        "repository_url": "https://github.com/example/quota-app",
        "branch": "main",
    })
    assert response.status_code == 503


def test_readiness_reports_database_available():
    response = client.get("/health/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ready", "database": "available"}


def test_readiness_returns_503_when_database_is_unavailable(monkeypatch):
    monkeypatch.setattr(database, "check_database", lambda: False)
    response = client.get("/health/ready")
    assert response.status_code == 503
    assert response.json()["detail"] == "Metadata database is unavailable."


def test_request_id_is_returned_and_logged(caplog):
    import logging

    with caplog.at_level(logging.INFO, logger="prakash_cloud.requests"):
        response = client.get("/health", headers={"X-Request-ID": "client-trace_123"})

    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == "client-trace_123"
    assert "request_completed" in caplog.text
    assert "request_id=client-trace_123" in caplog.text
    assert "status_code=200" in caplog.text


def test_invalid_request_id_is_replaced_with_safe_value():
    response = client.get("/health", headers={"X-Request-ID": "bad id\nforged"})
    request_id = response.headers["X-Request-ID"]
    assert response.status_code == 200
    assert 1 <= len(request_id) <= 64
    assert all(char.isalnum() or char in "._-" for char in request_id)


def test_worker_log_is_stored_and_customer_can_read_it(monkeypatch):
    monkeypatch.setenv("PRAKASH_CLOUD_WORKER_TOKEN", "logs-worker-secret")
    created = create_deployment()
    claimed = client.post(
        "/internal/v1/worker/claim",
        headers={"X-Worker-Token": "logs-worker-secret"},
        json={"worker_id": "logs-worker", "lease_seconds": 120},
    )
    assert claimed.status_code == 200
    posted = client.post(
        f"/internal/v1/deployments/{created['id']}/logs",
        headers={"X-Worker-Token": "logs-worker-secret"},
        json={"worker_id": "logs-worker", "level": "info", "message": "Build step started"},
    )
    assert posted.status_code == 201
    fetched = client.get(f"/api/v1/deployments/{created['id']}/logs")
    assert fetched.status_code == 200
    assert fetched.json()[0]["message"] == "Build step started"


def test_worker_cannot_append_log_without_own_active_lease(monkeypatch):
    monkeypatch.setenv("PRAKASH_CLOUD_WORKER_TOKEN", "logs-worker-secret")
    created = create_deployment()
    response = client.post(
        f"/internal/v1/deployments/{created['id']}/logs",
        headers={"X-Worker-Token": "logs-worker-secret"},
        json={"worker_id": "other-worker", "message": "forged log"},
    )
    assert response.status_code == 409


def test_customer_cannot_read_another_tenants_deployment_logs():
    created = create_deployment()
    app.dependency_overrides[get_customer_id] = lambda: "different-customer"
    response = client.get(f"/api/v1/deployments/{created['id']}/logs")
    assert response.status_code == 404


def test_deployment_log_validation_and_pagination(monkeypatch):
    monkeypatch.setenv("PRAKASH_CLOUD_WORKER_TOKEN", "logs-worker-secret")
    created = create_deployment()
    client.post(
        "/internal/v1/worker/claim",
        headers={"X-Worker-Token": "logs-worker-secret"},
        json={"worker_id": "logs-worker"},
    )
    for message in ("first", "second"):
        response = client.post(
            f"/internal/v1/deployments/{created['id']}/logs",
            headers={"X-Worker-Token": "logs-worker-secret"},
            json={"worker_id": "logs-worker", "message": message},
        )
        assert response.status_code == 201
    page = client.get(f"/api/v1/deployments/{created['id']}/logs?limit=1")
    assert [item["message"] for item in page.json()] == ["first"]
    next_page = client.get(
        f"/api/v1/deployments/{created['id']}/logs?after_id={page.json()[0]['id']}"
    )
    assert [item["message"] for item in next_page.json()] == ["second"]
    assert client.get(f"/api/v1/deployments/{created['id']}/logs?limit=201").status_code == 422


def test_worker_metrics_are_stored_and_customer_can_read_them(monkeypatch):
    monkeypatch.setenv("PRAKASH_CLOUD_WORKER_TOKEN", "metrics-worker-secret")
    created = create_deployment()
    claimed = client.post(
        "/internal/v1/worker/claim",
        headers={"X-Worker-Token": "metrics-worker-secret"},
        json={"worker_id": "metrics-worker", "lease_seconds": 120},
    )
    assert claimed.status_code == 200
    posted = client.post(
        f"/internal/v1/deployments/{created['id']}/metrics",
        headers={"X-Worker-Token": "metrics-worker-secret"},
        json={
            "worker_id": "metrics-worker", "cpu_percent": 37.5,
            "memory_used_bytes": 256000000, "memory_limit_bytes": 512000000,
            "build_duration_ms": 12500,
        },
    )
    assert posted.status_code == 201
    fetched = client.get(f"/api/v1/deployments/{created['id']}/metrics")
    assert fetched.status_code == 200
    assert fetched.json()[0]["cpu_percent"] == 37.5
    assert fetched.json()[0]["memory_used_bytes"] == 256000000


def test_worker_cannot_submit_metrics_without_own_active_lease(monkeypatch):
    monkeypatch.setenv("PRAKASH_CLOUD_WORKER_TOKEN", "metrics-worker-secret")
    created = create_deployment()
    response = client.post(
        f"/internal/v1/deployments/{created['id']}/metrics",
        headers={"X-Worker-Token": "metrics-worker-secret"},
        json={
            "worker_id": "other-worker", "cpu_percent": 10,
            "memory_used_bytes": 10, "memory_limit_bytes": 20,
            "build_duration_ms": 100,
        },
    )
    assert response.status_code == 409


def test_customer_cannot_read_another_tenants_metrics():
    created = create_deployment()
    app.dependency_overrides[get_customer_id] = lambda: "different-customer"
    response = client.get(f"/api/v1/deployments/{created['id']}/metrics")
    assert response.status_code == 404


def test_metrics_reject_out_of_range_values_and_limit():
    created = create_deployment()
    invalid = client.post(
        f"/internal/v1/deployments/{created['id']}/metrics",
        json={
            "worker_id": "metrics-worker", "cpu_percent": 120,
            "memory_used_bytes": -1, "memory_limit_bytes": 0,
            "build_duration_ms": 1,
        },
    )
    assert invalid.status_code == 422
    assert client.get(
        f"/api/v1/deployments/{created['id']}/metrics?limit=201"
    ).status_code == 422


def test_worker_node_heartbeat_registers_and_refreshes(monkeypatch):
    monkeypatch.setenv("PRAKASH_CLOUD_WORKER_TOKEN", "node-health-secret")
    response = client.post(
        "/internal/v1/workers/heartbeat",
        headers={"X-Worker-Token": "node-health-secret"},
        json={"worker_id": "builder-node-1", "version": "0.1.0"},
    )
    assert response.status_code == 200
    assert response.json()["status"] == "online"
    assert response.json()["worker_id"] == "builder-node-1"


def test_worker_node_status_requires_worker_token(monkeypatch):
    monkeypatch.setenv("PRAKASH_CLOUD_WORKER_TOKEN", "node-health-secret")
    response = client.get("/internal/v1/workers")
    assert response.status_code == 401


def test_worker_node_status_marks_stale_worker_offline(monkeypatch):
    from datetime import datetime, timedelta, timezone
    from control_plane import database

    monkeypatch.setenv("PRAKASH_CLOUD_WORKER_TOKEN", "node-health-secret")
    old_time = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat()
    database.record_worker_heartbeat("stale-node", "0.1.0", old_time)
    response = client.get(
        "/internal/v1/workers",
        headers={"X-Worker-Token": "node-health-secret"},
    )
    assert response.status_code == 200
    node = next(item for item in response.json() if item["worker_id"] == "stale-node")
    assert node["status"] == "offline"


def test_customer_can_cancel_queued_deployment_and_release_quota(monkeypatch):
    monkeypatch.setenv("PRAKASH_CLOUD_MAX_ACTIVE_DEPLOYMENTS", "1")
    created = create_deployment()
    cancelled = client.post(f"/api/v1/deployments/{created['id']}/cancel")
    assert cancelled.status_code == 200
    assert cancelled.json()["state"] == "cancelled"
    assert cancelled.json()["claimed_by"] is None
    assert client.post("/api/v1/deployments", json={
        "project_name": "after-cancel",
        "repository_url": "https://github.com/example/after-cancel",
        "branch": "main",
    }).status_code == 202


def test_customer_cannot_cancel_another_tenants_deployment():
    created = create_deployment()
    app.dependency_overrides[get_customer_id] = lambda: "other-tenant"
    assert client.post(f"/api/v1/deployments/{created['id']}/cancel").status_code == 404


def test_building_deployment_cancellation_is_acknowledged_by_lease_owner(monkeypatch):
    monkeypatch.setenv("PRAKASH_CLOUD_WORKER_TOKEN", "cancel-worker-secret")
    created = create_deployment()
    claimed = client.post(
        "/internal/v1/worker/claim",
        headers={"X-Worker-Token": "cancel-worker-secret"},
        json={"worker_id": "cancel-worker", "lease_seconds": 120},
    )
    assert claimed.status_code == 200
    requested = client.post(f"/api/v1/deployments/{created['id']}/cancel")
    assert requested.status_code == 200
    assert requested.json()["state"] == "building"
    status_response = client.get(
        f"/internal/v1/deployments/{created['id']}/cancellation?worker_id=cancel-worker",
        headers={"X-Worker-Token": "cancel-worker-secret"},
    )
    assert status_response.status_code == 200
    assert status_response.json()["cancellation_requested"] is True
    ack = client.post(
        f"/internal/v1/deployments/{created['id']}/cancellation/ack",
        headers={"X-Worker-Token": "cancel-worker-secret"},
        json={"worker_id": "cancel-worker"},
    )
    assert ack.status_code == 200
    assert ack.json()["state"] == "cancelled"


def test_worker_cannot_poll_or_acknowledge_another_workers_cancellation(monkeypatch):
    monkeypatch.setenv("PRAKASH_CLOUD_WORKER_TOKEN", "cancel-worker-secret")
    created = create_deployment()
    client.post(
        "/internal/v1/worker/claim",
        headers={"X-Worker-Token": "cancel-worker-secret"},
        json={"worker_id": "owner-worker", "lease_seconds": 120},
    )
    client.post(f"/api/v1/deployments/{created['id']}/cancel")
    wrong_poll = client.get(
        f"/internal/v1/deployments/{created['id']}/cancellation?worker_id=other-worker",
        headers={"X-Worker-Token": "cancel-worker-secret"},
    )
    assert wrong_poll.status_code == 409
    wrong_ack = client.post(
        f"/internal/v1/deployments/{created['id']}/cancellation/ack",
        headers={"X-Worker-Token": "cancel-worker-secret"},
        json={"worker_id": "other-worker"},
    )
    assert wrong_ack.status_code == 409
