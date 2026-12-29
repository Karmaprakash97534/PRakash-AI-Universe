"""Metadata-only worker agent for PRakash Cloud.

The heartbeat mode advertises worker process liveness. The claim mode only
exercises the metadata queue and deliberately does not execute customer code.
"""
import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from typing import Any


class WorkerClient:
    def __init__(self, control_plane_url: str, token: str, worker_id: str) -> None:
        self.base_url = control_plane_url.rstrip("/")
        self.token = token
        self.worker_id = worker_id

    def _request(self, path: str, payload: dict[str, Any]) -> Any:
        body = json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(
            f"{self.base_url}{path}",
            data=body,
            headers={"Content-Type": "application/json", "X-Worker-Token": self.token},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=15) as response:
                raw = response.read()
                return json.loads(raw) if raw else None
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"Control plane returned HTTP {exc.code}: {detail}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"Cannot reach control plane: {exc.reason}") from exc

    def _get(self, path: str) -> Any:
        request = urllib.request.Request(
            f"{self.base_url}{path}",
            headers={"X-Worker-Token": self.token},
            method="GET",
        )
        try:
            with urllib.request.urlopen(request, timeout=15) as response:
                raw = response.read()
                return json.loads(raw) if raw else None
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"Control plane returned HTTP {exc.code}: {detail}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"Cannot reach control plane: {exc.reason}") from exc

    def cancellation_status(self, deployment_id: str) -> dict[str, Any]:
        from urllib.parse import urlencode
        query = urlencode({"worker_id": self.worker_id})
        return self._get(
            f"/internal/v1/deployments/{deployment_id}/cancellation?{query}"
        )

    def acknowledge_cancellation(self, deployment_id: str) -> dict[str, Any]:
        """Acknowledge only after the runtime confirms workload termination."""
        return self._request(
            f"/internal/v1/deployments/{deployment_id}/cancellation/ack",
            {"worker_id": self.worker_id},
        )

    def claim(self, lease_seconds: int = 120) -> dict[str, Any] | None:
        return self._request(
            "/internal/v1/worker/claim",
            {"worker_id": self.worker_id, "lease_seconds": lease_seconds},
        )

    def heartbeat(self, deployment_id: str, lease_seconds: int = 120) -> dict[str, Any]:
        return self._request(
            f"/internal/v1/deployments/{deployment_id}/heartbeat",
            {"worker_id": self.worker_id, "lease_seconds": lease_seconds},
        )

    def heartbeat_node(self, version: str = "0.2.0") -> dict[str, Any]:
        return self._request(
            "/internal/v1/workers/heartbeat",
            {"worker_id": self.worker_id, "version": version},
        )


def main() -> int:
    parser = argparse.ArgumentParser(description="PRakash Cloud metadata-only worker")
    parser.add_argument("--once", action="store_true", help="Send one heartbeat or claim one job and exit")
    parser.add_argument("--heartbeat-only", action="store_true", help="Report worker liveness without claiming jobs")
    parser.add_argument("--version", default="0.2.0")
    parser.add_argument("--poll-cancellation", metavar="DEPLOYMENT_ID", help="Check cancellation status for a deployment owned by this worker")
    parser.add_argument("--poll-seconds", type=int, default=30)
    parser.add_argument("--lease-seconds", type=int, default=120)
    args = parser.parse_args()
    if args.poll_seconds < 5 or not 30 <= args.lease_seconds <= 900:
        parser.error("poll-seconds must be >= 5 and lease-seconds must be 30–900")

    base_url = os.getenv("PRAKASH_CLOUD_CONTROL_PLANE_URL", "http://127.0.0.1:8000")
    token = os.getenv("PRAKASH_CLOUD_WORKER_TOKEN", "")
    worker_id = os.getenv("PRAKASH_CLOUD_WORKER_ID", "metadata-worker-1")
    if not token:
        print("PRAKASH_CLOUD_WORKER_TOKEN is required.", file=sys.stderr)
        return 2

    client = WorkerClient(base_url, token, worker_id)
    if args.poll_cancellation:
        try:
            result = client.cancellation_status(args.poll_cancellation)
            print(json.dumps({"event": "cancellation_status", **result}, sort_keys=True))
            if result["cancellation_requested"]:
                print("Cancellation requested. Do not acknowledge until the runtime confirms process termination.", file=sys.stderr)
            return 0
        except (RuntimeError, KeyError, ValueError) as exc:
            print(f"Worker error: {exc}", file=sys.stderr)
            return 1

    while True:
        try:
            if args.heartbeat_only:
                result = client.heartbeat_node(args.version)
                print(json.dumps({
                    "event": "worker_heartbeat",
                    "worker_id": result["worker_id"],
                    "status": result["status"],
                    "last_seen_at": result["last_seen_at"],
                    "version": result["version"],
                }, sort_keys=True))
            else:
                deployment = client.claim(args.lease_seconds)
                if deployment is None:
                    print("Queue empty.")
                else:
                    print(json.dumps({
                        "event": "deployment_claimed_metadata_only",
                        "deployment_id": deployment["id"],
                        "project_name": deployment["project_name"],
                        "repository_url": deployment["repository_url"],
                        "branch": deployment["branch"],
                        "attempt_count": deployment["attempt_count"],
                    }, sort_keys=True))
                    print(
                        "No build was started. Customer-code execution is intentionally disabled.",
                        file=sys.stderr,
                    )
                    return 0
        except (RuntimeError, KeyError, ValueError) as exc:
            print(f"Worker error: {exc}", file=sys.stderr)
            if args.once:
                return 1
        if args.once:
            return 0
        time.sleep(args.poll_seconds)


if __name__ == "__main__":
    raise SystemExit(main())
