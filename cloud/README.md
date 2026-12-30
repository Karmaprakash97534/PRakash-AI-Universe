# PRakash Cloud — MVP

PRakash Cloud is the planned deployment-platform module inside PRakash AI Universe. This is an early control-plane service, not yet a production hosting platform.

## Current capabilities
- Enforce an atomic per-customer active deployment quota (queued + building); default limit is three and a full quota returns HTTP 429. Terminal jobs release a slot.
- Record customer provisioning, API-key revocation, API-key rotation, deployment creation, worker claims, and terminal deployment outcomes in a metadata-only audit table; plaintext API keys and admin/worker secrets are never written to audit events.
- Provision customer records through an admin-token-protected internal endpoint.
- Revoke an active customer API key through an admin-token-protected internal endpoint; revoked keys immediately fail customer authentication.
- Rotate an active customer API key through an admin-token-protected internal endpoint; the old key is invalidated and the new key is returned once.
- Authenticate customer API requests with high-entropy bearer API keys; persist only SHA-256 key hashes.
- Scope deployment list and detail access to the authenticated customer (tenant).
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

## PostgreSQL migration preparation

A PostgreSQL target schema is provided at `migrations/postgresql/001_initial_schema.sql`. It is a planning artifact only: the running application still uses SQLite and its current database module is not PostgreSQL-compatible. Do not apply this SQL as a production cutover.

Before migration, implement and test a PostgreSQL database adapter (including placeholder/transaction differences and atomic quota enforcement), add a versioned migration runner, export and reconcile legacy rows with NULL customer IDs, verify tenant counts and audit history, and rehearse backup plus restore. Use a maintenance window or a controlled dual-write/cutover plan; never assume copying the SQLite file is a PostgreSQL migration.

## Deployment resource metrics API

Workers can submit resource snapshots with POST /internal/v1/deployments/{deployment_id}/metrics using the worker token and active lease owner. Each snapshot records CPU percent (0–100), memory used/limit in bytes, and elapsed build duration in milliseconds. The SQLite MVP retains the latest 500 snapshots per deployment. Customers can read their own paginated snapshots with GET /api/v1/deployments/{deployment_id}/metrics?after_id=0&limit=200. Cross-tenant reads return 404.

These are worker-reported values, not independently measured host telemetry. No build worker currently samples CPU or RAM, so the endpoint is an ingestion API only; it does not yet monitor real running customer workloads.

## Deployment log API

Workers can append individual log lines with POST /internal/v1/deployments/{deployment_id}/logs using the worker token and current lease-owning worker ID. Each line is limited to 2,000 characters and one of three levels (info, warning, error). At most the latest 1,000 lines per deployment are retained by this SQLite MVP. Customers can read their own deployment logs with GET /api/v1/deployments/{deployment_id}/logs?after_id=0&limit=200; use the last returned log ID as after_id for the next page. Cross-tenant reads return 404.

Workers must redact credentials, environment values, personal data, and other secrets before submitting logs. The API cannot reliably detect every secret in arbitrary log text. This is metadata/log storage only: no real build process currently emits logs.

## Request observability

Every HTTP response includes an `X-Request-ID` header. A supplied ID is accepted only when it is 1–64 characters from letters, digits, dot, underscore, or hyphen; otherwise the API generates a new ID. Request logs include the ID, HTTP method, URL path, status code, and elapsed milliseconds. Authorization headers, API keys, admin/worker tokens, and request bodies are deliberately not logged. Configure the hosting environment's log collector and retention policy before production use.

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

Open the customer dashboard at http://127.0.0.1:8000/dashboard. The dashboard uses the same-origin API and supports:
- Connecting with a customer API key (entered manually and kept only in the current page session).
- Creating a deployment request for a public GitHub repository and branch.
- Listing deployments and inspecting an individual deployment.
- Reading available deployment logs and resource metric snapshots.
- Requesting cancellation for queued/building deployments.

