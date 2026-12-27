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
from rn_forge.commons.logging import LogOptions, options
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
    logger.setLevel(logging.DEBUG)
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


async def test_a_quiet_path_logs_at_debug(caplog):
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
