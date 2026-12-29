"""Safe-by-default build policy planning for isolated PRakash Cloud workers.

This module creates a declarative plan only. It does not start Docker or execute
customer code. A future runner must enforce every limit at the container/runtime
boundary and must not mount the host Docker socket or privileged devices.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from typing import Any


DEPLOYMENT_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")

# Only trusted, operator-maintained builder images may be selected here.
BUILDER_IMAGES = {
    "python": "python:3.12-slim",
    "node": "node:22-bookworm-slim",
    "react": "node:22-bookworm-slim",
    "java-maven": "maven:3.9-eclipse-temurin-21",
    "java-gradle": "gradle:8.10-jdk21",
}


@dataclass(frozen=True)
class BuildLimits:
    cpu_count: float = 1.0
    memory_mb: int = 1024
    pids_limit: int = 256
    timeout_seconds: int = 600
    workspace_mb: int = 2048


@dataclass(frozen=True)
class BuildPlan:
    deployment_id: str
    builder_image: str
    build_command_hint: str | None
    limits: BuildLimits
    network_enabled: bool
    privileged: bool
    docker_socket_mount: bool
    host_mounts: tuple[str, ...]
    run_as_non_root: bool
    read_only_rootfs: bool
    execution_enabled: bool = False

    def to_dict(self) -> dict[str, Any]:
        value = asdict(self)
        value["host_mounts"] = list(self.host_mounts)
        return value


def create_build_plan(profile: dict[str, Any], deployment_id: str) -> BuildPlan:
    """Create a conservative, non-executable plan from a detected project profile."""
    if not DEPLOYMENT_ID_PATTERN.fullmatch(deployment_id):
        raise ValueError("Invalid deployment ID.")

    language = profile.get("language")
    framework = profile.get("framework")
    build_tool = profile.get("build_tool")

    if language == "python":
        image = BUILDER_IMAGES["python"]
    elif language == "javascript" and framework == "react":
        image = BUILDER_IMAGES["react"]
    elif language == "javascript":
        image = BUILDER_IMAGES["node"]
    elif language == "java" and build_tool == "maven":
        image = BUILDER_IMAGES["java-maven"]
    elif language == "java" and build_tool == "gradle":
        image = BUILDER_IMAGES["java-gradle"]
    else:
        raise ValueError("Unsupported or unrecognised project profile.")

    command = profile.get("build_command_hint")
    if command is not None and not isinstance(command, str):
        raise ValueError("Build command hint must be text or null.")

    return BuildPlan(
        deployment_id=deployment_id,
        builder_image=image,
        build_command_hint=command,
        limits=BuildLimits(),
        network_enabled=False,
        privileged=False,
        docker_socket_mount=False,
        host_mounts=(),
        run_as_non_root=True,
        read_only_rootfs=True,
        execution_enabled=False,
    )
