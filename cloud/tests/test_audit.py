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
