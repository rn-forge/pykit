"""Set an application up with one call.

:func:`initialize_app` needs the ``settings`` extra, and the ``otel`` extra for
a tracer provider. Not imported by ``rn_forge.commons``; import this module
directly.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Literal

from rn_forge.commons.logging.logger import AppLogger
from rn_forge.commons.logging.server import replace_server_access_log
from rn_forge.commons.logging.settings import LogSettings
from rn_forge.commons.tracing import setup_tracing

__all__ = ["initialize_app"]

_initialized = False


def initialize_app(
    name: str,
    *,
    settings: LogSettings | None = None,
    tracing: bool | Callable[[], object] = True,
    server_access_log: Literal["replace", "keep"] = "replace",
    **logging_options: Any,
) -> AppLogger:
    """Set up logging, tracing and the server's access log.

    The log goes to stdout unless :attr:`LogSettings.log_stream` or a *stream*
    argument says otherwise.

    In this order:

    1. :meth:`LogSettings.initialize_logging` configures logging.
    1. *tracing* is called, when it is callable.
    1. :func:`~rn_forge.commons.tracing.setup_tracing` sets a tracer provider,
       unless *tracing* is ``False``.
    1. :func:`~rn_forge.commons.logging.server.replace_server_access_log` drops
       the server's repeated lines, unless *server_access_log* is ``"keep"``.

    A call after one that succeeded changes nothing and does not call
    *tracing*. After a call that raised, the next one runs every step again.

    Args:
        name: Name for the root application logger.
        settings: The logging settings. Defaults to ``LogSettings.load()``.
        tracing: ``True`` sets a tracer provider that exports nothing, unless
            one is set. A function, such as one that configures a tracing
            backend, is called first; its return value is ignored. ``False``
            sets no provider.
        server_access_log: ``"replace"`` or ``"keep"``.
        **logging_options: Other arguments of
            :meth:`LogSettings.initialize_logging`.

    Returns:
        The application's logger named *name*.

    Raises:
        ValueError: *tracing* or *server_access_log* is not one of the choices.
        ImportError: *tracing* is not ``False`` and the OpenTelemetry SDK is not
            installed.

    Example::

        initialize_app("orders")
        app = FastApiApp()
    """
    global _initialized
    if not (isinstance(tracing, bool) or callable(tracing)):
        raise ValueError(  # noqa: TRY004  # one error for both arguments
            f"tracing must be True, False or a callable: {tracing!r}"
        )
    if server_access_log not in ("replace", "keep"):
        raise ValueError(
            f"server_access_log must be 'replace' or 'keep': {server_access_log!r}"
        )
    if _initialized:
        return AppLogger.get_logger(name)

    if settings is None:
        settings = LogSettings.load()
    if settings.log_stream is None and logging_options.get("stream") is None:
        logging_options["stream"] = "stdout"
    logger = settings.initialize_logging(name, **logging_options)
    if callable(tracing):
        tracing()
    if tracing is not False:
        setup_tracing()
    if server_access_log == "replace":
        replace_server_access_log()
    _initialized = True
    return logger
