"""End-to-end non-executing build preparation and manifest generation."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

from worker.build_context import prepare_build_context
from worker.build_manifest import create_build_manifest
from worker.source_acquisition import download_commit_archive, resolve_commit_sha


def prepare_build_pipeline(
    repository_url: str,
    branch: str,
    deployment_id: str,
    workspace: str | Path,
    *,
    builder_image_digest: str,
    resolver: Callable[..., str] = resolve_commit_sha,
    downloader: Callable[..., dict[str, object]] = download_commit_archive,
) -> dict[str, Any]:
    """Prepare pinned source and deterministic manifest; never execute a build."""
    preflight = prepare_build_context(
        repository_url,
        branch,
        deployment_id,
        workspace,
        resolver=resolver,
        downloader=downloader,
    )
    prepared = create_build_manifest(
        preflight,
        builder_image_digest=builder_image_digest,
    )
    return {
        "preflight": preflight,
        "manifest": prepared["manifest"],
        "manifest_sha256": prepared["manifest_sha256"],
        "execution_enabled": False,
        "status": "prepared",
    }
