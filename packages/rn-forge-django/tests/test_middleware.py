from __future__ import annotations

import asyncio
import contextvars
import io
import logging
from collections.abc import AsyncIterator, Iterator

import pytest
from asgiref.sync import sync_to_async
from django.http import (
    FileResponse,
    Http404,
    HttpResponse,
    StreamingHttpResponse,
)
from django.test import AsyncClient, Client, RequestFactory, override_settings
from django.urls import path
from rn_forge.commons.logging import server
from rn_forge.django.middleware import RequestLogMiddleware
from rn_forge.web import LEGACY_LIVENESS_PATH, LIVENESS_PATH, READINESS_PATH
from rn_forge.web import RequestLogMiddleware as AsgiRequestLogMiddleware

pytestmark = pytest.mark.unit

_VAR: contextvars.ContextVar[str] = contextvars.ContextVar("_VAR")
_FILE_BYTES = b"file bytes\n" * 1000


def _ok(request):
    return HttpResponse("ok")


def _missing(request):
    raise Http404


def _boom(request):
    raise RuntimeError("boom")


def _sync_chunks() -> Iterator[bytes]:
    yield b"one"
    yield b"two"


async def _async_chunks() -> AsyncIterator[bytes]:
    yield b"one"
    yield b"two"


def _sync_stream(request):
    return StreamingHttpResponse(_sync_chunks())


async def _async_stream(request):
    return StreamingHttpResponse(_async_chunks())


def _file(request):
    return FileResponse(io.BytesIO(_FILE_BYTES))


urlpatterns = [
    path("ok", _ok),
    path("missing", _missing),
    path("boom", _boom),
    path("sync-stream", _sync_stream),
    path("async-stream", _async_stream),
    path("file", _file),
]

_WIRING = {
    "ROOT_URLCONF": __name__,
    "MIDDLEWARE": ["rn_forge.django.middleware.RequestLogMiddleware"],
}

_OUTCOMES = [("/ok", 200), ("/missing", 404), ("/boom", 500)]


@pytest.fixture(autouse=True)
def http_logger() -> Iterator[logging.Logger]:
    logger = logging.getLogger("rn_forge.http")
    level = logger.level
    logger.setLevel(logging.DEBUG)
    yield logger
    logger.setLevel(level)


@pytest.fixture(autouse=True)
def _wiring() -> Iterator[None]:
    with override_settings(**_WIRING):
        yield


def _records(caplog) -> list[logging.LogRecord]:
    return [r for r in caplog.records if r.name == "rn_forge.http"]


def _get(client_class, url: str):
    client = client_class(raise_request_exception=False)
    if client_class is AsyncClient:
        return asyncio.run(client.get(url))
    return client.get(url)


def _field_names(record: logging.LogRecord) -> set[str]:
    bare = logging.getLogger("rn_forge.http").makeRecord(
        "rn_forge.http", logging.INFO, "", 0, "", (), None
    )
    return set(vars(record)) - set(vars(bare)) - {"message", "asctime"}


@pytest.mark.parametrize("client_class", [Client, AsyncClient])
@pytest.mark.parametrize(("url", "status"), _OUTCOMES)
def test_a_request_logs_one_line(caplog, client_class, url, status) -> None:
    response = _get(client_class, f"{url}?token=secret")

    assert response.status_code == status
    [record] = _records(caplog)
    assert record.levelno == logging.INFO
    assert record.getMessage() == "request.complete"
    fields = vars(record)
    assert fields["http.request.method"] == "GET"
    assert fields["url.path"] == url
    assert fields["http.response.status_code"] == status
    assert isinstance(fields["duration_ms"], float)
    assert "disconnected" not in fields
    assert not record.exc_info
    assert "secret" not in str(fields)


@pytest.mark.parametrize("client_class", [Client, AsyncClient])
def test_django_still_logs_the_traceback(caplog, client_class) -> None:
    _get(client_class, "/boom")

    [record] = [r for r in caplog.records if r.name == "django.request"]
    assert record.exc_info


