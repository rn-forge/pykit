"""Tests for rn_forge.web.asgi.

The stub ASGI app below is hand-written on purpose: adding Starlette as a test
dependency would leave the boundary this whole module exists to protect
untested.
"""

import asyncio
import json
import logging
from collections.abc import Iterator
from contextvars import ContextVar

import pytest
from assertpy import assert_that
from rn_forge.commons.logging import LogOptions, options, server
from rn_forge.web import RequestLogMiddleware
from rn_forge.web.asgi import BodySizeLimitMiddleware, Message, Receive, Scope, Send

pytestmark = [pytest.mark.unit, pytest.mark.asyncio]


class ReadingApp:
    """Drains the request body, then answers 200."""

    def __init__(self) -> None:
        self.calls = 0

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        self.calls += 1
        while (await receive()).get("more_body"):
            pass
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b""})


def http_scope(headers: list[tuple[bytes, bytes]] | None = None) -> Scope:
    return {"type": "http", "method": "POST", "path": "/x", "headers": headers or []}


def chunked(*chunks: bytes) -> Receive:
    remaining = list(chunks)

    async def receive() -> Message:
        body = remaining.pop(0)
        return {"type": "http.request", "body": body, "more_body": bool(remaining)}

    return receive


async def call(app, scope: Scope, receive: Receive) -> list[Message]:
    sent: list[Message] = []

    async def send(message: Message) -> None:
        sent.append(message)

    await app(scope, receive, send)
    return sent


def status_of(sent: list[Message]) -> int:
    return next(m for m in sent if m["type"] == "http.response.start")["status"]


async def test_a_non_http_scope_passes_through_untouched():
    stub = ReadingApp()
    await call(
        BodySizeLimitMiddleware(stub, max_bytes=1),
        {"type": "lifespan"},
        chunked(b"toolong"),
    )
    assert_that(stub.calls).is_equal_to(1)


async def test_a_body_within_the_limit_reaches_the_application():
    stub = ReadingApp()
    sent = await call(
        BodySizeLimitMiddleware(stub, max_bytes=10), http_scope(), chunked(b"12345")
    )
    assert_that(status_of(sent)).is_equal_to(200)


async def test_a_declared_content_length_over_the_limit_never_reaches_the_application():
    stub = ReadingApp()
    scope = http_scope([(b"Content-Length", b"11")])
    sent = await call(BodySizeLimitMiddleware(stub, max_bytes=10), scope, chunked(b""))
    assert_that(status_of(sent)).is_equal_to(413)
    assert_that(stub.calls).is_zero()


async def test_a_streamed_body_over_the_limit_is_cut_off_with_a_problem_body():
    stub = ReadingApp()
    sent = await call(
        BodySizeLimitMiddleware(stub, max_bytes=10),
        http_scope(),
        chunked(b"123456", b"789012"),
    )
    assert_that(status_of(sent)).is_equal_to(413)
    body = json.loads(
        next(m for m in sent if m["type"] == "http.response.body")["body"]
    )
    assert_that(body["status"]).is_equal_to(413)


# -- RequestLogMiddleware ---------------------------------------------------

HTTP_LOGGER = "rn_forge.http"
REQUEST_BODY: Message = {"type": "http.request", "body": b"", "more_body": False}
DISCONNECT: Message = {"type": "http.disconnect"}


@pytest.fixture(autouse=True)
def http_logger() -> Iterator[logging.Logger]:
    logger = logging.getLogger(HTTP_LOGGER)
    level = logger.level
    logger.setLevel(logging.INFO)
    yield logger
    logger.setLevel(level)


def set_hung_seconds(monkeypatch: pytest.MonkeyPatch, seconds: float) -> None:
    monkeypatch.setattr(options, "_current", LogOptions(hung_seconds=seconds))


