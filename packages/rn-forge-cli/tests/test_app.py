"""Tests for rn_forge.cli.app."""

from __future__ import annotations

import importlib.metadata
from typing import Annotated

import pytest
import typer
from rn_forge.cli import (
    Argument,
    CliApp,
    CliGroup,
    CliSurface,
    ExitCode,
    Option,
    run,
)
from rn_forge.commons.exceptions import AppException
from typer._click.exceptions import UsageError


class TestExitCodeForError:
    def test_usage_error_is_two(self):
        assert ExitCode.for_error(UsageError("bad")) is ExitCode.USAGE

    def test_interrupt_is_one_hundred_and_thirty(self):
        assert ExitCode.for_error(KeyboardInterrupt()) is ExitCode.INTERRUPTED

    def test_application_failure_is_one(self):
        assert ExitCode.for_error(AppException("nope")) is ExitCode.FAILURE

    def test_an_explicit_exit_keeps_its_own_code(self):
        assert ExitCode.for_error(typer.Exit(0)) == 0
        assert ExitCode.for_error(typer.Exit(3)) == 3


@pytest.fixture
def app():
    application = CliApp("demo", "A demo.")

    @application.command()
    def ok() -> None:
        pass

    @application.command()
    def fail() -> None:
        raise AppException("could not do the thing")

    @application.command()
    def crash() -> None:
        raise RuntimeError("a defect")

    @application.command()
    def stop() -> None:
        raise KeyboardInterrupt

    @application.command()
    def bail() -> None:
        raise typer.Exit(3)

    @application.command()
    def leave() -> None:
        raise SystemExit(4)

    return application


class TestRun:
    def test_success_is_zero(self, app):
        assert run(app, ["ok"]) == ExitCode.OK

    def test_application_failure_is_reported_as_one(self, app, capsys):
        assert run(app, ["fail"]) == ExitCode.FAILURE
        assert "could not do the thing" in capsys.readouterr().err

    def test_an_unexpected_error_is_still_an_exit_code_not_a_traceback(self, app):
        assert run(app, ["crash"]) == ExitCode.FAILURE

    def test_interrupt_is_not_converted_into_a_generic_failure(self, app):
        assert run(app, ["stop"]) == ExitCode.INTERRUPTED

    def test_an_unknown_command_is_a_usage_error(self, app):
        assert run(app, ["nope"]) == ExitCode.USAGE

    def test_an_explicit_exit_code_survives(self, app):
        assert run(app, ["bail"]) == 3

    def test_a_system_exit_code_is_returned_not_raised(self, app):
        assert run(app, ["leave"]) == 4

    def test_usage_error_exits_2(self, capsys):
        from rn_forge.cli import UsageError

        demo = CliApp("demo")

        @demo.command()
        def boom() -> None:
            raise UsageError("--force and --reset are mutually exclusive")

        assert run(demo, ["boom"]) == ExitCode.USAGE
        err = capsys.readouterr().err
        assert "--force and --reset are mutually exclusive" in err
        assert "Usage:" in err


class TestCallReturnsAnExitCode:
    """`sys.exit(app())` is what a generated console script runs, so calling a
    CliApp must return a code rather than raising — that is what lets a repo's
    `[project.scripts]` be the plain `pkg.cli:app` and still get the mapping."""

    def test_calling_the_app_returns_the_code(self, app):
        assert app(["ok"]) == ExitCode.OK
        assert app(["fail"]) == ExitCode.FAILURE
        assert app(["bail"]) == 3

    def test_the_run_method_matches_the_free_function(self, app):
        assert app.run(["ok"]) == run(app, ["ok"])

    def test_the_free_function_still_takes_a_plain_typer_app(self):
        plain = typer.Typer()

        @plain.command()
        def boom() -> None:
            raise AppException("from a hand-built app")

        @plain.command()
        def fine() -> None:
            pass

        assert run(plain, ["boom"]) == ExitCode.FAILURE
        assert run(plain, ["fine"]) == ExitCode.OK


def _versioned(version: str | None) -> CliApp:
    application = CliApp("t", version=version)

    @application.command()
    def ok() -> None:
        pass

    return application


class TestVersionFlag:
    def test_version_flag_prints_name_and_version(self, capsys):
        assert run(_versioned("1.2.3"), ["--version"]) == ExitCode.OK
        assert capsys.readouterr().out == "t 1.2.3\n"

    def test_no_version_flag_without_version(self, capsys):
        application = CliApp("t")

        @application.command()
        def ok() -> None:
            pass

        assert run(application, ["--version"]) == ExitCode.USAGE
        capsys.readouterr()
        assert run(application, ["--help"]) == ExitCode.OK
        assert "--version" not in capsys.readouterr().out

    def test_from_surface_distribution_sets_version(self, capsys):
        surface = CliSurface(name="t", distribution="rn-forge-cli")
        application = CliApp.from_surface(surface)
        assert run(application, ["--version"]) == ExitCode.OK
        expected = importlib.metadata.version("rn-forge-cli")
        assert capsys.readouterr().out == f"t {expected}\n"

    def test_from_surface_unknown_distribution_raises(self):
        surface = CliSurface(name="t", distribution="no-such-distribution-xyz")
        with pytest.raises(AppException, match="no-such-distribution-xyz"):
            CliApp.from_surface(surface)


class TestParameterMarkers:
    def test_markers_are_not_typer_objects(self):
        assert not isinstance(Option(), typer.models.ParameterInfo)
        assert not isinstance(Argument(), typer.models.ParameterInfo)

    def test_a_marker_and_a_typer_declaration_are_rejected(self):
        app = CliApp("demo")

        def mixed(thing: Annotated[str, Option(), typer.Option()]) -> None:
            pass

        register = app.command()
        with pytest.raises(AppException, match="thing"):
            register(mixed)


class TestCliAppIsAGroup:
    def test_command_is_inherited_from_cli_group(self):
        assert issubclass(CliApp, CliGroup)
        assert "command" not in CliApp.__dict__
