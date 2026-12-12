"""Tests for rn_forge.cli.extend."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Annotated

import pytest
from rn_forge.cli import (
    Argument,
    BaseCommand,
    CliApp,
    CliOptions,
    Option,
    YesOption,
    extend,
    renders,
)
from rn_forge.commons.exceptions import AppException
from rn_forge.commons.runtime.console import console


@dataclass
class Report:
    name: str
    size: int = 0


def _render(report: Report) -> None:
    if CliOptions.current().json_output:
        console.json({"name": report.name, "size": report.size})
    else:
        print(f"report {report.name} {report.size}")


def _render_code(report: Report) -> int:
    print(f"report {report.name}")
    return 3


def _run(app: CliApp, *args: str) -> int:
    return app.run(list(args))


@pytest.fixture
def app() -> CliApp:
    return CliApp("demo", "A demo.")


def plain_base(name: Annotated[str, Option("--name")] = "n") -> None:
    """Base help."""
    print(f"base {name}")


@renders(_render)
def rendered_base(
    name: Annotated[str, Option("--name")] = "n", force: bool = False
) -> Report:
    """Rendered help."""
    return Report(name, 1 if force else 0)


class TestWithoutBaseCommand:
    def test_extension_runs_after_the_base(self, app, capsys):
        def ext(note: Annotated[str, Option("--note")] = "") -> None:
            print(f"ext {note}")

        app.command("cmd")(extend(plain_base, ext))

        assert _run(app, "cmd", "--name", "a", "--note", "b") == 0
        assert capsys.readouterr().out.split() == ["base", "a", "ext", "b"]

    def test_extension_prints_after_the_rendered_result(self, app, capsys):
        def ext(note: Annotated[str, Option("--note")] = "") -> None:
            print(f"ext {note}")

        app.command("cmd")(extend(rendered_base, ext))

        assert _run(app, "cmd", "--note", "b") == 0
        assert capsys.readouterr().out.splitlines() == ["report n 0", "ext b"]

    def test_render_code_stops_the_extension(self, app, capsys):
        @renders(_render_code)
        def base() -> Report:
            return Report("x")

        def ext() -> None:
            print("ext")

        app.command("cmd")(extend(base, ext))

        assert _run(app, "cmd") == 3
        assert capsys.readouterr().out.splitlines() == ["report x"]

    def test_base_failure_stops_the_extension(self, app, capsys):
        def base() -> None:
            raise AppException("broken")

        def ext() -> None:
            print("ext")

        app.command("cmd")(extend(base, ext))

        assert _run(app, "cmd") == 1
        assert "ext" not in capsys.readouterr().out


class TestWithBaseCommand:
    def test_call_and_overrides_and_params(self, app):
        seen: dict[str, object] = {}

        def ext(base: BaseCommand) -> None:
            seen["params"] = dict(base.params)
            seen["result"] = base()
            seen["forced"] = base(force=True)

        app.command("cmd")(extend(rendered_base, ext))

        assert _run(app, "cmd", "--name", "a") == 0
        assert seen["params"] == {"name": "a", "force": False}
        assert seen["result"] == Report("a", 0)
        assert seen["forced"] == Report("a", 1)

    def test_unknown_override_fails_naming_it(self, app, capsys):
        def ext(base: BaseCommand) -> None:
            base(unknown=1)

        app.command("cmd")(extend(rendered_base, ext))

        assert _run(app, "cmd") == 1
        assert "unknown" in capsys.readouterr().err

    def test_params_are_read_only(self, app):
        def ext(base: BaseCommand) -> None:
            with pytest.raises(TypeError):
                base.params["name"] = "x"  # type: ignore[index]

        app.command("cmd")(extend(rendered_base, ext))

        assert _run(app, "cmd") == 0

    def test_uncalled_base_does_not_run_or_render(self, app, capsys):
        def ext(base: BaseCommand) -> None:
            print("ext")

        app.command("cmd")(extend(rendered_base, ext))

        assert _run(app, "cmd", "--name", "x") == 0
        assert capsys.readouterr().out.splitlines() == ["ext"]

    def test_last_base_result_renders_once_after_the_extension(self, app, capsys):
        def ext(base: BaseCommand) -> None:
            base()
            print("ext")

        app.command("cmd")(extend(rendered_base, ext))

        assert _run(app, "cmd") == 0
        assert capsys.readouterr().out.splitlines() == ["ext", "report n 0"]

    def test_returned_value_renders_instead(self, app, capsys):
        def ext(base: BaseCommand) -> Report:
            result = base()
            print("ext")
            return Report(result.name, 9)

        app.command("cmd")(extend(rendered_base, ext))

        assert _run(app, "cmd") == 0
        assert capsys.readouterr().out.splitlines() == ["ext", "report n 9"]

    def test_json_is_one_document(self, app, capsys):
        def ext(base: BaseCommand) -> None:
            base()
            base(force=True)

        app.command("cmd")(extend(rendered_base, ext))

        assert _run(app, "--json", "cmd") == 0
        assert json.loads(capsys.readouterr().out) == {"name": "n", "size": 1}

    def test_returning_another_type_fails_naming_the_extension(self, app, capsys):
        def ext(base: BaseCommand) -> str:
            base()
            return "text"

        app.command("cmd")(extend(rendered_base, ext))

        assert _run(app, "cmd") == 1
        assert "ext" in capsys.readouterr().err


class TestHelp:
    def test_base_options_come_before_the_extension_s(self, app, capsys):
        def ext(note: Annotated[str, Option("--note")] = "") -> None: ...

        app.command("cmd")(extend(rendered_base, ext))

        assert _run(app, "cmd", "--help") == 0
        out = capsys.readouterr().out
        assert "Rendered help." in out
        assert out.index("--name") < out.index("--force") < out.index("--note")


class TestRefusals:
    def test_name_of_a_base_parameter(self):
        def ext(name: Annotated[str, Option("--other")] = "") -> None: ...

        with pytest.raises(AppException, match="name"):
            extend(plain_base, ext)

    def test_flag_of_a_base_parameter(self):
        def base(yes: YesOption = False) -> None: ...

        def ext(other: Annotated[bool, Option("-y")] = False) -> None: ...

        with pytest.raises(AppException, match="other"):
            extend(base, ext)

    def test_argument_on_an_extension(self):
        def ext(item: Annotated[str, Argument()]) -> None: ...

        with pytest.raises(AppException, match="item"):
            extend(plain_base, ext)

    def test_two_base_command_parameters(self):
        def ext(one: BaseCommand, two: BaseCommand) -> None: ...

        with pytest.raises(AppException, match="BaseCommand"):
            extend(plain_base, ext)


class TestArgument:
    def test_base_argument_stays_positional(self, app, capsys):
        def base(item: Annotated[str, Argument()]) -> None:
            print(f"item {item}")

        def ext(note: Annotated[str, Option("--note")]) -> None:
            print(f"note {note}")

        app.command("cmd")(extend(base, ext))

        assert _run(app, "cmd", "x", "--note", "n") == 0
        assert capsys.readouterr().out.splitlines() == ["item x", "note n"]
