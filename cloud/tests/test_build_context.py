import io
import zipfile

import pytest

from worker.build_context import prepare_build_context


def make_archive(files):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, body in files.items():
            archive.writestr("demo-abcdef0/" + name, body)
    return buffer.getvalue()


def test_prepares_python_context_without_execution(tmp_path):
    payload = make_archive({"requirements.txt": "fastapi==0.1\n", "app.py": "raise RuntimeError()\n"})

    def downloader(url, sha, destination):
        destination.write_bytes(payload)
        return {"downloaded_bytes": len(payload)}

    result = prepare_build_context(
        "https://github.com/acme/demo", "main", "deploy-1", tmp_path,
        resolver=lambda url, branch: "a" * 40, downloader=downloader,
    )
    assert result["commit_sha"] == "a" * 40
    assert result["profile"]["language"] == "python"
    assert result["build_plan"]["execution_enabled"] is False
    assert list(tmp_path.iterdir()) == []


def test_prepares_react_context(tmp_path):
    payload = make_archive({
        "package.json": '{"dependencies":{"react":"^18"},"scripts":{"build":"vite build"}}'
    })

    def downloader(url, sha, destination):
        destination.write_bytes(payload)
        return {}

    result = prepare_build_context(
        "https://github.com/acme/demo", "main", "deploy-2", tmp_path,
        resolver=lambda url, branch: "b" * 40, downloader=downloader,
    )
    assert result["profile"]["framework"] == "react"
    assert result["build_plan"]["network_enabled"] is False


def test_rejects_archive_with_multiple_top_level_directories(tmp_path):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("one/requirements.txt", "x")
        archive.writestr("two/requirements.txt", "y")

    def downloader(url, sha, destination):
        destination.write_bytes(buffer.getvalue())

    with pytest.raises(ValueError, match="exactly one top-level"):
        prepare_build_context(
            "https://github.com/acme/demo", "main", "deploy-3", tmp_path,
            resolver=lambda url, branch: "c" * 40, downloader=downloader,
        )
    assert list(tmp_path.iterdir()) == []


def test_rejects_invalid_resolved_sha(tmp_path):
    with pytest.raises(ValueError, match="full commit SHA"):
        prepare_build_context(
            "https://github.com/acme/demo", "main", "deploy-4", tmp_path,
            resolver=lambda url, branch: "main",
        )
