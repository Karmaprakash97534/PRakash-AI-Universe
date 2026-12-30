import stat
import zipfile

import pytest

from worker.archive_context import extract_source_zip


def test_extracts_regular_source_zip(tmp_path):
    archive = tmp_path / "source.zip"
    with zipfile.ZipFile(archive, "w") as zipped:
        zipped.writestr("src/main.py", "print('hello')")
        zipped.writestr("README.md", "demo")
    result = extract_source_zip(archive, tmp_path / "out")
    assert result["file_count"] == 2
    assert result["total_bytes"] == len("print('hello')") + len("demo")
    assert result["execution_enabled"] is False
    assert (tmp_path / "out/src/main.py").read_text() == "print('hello')"


@pytest.mark.parametrize("name", ["../escape.txt", "/absolute.txt", "C:/drive.txt", "folder\\escape.txt"])
def test_rejects_unsafe_paths(tmp_path, name):
    archive = tmp_path / "bad.zip"
    with zipfile.ZipFile(archive, "w") as zipped:
        zipped.writestr(name, "bad")
    with pytest.raises(ValueError, match="path"):
        extract_source_zip(archive, tmp_path / "out")
    assert not (tmp_path / "out").exists()


def test_rejects_symlink_entry(tmp_path):
    archive = tmp_path / "link.zip"
    info = zipfile.ZipInfo("link")
    info.create_system = 3
    info.external_attr = (stat.S_IFLNK | 0o777) << 16
    with zipfile.ZipFile(archive, "w") as zipped:
        zipped.writestr(info, "../outside")
    with pytest.raises(ValueError, match="symlink"):
        extract_source_zip(archive, tmp_path / "out")


def test_enforces_file_count_and_expanded_size(tmp_path):
    archive = tmp_path / "source.zip"
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_STORED) as zipped:
        zipped.writestr("a.txt", "1234")
        zipped.writestr("b.txt", "5678")
    with pytest.raises(ValueError, match="file-count"):
        extract_source_zip(archive, tmp_path / "out-count", max_files=1)
    with pytest.raises(ValueError, match="expanded-size"):
        extract_source_zip(archive, tmp_path / "out-size", max_bytes=7)


def test_rejects_existing_destination_and_invalid_zip(tmp_path):
    archive = tmp_path / "source.zip"
    with zipfile.ZipFile(archive, "w") as zipped:
        zipped.writestr("a.txt", "ok")
    destination = tmp_path / "existing"
    destination.mkdir()
    with pytest.raises(ValueError, match="destination"):
        extract_source_zip(archive, destination)
    broken = tmp_path / "broken.zip"
    broken.write_text("not a zip")
    with pytest.raises(ValueError, match="valid ZIP"):
        extract_source_zip(broken, tmp_path / "broken-out")


def test_rejects_invalid_limits(tmp_path):
    archive = tmp_path / "source.zip"
    with zipfile.ZipFile(archive, "w") as zipped:
        zipped.writestr("a.txt", "ok")
    with pytest.raises(ValueError, match="positive"):
        extract_source_zip(archive, tmp_path / "out", max_bytes=0)
