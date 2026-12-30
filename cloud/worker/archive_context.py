"""Bounded, path-safe ZIP source extraction for PRakash Cloud preflight."""
from __future__ import annotations

import shutil
import stat
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any


DEFAULT_MAX_FILES = 10_000
DEFAULT_MAX_BYTES = 100 * 1024 * 1024
DEFAULT_MAX_FILE_BYTES = 25 * 1024 * 1024
DEFAULT_MAX_COMPRESSION_RATIO = 200


def _safe_member_path(name: str) -> PurePosixPath:
    if not name or "\\" in name or name.startswith("/"):
        raise ValueError("Archive contains an unsafe member path.")
    path = PurePosixPath(name)
    if any(part in ("", ".", "..") for part in path.parts):
        raise ValueError("Archive contains an unsafe member path.")
    if path.parts and ":" in path.parts[0]:
        raise ValueError("Archive contains a drive-qualified member path.")
    return path


def extract_source_zip(
    archive_path: str | Path,
    destination: str | Path,
    *,
    max_files: int = DEFAULT_MAX_FILES,
    max_bytes: int = DEFAULT_MAX_BYTES,
    max_file_bytes: int = DEFAULT_MAX_FILE_BYTES,
    max_compression_ratio: int = DEFAULT_MAX_COMPRESSION_RATIO,
) -> dict[str, Any]:
    """Extract regular files from a ZIP into a new directory under strict limits.

    Rejects traversal, symlinks, special entries, encrypted members, and
    oversized/high-ratio entries. The extracted source is never executed.
    """
    limits = (max_files, max_bytes, max_file_bytes, max_compression_ratio)
    if any(not isinstance(value, int) or isinstance(value, bool) or value < 1 for value in limits):
        raise ValueError("Archive limits must be positive integers.")

    archive = Path(archive_path)
    target = Path(destination)
    if not archive.is_file():
        raise ValueError("Source archive does not exist or is not a file.")
    if target.exists() or target.is_symlink():
        raise ValueError("Extraction destination must not already exist.")

    try:
        with zipfile.ZipFile(archive, "r") as zipped:
            entries = zipped.infolist()
            file_entries = [entry for entry in entries if not entry.is_dir()]
            if len(file_entries) > max_files:
                raise ValueError("Archive exceeds the file-count limit.")

            total_declared = 0
            for entry in entries:
                member = _safe_member_path(entry.filename)
                mode = (entry.external_attr >> 16) & 0xFFFF
                kind = stat.S_IFMT(mode)
                if kind not in (0, stat.S_IFREG, stat.S_IFDIR):
                    raise ValueError("Archive contains a symlink or special entry.")
                if entry.flag_bits & 0x1:
                    raise ValueError("Encrypted archive entries are not supported.")
                if entry.is_dir() and kind not in (0, stat.S_IFDIR):
                    raise ValueError("Archive directory entry has an invalid type.")
                if not entry.is_dir():
                    if kind == stat.S_IFDIR:
                        raise ValueError("Archive file entry has an invalid type.")
                    if entry.file_size > max_file_bytes:
                        raise ValueError("Archive contains a file above the per-file size limit.")
                    if entry.file_size and entry.compress_size == 0:
                        raise ValueError("Archive contains an invalid compression size.")
                    if entry.compress_size and entry.file_size / entry.compress_size > max_compression_ratio:
                        raise ValueError("Archive exceeds the compression-ratio limit.")
                    total_declared += entry.file_size
                    if total_declared > max_bytes:
                        raise ValueError("Archive exceeds the expanded-size limit.")

            target.mkdir(parents=True, exist_ok=False)
            extracted_bytes = 0
            extracted_files = 0
            try:
                root = target.resolve(strict=True)
                for entry in entries:
                    member = _safe_member_path(entry.filename)
                    output = root.joinpath(*member.parts)
                    if entry.is_dir():
                        output.mkdir(parents=True, exist_ok=True)
                        continue
                    output.parent.mkdir(parents=True, exist_ok=True)
                    resolved_parent = output.parent.resolve(strict=True)
                    if resolved_parent != root and root not in resolved_parent.parents:
                        raise ValueError("Archive member escapes extraction destination.")
                    written = 0
                    with zipped.open(entry, "r") as source, output.open("xb") as sink:
                        while True:
                            chunk = source.read(1024 * 1024)
                            if not chunk:
                                break
                            written += len(chunk)
                            extracted_bytes += len(chunk)
                            if written > max_file_bytes or extracted_bytes > max_bytes:
                                raise ValueError("Archive expanded beyond configured size limits.")
                            sink.write(chunk)
                    if written != entry.file_size:
                        raise ValueError("Archive member size did not match its directory entry.")
                    extracted_files += 1
            except Exception:
                shutil.rmtree(target, ignore_errors=True)
                raise
    except zipfile.BadZipFile as exc:
        raise ValueError("Source archive is not a valid ZIP file.") from exc

    return {
        "root": str(target.resolve()),
        "file_count": extracted_files,
        "total_bytes": extracted_bytes,
        "validated": True,
        "execution_enabled": False,
    }
