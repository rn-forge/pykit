"""Framework-independent ASGI middleware and type aliases.

The middleware wraps any ASGI application — FastAPI, Starlette, or Django
served over ASGI.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable, Collection, MutableMapping
from typing import Any

from rn_forge.commons.fs.documents import JsonUtils
from rn_forge.commons.logging import AppLogger, log_options
from rn_forge.commons.logging.server import mark_middleware_installed
from rn_forge.web import _http_log
from rn_forge.web.exceptions import ContentTooLarge
from rn_forge.web.problem import BLANK_TYPE, CONTENT_TOO_LARGE, PROBLEM_MEDIA_TYPE
from rn_forge.web.tracing import TRACE_ID_KEY, current_trace_id

__all__ = [
    "ASGIApp",
    "BodySizeLimitMiddleware",
    "Message",
    "Receive",
    "RequestLogMiddleware",
    "Scope",
    "Send",
]

type Scope = MutableMapping[str, Any]
"""The ASGI connection scope."""

type Message = MutableMapping[str, Any]
"""One ASGI event, in either direction."""

type Receive = Callable[[], Awaitable[Message]]
"""The ASGI receive callable."""

type Send = Callable[[Message], Awaitable[None]]
"""The ASGI send callable."""

type ASGIApp = Callable[[Scope, Receive, Send], Awaitable[None]]
"""An ASGI application or middleware."""

_logger = AppLogger.get_logger("rn_forge.http")

_FINAL_MESSAGES = ("http.response.body", "http.response.pathsend")


def _get_header(headers: object, name: str) -> str | None:
    """Return the first value of *name* from a raw ASGI header list.

    ASGI headers are a list of ``(bytes, bytes)`` pairs and field names are
    case-insensitive, so both sides are lowercased before comparison.
    """
    if not isinstance(headers, list):
        return None
    wanted = name.lower().encode("latin-1")
    for entry in headers:  # pyright: ignore[reportUnknownVariableType]
        if not isinstance(entry, (tuple, list)) or len(entry) != 2:  # pyright: ignore[reportUnknownArgumentType]
            continue
        key, value = entry  # pyright: ignore[reportUnknownVariableType]
        if (
            isinstance(key, bytes)
            and key.lower() == wanted
            and isinstance(value, bytes)
        ):
            return value.decode("latin-1")
    return None


class BodySizeLimitMiddleware:
    """Reject a request body over *max_bytes* with RFC 9110 §15.5.14's 413.

    Rejects a declared ``Content-Length`` over the limit before the downstream
    application runs at all. A streamed body with no (or an understated)
    ``Content-Length`` is checked as it arrives; :class:`ContentTooLarge` is
    raised out of the wrapped ``receive`` so the downstream application's read
    aborts, and this middleware sends the 413 itself — unless the downstream
    application already started its own response, in which case nothing more
    can be done and the partial response stands.

    Args:
        app: The downstream ASGI application.
        max_bytes: The largest body this middleware admits.
    """

    def __init__(self, app: ASGIApp, max_bytes: int) -> None:
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Run the middleware for one connection."""
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        declared = _get_header(scope.get("headers"), "content-length")
        if (
            declared is not None
            and declared.isdigit()
            and int(declared) > self.max_bytes
        ):
            await _send_413(send, str(scope.get("path", "")))
            return

        started = False

        async def send_wrapper(message: Message) -> None:
            nonlocal started
            if message.get("type") == "http.response.start":
                started = True
            await send(message)

        received = 0

        async def receive_wrapper() -> Message:
            nonlocal received
            message = await receive()
            received += len(message.get("body", b""))
            if received > self.max_bytes:
                raise ContentTooLarge("Request body exceeds the configured limit")
            return message

        try:
            await self.app(scope, receive_wrapper, send_wrapper)
        except ContentTooLarge:
            if started:
                raise
            await _send_413(send, str(scope.get("path", "")))


async def _send_413(send: Send, path: str) -> None:
    """Send a minimal, framework-free 413 problem response."""
    body = JsonUtils.serialize(
        {
            "type": BLANK_TYPE,
            "title": CONTENT_TOO_LARGE.title,
            "status": CONTENT_TOO_LARGE.status,
            "detail": "Request body exceeds the configured limit",
            "instance": path,
            TRACE_ID_KEY: current_trace_id(),
        },
        default=None,
    ).encode()
    await send(
        {
            "type": "http.response.start",
            "status": CONTENT_TOO_LARGE.status,
            "headers": [
                (b"content-type", PROBLEM_MEDIA_TYPE.encode()),
                (b"content-length", str(len(body)).encode()),
            ],
        }
    )
    await send({"type": "http.response.body", "body": body})


