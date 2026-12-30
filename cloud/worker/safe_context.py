"""Validate an already-extracted source tree without executing customer code."""
from __future__ import annotations

import os
import stat
from pathlib import Path
from typing import Any


DEFAULT_MAX_FILES = 10_000
DEFAULT_MAX_BYTES = 100 * 1024 * 1024


def validate_source_tree(
    source_dir: str | Path,
    *,
    max_files: int = DEFAULT_MAX_FILES,
    max_bytes: int = DEFAULT_MAX_BYTES,
) -> dict[str, Any]:
    """Return bounded source-tree metadata; reject links and special files.

    The caller is responsible for obtaining/extracting the source safely. This
    function never follows symlinks, reads file contents, or executes anything.
    """
    root = Path(source_dir)
    if max_files < 1 or max_bytes < 1:
        raise ValueError("Source limits must be positive integers.")
    try:
        root = root.resolve(strict=True)
    except OSError as exc:
        raise ValueError("Source directory does not exist.") from exc
    if not root.is_dir():
        raise ValueError("Source path is not a directory.")

    file_count = 0
    total_bytes = 0
    for current, directories, filenames in os.walk(root, topdown=True, followlinks=False):
        current_path = Path(current)
        for name in list(directories):
            path = current_path / name
            try:
                mode = path.lstat().st_mode
            except OSError as exc:
                raise ValueError("Unable to inspect source directory entry.") from exc
            if stat.S_ISLNK(mode) or not stat.S_ISDIR(mode):
                raise ValueError("Source tree contains a symlink or special entry.")
        for name in filenames:
            path = current_path / name
            try:
                info = path.lstat()
            except OSError as exc:
                raise ValueError("Unable to inspect source file.") from exc
            if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
                raise ValueError("Source tree contains a symlink or special file.")
            file_count += 1
            total_bytes += info.st_size
            if file_count > max_files:
                raise ValueError("Source tree exceeds the file-count limit.")
            if total_bytes > max_bytes:
                raise ValueError("Source tree exceeds the expanded-size limit.")

    return {
        "root": str(root),
        "file_count": file_count,
        "total_bytes": total_bytes,
        "validated": True,
        "execution_enabled": False,
    }
