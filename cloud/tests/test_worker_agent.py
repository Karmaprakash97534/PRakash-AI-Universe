import json
from urllib.error import HTTPError
from unittest.mock import patch

import pytest

from worker.agent import WorkerClient


def test_claim_sends_worker_identity_and_token():
    client = WorkerClient("http://localhost:8000/", "secret", "worker-test")
    expected = {"id": "deployment-1", "project_name": "demo"}

    class Response:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def read(self):
            return json.dumps(expected).encode()

    with patch("worker.agent.urllib.request.urlopen", return_value=Response()) as urlopen:
        result = client.claim(90)
    assert result == expected
    request = urlopen.call_args.args[0]
    assert request.full_url == "http://localhost:8000/internal/v1/worker/claim"
    assert request.get_header("X-worker-token") == "secret"
    assert json.loads(request.data) == {"worker_id": "worker-test", "lease_seconds": 90}


def test_claim_surfaces_control_plane_http_errors():
    client = WorkerClient("http://localhost:8000", "secret", "worker-test")
    error = HTTPError("http://localhost", 401, "Unauthorized", {}, None)
    with patch("worker.agent.urllib.request.urlopen", side_effect=error):
        with pytest.raises(RuntimeError, match="HTTP 401"):
            client.claim()


def test_node_heartbeat_sends_version_and_worker_identity():
    client = WorkerClient("http://localhost:8000", "secret", "worker-test")
    expected = {"worker_id": "worker-test", "version": "0.2.0", "status": "online"}

    class Response:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def read(self):
            return json.dumps(expected).encode()

    with patch("worker.agent.urllib.request.urlopen", return_value=Response()) as urlopen:
        result = client.heartbeat_node("0.2.0")
    assert result == expected
    request = urlopen.call_args.args[0]
    assert request.full_url == "http://localhost:8000/internal/v1/workers/heartbeat"
    assert json.loads(request.data) == {"worker_id": "worker-test", "version": "0.2.0"}



def test_worker_can_poll_cancellation_status():
    client = WorkerClient("http://localhost:8000", "secret", "worker-test")
    expected = {"deployment_id": "deployment-9", "cancellation_requested": True}

    class Response:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def read(self):
            return json.dumps(expected).encode()

    with patch("worker.agent.urllib.request.urlopen", return_value=Response()) as urlopen:
        result = client.cancellation_status("deployment-9")
    assert result == expected
    request = urlopen.call_args.args[0]
    assert request.get_method() == "GET"
    assert request.full_url.endswith("/cancellation?worker_id=worker-test")
    assert request.get_header("X-worker-token") == "secret"


def test_worker_acknowledges_cancellation_only_via_explicit_method():
    client = WorkerClient("http://localhost:8000", "secret", "worker-test")
    expected = {"id": "deployment-9", "state": "cancelled"}

    class Response:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def read(self):
            return json.dumps(expected).encode()

    with patch("worker.agent.urllib.request.urlopen", return_value=Response()) as urlopen:
        result = client.acknowledge_cancellation("deployment-9")
    assert result == expected
    request = urlopen.call_args.args[0]
    assert request.full_url.endswith("/cancellation/ack")
    assert json.loads(request.data) == {"worker_id": "worker-test"}
