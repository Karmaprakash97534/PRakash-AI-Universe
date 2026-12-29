"""Metadata-only worker agent for PRakash Cloud.

This agent claims deployment records and reports their metadata. It deliberately
does not clone repositories, invoke shells, build images, or run containers.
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
            headers={
                "Content-Type": "application/json",
                "X-Worker-Token": self.token,
            },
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


def main() -> int:
    parser = argparse.ArgumentParser(description="PRakash Cloud metadata-only worker")
    parser.add_argument("--once", action="store_true", help="Claim at most one deployment and exit")
    parser.add_argument("--poll-seconds", type=int, default=10)
    parser.add_argument("--lease-seconds", type=int, default=120)
    args = parser.parse_args()
    if args.poll_seconds < 2 or not 30 <= args.lease_seconds <= 900:
        parser.error("poll-seconds must be >= 2 and lease-seconds must be 30–900")

    base_url = os.getenv("PRAKASH_CLOUD_CONTROL_PLANE_URL", "http://127.0.0.1:8000")
    token = os.getenv("PRAKASH_CLOUD_WORKER_TOKEN", "")
    worker_id = os.getenv("PRAKASH_CLOUD_WORKER_ID", "metadata-worker-1")
    if not token:
        print("PRAKASH_CLOUD_WORKER_TOKEN is required.", file=sys.stderr)
        return 2

    client = WorkerClient(base_url, token, worker_id)
    while True:
        try:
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
                # Do not keep a lease alive for work this scaffold cannot perform.
                # Lease expiry will return the item to the queue under the retry cap.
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
