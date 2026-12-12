"""A PythonTool-installed tool uninstalls itself from its own installed environment."""

from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import tarfile
from dataclasses import dataclass, field
from pathlib import Path

import pytest
from rn_forge.cli import ExitCode
from rn_forge.commons.exceptions import AppException
from rn_forge.commons.runtime.console import console
from rn_forge.tooling.cli.lifecycle import build_tool_app
from rn_forge.tooling.install import Link, ToolProduct

PYPROJECT = """\
[project]
name = "golden-tool"
version = "1.0.0"
requires-python = ">=3.14"
dependencies = ["rn-forge-tooling"]

[project.scripts]
golden-tool = "golden_tool.cli:app"

[build-system]
requires = ["uv_build>=0.11.28,<0.12.0"]
build-backend = "uv_build"
"""

CLI_PY = """\
from pathlib import Path

from rn_forge.tooling.cli.lifecycle import build_tool_app

app = build_tool_app(Path(__file__).parent / "cli.toml")
"""

CLI_TOML = """\
[cli]
name = "golden-tool"
help = "A tool that manages its own install."

[lifecycle]
product = "golden_tool.product:PRODUCT"
namespace = "self"
"""

PRODUCT_PY = """\
import os
import shutil
from pathlib import Path

from rn_forge.tooling.install import PythonTool


class DirectoryReleases:
    def _root(self) -> Path:
        return Path(os.environ["GOLDEN_RELEASES"])

    def latest(self) -> str:
        return (self._root() / "latest").read_text().strip()

    def download(self, version: str, destination: Path) -> Path:
        return Path(shutil.copy(self._root() / f"golden-tool-{version}.tar.gz", destination))

    def checksum(self, version: str) -> None:
        return None


PRODUCT = PythonTool(name="golden-tool", version="1.0.0", release_source=DirectoryReleases())
"""


@pytest.fixture
def golden_tool(scaffold_venv, built_wheels, tmp_path: Path):
    project = tmp_path / "golden-tool"
    package = project / "src" / "golden_tool"
    package.mkdir(parents=True)
    (project / "pyproject.toml").write_text(PYPROJECT)
    (package / "__init__.py").write_text("")
    (package / "cli.toml").write_text(CLI_TOML)
    (package / "cli.py").write_text(CLI_PY)
    (package / "product.py").write_text(PRODUCT_PY)
    bootstrap = (
        scaffold_venv(
            "rn-forge-commons", "rn-forge-cli", "rn-forge-tooling", str(project)
        )
        / "golden-tool"
    )

    releases = tmp_path / "releases"
    releases.mkdir()
    (releases / "latest").write_text("1.0.0")
    with tarfile.open(releases / "golden-tool-1.0.0.tar.gz", "w:gz") as tar:
        tar.add(project, arcname="golden-tool-1.0.0")

    overrides = tmp_path / "tool-overrides.txt"
    overrides.write_text(
        "".join(f"{name} @ {wheel.as_uri()}\n" for name, wheel in built_wheels.items())
    )
    home = tmp_path / "rnf-home"
    env = {
        **os.environ,
        "RNF_HOME": str(home),
        "GOLDEN_RELEASES": str(releases),
        "UV_OVERRIDE": str(overrides),
    }

    def run(
        script: Path, *args: str, check: bool = True
    ) -> subprocess.CompletedProcess[str]:
        result = subprocess.run(
            [str(script), *args], check=False, capture_output=True, text=True, env=env
        )
        assert not check or result.returncode == 0, result.stdout + result.stderr
        return result

    run(bootstrap, "self", "install")
    installed = home / "bin" / "golden-tool"
    assert installed.exists()
    return run, home, installed


@pytest.mark.scaffold
def test_self_uninstall_from_the_installed_environment(golden_tool):
    run, home, installed = golden_tool
    result = run(installed, "self", "uninstall", "--yes")
    assert result.returncode == 0
    assert "golden-tool removed" in result.stdout
    assert "Traceback" not in result.stderr
    assert "ModuleNotFoundError" not in result.stderr
    assert not (home / "golden-tool").exists()
    assert not installed.exists()


@pytest.mark.scaffold
def test_self_uninstall_with_json_output(golden_tool):
    run, home, installed = golden_tool
    result = run(installed, "--json", "self", "uninstall", "--yes")
    assert result.returncode == 0
    assert json.loads(result.stdout)["outcome"] == "removed"
    assert "Traceback" not in result.stderr
    assert "ModuleNotFoundError" not in result.stderr
    assert not (home / "golden-tool").exists()


@dataclass(frozen=True)
class TeardownTool(ToolProduct):
    calls: list[str] = field(default_factory=list)
    refuse: bool = False

    def artifacts(self):
        return (Link("bin/golden-tool", "bin/golden-tool"),)

    def teardown(self) -> None:
        self.calls.append("teardown")
        if self.refuse:
            raise AppException("cannot remove")


TEARDOWN_MODULE = "rn_forge_tooling_test_self_uninstall"
sys.modules.setdefault(TEARDOWN_MODULE, sys.modules[__name__])


def _installed_app(monkeypatch, tmp_path: Path, **fields):
    monkeypatch.setenv("RNF_HOME", str(tmp_path / "home"))
    tool = TeardownTool(
        name="golden-tool", version="1.0.0", repo="rn-forge/golden-tool", **fields
    )
    monkeypatch.setattr(sys.modules[__name__], "TEARDOWN_PRODUCT", tool, raising=False)
    app = build_tool_app(
        {
            "cli": {"name": "golden-tool"},
            "lifecycle": {"product": f"{TEARDOWN_MODULE}:TEARDOWN_PRODUCT"},
        }
    )
    archive = tmp_path / "golden-tool-1.0.0.tar.gz"
    payload = b"#!/bin/sh\n"
    with tarfile.open(archive, "w:gz") as tar:
        info = tarfile.TarInfo("golden-tool-1.0.0/bin/golden-tool")
        info.size = len(payload)
        tar.addfile(info, io.BytesIO(payload))
    install = ["self", "install", "--archive", str(archive), "--version", "1.0.0"]
    assert app.run(install) == ExitCode.OK
    return app, tool


def test_a_refusing_teardown_fails_the_uninstall_and_keeps_the_product(
    monkeypatch, tmp_path
):
    mode = console.mode
    try:
        app, tool = _installed_app(monkeypatch, tmp_path, refuse=True)
        assert app.run(["self", "uninstall", "--yes"]) == ExitCode.FAILURE
        assert tool.calls == ["teardown"]
        assert (tmp_path / "home/golden-tool").exists()
    finally:
        console.set_mode(mode)


def test_a_declined_uninstall_does_not_call_teardown(monkeypatch, tmp_path):
    mode = console.mode
    try:
        app, tool = _installed_app(monkeypatch, tmp_path)
        monkeypatch.setattr(console, "confirm", lambda *args, **kwargs: False)
        assert app.run(["self", "uninstall"]) == ExitCode.INTERRUPTED
        assert tool.calls == []
        assert (tmp_path / "home/golden-tool").exists()
    finally:
        console.set_mode(mode)
