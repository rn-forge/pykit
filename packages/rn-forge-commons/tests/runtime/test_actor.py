"""Tests for rn_forge.commons.runtime.actor."""

import asyncio
import contextvars
import functools
import logging
import threading
import time
from concurrent.futures import Future

import pytest
from rn_forge.commons.exceptions import AppException
from rn_forge.commons.logging import options
from rn_forge.commons.runtime.actor import ThreadActor


class _Resource:
    def __init__(self) -> None:
        self.thread = threading.current_thread()


def test_calls_run_on_the_factory_thread() -> None:
    actor = ThreadActor(_Resource, name="owner-test")
    try:
        threads = [
            f.result(timeout=5)
            for f in [
                actor.submit(lambda _: threading.current_thread()) for _ in range(5)
            ]
        ]
        resource_thread = actor.submit(lambda r: r.thread).result(timeout=5)
    finally:
        actor.close()
    assert len({t.ident for t in threads}) == 1
    assert threads[0] is resource_thread
    assert threads[0] is not threading.current_thread()
    assert threads[0].name == "owner-test"
    assert threads[0].daemon


def test_per_producer_order_with_concurrent_producers() -> None:
    seen: list[tuple[int, int]] = []
    actor = ThreadActor(list)
    futures: list[Future[None]] = []
    futures_lock = threading.Lock()

    def produce(pid: int) -> None:
        for i in range(50):
            fut = actor.submit(lambda _, p=pid, n=i: seen.append((p, n)))
            with futures_lock:
                futures.append(fut)

    producers = [threading.Thread(target=produce, args=(p,)) for p in range(4)]
    for t in producers:
        t.start()
    for t in producers:
        t.join()
    actor.close()
    for f in futures:
        f.result(timeout=5)
    assert len(seen) == 200
    for pid in range(4):
        assert [n for p, n in seen if p == pid] == list(range(50))


def test_exception_in_fn_only_reaches_its_future() -> None:
    actor = ThreadActor(_Resource)

    def boom(_: _Resource) -> None:
        raise ValueError("boom")

    def stop(_: _Resource) -> None:
        raise KeyboardInterrupt

    try:
        bad = actor.submit(boom)
        base = actor.submit(stop)
        good = actor.submit(lambda _: 42)
        assert good.result(timeout=5) == 42
    finally:
        actor.close()
    with pytest.raises(ValueError, match="boom"):
        bad.result(timeout=5)
    with pytest.raises(KeyboardInterrupt):
        base.result(timeout=5)


def test_factory_failure_raises_with_cause_and_skips_on_close() -> None:
    closed: list[object] = []

    def factory() -> object:
        raise RuntimeError("no resource")

    with pytest.raises(AppException) as info:
        ThreadActor(factory, on_close=closed.append)
    assert isinstance(info.value.__cause__, RuntimeError)
    assert closed == []


def test_slow_factory_times_out_and_resource_reaches_on_close() -> None:
    release = threading.Event()
    closed = threading.Event()
    closed_on: list[threading.Thread] = []
    holder: list[threading.Thread] = []

    def factory() -> object:
        holder.append(threading.current_thread())
        release.wait(timeout=5)
        return object()

    def on_close(_: object) -> None:
        closed_on.append(threading.current_thread())
        closed.set()

    with pytest.raises(AppException):
        ThreadActor(factory, startup_timeout=0.05, on_close=on_close)
    release.set()
    assert closed.wait(timeout=5)
    holder[0].join(timeout=5)
    assert not holder[0].is_alive()
    assert closed_on == holder


@pytest.mark.asyncio
async def test_run_does_not_block_the_event_loop() -> None:
    started = threading.Event()
    gate = threading.Event()
    actor = ThreadActor(_Resource)

    def work(_: _Resource) -> str:
        started.set()
        gate.wait(timeout=5)
        return "done"

    try:
        task = asyncio.create_task(actor.run(work))
        while not started.is_set():
            await asyncio.sleep(0)
        await asyncio.sleep(0)
        assert not task.done()
        gate.set()
        assert await task == "done"
    finally:
        gate.set()
        actor.close()


