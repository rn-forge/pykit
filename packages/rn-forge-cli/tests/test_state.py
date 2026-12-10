"""Tests for rn_forge.cli.state."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Annotated

import pytest
from rn_forge.cli import (
    BaseCommand,
    CliApp,
    CliGroup,
    CliOptions,
    CliState,
    Option,
    extend,
)


@dataclass(frozen=True)
class Settings:
    source: str


def _put_source(source: Annotated[str | None, Option("--source")] = None) -> None:
    if source is not None:
        CliState.put(Settings(source))


def _run(app: CliApp, *args: str) -> int:
    return app.run(list(args))


def test_root_extension_value_reaches_command():
    app = CliApp("demo", extend=_put_source)
    seen: list[Settings | None] = []
    app.command("cmd")(lambda: seen.append(CliState.get(Settings)))

    assert _run(app, "--source", "x", "cmd") == 0
    assert seen == [Settings("x")]


def test_root_extension_value_reaches_command_in_a_mounted_group():
    app = CliApp("demo", extend=_put_source)
    group = CliGroup(help="A group.")
    seen: list[Settings | None] = []
    group.command("cmd")(lambda: seen.append(CliState.get(Settings)))
    app.add_typer(group, name="grp")

    assert _run(app, "--source", "x", "grp", "cmd") == 0
    assert seen == [Settings("x")]


def test_get_without_put_is_none_and_second_put_wins():
    app = CliApp("demo")
    seen: list[Settings | None] = []

    @app.command("cmd")
    def cmd() -> None:
        seen.append(CliState.get(Settings))
        CliState.put(Settings("a"))
        CliState.put(Settings("b"))
        seen.append(CliState.get(Settings))

    assert _run(app, "cmd") == 0
    assert seen == [None, Settings("b")]


def test_values_do_not_survive_into_next_run():
    app = CliApp("demo", extend=_put_source)
    seen: list[Settings | None] = []
    app.command("cmd")(lambda: seen.append(CliState.get(Settings)))

    assert _run(app, "--source", "x", "cmd") == 0
    assert _run(app, "cmd") == 0
    assert seen == [Settings("x"), None]


def test_outside_a_running_command_raises():
    with pytest.raises(RuntimeError):
        CliState.put(Settings("x"))
    with pytest.raises(RuntimeError):
        CliState.get(Settings)


def test_put_leaves_standard_flags_alone():
    app = CliApp("demo", extend=_put_source)
    seen: list[bool] = []
    app.command("cmd")(lambda: seen.append(CliOptions.current().json_output))

    assert _run(app, "--json", "--source", "x", "cmd") == 0
    assert seen == [True]


def test_command_extension_hands_value_to_base():
    app = CliApp("demo")
    seen: list[Settings | None] = []

    def base() -> None:
        seen.append(CliState.get(Settings))

    def ext(base: BaseCommand) -> None:
        CliState.put(Settings("y"))
        base()

    app.command("cmd")(extend(base, ext))

    assert _run(app, "cmd") == 0
    assert seen == [Settings("y")]
