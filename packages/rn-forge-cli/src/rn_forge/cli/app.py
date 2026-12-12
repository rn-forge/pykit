"""Typer application setup and error-to-exit-code handling."""

from __future__ import annotations

import importlib.metadata
import inspect
import re
from collections.abc import Callable, Mapping, Sequence
from enum import IntEnum
from pathlib import Path
from typing import Any, Self

import typer
from rich.errors import StyleSyntaxError
from rich.style import Style
from rn_forge.cli.extend import extend as extend_command
from rn_forge.cli.extend import takes_base_command
from rn_forge.cli.options import (
    CliOptions,
    JsonOption,
    LogFileOption,
    LogLevel,
    LogLevelOption,
    NoColorOption,
    QuietOption,
)
from rn_forge.cli.params import translate
from rn_forge.cli.surface import SURFACE_KEY, CliSurface, CommandSurface
from rn_forge.commons.exceptions import AppException
from rn_forge.commons.lang.utils import AppUtils
from rn_forge.commons.logging import AppLogger
from rn_forge.commons.runtime.console import console
from typer._click.core import ParameterSource

# Typer 0.26 vendors Click, so `click.UsageError` and Typer's own are different
# classes and an `except click.UsageError` never fires. These are the ones a
# Typer command actually raises. The import is private, which is the cost of
# Typer not re-exporting them; the `typer>=0.26.8` floor is what pins it.
from typer._click.exceptions import ClickException
from typer._click.exceptions import UsageError as typer_usage_error
from typer._click.globals import get_current_context

__all__ = ["CliApp", "CliGroup", "ExitCode", "UsageError", "run"]

_LOGGER = AppLogger.get_logger(__name__)


class UsageError(typer_usage_error):
    """A refused flag combination or argument; exits with :attr:`ExitCode.USAGE`.

    Click prints the running command's usage line before the message. Outside a
    running command the error carries no context.
    """

    def __init__(self, message: str) -> None:
        super().__init__(message, ctx=get_current_context(silent=True))


_BRACKET_GROUP = re.compile(r"\[([^\[\]]*)\]")


def _escape_markup(text: str) -> str:
    """Escape each ``[...]`` group in *text* that is not Rich markup.

    A group stays markup when it is a closing tag or parses as a Rich style.
    """

    def escape(match: re.Match[str]) -> str:
        content = match.group(1)
        if not content or content.startswith("/"):
            return match.group(0)
        try:
            Style.parse(content)
        except StyleSyntaxError:
            return "\\" + match.group(0)
        return match.group(0)

    return _BRACKET_GROUP.sub(escape, text)


_SECTION_HEADER = re.compile(
    r"^(?:Args|Arguments|Returns|Raises|Yields|Examples|Note):$", re.MULTILINE
)


def _strip_sections(doc: str) -> str:
    """Return *doc* up to its first Google-style section header.

    A header is a line that is, in full, ``Args:``, ``Arguments:``,
    ``Returns:``, ``Raises:``, ``Yields:``, ``Examples:`` or ``Note:``.
    """
    header = _SECTION_HEADER.search(doc)
    return (doc[: header.start()] if header else doc).rstrip()


class ExitCode(IntEnum):
    """Exit codes returned by an ``rn-forge`` CLI."""

    OK = 0
    """The command succeeded."""
    FAILURE = 1
    """The command ran and failed — the ordinary error exit."""
    USAGE = 2
    """The command line itself was wrong: an unknown flag, a bad value."""
    INTERRUPTED = 130
    """The user interrupted the command (``128 + SIGINT``)."""

    @classmethod
    def for_error(cls, error: BaseException) -> int:
        """Return the exit code *error* maps to.

        Explicit exit signals retain their supplied code, including codes not
        represented by :class:`ExitCode`.
        """
        if isinstance(error, typer.Exit):
            return error.exit_code
        if isinstance(error, SystemExit):
            return 0 if error.code is None else int(error.code)
        if isinstance(error, typer_usage_error):
            return cls.USAGE
        if isinstance(error, ClickException):
            return error.exit_code
        if isinstance(error, typer.Abort | KeyboardInterrupt):
            return cls.INTERRUPTED
        return cls.FAILURE