def test_close_drains_calls_closes_on_owner_thread_and_is_idempotent() -> None:
    closed_on: list[threading.Thread] = []
    gate = threading.Event()
    ran: list[int] = []

    actor = ThreadActor(
        _Resource, on_close=lambda r: closed_on.append(threading.current_thread())
    )
    owner = actor.submit(lambda r: r.thread)
    actor.submit(lambda _: gate.wait(timeout=5))
    queued = [actor.submit(lambda _, n=n: ran.append(n)) for n in range(3)]
    gate.set()
    actor.close()
    actor.close()

    assert ran == [0, 1, 2]
    assert all(f.done() for f in queued)
    assert closed_on == [owner.result(timeout=5)]
    with pytest.raises(AppException):
        actor.submit(lambda _: None)


def test_cancelled_future_is_skipped() -> None:
    gate = threading.Event()
    ran: list[int] = []
    actor = ThreadActor(_Resource)
    try:
        actor.submit(lambda _: gate.wait(timeout=5))
        cancelled = actor.submit(lambda _: ran.append(1))
        kept = actor.submit(lambda _: ran.append(2))
        assert cancelled.cancel()
        gate.set()
        kept.result(timeout=5)
    finally:
        gate.set()
        actor.close()
    assert ran == [2]


def test_close_from_the_owner_thread_does_not_deadlock() -> None:
    closed = threading.Event()
    actor = ThreadActor(_Resource, on_close=lambda _: closed.set())

    actor.submit(lambda _: actor.close()).result(timeout=5)

    assert closed.wait(timeout=5)
    with pytest.raises(AppException):
        actor.submit(lambda _: None)


def test_on_close_failure_does_not_reach_the_caller() -> None:
    def on_close(_: _Resource) -> None:
        raise RuntimeError("close failed")

    actor = ThreadActor(_Resource, on_close=on_close)

    actor.close()


def test_startup_errors_name_the_actor() -> None:
    def factory() -> object:
        raise RuntimeError("no resource")

    with pytest.raises(AppException, match="db"):
        ThreadActor(factory, name="db")


_VAR = contextvars.ContextVar("_VAR", default="unset")


@pytest.mark.asyncio
async def test_a_call_sees_the_callers_context() -> None:
    actor = ThreadActor(object)
    token = _VAR.set("caller")
    try:
        assert actor.submit(lambda _: _VAR.get()).result(timeout=5) == "caller"
        assert await actor.run(lambda _: _VAR.get()) == "caller"
    finally:
        _VAR.reset(token)
        actor.close()


def test_one_calls_context_does_not_reach_the_next() -> None:
    actor = ThreadActor(object)
    try:
        actor.submit(lambda _: _VAR.set("first")).result(timeout=5)
        assert actor.submit(lambda _: _VAR.get()).result(timeout=5) == "unset"
    finally:
        actor.close()


