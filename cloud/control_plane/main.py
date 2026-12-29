"""PRakash Cloud MVP control-plane API.

This service records deployment requests. It does not execute untrusted code
or launch customer containers.
"""
import hashlib
import logging
import re
import time
import hmac
import secrets
import os
from datetime import datetime, timezone
from enum import Enum
from uuid import uuid4

from fastapi import Depends, FastAPI, Header, HTTPException, status
from pydantic import AnyHttpUrl, BaseModel, Field, field_validator

from control_plane import database


logger = logging.getLogger("prakash_cloud.requests")


app = FastAPI(
    title="PRakash Cloud API",
    version="0.12.0",
    description="Control-plane API with persistent deployment metadata.",
)


@app.middleware("http")
async def request_observability(request, call_next):
    """Attach a safe request ID and log method/path/status/duration only."""
    supplied_id = request.headers.get("X-Request-ID", "")
    request_id = (
        supplied_id
        if re.fullmatch(r"[A-Za-z0-9._-]{1,64}", supplied_id)
        else uuid4().hex
    )
    request.state.request_id = request_id
    started = time.perf_counter()
    status_code = 500
    try:
        response = await call_next(request)
        status_code = response.status_code
        response.headers["X-Request-ID"] = request_id
        return response
    except Exception:
        logger.error(
            "request_failed request_id=%s method=%s path=%s",
            request_id, request.method, request.url.path,
        )
        raise
    finally:
        duration_ms = (time.perf_counter() - started) * 1000
        logger.info(
            "request_completed request_id=%s method=%s path=%s status_code=%s duration_ms=%.2f",
            request_id, request.method, request.url.path, status_code, duration_ms,
        )


class DeploymentState(str, Enum):
    QUEUED = "queued"
    BUILDING = "building"
    LIVE = "live"
    FAILED = "failed"
    CANCELLED = "cancelled"


class CustomerProvisionRequest(BaseModel):
    name: str = Field(min_length=2, max_length=80)


class CustomerProvisionResponse(BaseModel):
    customer_id: str
    name: str
    api_key: str
    message: str


class DeploymentRequest(BaseModel):
    repository_url: AnyHttpUrl
    branch: str = Field(default="main", min_length=1, max_length=128)
    project_name: str = Field(min_length=2, max_length=80)

    @field_validator("repository_url")
    @classmethod
    def require_github_https(cls, value: AnyHttpUrl) -> AnyHttpUrl:
        host = value.host or ""
        if value.scheme != "https" or host not in {"github.com", "www.github.com"}:
            raise ValueError("Only HTTPS GitHub repository URLs are accepted in this MVP.")
        if value.username or value.password or value.port is not None:
            raise ValueError("GitHub repository URLs must not include credentials or a custom port.")
        if value.query is not None or value.fragment is not None:
            raise ValueError("GitHub repository URLs must not include a query or fragment.")
        parts = [part for part in (value.path or "").split("/") if part]
        if len(parts) != 2 or any(part in {".", ".."} for part in parts):
            raise ValueError("Use a repository URL in the form https://github.com/owner/repository.")
        if parts[1].endswith(".git"):
            parts[1] = parts[1][:-4]
        if not parts[0] or not parts[1] or parts[1].endswith("."):
            raise ValueError("A valid GitHub owner and repository name are required.")
        return value

    @field_validator("branch")
    @classmethod
    def validate_branch(cls, value: str) -> str:
        if (
            value != value.strip()
            or any(ord(char) < 32 or ord(char) == 127 for char in value)
            or any(char in value for char in {" ", "~", "^", ":", "?", "*", "[", "\\", "@{"})
            or ".." in value
            or "//" in value
            or value.endswith(("/", "."))
            or value.endswith(".lock")
        ):
            raise ValueError("Branch name contains unsupported Git ref characters.")
        return value


class DeploymentStateUpdate(BaseModel):
    worker_id: str = Field(min_length=3, max_length=100, pattern=r"^[a-zA-Z0-9._-]+$")
    state: DeploymentState
    message: str = Field(min_length=1, max_length=500)


class WorkerClaimRequest(BaseModel):
    worker_id: str = Field(min_length=3, max_length=100, pattern=r"^[a-zA-Z0-9._-]+$")
    lease_seconds: int = Field(default=300, ge=30, le=900)


