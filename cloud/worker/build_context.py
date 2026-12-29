"""Compose safe GitHub source preparation into a non-executing build preflight."""
from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any, Callable

from worker.archive_context import extract_source_zip
from worker.build_policy import create_build_plan
from worker.project_detector import detect_project
from worker.safe_context import validate_source_tree
from worker.source_acquisition import download_commit_archive, resolve_commit_sha


def prepare_build_context(
    repository_url: str,
    branch: str,
    deployment_id: str,
    workspace: str | Path,
    *,
    resolver: Callable[..., str] = resolve_commit_sha,
    downloader: Callable[..., dict[str, object]] = download_commit_archive,
) -> dict[str, Any]:
    """Fetch a pinned commit and prepare a bounded, validated source context.

    The workspace must already exist and be dedicated to this job. A unique
    temporary job directory is created inside it and removed before returning.
    Repository contents are never executed.
    """
    root = Path(workspace)
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Workspace must be an existing, non-symlink directory.")
    root = root.resolve(strict=True)
    sha = resolver(repository_url, branch)
    if not isinstance(sha, str) or len(sha) != 40 or any(
        char not in "0123456789abcdef" for char in sha.lower()
    ):
        raise ValueError("Resolver did not return a full commit SHA.")

    with tempfile.TemporaryDirectory(prefix="prakash-preflight-", dir=root) as job_dir:
        job = Path(job_dir)
        archive = job / "source.zip"
        extracted = job / "extracted"
        downloader(repository_url, sha, archive)
        extraction = extract_source_zip(archive, extracted)
        entries = list(extracted.iterdir())
        if len(entries) != 1 or entries[0].is_symlink() or not entries[0].is_dir():
            raise ValueError("GitHub archive must contain exactly one top-level project directory.")
        project_root = entries[0]
        source = validate_source_tree(project_root)
        profile = detect_project(project_root)
        if profile.get("language") == "unknown":
            raise ValueError("Repository project type is not supported for build preflight.")
        plan = create_build_plan(profile, deployment_id)
        return {
            "repository_url": repository_url,
            "branch": branch,
            "commit_sha": sha.lower(),
            "source": {
                "file_count": source["file_count"],
                "total_bytes": source["total_bytes"],
                "archive_file_count": extraction["file_count"],
                "archive_total_bytes": extraction["total_bytes"],
            },
            "profile": profile,
            "build_plan": plan.to_dict(),
            "execution_enabled": False,
        }