def test_the_call_is_logged_in_the_callers_context() -> None:
    seen: list[str] = []

    class Capture(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            seen.append(_VAR.get())

    logger = logging.getLogger("rn_forge.actor")
    handler = Capture()
    level = logger.level
    logger.addHandler(handler)
    logger.setLevel(logging.DEBUG)
    actor = ThreadActor(object)
    token = _VAR.set("caller")
    try:
        actor.submit(_noop).result(timeout=5)
    finally:
        _VAR.reset(token)
        actor.close()
        logger.removeHandler(handler)
        logger.setLevel(level)

    assert seen == ["caller"]


_ACTOR_LOGGER = "rn_forge.actor"


@pytest.fixture
def actor_log(caplog: pytest.LogCaptureFixture) -> pytest.LogCaptureFixture:
    caplog.set_level(logging.DEBUG, logger=_ACTOR_LOGGER)
    return caplog


def _actor_records(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    return [r for r in caplog.records if r.name == _ACTOR_LOGGER]


def _set_slow_ms(monkeypatch: pytest.MonkeyPatch, slow_ms: int) -> None:
    monkeypatch.setattr(options, "_current", options.LogOptions(slow_ms=slow_ms))


def _noop(_: object) -> None:
    return None


def _noop_with(_: int, __: object) -> None:
    return None


class _CallableNoop:
    def __call__(self, _: object) -> None:
        return None

    def method(self, _: object) -> None:
        return None


def test_a_call_is_logged_at_debug(actor_log: pytest.LogCaptureFixture) -> None:
    actor = ThreadActor(object, name="log-test")
    try:
        actor.submit(_noop).result(timeout=5)
        actor.submit(functools.partial(_noop_with, 1)).result(timeout=5)
        actor.submit(_CallableNoop()).result(timeout=5)
        actor.submit(_CallableNoop().method).result(timeout=5)
    finally:
        actor.close()

    records = _actor_records(actor_log)
    assert [(r.getMessage(), r.levelno) for r in records] == [
        ("actor.call", logging.DEBUG)
    ] * 4
    assert [vars(r)["function"] for r in records] == [
        f"{__name__}._noop",
        f"{__name__}._noop_with",
        f"{__name__}._CallableNoop",
        f"{__name__}._CallableNoop.method",
    ]
    for record in records:
        fields = vars(record)
        assert fields["actor"] == "log-test"
        assert isinstance(fields["wait_ms"], float)
        assert isinstance(fields["run_ms"], float)
        assert "error" not in fields


def test_a_slow_call_warns_with_both_times(
    actor_log: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    _set_slow_ms(monkeypatch, 10)
    actor = ThreadActor(object)
    try:
        actor.submit(lambda _: time.sleep(0.05)).result(timeout=5)
    finally:
        actor.close()

    [record] = _actor_records(actor_log)
    assert record.getMessage() == "actor.slow"
    assert record.levelno == logging.WARNING
    assert vars(record)["run_ms"] > 10
    assert isinstance(vars(record)["wait_ms"], float)


def test_a_call_behind_a_slow_one_shows_its_wait(
    actor_log: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    _set_slow_ms(monkeypatch, 100)
    started = threading.Event()
    gate = threading.Event()

    def block(_: object) -> None:
        started.set()
        gate.wait(timeout=5)

    actor = ThreadActor(object)
    try:
        actor.submit(block)
        assert started.wait(timeout=5)
        second = actor.submit(_noop)
        time.sleep(0.2)
        gate.set()
        second.result(timeout=5)
    finally:
        gate.set()
        actor.close()

    record = _actor_records(actor_log)[1]
    assert record.getMessage() == "actor.slow"
    assert vars(record)["function"] == f"{__name__}._noop"
    assert vars(record)["wait_ms"] > 100
    assert vars(record)["run_ms"] <= 100


def test_no_slow_warning_when_the_check_is_off(
    actor_log: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    _set_slow_ms(monkeypatch, 0)
    actor = ThreadActor(object)
    try:
        actor.submit(lambda _: time.sleep(0.02)).result(timeout=5)
    finally:
        actor.close()

    assert all(r.levelno < logging.WARNING for r in _actor_records(actor_log))


def test_a_call_that_raises_logs_no_error(
    actor_log: pytest.LogCaptureFixture,
) -> None:
    def boom(_: object) -> None:
        raise ValueError("boom")

    actor = ThreadActor(object)
    try:
        future = actor.submit(boom)
        error = future.exception(timeout=5)
    finally:
        actor.close()

    assert isinstance(error, ValueError)
    [record] = _actor_records(actor_log)
    assert record.getMessage() == "actor.call"
    assert record.levelno == logging.DEBUG
    assert vars(record)["error"] == "ValueError"
    assert not record.exc_info


def test_a_cancelled_call_is_not_logged(
    actor_log: pytest.LogCaptureFixture,
) -> None:
    gate = threading.Event()
    actor = ThreadActor(object)
    try:
        actor.submit(lambda _: gate.wait(timeout=5))
        cancelled = actor.submit(_noop)
        assert cancelled.cancel()
        gate.set()
    finally:
        gate.set()
        actor.close()

    assert all(
        vars(r).get("function") != f"{__name__}._noop"
        for r in _actor_records(actor_log)
    )


def test_close_problems_are_logged_on_the_actor_logger(
    actor_log: pytest.LogCaptureFixture,
) -> None:
    gate = threading.Event()
    closed = threading.Event()

    def on_close(_: object) -> None:
        closed.set()
        raise RuntimeError("close failed")

    actor = ThreadActor(object, name="closer", close_timeout=0.01, on_close=on_close)
    actor.submit(lambda _: gate.wait(timeout=5))
    actor.close()
    gate.set()
    assert closed.wait(timeout=5)
    actor._thread.join(timeout=5)  # pyright: ignore[reportPrivateUsage]

    problems = {
        r.getMessage(): r
        for r in _actor_records(actor_log)
        if r.levelno >= logging.WARNING
    }
    timeout = problems["actor.close_timeout"]
    assert timeout.levelno == logging.WARNING
    assert vars(timeout)["actor"] == "closer"
    assert vars(timeout)["close_timeout_s"] == 0.01
    failed = problems["actor.close_failed"]
    assert failed.levelno == logging.ERROR
    assert failed.exc_info
    assert vars(failed)["actor"] == "closer"
