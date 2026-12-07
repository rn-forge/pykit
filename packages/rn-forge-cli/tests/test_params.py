"""Tests for the typer-free Option and Argument markers."""

from __future__ import annotations

import sys
from typing import Annotated

import pytest
from rn_forge.cli import Argument, CliApp, CliSurface, ExitCode, Option
from rn_forge.commons.exceptions import AppException


def push(
    message: Annotated[
        str | None, Option("-m", "--message", help="The commit message.")
    ] = None,
) -> None:
    print(message)


def show(name: Annotated[str, Argument(help="The entry to show.")]) -> None:
    print(name)


def maybe(name: Annotated[str | None, Argument()] = None) -> None:
    print(name)


def tagged(label: Annotated[str | None, Option(help="A label.")] = None) -> None:
    print(label)


sys.modules.setdefault("rn_forge_cli_test_params", sys.modules[__name__])


def _app() -> CliApp:
    app = CliApp("demo", "A demo.")
    for function in (push, show, maybe, tagged):
        app.command()(function)
    return app


class TestOption:
    def test_short_flag(self, capsys):
        assert _app().run(["push", "-m", "x"]) == ExitCode.OK
        assert capsys.readouterr().out.strip() == "x"

    def test_long_flag(self, capsys):
        assert _app().run(["push", "--message", "x"]) == ExitCode.OK
        assert capsys.readouterr().out.strip() == "x"

    def test_default(self, capsys):
        assert _app().run(["push"]) == ExitCode.OK
        assert capsys.readouterr().out.strip() == "None"

    def test_help_shows_flags_and_text(self, capsys):
        _app().run(["push", "--help"])
        out = capsys.readouterr().out
        assert "-m" in out
        assert "--message" in out
        assert "The commit message." in out

    def test_no_flags_keeps_the_derived_flag(self, capsys):
        assert _app().run(["tagged", "--label", "x"]) == ExitCode.OK
        assert capsys.readouterr().out.strip() == "x"
        _app().run(["tagged", "--help"])
        out = capsys.readouterr().out
        assert "--label" in out
        assert "A label." in out


class TestArgument:
    def test_required_positional(self, capsys):
        assert _app().run(["show", "foo"]) == ExitCode.OK
        assert capsys.readouterr().out.strip() == "foo"

    def test_missing_required_positional_is_a_usage_error(self):
        assert _app().run(["show"]) == ExitCode.USAGE

    def test_optional_positional(self, capsys):
        assert _app().run(["maybe"]) == ExitCode.OK
        assert capsys.readouterr().out.strip() == "None"
        assert _app().run(["maybe", "foo"]) == ExitCode.OK
        assert capsys.readouterr().out.strip() == "foo"


class TestDeclared:
    def test_from_config_translates_markers(self, capsys):
        surface = CliSurface.load(
            {
                "name": "demo",
                "commands": [
                    {"name": "push", "target": "rn_forge_cli_test_params:push"}
                ],
            }
        )
        assert CliApp.from_surface(surface).run(["push", "-m", "x"]) == ExitCode.OK
        assert capsys.readouterr().out.strip() == "x"


class TestRejected:
    def test_two_markers_on_one_parameter(self):
        app = CliApp("demo")

        def both(thing: Annotated[str, Option(), Argument()]) -> None:
            pass

        register = app.command()
        with pytest.raises(AppException, match="thing"):
            register(both)
