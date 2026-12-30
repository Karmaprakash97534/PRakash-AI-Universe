import json

import pytest

from worker.project_detector import detect_project


def test_detects_python_requirements_project(tmp_path):
    (tmp_path / "requirements.txt").write_text("fastapi\n", encoding="utf-8")
    result = detect_project(tmp_path)
    assert result["language"] == "python"
    assert result["manifest"] == "requirements.txt"
    assert result["execution_enabled"] is False


def test_detects_react_and_build_script(tmp_path):
    (tmp_path / "package.json").write_text(json.dumps({
        "dependencies": {"react": "^18.0.0"},
        "scripts": {"build": "vite build"},
    }), encoding="utf-8")
    result = detect_project(tmp_path)
    assert result["framework"] == "react"
    assert result["build_script_available"] is True
    assert result["build_command_hint"] == "npm run build"
    assert result["execution_enabled"] is False


def test_detects_node_without_build_script(tmp_path):
    (tmp_path / "package.json").write_text(json.dumps({
        "dependencies": {"express": "^4.0.0"}, "scripts": {"start": "node app.js"},
    }), encoding="utf-8")
    result = detect_project(tmp_path)
    assert result["framework"] == "node"
    assert result["build_command_hint"] is None


def test_detects_spring_boot_maven_project(tmp_path):
    (tmp_path / "pom.xml").write_text(
        "<project><dependency>spring-boot-starter-web</dependency></project>",
        encoding="utf-8",
    )
    result = detect_project(tmp_path)
    assert result["language"] == "java"
    assert result["framework"] == "spring-boot"
    assert result["build_tool"] == "maven"


def test_detects_gradle_java_project(tmp_path):
    (tmp_path / "build.gradle").write_text("plugins { id 'java' }", encoding="utf-8")
    result = detect_project(tmp_path)
    assert result["language"] == "java"
    assert result["build_tool"] == "gradle"


def test_unknown_project_is_not_executed(tmp_path):
    result = detect_project(tmp_path)
    assert result["language"] == "unknown"
    assert result["execution_enabled"] is False


def test_rejects_missing_project_directory(tmp_path):
    with pytest.raises(ValueError):
        detect_project(tmp_path / "missing")


def test_ignores_manifest_symlink_outside_project(tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "package.json").write_text("{}", encoding="utf-8")
    project = tmp_path / "project"
    project.mkdir()
    (project / "package.json").symlink_to(outside / "package.json")
    result = detect_project(project)
    assert result["language"] == "unknown"
