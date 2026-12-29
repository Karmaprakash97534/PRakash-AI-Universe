# PRakash Cloud — MVP

PRakash Cloud is the planned deployment-platform module inside PRakash AI Universe. This first milestone is a **control-plane starter**, not a production hosting service.

## MVP scope
- Accept deployment requests for a Git repository URL and branch.
- Validate the request and create a deployment record.
- Expose deployment status and health endpoints.
- Keep the build/runner boundary separate so an isolated worker can be added next.

## Architecture
1. Dashboard authenticates the user (authentication is not implemented in this starter).
2. Control plane validates repository metadata and creates a deployment record.
3. A future queue sends the job to an isolated build worker.
4. The worker builds a container image and starts a sandboxed workload.
5. A future routing layer assigns a URL and streams logs.

## Run locally
```bash
cd cloud
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn control_plane.main:app --reload
```

Open http://127.0.0.1:8000/docs.

## API
- `GET /health`
- `POST /api/v1/deployments`
- `GET /api/v1/deployments`
- `GET /api/v1/deployments/{deployment_id}`

## Important limitations
- Deployment records are currently in-memory and disappear on restart.
- No GitHub OAuth, queue, Docker build, container execution, public routing, billing, or persistent database is implemented yet.
- Do not expose this service publicly or run untrusted user code with this starter.
- Before executing customer code, implement authentication, authorization, isolated ephemeral workers, CPU/RAM/time limits, network egress controls, image scanning, secret management, audit logs, and abuse controls.
