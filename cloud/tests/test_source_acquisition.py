import io
import json
import urllib.error

import pytest

from worker.source_acquisition import (
    download_commit_archive,
    parse_github_repository,
    resolve_commit_sha,
)


class FakeResponse:
    def __init__(self, data):
        self.data = data
        self.offset = 0

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, size=-1):
        if size < 0:
            size = len(self.data) - self.offset
        part = self.data[self.offset:self.offset + size]
        self.offset += len(part)
        return part


def test_parses_github_repository_url():
    assert parse_github_repository("https://github.com/acme/demo.git") == ("acme", "demo")


@pytest.mark.parametrize("url", [
    "http://github.com/acme/demo",
    "https://evil.example/acme/demo",
    "https://user:pass@github.com/acme/demo",
    "https://github.com:444/acme/demo",
    "https://github.com/acme/demo?x=1",
    "https://github.com/acme/demo/tree/main",
])
def test_rejects_unsafe_repository_urls(url):
    with pytest.raises(ValueError):
        parse_github_repository(url)


def test_resolves_branch_to_full_commit_sha():
    sha = "a" * 40
    seen = {}

    def opener(request, timeout):
        seen["url"] = request.full_url
        seen["timeout"] = timeout
        return FakeResponse(json.dumps({"sha": sha}).encode())

    result = resolve_commit_sha("https://github.com/acme/demo", "feature/new-ui", opener=opener)
    assert result == sha
    assert "/commits/feature%2Fnew-ui" in seen["url"]


def test_rejects_invalid_branch_and_invalid_sha_response():
    with pytest.raises(ValueError):
        resolve_commit_sha("https://github.com/acme/demo", "../main", opener=lambda *a, **k: None)
    with pytest.raises(ValueError, match="invalid commit SHA"):
        resolve_commit_sha(
            "https://github.com/acme/demo", "main",
            opener=lambda *a, **k: FakeResponse(b'{"sha":"short"}'),
        )


def test_downloads_archive_for_pinned_sha(tmp_path):
    payload = b"zip-placeholder"
    seen = {}

    def opener(request, timeout):
        seen["url"] = request.full_url
        return FakeResponse(payload)

    target = tmp_path / "source.zip"
    result = download_commit_archive(
        "https://github.com/acme/demo", "b" * 40, target, opener=opener
    )
    assert target.read_bytes() == payload
    assert result["downloaded_bytes"] == len(payload)
    assert result["execution_enabled"] is False
    assert "/zip/" + "b" * 40 in seen["url"]


def test_download_enforces_size_and_cleans_partial_file(tmp_path):
    target = tmp_path / "too-large.zip"
    with pytest.raises(ValueError, match="download-size"):
        download_commit_archive(
            "https://github.com/acme/demo", "c" * 40, target,
            max_bytes=3, opener=lambda *a, **k: FakeResponse(b"12345"),
        )
    assert not target.exists()


def test_download_requires_full_sha_and_new_destination(tmp_path):
    with pytest.raises(ValueError, match="full 40-character"):
        download_commit_archive("https://github.com/acme/demo", "main", tmp_path / "x.zip")
    target = tmp_path / "exists.zip"
    target.write_bytes(b"x")
    with pytest.raises(ValueError, match="must not already exist"):
        download_commit_archive("https://github.com/acme/demo", "d" * 40, target)
