"""Validate a strict container runtime contract; this module never launches containers."""
from __future__ import annotations

import re
from typing import Any

_DIGEST_IMAGE = re.compile(r"^[A-Za-z0-9._/:+-]+@sha256:[0-9a-f]{64}$")
_NON_ROOT_USER = re.compile(r"^[1-9][0-9]*:[0-9]+$")

_MAX_NANO_CPUS = 4_000_000_000
_MAX_MEMORY_BYTES = 8192 * 1024 * 1024
_MAX_PIDS = 1024
_MAX_TIMEOUT_SECONDS = 1800
_MAX_WORKSPACE_BYTES = 8192 * 1024 * 1024


def create_runtime_spec(plan: dict[str, Any], image_digest: str) -> dict[str, Any]:
    """Build a Docker-neutral, deny-by-default runtime specification.

    The image must be an operator-approved immutable digest. The returned
    specification is a contract for a future isolated runtime adapter only.
    """
    if not isinstance(image_digest, str) or not _DIGEST_IMAGE.fullmatch(image_digest):
        raise ValueError("Builder image must be pinned by a lowercase sha256 digest.")
    limits = plan.get("limits")
    if not isinstance(limits, dict):
        raise ValueError("Build plan is missing resource limits.")
    cpu = limits.get("cpu_count")
    memory = limits.get("memory_mb")
    pids = limits.get("pids_limit")
    timeout = limits.get("timeout_seconds")
    workspace = limits.get("workspace_mb")
    if not isinstance(cpu, (int, float)) or isinstance(cpu, bool) or not 0 < cpu <= 4:
        raise ValueError("CPU limit is outside the permitted range.")
    for value, maximum, label in (
        (memory, 8192, "memory"),
        (pids, 1024, "process"),
        (timeout, 1800, "timeout"),
        (workspace, 8192, "workspace"),
    ):
        if not isinstance(value, int) or isinstance(value, bool) or not 1 <= value <= maximum:
            raise ValueError(f"{label.capitalize()} limit is outside the permitted range.")
    if plan.get("execution_enabled") is not False:
        raise ValueError("Build plan must remain non-executable at preflight time.")
    return {
        "image": image_digest,
        "network_mode": "none",
        "privileged": False,
        "read_only_root_filesystem": True,
        "user": "10001:10001",
        "cap_drop": ["ALL"],
        "security_options": ["no-new-privileges:true"],
        "mounts": [],
        "docker_socket_mount": False,
        "limits": {
            "nano_cpus": int(float(cpu) * 1_000_000_000),
            "memory_bytes": memory * 1024 * 1024,
            "pids_limit": pids,
            "timeout_seconds": timeout,
            "workspace_bytes": workspace * 1024 * 1024,
        },
        "execution_enabled": False,
    }


def validate_runtime_spec(spec: dict[str, Any]) -> None:
    """Reject runtime specs that violate mandatory isolation invariants."""
    if not isinstance(spec, dict):
        raise ValueError("Runtime specification must be an object.")
    image = spec.get("image")
    if not isinstance(image, str) or not _DIGEST_IMAGE.fullmatch(image):
        raise ValueError("Runtime image is not pinned by digest.")
    if spec.get("network_mode") != "none":
        raise ValueError("Build network must be disabled.")
    if spec.get("privileged") is not False:
        raise ValueError("Privileged containers are forbidden.")
    if spec.get("read_only_root_filesystem") is not True:
        raise ValueError("Read-only root filesystem is required.")
    user = spec.get("user")
    if not isinstance(user, str) or not _NON_ROOT_USER.fullmatch(user):
        raise ValueError("A numeric non-root UID:GID runtime user is required.")
    if spec.get("cap_drop") != ["ALL"]:
        raise ValueError("All Linux capabilities must be dropped.")
    if spec.get("security_options") != ["no-new-privileges:true"]:
        raise ValueError("Only the required no-new-privileges security option is allowed.")
    if spec.get("mounts") != [] or spec.get("docker_socket_mount") is not False:
        raise ValueError("Host and Docker socket mounts are forbidden.")
    if spec.get("execution_enabled") is not False:
        raise ValueError("This contract cannot enable execution.")

    limits = spec.get("limits")
    if not isinstance(limits, dict):
        raise ValueError("Runtime limits must be an object.")
    bounds = (
        ("nano_cpus", _MAX_NANO_CPUS),
        ("memory_bytes", _MAX_MEMORY_BYTES),
        ("pids_limit", _MAX_PIDS),
        ("timeout_seconds", _MAX_TIMEOUT_SECONDS),
        ("workspace_bytes", _MAX_WORKSPACE_BYTES),
    )
    for key, maximum in bounds:
        value = limits.get(key)
        if not isinstance(value, int) or isinstance(value, bool) or not 1 <= value <= maximum:
            raise ValueError(f"Runtime {key} must be a positive integer within the permitted maximum.")
