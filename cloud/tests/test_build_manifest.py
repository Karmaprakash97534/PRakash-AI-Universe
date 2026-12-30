import copy

import pytest

from worker.build_manifest import create_build_manifest


IMAGE = "registry.example/builders/python@sha256:" + "a" * 64


@pytest.fixture
def preflight():
    return {
        "repository_url": "https://github.com/acme/demo",
        "branch": "main",
        "commit_sha": "b" * 40,
        "source": {"file_count": 3, "total_bytes": 128},
        "profile": {"language": "python", "framework": None},
        "build_plan": {
            "deployment_id": "deploy-123",
            "network_enabled": False,
            "privileged": False,
            "docker_socket_mount": False,
            "host_mounts": [],
            "run_as_non_root": True,
            "read_only_rootfs": True,
            "execution_enabled": False,
        },
        "execution_enabled": False,
    }


def test_manifest_is_deterministic_and_pins_builder_image(preflight):
    first = create_build_manifest(preflight, builder_image_digest=IMAGE)
    second = create_build_manifest(copy.deepcopy(preflight), builder_image_digest=IMAGE)
    assert first == second
    assert first["manifest"]["commit_sha"] == "b" * 40
    assert first["manifest"]["builder_image_digest"] == IMAGE
    assert len(first["manifest_sha256"]) == 64
    assert first["execution_enabled"] is False


@pytest.mark.parametrize("image", [
    "python:3.12-slim",
    "registry.example/python:latest",
    "registry.example/python@sha256:ABC",
    "",
])
def test_rejects_mutable_or_invalid_builder_image(preflight, image):
    with pytest.raises(ValueError, match="immutable SHA-256"):
        create_build_manifest(preflight, builder_image_digest=image)


@pytest.mark.parametrize(("path", "value"), [
    (("build_plan", "network_enabled"), True),
    (("build_plan", "privileged"), True),
    (("build_plan", "docker_socket_mount"), True),
    (("build_plan", "run_as_non_root"), False),
    (("build_plan", "read_only_rootfs"), False),
    (("build_plan", "execution_enabled"), True),
    (("execution_enabled",), True),
    (("commit_sha",), "main"),
])
def test_rejects_unsafe_or_unpinned_preflight(preflight, path, value):
    changed = copy.deepcopy(preflight)
    target = changed
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    with pytest.raises(ValueError):
        create_build_manifest(changed, builder_image_digest=IMAGE)


def test_manifest_hash_changes_when_source_revision_changes(preflight):
    first = create_build_manifest(preflight, builder_image_digest=IMAGE)
    changed = copy.deepcopy(preflight)
    changed["commit_sha"] = "c" * 40
    second = create_build_manifest(changed, builder_image_digest=IMAGE)
    assert first["manifest_sha256"] != second["manifest_sha256"]