class RequestLogMiddleware:
    """Log one line per HTTP request, and a warning while a request hangs.

    Records go to the ``rn_forge.http`` logger. The message is the event name
    and the fields are ``extra`` attributes: ``http.request.method``,
    ``url.path``, ``http.response.status_code``, ``duration_ms`` and, only when
    true, ``disconnected``.

    ``request.complete`` is written once, when the application returns or
    raises, at ``INFO``, or at ``DEBUG`` for a path in *quiet_paths*. The status
    is the one sent; 500 when the application raises before a response starts,
    and absent when it returns without one. Exceptions propagate unchanged and
    no traceback is logged.

    ``disconnected`` means the client had left before the response was
    complete.

    While ``rn_forge.http`` is enabled for ``DEBUG`` as a request begins,
    ``request.started`` is written at ``DEBUG`` before the application is
    called, for quiet paths too, with ``http.request.method``, ``url.path``,
    ``url.query`` (absent when empty) and ``http.request.headers``.
    ``request.complete`` then also has ``http.response.headers``, when a
    response started. With ``log_options().http_bodies`` it has, for
    ``http.request.body`` and ``http.response.body`` alike, ``.size`` and
    ``.type``, the content of a JSON or text body, and ``.truncated`` when that
    content was cut. Secrets are redacted in the records, and the messages are
    passed on unchanged.

    ``request.hung`` is a ``WARNING`` written when no response has started
    ``log_options().hung_seconds`` after the request began; ``0`` turns it off.

    Other scopes, and every request while ``rn_forge.http`` is not enabled for
    ``WARNING``, pass straight through.

    No maintained request-logging library covers both FastAPI and Django.
    """

    def __init__(self, app: ASGIApp, quiet_paths: Collection[str] = ()) -> None:
        self.app = app
        self.quiet_paths = frozenset(quiet_paths)
        mark_middleware_installed()

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Run the middleware for one connection."""
        if scope.get("type") != "http" or not _logger.isEnabledFor(logging.WARNING):
            await self.app(scope, receive, send)
            return

        begun = time.perf_counter()
        path = str(scope.get("path", ""))
        fields: dict[str, Any] = {
            "http.request.method": scope.get("method"),
            "url.path": path,
        }
        timer: asyncio.TimerHandle | None = None
        hung_seconds = log_options().hung_seconds
        if hung_seconds > 0:
            timer = asyncio.get_running_loop().call_later(
                hung_seconds, _log_hung, dict(fields)
            )
        channel = _WatchedReceive(receive)
        app_receive: Receive = channel.receive
        status: int | None = None
        debug = _logger.isEnabledFor(logging.DEBUG)
        bodies = debug and log_options().http_bodies
        request_headers: dict[str, str] = {}
        response_headers: dict[str, str] | None = None
        request_body = _http_log.Body()
        response_body = _http_log.Body()
        if debug:
            request_headers = _http_log.headers(scope.get("headers"))
            started = dict(fields)
            query = _http_log.query(scope.get("query_string", b"").decode("latin-1"))
            if query:
                started["url.query"] = query
            started["http.request.headers"] = request_headers
            _logger.debug("request.started", extra=started)

        async def counting_receive() -> Message:
            message = await channel.receive()
            if message.get("type") == "http.request":
                request_body.add(message.get("body", b""))
            return message

        if bodies:
            app_receive = counting_receive

        async def send_wrapper(message: Message) -> None:
            nonlocal status, response_headers
            kind = message.get("type")
            if kind == "http.response.start":
                status = message.get("status")
                if timer is not None:
                    timer.cancel()
                if debug:
                    response_headers = _http_log.headers(message.get("headers"))
            else:
                if bodies and kind == "http.response.body":
                    response_body.add(message.get("body", b""))
                if kind in _FINAL_MESSAGES and not message.get("more_body"):
                    await channel.look()
            await send(message)

        try:
            await self.app(scope, app_receive, send_wrapper)
        except BaseException:
            if status is None:
                status = 500
            raise
        finally:
            if timer is not None:
                timer.cancel()
            try:
                await channel.look()
            finally:
                if status is not None:
                    fields["http.response.status_code"] = status
                fields["duration_ms"] = round((time.perf_counter() - begun) * 1000, 3)
                if channel.disconnected:
                    fields["disconnected"] = True
                if response_headers is not None:
                    fields["http.response.headers"] = response_headers
                if bodies:
                    fields |= request_body.fields("http.request.body", request_headers)
                    fields |= response_body.fields(
                        "http.response.body", response_headers or {}
                    )
                level = logging.DEBUG if path in self.quiet_paths else logging.INFO
                _logger.log(level, "request.complete", extra=fields)


def _log_hung(fields: dict[str, Any]) -> None:
    _logger.warning("request.hung", extra=fields)


class _WatchedReceive:
    """A ``receive`` callable that notes whether the client has disconnected."""

    def __init__(self, receive: Receive) -> None:
        self.disconnected = False
        self._receive = receive
        self._looked = False
        self._kept: Message | None = None

    async def receive(self) -> Message:
        if self._kept is not None:
            message, self._kept = self._kept, None
            return message
        message = await self._receive()
        # Once the response is complete, a server reports a disconnect anyway.
        if not self._looked and message.get("type") == "http.disconnect":
            self.disconnected = True
        return message

    async def look(self) -> None:
        """Check once, without waiting, for a disconnect the server is holding."""
        if self._looked:
            return
        self._looked = True
        if self.disconnected:
            return

        async def pending() -> Message:
            return await self._receive()

        task = asyncio.create_task(pending())
        try:
            await asyncio.sleep(0)
        finally:
            task.cancel()
        await asyncio.wait([task])
        # A failed receive must not replace the application's own exception.
        if task.cancelled() or task.exception() is not None:
            return
        message = task.result()
        if message.get("type") == "http.disconnect":
            self.disconnected = True
        else:
            self._kept = message
