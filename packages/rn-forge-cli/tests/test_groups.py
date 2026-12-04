"""Tests for the typer-free CliGroup."""

from __future__ import annotations

import sys
from typing import Annotated

import pytest
from rn_forge.cli import CliApp, CliGroup, ExitCode, Option
from rn_forge.commons.exceptions import AppException
from rn_forge.commons.runtime.console import OutputMode, console

seen: list[OutputMode] = []

repo = CliGroup(help="Act on a repository.")


def hello() -> None:
    raise AppException("nope")


@repo.command()
def sync() -> None:
    seen.append(console.mode)
    print(console.mode)


@repo.command()
def fail() -> None:
    raise AppException("nope")


@repo.command()
def note(
    message: Annotated[str | None, Option("-m", "--message")] = None,
) -> None:
    print(message)


sys.modules.setdefault("rn_forge_cli_test_groups", sys.modules[__name__])


@pytest.fixture(autouse=True)
def reset_console():
    seen.clear()
    console.set_mode(OutputMode.RICH)
    yield
    console.set_mode(OutputMode.RICH)


def _app() -> CliApp:
    return CliApp.from_config(
        {
            "name": "demo",
            "commands": [
                {"name": "hello", "target": "rn_forge_cli_test_groups:hello"},
                {"name": "repo", "target": "rn_forge_cli_test_groups:repo"},
            ],
        }
    )


class TestCliGroup:
    def test_root_help_shows_group_and_help(self, capsys):
        _app().run(["--help"])
        out = capsys.readouterr().out
        assert "repo" in out
        assert "Act on a repository." in out

    def test_group_help_lists_commands_without_root_options(self, capsys):
        _app().run(["repo", "--help"])
        out = capsys.readouterr().out
        for name in ("sync", "fail", "note"):
            assert name in out
        assert "--json" not in out

    def test_group_has_no_json_option(self):
        assert _app().run(["repo", "--json", "sync"]) == ExitCode.USAGE

    def test_root_json_applies_to_group_command(self):
        assert _app().run(["--json", "repo", "sync"]) == ExitCode.OK
        assert seen == [OutputMode.JSON]

    def test_exception_maps_like_a_root_command(self):
        root = _app().run(["hello"])
        assert root == ExitCode.FAILURE
        assert _app().run(["repo", "fail"]) == root

    def test_marker_on_group_command(self, capsys):
        assert _app().run(["repo", "note", "-m", "x"]) == ExitCode.OK
        assert capsys.readouterr().out.strip() == "x"

    def test_no_arguments_prints_group_help(self, capsys):
        expected = _app().run([])
        capsys.readouterr()
        assert _app().run(["repo"]) == expected
        assert "sync" in capsys.readouterr().out
