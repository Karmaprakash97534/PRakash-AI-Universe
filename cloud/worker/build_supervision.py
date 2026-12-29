"""Preflight workspace accounting and deadline decisions; no process control."""
from __future__ import annotations

import os
import stat
import time
from pathlib import Path
from typing import Any


def inspect_workspace(path: str | Path, max_bytes: int, max_files: int = 10_000) -> dict[str, Any]:
    """Count regular workspace files without following symlinks or executing code.

    This is an accounting check, not a filesystem quota. A production runner
    must enforce a hard disk quota at the isolated worker/runtime boundary.
    """
    if any(not isinstance(value, int) or isinstance(value, bool) or value < 1
           for value in (max_bytes, max_files)):
        raise ValueError("Workspace limits must be positive integers.")
    root = Path(path)
    try:
        root = root.resolve(strict=True)
    except OSError as exc:
        raise ValueError("Workspace does not exist.") from exc
    if not root.is_dir():
        raise ValueError("Workspace path must be a directory.")

    count = 0
    total = 0
    for current, directories, filenames in os.walk(root, topdown=True, followlinks=False):
        base = Path(current)
        for name in list(directories):
            entry = base / name
            mode = entry.lstat().st_mode
            if stat.S_ISLNK(mode) or not stat.S_ISDIR(mode):
                raise ValueError("Workspace contains a symlink or special directory.")
        for name in filenames:
            entry = base / name
            info = entry.lstat()
            if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
                raise ValueError("Workspace contains a symlink or special file.")
            count += 1
            total += info.st_size
            if count > max_files:
                raise ValueError("Workspace exceeds the file-count limit.")
            if total > max_bytes:
                raise ValueError("Workspace exceeds its byte budget.")
    return {"file_count": count, "total_bytes": total, "within_budget": True}


def create_deadline(timeout_seconds: int, *, now: float | None = None) -> float:
    """Return a monotonic deadline for a bounded build timeout."""
    if (not isinstance(timeout_seconds, int) or isinstance(timeout_seconds, bool)
            or not 1 <= timeout_seconds <= 1800):
        raise ValueError("Build timeout must be between 1 and 1800 seconds.")
    start = time.monotonic() if now is None else now
    if not isinstance(start, (int, float)) or isinstance(start, bool):
        raise ValueError("Monotonic start time must be numeric.")
    return float(start) + timeout_seconds


def deadline_status(deadline: float, *, now: float | None = None) -> dict[str, Any]:
    """Report remaining time and whether a deadline has elapsed.

    The caller must independently terminate the workload when expired.
    """
    current = time.monotonic() if now is None else now
    if not isinstance(deadline, (int, float)) or isinstance(deadline, bool):
        raise ValueError("Deadline must be numeric.")
    if not isinstance(current, (int, float)) or isinstance(current, bool):
        raise ValueError("Current monotonic time must be numeric.")
    remaining = max(0.0, float(deadline) - float(current))
    return {"remaining_seconds": remaining, "expired": remaining <= 0.0}
