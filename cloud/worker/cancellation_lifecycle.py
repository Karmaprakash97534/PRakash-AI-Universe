"""Cancellation lifecycle orchestration around an injected, isolated runtime.

No Docker client or customer-code execution is provided by this module.
A real runtime adapter must independently enforce isolation and termination.
"""
from __future__ import annotations

import time
from typing import Any, Protocol


class RuntimeLifecycle(Protocol):
    def terminate(self, deployment_id: str) -> None:
        """Request termination of the isolated workload."""

    def wait_stopped(self, deployment_id: str, timeout_seconds: float) -> bool:
        """Return True only after the runtime confirms the workload has exited."""

    def cleanup_workspace(self, deployment_id: str) -> None:
        """Remove the job's isolated workspace after workload exit."""


def handle_cancellation(
    client: Any,
    deployment_id: str,
    runtime: RuntimeLifecycle,
    *,
    wait_timeout_seconds: float = 30.0,
) -> dict[str, Any]:
    """Stop, confirm exit, clean workspace, then acknowledge cancellation.

    The function deliberately never acknowledges if termination cannot be
    confirmed or workspace cleanup fails.
    """
    if not isinstance(deployment_id, str) or not deployment_id.strip():
        raise ValueError("A deployment ID is required.")
    if (not isinstance(wait_timeout_seconds, (int, float))
            or isinstance(wait_timeout_seconds, bool)
            or not 0 < wait_timeout_seconds <= 300):
        raise ValueError("Termination wait must be greater than 0 and at most 300 seconds.")

    status = client.cancellation_status(deployment_id)
    if not isinstance(status, dict) or status.get("cancellation_requested") is not True:
        return {"status": "not_requested", "deployment_id": deployment_id}

    runtime.terminate(deployment_id)
    stopped = runtime.wait_stopped(deployment_id, float(wait_timeout_seconds))
    if stopped is not True:
        raise TimeoutError("Runtime did not confirm workload termination; cancellation was not acknowledged.")

    runtime.cleanup_workspace(deployment_id)
    acknowledgement = client.acknowledge_cancellation(deployment_id)
    return {
        "status": "acknowledged",
        "deployment_id": deployment_id,
        "acknowledgement": acknowledgement,
    }