class WorkerMetricRequest(BaseModel):
    worker_id: str = Field(min_length=3, max_length=100, pattern=r"^[a-zA-Z0-9._-]+$")
    cpu_percent: float = Field(ge=0, le=100)
    memory_used_bytes: int = Field(ge=0, le=2**63 - 1)
    memory_limit_bytes: int = Field(ge=0, le=2**63 - 1)
    build_duration_ms: int = Field(ge=0, le=2**63 - 1)


class DeploymentMetric(BaseModel):
    id: int
    deployment_id: str
    worker_id: str
    cpu_percent: float
    memory_used_bytes: int
    memory_limit_bytes: int
    build_duration_ms: int
    sampled_at: datetime


class WorkerLogRequest(BaseModel):
    worker_id: str = Field(min_length=3, max_length=100, pattern=r"^[a-zA-Z0-9._-]+$")
    level: str = Field(default="info", pattern=r"^(info|warning|error)$")
    message: str = Field(min_length=1, max_length=2000)


class DeploymentLog(BaseModel):
    id: int
    deployment_id: str
    worker_id: str
    level: str
    message: str
    created_at: datetime


class WorkerNodeHeartbeatRequest(BaseModel):
    worker_id: str = Field(min_length=3, max_length=100, pattern=r"^[a-zA-Z0-9._-]+$")
    version: str = Field(default="unknown", min_length=1, max_length=40)


class WorkerNodeStatus(BaseModel):
    worker_id: str
    version: str
    status: str
    last_seen_at: datetime
    created_at: datetime


class WorkerCancellationRequest(BaseModel):
    worker_id: str = Field(min_length=3, max_length=100, pattern=r"^[a-zA-Z0-9._-]+$")


class WorkerHeartbeatRequest(BaseModel):
    worker_id: str = Field(min_length=3, max_length=100, pattern=r"^[a-zA-Z0-9._-]+$")
    lease_seconds: int = Field(default=300, ge=30, le=900)


class Deployment(BaseModel):
    id: str
    customer_id: str | None = None
    project_name: str
    repository_url: str
    branch: str
    state: DeploymentState
    created_at: datetime
    message: str
    claimed_by: str | None = None
    lease_expires_at: datetime | None = None
    attempt_count: int = 0
    max_attempts: int = 3


database.init_db()


def to_deployment(row: dict) -> Deployment:
    return Deployment(**row)


def verify_admin_token(token: str | None) -> None:
    expected = os.getenv("PRAKASH_CLOUD_ADMIN_TOKEN", "")
    if not expected:
        raise HTTPException(status_code=503, detail="Customer provisioning is not configured.")
    if token is None or not hmac.compare_digest(token, expected):
        raise HTTPException(status_code=401, detail="Invalid admin credentials.")


def get_customer_id(authorization: str | None = Header(default=None)) -> str:
    if authorization is None or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="A customer API key is required.")
    api_key = authorization[7:].strip()
    if not api_key or len(api_key) > 200:
        raise HTTPException(status_code=401, detail="Invalid customer API key.")
    digest = hashlib.sha256(api_key.encode("utf-8")).hexdigest()
    customer = database.find_active_customer_by_key_hash(digest)
    if customer is None:
        raise HTTPException(status_code=401, detail="Invalid customer API key.")
    return customer["id"]


def verify_worker_token(token: str | None) -> None:
    expected = os.getenv("PRAKASH_CLOUD_WORKER_TOKEN", "")
    if not expected:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Worker status updates are not configured.",
        )
    if token is None or not hmac.compare_digest(token, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid worker credentials.",
        )


@app.get("/health")
def health() -> dict:
    """Liveness probe: the API process is responding."""
    return {"status": "ok", "service": "prakash-cloud-control-plane"}


@app.get("/health/ready")
def readiness() -> dict:
    """Readiness probe: the API can reach its configured metadata database."""
    if not database.check_database():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Metadata database is unavailable.",
        )
    return {"status": "ready", "database": "available"}


@app.post("/internal/v1/customers", response_model=CustomerProvisionResponse, status_code=201)
def provision_customer(
    payload: CustomerProvisionRequest,
    x_admin_token: str | None = Header(default=None),
) -> CustomerProvisionResponse:
    verify_admin_token(x_admin_token)
    customer_id = str(uuid4())
    api_key = "pk_live_" + secrets.token_urlsafe(32)
    created_at = datetime.now(timezone.utc).isoformat()
    database.create_customer(
        customer_id, payload.name, hashlib.sha256(api_key.encode("utf-8")).hexdigest(),
        created_at,
    )
    database.record_audit_event("admin", "admin-token", "customer.provisioned", customer_id, created_at)
    return CustomerProvisionResponse(
        customer_id=customer_id, name=payload.name, api_key=api_key,
        message="Store this API key securely. It is shown only once.",
    )


