"""Async job runner with a concurrency cap, cooperative cancel and bounded shutdown.

Provides:
    CancelToken: Flag a job polls through :meth:`CancelToken.checkpoint`.
    JobCancelled: Raised by :meth:`CancelToken.checkpoint` once cancel is requested.
    JobFn: A job: a coroutine function taking a :class:`CancelToken`.
    JobRunner: Runs jobs, at most ``max_workers`` at once.  It stores nothing;
        the caller owns each job's state.

Typical usage::

    from rn_forge.commons.runtime.jobs import CancelToken, JobRunner

    async def copy_files(token: CancelToken) -> None:
        for name in names:
            token.checkpoint()
            await copy(name)

    runner = JobRunner(max_workers=2)
    runner.start("copy-1", copy_files)
    runner.cancel("copy-1")
    await runner.close()
"""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import Awaitable, Callable

from rn_forge.commons.logging import AppLogger
from rn_forge.commons.logging._context import log_fields

__all__ = ["CancelToken", "JobCancelled", "JobFn", "JobRunner"]

_LOGGER = AppLogger.get_logger("rn_forge.jobs")


class JobCancelled(Exception):
    """Raised by :meth:`CancelToken.checkpoint` once cancel has been requested."""


class CancelToken:
    """Cooperative cancel flag for one job."""

    def __init__(self) -> None:
        self._requested = False

    @property
    def requested(self) -> bool:
        """Whether cancel has been requested."""
        return self._requested

    def request(self) -> None:
        """Request cancel.  Calling it again has no further effect."""
        self._requested = True

    def checkpoint(self) -> None:
        """Return if cancel is not requested.

        Raises:
            JobCancelled: Cancel has been requested.
        """
        if self._requested:
            raise JobCancelled


type JobFn = Callable[[CancelToken], Awaitable[None]]


class JobRunner:
    """Runs :data:`JobFn` coroutines, at most ``max_workers`` at once.

    It logs on ``rn_forge.jobs``.

    A job runs in a copy of the context of the :meth:`start` caller.  Records
    logged in it, and the runner's own records about it, have a ``job_id``
    field on the handlers pykit configures.

    Args:
        max_workers: Most jobs running at once; at least 1.
        shutdown_grace: Seconds :meth:`close` waits for jobs to end after
            requesting cancel; not negative.

    Raises:
        ValueError: ``max_workers`` is below 1 or ``shutdown_grace`` is negative.
    """

    def __init__(self, *, max_workers: int = 2, shutdown_grace: float = 10.0) -> None:
        if max_workers < 1:
            raise ValueError(f"max_workers must be at least 1, got {max_workers}")
        if shutdown_grace < 0:
            raise ValueError(
                f"shutdown_grace must not be negative, got {shutdown_grace}"
            )
        self._shutdown_grace = shutdown_grace
        self._slots = asyncio.Semaphore(max_workers)
        self._tasks: dict[str, asyncio.Task[None]] = {}
        self._tokens: dict[str, CancelToken] = {}
        self._running: set[str] = set()
        self._closed = False

    def start(self, job_id: str, fn: JobFn, *, always_call: bool = False) -> None:
        """Schedule ``fn`` as job ``job_id``.  Call it from a running event loop.

        The job calls ``fn`` once it holds a slot, unless cancel was requested
        first.  With ``always_call``, it calls ``fn`` even then, with the token
        already requested.

        Raises:
            ValueError: ``job_id`` is waiting or running.
            RuntimeError: :meth:`close` has begun.
        """
        if self._closed:
            raise RuntimeError("JobRunner is closed")
        if job_id in self._tasks:
            raise ValueError(f"job {job_id!r} is already live")
        token = CancelToken()
        task = asyncio.create_task(self._run(job_id, fn, token, always_call))
        self._tasks[job_id] = task
        self._tokens[job_id] = token
        task.add_done_callback(lambda _t: self._forget(job_id, task))

    def cancel(self, job_id: str) -> bool:
        """Request cancel of a live job; ``False`` for an unknown or finished id."""
        token = self._tokens.get(job_id)
        if token is None:
            return False
        token.request()
        return True

    def running(self) -> frozenset[str]:
        """The ids of jobs holding a slot, not those still waiting for one."""
        return frozenset(self._running)

    async def close(self) -> frozenset[str]:
        """Stop accepting jobs, request cancel of every live job and wait for them.

        Waits up to ``shutdown_grace`` seconds, then cancels the tasks still
        pending.

        Returns:
            The ids of the jobs that did not end within the grace period.
        """
        self._closed = True
        live = dict(self._tasks)
        if not live:
            return frozenset()
        for token in self._tokens.values():
            token.request()
        _, pending = await asyncio.wait(live.values(), timeout=self._shutdown_grace)
        for task in pending:
            task.cancel()
        for task in pending:
            with contextlib.suppress(asyncio.CancelledError):
                await task
        return frozenset(job_id for job_id, task in live.items() if task in pending)

    def _forget(self, job_id: str, task: asyncio.Task[None]) -> None:
        # A restarted id must not lose its new entry to the old task's callback.
        if self._tasks.get(job_id) is task:
            del self._tasks[job_id]
            del self._tokens[job_id]

    async def _run(
        self, job_id: str, fn: JobFn, token: CancelToken, always_call: bool
    ) -> None:
        async with self._slots:
            if token.requested and not always_call:
                return
            self._running.add(job_id)
            with log_fields(job_id=job_id):
                try:
                    await fn(token)
                except JobCancelled:
                    _LOGGER.debug("job %s cancelled", job_id)
                except Exception:
                    _LOGGER.exception("job %s failed", job_id)
                finally:
                    self._running.discard(job_id)
