"""Console output: a Rich-based, quiet/JSON-aware output facade.

Human-readable logs use stderr; :meth:`AppConsole.emit` writes command output
to stdout so machine-readable output remains separate.

Typical usage::

    from rn_forge.commons import console, OutputMode

    console.info("Starting {}", "job")
    console.success("Wrote [path]{}[/path]", console.escape(path))
    console.table("name", "status", rows=[("alpha", "ok"), ("beta", "failed")])
    console.set_mode(OutputMode.JSON)
    console.emit({"status": "ok"})
"""

from __future__ import annotations

import os
import sys
from collections.abc import Iterable, Mapping, Sequence
from contextlib import AbstractContextManager, contextmanager, nullcontext
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, NoReturn, Self, cast

from rich.console import Console
from rich.markup import escape as _escape_markup
from rich.panel import Panel
from rich.prompt import Confirm, Prompt
from rich.syntax import Syntax
from rich.table import Table
from rich.text import Text
from rich.theme import Theme
from rn_forge.commons.fs.documents import JsonUtils

__all__ = [
    "DEFAULT_THEME",
    "AppConsole",
    "Choice",
    "Console",
    "OutputMode",
    "console",
]

DEFAULT_THEME = Theme(
    {
        "success": "bold green",
        "warning": "yellow",
        "error": "bold red",
        "muted": "dim",
        "highlight": "bold cyan",
        "path": "cyan",
        "cmd": "bold",
    },
    inherit=False,
)
"""The named styles every :class:`AppConsole` defines; usable in markup, e.g. ``[path]``."""

_STATUS_SYMBOLS = {"success": "✓ ", "warning": "! ", "error": "✗ "}


@dataclass(frozen=True)
class Choice:
    """One option offered by :meth:`AppConsole.select`."""

    value: str
    """The text :meth:`AppConsole.select` returns when this option is chosen."""
    description: str = ""
    """Optional text shown beside the value."""


class OutputMode(StrEnum):
    """Output mode for :class:`AppConsole`."""

    RICH = "rich"
    """Default: styled output, tables, colour."""
    PLAIN = "plain"
    """No styling (explicit override; also what a non-TTY gets)."""
    QUIET = "quiet"
    """Suppress everything except explicit ``quiet_text``."""
    JSON = "json"
    """Machine-readable output only."""


def _format(msg: Any, args: tuple[Any, ...]) -> Any:
    """``{}``-format *msg* with *args* when both are present, matching the AppLogger idiom."""
    if args and isinstance(msg, str):
        return msg.format(*args)
    return msg


