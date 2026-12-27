"""Django middleware that logs each request."""

from __future__ import annotations

import asyncio
import contextvars
import logging
import time
from collections.abc import Awaitable, Callable, Collection
from inspect import iscoroutinefunction, markcoroutinefunction
from typing import Any, cast

from django.http import HttpRequest
from django.http.response import HttpResponseBase
from rn_forge.commons.logging import AppLogger
from rn_forge.commons.logging.server import mark_middleware_installed
from rn_forge.web import LEGACY_LIVENESS_PATH, LIVENESS_PATH, READINESS_PATH

__all__ = ["RequestLogMiddleware"]

_LOGGER = AppLogger.get_logger("rn_forge.http")

type _GetResponse = Callable[
    [HttpRequest], HttpResponseBase | Awaitable[HttpResponseBase]
]


class RequestLogMiddleware:
    """Log one line per HTTP request, under WSGI and ASGI.

    Records go to the ``rn_forge.http`` logger. The message is
    ``request.complete`` and the fields are ``extra`` attributes:
    ``http.request.method``, ``url.path``, ``http.response.status_code``,
    ``duration_ms`` and, only when true, ``disconnected``.

    The record is ``INFO``, or ``DEBUG`` for a path in :attr:`quiet_paths`. It
    is written when the response is returned, or, for a streaming response,
    when the response is closed. An exception that reaches the middleware is
    logged as status 500 and propagates unchanged. No traceback is logged.

    ``disconnected`` is set, with no status, when an ASGI request is cancelled
    before its response is returned.
    """

    sync_capable = True
    async_capable = True

    quiet_paths: Collection[str] = (
        LIVENESS_PATH,
        READINESS_PATH,
        LEGACY_LIVENESS_PATH,
    )
    """Paths logged at ``DEBUG``."""

    def __init__(self, get_response: _GetResponse) -> None:
        self.get_response = get_response
        self._is_async = iscoroutinefunction(get_response)
        if self._is_async:
            markcoroutinefunction(self)
        mark_middleware_installed()

    def __call__(
        self, request: HttpRequest
    ) -> HttpResponseBase | Awaitable[HttpResponseBase]:
        """Run the middleware for one request."""
        if self._is_async:
            return self._call_async(request)
        get_response = cast(
            "Callable[[HttpRequest], HttpResponseBase]", self.get_response
        )
        level = self._level(request)
        if not _LOGGER.isEnabledFor(level):
            return get_response(request)
        begun = time.perf_counter()
        try:
            response = get_response(request)
        except BaseException:
            _log(level, request, begun, status=500)
            raise
        return _finish(level, request, begun, response)

    async def _call_async(self, request: HttpRequest) -> HttpResponseBase:
        get_response = cast(
            "Callable[[HttpRequest], Awaitable[HttpResponseBase]]", self.get_response
        )
        level = self._level(request)
        if not _LOGGER.isEnabledFor(level):
            return await get_response(request)
        begun = time.perf_counter()
        try:
            response = await get_response(request)
        except asyncio.CancelledError:
            _log(level, request, begun, disconnected=True)
            raise
        except BaseException:
            _log(level, request, begun, status=500)
            raise
        return _finish(level, request, begun, response)

    def _level(self, request: HttpRequest) -> int:
        return logging.DEBUG if request.path in self.quiet_paths else logging.INFO


def _finish(
    level: int, request: HttpRequest, begun: float, response: HttpResponseBase
) -> HttpResponseBase:
    """Log *response* now, or when it is closed if it is streaming."""
    if not response.streaming:
        _log(level, request, begun, status=response.status_code)
        return response

    context = contextvars.copy_context()
    close = response.close
    logged = False

    def close_and_log() -> None:
        nonlocal logged
        try:
            if not logged:
                logged = True
                context.run(_log, level, request, begun, status=response.status_code)
        finally:
            close()

    response.close = close_and_log
    return response


def _log(
    level: int,
    request: HttpRequest,
    begun: float,
    *,
    status: int | None = None,
    disconnected: bool = False,
) -> None:
    fields: dict[str, Any] = {
        "http.request.method": request.method,
        "url.path": request.path,
        "duration_ms": round((time.perf_counter() - begun) * 1000, 3),
    }
    if status is not None:
        fields["http.response.status_code"] = status
    if disconnected:
        fields["disconnected"] = True
    _LOGGER.log(level, "request.complete", extra=fields)
