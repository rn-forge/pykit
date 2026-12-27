"""Single-owner thread actor.

Provides:
    ThreadActor: Owns one resource on a dedicated thread.  The resource is
        created, used and closed on that thread, and callers reach it through
        queued calls that return a :class:`~concurrent.futures.Future` or an
        awaitable.

Typical usage::

    from rn_forge.commons.runtime.actor import ThreadActor

    actor = ThreadActor(
        lambda: sqlite3.connect("app.db"),
        on_close=lambda conn: conn.close(),
    )
    try:
        row = await actor.run(lambda conn: conn.execute("SELECT 1").fetchone())
    finally:
        actor.close()
"""

from __future__ import annotations

import asyncio
import contextvars
import functools
import logging
import queue
import threading
import time
from collections.abc import Callable
from concurrent.futures import Future
from typing import Any

from rn_forge.commons.exceptions import AppException
from rn_forge.commons.lang.reflection import ReflectUtils
from rn_forge.commons.logging import AppLogger
from rn_forge.commons.logging.options import log_options

__all__ = ["ThreadActor"]

_LOGGER = AppLogger.get_logger("rn_forge.actor")


def _function_name(fn: Callable[..., Any]) -> str:
    try:
        target: Any = fn.func if isinstance(fn, functools.partial) else fn
        # A bound method reports its own class, "builtins.method".
        target = getattr(target, "__func__", target)
        return ReflectUtils.get_fully_qualified_name(target)
    except Exception:  # noqa: BLE001  # a name must never stop the owner thread
        return "<unknown>"