def run(app: typer.Typer, args: Sequence[str] | None = None, **kwargs: Any) -> int:
    """Invoke *app*, reporting whatever escapes it, and return an exit code.

    Diagnosed :class:`~rn_forge.commons.exceptions.AppException` instances are
    reported without a traceback; unexpected exceptions are logged in full.
    The console mode on return is the mode on entry.

    Args:
        app: The Typer application to run.
        args: The command line, defaulting to ``sys.argv[1:]``.
        **kwargs: Forwarded to the underlying Click command.

    Returns:
        The exit code to hand to :func:`sys.exit`.
    """
    prior = console.mode
    try:
        command = typer.main.get_command(app)
        # `standalone_mode=False` stops Click from printing and exiting on its
        # own, so the codes below are the only ones this process can produce.
        # In that mode Click *returns* the code an explicit exit asked for.
        result = command(args=args, standalone_mode=False, **kwargs)
        return result if isinstance(result, int) else ExitCode.OK
    except (typer.Exit, SystemExit) as exit_signal:
        return ExitCode.for_error(exit_signal)
    except typer.Abort, KeyboardInterrupt:
        console.warning("Interrupted.")
        return ExitCode.INTERRUPTED
    except ClickException as command_line_error:
        command_line_error.show()
        return ExitCode.for_error(command_line_error)
    except AppException as failure:
        # `.message`, not `str(failure)`: AppException's __str__ is the
        # diagnostic form (`-1 | text | {}`), which is right for a log line and
        # wrong for the one sentence a person reads on their terminal.
        console.error("{}", failure.message)
        _LOGGER.debug("Command failed", exc_info=True)
        return ExitCode.FAILURE
    except Exception as unexpected:
        console.error("Unexpected error: {}", unexpected)
        _LOGGER.exception("Unhandled exception escaped the command")
        return ExitCode.FAILURE
    finally:
        console.set_mode(prior)


def _no_callback() -> None:
    pass


def _load_extension(key: str, path: str) -> Callable[..., Any]:
    """Import the extension function *path* names, reporting it under *key*."""
    try:
        function = AppUtils.import_string(path)
    except Exception as error:
        raise AppException("Cannot import {} {!r}: {}", key, path, error) from error
    if not callable(function):
        raise AppException("{} {!r} is not callable", key, path)
    return function


def _refuse_base_command(key: str, name: str, function: Callable[..., Any]) -> None:
    if takes_base_command(function):
        raise AppException("{} {!r} cannot take a BaseCommand parameter", key, name)


class CliGroup(typer.Typer):
    """Subcommand group that needs no ``typer`` import.

    Build one, register commands on it, and declare it as a ``[cli]`` target::

        repo_app = CliGroup(help="Act on a git repository.")


        @repo_app.command("sync")
        def repo_sync(path: Path | None = None) -> None: ...

    The root application's options and exit-code mapping apply to its commands.
    ``Option`` and ``Argument`` markers work on its commands and on a callback
    registered with :meth:`callback`.
    """

    def __init__(self, help: str | None = None, **typer_kwargs: Any) -> None:
        """Initialize the group.

        ``no_args_is_help=True`` and ``pretty_exceptions_show_locals=False``
        are set by default and may be overridden through *typer_kwargs*.

        Args:
            help: The group's ``--help`` description.
            **typer_kwargs: Forwarded to the :class:`typer.Typer` constructor.
        """
        typer_kwargs.setdefault("no_args_is_help", True)
        typer_kwargs.setdefault("pretty_exceptions_show_locals", False)
        super().__init__(help=help, **typer_kwargs)

    def command[F: Callable[..., Any]](
        self, name: str | None = None, **kwargs: Any
    ) -> Callable[[F], F]:
        """Register a command, translating ``Option``/``Argument`` markers.

        Takes the arguments of :meth:`typer.Typer.command` and returns the
        decorated function unchanged.

        Raises:
            AppException: A parameter carries more than one declaration.
        """
        register = super().command(name, **kwargs)

        def decorator(func: F) -> F:
            register(translate(func))
            return func

        return decorator

    def callback[F: Callable[..., Any]](self, **kwargs: Any) -> Callable[[F], F]:
        """Register the group's callback, translating ``Option``/``Argument`` markers.

        Takes the arguments of :meth:`typer.Typer.callback` and returns the
        decorated function unchanged.

        Raises:
            AppException: A parameter carries more than one declaration.
        """
        register = super().callback(**kwargs)

        def decorator(func: F) -> F:
            register(translate(func))
            return func

        return decorator


