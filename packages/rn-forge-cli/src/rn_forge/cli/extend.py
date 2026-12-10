"""Compose a command with an extension function, and separate a result from its output."""

from __future__ import annotations

import functools
import inspect
from collections.abc import Callable, Mapping
from types import MappingProxyType
from typing import Any, get_args, get_type_hints

import typer
from rn_forge.cli.params import Argument, Option, translate
from rn_forge.commons.exceptions import AppException

__all__ = ["BaseCommand", "extend", "renders"]

_FUNC = "_renders_func"
_RENDER = "_renders_render"


class BaseCommand:
    """The command an extension extends, as the extension's parameter.

    Declare it as a parameter annotation, ``base: BaseCommand``; :func:`extend`
    passes an instance. Calling it runs the base command.
    """

    def __init__(
        self, name: str, func: Callable[..., Any], params: Mapping[str, Any]
    ) -> None:
        """Bind the base *func* named *name* to its parsed *params*."""
        self._name = name
        self._func = func
        self._params = MappingProxyType(dict(params))
        self._called = False
        self._result: Any = None

    @property
    def params(self) -> Mapping[str, Any]:
        """The parsed values of the base command's parameters, read-only."""
        return self._params

    @property
    def called(self) -> bool:
        """Whether the base has run through this object."""
        return self._called

    @property
    def result(self) -> Any:
        """The result of the last call, or ``None`` before any."""
        return self._result

    def __call__(self, **overrides: Any) -> Any:
        """Run the base with its parsed values, each override replacing one.

        Returns the base's result, not rendered.

        Raises:
            AppException: An override names a parameter the base does not have.
        """
        for name in overrides:
            if name not in self._params:
                raise AppException("{!r} is not a parameter of {!r}", name, self._name)
        self._result = self._func(**{**self._params, **overrides})
        self._called = True
        return self._result


def renders[F: Callable[..., Any]](
    render: Callable[[Any], int | None],
) -> Callable[[F], F]:
    """Return a decorator that prints a command's result through *render*.

    The decorated function returns its result; the wrapper calls
    ``render(result)`` after it. A non-zero ``int`` from *render* becomes the
    command's exit code once it has printed. :func:`extend` reaches the
    unrendered function to render once for the composed command.
    """

    def decorator(func: F) -> F:
        @functools.wraps(func)
        def wrapper(**kwargs: Any) -> Any:
            result = func(**kwargs)
            _finish(render, result)
            return result

        setattr(wrapper, _FUNC, func)
        setattr(wrapper, _RENDER, render)
        return wrapper  # type: ignore[return-value]

    return decorator


def _finish(render: Callable[[Any], int | None], value: Any) -> None:
    code = render(value)
    if isinstance(code, int) and code != 0:
        raise typer.Exit(code)


def _resolved(func: Callable[..., Any]) -> tuple[inspect.Signature, dict[str, Any]]:
    return inspect.signature(func), get_type_hints(func, include_extras=True)


def _metadata(hint: Any) -> tuple[Any, ...]:
    return get_args(hint)[1:] if hasattr(hint, "__metadata__") else ()


def _flags(name: str, hint: Any) -> set[str]:
    """Return the flags a parameter declares, or its derived flag."""
    for item in _metadata(hint):
        if isinstance(item, typer.models.OptionInfo):
            # typer.Option(*flags) stores a leading flag as the default.
            lead = item.default
            decls = [lead] if isinstance(lead, str) and lead.startswith("-") else []
            decls += [str(d) for d in item.param_decls or ()]
        elif isinstance(item, Option):
            decls = list(item.flags)
        else:
            continue
        flags = {part.strip() for d in decls for part in d.split("/")}
        if flags:
            return flags
    return {"--" + name.replace("_", "-")}


def _is_argument(hint: Any) -> bool:
    return any(
        isinstance(item, (Argument, typer.models.ArgumentInfo))
        for item in _metadata(hint)
    )


def takes_base_command(func: Callable[..., Any]) -> bool:
    """Return whether a parameter of *func* is annotated ``BaseCommand``."""
    hints = get_type_hints(func, include_extras=True)
    return any(hint is BaseCommand for hint in hints.values())