class ThreadActor[R]:
    """Runs every call against one resource on a single dedicated thread.

    The thread is a daemon, named after *name*.  Calls run one at a time in
    the order they were queued.

    The ``rn_forge.actor`` logger gets one record for each call that runs:
    ``actor.call`` at ``DEBUG``, or ``actor.slow`` at ``WARNING`` when the wait
    or the run took longer than
    :attr:`~rn_forge.commons.logging.options.LogOptions.slow_ms`.  Its fields
    are ``actor``, ``function``, ``wait_ms``, ``run_ms`` and, if the call
    raised, ``error``.  A cancelled call is not logged.  The same logger gets
    ``actor.close_timeout`` and ``actor.close_failed``.

    Example::

        actor = ThreadActor(Connection, name="db", on_close=Connection.close)
        future = actor.submit(lambda conn: conn.query("..."))
        actor.close()
    """

    def __init__(
        self,
        factory: Callable[[], R],
        *,
        name: str = "actor",
        startup_timeout: float = 30.0,
        close_timeout: float = 10.0,
        on_close: Callable[[R], None] | None = None,
    ) -> None:
        """Start the owner thread and wait for *factory* to return.

        Args:
            factory: Builds the resource.  Runs on the owner thread.
            name: Name of the owner thread.
            startup_timeout: Seconds to wait for *factory* to return.
            close_timeout: Seconds :meth:`close` waits for the owner thread
                to finish.
            on_close: Called with the resource on the owner thread after the
                last queued call.  If it raises, the error is logged.  It is
                not called when *factory* raises.  If *factory* returns after
                *startup_timeout*, the resource is passed to it at once.

        Raises:
            AppException: If *factory* raises, with the original exception as
                ``__cause__``, or if it does not return within
                *startup_timeout*.
        """
        self._factory = factory
        self._name = name
        self._close_timeout = close_timeout
        self._on_close = on_close
        self._queue: queue.SimpleQueue[
            tuple[Callable[[R], Any], Future[Any], float, contextvars.Context] | None
        ] = queue.SimpleQueue()
        self._lock = threading.Lock()
        self._closed = False
        self._abandoned = False
        self._started = False
        self._startup_error: BaseException | None = None
        self._ready = threading.Event()
        self._thread = threading.Thread(target=self._main, name=name, daemon=True)
        self._thread.start()

        self._ready.wait(startup_timeout)
        with self._lock:
            # Decided under the lock the owner thread also takes, so a factory
            # finishing at the deadline is either served or closed.
            if not self._started and self._startup_error is None:
                self._abandoned = True
                self._closed = True
                raise AppException(
                    "ThreadActor {}: factory did not return within {} seconds",
                    name,
                    startup_timeout,
                )
        if self._startup_error is not None:
            raise AppException(
                "ThreadActor {}: factory failed", name
            ) from self._startup_error

    def submit[T](self, fn: Callable[[R], T]) -> Future[T]:
        """Queue ``fn(resource)`` to run on the owner thread.

        A cancelled future is skipped.  An exception, including
        ``BaseException``, raised by *fn* is set on the returned future.
        *fn* runs, and the call is logged, in a copy of the caller's
        :mod:`contextvars` context; what it sets reaches neither the caller nor
        another call.

        Args:
            fn: Called with the resource.

        Returns:
            A future holding the result of *fn*.

        Raises:
            AppException: If the actor has been closed.
        """
        future: Future[T] = Future()
        with self._lock:
            if self._closed:
                raise AppException("ThreadActor {} is closed", self._name)
            context = contextvars.copy_context()
            self._queue.put((fn, future, time.perf_counter(), context))
        return future

    async def run[T](self, fn: Callable[[R], T]) -> T:
        """Queue ``fn(resource)`` and await its result without blocking the loop.

        *fn* runs in a copy of the caller's context, as in :meth:`submit`.

        Args:
            fn: Called with the resource.

        Returns:
            The result of *fn*.

        Raises:
            AppException: If the actor has been closed.
        """
        return await asyncio.wrap_future(self.submit(fn))

    def close(self) -> None:
        """Run the queued calls, then close the resource and stop the thread.

        Waits for the owner thread for at most *close_timeout* seconds; on
        timeout a warning is logged and the thread keeps draining in the
        background.  Called from the owner thread, it does not wait.  Calling
        it again is a no-op.
        """
        with self._lock:
            if not self._closed:
                self._closed = True
                self._queue.put(None)
        if threading.current_thread() is self._thread:
            return
        self._thread.join(self._close_timeout)
        if self._thread.is_alive():
            _LOGGER.warning(
                "actor.close_timeout",
                extra={"actor": self._name, "close_timeout_s": self._close_timeout},
            )

    def _main(self) -> None:
        try:
            resource = self._factory()
        except BaseException as exc:  # noqa: BLE001  # raised from the constructor
            with self._lock:
                self._startup_error = exc
            self._ready.set()
            return
        with self._lock:
            abandoned = self._abandoned
            self._started = not abandoned
        self._ready.set()
        if abandoned:
            self._release(resource)
            return
        try:
            self._serve(resource)
        finally:
            self._release(resource)

    def _serve(self, resource: R) -> None:
        while (job := self._queue.get()) is not None:
            fn, future, submitted, context = job
            if not future.set_running_or_notify_cancel():
                continue
            started = time.perf_counter()
            try:
                result = context.run(fn, resource)
            except BaseException as exc:  # noqa: BLE001  # delivered to the future
                context.run(self._log_call, fn, submitted, started, exc)
                future.set_exception(exc)
            else:
                context.run(self._log_call, fn, submitted, started, None)
                future.set_result(result)

    def _log_call(
        self,
        fn: Callable[[R], Any],
        submitted: float,
        started: float,
        error: BaseException | None,
    ) -> None:
        wait_ms = (started - submitted) * 1000
        run_ms = (time.perf_counter() - started) * 1000
        slow_ms = log_options().slow_ms
        slow = slow_ms > 0 and max(wait_ms, run_ms) > slow_ms
        level = logging.WARNING if slow else logging.DEBUG
        if not _LOGGER.isEnabledFor(level):
            return
        fields: dict[str, object] = {
            "actor": self._name,
            "function": _function_name(fn),
            "wait_ms": round(wait_ms, 3),
            "run_ms": round(run_ms, 3),
        }
        if error is not None:
            fields["error"] = type(error).__name__
        _LOGGER.log(level, "actor.slow" if slow else "actor.call", extra=fields)

    def _release(self, resource: R) -> None:
        if self._on_close is None:
            return
        try:
            self._on_close(resource)
        except Exception:
            _LOGGER.exception("actor.close_failed", extra={"actor": self._name})