def records(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    return [r for r in caplog.records if r.name == HTTP_LOGGER]


def completed(caplog: pytest.LogCaptureFixture) -> logging.LogRecord:
    found = [r for r in records(caplog) if r.getMessage() == "request.complete"]
    assert_that(found).is_length(1)
    return found[0]


def client(*messages: Message) -> Receive:
    """Return *messages* in order, then wait as a connected client does."""
    remaining = list(messages)

    async def receive() -> Message:
        if not remaining:
            await asyncio.Event().wait()
        return remaining.pop(0)

    return receive


async def start(send: Send, status: int = 200) -> None:
    await send({"type": "http.response.start", "status": status, "headers": []})


async def body(send: Send, chunk: bytes = b"", *, more: bool = False) -> None:
    await send({"type": "http.response.body", "body": chunk, "more_body": more})


async def answering(scope: Scope, receive: Receive, send: Send) -> None:
    await start(send)
    await body(send)


async def test_a_request_logs_one_line(caplog):
    scope = {**http_scope(), "method": "GET", "query_string": b"token=sekret"}
    await call(RequestLogMiddleware(answering), scope, client(REQUEST_BODY))

    assert_that(records(caplog)).is_length(1)
    record = completed(caplog)
    fields = record.__dict__
    assert_that(record.levelno).is_equal_to(logging.INFO)
    assert_that(fields["http.request.method"]).is_equal_to("GET")
    assert_that(fields["url.path"]).is_equal_to("/x")
    assert_that(fields["http.response.status_code"]).is_equal_to(200)
    assert_that(fields["duration_ms"]).is_instance_of(float)
    assert_that(fields).does_not_contain_key("disconnected")
    assert_that(str(fields)).does_not_contain("sekret")


async def test_an_exception_logs_500_and_propagates(caplog):
    error = RuntimeError("boom")

    async def failing(scope: Scope, receive: Receive, send: Send) -> None:
        raise error

    with pytest.raises(RuntimeError) as caught:
        await call(RequestLogMiddleware(failing), http_scope(), client())

    assert_that(caught.value).is_same_as(error)
    assert_that(completed(caplog).__dict__["http.response.status_code"]).is_equal_to(
        500
    )
    assert_that([r for r in records(caplog) if r.exc_info]).is_empty()

    caplog.clear()

    async def failing_late(scope: Scope, receive: Receive, send: Send) -> None:
        await start(send, 201)
        raise error

    with pytest.raises(RuntimeError):
        await call(RequestLogMiddleware(failing_late), http_scope(), client())

    assert_that(completed(caplog).__dict__["http.response.status_code"]).is_equal_to(
        201
    )


async def test_a_stream_logs_after_its_last_chunk(caplog):
    logged: list[int] = []

    async def streaming(scope: Scope, receive: Receive, send: Send) -> None:
        await start(send)
        for chunk in (b"a", b"b"):
            await body(send, chunk, more=True)
            logged.append(len(records(caplog)))
        await body(send)

    await call(RequestLogMiddleware(streaming), http_scope(), client(REQUEST_BODY))

    assert_that(logged).is_equal_to([0, 0])
    completed(caplog)


async def gone_before_the_response(scope: Scope, receive: Receive, send: Send) -> None:
    await receive()
    await start(send)
    await body(send)


async def gone_between_chunks(scope: Scope, receive: Receive, send: Send) -> None:
    await receive()
    await start(send)
    await body(send, b"a", more=True)
    await body(send)


async def gone_and_told(scope: Scope, receive: Receive, send: Send) -> None:
    await receive()
    await start(send)
    await body(send, b"a", more=True)
    await receive()


@pytest.mark.parametrize(
    "app", [gone_before_the_response, gone_between_chunks, gone_and_told]
)
async def test_a_disconnect_is_logged(caplog, app):
    await call(
        RequestLogMiddleware(app), http_scope(), client(REQUEST_BODY, DISCONNECT)
    )
    assert_that(completed(caplog).__dict__["disconnected"]).is_true()


async def test_a_file_sent_by_path_is_not_a_disconnect(caplog):
    complete = False

    async def receive() -> Message:
        if not complete:
            await asyncio.Event().wait()
        return DISCONNECT

    async def send(message: Message) -> None:
        nonlocal complete
        complete = message["type"] == "http.response.pathsend"

    async def sends_a_path(scope: Scope, receive: Receive, send: Send) -> None:
        await start(send)
        await send({"type": "http.response.pathsend", "path": "/f"})

    await RequestLogMiddleware(sends_a_path)(http_scope(), receive, send)

    assert_that(completed(caplog).__dict__).does_not_contain_key("disconnected")


async def test_a_message_found_while_looking_reaches_the_application(caplog):
    read: list[bytes] = []

    async def answers_first(scope: Scope, receive: Receive, send: Send) -> None:
        await start(send)
        await body(send)
        more = True
        while more:
            message = await receive()
            read.append(message["body"])
            more = message["more_body"]

    await call(RequestLogMiddleware(answers_first), http_scope(), chunked(b"ab", b"cd"))

    assert_that(read).is_equal_to([b"ab", b"cd"])
    assert_that(completed(caplog).__dict__).does_not_contain_key("disconnected")


async def test_a_receive_that_waits_is_cancelled_cleanly(caplog):
    before = asyncio.all_tasks()

    await call(RequestLogMiddleware(answering), http_scope(), client())

    assert_that(completed(caplog).__dict__).does_not_contain_key("disconnected")
    assert_that(asyncio.all_tasks() - before).is_empty()


async def test_a_hung_request_warns_once_while_it_runs(caplog, monkeypatch):
    set_hung_seconds(monkeypatch, 0.02)
    release = asyncio.Event()

    async def hanging(scope: Scope, receive: Receive, send: Send) -> None:
        await release.wait()
        await answering(scope, receive, send)

    task = asyncio.create_task(
        call(RequestLogMiddleware(hanging), http_scope(), client())
    )
    await asyncio.sleep(0.1)

    assert_that(records(caplog)).is_length(1)
    warning = records(caplog)[0]
    assert_that(warning.getMessage()).is_equal_to("request.hung")
    assert_that(warning.levelno).is_equal_to(logging.WARNING)
    assert_that(warning.__dict__["http.request.method"]).is_equal_to("POST")
    assert_that(warning.__dict__["url.path"]).is_equal_to("/x")

    release.set()
    await task

    assert_that([r.getMessage() for r in records(caplog)]).is_equal_to(
        ["request.hung", "request.complete"]
    )


async def slow_stream(scope: Scope, receive: Receive, send: Send) -> None:
    await start(send)
    await body(send, b"a", more=True)
    await asyncio.sleep(0.1)
    await body(send)


async def slow_answer(scope: Scope, receive: Receive, send: Send) -> None:
    await asyncio.sleep(0.05)
    await answering(scope, receive, send)


@pytest.mark.parametrize(
    ("app", "hung_seconds"),
    [(answering, 0.02), (slow_stream, 0.02), (slow_answer, 0)],
    ids=["fast", "started-stream", "turned-off"],
)
async def test_no_hung_warning(caplog, monkeypatch, app, hung_seconds):
    set_hung_seconds(monkeypatch, hung_seconds)

    await call(RequestLogMiddleware(app), http_scope(), client())
    await asyncio.sleep(0.05)

    assert_that([r.getMessage() for r in records(caplog)]).is_equal_to(
        ["request.complete"]
    )


async def test_a_quiet_path_logs_at_debug(caplog, http_logger):
    http_logger.setLevel(logging.DEBUG)
    app = RequestLogMiddleware(answering, quiet_paths=("/x",))

    await call(app, http_scope(), client())

    assert_that(completed(caplog).levelno).is_equal_to(logging.DEBUG)


@pytest.mark.parametrize("scope_type", ["lifespan", "websocket"])
async def test_other_scopes_log_nothing(caplog, scope_type):
    stub = ReadingApp()

    await call(RequestLogMiddleware(stub), {"type": scope_type}, chunked(b""))

    assert_that(stub.calls).is_equal_to(1)
    assert_that(records(caplog)).is_empty()


async def test_a_disabled_logger_passes_straight_through(caplog, http_logger):
    http_logger.setLevel(logging.ERROR)
    seen: list[object] = []

    async def spy(scope: Scope, receive: Receive, send: Send) -> None:
        seen.extend((receive, send))

    receive = client()

    async def send(message: Message) -> None:
        pass

    await RequestLogMiddleware(spy)(http_scope(), receive, send)

    assert_that(seen[0]).is_same_as(receive)
    assert_that(seen[1]).is_same_as(send)
    assert_that(records(caplog)).is_empty()


async def test_the_hung_record_is_logged_in_the_requests_context(
    monkeypatch, http_logger
):
    set_hung_seconds(monkeypatch, 0.01)
    request_id: ContextVar[str] = ContextVar("request_id", default="unset")
    seen: dict[str, str] = {}

    class Probe(logging.Filter):
        def filter(self, record: logging.LogRecord) -> bool:
            seen[record.getMessage()] = request_id.get()
            return True

    async def hanging(scope: Scope, receive: Receive, send: Send) -> None:
        await asyncio.sleep(0.05)
        await answering(scope, receive, send)

    probe = Probe()
    http_logger.addFilter(probe)
    request_id.set("r-1")
    try:
        await call(RequestLogMiddleware(hanging), http_scope(), client())
    finally:
        http_logger.removeFilter(probe)

    assert_that(seen["request.hung"]).is_equal_to("r-1")


# -- headers, query and bodies ----------------------------------------------

JSON_TYPE = (b"content-type", b"application/json")


@pytest.fixture
def debug(http_logger) -> None:
    http_logger.setLevel(logging.DEBUG)


def set_http_bodies(monkeypatch: pytest.MonkeyPatch, enabled: bool) -> None:
    monkeypatch.setattr(options, "_current", LogOptions(http_bodies=enabled))


def echoing(
    headers: list[tuple[bytes, bytes]], payload: bytes = b""
) -> RequestLogMiddleware:
    """Read the request, then answer with *headers* and *payload*."""

    async def app(scope: Scope, receive: Receive, send: Send) -> None:
        while (await receive()).get("more_body"):
            pass
        await send({"type": "http.response.start", "status": 200, "headers": headers})
        await body(send, payload)

    return RequestLogMiddleware(app)


def logged_text(caplog: pytest.LogCaptureFixture) -> str:
    return str([r.__dict__ for r in records(caplog)])


async def test_started_has_the_query_and_headers(caplog, http_logger):
    seen: list[str] = []

    async def app(scope: Scope, receive: Receive, send: Send) -> None:
        seen.extend(r.getMessage() for r in records(caplog))
        await answering(scope, receive, send)

    scope = {
        **http_scope([(b"Accept", b"text/html"), (b"accept", b"text/plain")]),
        "query_string": b"a=1&b=&c=x+y",
    }
    http_logger.setLevel(logging.DEBUG)

    await call(RequestLogMiddleware(app, quiet_paths=("/x",)), scope, client())

    assert_that(seen).is_equal_to(["request.started"])
    record = records(caplog)[0]
    fields = record.__dict__
    assert_that(record.levelno).is_equal_to(logging.DEBUG)
    assert_that(fields["http.request.method"]).is_equal_to("POST")
    assert_that(fields["url.path"]).is_equal_to("/x")
    assert_that(fields["url.query"]).is_equal_to("a=1&b=&c=x y")
    assert_that(fields["http.request.headers"]).is_equal_to(
        {"accept": "text/html, text/plain"}
    )
    assert_that(completed(caplog).__dict__["http.response.headers"]).is_equal_to({})

    caplog.clear()
    await call(RequestLogMiddleware(app), http_scope(), client())
    assert_that(records(caplog)[0].__dict__).does_not_contain_key("url.query")

    caplog.clear()
    http_logger.setLevel(logging.INFO)
    await call(RequestLogMiddleware(app), scope, client())
    assert_that([r.getMessage() for r in records(caplog)]).is_equal_to(
        ["request.complete"]
    )
    assert_that(logged_text(caplog)).does_not_contain("headers")


@pytest.mark.parametrize(
    ("request_headers", "response_headers", "query", "name"),
    [
        ([(b"Authorization", b"Bearer sekret")], [], b"", "authorization"),
        ([(b"cookie", b"id=sekret")], [], b"", "cookie"),
        ([], [(b"set-cookie", b"id=sekret")], b"", "set-cookie"),
        ([(b"x-api-key", b"sekret")], [], b"", "x-api-key"),
        ([], [], b"a=1&token=sekret", "token"),
        ([], [], b"Code=sekret", "Code"),
        ([], [], b"sig=sekret&X-Amz-Signature=sekret", "X-Amz-Signature"),
        ([(b"referer", b"https://h/cb?a=1&token=sekret")], [], b"", "referer"),
        ([], [(b"location", b"/next?code=sekret#top")], b"", "location"),
        ([], [(b"content-location", b"/n?signature=sekret")], b"", "signature"),
        ([], [(b"location", b"/cb#access_token=sekret&a=1")], b"", "access_token"),
        ([], [(b"location", b"/app#/cb?token=sekret")], b"", "token"),
    ],
)
async def test_secrets_in_headers_and_query_are_redacted(
    caplog, debug, request_headers, response_headers, query, name
):
    scope = {**http_scope(request_headers), "query_string": query}

    await call(echoing(response_headers), scope, client(REQUEST_BODY))

    assert_that(logged_text(caplog)).contains(name, "[redacted]").does_not_contain(
        "sekret"
    )


@pytest.mark.parametrize("enabled", [True, False], ids=["option", "no-option"])
@pytest.mark.parametrize("level", [logging.DEBUG, logging.INFO], ids=["debug", "info"])
async def test_bodies_need_the_option_and_debug(
    caplog, monkeypatch, http_logger, enabled, level
):
    set_http_bodies(monkeypatch, enabled)
    http_logger.setLevel(level)
    message = {"type": "http.request", "body": b"ask", "more_body": False}

    await call(
        echoing([(b"content-type", b"text/plain")], b"reply"),
        http_scope([(b"content-type", b"text/plain")]),
        client(message),
    )

    fields = completed(caplog).__dict__
    debugging = level == logging.DEBUG
    assert_that("http.response.headers" in fields).is_equal_to(debugging)
    expected = {"http.request.body": "ask", "http.response.body": "reply"}
    for key, content in expected.items():
        assert_that(fields.get(key)).is_equal_to(
            content if enabled and debugging else None
        )
        assert_that(f"{key}.size" in fields).is_equal_to(enabled and debugging)


@pytest.mark.parametrize(
    "content_type", [b"application/json; charset=utf-8", b"application/problem+json"]
)
async def test_a_json_body_is_redacted_by_key(caplog, monkeypatch, debug, content_type):
    set_http_bodies(monkeypatch, True)
    payload = b'{"user": {"name": "ann", "password": "sekret"}}'
    headers = [(b"content-type", content_type)]
    message = {"type": "http.request", "body": payload, "more_body": False}

    await call(echoing(headers, payload), http_scope(headers), client(message))

    fields = completed(caplog).__dict__
    for prefix in ("http.request.body", "http.response.body"):
        assert_that(json.loads(fields[prefix])).is_equal_to(
            {"user": {"name": "ann", "password": "[redacted]"}}
        )
        assert_that(fields[f"{prefix}.size"]).is_equal_to(len(payload))
        assert_that(fields[f"{prefix}.type"]).is_equal_to(
            content_type.decode().split(";")[0]
        )
        assert_that(fields).does_not_contain_key(f"{prefix}.truncated")
    assert_that(logged_text(caplog)).does_not_contain("sekret")


@pytest.mark.parametrize(
    ("headers", "payload", "media_type"),
    [
        ([JSON_TYPE], b'{"a": "' + b"x" * 4096 + b'"}', "application/json"),
        ([JSON_TYPE], b'{"password": "sekret"', "application/json"),
        (
            [(b"content-type", b"application/x-www-form-urlencoded")],
            b"password=sekret",
            "application/x-www-form-urlencoded",
        ),
        ([(b"content-type", b"image/png")], b"\x89PNG", "image/png"),
        (
            [JSON_TYPE, (b"content-encoding", b"gzip")],
            b'{"a": 1}',
            "application/json",
        ),
        ([], b"password=sekret", None),
    ],
    ids=["long-json", "bad-json", "form", "png", "gzip", "no-type"],
)
async def test_a_body_without_content(
    caplog, monkeypatch, debug, headers, payload, media_type
):
    set_http_bodies(monkeypatch, True)
    message = {"type": "http.request", "body": payload, "more_body": False}

    await call(echoing(headers, payload), http_scope(headers), client(message))

    fields = completed(caplog).__dict__
    for prefix in ("http.request.body", "http.response.body"):
        assert_that(fields[f"{prefix}.size"]).is_equal_to(len(payload))
        assert_that(fields.get(f"{prefix}.type")).is_equal_to(media_type)
        assert_that(f"{prefix}.type" in fields).is_equal_to(media_type is not None)
        assert_that(fields).does_not_contain_key(prefix, f"{prefix}.truncated")
    assert_that(logged_text(caplog)).does_not_contain("sekret")


async def test_a_long_text_body_is_cut(caplog, monkeypatch, debug):
    set_http_bodies(monkeypatch, True)
    # The limit falls inside the password.
    payload = b"wordwords " * 408 + b"http://ann:hunter2secret@host/p tail"
    headers = [(b"content-type", b"text/plain")]

    await call(echoing(headers, payload), http_scope(), client(REQUEST_BODY))

    fields = completed(caplog).__dict__
    content = fields["http.response.body"]
    assert_that(fields["http.response.body.truncated"]).is_true()
    assert_that(fields["http.response.body.size"]).is_equal_to(len(payload))
    assert_that(len(content.encode())).is_less_than_or_equal_to(4096)
    assert_that(content).starts_with("wordwords").does_not_contain("hunt")

    caplog.clear()
    await call(echoing(headers, b"x" * 5000), http_scope(), client(REQUEST_BODY))
    fields = completed(caplog).__dict__
    assert_that(fields).does_not_contain_key(
        "http.response.body", "http.response.body.truncated"
    )


@pytest.mark.parametrize("enabled", [True, False], ids=["option", "no-option"])
async def test_the_response_is_not_changed_or_held(caplog, monkeypatch, debug, enabled):
    set_http_bodies(monkeypatch, enabled)
    messages: list[Message] = [
        {"type": "http.response.start", "status": 200, "headers": [JSON_TYPE]},
        {"type": "http.response.body", "body": b"a" * 5000, "more_body": True},
        {"type": "http.response.body", "body": b"b", "more_body": True},
        {"type": "http.response.body", "body": b"", "more_body": False},
    ]
    sent: list[Message] = []
    arrived: list[int] = []

    async def app(scope: Scope, receive: Receive, send: Send) -> None:
        for message in messages:
            await send(message)
            arrived.append(len(sent))

    async def send(message: Message) -> None:
        sent.append(message)

    await RequestLogMiddleware(app)(http_scope(), client(), send)

    assert_that(arrived).is_equal_to([1, 2, 3, 4])
    for got, given in zip(sent, messages, strict=True):
        assert_that(got).is_same_as(given)
    fields = completed(caplog).__dict__
    assert_that(fields).contains_key("http.response.headers")
    assert_that(fields.get("http.response.body.size")).is_equal_to(
        5001 if enabled else None
    )


@pytest.mark.parametrize("answers_first", [False, True])
async def test_the_request_body_reaches_the_application_whole(
    caplog, monkeypatch, debug, answers_first
):
    set_http_bodies(monkeypatch, True)
    read: list[bytes] = []

    async def app(scope: Scope, receive: Receive, send: Send) -> None:
        if answers_first:
            await answering(scope, receive, send)
        more = True
        while more:
            message = await receive()
            read.append(message["body"])
            more = message["more_body"]
        if not answers_first:
            await answering(scope, receive, send)

    scope = http_scope([(b"content-type", b"text/plain")])

    await call(RequestLogMiddleware(app), scope, chunked(b"ab", b"cd", b"ef"))

    assert_that(read).is_equal_to([b"ab", b"cd", b"ef"])
    fields = completed(caplog).__dict__
    assert_that(fields["http.request.body"]).is_equal_to("abcdef")
    assert_that(fields["http.request.body.size"]).is_equal_to(6)


async def test_an_empty_body_adds_no_field(caplog, monkeypatch, debug):
    set_http_bodies(monkeypatch, True)

    await call(echoing([JSON_TYPE]), http_scope([JSON_TYPE]), client(REQUEST_BODY))

    fields = completed(caplog).__dict__
    assert_that(fields).contains_key("http.response.headers")
    assert_that([k for k in fields if ".body" in k]).is_empty()


async def test_constructing_the_middleware_marks_it_installed(
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(server, "_installed", False)
    RequestLogMiddleware(ReadingApp())
    assert_that(server._installed).is_true()