@app.post("/internal/v1/customers/{customer_id}/revoke")
def revoke_customer_key(
    customer_id: str,
    x_admin_token: str | None = Header(default=None),
) -> dict:
    """Deactivate a customer's API key; admin credentials are required."""
    verify_admin_token(x_admin_token)
    if not database.deactivate_customer(customer_id):
        raise HTTPException(status_code=404, detail="Active customer not found.")
    database.record_audit_event("admin", "admin-token", "customer.key_revoked", customer_id, datetime.now(timezone.utc).isoformat())
    return {"customer_id": customer_id, "active": False, "message": "Customer API key revoked."}


@app.post("/internal/v1/customers/{customer_id}/rotate")
def rotate_customer_key(
    customer_id: str,
    x_admin_token: str | None = Header(default=None),
) -> dict:
    """Rotate an active customer's API key and return the new key exactly once."""
    verify_admin_token(x_admin_token)
    api_key = "pk_live_" + secrets.token_urlsafe(32)
    updated = database.rotate_customer_key(
        customer_id, hashlib.sha256(api_key.encode("utf-8")).hexdigest()
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Active customer not found.")
    database.record_audit_event("admin", "admin-token", "customer.key_rotated", customer_id, datetime.now(timezone.utc).isoformat())
    return {
        "customer_id": customer_id,
        "api_key": api_key,
        "message": "Store this API key securely. It is shown only once; the previous key is invalid.",
    }


@app.post(
    "/api/v1/deployments",
    response_model=Deployment,
    status_code=status.HTTP_202_ACCEPTED,
)
def create_deployment(payload: DeploymentRequest, customer_id: str = Depends(get_customer_id)) -> Deployment:
    deployment_id = str(uuid4())
    created_at = datetime.now(timezone.utc)
    record = {
        "id": deployment_id,
        "customer_id": customer_id,
        "project_name": payload.project_name,
        "repository_url": str(payload.repository_url),
        "branch": payload.branch,
        "state": DeploymentState.QUEUED.value,
        "created_at": created_at.isoformat(),
        "message": "Request accepted. Isolated build worker integration is not enabled yet.",
    }
    try:
        max_active = int(os.getenv("PRAKASH_CLOUD_MAX_ACTIVE_DEPLOYMENTS", "3"))
    except ValueError:
        raise HTTPException(status_code=503, detail="Deployment quota configuration is invalid.")
    if max_active < 1:
        raise HTTPException(status_code=503, detail="Deployment quota must be at least one.")
    if not database.insert_deployment_with_active_limit(record, max_active):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Active deployment limit reached ({max_active}). Wait for a deployment to finish before creating another.",
        )
    database.record_audit_event("customer", customer_id, "deployment.created", deployment_id, created_at.isoformat())
    return to_deployment(record)


@app.post("/api/v1/deployments/{deployment_id}/cancel", response_model=Deployment)
def cancel_deployment(
    deployment_id: str,
    customer_id: str = Depends(get_customer_id),
) -> Deployment:
    """Cancel queued jobs or request cooperative cancellation from the active worker."""
    updated = database.request_deployment_cancellation(deployment_id, customer_id)
    if updated is None:
        current = database.fetch_deployment(deployment_id)
        if current is None or current.get("customer_id") != customer_id:
            raise HTTPException(status_code=404, detail="Deployment not found.")
        raise HTTPException(status_code=409, detail="Deployment is already terminal or cannot be cancelled.")
    event = "deployment.cancelled" if updated["state"] == "cancelled" else "deployment.cancellation_requested"
    database.record_audit_event("customer", customer_id, event, deployment_id, datetime.now(timezone.utc).isoformat())
    return to_deployment(updated)


@app.get("/api/v1/deployments", response_model=list[Deployment])
def list_deployments(customer_id: str = Depends(get_customer_id)) -> list[Deployment]:
    return [to_deployment(row) for row in database.fetch_deployments(customer_id)]