class CliApp(CliGroup):
    """Typer application with standard logging, output, and exit handling.

    Construct one directly, or build it from a repository's declared ``[cli]``
    surface::

        app = CliApp("golden-app", "Do the thing.")            # explicit
        app = CliApp.from_config(Path(__file__).parent / "config.toml")

    Either way the root callback already takes ``--log-level``/``--log-file``
    and ``--quiet``/``--json``/``--no-color``, and :meth:`__call__` returns a
    mapped exit code — so ``[project.scripts]`` needs nothing but ``mypkg.cli:app``, with no
    ``main()``.

    Typer is inherited rather than wrapped, so ``@app.command()``,
    ``add_typer`` and the full constructor keyword set remain available.
    """

    def __init__(
        self,
        name: str,
        help: str | None = None,
        *,
        default_log_level: LogLevel = LogLevel.VERBOSE,
        version: str | None = None,
        extend: Callable[..., Any] | None = None,
        **typer_kwargs: Any,
    ) -> None:
        """Initialize the application and register its root callback.

        ``no_args_is_help=True`` and ``pretty_exceptions_show_locals=False``
        are set by default and may be overridden through *typer_kwargs*.

        Args:
            name: The app name, also used (lowercased, spaces replaced with
                ``_``) as the root logger name.
            help: The app's ``--help`` description.
            default_log_level: Default value for ``--log-level``.
            version: The version ``--version`` prints as ``<name> <version>``.
                Without one the app has no ``--version`` option.
            extend: A function whose ``Option`` parameters become extra root
                options. It runs after the standard root setup on every
                invocation, so :meth:`CliOptions.current` already holds the
                root flags. It cannot take a ``BaseCommand`` parameter.
            **typer_kwargs: Forwarded to the :class:`typer.Typer` constructor.
        """
        typer_kwargs.setdefault("no_args_is_help", True)
        typer_kwargs.setdefault("pretty_exceptions_show_locals", False)
        super().__init__(name=name, help=help, **typer_kwargs)
        if extend is not None:
            _refuse_base_command("extend", extend.__name__, extend)
        self._logger_name = name.replace(" ", "_").lower()

        def _root(
            ctx: typer.Context,
            log_level: LogLevelOption = default_log_level,
            log_file: LogFileOption = None,
            quiet: QuietOption = False,
            json_output: JsonOption = False,
            no_color: NoColorOption = False,
        ) -> None:
            # `--json` needs no special handling for logging: AppLogger sends
            # console records to stderr, so a stdout payload stays parseable
            # whatever the level is and wherever on the command line it was
            # given.
            CliOptions(quiet=quiet, json_output=json_output, no_color=no_color).apply(
                ctx
            )
            explicit = any(
                ctx.get_parameter_source(name) is not ParameterSource.DEFAULT
                for name in ("log_level", "log_file")
            )
            AppLogger.initialize(
                root_logger_name=self._logger_name,
                level=log_level.to_int(),
                file=str(log_file) if log_file else None,
                force_reconfigure=explicit,
            )

        def register(root: Callable[..., Any]) -> None:
            self.callback()(root if extend is None else extend_command(root, extend))

        if version is None:
            register(_root)
            return

        def _show_version(requested: bool) -> None:
            if requested:
                typer.echo(f"{name} {version}")
                raise typer.Exit(ExitCode.OK)

        # A default-value Option, not Annotated: with postponed annotations the
        # local `_show_version` would not resolve. Eager, so it runs before the
        # command is resolved and before `_root`.
        def _root_with_version(
            ctx: typer.Context,
            log_level: LogLevelOption = default_log_level,
            log_file: LogFileOption = None,
            quiet: QuietOption = False,
            json_output: JsonOption = False,
            no_color: NoColorOption = False,
            show_version: bool = typer.Option(
                False,
                "--version",
                callback=_show_version,
                is_eager=True,
                help="Show the version and exit.",
            ),
        ) -> None:
            _root(ctx, log_level, log_file, quiet, json_output, no_color)

        register(_root_with_version)

    @classmethod
    def from_config(
        cls,
        source: str | Path | Mapping[str, Any],
        *,
        key: str = SURFACE_KEY,
        **typer_kwargs: Any,
    ) -> Self:
        """Build the application a repository's ``[cli]`` table describes.

        Args:
            source: A path to the configuration document, or an already-parsed
                mapping. See :meth:`CliSurface.load`.
            key: The table the surface lives under.
            **typer_kwargs: Forwarded to the constructor.

        Raises:
            AppException: The document has no surface table, a declared value
                has the wrong type, or a command's target cannot be imported.
        """
        return cls.from_surface(CliSurface.load(source, key=key), **typer_kwargs)

    @classmethod
    def from_surface(cls, surface: CliSurface, **typer_kwargs: Any) -> Self:
        """Build the application an already-parsed *surface* describes.

        Raises:
            AppException: ``surface.distribution`` is not an installed
                distribution, or a command's target cannot be imported.
        """
        if surface.distribution is not None:
            try:
                typer_kwargs["version"] = importlib.metadata.version(
                    surface.distribution
                )
            except importlib.metadata.PackageNotFoundError as error:
                raise AppException(
                    "Distribution {!r} is not installed", surface.distribution
                ) from error
        if surface.extend is not None:
            key = f"[{SURFACE_KEY}] extend"
            root_extension = _load_extension(key, surface.extend)
            _refuse_base_command(key, surface.extend, root_extension)
            typer_kwargs["extend"] = root_extension
        app = cls(
            surface.name,
            _escape_markup(surface.help) if surface.help else surface.help,
            default_log_level=surface.default_log_level,
            **typer_kwargs,
        )
        for command in surface.commands:
            app.add_declared(command)
        _LOGGER.verbose(
            "CliApp: built {} with {} command(s)",
            surface.name,
            len(surface.commands),
        )
        return app

    def add_declared(self, command: CommandSurface) -> None:
        """Attach one declared command or namespace, importing its target by name.

        Raises:
            AppException: The target cannot be imported, or is neither a
                :class:`typer.Typer` nor callable.
        """
        try:
            target = AppUtils.import_string(command.target)
        except Exception as error:
            raise AppException(
                "Cannot import command {!r} from {!r}: {}",
                command.name,
                command.target,
                error,
            ) from error
        text = command.help
        if text is None:
            if isinstance(target, typer.Typer):
                text = target.info.help if isinstance(target.info.help, str) else None
            elif callable(target):
                text = _strip_sections(inspect.getdoc(target) or "")
        help_text = _escape_markup(text) if text else None
        key = f"[[{SURFACE_KEY}.commands]] {command.name} extend"
        extension = (
            None if command.extend is None else _load_extension(key, command.extend)
        )
        if isinstance(target, typer.Typer):
            if extension is None:
                self.add_typer(target, name=command.name, help=help_text)
                return
            _refuse_base_command(key, str(command.extend), extension)
            own = target.registered_callback
            base = own.callback if own is not None and own.callback else _no_callback
            self.add_typer(
                target,
                name=command.name,
                help=help_text,
                callback=extend_command(base, extension),
            )
            return
        if not callable(target):
            raise AppException(
                "Command {!r} target {!r} is neither a Typer app nor callable",
                command.name,
                command.target,
            )
        if extension is not None:
            target = extend_command(target, extension)
        self.command(name=command.name, help=help_text)(target)

    def run(self, args: Sequence[str] | None = None, **kwargs: Any) -> int:
        """Invoke this application and return its exit code. See :func:`run`."""
        return run(self, args, **kwargs)

    def __call__(self, *args: Any, **kwargs: Any) -> int:
        """Invoke the application and return its exit code.

        Unlike :meth:`typer.Typer.__call__`, which runs Click in standalone
        mode and raises :exc:`SystemExit`, this returns the code — so a
        generated console script (``sys.exit(app())``) gets the mapping in
        :func:`run` for free.
        """
        return self.run(*args, **kwargs)
