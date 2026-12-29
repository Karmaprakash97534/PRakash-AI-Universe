import pytest

from worker.build_policy import create_build_plan


@pytest.mark.parametrize(
    "profile,image",
    [
        ({"language": "python", "framework": "python", "build_tool": "pip"}, "python:3.12-slim"),
        ({"language": "javascript", "framework": "react"}, "node:22-bookworm-slim"),
        ({"language": "javascript", "framework": "node"}, "node:22-bookworm-slim"),
        ({"language": "java", "framework": "spring-boot", "build_tool": "maven"}, "maven:3.9-eclipse-temurin-21"),
        ({"language": "java", "framework": "gradle", "build_tool": "gradle"}, "gradle:8.10-jdk21"),
    ],
)
def test_creates_supported_safe_build_plan(profile, image):
    plan = create_build_plan(profile, "dep-123")
    assert plan.builder_image == image
    assert plan.execution_enabled is False
    assert plan.network_enabled is False
    assert plan.privileged is False
    assert plan.docker_socket_mount is False
    assert plan.host_mounts == ()
    assert plan.run_as_non_root is True
    assert plan.read_only_rootfs is True
    assert plan.limits.cpu_count == 1.0
    assert plan.limits.memory_mb == 1024
    assert plan.limits.timeout_seconds == 600


def test_rejects_unknown_project_profile():
    with pytest.raises(ValueError, match="Unsupported"):
        create_build_plan({"language": "unknown"}, "dep-123")


@pytest.mark.parametrize("deployment_id", ["", "../etc/passwd", "bad id", "x" * 65])
def test_rejects_unsafe_deployment_id(deployment_id):
    with pytest.raises(ValueError, match="deployment ID"):
        create_build_plan({"language": "python"}, deployment_id)


def test_rejects_non_text_command_hint():
    with pytest.raises(ValueError, match="command hint"):
        create_build_plan(
            {"language": "python", "build_command_hint": ["sh", "-c", "evil"]},
            "dep-123",
        )


def test_serializes_plan_without_enabling_execution():
    plan = create_build_plan({"language": "python"}, "dep-123")
    data = plan.to_dict()
    assert data["host_mounts"] == []
    assert data["execution_enabled"] is False
    assert data["limits"]["pids_limit"] == 256
