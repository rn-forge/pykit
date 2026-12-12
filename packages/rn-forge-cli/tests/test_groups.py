"""Tests for the typer-free CliGroup."""

from __future__ import annotations

import sys
from typing import Annotated

import pytest
import typer
from rn_forge.cli import BaseCommand, CliApp, CliGroup, ExitCode, Option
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


group_log: list[tuple[str, str | None]] = []


def _record(order: str, flag: str | None) -> None:
    group_log.append((order, flag))


@repo.command("mark")
def mark() -> None:
    _record("sub", None)


def _repo_flag(flag: Annotated[str | None, Option("--flag")] = None) -> None:
    _record("ext", flag)


def _repo_with_base(base: BaseCommand) -> None:
    pass


inner = CliApp("inner")


@inner.command()
def sub() -> None:
    _record("sub", None)


@inner.callback()
def _inner_callback(
    ctx: typer.Context,
    quiet: Annotated[bool, Option("--quiet")] = False,
) -> None:
    _record("inner", None)


gated = CliGroup(help="Gated.")


@gated.callback()
def _gated(value: Annotated[str | None, Option("--flag-x")] = None) -> None:
    _record("callback", value)


@gated.command("sub")
def gated_sub() -> None:
    pass


def _declared_group(target: str, extend: str) -> CliApp:
    return CliApp.from_config(
        {
            "name": "app",
            "commands": [{"name": "grp", "target": target, "extend": extend}],
        }
    )


_M = "rn_forge_cli_test_groups"


class TestGroupCallbacksAndExtensions:
    @pytest.fixture(autouse=True)
    def clear(self):
        group_log.clear()

    def test_a_group_callback_translates_markers(self):
        app = CliApp("app")
        app.add_typer(gated, name="group")
        assert app.run(["group", "--flag-x", "1", "sub"]) == ExitCode.OK
        assert group_log == [("callback", "1")]

    def test_a_group_extension_runs_before_the_command(self):
        app = _declared_group(f"{_M}:repo", f"{_M}:_repo_flag")
        assert app.run(["grp", "--flag", "v", "mark"]) == ExitCode.OK
        assert group_log == [("ext", "v"), ("sub", None)]

    def test_a_group_built_as_an_app_keeps_its_callback_first(self):
        app = _declared_group(f"{_M}:inner", f"{_M}:_repo_flag")
        assert app.run(["grp", "--quiet", "--flag", "v", "sub"]) == ExitCode.OK
        assert group_log == [("inner", None), ("ext", "v"), ("sub", None)]

    def test_building_twice_leaves_the_group_unchanged(self):
        before = repo.registered_callback
        for _ in range(2):
            app = _declared_group(f"{_M}:repo", f"{_M}:_repo_flag")
            assert app.run(["grp", "--flag", "v", "mark"]) == ExitCode.OK
        assert repo.registered_callback is before

    def test_a_group_extension_with_a_base_command_is_refused(self):
        with pytest.raises(AppException, match=r"\[\[cli.commands\]\] grp extend"):
            _declared_group(f"{_M}:repo", f"{_M}:_repo_with_base")