The dashboard does not provide public signup, GitHub OAuth, private-repository access, billing, or live hosting. A successful request currently creates a queued metadata record; it does not build or serve the application. Never enter admin or worker tokens in the customer dashboard.


## Customer API access
Set PRAKASH_CLOUD_ADMIN_TOKEN to a long random secret before provisioning customers. Provisioning is an operator-only action; there is no public signup endpoint. Call POST /internal/v1/customers with the X-Admin-Token header and a JSON body containing the customer name. The response returns a one-time pk_live_ API key. Store it securely; only its SHA-256 hash is persisted. Customer deployment endpoints require Authorization: Bearer YOUR_API_KEY. Each customer can list and retrieve only its own deployments. Older deployment rows without a customer ID are not visible through customer APIs; back up and explicitly reconcile legacy rows before production use.


## Isolated build policy planning (not an execution engine)

The worker package includes `worker.build_policy.create_build_plan(profile, deployment_id)`. It maps detected Python, Node.js, React, Maven Java, and Gradle Java profiles to operator-maintained builder image names and returns a declarative resource/security policy. Defaults are 1 CPU, 1,024 MB RAM, 256 processes, a 600-second timeout, and a 2,048 MB workspace budget. The plan disables network access, privileged mode, Docker socket mounts, and host mounts; it requests a non-root user and read-only root filesystem.

This is a policy contract only. No Docker SDK, container runtime, source checkout, registry push, or customer-code execution has been implemented. A future runner must enforce these restrictions at runtime, pin builder images by digest, provide a narrowly scoped writable workspace, validate all paths, enforce hard timeouts and cleanup, and use a separate isolated build host. Some build ecosystems need controlled dependency-network access; any exception must use an explicit egress allowlist rather than unrestricted networking.

Example:
```python
from worker.project_detector import detect_project
from worker.build_policy import create_build_plan

profile = detect_project("/path/to/project")
plan = create_build_plan(profile, "deployment-123")
print(plan.to_dict())
```

## Project manifest detection (preflight only)

The worker package includes a non-executing project detector at `worker.project_detector.detect_project(path)`. It reads only bounded, allowlisted manifests and reports a suggested profile for Python, Node.js/React, Maven Java/Spring Boot, Gradle Java, or a Dockerfile. It rejects manifest symlinks that resolve outside the project directory and ignores files larger than 1 MB. It does not install dependencies, run scripts, invoke Docker, or execute customer code. The returned build command is advisory only; no Docker build engine or isolated execution sandbox is enabled yet.

Example from the `cloud/` directory:
```python
from worker.project_detector import detect_project

profile = detect_project("/path/to/checked-out-project")
print(profile)
```

## Pinned GitHub source acquisition (preflight only)

The worker package includes `worker.source_acquisition`:
- `parse_github_repository(url)` accepts only HTTPS `github.com/owner/repository` URLs without credentials, ports, query strings, or fragments.
- `resolve_commit_sha(url, branch)` asks the GitHub REST API to resolve a branch to a full 40-character commit SHA.
- `download_commit_archive(url, sha, destination)` downloads the archive from the fixed `codeload.github.com` host using that immutable SHA. It defaults to a 100 MiB download limit and requires a destination file that does not already exist.

The functions use Python's standard library and have injectable HTTP openers for deterministic tests. They do not accept arbitrary download hosts, execute repository code, or extract the archive. The downloader is intended for a separately isolated worker; it currently has no GitHub OAuth/private-repository support, webhook verification, rate-limit coordination, or production network/redirect policy. Treat repository contents as untrusted even after the commit is pinned. Use a controlled egress policy and verify the archive before extraction.

Example:
```python
from worker.source_acquisition import resolve_commit_sha, download_commit_archive
from worker.archive_context import extract_source_zip

repo = "https://github.com/example/project"
sha = resolve_commit_sha(repo, "main")
download_commit_archive(repo, sha, "/tmp/project.zip")
extract_source_zip("/tmp/project.zip", "/tmp/project-source")
```