@app.get("/api/v1/deployments/{deployment_id}", response_model=Deployment)
def get_deployment(deployment_id: str, customer_id: str = Depends(get_customer_id)) -> Deployment:
    record = database.fetch_deployment(deployment_id)
    if record is None or record.get('customer_id') != customer_id:
        raise HTTPException(status_code=404, detail="Deployment not found")
    return to_deployment(record)


@app.post("/internal/v1/worker/claim", response_model=Deployment | None)
def claim_deployment(
    payload: WorkerClaimRequest,
    x_worker_token: str | None = Header(default=None),
) -> Deployment | None:
    """Atomically assign one queued metadata record to a worker; no code is executed."""
    verify_worker_token(x_worker_token)
    record = database.claim_next_deployment(payload.worker_id, payload.lease_seconds)
    if record:
        database.record_audit_event("worker", payload.worker_id, "deployment.claimed", record["id"], datetime.now(timezone.utc).isoformat())
    return to_deployment(record) if record else None


@app.post(
@app.get("/internal/v1/deployments/{deployment_id}/cancellation")
def get_worker_cancellation_status(deployment_id: str, worker_id: str, x_worker_token: str | None = Header(default=None)) -> dict:
    verify_worker_token(x_worker_token)
    requested = database.worker_cancellation_status(deployment_id, worker_id)
    if requested is None:
        raise HTTPException(status_code=409, detail="Active worker lease not found.")
    return {"deployment_id": deployment_id, "cancellation_requested": requested}


@app.post("/internal/v1/deployments/{deployment_id}/cancellation/ack", response_model=Deployment)
def acknowledge_worker_cancellation(deployment_id: str, payload: WorkerCancellationRequest, x_worker_token: str | None = Header(default=None)) -> Deployment:
    verify_worker_token(x_worker_token)
    updated = database.acknowledge_deployment_cancellation(deployment_id, payload.worker_id)
    if updated is None:
        raise HTTPException(status_code=409, detail="Cancellation was not requested or worker lease is no longer valid.")
    database.record_audit_event("worker", payload.worker_id, "deployment.cancellation_acknowledged", deployment_id, datetime.now(timezone.utc).isoformat())
    return to_deployment(updated)


    "/internal/v1/deployments/{deployment_id}/metrics",
    response_model=DeploymentMetric,
    status_code=status.HTTP_201_CREATED,
)
def append_deployment_metric(
    deployment_id: str,
    payload: WorkerMetricRequest,
    x_worker_token: str | None = Header(default=None),
) -> DeploymentMetric:
    """Accept a resource snapshot only from the active lease-owning worker."""
    verify_worker_token(x_worker_token)
    record = database.insert_worker_metric(
        deployment_id, payload.worker_id, payload.cpu_percent,
        payload.memory_used_bytes, payload.memory_limit_bytes,
        payload.build_duration_ms, datetime.now(timezone.utc).isoformat(),
    )
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Deployment lease is missing, expired, or owned by another worker.",
        )
    return DeploymentMetric(**record)


@app.get(
    "/api/v1/deployments/{deployment_id}/metrics",
    response_model=list[DeploymentMetric],
)
def get_deployment_metrics(
    deployment_id: str,
    after_id: int = 0,
    limit: int = 200,
    customer_id: str = Depends(get_customer_id),
) -> list[DeploymentMetric]:
    """Return paginated resource snapshots for the authenticated customer."""
    if after_id < 0 or limit < 1 or limit > 200:
        raise HTTPException(status_code=422, detail="Use after_id >= 0 and limit between 1 and 200.")
    record = database.fetch_deployment(deployment_id)
    if record is None or record.get("customer_id") != customer_id:
        raise HTTPException(status_code=404, detail="Deployment not found.")
    return [
        DeploymentMetric(**row)
        for row in database.fetch_customer_deployment_metrics(
            deployment_id, customer_id, after_id, limit
        )
    ]


@app.post(
    "/internal/v1/deployments/{deployment_id}/logs",
    response_model=DeploymentLog,
    status_code=status.HTTP_201_CREATED,
)
def append_deployment_log(
    deployment_id: str,
    payload: WorkerLogRequest,
    x_worker_token: str | None = Header(default=None),
) -> DeploymentLog:
    """Accept a bounded log line only from the worker holding the active lease."""
    verify_worker_token(x_worker_token)
    record = database.insert_worker_log(
        deployment_id, payload.worker_id, payload.level, payload.message,
        datetime.now(timezone.utc).isoformat(),
    )
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Deployment lease is missing, expired, or owned by another worker.",
        )
    return DeploymentLog(**record)


