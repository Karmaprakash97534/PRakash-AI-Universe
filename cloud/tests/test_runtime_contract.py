import copy

import pytest

from worker.runtime_contract import create_runtime_spec, validate_runtime_spec


DIGEST = "registry.example/builders/python@sha256:" + "a" * 64


def sample_plan():
    return {
        "execution_enabled": False,
        "limits": {
            "cpu_count": 1.0,
            "memory_mb": 1024,
            "pids_limit": 256,
            "timeout_seconds": 600,
            "workspace_mb": 2048,
        },
    }


def test_creates_and_validates_hardened_spec():
    spec = create_runtime_spec(sample_plan(), DIGEST)
    validate_runtime_spec(spec)
    assert spec["network_mode"] == "none"
    assert spec["cap_drop"] == ["ALL"]
    assert spec["limits"]["memory_bytes"] == 1024 * 1024 * 1024


@pytest.mark.parametrize("bad_digest", ["python:latest", "registry/image", "registry/image@sha256:ABC"])
def test_rejects_mutable_or_invalid_image_reference(bad_digest):
    with pytest.raises(ValueError, match="sha256 digest"):
        create_runtime_spec(sample_plan(), bad_digest)


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("network_mode", "bridge"),
        ("privileged", True),
        ("read_only_root_filesystem", False),
        ("user", "0:0"),
        ("user", "0:10001"),
        ("user", "root:root"),
        ("user", "10001"),
        ("cap_drop", []),
        ("mounts", ["/:/host"]),
        ("docker_socket_mount", True),
        ("execution_enabled", True),
        ("security_options", ["no-new-privileges:true", "apparmor=unconfined"]),
        ("security_options", "no-new-privileges:true"),
    ],
)
def test_rejects_unsafe_runtime_override(key, value):
    spec = create_runtime_spec(sample_plan(), DIGEST)
    unsafe = copy.deepcopy(spec)
    unsafe[key] = value
    with pytest.raises(ValueError):
        validate_runtime_spec(unsafe)


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("nano_cpus", 4_000_000_001),
        ("nano_cpus", 0),
        ("memory_bytes", 8192 * 1024 * 1024 + 1),
        ("pids_limit", 1025),
        ("timeout_seconds", 1801),
        ("workspace_bytes", 8192 * 1024 * 1024 + 1),
        ("memory_bytes", True),
    ],
)
def test_validator_rejects_mutated_or_excessive_runtime_limits(key, value):
    spec = create_runtime_spec(sample_plan(), DIGEST)
    unsafe = copy.deepcopy(spec)
    unsafe["limits"][key] = value
    with pytest.raises(ValueError):
        validate_runtime_spec(unsafe)


def test_rejects_excessive_resource_limit():
    plan = sample_plan()
    plan["limits"]["memory_mb"] = 999999
    with pytest.raises(ValueError, match="Memory limit"):
        create_runtime_spec(plan, DIGEST)
