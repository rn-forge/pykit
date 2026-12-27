"""Fields added to every record logged while a block is active."""

from __future__ import annotations

import contextlib
from collections.abc import Generator, Mapping
from contextvars import ContextVar

_FIELDS: ContextVar[Mapping[str, object]] = ContextVar("rn_forge_log_fields")


def current_fields() -> Mapping[str, object]:
    """Return the fields of the active :func:`log_fields` blocks."""
    return _FIELDS.get({})


@contextlib.contextmanager
def log_fields(**fields: object) -> Generator[None]:
    """Add *fields* to the records logged in this context until the block exits.

    Nested blocks merge and the inner value of a field wins.
    """
    token = _FIELDS.set({**current_fields(), **fields})
    try:
        yield
    finally:
        _FIELDS.reset(token)