@app.get(
    "/api/v1/deployments/{deployment_id}/logs",
    response_model=list[DeploymentLog],
)
def get_deployment_logs(
    deployment_id: str,
    after_id: int = 0,
    limit: int = 200,
    customer_id: str = Depends(get_customer_id),
) -> list[DeploymentLog]:
    """Return paginated logs belonging to the authenticated customer."""
    if after_id < 0 or limit < 1 or limit > 200:
        raise HTTPException(status_code=422, detail="Use after_id >= 0 and limit between 1 and 200.")
    record = database.fetch_deployment(deployment_id)
    if record is None or record.get("customer_id") != customer_id:
        raise HTTPException(status_code=404, detail="Deployment not found.")
    return [
        DeploymentLog(**row)
        for row in database.fetch_customer_deployment_logs(
            deployment_id, customer_id, after_id, limit
        )
    ]


@app.post(
    "/internal/v1/workers/heartbeat",
    response_model=WorkerNodeStatus,
)
def worker_node_heartbeat(
    payload: WorkerNodeHeartbeatRequest,
    x_worker_token: str | None = Header(default=None),
) -> WorkerNodeStatus:
    """Register or refresh worker process liveness."""
    verify_worker_token(x_worker_token)
    now = datetime.now(timezone.utc)
    return WorkerNodeStatus(**database.record_worker_heartbeat(
        payload.worker_id, payload.version, now.isoformat()
    ))


@app.get(
    "/internal/v1/workers",
    response_model=list[WorkerNodeStatus],
)
def list_worker_nodes(
    x_worker_token: str | None = Header(default=None),
) -> list[WorkerNodeStatus]:
    """List worker liveness; workers stale for 90 seconds are offline."""
    verify_worker_token(x_worker_token)
    stale_before = datetime.fromtimestamp(
        datetime.now(timezone.utc).timestamp() - 90, timezone.utc
    ).isoformat()
    return [
        WorkerNodeStatus(**row)
        for row in database.fetch_worker_statuses(stale_before)
    ]


@app.post(
    "/internal/v1/deployments/{deployment_id}/heartbeat",
    response_model=Deployment,
)
def heartbeat_deployment(
    deployment_id: str,
    payload: WorkerHeartbeatRequest,
    x_worker_token: str | None = Header(default=None),
) -> Deployment:
    """Renew a non-expired deployment lease for its currently assigned worker."""
    verify_worker_token(x_worker_token)
    updated = database.heartbeat_deployment(
        deployment_id, payload.worker_id, payload.lease_seconds
    )
    if updated is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Lease is missing, expired, or owned by another worker.",
        )
    return to_deployment(updated)


@app.patch(
    "/internal/v1/deployments/{deployment_id}/state",
    response_model=Deployment,
)
def update_deployment_state(
    deployment_id: str,
    payload: DeploymentStateUpdate,
    x_worker_token: str | None = Header(default=None),
) -> Deployment:
    verify_worker_token(x_worker_token)
    current = database.fetch_deployment(deployment_id)
    if current is None:
        raise HTTPException(status_code=404, detail="Deployment not found")

    if current["state"] != DeploymentState.BUILDING.value or payload.state.value not in {
        DeploymentState.LIVE.value,
        DeploymentState.FAILED.value,
    }:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Workers may only finish a deployment currently in building state.",
        )

    updated = database.update_deployment_state(
        deployment_id,
        payload.state.value,
        payload.message,
        payload.worker_id,
    )
    if updated is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Lease is missing, expired, or owned by another worker.",
        )
    database.record_audit_event("worker", payload.worker_id, f"deployment.{payload.state.value}", deployment_id, datetime.now(timezone.utc).isoformat())
    return to_deployment(updated)


@app.get("/dashboard", include_in_schema=False)
def serve_customer_dashboard():
    """Serve the static customer dashboard from the same origin as the API."""
    from pathlib import Path
    from fastapi.responses import HTMLResponse

    dashboard_path = Path(__file__).resolve().parents[1] / "dashboard" / "index.html"
    if not dashboard_path.is_file():
        raise HTTPException(status_code=404, detail="Customer dashboard is not installed.")
    return HTMLResponse(dashboard_path.read_text(encoding="utf-8"))
