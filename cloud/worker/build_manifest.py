"""Create deterministic, provenance-bound manifests for safe build preflight.

This module never builds images or executes repository code. Builder images
must be supplied by an operator as immutable SHA-256 references.
"""
from __future__ import annotations

import hashlib
import json
import re
from typing import Any


SHA_RE = re.compile(r"^[0-9a-f]{40}$")
IMAGE_DIGEST_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9./:_-]*@sha256:[0-9a-f]{64}$")


def create_build_manifest(
    preflight: dict[str, Any],
    *,
    builder_image_digest: str,
) -> dict[str, Any]:
    """Validate preflight provenance and return a stable, hashed build manifest."""
    if not isinstance(preflight, dict):
        raise ValueError("Preflight result must be an object.")
    if preflight.get("execution_enabled") is not False:
        raise ValueError("Only non-executing preflight results are accepted.")

    commit_sha = preflight.get("commit_sha")
    if not isinstance(commit_sha, str) or not SHA_RE.fullmatch(commit_sha):
        raise ValueError("Preflight must contain a lowercase full commit SHA.")

    repository_url = preflight.get("repository_url")
    branch = preflight.get("branch")
    if not isinstance(repository_url, str) or not repository_url.startswith("https://github.com/"):
        raise ValueError("Preflight repository must be an HTTPS GitHub URL.")
    if not isinstance(branch, str) or not branch or len(branch) > 128:
        raise ValueError("Preflight branch is invalid.")

    plan = preflight.get("build_plan")
    if not isinstance(plan, dict):
        raise ValueError("Preflight build plan is missing.")
    deployment_id = plan.get("deployment_id")
    if not isinstance(deployment_id, str) or not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", deployment_id
    ):
        raise ValueError("Build plan deployment ID is invalid.")
    if plan.get("execution_enabled") is not False:
        raise ValueError("Build plan must keep execution disabled.")
    if (
        plan.get("network_enabled") is not False
        or plan.get("privileged") is not False
        or plan.get("docker_socket_mount") is not False
        or plan.get("run_as_non_root") is not True
        or plan.get("read_only_rootfs") is not True
        or plan.get("host_mounts") != []
    ):
        raise ValueError("Build plan violates mandatory isolation policy.")

    if not isinstance(builder_image_digest, str) or not IMAGE_DIGEST_RE.fullmatch(builder_image_digest):
        raise ValueError("Builder image must be pinned by an immutable SHA-256 digest.")

    source = preflight.get("source")
    profile = preflight.get("profile")
    if not isinstance(source, dict) or not isinstance(profile, dict):
        raise ValueError("Preflight source metadata and project profile are required.")
    for key in ("file_count", "total_bytes"):
        value = source.get(key)
        if not isinstance(value, int) or isinstance(value, bool) or value < 0:
            raise ValueError(f"Source metadata field {key} must be a non-negative integer.")

    manifest = {
        "schema_version": 1,
        "deployment_id": deployment_id,
        "repository_url": repository_url,
        "branch": branch,
        "commit_sha": commit_sha,
        "source": {
            "file_count": source["file_count"],
            "total_bytes": source["total_bytes"],
        },
        "profile": profile,
        "builder_image_digest": builder_image_digest,
        "build_plan": plan,
        "execution_enabled": False,
    }
    canonical = json.dumps(manifest, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return {
        "manifest": manifest,
        "manifest_sha256": hashlib.sha256(canonical.encode("utf-8")).hexdigest(),
        "execution_enabled": False,
    }
