"""PRakash Cloud MVP control-plane API.

This service records deployment requests. It does not execute untrusted code
or launch customer containers.
"""
from datetime import datetime, timezone
from enum import Enum
from uuid import uuid4

from fastapi import FastAPI, HTTPException, status
from pydantic import AnyHttpUrl, BaseModel, Field, field_validator

from control_plane import database


app = FastAPI(
    title="PRakash Cloud API",
    version="0.2.0",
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


class Deployment(BaseModel):
    id: str
    project_name: str
    repository_url: str
    branch: str
    state: DeploymentState
    created_at: datetime
    message: str


database.init_db()


def to_deployment(row: dict) -> Deployment:
    return Deployment(**row)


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
