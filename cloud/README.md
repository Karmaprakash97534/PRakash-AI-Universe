# PRakash Cloud — MVP

PRakash Cloud is the planned deployment-platform module inside PRakash AI Universe. This is an early control-plane service, not yet a production hosting platform.

## Current capabilities
- Validate GitHub repository URLs against HTTPS, host, owner/repository path, and reject embedded credentials, custom ports, query strings, and fragments.
- Reject malformed Git branch names before storing deployment requests.
- Accept deployment requests for HTTPS GitHub repository URLs and branches.
- Persist deployment metadata in SQLite across API restarts.
- List deployment records and retrieve a deployment by ID.
- Provide worker-only claim and deployment-state endpoints protected by a shared token.
- Atomically assign the oldest queued deployment metadata record to one worker and record a lease expiry.
- Renew a non-expired lease through a worker heartbeat endpoint.
- Requeue expired worker claims when the next worker requests a deployment, with a three-attempt cap and terminal failure after the cap.
- Enforce basic state transitions: queued -> building -> live/failed.
- Include a separate metadata-only worker CLI scaffold and worker-client tests.
- Run API and worker-client tests through GitHub Actions.

## Run locally
```bash
cd cloud
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn control_plane.main:app --reload
```

Open http://127.0.0.1:8000/docs.

## Metadata-only worker scaffold
With the API running and `PRAKASH_CLOUD_WORKER_TOKEN` configured to the same secret in both processes:
```bash
# In a second terminal, from cloud/
export PRAKASH_CLOUD_CONTROL_PLANE_URL=http://127.0.0.1:8000
export PRAKASH_CLOUD_WORKER_TOKEN='your-local-secret'
export PRAKASH_CLOUD_WORKER_ID='worker-dev-1'
PYTHONPATH=. python -m worker.agent --once
```
The command claims at most one queue record and prints limited deployment metadata. It deliberately does not clone the repository, invoke a shell, build an image, or run a container. Because it cannot execute a build, the lease is allowed to expire and the bounded retry policy eventually marks repeated abandoned claims failed. Use this only to exercise the worker-control protocol, not as a production worker.

## Configuration
Copy `.env.example` to your local environment configuration and set values through your shell or deployment secret manager. The application does not automatically load a .env file.

- `PRAKASH_CLOUD_DB`: SQLite file path; defaults to `cloud/prakash_cloud.db`.
- `PRAKASH_CLOUD_WORKER_TOKEN`: long random shared secret required for internal worker state updates. Never commit the real token.

## API
- `GET /health`
- `POST /api/v1/deployments`
- `GET /api/v1/deployments`
- `GET /api/v1/deployments/{deployment_id}`
- `POST /internal/v1/worker/claim` with `worker_id` and optional `lease_seconds` (30–900; requires `X-Worker-Token`). Returns one claimed deployment or `null` when the queue is empty.
- `POST /internal/v1/deployments/{deployment_id}/heartbeat` with `worker_id` and optional `lease_seconds` (30–900; requires `X-Worker-Token`). Only the current worker can renew a non-expired lease.
- `PATCH /internal/v1/deployments/{deployment_id}/state` with `worker_id`, `state`, and `message` (requires `X-Worker-Token`; only the current lease owner can finish a building deployment)

The internal endpoints only claim deployment metadata and record state transitions. A claim atomically changes `queued` to `building` and stores the worker ID and lease expiry. When a worker claims a job, it should send periodic heartbeats before its lease expires. An expired claim is returned to `queued` when the next worker calls the claim endpoint, then it can be claimed again. Only the current worker that owns a non-expired lease can mark a building deployment `live` or `failed`; state updates cannot bypass the claim endpoint. Terminal transitions clear the worker lease. The worker does not clone repositories, build images, or run containers. These endpoints should not be exposed to the public internet.

## Security and production limitations
- **P0 production blocker:** customer-facing create/list/detail endpoints have no customer authentication or per-user authorization. Deployment records are currently globally readable. Do not expose this API to real customers or the public internet until identity, tenant ownership, and authorization checks are implemented.
- The worker CLI is metadata-only protocol scaffolding, not a build executor. It must not be used as a production queue consumer; it intentionally performs no customer-code execution.
- Lease recovery currently runs on worker claim requests; there is no independent scheduler, cancellation, or full dead-letter queue.
- Each deployment permits three worker claims by default; an expired third claim is marked failed rather than requeued. This is a bounded retry safeguard, not a full dead-letter queue.
- Worker state completion is bound to the claimed worker ID and a non-expired lease, with the final database update guarded by those conditions.
- The worker token is a minimal shared-secret scaffold, not a replacement for workload identity, secret rotation, or network isolation.
- The API and metadata-only worker do not clone repositories, build images, or run customer applications.
- Never execute untrusted customer code on the control-plane host.
- Before enabling builds, implement isolated ephemeral workers, CPU/RAM/time limits, network egress controls, image scanning, secret management, audit logs, and abuse controls.
- For multi-instance production use, migrate from SQLite to PostgreSQL and add migrations, backups, and operational monitoring.
