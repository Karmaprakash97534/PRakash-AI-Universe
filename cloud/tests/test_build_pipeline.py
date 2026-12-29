import io
import zipfile

from worker.build_pipeline import prepare_build_pipeline


IMAGE = "registry.example/builders/python@sha256:" + "d" * 64


def make_archive():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("sample-abc123/requirements.txt", "fastapi==0.1\n")
        archive.writestr("sample-abc123/app.py", "print('not executed')\n")
    return buffer.getvalue()


def test_pipeline_connects_pinned_preflight_to_manifest_without_execution(tmp_path):
    payload = make_archive()

    def downloader(url, sha, destination):
        destination.write_bytes(payload)
        return {"downloaded_bytes": len(payload)}

    result = prepare_build_pipeline(
        "https://github.com/acme/sample",
        "main",
        "deployment-42",
        tmp_path,
        builder_image_digest=IMAGE,
        resolver=lambda url, branch: "e" * 40,
        downloader=downloader,
    )

    assert result["status"] == "prepared"
    assert result["preflight"]["commit_sha"] == "e" * 40
    assert result["manifest"]["deployment_id"] == "deployment-42"
    assert result["manifest"]["builder_image_digest"] == IMAGE
    assert len(result["manifest_sha256"]) == 64
    assert result["execution_enabled"] is False
    assert list(tmp_path.iterdir()) == []