class AppConsole:
    """Facade over :class:`rich.console.Console` with quiet and JSON modes.

    Access :attr:`rich` for unsupported Rich features such as progress bars,
    live displays, and custom renderables.
    """

    def __init__(
        self,
        *,
        mode: OutputMode | None = None,
        stderr: bool = False,
        theme: Theme | None = None,
    ) -> None:
        """Initialize :class:`AppConsole`.

        Args:
            mode: Initial output mode. Defaults to :attr:`OutputMode.RICH`
                when stdout is a TTY, else :attr:`OutputMode.PLAIN`.
            stderr: When ``True``, the primary console (and therefore
                :attr:`rich`) writes to stderr instead of stdout.
            theme: Styles overlaid on :data:`DEFAULT_THEME` for the
                underlying console(s); a name it defines replaces the default.
        """
        self._theme = Theme({**DEFAULT_THEME.styles, **(theme.styles if theme else {})})
        # highlight=False: this facade prints curated messages, not values for
        # interactive inspection — Rich's automatic ReprHighlighter would bold
        # numbers/strings/brackets in ordinary log-style text even with colour
        # disabled (bold is not a colour), which looks like a rendering bug.
        self._out = Console(stderr=stderr, theme=self._theme, highlight=False)
        self._err: Console | None = self._out if stderr else None
        self._mode = mode if mode is not None else self._default_mode()
        self._sync_no_color()

    def _default_mode(self) -> OutputMode:
        return OutputMode.RICH if self._out.is_terminal else OutputMode.PLAIN

    def _sync_no_color(self) -> None:
        no_color = self._no_color()
        self._out.no_color = no_color
        if self._err is not None:
            self._err.no_color = no_color

    def _no_color(self) -> bool:
        return self._mode is not OutputMode.RICH or os.environ.get("NO_COLOR", "") != ""

    def _symbol(self, console: Console, kind: str) -> str:
        if self._mode is OutputMode.RICH and console.encoding.lower().startswith("utf"):
            return _STATUS_SYMBOLS[kind]
        return ""

    @property
    def _stderr(self) -> Console:
        if self._err is None:
            self._err = Console(stderr=True, theme=self._theme, highlight=False)
            self._err.no_color = self._no_color()
        return self._err

    # -- mode ---------------------------------------------------------------

    @property
    def mode(self) -> OutputMode:
        """The current :class:`OutputMode`."""
        return self._mode

    def set_mode(self, mode: OutputMode) -> Self:
        """Set the output mode. Returns ``self`` for chaining."""
        self._mode = mode
        self._sync_no_color()
        return self

    @property
    def rich(self) -> Console:
        """The underlying :class:`rich.console.Console`."""
        return self._out

    # -- core -----------------------------------------------------------

    def print(
        self, msg: Any = "", *args: Any, style: str | None = None, markup: bool = True
    ) -> None:
        """Print *msg*, ``{}``-formatted with *args*. No-op in ``QUIET``/``JSON``."""
        if self._mode in (OutputMode.QUIET, OutputMode.JSON):
            return
        self._out.print(_format(msg, args), style=style, markup=markup)

    def emit(self, value: Any, *, quiet_text: str | None = None) -> None:
        """Emit *value* according to the current mode.

        - ``JSON`` -> :meth:`json`.
        - ``QUIET`` -> print *quiet_text* unstyled if given, else nothing.
        - else -> ``self.rich.print(value)`` (renders ``Table``/``Panel``/``str``/renderables).
        """
        if self._mode is OutputMode.JSON:
            self.json(value)
        elif self._mode is OutputMode.QUIET:
            if quiet_text is not None:
                self._out.print(quiet_text, markup=False)
        else:
            self._out.print(value)

    def json(self, value: Any) -> None:
        """Serialize *value* via :meth:`JsonUtils.serialize` and print it. Always emits, even in ``QUIET``.

        Printed with ``soft_wrap`` so Rich neither wraps nor crops it: a
        machine-readable payload that the console reflowed at terminal width
        is no longer parseable, and the consumer is a pipe, not a reader.
        """
        self._out.print(JsonUtils.serialize(value), markup=False, soft_wrap=True)

    # -- semantic (all {}-formatting, all no-op in QUIET/JSON) --------------

    @staticmethod
    def escape(text: str) -> str:
        """Return *text* with Rich markup neutralised, so it prints literally.

        Use it on untrusted text (subprocess output, paths, user input) printed
        through a markup-interpreting method such as :meth:`info`. Pass the
        result as a ``{}`` argument, not inside the message::

            console.info("Wrote {}", console.escape(path))
        """
        return _escape_markup(text)

    def success(self, msg: str, *args: Any) -> None:
        """Print *msg* in the ``success`` style. No-op in ``QUIET``/``JSON``.

        In ``RICH`` mode on a UTF-8 terminal the line starts with ``✓``.
        """
        self.print(self._symbol(self._out, "success") + msg, *args, style="success")

    def info(self, msg: str, *args: Any) -> None:
        """Print *msg* unstyled. No-op in ``QUIET``/``JSON``."""
        self.print(msg, *args)

    def detail(self, msg: str, *args: Any) -> None:
        """Print *msg* in the ``muted`` style. No-op in ``QUIET``/``JSON``."""
        self.print(msg, *args, style="muted")

    def warning(self, msg: str, *args: Any) -> None:
        """Print *msg* in the ``warning`` style to stderr. No-op in ``QUIET``/``JSON``.

        In ``RICH`` mode on a UTF-8 terminal the line starts with ``!``.
        """
        if self._mode in (OutputMode.QUIET, OutputMode.JSON):
            return
        err = self._stderr
        err.print(self._symbol(err, "warning") + _format(msg, args), style="warning")

    def error(self, msg: str, *args: Any) -> None:
        """Print *msg* in the ``error`` style to stderr. No-op in ``QUIET``/``JSON``.

        In ``RICH`` mode on a UTF-8 terminal the line starts with ``✗``.
        """
        if self._mode in (OutputMode.QUIET, OutputMode.JSON):
            return
        err = self._stderr
        err.print(self._symbol(err, "error") + _format(msg, args), style="error")

    def fail(self, msg: str, *args: Any, code: int = 1) -> NoReturn:
        """Call :meth:`error`, then raise :exc:`SystemExit` with *code*.

        Raises ``SystemExit`` rather than ``typer.Exit`` — this module has no
        Typer dependency; Typer/Click both handle a bare ``SystemExit`` fine.
        """
        self.error(msg, *args)
        raise SystemExit(code)

    # -- structures -----------------------------------------------------

    def table(
        self,
        *columns: str,
        rows: Iterable[Sequence[Any]],
        title: str | None = None,
        **table_kwargs: Any,
    ) -> None:
        """Build and print a table in one call. No-op in ``QUIET``.

        Non-``str`` cells go through ``str()``. Cell content is never
        interpreted as markup — data values are untrusted. In ``JSON`` mode,
        emits ``[{column: cell, ...}, ...]`` instead of a table.
        """
        if self._mode is OutputMode.QUIET:
            return
        rows = list(rows)
        if self._mode is OutputMode.JSON:
            self.json([dict(zip(columns, row, strict=False)) for row in rows])
            return
        tbl = Table(*columns, title=title, **table_kwargs)
        for row in rows:
            tbl.add_row(*(Text(str(cell)) for cell in row))
        self._out.print(tbl)

    def panel(self, msg: str, *args: Any, title: str | None = None) -> None:
        """Print *msg*, ``{}``-formatted with *args*, inside a box. No-op in ``QUIET``/``JSON``.

        Markup in *msg* is interpreted, as in :meth:`info`; pass untrusted text
        through :meth:`escape` as a ``{}`` argument.
        """
        if self._mode in (OutputMode.QUIET, OutputMode.JSON):
            return
        self._out.print(Panel(_format(msg, args), title=title))

    def kv(self, mapping: Mapping[str, Any], *, title: str | None = None) -> None:
        """Print *mapping* as an aligned key/value list. No-op in ``QUIET``.

        Values go through ``str()`` and are never interpreted as markup — data
        values are untrusted. *title*, if given, is printed first in bold as
        literal text. In ``JSON`` mode, emits the mapping as an object and
        ignores *title*.
        """
        if self._mode is OutputMode.QUIET:
            return
        if self._mode is OutputMode.JSON:
            self.json(dict(mapping))
            return
        if title:
            self._out.print(Text(title, style="bold"))
        if not mapping:
            return
        grid = Table.grid(padding=(0, 2))
        grid.add_column()
        grid.add_column()
        for key, value in mapping.items():
            grid.add_row(Text(str(key), style="muted"), Text(str(value)))
        self._out.print(grid)

    def diff(self, text: str, *, title: str | None = None) -> None:
        """Print *text* as a syntax-highlighted unified diff. No-op in ``QUIET``/``JSON``.

        *text* is rendered via :class:`rich.syntax.Syntax`, which never
        interprets markup — diff text is untrusted.
        """
        if self._mode in (OutputMode.QUIET, OutputMode.JSON):
            return
        if title:
            self._out.rule(title)
        self._out.print(Syntax(text, "diff"))

    def rule(self, title: str = "") -> None:
        """Print a horizontal rule. No-op in ``QUIET``/``JSON``."""
        if self._mode in (OutputMode.QUIET, OutputMode.JSON):
            return
        self._out.rule(title)

    # -- interaction (always uses the real stdin/stdout, ignores QUIET) -----

    def confirm(self, msg: str, *, default: bool = False) -> bool:
        """Prompt for a yes/no confirmation. Ignores the current output mode."""
        return Confirm.ask(msg, default=default, console=self._out)

    def prompt(
        self, msg: str, *, default: str | None = None, password: bool = False
    ) -> str:
        """Prompt for a line of input. Ignores the current output mode.

        An empty answer returns *default*, or ``""`` when there is none.
        """
        if default is None:
            # Rich returns its ``default`` for an empty answer, even ``None``.
            return Prompt.ask(msg, password=password, console=self._out)
        return Prompt.ask(msg, default=default, password=password, console=self._out)

    def select(
        self, msg: str, choices: Sequence[Choice], *, default: str | None = None
    ) -> str:
        """Ask the user to pick one of *choices* and return its ``value``.

        At a terminal with the ``prompts`` extra installed, this is an arrow-key
        menu; otherwise it is a numbered list answered by number or by value.
        Ignores the current output mode.

        Args:
            msg: The question to show.
            choices: The options, in display order.
            default: The ``value`` preselected, or ``None`` for the first.

        Raises:
            ValueError: *choices* is empty, or *default* is not one of the values.
            KeyboardInterrupt: The user interrupted the arrow-key menu.
        """
        if not choices:
            raise ValueError("choices must not be empty")
        values = [c.value for c in choices]
        if default is not None and default not in values:
            raise ValueError(f"default {default!r} is not one of the choices")

        def title(c: Choice) -> str:
            return f"{c.value} — {c.description}" if c.description else c.value

        try:
            import questionary
        except ImportError:
            questionary = None
        if questionary is not None and sys.stdin.isatty() and sys.stdout.isatty():
            items = [questionary.Choice(title=title(c), value=c.value) for c in choices]
            start = next((i for i in items if i.value == default), None)
            # Reverse video marks the pointed-at row, not only the small pointer.
            style = questionary.Style([("highlighted", "reverse"), ("pointer", "bold")])
            return cast(
                str,
                questionary.select(
                    msg, choices=items, default=start, style=style
                ).unsafe_ask(),
            )

        for n, c in enumerate(choices, 1):
            suffix = " (default)" if c.value == default else ""
            self._out.print(f"  {n}) {title(c)}{suffix}", markup=False)
        while True:
            answer = self.prompt(msg, default=default)
            if answer in values:
                return answer
            if answer.isdecimal() and 1 <= int(answer) <= len(choices):
                return values[int(answer) - 1]
            shown = answer or "an empty answer"
            self._out.print(f"{shown} is not one of the choices", markup=False)

    def status(self, msg: str) -> AbstractContextManager[None]:
        """Return a spinner context manager in ``RICH`` mode, a no-op otherwise."""
        if self._mode is not OutputMode.RICH:
            return nullcontext()
        return self._status_context(msg)

    @contextmanager
    def _status_context(self, msg: str):
        with self._out.status(msg):
            yield


console: AppConsole = AppConsole()
