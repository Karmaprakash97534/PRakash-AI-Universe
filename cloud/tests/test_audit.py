import pytest
from fastapi.testclient import TestClient

from control_plane import database
from control_plane.main import app, get_customer_id

client = TestClient(app)


@pytest.fixture(autouse=True)
def isolated_database(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DATABASE_PATH", str(tmp_path / "audit-test.db"))
    database.init_db()
    monkeypatch.setenv("PRAKASH_CLOUD_ADMIN_TOKEN", "audit-test-admin-secret")
    app.dependency_overrides.pop(get_customer_id, None)
    yield
    app.dependency_overrides.pop(get_customer_id, None)


def test_customer_key_lifecycle_is_audited_without_plaintext_keys():
    admin = {"X-Admin-Token": "audit-test-admin-secret"}
    provisioned = client.post(
        "/internal/v1/customers",
        headers=admin,
        json={"name": "Audit Tenant"},
    )
    assert provisioned.status_code == 201
    customer = provisioned.json()
    first_key = customer["api_key"]

    rotated = client.post(
        f"/internal/v1/customers/{customer['customer_id']}/rotate",
        headers=admin,
    )
    assert rotated.status_code == 200
    second_key = rotated.json()["api_key"]

    revoked = client.post(
        f"/internal/v1/customers/{customer['customer_id']}/revoke",
        headers=admin,
    )
    assert revoked.status_code == 200

    events = database.fetch_audit_events()
    assert [event["event_type"] for event in reversed(events)] == [
        "customer.provisioned",
        "customer.key_rotated",
        "customer.key_revoked",
    ]
    assert all(event["target_id"] == customer["customer_id"] for event in events)
    serialized_events = repr(events)
    assert first_key not in serialized_events
    assert second_key not in serialized_events


def test_failed_admin_authentication_does_not_create_audit_event():
    response = client.post(
        "/internal/v1/customers",
        headers={"X-Admin-Token": "wrong-secret"},
        json={"name": "Blocked Tenant"},
    )
    assert response.status_code == 401
    assert database.fetch_audit_events() == []


def test_deployment_lifecycle_is_audited_without_credentials(monkeypatch):
    monkeypatch.setenv("PRAKASH_CLOUD_WORKER_TOKEN", "audit-worker-secret")
    admin = {"X-Admin-Token": "audit-test-admin-secret"}
    provisioned = client.post(
        "/internal/v1/customers", headers=admin, json={"name": "Lifecycle Tenant"}
    )
    assert provisioned.status_code == 201
    customer = provisioned.json()
    api_headers = {"Authorization": "Bearer " + customer["api_key"]}
    created = client.post(
        "/api/v1/deployments",
        headers=api_headers,
        json={"project_name": "audit-app", "repository_url": "https://github.com/example/audit-app", "branch": "main"},
    )
    assert created.status_code == 202
    deployment_id = created.json()["id"]
    claimed = client.post(
        "/internal/v1/worker/claim",
        headers={"X-Worker-Token": "audit-worker-secret"},
        json={"worker_id": "audit-worker", "lease_seconds": 120},
    )
    assert claimed.status_code == 200
    finished = client.patch(
        f"/internal/v1/deployments/{deployment_id}/state",
        headers={"X-Worker-Token": "audit-worker-secret"},
        json={"worker_id": "audit-worker", "state": "live", "message": "Ready"},
    )
    assert finished.status_code == 200
    events = list(reversed(database.fetch_audit_events()))
    lifecycle = [event for event in events if event["target_id"] == deployment_id]
    assert [event["event_type"] for event in lifecycle] == [
        "deployment.created", "deployment.claimed", "deployment.live"
    ]
    assert lifecycle[0]["actor_id"] == customer["customer_id"]
    assert lifecycle[1]["actor_id"] == "audit-worker"
    serialized_events = repr(events)
    assert customer["api_key"] not in serialized_events
    assert "audit-worker-secret" not in serialized_events
