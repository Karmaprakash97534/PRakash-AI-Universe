"""PRakash Cloud MVP control-plane API.

This service records deployment requests. It does not execute untrusted code
or launch customer containers.
"""
import hmac
import os
from datetime import datetime, timezone
from enum import Enum
from uuid import uuid4

from fastapi import FastAPI, Header, HTTPException, status
from pydantic import AnyHttpUrl, BaseModel, Field, field_validator

from control_plane import database


app = FastAPI(
    title="PRakash Cloud API",
    version="0.6.0",
    description="Control-plane API with persistent deployment metadata.",
)


class DeploymentState(str, Enum):
    QUEUED = "queued"
    BUILDING = "building"
    LIVE = "live"
    FAILED = "failed"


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
        return value


class DeploymentStateUpdate(BaseModel):
    state: DeploymentState
    message: str = Field(min_length=1, max_length=500)


class WorkerClaimRequest(BaseModel):
    worker_id: str = Field(min_length=3, max_length=100, pattern=r"^[a-zA-Z0-9._-]+$")
    lease_seconds: int = Field(default=300, ge=30, le=900)


class WorkerHeartbeatRequest(BaseModel):
    worker_id: str = Field(min_length=3, max_length=100, pattern=r"^[a-zA-Z0-9._-]+$")
    lease_seconds: int = Field(default=300, ge=30, le=900)


class Deployment(BaseModel):
    id: str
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
    return {"status": "ok", "service": "prakash-cloud-control-plane"}


@app.post(
    "/api/v1/deployments",
    response_model=Deployment,
    status_code=status.HTTP_202_ACCEPTED,
)
def create_deployment(payload: DeploymentRequest) -> Deployment:
    deployment_id = str(uuid4())
    created_at = datetime.now(timezone.utc)
    record = {
        "id": deployment_id,
        "project_name": payload.project_name,
        "repository_url": str(payload.repository_url),
        "branch": payload.branch,
        "state": DeploymentState.QUEUED.value,
        "created_at": created_at.isoformat(),
        "message": "Request accepted. Isolated build worker integration is not enabled yet.",
    }
    database.insert_deployment(record)
    return to_deployment(record)


@app.get("/api/v1/deployments", response_model=list[Deployment])
def list_deployments() -> list[Deployment]:
    return [to_deployment(row) for row in database.fetch_deployments()]


@app.get("/api/v1/deployments/{deployment_id}", response_model=Deployment)
def get_deployment(deployment_id: str) -> Deployment:
    record = database.fetch_deployment(deployment_id)
    if record is None:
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
    return to_deployment(record) if record else None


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

    allowed_transitions = {
        DeploymentState.QUEUED.value: {
            DeploymentState.BUILDING.value,
            DeploymentState.FAILED.value,
        },
        DeploymentState.BUILDING.value: {
            DeploymentState.LIVE.value,
            DeploymentState.FAILED.value,
        },
        DeploymentState.LIVE.value: set(),
        DeploymentState.FAILED.value: set(),
    }
    if payload.state.value not in allowed_transitions[current["state"]]:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Invalid deployment transition: {current['state']} -> {payload.state.value}",
        )

    updated = database.update_deployment_state(
        deployment_id,
        payload.state.value,
        payload.message,
    )
    if updated is None:
        raise HTTPException(status_code=404, detail="Deployment not found")
    return to_deployment(updated)