## Safe ZIP source extraction (preflight only)

The worker package includes `worker.archive_context.extract_source_zip(archive, destination)` to extract a ZIP into a new destination directory. It rejects absolute/traversal/drive-qualified paths, backslashes, symlink and special-file entries, encrypted members, invalid ZIPs, and excessive file counts, expanded sizes, individual file sizes, or compression ratios. Defaults are 10,000 files, 100 MiB total expanded data, 25 MiB per file, and a 200:1 compression ratio. The destination must not already exist; partial output is removed if extraction fails.

This is a ZIP-only source preparation primitive. It does not download from GitHub, verify a commit or branch, scan for malware, or execute customer code. The future acquisition layer must independently verify repository identity and immutable commit SHA, and must run extraction on an isolated worker with filesystem and disk quotas. ZIP extraction must not be treated as a security sandbox.

Example:
```python
from worker.archive_context import extract_source_zip

metadata = extract_source_zip("/tmp/repository.zip", "/tmp/build-context")
print(metadata)
```

## Source tree validation (preflight only)

The worker package includes `worker.safe_context.validate_source_tree(path)` for validating an already-extracted source directory before a future isolated build step. It counts regular files and expanded bytes, defaults to a maximum of 10,000 files and 100 MiB, and rejects symlinks and special filesystem entries. Limits can be lowered or raised by the caller using positive integer values.

This is not an archive extractor, GitHub downloader, malware scanner, or sandbox. The caller must still obtain and extract source safely; archive path traversal must be blocked during extraction. Validation does not read file contents or execute customer code, and it does not guarantee that source is trustworthy.

Example:
```python
from worker.safe_context import validate_source_tree

metadata = validate_source_tree("/path/to/already-extracted-source")
print(metadata)
```

## Worker liveness agent
The worker CLI can now run in heartbeat-only mode to keep its process status fresh without claiming deployment jobs. The control plane marks a worker offline when its last heartbeat is older than 90 seconds. Run it from `cloud/` with `PYTHONPATH=.` and the worker token configured:
```bash
export PRAKASH_CLOUD_CONTROL_PLANE_URL=http://127.0.0.1:8000
export PRAKASH_CLOUD_WORKER_TOKEN='your-local-secret'
export PRAKASH_CLOUD_WORKER_ID='worker-dev-1'
PYTHONPATH=. python -m worker.agent --heartbeat-only --poll-seconds 30
```
Stop the process with Ctrl+C. This reports process liveness only; it does not establish that Docker is available or that the worker can build projects. Keep the interval below the 90-second offline threshold.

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
- `PRAKASH_CLOUD_WORKER_TOKEN`: long random shared secret required for internal worker endpoints. Never commit the real token.
- `PRAKASH_CLOUD_ADMIN_TOKEN`: long random secret required to provision customers and manage API keys. Never commit the real token.
- `PRAKASH_CLOUD_MAX_ACTIVE_DEPLOYMENTS`: maximum queued plus building deployments per customer; defaults to `3`. Set a positive integer.

Security audit events cover customer provisioning, API-key revocation, key rotation, deployment creation, worker claims, and terminal deployment outcomes. They are stored locally in SQLite for internal diagnostics; no public audit API or retention/archival policy is provided yet.

