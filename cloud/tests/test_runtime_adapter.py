import copy

import pytest

from worker.runtime_adapter import build_docker_create_payload
from worker.runtime_contract import create_runtime_spec


DIGEST = "registry.example/builders/python@sha256:" + "b" * 64


def runtime_spec():
    plan = {
        "execution_enabled": False,
        "limits": {
            "cpu_count": 2,
            "memory_mb": 2048,
            "pids_limit": 128,
            "timeout_seconds": 900,
            "workspace_mb": 1024,
        },
    }
    return create_runtime_spec(plan, DIGEST)


def test_builds_restrictive_docker_create_payload_without_execution():
    payload = build_docker_create_payload(runtime_spec())
    host = payload["HostConfig"]

    assert payload["Image"] == DIGEST
    assert payload["User"] == "10001:10001"
    assert host["NetworkMode"] == "none"
    assert host["Privileged"] is False
    assert host["ReadonlyRootfs"] is True
    assert host["CapDrop"] == ["ALL"]
    assert host["SecurityOpt"] == ["no-new-privileges:true"]
    assert host["NanoCpus"] == 2_000_000_000
    assert host["Memory"] == 2048 * 1024 * 1024
    assert host["PidsLimit"] == 128
    assert host["Binds"] == []
    assert host["Mounts"] == []
    assert host["PortBindings"] == {}
    assert host["PublishAllPorts"] is False
    assert "Cmd" not in payload
    assert "Entrypoint" not in payload


@pytest.mark.parametrize(
    ("path", "value"),
    [
        (("network_mode",), "bridge"),
        (("privileged",), True),
        (("limits", "memory_bytes"), 99 * 1024 * 1024 * 1024),
    ],
)
def test_adapter_rejects_invalid_runtime_contract(path, value):
    spec = copy.deepcopy(runtime_spec())
    target = spec
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    with pytest.raises(ValueError):
        build_docker_create_payload(spec)
