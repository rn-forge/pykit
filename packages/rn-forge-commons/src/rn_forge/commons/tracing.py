"""Trace IDs for an application with no tracing backend.

:func:`setup_tracing` needs the ``otel`` extra; the module imports without it.
"""

from __future__ import annotations

from rn_forge.commons.logging.logger import AppLogger

__all__ = ["setup_tracing"]

_LOGGER = AppLogger.get_logger("rn_forge.tracing")


def setup_tracing() -> None:
    """Set a tracer provider that exports nothing, unless one is already set.

    With no provider set, an OpenTelemetry SDK ``TracerProvider`` with no span
    processor becomes the global provider. A provider that is already set is
    kept, and ``tracing.provider_kept`` is logged on ``rn_forge.tracing`` at
    ``INFO``, with its class name in the ``provider`` field.

    Raises:
        ImportError: The OpenTelemetry SDK is not installed.

    Example::

        setup_tracing()
        app = FastApiApp()
    """
    try:
        from opentelemetry import trace
        from opentelemetry.sdk.trace import TracerProvider
    except ImportError as error:
        raise ImportError(
            "setup_tracing() needs the OpenTelemetry SDK: "
            "install rn-forge-commons[otel]"
        ) from error

    provider = trace.get_tracer_provider()
    if isinstance(provider, trace.ProxyTracerProvider):
        trace.set_tracer_provider(TracerProvider())
    else:
        _LOGGER.info(
            "tracing.provider_kept", extra={"provider": type(provider).__name__}
        )
