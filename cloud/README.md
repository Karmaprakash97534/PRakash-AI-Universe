# PRakash Cloud — MVP

PRakash Cloud is the planned deployment-platform module inside PRakash AI Universe. This is an early control-plane service, not yet a production hosting platform.

## Current capabilities
- Accept deployment requests for HTTPS GitHub repository URLs and branches.
- Persist deployment metadata in SQLite across API restarts.
- List deployment records and retrieve a deployment by ID.
- Provide worker-only claim and deployment-state endpoints protected by a shared token.
- Atomically assign the oldest queued deployment metadata record to one worker and record a lease expiry.
- Enforce basic state transitions: queued -> building -> live/failed.
- Run API tests through GitHub Actions.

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
- `PATCH /internal/v1/deployments/{deployment_id}/state` (requires `X-Worker-Token`)

The internal endpoints only claim deployment metadata and record state transitions. A claim atomically changes `queued` to `building` and stores the worker ID and lease expiry. Lease expiry is currently informational: expired claims are not automatically requeued or recovered. The worker does not clone repositories, build images, or run containers. These endpoints should not be exposed to the public internet.

## Security and production limitations
- There is no customer authentication or per-user authorization yet.
- There is no build executor yet. The claim endpoint is a minimal SQLite-backed queue primitive, not a running worker service.
- Lease expiry/retry recovery, heartbeats, cancellation, and dead-letter handling are not implemented.
- The worker token is a minimal shared-secret scaffold, not a replacement for workload identity, secret rotation, or network isolation.
- The API does not clone repositories, build images, or run customer applications.
- Never execute untrusted customer code on the control-plane host.
- Before enabling builds, implement isolated ephemeral workers, CPU/RAM/time limits, network egress controls, image scanning, secret management, audit logs, and abuse controls.
- For multi-instance production use, migrate from SQLite to PostgreSQL and add migrations, backups, and operational monitoring.
