import pytest

from worker.cancellation_lifecycle import handle_cancellation


class FakeClient:
    def __init__(self):
        self.acknowledged = False

    def cancellation_status(self, deployment_id):
        return {"deployment_id": deployment_id, "cancellation_requested": True}

    def acknowledge_cancellation(self, deployment_id):
        self.acknowledged = True
        return {"id": deployment_id, "state": "cancelled"}


class FakeRuntime:
    def __init__(self, stopped=True, cleanup_error=False):
        self.stopped = stopped
        self.cleanup_error = cleanup_error
        self.events = []

    def terminate(self, deployment_id):
        self.events.append("terminate")

    def wait_stopped(self, deployment_id, timeout_seconds):
        self.events.append("wait")
        return self.stopped

    def cleanup_workspace(self, deployment_id):
        self.events.append("cleanup")
        if self.cleanup_error:
            raise OSError("cleanup failed")


def test_cancellation_orders_termination_cleanup_before_acknowledgement():
    client = FakeClient()
    runtime = FakeRuntime()
    result = handle_cancellation(client, "deployment-1", runtime)
    assert result["status"] == "acknowledged"
    assert runtime.events == ["terminate", "wait", "cleanup"]
    assert client.acknowledged is True


def test_cancellation_is_not_acknowledged_when_runtime_does_not_stop():
    client = FakeClient()
    runtime = FakeRuntime(stopped=False)
    with pytest.raises(TimeoutError):
        handle_cancellation(client, "deployment-1", runtime)
    assert runtime.events == ["terminate", "wait"]
    assert client.acknowledged is False


def test_cancellation_is_not_acknowledged_when_workspace_cleanup_fails():
    client = FakeClient()
    runtime = FakeRuntime(cleanup_error=True)
    with pytest.raises(OSError, match="cleanup failed"):
        handle_cancellation(client, "deployment-1", runtime)
    assert runtime.events == ["terminate", "wait", "cleanup"]
    assert client.acknowledged is False


def test_no_cancellation_does_not_touch_runtime():
    class NoCancelClient:
        def cancellation_status(self, deployment_id):
            return {"deployment_id": deployment_id, "cancellation_requested": False}

    runtime = FakeRuntime()
    result = handle_cancellation(NoCancelClient(), "deployment-1", runtime)
    assert result["status"] == "not_requested"
    assert runtime.events == []


@pytest.mark.parametrize("timeout", [0, -1, 301, True, "30"])
def test_rejects_invalid_termination_timeout(timeout):
    with pytest.raises(ValueError):
        handle_cancellation(FakeClient(), "deployment-1", FakeRuntime(), wait_timeout_seconds=timeout)
