"""Translate a validated runtime contract into a Docker create payload only.

This module has no Docker client and never creates, starts, or executes containers.
"""
from __future__ import annotations

from typing import Any

from worker.runtime_contract import validate_runtime_spec


def build_docker_create_payload(spec: dict[str, Any]) -> dict[str, Any]:
    """Return a restrictive Docker Engine create-container request body.

    The caller must treat this as a review artifact. This function does not
    submit the payload to a daemon, create a container, or call the start API.
    Workspace quotas and wall-clock timeout require separate enforcement.
    """
    validate_runtime_spec(spec)
    limits = spec["limits"]
    return {
        "Image": spec["image"],
        "User": spec["user"],
        "AttachStdout": True,
        "AttachStderr": True,
        "OpenStdin": False,
        "StdinOnce": False,
        "Tty": False,
        "HostConfig": {
            "NetworkMode": "none",
            "Privileged": False,
            "ReadonlyRootfs": True,
            "CapDrop": ["ALL"],
            "SecurityOpt": ["no-new-privileges:true"],
            "NanoCpus": limits["nano_cpus"],
            "Memory": limits["memory_bytes"],
            "PidsLimit": limits["pids_limit"],
            "Binds": [],
            "Mounts": [],
            "PortBindings": {},
            "PublishAllPorts": False,
        },
    }
