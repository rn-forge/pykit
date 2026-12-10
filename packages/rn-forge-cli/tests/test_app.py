"""Tests for rn_forge.cli.app."""

from __future__ import annotations

import importlib.metadata
import sys
from typing import Annotated

import pytest
import typer
from rn_forge.cli import (
    Argument,
    BaseCommand,
    CliApp,
    CliGroup,
    CliOptions,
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


ext_log: list[tuple[str, bool, str | None]] = []


def _record_root(
    profile: Annotated[str | None, Option("--profile")] = None,
) -> None:
    ext_log.append(("root", CliOptions.current().json_output, profile))


def _root_with_base(
    base: BaseCommand, profile: Annotated[str | None, Option("--profile")] = None
) -> None:
    pass


def _hello() -> None:
    """Say hello."""
    print("hello")


def _note(note: Annotated[str, Option("--note")] = "") -> None:
    print(f"note {note}")


def _noop(base: BaseCommand) -> None:
    pass


_NOT_CALLABLE = 5

sys.modules.setdefault("rn_forge_cli_test_app", sys.modules[__name__])
_MOD = "rn_forge_cli_test_app"


def _declared(root_extend: str | None = None, **command: str) -> CliApp:
    """Build an app with root *extend* and the command entry's extra keys."""
    surface: dict[str, object] = {
        "name": "demo",
        "commands": [{"name": "hello", "target": f"{_MOD}:_hello", **command}],
    }
    if root_extend:
        surface["extend"] = root_extend
    return CliApp.from_config(surface)


class TestExtendAtTheRoot:
    @pytest.fixture(autouse=True)
    def clear(self):
        ext_log.clear()

    def test_a_declared_root_extension_runs_on_every_invocation(self, capsys):
        app = _declared(root_extend=f"{_MOD}:_record_root")
        assert app.run(["--json", "--profile", "p", "hello"]) == ExitCode.OK
        assert app.run(["--json", "--profile", "q", "hello"]) == ExitCode.OK
        assert ext_log == [("root", True, "p"), ("root", True, "q")]
        assert "hello" in capsys.readouterr().out

    def test_the_app_argument_builds_the_same_root(self):
        app = CliApp("demo", extend=_record_root)
        app.command("hello")(_hello)
        assert app.run(["--profile", "p", "hello"]) == ExitCode.OK
        assert ext_log == [("root", False, "p")]

    def test_the_version_flag_still_works(self, capsys):
        app = CliApp("demo", version="1.2.3", extend=_record_root)
        app.command("hello")(_hello)
        assert app.run(["--version"]) == ExitCode.OK
        assert capsys.readouterr().out == "demo 1.2.3\n"
        assert app.run(["--profile", "p", "hello"]) == ExitCode.OK
        assert ext_log == [("root", False, "p")]

    def test_a_base_command_parameter_is_refused(self):
        with pytest.raises(AppException, match=r"\[cli\] extend"):
            _declared(root_extend=f"{_MOD}:_root_with_base")
        with pytest.raises(AppException, match="extend"):
            CliApp("demo", extend=_root_with_base)


class TestExtendOnACommand:
    def test_a_callable_target_gains_the_flag(self, capsys):
        app = _declared(extend=f"{_MOD}:_note")
        assert app.run(["hello", "--note", "x"]) == ExitCode.OK
        assert capsys.readouterr().out.splitlines() == ["hello", "note x"]

    @pytest.mark.parametrize("path", [f"{_MOD}:_missing", f"{_MOD}:_NOT_CALLABLE"])
    def test_a_bad_command_extension_is_refused(self, path):
        with pytest.raises(AppException, match=r"\[\[cli.commands\]\] hello extend"):
            _declared(extend=path)

    @pytest.mark.parametrize("path", [f"{_MOD}:_missing", f"{_MOD}:_NOT_CALLABLE"])
    def test_a_bad_root_extension_is_refused(self, path):
        with pytest.raises(AppException, match=r"\[cli\] extend"):
            _declared(root_extend=path)
