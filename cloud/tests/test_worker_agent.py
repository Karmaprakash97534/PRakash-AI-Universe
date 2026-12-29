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