## API
- `GET /health` (liveness probe: API process responds).
- `GET /health/ready` (readiness probe: returns 200 only when the configured SQLite metadata database accepts a query; otherwise 503).
- `POST /internal/v1/customers` with `X-Admin-Token` (operator-only; returns a one-time API key).
- `POST /internal/v1/customers/{customer_id}/revoke` with `X-Admin-Token` (operator-only; deactivates the customer's API key).
- `POST /internal/v1/customers/{customer_id}/rotate` with `X-Admin-Token` (operator-only; returns a new one-time API key and invalidates the previous key).
- `POST /api/v1/deployments` with `Authorization: Bearer YOUR_API_KEY`
- `GET /api/v1/deployments` with `Authorization: Bearer YOUR_API_KEY`
- `GET /api/v1/deployments/{deployment_id}` with `Authorization: Bearer YOUR_API_KEY` (another tenant's deployment returns 404)
- `GET /api/v1/deployments/{deployment_id}/logs?after_id=0&limit=200` with customer bearer key (tenant-scoped, paginated)
- `GET /api/v1/deployments/{deployment_id}/metrics?after_id=0&limit=200` with customer bearer key (tenant-scoped, paginated)
- `POST /internal/v1/deployments/{deployment_id}/metrics` with worker token and active lease owner
- `POST /internal/v1/deployments/{deployment_id}/logs` with worker token and active lease owner
- `POST /internal/v1/worker/claim` with `worker_id` and optional `lease_seconds` (30–900; requires `X-Worker-Token`). Returns one claimed deployment or `null` when the queue is empty.
- `POST /internal/v1/deployments/{deployment_id}/heartbeat` with `worker_id` and optional `lease_seconds` (30–900; requires `X-Worker-Token`). Only the current worker can renew a non-expired lease.
- `PATCH /internal/v1/deployments/{deployment_id}/state` with `worker_id`, `state`, and `message` (requires `X-Worker-Token`; only the current lease owner can finish a building deployment)

The internal endpoints only claim deployment metadata and record state transitions. A claim atomically changes `queued` to `building` and stores the worker ID and lease expiry. When a worker claims a job, it should send periodic heartbeats before its lease expires. An expired claim is returned to `queued` when the next worker calls the claim endpoint, then it can be claimed again. Only the current worker that owns a non-expired lease can mark a building deployment `live` or `failed`; state updates cannot bypass the claim endpoint. Terminal transitions clear the worker lease. The worker does not clone repositories, build images, or run containers. These endpoints should not be exposed to the public internet.

## Security and production limitations
- Customer API-key authentication and tenant-scoped deployment reads are implemented as an MVP scaffold. There is no public signup, user login, or role-based access control yet. An operator can revoke or rotate an active key using the admin-token-protected internal endpoints. An operator can revoke an active key with POST /internal/v1/customers/{customer_id}/revoke using X-Admin-Token. Keep admin provisioning private and protect all secrets.
- The worker CLI is metadata-only protocol scaffolding, not a build executor. It must not be used as a production queue consumer; it intentionally performs no customer-code execution.
- Lease recovery currently runs on worker claim requests; there is no independent scheduler, cancellation, or full dead-letter queue.
- Each deployment permits three worker claims by default; an expired third claim is marked failed rather than requeued. This is a bounded retry safeguard, not a full dead-letter queue.
- Worker state completion is bound to the claimed worker ID and a non-expired lease, with the final database update guarded by those conditions.
- Customer and worker tokens are minimal shared-secret scaffolds, not a replacement for workload identity, secret rotation, or network isolation.
- The API and metadata-only worker do not clone repositories, build images, or run customer applications.
- Never execute untrusted customer code on the control-plane host.
- Before enabling builds, implement isolated ephemeral workers, CPU/RAM/time limits, network egress controls, image scanning, secret management, audit logs, and abuse controls.
- For multi-instance production use, migrate from SQLite to PostgreSQL and add migrations, backups, and operational monitoring.


## Worker node liveness

- Workers can register or refresh liveness with POST /internal/v1/workers/heartbeat using the shared worker token.
- Operators can inspect GET /internal/v1/workers using the same token.
- A worker is reported offline when its last heartbeat is older than 90 seconds; status is derived at read time.
- Worker IDs and reported version are stored in SQLite. This is a liveness registry only: it does not start worker processes, send alerts, or prove that a worker can build containers. A real worker agent must call the heartbeat endpoint periodically.

## End-to-end source preflight (non-executing)

`worker.build_context.prepare_build_context(repository_url, branch, deployment_id, workspace)` connects branch-to-commit resolution, immutable ZIP download, bounded safe extraction, source-tree validation, manifest detection, and build-policy planning. It requires an existing dedicated workspace and creates a temporary job directory that is removed after preflight. GitHub ZIPs must contain exactly one top-level project directory. Returned metadata includes the pinned commit SHA, source counts, detected profile, and declarative build plan.

This is still **not a build executor**. It does not run package managers, shell commands, Docker, or customer code; it does not create an image or a live URL. Use a separately isolated ephemeral worker with enforced resource and network controls before implementing execution.

Example:
```python
from worker.build_context import prepare_build_context

result = prepare_build_context(
    "https://github.com/example/project", "main", "deployment-123", "/srv/preflight-workspace"
)
print(result)
```

## Container runtime security contract (not a runner)

`worker.runtime_contract.create_runtime_spec(plan, image_digest)` creates a Docker-neutral specification for a future isolated build adapter. It requires an immutable lowercase SHA-256 image reference and bounded CPU, memory, process, timeout, and workspace limits. The specification disables networking, privileged mode, host mounts and Docker socket access; drops all Linux capabilities; requires a non-root user, read-only root filesystem, and no-new-privileges. `validate_runtime_spec(spec)` rejects changes that violate these mandatory invariants.

This module does not connect to Docker, start containers, enforce a wall-clock timeout, create a writable workspace mount, or prove host isolation. A production runner must enforce the contract at the actual runtime boundary on dedicated ephemeral build hosts, and must separately manage cleanup, image provenance, dependency access, secrets, and egress controls. Execution remains disabled.


## Docker create-payload adapter (not a runner)

`worker.runtime_adapter.build_docker_create_payload(spec)` first validates the runtime contract, then returns a restrictive Docker Engine create-container request body. It maps the immutable image, non-root user, disabled network, read-only root filesystem, dropped capabilities, no-new-privileges option, CPU/memory/PID limits, and empty host mounts/port bindings.

The adapter is deliberately **offline and non-executing**: it has no Docker SDK/client, does not contact a daemon, does not create or start a container, and does not submit any API request. It also does not add a command or entrypoint. Do not treat generating this JSON as a running sandbox. The Docker daemon host, daemon socket, image provenance, and any later start operation remain outside this code and must be secured independently.

Docker's create payload does not enforce the contract's wall-clock timeout or workspace disk quota here. Those require separate runtime enforcement before any customer workload is enabled. The read-only root filesystem and absence of mounts also mean this payload is not yet a functional build workspace. Execution remains disabled.


## Workspace accounting and build deadline helpers (preflight only)

`worker.build_supervision.inspect_workspace(path, max_bytes, max_files=10000)` counts regular files and bytes in an existing workspace, rejects symlinks/special entries, and fails when the configured budget is exceeded. `create_deadline(timeout_seconds)` creates a monotonic deadline (1–1,800 seconds), and `deadline_status(deadline)` reports remaining time and expiry.

These are decision/accounting helpers only. They do not reserve disk space, impose a hard filesystem quota, launch a watchdog, or terminate a process/container. A production worker must enforce disk quotas and kill expired workloads at the isolated runtime boundary. Customer-code execution remains disabled.


## Customer cancellation (queued jobs only)

Customers can cancel their own queued deployment with `POST /api/v1/deployments/{deployment_id}/cancel`. The operation is atomic, tenant-scoped, records an audit event, and changes the state to `cancelled`, releasing the active-deployment quota. Repeated cancellation or cancellation after a worker has claimed the job returns HTTP 409; another tenant's deployment returns 404.

This MVP does not force-stop a building workload. Safe in-flight cancellation requires a worker acknowledgement protocol and an isolated runtime termination/cleanup mechanism. The API deliberately refuses to imply that a running process was stopped. No customer-code execution is enabled.


## Cooperative worker cancellation protocol

A customer cancellation request immediately cancels a queued deployment. For a building deployment, the API sets a durable `cancellation_requested` flag and returns the still-building record while waiting for the active worker. The lease owner polls `GET /internal/v1/deployments/{deployment_id}/cancellation?worker_id=...` with the worker token. Only that current, non-expired lease owner can acknowledge with `POST /internal/v1/deployments/{deployment_id}/cancellation/ack`; acknowledgement changes the state to `cancelled` and releases the lease/quota.

The acknowledgement endpoint records the worker's assertion that termination has happened; this control plane cannot independently verify or kill a process. The current worker agent does not yet poll this endpoint or terminate containers, and container execution remains disabled. A production adapter must stop the workload, wait for process/container exit, clean the isolated workspace, then acknowledge. Lease expiry/retry remains the fallback if the worker disappears.


### Worker cancellation client commands

The metadata-only worker client exposes `cancellation_status(deployment_id)` and an explicit `acknowledge_cancellation(deployment_id)` method. The CLI can inspect one deployment's cancellation flag without claiming or modifying it:

```bash
PYTHONPATH=. python -m worker.agent --poll-cancellation DEPLOYMENT_ID
```

The CLI intentionally does not auto-acknowledge: acknowledgement is valid only after a real runtime adapter has confirmed process/container exit and completed workspace cleanup. No such runtime termination integration is enabled yet.


## Cancellation lifecycle orchestration contract (not a Docker runtime)

`worker.cancellation_lifecycle.handle_cancellation(client, deployment_id, runtime)` defines the safe order for a future isolated runtime: check the cancellation flag, request termination, wait for confirmed workload exit, clean the job workspace, and only then acknowledge cancellation to the control plane. It refuses to acknowledge if exit is not confirmed or cleanup fails. The termination wait is bounded to 1–300 seconds.

The runtime is injected through a small interface (`terminate`, `wait_stopped`, `cleanup_workspace`) so tests can verify ordering without running customer code. No concrete Docker implementation is included, and this contract does not itself kill processes, guarantee cleanup, or provide isolation. A production adapter must implement those methods against an isolated ephemeral host and treat cleanup failures as incidents requiring operator attention.


## Deterministic build manifest (preflight only)

`worker.build_manifest.create_build_manifest(preflight, builder_image_digest=...)` validates the non-executing source-preflight result and produces a deterministic manifest bound to the repository URL, branch, immutable source commit SHA, source counts, detected project profile, deployment ID, and an operator-supplied builder image digest. It rejects mutable image tags and any build plan that enables networking, privileged mode, Docker socket/host mounts, root execution, or a writable root filesystem. The manifest is serialized canonically and accompanied by a SHA-256 fingerprint for audit and later build-result correlation.

This is provenance metadata, not a signature or proof that a builder image is trustworthy. The digest must come from a trusted operator-controlled registry process. The manifest does not run Docker, build an image, or execute customer code; execution remains disabled.


## End-to-end build preparation pipeline (non-executing)

`worker.build_pipeline.prepare_build_pipeline(...)` connects the existing pinned GitHub source preflight to deterministic build-manifest generation. It resolves the branch to a full commit SHA, downloads and safely extracts the pinned source, validates the source tree, detects the project profile, creates the restrictive build plan, and binds the result to an operator-supplied immutable builder-image digest. It returns the preflight details, canonical manifest, manifest SHA-256 fingerprint, and `status="prepared"`.

The pipeline accepts injectable branch resolver and archive downloader functions for deterministic tests. It does not start Docker, install dependencies, execute customer code, create an image, or publish a deployment URL. Its execution flag is always false. The temporary preflight workspace is removed before the pipeline returns; this is preparation metadata only, not a persistent build workspace.
