"""Non-executing project detector for PRakash Cloud worker preflight.

Only reads a small allowlist of manifest files. It never runs package managers,
build scripts, Docker, shell commands, or customer-provided code.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any


MAX_MANIFEST_BYTES = 1_000_000


def _read_text(root: Path, name: str) -> str | None:
    candidate = root / name
    try:
        resolved_root = root.resolve(strict=True)
        resolved = candidate.resolve(strict=True)
        if resolved_root not in resolved.parents or not resolved.is_file():
            return None
        if resolved.stat().st_size > MAX_MANIFEST_BYTES:
            return None
        return resolved.read_text(encoding="utf-8")
    except (OSError, UnicodeError, RuntimeError):
        return None


def _read_json(root: Path, name: str) -> dict[str, Any] | None:
    raw = _read_text(root, name)
    if raw is None:
        return None
    try:
        value = json.loads(raw)
        return value if isinstance(value, dict) else None
    except json.JSONDecodeError:
        return None


def detect_project(project_dir: str | Path) -> dict[str, Any]:
    """Return a deterministic, advisory build profile without executing code."""
    root = Path(project_dir)
    if not root.exists() or not root.is_dir():
        raise ValueError("Project directory does not exist or is not a directory.")

    pom = _read_text(root, "pom.xml")
    gradle = _read_text(root, "build.gradle") or _read_text(root, "build.gradle.kts")
    package = _read_json(root, "package.json")
    pyproject = _read_text(root, "pyproject.toml")
    requirements = _read_text(root, "requirements.txt")

    if pom is not None:
        framework = "spring-boot" if "spring-boot" in pom.lower() else "maven"
        return {
            "language": "java", "framework": framework,
            "manifest": "pom.xml", "build_tool": "maven",
            "build_command_hint": "mvn package",
            "execution_enabled": False,
        }
    if gradle is not None:
        framework = "spring-boot" if "spring-boot" in gradle.lower() else "gradle"
        return {
            "language": "java", "framework": framework,
            "manifest": "build.gradle", "build_tool": "gradle",
            "build_command_hint": "./gradlew build (if wrapper is present)",
            "execution_enabled": False,
        }
    if package is not None:
        dependencies = {}
        for key in ("dependencies", "devDependencies"):
            values = package.get(key, {})
            if isinstance(values, dict):
                dependencies.update(values)
        framework = "react" if "react" in dependencies else (
            "nextjs" if "next" in dependencies else "node"
        )
        scripts = package.get("scripts", {})
        build_script = "build" if isinstance(scripts, dict) and "build" in scripts else None
        return {
            "language": "javascript", "framework": framework,
            "manifest": "package.json", "build_tool": "npm",
            "build_script_available": build_script is not None,
            "build_command_hint": "npm run build" if build_script else None,
            "execution_enabled": False,
        }
    if pyproject is not None or requirements is not None:
        return {
            "language": "python", "framework": "python",
            "manifest": "pyproject.toml" if pyproject is not None else "requirements.txt",
            "build_tool": "pip",
            "build_command_hint": "pip install -r requirements.txt (if present)",
            "execution_enabled": False,
        }
    if (root / "Dockerfile").is_file():
        return {
            "language": "unknown", "framework": "dockerfile",
            "manifest": "Dockerfile", "build_tool": "docker",
            "build_command_hint": "Dockerfile requires a separate isolated build review",
            "execution_enabled": False,
        }
    return {
        "language": "unknown", "framework": "unknown",
        "manifest": None, "build_tool": None,
        "build_command_hint": None, "execution_enabled": False,
    }
