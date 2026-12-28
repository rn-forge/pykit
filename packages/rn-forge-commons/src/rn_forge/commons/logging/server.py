"""Replace the application server's access log with pykit's request log.

:func:`replace_server_access_log` is for applications.
:func:`mark_middleware_installed` and :func:`mark_exception_logged` are for
framework adapters.
"""

from __future__ import annotations

import logging

__all__ = [
    "mark_exception_logged",
    "mark_middleware_installed",
    "replace_server_access_log",
]

_ACCESS_LOGGERS = ("uvicorn.access", "gunicorn.access")
_LOGGED = "_rn_forge_logged"

_installed = False


class _AccessFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        return not (
            _installed and logging.getLogger("rn_forge.http").isEnabledFor(logging.INFO)
        )


class _TracebackFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        exc = record.exc_info[1] if record.exc_info else None
        return not getattr(exc, _LOGGED, False)


_access_filter = _AccessFilter()
_traceback_filter = _TracebackFilter()


def replace_server_access_log() -> None:
    """Drop the uvicorn and gunicorn records that pykit's own repeat.

    An access record is dropped while a pykit request middleware has been
    installed and ``rn_forge.http`` is enabled for ``INFO``. A record on
    ``uvicorn.error`` is dropped when pykit has logged its exception. All other
    records pass. Calling this again changes nothing.

    The effect is process-wide: the access records of an application without
    the middleware, served by the same process, are dropped too.

    Example::

        LogSettings().initialize_logging("app")
        replace_server_access_log()
    """
    for name in _ACCESS_LOGGERS:
        logging.getLogger(name).addFilter(_access_filter)
    logging.getLogger("uvicorn.error").addFilter(_traceback_filter)


def mark_middleware_installed() -> None:
    """Record that a request-logging middleware is installed in the process."""
    global _installed
    _installed = True


def mark_exception_logged(exc: BaseException) -> None:
    """Record on *exc* that it has been logged with its traceback."""
    # Not setattr, which a frozen dataclass exception refuses.
    vars(exc)[_LOGGED] = True