@pytest.mark.parametrize(("url", "status"), _OUTCOMES)
def test_the_fields_match_the_asgi_middleware(caplog, http_logger, url, status) -> None:
    http_logger.setLevel(logging.INFO)

    async def app(scope, receive, send):
        if status == 500:
            raise RuntimeError("boom")
        await send({"type": "http.response.start", "status": status, "headers": []})
        await send({"type": "http.response.body", "body": b""})

    async def receive():
        await asyncio.Event().wait()

    async def send(message):
        pass

    async def serve():
        scope = {"type": "http", "method": "GET", "path": url, "headers": []}
        await AsgiRequestLogMiddleware(app)(scope, receive, send)

    if status == 500:
        with pytest.raises(RuntimeError):
            asyncio.run(serve())
    else:
        asyncio.run(serve())
    _get(Client, url)

    asgi, django = _records(caplog)
    assert _field_names(django) == _field_names(asgi)


@pytest.mark.django_db
def test_a_streamed_response_logs_when_it_is_closed(caplog) -> None:
    for url, expected in [("/sync-stream", b"onetwo"), ("/file", _FILE_BYTES)]:
        caplog.clear()
        response = Client().get(url)
        assert not _records(caplog)

        assert b"".join(response.streaming_content) == expected
        assert len(_records(caplog)) == 1

        response.close()
        assert len(_records(caplog)) == 1


@pytest.mark.django_db
def test_an_async_streamed_response_logs_when_it_is_closed(caplog) -> None:
    async def read() -> None:
        response = await AsyncClient().get("/async-stream")
        assert not _records(caplog)

        assert b"".join([c async for c in response.streaming_content]) == b"onetwo"
        assert len(_records(caplog)) == 1

        await sync_to_async(response.close)()
        assert len(_records(caplog)) == 1

    asyncio.run(read())


@pytest.mark.django_db
def test_the_record_keeps_the_requests_context(caplog, http_logger) -> None:
    seen: list[str | None] = []

    def capture(record: logging.LogRecord) -> bool:
        seen.append(_VAR.get(None))
        return True

    def get_response(request):
        _VAR.set("request")
        return StreamingHttpResponse(_sync_chunks())

    middleware = RequestLogMiddleware(get_response)
    response = contextvars.copy_context().run(middleware, RequestFactory().get("/"))

    http_logger.addFilter(capture)
    try:
        response.close()
    finally:
        http_logger.removeFilter(capture)

    assert seen == ["request"]


def test_a_disconnect_is_logged(caplog) -> None:
    async def get_response(request):
        raise asyncio.CancelledError

    middleware = RequestLogMiddleware(get_response)

    async def serve() -> None:
        with pytest.raises(asyncio.CancelledError):
            await middleware(RequestFactory().get("/ok"))

    asyncio.run(serve())

    [record] = _records(caplog)
    assert vars(record)["disconnected"] is True
    assert "http.response.status_code" not in vars(record)


@pytest.mark.parametrize("is_async", [False, True])
def test_an_exception_that_reaches_the_middleware_logs_500(caplog, is_async) -> None:
    error = RuntimeError("boom")

    def get_response(request):
        raise error

    async def get_response_async(request):
        raise error

    request = RequestFactory().get("/ok")

    async def serve() -> None:
        await RequestLogMiddleware(get_response_async)(request)

    with pytest.raises(RuntimeError) as raised:
        if is_async:
            asyncio.run(serve())
        else:
            RequestLogMiddleware(get_response)(request)

    assert raised.value is error
    [record] = _records(caplog)
    assert vars(record)["http.response.status_code"] == 500
    assert not record.exc_info


class _QuietMiddleware(RequestLogMiddleware):
    quiet_paths = ("/quiet",)


@pytest.mark.parametrize(
    ("middleware_class", "url"),
    [
        (RequestLogMiddleware, LIVENESS_PATH),
        (RequestLogMiddleware, READINESS_PATH),
        (RequestLogMiddleware, LEGACY_LIVENESS_PATH),
        (_QuietMiddleware, "/quiet"),
    ],
)
def test_a_quiet_path_logs_at_debug(caplog, middleware_class, url) -> None:
    middleware_class(_ok)(RequestFactory().get(url))

    [record] = _records(caplog)
    assert record.levelno == logging.DEBUG


@pytest.mark.django_db
def test_a_disabled_logger_leaves_the_response_alone(caplog, http_logger) -> None:
    http_logger.setLevel(logging.WARNING)

    response = RequestLogMiddleware(_sync_stream)(RequestFactory().get("/"))

    assert "close" not in vars(response)
    response.close()
    assert not _records(caplog)


def test_constructing_the_middleware_marks_it_installed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(server, "_installed", False)

    RequestLogMiddleware(_ok)

    assert server._installed
