import pytest

from worker.safe_context import validate_source_tree


def test_validates_regular_source_tree(tmp_path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "main.py").write_text("print('hello')", encoding="utf-8")
    result = validate_source_tree(tmp_path)
    assert result["file_count"] == 1
    assert result["total_bytes"] == len("print('hello')")
    assert result["validated"] is True
    assert result["execution_enabled"] is False


def test_rejects_missing_or_non_directory_path(tmp_path):
    with pytest.raises(ValueError):
        validate_source_tree(tmp_path / "missing")
    file_path = tmp_path / "file.txt"
    file_path.write_text("x", encoding="utf-8")
    with pytest.raises(ValueError):
        validate_source_tree(file_path)


def test_rejects_file_symlink(tmp_path):
    target = tmp_path / "target.txt"
    target.write_text("safe", encoding="utf-8")
    link = tmp_path / "link.txt"
    link.symlink_to(target)
    with pytest.raises(ValueError, match="symlink"):
        validate_source_tree(tmp_path)


def test_rejects_directory_symlink(tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.txt").write_text("secret", encoding="utf-8")
    link = tmp_path / "linked"
    link.symlink_to(outside, target_is_directory=True)
    with pytest.raises(ValueError, match="symlink"):
        validate_source_tree(tmp_path)


def test_enforces_file_count_and_expanded_size_limits(tmp_path):
    (tmp_path / "one.txt").write_text("1234", encoding="utf-8")
    (tmp_path / "two.txt").write_text("5678", encoding="utf-8")
    with pytest.raises(ValueError, match="file-count"):
        validate_source_tree(tmp_path, max_files=1)
    with pytest.raises(ValueError, match="size"):
        validate_source_tree(tmp_path, max_bytes=7)


def test_rejects_invalid_limits(tmp_path):
    with pytest.raises(ValueError, match="positive"):
        validate_source_tree(tmp_path, max_files=0)
