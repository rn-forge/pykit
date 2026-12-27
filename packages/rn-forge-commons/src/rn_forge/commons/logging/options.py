"""Logging switches that are not logger levels, readable without any extra.

Provides:

- :class:`LogOptions` — the switches, with their defaults.
- :func:`log_options` — the process's current switches.
"""

from __future__ import annotations

from dataclasses import dataclass

__all__ = ["LogOptions", "log_options"]


@dataclass(frozen=True)
class LogOptions:
    """What a logging call reads besides its logger's level.

    Attributes:
        http_bodies: Log request and response bodies, at ``DEBUG``.
        sql_parameters: Log bound values.
        slow_ms: Milliseconds after which a statement or an actor call is slow;
            ``0`` turns the check off.
        hung_seconds: Seconds after which a request with no response yet is
            reported as hung; ``0`` turns the check off.
    """

    http_bodies: bool = False
    sql_parameters: bool = False
    slow_ms: int = 500
    hung_seconds: float = 30


_current = LogOptions()


def log_options() -> LogOptions:
    """Return the process's current options.

    They are the defaults until
    :meth:`~rn_forge.commons.logging.settings.LogSettings.initialize_logging`
    configures logging.
    """
    return _current


def _set_log_options(options: LogOptions) -> None:  # pyright: ignore[reportUnusedFunction]
    global _current
    _current = options