def extend(
    base: Callable[..., Any], extension: Callable[..., Any]
) -> Callable[..., Any]:
    """Compose *base* and *extension* into one command to register.

    The command's options are the base's followed by the extension's, under the
    base's name and help text. *base* may be a plain, translated or
    :func:`renders` function.

    Without a :class:`BaseCommand` parameter, the extension runs after the base
    ran and its result was rendered; a non-zero render code stops the command
    before the extension. With one, the extension decides when to call the
    base; the result is rendered once after it returns, taken from the
    extension's return value, else the last ``base()`` call.

    Raises:
        AppException: An extension parameter reuses a base parameter's name or
            flag, is an ``Argument``, or more than one parameter is a
            ``BaseCommand``.
    """
    render: Callable[[Any], int | None] | None = getattr(base, _RENDER, None)
    raw: Callable[..., Any] = getattr(base, _FUNC, base)
    base_fn = translate(raw)
    ext_fn = translate(extension)
    base_sig, base_hints = _resolved(base_fn)
    ext_sig, ext_hints = _resolved(ext_fn)
    ext_name = extension.__name__

    base_flags = {
        flag
        for name in base_sig.parameters
        if not _is_argument(base_hints.get(name))
        for flag in _flags(name, base_hints.get(name))
    }
    holders = [n for n in ext_sig.parameters if ext_hints.get(n) is BaseCommand]
    if len(holders) > 1:
        raise AppException(
            "{!r} has more than one BaseCommand parameter: {}",
            ext_name,
            ", ".join(holders),
        )
    holder = holders[0] if holders else None
    for name in ext_sig.parameters:
        if name == holder:
            continue
        hint = ext_hints.get(name)
        if name in base_sig.parameters:
            raise AppException(
                "Parameter {!r} of {!r} is already a parameter of {!r}",
                name,
                ext_name,
                base.__name__,
            )
        if _is_argument(hint):
            raise AppException(
                "Parameter {!r} of {!r} is an Argument; an extension takes options only",
                name,
                ext_name,
            )
        clash = _flags(name, hint) & base_flags
        if clash:
            raise AppException(
                "Parameter {!r} of {!r} uses {} already used by {!r}",
                name,
                ext_name,
                ", ".join(sorted(clash)),
                base.__name__,
            )

    ext_names = [n for n in ext_sig.parameters if n != holder]
    base_names = list(base_sig.parameters)

    def composed(**kwargs: Any) -> Any:
        base_kwargs = {n: kwargs[n] for n in base_names}
        ext_kwargs = {n: kwargs[n] for n in ext_names}
        if holder is None:
            result = raw(**base_kwargs)
            if render is not None:
                _finish(render, result)
            extension(**ext_kwargs)
            return None
        command = BaseCommand(base.__name__, raw, base_kwargs)
        returned = extension(**ext_kwargs, **{holder: command})
        if render is None:
            return None
        if returned is not None:
            if command.called and not isinstance(returned, type(command.result)):
                raise AppException(
                    "{!r} returned {} but {!r} returns {}",
                    ext_name,
                    type(returned).__name__,
                    base.__name__,
                    type(command.result).__name__,
                )
            _finish(render, returned)
        elif command.called:
            _finish(render, command.result)
        return None

    composed.__name__ = base.__name__
    composed.__qualname__ = base.__qualname__
    composed.__doc__ = base.__doc__
    composed.__module__ = base.__module__
    kept = [*base_names, *ext_names]
    resolved = {
        **{n: base_hints.get(n, base_sig.parameters[n].annotation) for n in base_names},
        **{n: ext_hints.get(n, ext_sig.parameters[n].annotation) for n in ext_names},
    }
    params = [
        (
            base_sig.parameters[n]
            if n in base_sig.parameters
            else ext_sig.parameters[n]
        ).replace(kind=inspect.Parameter.KEYWORD_ONLY, annotation=resolved[n])
        for n in kept
    ]
    composed.__signature__ = inspect.Signature(params)
    composed.__annotations__ = {**resolved, "return": None}
    return composed
