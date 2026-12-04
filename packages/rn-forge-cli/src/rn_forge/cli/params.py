"""Typer-free markers for a command parameter's flags, help and positional form."""

from __future__ import annotations

import functools
import inspect
from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated, Any, get_args, get_type_hints

import typer
from rn_forge.commons.exceptions import AppException

__all__ = ["Argument", "Option"]


@dataclass(frozen=True, init=False)
class Option:
    """Declare a command option's flags and help without importing ``typer``.

    Put it in ``Annotated[...]`` on a command parameter. Without flags the flag
    is derived from the parameter name.

    Example::

        message: Annotated[str | None, Option("-m", "--message", help="Text.")] = None
    """

    flags: tuple[str, ...]
    help: str | None

    def __init__(self, *flags: str, help: str | None = None) -> None:
        """Store the option's *flags* and *help* text."""
        object.__setattr__(self, "flags", flags)
        object.__setattr__(self, "help", help)


@dataclass(frozen=True)
class Argument:
    """Declare a positional command argument without importing ``typer``.

    Put it in ``Annotated[...]`` on a command parameter.

    Example::

        name: Annotated[str, Argument(help="The entry to show.")]
    """

    help: str | None = None


def _to_typer(item: object) -> object:
    if isinstance(item, Option):
        return typer.Option(*item.flags, help=item.help)
    if isinstance(item, Argument):
        return typer.Argument(help=item.help)
    return item


def translate(func: Callable[..., Any]) -> Callable[..., Any]:
    """Return *func*, or a wrapper whose markers are replaced by Typer's."""
    hints = get_type_hints(func, include_extras=True)
    signature = inspect.signature(func)
    translated: dict[str, Any] = {}
    for name in signature.parameters:
        hint = hints.get(name)
        if hint is None or not hasattr(hint, "__metadata__"):
            continue
        base, *metadata = get_args(hint)
        markers = sum(isinstance(m, (Option, Argument)) for m in metadata)
        infos = sum(isinstance(m, typer.models.ParameterInfo) for m in metadata)
        if markers > 1 or (markers and infos):
            raise AppException(
                "Parameter {!r} of {!r} has more than one parameter declaration",
                name,
                func.__name__,
            )
        if markers:
            translated[name] = Annotated[base, *(_to_typer(m) for m in metadata)]
    if not translated:
        return func

    resolved = {**hints, **translated}

    @functools.wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        return func(*args, **kwargs)

    # Typer reads the signature and get_type_hints, so both must hold real
    # objects rather than the postponed-annotation strings.
    wrapper.__signature__ = signature.replace(  # type: ignore[attr-defined]
        parameters=[
            p.replace(annotation=resolved.get(n, p.annotation))
            for n, p in signature.parameters.items()
        ],
        return_annotation=resolved.get("return", signature.return_annotation),
    )
    wrapper.__annotations__ = resolved
    return wrapper
