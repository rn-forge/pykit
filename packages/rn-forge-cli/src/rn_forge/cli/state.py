"""Per-invocation values a tool hands between command levels."""

from __future__ import annotations

from typing import cast

from typer._click.globals import get_current_context

__all__ = ["CliState"]

_META_KEY = "rn_forge.cli.state"


def _store(*, create: bool) -> dict[type, object]:
    # Click shares one ``meta`` dict across nested contexts, so every level of
    # one invocation sees the same store; a new run builds a new root context.
    meta = get_current_context().find_root().meta
    if create:
        return cast(dict[type, object], meta.setdefault(_META_KEY, {}))
    return cast(dict[type, object], meta.get(_META_KEY, {}))


class CliState:
    """Values of a tool's own types, stored for the running invocation.

    A root or group extension :meth:`put`\\ s what its flag parsed, and the
    commands below it, or the base a command extension calls, :meth:`get` it.
    """

    @classmethod
    def put(cls, value: object) -> None:
        """Store *value* under its exact type, replacing one of the same type.

        Raises:
            RuntimeError: Called outside a running command.
        """
        _store(create=True)[type(value)] = value

    @classmethod
    def get[T](cls, kind: type[T]) -> T | None:
        """Return the value stored under exactly *kind*, or ``None``.

        Raises:
            RuntimeError: Called outside a running command.
        """
        return cast(T | None, _store(create=False).get(kind))
