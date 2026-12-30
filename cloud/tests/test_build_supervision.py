import os

import pytest

from worker.build_supervision import create_deadline, deadline_status, inspect_workspace


def test_workspace_accounting_accepts_files_within_budget(tmp_path):
    (tmp_path / "a.txt").write_text("hello")
    (tmp_path / "b.txt").write_bytes(b"1234")
    result = inspect_workspace(tmp_path, max_bytes=9, max_files=2)
    assert result == {"file_count": 2, "total_bytes": 9, "within_budget": True}


def test_workspace_accounting_rejects_excess_bytes_and_files(tmp_path):
    (tmp_path / "a.txt").write_text("12345")
    with pytest.raises(ValueError, match="byte budget"):
        inspect_workspace(tmp_path, max_bytes=4)
    with pytest.raises(ValueError, match="file-count"):
        inspect_workspace(tmp_path, max_bytes=10, max_files=0)


def test_workspace_rejects_symlinks(tmp_path):
    target = tmp_path / "target"
    target.write_text("data")
    link = tmp_path / "link"
    try:
        link.symlink_to(target)
    except (OSError, NotImplementedError):
        pytest.skip("Symlinks are unavailable on this platform.")
    with pytest.raises(ValueError, match="symlink"):
        inspect_workspace(tmp_path, max_bytes=100)


def test_deadline_reports_remaining_and_expired():
    deadline = create_deadline(10, now=100.0)
    assert deadline_status(deadline, now=104.0) == {
        "remaining_seconds": 6.0, "expired": False
    }
    assert deadline_status(deadline, now=110.0) == {
        "remaining_seconds": 0.0, "expired": True
    }


@pytest.mark.parametrize("timeout", [0, 1801, True, 1.5])
def test_deadline_rejects_invalid_timeout(timeout):
    with pytest.raises(ValueError):
        create_deadline(timeout, now=0.0)
