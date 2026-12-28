"""Statement, slow-statement and failure records on the ``rn_forge.sql`` logger.

Provides:

- :func:`log_sql` — log the statements an engine runs.
- :func:`quiet_sql` — leave ordinary statements out of the log.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Generator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any

from rn_forge.commons.logging import AppLogger, log_options
from sqlalchemy import event
from sqlalchemy.engine import Connection, Engine, ExceptionContext
from sqlalchemy.ext.asyncio import AsyncEngine

__all__ = ["log_sql", "quiet_sql"]

_logger = AppLogger.get_logger("rn_forge.sql")

_STARTED = "rn_forge.sql.started"
_QUIET = ContextVar("rn_forge.sql.quiet", default=False)


def log_sql(engine: AsyncEngine | Engine) -> None:
    """Log the statements *engine* runs on the ``rn_forge.sql`` logger.

    A statement gives at most one record, whose message is ``sql.statement``
    (``DEBUG``), ``sql.slow`` (``WARNING``, over ``log_options().slow_ms``
    unless that is ``0``) or ``sql.failed`` (``WARNING``). The record's
    ``extra`` fields are ``statement``, ``duration_ms``, ``row_count``,
    ``error`` and, when ``log_options().sql_parameters`` is true,
    ``parameters``. A cancelled statement and an error with no statement are not
    logged. Calling it again on the same engine does nothing.

    Args:
        engine: The engine to listen to.
    """
    target = engine.sync_engine if isinstance(engine, AsyncEngine) else engine
    if event.contains(target, "before_cursor_execute", _before):
        return
    event.listen(target, "before_cursor_execute", _before)
    event.listen(target, "after_cursor_execute", _after)
    event.listen(target, "handle_error", _failed)


@contextmanager
def quiet_sql() -> Generator[None]:
    """Leave ``sql.statement`` out of the log for statements run in the block.

    ``sql.slow`` and ``sql.failed`` are still logged. Only the current task or
    thread is affected, and blocks can be nested. Do not hold it across a
    ``yield`` in a generator, where it would apply to the caller.
    """
    token = _QUIET.set(True)
    try:
        yield
    finally:
        _QUIET.reset(token)


def _before(connection: Connection, *_: Any) -> None:
    connection.info[_STARTED] = time.perf_counter()


def _after(
    connection: Connection,
    cursor: Any,
    statement: str,
    parameters: Any,
    *_: Any,
) -> None:
    duration_ms = _elapsed_ms(connection)
    slow_ms = log_options().slow_ms
    slow = slow_ms > 0 and duration_ms is not None and duration_ms > slow_ms
    if _QUIET.get() and not slow:
        return
    _log(
        "sql.slow" if slow else "sql.statement",
        logging.WARNING if slow else logging.DEBUG,
        statement,
        parameters,
        duration_ms,
        row_count=cursor.rowcount,
    )


def _failed(context: ExceptionContext) -> None:
    connection = context.connection
    duration_ms = None
    # Reading info on a closed or invalidated connection raises.
    if connection is not None and not (connection.closed or connection.invalidated):
        duration_ms = _elapsed_ms(connection)
    error = context.original_exception
    # A cancellation is a BaseException that is not an Exception.
    if context.statement is None or not isinstance(error, Exception):
        return
    _log(
        "sql.failed",
        logging.WARNING,
        context.statement,
        context.parameters,
        duration_ms,
        error=type(error).__name__,
    )


def _elapsed_ms(connection: Connection) -> float | None:
    started = connection.info.pop(_STARTED, None)
    return None if started is None else (time.perf_counter() - started) * 1000


def _log(
    name: str,
    level: int,
    statement: str,
    parameters: Any,
    duration_ms: float | None,
    *,
    row_count: int = -1,
    error: str | None = None,
) -> None:
    if not _logger.isEnabledFor(level):
        return
    fields: dict[str, object] = {"statement": statement}
    if duration_ms is not None:
        fields["duration_ms"] = round(duration_ms, 3)
    if row_count >= 0:
        fields["row_count"] = row_count
    if error is not None:
        fields["error"] = error
    if log_options().sql_parameters:
        fields["parameters"] = parameters
    _logger.log(level, name, extra=fields)
