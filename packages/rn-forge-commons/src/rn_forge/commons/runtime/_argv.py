"""Redaction of command arguments and command output."""

from __future__ import annotations

from typing import TYPE_CHECKING

from rn_forge.commons.logging.redaction import REDACTED, RedactionPolicy

if TYPE_CHECKING:
    from collections.abc import Sequence

_POLICY = RedactionPolicy.default()


def redact_argv(args: Sequence[str]) -> list[str]:
    """Return a copy of *args* with secrets replaced.

    The value in `NAME=value`, and the argument after a `-NAME` option, are
    replaced when `NAME` matches the default redaction policy's key pattern.
    """
    return _redact(args)[0]


def redact_output(text: str, args: Sequence[str]) -> str:
    """Return *text* with secrets, and the values *args* name as secret, replaced."""
    # Longest first, so that a value inside another does not leave part of it.
    for value in sorted(_redact(args)[1], key=len, reverse=True):
        # A value quoted in an exception message is escaped.
        for form in (value, repr(value)[1:-1]):
            text = text.replace(form, REDACTED)
    return _POLICY.scrub(text)


def _redact(args: Sequence[str]) -> tuple[list[str], list[str]]:
    redacted: list[str] = []
    hidden: list[str] = []
    hide_next = False
    for arg in map(str, args):
        name, separator, value = arg.partition("=")
        secret = _POLICY.field_pattern.search(name.lstrip("-")) is not None
        if hide_next:
            redacted.append(REDACTED)
            hidden.append(arg)
            hide_next = False
        elif separator and secret:
            redacted.append(f"{_POLICY.scrub(name)}={REDACTED}")
            hidden.append(value)
        else:
            redacted.append(_POLICY.scrub(arg))
            hide_next = secret and arg.startswith("-")
    return redacted, [value for value in hidden if value]
