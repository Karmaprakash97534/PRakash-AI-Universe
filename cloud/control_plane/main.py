"""PRakash Cloud MVP control-plane API.

This starter records deployment requests only. It intentionally does not execute
untrusted repository code or launch containers.
"""
from datetime import datetime, timezone
from enum import Enum
from typing import Dict, List
from uuid import uuid4

from fastapi import FastAPI, HTTPException, status
from pydantic import AnyHttpUrl, BaseModel, Field, field_validator


app = FastAPI(
    title="PRakash Cloud API",
    version="0.1.0",
    description="Early control-plane scaffold for PRakash Cloud.",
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


# Temporary in-memory store. Replace with PostgreSQL before multi-user use.
deployments: Dict[str, Deployment] = {}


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
    deployment = Deployment(
        id=deployment_id,
        project_name=payload.project_name,
        repository_url=str(payload.repository_url),
        branch=payload.branch,
        state=DeploymentState.QUEUED,
        created_at=datetime.now(timezone.utc),
        message="Request accepted. Build worker integration is not enabled yet.",
    )
    deployments[deployment_id] = deployment
    return deployment


@app.get("/api/v1/deployments", response_model=List[Deployment])
def list_deployments() -> List[Deployment]:
    return sorted(
        deployments.values(),
        key=lambda item: item.created_at,
        reverse=True,
    )


@app.get("/api/v1/deployments/{deployment_id}", response_model=Deployment)
def get_deployment(deployment_id: str) -> Deployment:
    deployment = deployments.get(deployment_id)
    if deployment is None:
        raise HTTPException(status_code=404, detail="Deployment not found")
    return deployment
