"""Pinned-commit GitHub source acquisition; never extracts or executes code."""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from pathlib import Path
from typing import Callable
from urllib.parse import quote, urlsplit


OWNER_REPO = re.compile(r"^[A-Za-z0-9_.-]+$")
COMMIT_RE = re.compile(r"^[0-9a-fA-F]{40}$")
MAX_ARCHIVE_BYTES = 100 * 1024 * 1024
_TIMEOUT_SECONDS = 20


def parse_github_repository(repository_url: str) -> tuple[str, str]:
    """Accept only a plain HTTPS github.com/owner/repository URL."""
    parsed = urlsplit(repository_url)
    if (
        parsed.scheme != "https"
        or parsed.hostname not in {"github.com", "www.github.com"}
        or parsed.username is not None
        or parsed.password is not None
        or parsed.port is not None
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("Only plain HTTPS GitHub repository URLs are supported.")
    parts = [part for part in parsed.path.split("/") if part]
    if len(parts) != 2:
        raise ValueError("Repository URL must contain exactly owner and repository.")
    owner, repository = parts
    if repository.endswith(".git"):
        repository = repository[:-4]
    if not OWNER_REPO.fullmatch(owner) or not OWNER_REPO.fullmatch(repository):
        raise ValueError("Repository owner or name contains unsupported characters.")
    if owner in {".", ".."} or repository in {".", ".."}:
        raise ValueError("Invalid GitHub repository path.")
    return owner, repository


def resolve_commit_sha(
    repository_url: str,
    branch: str,
    *,
    opener: Callable = urllib.request.urlopen,
) -> str:
    """Resolve a branch using GitHub's API and return its immutable commit SHA."""
    owner, repository = parse_github_repository(repository_url)
    if (
        not branch
        or len(branch) > 128
        or branch != branch.strip()
        or any(char in branch for char in (" ", "~", "^", ":", "?", "*", "[", "\\"))
        or ".." in branch
        or branch.startswith("/")
        or branch.endswith(("/", "."))
    ):
        raise ValueError("Invalid branch name.")
    encoded_branch = quote(branch, safe="")
    url = f"https://api.github.com/repos/{owner}/{repository}/commits/{encoded_branch}"
    request = urllib.request.Request(
        url,
        headers={"Accept": "application/vnd.github+json", "User-Agent": "PRakash-Cloud"},
    )
    try:
        with opener(request, timeout=_TIMEOUT_SECONDS) as response:
            payload = json.loads(response.read(1024 * 1024).decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("Unable to resolve GitHub branch to a commit.") from exc
    sha = payload.get("sha") if isinstance(payload, dict) else None
    if not isinstance(sha, str) or not COMMIT_RE.fullmatch(sha):
        raise ValueError("GitHub returned an invalid commit SHA.")
    return sha.lower()


def download_commit_archive(
    repository_url: str,
    commit_sha: str,
    destination: str | Path,
    *,
    max_bytes: int = MAX_ARCHIVE_BYTES,
    opener: Callable = urllib.request.urlopen,
) -> dict[str, object]:
    """Download a ZIP for a full immutable commit SHA to a new local file."""
    owner, repository = parse_github_repository(repository_url)
    if not isinstance(commit_sha, str) or not COMMIT_RE.fullmatch(commit_sha):
        raise ValueError("A full 40-character commit SHA is required.")
    if not isinstance(max_bytes, int) or isinstance(max_bytes, bool) or max_bytes < 1:
        raise ValueError("Archive byte limit must be a positive integer.")
    target = Path(destination)
    if target.exists() or target.is_symlink():
        raise ValueError("Archive destination must not already exist.")
    url = (
        f"https://codeload.github.com/{quote(owner, safe='')}/"
        f"{quote(repository, safe='')}/zip/{commit_sha.lower()}"
    )
    request = urllib.request.Request(url, headers={"User-Agent": "PRakash-Cloud"})
    total = 0
    try:
        with opener(request, timeout=_TIMEOUT_SECONDS) as response:
            with target.open("xb") as output:
                while True:
                    chunk = response.read(min(1024 * 1024, max_bytes - total + 1))
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > max_bytes:
                        raise ValueError("GitHub source archive exceeds the download-size limit.")
                    output.write(chunk)
    except Exception:
        try:
            target.unlink(missing_ok=True)
        except OSError:
            pass
        raise
    return {
        "archive_path": str(target),
        "repository": f"{owner}/{repository}",
        "commit_sha": commit_sha.lower(),
        "downloaded_bytes": total,
        "execution_enabled": False,
    }
