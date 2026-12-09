"""Tests for rn_forge.commons.runtime.console."""

from __future__ import annotations

import json
import re
import sys
import types
from collections.abc import Callable
from io import BytesIO, StringIO, TextIOWrapper
from typing import Any

import pytest
from rich.console import Console
from rich.style import Style
from rich.theme import Theme
from rn_forge.commons.runtime.console import (
    DEFAULT_THEME,
    AppConsole,
    Choice,
    OutputMode,
)


def _console(mode: OutputMode = OutputMode.RICH) -> tuple[AppConsole, StringIO]:
    """Build an AppConsole writing to an in-memory, colour-free buffer with a fixed width.

    Colour is always off here regardless of *mode* so tests can assert on
    literal substrings without ANSI codes splitting them; mode dispatch
    (RICH vs PLAIN) is otherwise unaffected by colour.
    """
    ac = AppConsole(mode=mode)
    buf = StringIO()
    ac._out = Console(
        file=buf,
        width=80,
        no_color=True,
        force_terminal=True,
        highlight=False,
        theme=ac._theme,
    )
    return ac, buf


def _plain(text: str) -> str:
    """Return *text* without ANSI style sequences."""
    return re.sub(r"\x1b\[[0-9;]*m", "", text)


class TestNoColor:
    def test_no_color_env_turns_colour_off_in_rich_mode(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("NO_COLOR", "1")
        assert AppConsole(mode=OutputMode.RICH).rich.no_color is True

    def test_no_color_env_survives_set_mode(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("NO_COLOR", "1")
        ac = AppConsole(mode=OutputMode.PLAIN)
        ac.set_mode(OutputMode.RICH)
        assert ac.rich.no_color is True

    def test_rich_mode_has_colour_without_no_color(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.delenv("NO_COLOR", raising=False)
        assert AppConsole(mode=OutputMode.RICH).rich.no_color is False


class TestNamedStyles:
    def test_default_theme_defines_the_named_styles(self) -> None:
        expected = {
            "success": "bold green",
            "warning": "yellow",
            "error": "bold red",
            "muted": "dim",
            "highlight": "bold cyan",
            "path": "cyan",
            "cmd": "bold",
        }
        assert {k: str(v) for k, v in DEFAULT_THEME.styles.items()} == expected

    def test_custom_theme_overrides_one_style_and_keeps_the_rest(self) -> None:
        ac = AppConsole(theme=Theme({"success": "blue"}))
        assert ac.rich.get_style("success") == Style.parse("blue")
        assert ac.rich.get_style("path") == Style.parse("cyan")

    def test_markup_can_use_named_styles(self) -> None:
        ac, buf = _console(OutputMode.RICH)
        ac.info("[path]x[/path]")
        assert buf.getvalue().strip() == "x"

    @pytest.mark.parametrize(
        ("method", "symbol"), [("success", "✓ "), ("warning", "! "), ("error", "✗ ")]
    )
    def test_status_symbols_in_rich_mode(self, method: str, symbol: str) -> None:
        ac, buf = _console(OutputMode.RICH)
        ac._err = ac._out
        getattr(ac, method)("msg")
        assert _plain(buf.getvalue()) == f"{symbol}msg\n"

    @pytest.mark.parametrize("method", ["success", "warning", "error"])
    def test_no_status_symbols_in_plain_mode(self, method: str) -> None:
        ac, buf = _console(OutputMode.PLAIN)
        ac._err = ac._out
        getattr(ac, method)("msg")
        assert _plain(buf.getvalue()) == "msg\n"

    def test_no_status_symbols_without_utf8(self) -> None:
        ac = AppConsole(mode=OutputMode.RICH)
        buf = BytesIO()
        ac._out = Console(
            file=TextIOWrapper(buf, encoding="ascii"),
            width=80,
            no_color=True,
            force_terminal=True,
            highlight=False,
            theme=ac._theme,
        )
        ac.success("ok")
        ac._out.file.flush()
        assert _plain(buf.getvalue().decode()) == "ok\n"


# -- mode dispatch matrix ---------------------------------------------------


class TestPrint:
    def test_rich_mode_prints(self) -> None:
        ac, buf = _console(OutputMode.RICH)
        ac.print("hello {}", "world")
        assert "hello world" in buf.getvalue()

    def test_plain_mode_prints_unstyled(self) -> None:
        ac, buf = _console(OutputMode.PLAIN)
        ac.print("hello")
        assert "hello" in buf.getvalue()
        assert "\x1b[" not in buf.getvalue()

    def test_quiet_mode_suppresses(self) -> None:
        ac, buf = _console(OutputMode.QUIET)
        ac.print("hello")
        assert buf.getvalue() == ""

    def test_json_mode_suppresses(self) -> None:
        ac, buf = _console(OutputMode.JSON)
        ac.print("hello")
        assert buf.getvalue() == ""


class TestSemanticMethods:
    @pytest.mark.parametrize("method", ["success", "info", "detail"])
    def test_stdout_methods_no_op_in_quiet_and_json(self, method: str) -> None:
        for mode in (OutputMode.QUIET, OutputMode.JSON):
            ac, buf = _console(mode)
            getattr(ac, method)("msg")
            assert buf.getvalue() == ""

    @pytest.mark.parametrize("method", ["success", "info", "detail"])
    def test_stdout_methods_format_and_print(self, method: str) -> None:
        ac, buf = _console(OutputMode.RICH)
        getattr(ac, method)("value={}", 42)
        assert "value=42" in buf.getvalue()

    @pytest.mark.parametrize("method", ["warning", "error"])
    def test_stderr_methods_go_to_stderr(self, method: str) -> None:
        ac = AppConsole(mode=OutputMode.RICH)
        err_buf = StringIO()
        ac._err = Console(
            file=err_buf,
            width=80,
            no_color=True,
            force_terminal=True,
            highlight=False,
            theme=ac._theme,
        )
        getattr(ac, method)("oops {}", 1)
        assert "oops 1" in err_buf.getvalue()

    @pytest.mark.parametrize("method", ["warning", "error"])
    def test_stderr_methods_no_op_in_quiet_and_json(self, method: str) -> None:
        for mode in (OutputMode.QUIET, OutputMode.JSON):
            ac = AppConsole(mode=mode)
            err_buf = StringIO()
            ac._err = Console(file=err_buf, width=80, theme=ac._theme)
            getattr(ac, method)("oops")
            assert err_buf.getvalue() == ""

    def test_fail_raises_system_exit_with_code_and_writes_stderr(self) -> None:
        ac = AppConsole(mode=OutputMode.RICH)
        err_buf = StringIO()
        ac._err = Console(
            file=err_buf,
            width=80,
            no_color=True,
            force_terminal=True,
            highlight=False,
            theme=ac._theme,
        )
        with pytest.raises(SystemExit) as exc_info:
            ac.fail("bad thing: {}", "oops", code=3)
        assert exc_info.value.code == 3
        assert "bad thing: oops" in err_buf.getvalue()


class TestEmit:
    def test_emit_json_mode_serializes(self) -> None:
        ac, buf = _console(OutputMode.JSON)
        ac.emit({"a": 1})
        assert json.loads(buf.getvalue()) == {"a": 1}

    def test_emit_quiet_with_quiet_text(self) -> None:
        ac, buf = _console(OutputMode.QUIET)
        ac.emit({"a": 1}, quiet_text="done")
        assert buf.getvalue().strip() == "done"

    def test_emit_quiet_without_quiet_text_emits_nothing(self) -> None:
        ac, buf = _console(OutputMode.QUIET)
        ac.emit({"a": 1})
        assert buf.getvalue() == ""

    def test_emit_rich_mode_prints_value(self) -> None:
        ac, buf = _console(OutputMode.RICH)
        ac.emit("a renderable string")
        assert "a renderable string" in buf.getvalue()


class TestJson:
    def test_json_always_emits_even_in_quiet(self) -> None:
        ac, buf = _console(OutputMode.QUIET)
        ac.json({"a": 1})
        assert json.loads(buf.getvalue()) == {"a": 1}

    def test_json_handles_path(self) -> None:
        from pathlib import Path

        ac, buf = _console(OutputMode.RICH)
        ac.json({"p": Path("/tmp/x")})
        assert json.loads(buf.getvalue()) == {"p": "/tmp/x"}

    def test_json_handles_enum(self) -> None:
        from enum import Enum

        class Color(Enum):
            RED = "red"

        ac, buf = _console(OutputMode.RICH)
        ac.json({"c": Color.RED})
        assert json.loads(buf.getvalue()) == {"c": "red"}

    def test_json_handles_datetime(self) -> None:
        from datetime import datetime

        ac, buf = _console(OutputMode.RICH)
        dt = datetime(2026, 1, 1, 12, 0, 0)
        ac.json({"dt": dt})
        assert json.loads(buf.getvalue()) == {"dt": dt.isoformat()}

    def test_json_handles_set(self) -> None:
        ac, buf = _console(OutputMode.RICH)
        ac.json({"s": {3, 1, 2}})
        assert json.loads(buf.getvalue()) == {"s": [1, 2, 3]}

    def test_json_handles_decimal(self) -> None:
        from decimal import Decimal

        ac, buf = _console(OutputMode.RICH)
        ac.json({"d": Decimal("1.5")})
        assert json.loads(buf.getvalue()) == {"d": 1.5}

    def test_json_handles_nested_dataclass(self) -> None:
        from dataclasses import dataclass

        @dataclass
        class Inner:
            value: int

        @dataclass
        class Outer:
            inner: Inner

        ac, buf = _console(OutputMode.RICH)
        ac.json(Outer(Inner(5)))
        assert json.loads(buf.getvalue()) == {"inner": {"value": 5}}


class TestPanel:
    def test_panel_prints_message_and_title_in_a_box(self) -> None:
        ac, buf = _console(OutputMode.RICH)
        ac.panel("hello {}", "world", title="Note")
        out = _plain(buf.getvalue())
        assert "hello world" in out
        assert "Note" in out
        assert "╭" in out

    def test_panel_interprets_markup(self) -> None:
        ac, buf = _console(OutputMode.RICH)
        ac.panel("[bold]x[/bold]")
        out = _plain(buf.getvalue())
        assert "x" in out
        assert "[bold]" not in out

    @pytest.mark.parametrize("mode", [OutputMode.QUIET, OutputMode.JSON])
    def test_panel_no_op_in_quiet_and_json(self, mode: OutputMode) -> None:
        ac, buf = _console(mode)
        ac.panel("hello")
        assert buf.getvalue() == ""


class TestKv:
    def test_kv_aligns_keys_and_values(self) -> None:
        ac, buf = _console(OutputMode.RICH)
        ac.kv({"name": "alpha", "status": "ok"})
        lines = [ln for ln in _plain(buf.getvalue()).splitlines() if ln.strip()]
        assert len(lines) == 2
        assert lines[0].startswith("name") and lines[1].startswith("status")
        assert lines[0].index("alpha") == lines[1].index("ok")

    def test_kv_prints_title_first(self) -> None:
        ac, buf = _console(OutputMode.RICH)
        ac.kv({"a": 1}, title="Summary")
        lines = [ln for ln in _plain(buf.getvalue()).splitlines() if ln.strip()]
        assert lines[0].strip() == "Summary"

    def test_kv_values_are_literal(self) -> None:
        ac, buf = _console(OutputMode.RICH)
        ac.kv({"k": "[bold]v[/bold]"})
        assert "[bold]v[/bold]" in _plain(buf.getvalue())

    def test_kv_json_mode_emits_object(self) -> None:
        ac, buf = _console(OutputMode.JSON)
        ac.kv({"a": 1, "b": "x"}, title="T")
        assert json.loads(buf.getvalue()) == {"a": 1, "b": "x"}

    def test_kv_quiet_mode_no_op(self) -> None:
        ac, buf = _console(OutputMode.QUIET)
        ac.kv({"a": 1})
        assert buf.getvalue() == ""


class TestTable:
    def test_table_json_mode_emits_array_of_objects(self) -> None:
        ac, buf = _console(OutputMode.JSON)
        ac.table("name", "status", rows=[("alpha", "ok"), ("beta", "failed")])
        assert json.loads(buf.getvalue()) == [
            {"name": "alpha", "status": "ok"},
            {"name": "beta", "status": "failed"},
        ]

    def test_table_quiet_mode_no_op(self) -> None:
        ac, buf = _console(OutputMode.QUIET)
        ac.table("name", rows=[("alpha",)])
        assert buf.getvalue() == ""

    def test_table_rich_mode_renders(self) -> None:
        ac, buf = _console(OutputMode.RICH)
        ac.table("name", "status", rows=[("alpha", "ok")])
        out = buf.getvalue()
        assert "name" in out
        assert "alpha" in out

    def test_table_cell_markup_not_styled(self) -> None:
        ac, buf = _console(OutputMode.RICH)
        ac.table("name", rows=[("[red]not styled[/red]",)])
        assert "[red]not styled[/red]" in buf.getvalue()


class TestDiff:
    def test_diff_markup_not_interpreted(self) -> None:
        ac, buf = _console(OutputMode.RICH)
        ac.diff("[red]literal[/red]\n")
        assert "[red]literal[/red]" in buf.getvalue()

    def test_diff_no_op_in_quiet_and_json(self) -> None:
        for mode in (OutputMode.QUIET, OutputMode.JSON):
            ac, buf = _console(mode)
            ac.diff("some diff text")
            assert buf.getvalue() == ""


class TestModeAndEscapeHatch:
    def test_default_mode_from_terminal_detection(self) -> None:
        ac = AppConsole()
        assert ac.mode in (OutputMode.RICH, OutputMode.PLAIN)

    def test_set_mode_returns_self_for_chaining(self) -> None:
        ac = AppConsole()
        result = ac.set_mode(OutputMode.QUIET)
        assert result is ac
        assert ac.mode is OutputMode.QUIET

    def test_rich_property_is_escape_hatch(self) -> None:
        ac = AppConsole()
        assert isinstance(ac.rich, Console)


class TestJsonIsNotReflowed:
    def test_long_json_stays_parseable_in_a_narrow_terminal(self) -> None:
        ac, buf = _console(OutputMode.JSON)
        ac.emit({"path": "a" * 200})
        assert json.loads(buf.getvalue()) == {"path": "a" * 200}


# -- escape -----------------------------------------------------------------


class TestEscape:
    @pytest.mark.parametrize("method", ["success", "info", "detail"])
    def test_stdout_methods_print_escaped_text_literally(self, method: str) -> None:
        ac, buf = _console(OutputMode.RICH)
        getattr(ac, method)("{}", ac.escape("[bold]x[/bold] ["))
        assert "[bold]x[/bold] [" in buf.getvalue()

    @pytest.mark.parametrize("method", ["warning", "error"])
    def test_stderr_methods_print_escaped_text_literally(self, method: str) -> None:
        ac = AppConsole(mode=OutputMode.RICH)
        err_buf = StringIO()
        ac._err = Console(
            file=err_buf,
            width=80,
            no_color=True,
            force_terminal=True,
            highlight=False,
            theme=ac._theme,
        )
        getattr(ac, method)("{}", ac.escape("[bold]x[/bold] ["))
        assert "[bold]x[/bold] [" in err_buf.getvalue()

    def test_escaped_unmatched_closing_tag_does_not_raise(self) -> None:
        ac, buf = _console(OutputMode.RICH)
        ac.info("{}", ac.escape("a [/bold] b"))
        assert "a [/bold] b" in buf.getvalue()

    def test_braces_in_an_argument_print_unchanged(self) -> None:
        ac, buf = _console(OutputMode.RICH)
        ac.info("{}", ac.escape("{x} {}"))
        assert "{x} {}" in buf.getvalue()

    def test_escape_is_callable_on_the_module_console(self) -> None:
        from rn_forge.commons import console

        assert console.escape("[x]") != "[x]"


class _FakeQuestionary:
    """A stand-in `questionary` module that records its `select` call."""

    def __init__(
        self, answer: str = "alpha", error: BaseException | None = None
    ) -> None:
        self.calls: list[tuple[tuple[Any, ...], dict[str, Any]]] = []
        self.module = types.ModuleType("questionary")
        self.module.Choice = lambda title, value: types.SimpleNamespace(  # type: ignore[attr-defined]
            title=title, value=value
        )

        def select(*args: Any, **kwargs: Any) -> Any:
            self.calls.append((args, kwargs))

            def unsafe_ask() -> str:
                if error is not None:
                    raise error
                return answer

            return types.SimpleNamespace(unsafe_ask=unsafe_ask)

        self.module.select = select  # type: ignore[attr-defined]
        self.module.Style = lambda rules: rules  # type: ignore[attr-defined]


_CHOICES = [Choice("alpha", "the first"), Choice("beta")]


def _terminal(monkeypatch: pytest.MonkeyPatch, *, tty: bool) -> None:
    monkeypatch.setattr(sys.stdin, "isatty", lambda: tty)
    monkeypatch.setattr(sys.stdout, "isatty", lambda: tty)


def _answers(monkeypatch: pytest.MonkeyPatch, answers: list[str]) -> Callable[..., str]:
    queue = list(answers)

    def fake_prompt(self: AppConsole, msg: str, **kwargs: Any) -> str:
        return queue.pop(0)

    monkeypatch.setattr(AppConsole, "prompt", fake_prompt)
    return fake_prompt


class TestPrompt:
    def test_prompt_empty_answer_without_default_is_empty_text(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(sys, "stdin", StringIO("\n"))
        ac, _ = _console()
        assert ac.prompt("Name") == ""

    def test_prompt_empty_answer_returns_the_default(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(sys, "stdin", StringIO("\n"))
        ac, _ = _console()
        assert ac.prompt("Name", default="anon") == "anon"


class TestSelect:
    def test_select_fallback_by_number(self, monkeypatch: pytest.MonkeyPatch) -> None:
        _terminal(monkeypatch, tty=False)
        _answers(monkeypatch, ["2"])
        ac, _ = _console()
        assert ac.select("Pick", _CHOICES) == "beta"

    def test_select_fallback_by_value(self, monkeypatch: pytest.MonkeyPatch) -> None:
        _terminal(monkeypatch, tty=False)
        _answers(monkeypatch, ["beta"])
        ac, _ = _console()
        assert ac.select("Pick", _CHOICES) == "beta"

    def test_select_fallback_asks_again_on_a_bad_answer(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _terminal(monkeypatch, tty=False)
        _answers(monkeypatch, ["9", "1"])
        ac, buf = _console()
        assert ac.select("Pick", _CHOICES) == "alpha"
        assert "9 is not one of the choices" in buf.getvalue()

    def test_select_fallback_empty_answer_names_it(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _terminal(monkeypatch, tty=False)
        _answers(monkeypatch, ["", "1"])
        ac, buf = _console()
        assert ac.select("Pick", _CHOICES) == "alpha"
        assert "an empty answer is not one of the choices" in buf.getvalue()

    def test_select_fallback_prints_descriptions_and_the_default(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _terminal(monkeypatch, tty=False)
        _answers(monkeypatch, ["1"])
        ac, buf = _console()
        ac.select("Pick", _CHOICES, default="beta")
        assert "  1) alpha — the first" in buf.getvalue()
        assert "  2) beta (default)" in buf.getvalue()

    def test_select_fallback_lists_in_quiet_mode(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _terminal(monkeypatch, tty=False)
        _answers(monkeypatch, ["1"])
        ac, buf = _console(OutputMode.QUIET)
        ac.select("Pick", _CHOICES)
        assert "  1) alpha — the first" in buf.getvalue()
        assert "  2) beta" in buf.getvalue()

    def test_select_empty_choices_raises(self, monkeypatch: pytest.MonkeyPatch) -> None:
        called: list[str] = []

        def fake_prompt(self: AppConsole, msg: str, **kwargs: Any) -> str:
            called.append(msg)
            return ""

        monkeypatch.setattr(AppConsole, "prompt", fake_prompt)
        ac, _ = _console()
        with pytest.raises(ValueError):
            ac.select("Pick", [])
        assert called == []

    def test_select_unknown_default_raises(self) -> None:
        ac, _ = _console()
        with pytest.raises(ValueError):
            ac.select("Pick", _CHOICES, default="gamma")

    def test_select_arrow_keys_calls_questionary(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _terminal(monkeypatch, tty=True)
        fake = _FakeQuestionary("beta")
        monkeypatch.setitem(sys.modules, "questionary", fake.module)
        ac, _ = _console()
        assert ac.select("Pick", _CHOICES, default="beta") == "beta"
        args, kwargs = fake.calls[0]
        assert args == ("Pick",)
        assert [c.title for c in kwargs["choices"]] == ["alpha — the first", "beta"]
        assert kwargs["default"] is kwargs["choices"][1]
        assert ("highlighted", "reverse") in kwargs["style"]

    def test_select_arrow_keys_without_default_starts_on_the_first(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _terminal(monkeypatch, tty=True)
        fake = _FakeQuestionary()
        monkeypatch.setitem(sys.modules, "questionary", fake.module)
        ac, _ = _console()
        ac.select("Pick", _CHOICES)
        assert fake.calls[0][1]["default"] is None

    def test_select_arrow_keys_interrupt_raises_keyboard_interrupt(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _terminal(monkeypatch, tty=True)
        fake = _FakeQuestionary(error=KeyboardInterrupt())
        monkeypatch.setitem(sys.modules, "questionary", fake.module)
        ac, _ = _console()
        with pytest.raises(KeyboardInterrupt):
            ac.select("Pick", _CHOICES)

    def test_select_without_questionary_falls_back(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _terminal(monkeypatch, tty=True)
        monkeypatch.setitem(sys.modules, "questionary", None)
        _answers(monkeypatch, ["1"])
        ac, _ = _console()
        assert ac.select("Pick", _CHOICES) == "alpha"

    def test_select_without_a_terminal_falls_back(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _terminal(monkeypatch, tty=False)
        fake = _FakeQuestionary()
        monkeypatch.setitem(sys.modules, "questionary", fake.module)
        _answers(monkeypatch, ["2"])
        ac, _ = _console()
        assert ac.select("Pick", _CHOICES) == "beta"
        assert fake.calls == []
