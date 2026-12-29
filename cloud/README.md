# PRakash Cloud — MVP

PRakash Cloud is the planned deployment-platform module inside PRakash AI Universe. This is an early control-plane service, not yet a production hosting platform.

## Current capabilities
- Accept deployment requests for HTTPS GitHub repository URLs and branches.
- Persist deployment metadata in SQLite across API restarts.
- List deployment records and retrieve a deployment by ID.
- Expose a health endpoint.
- Run API tests through GitHub Actions.

## Architecture today
1. The API validates a deployment request.
2. Deployment metadata is saved to a local SQLite database.
3. The API returns the queued record.
4. An isolated build worker, queue, runtime, and routing layer are future milestones.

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

## Database
By default, SQLite data is stored at `cloud/prakash_cloud.db`. Override the location with the `PRAKASH_CLOUD_DB` environment variable.

For local development, SQLite avoids requiring a separate database server. Before multi-instance production use, migrate to PostgreSQL and add schema migrations, backups, access controls, and operational monitoring.

## API
- `GET /health`
- `POST /api/v1/deployments`
- `GET /api/v1/deployments`
- `GET /api/v1/deployments/{deployment_id}`

## Security and production limitations
- There is no user authentication or per-user authorization yet.
- The API records requests only; it does not clone repositories, build images, or run customer applications.
- Never execute untrusted customer code on the control-plane host.
- Before enabling builds, implement isolated ephemeral workers, CPU/RAM/time limits, network egress controls, image scanning, secret management, audit logs, and abuse controls.
- Do not expose this starter publicly as a production hosting service.
