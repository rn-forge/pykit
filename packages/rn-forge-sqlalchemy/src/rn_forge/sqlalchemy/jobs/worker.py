"""The job worker: claims pending rows, runs them and records how they end."""

from __future__ import annotations

import asyncio
import contextlib
import time
import traceback
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Literal, cast

from opentelemetry import trace
from opentelemetry.context import Context
from opentelemetry.trace import NonRecordingSpan, SpanContext, Status, StatusCode
from rn_forge.commons.fs.documents import JsonUtils
from rn_forge.commons.logging import AppLogger
from rn_forge.commons.runtime.jobs import CancelToken, JobCancelled, JobRunner
from rn_forge.sqlalchemy.jobs.models import (
    TERMINAL,
    Job,
    JobLog,
    JobSnapshot,
    JobState,
)
from rn_forge.sqlalchemy.logging import quiet_sql
from sqlalchemy import CursorResult, delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

__all__ = ["Handler", "JobContext", "JobWorker", "WorkerStatus"]

_LOGGER = AppLogger.get_logger("rn_forge.jobs")

_TRACER = trace.get_tracer("rn_forge.jobs")

# A process that only enqueues never claims, so the entries need a limit.
_MAX_PARENTS = 10_000
_PRUNE_CHUNK = 500
_INTERRUPTED = "interrupted by restart"


class JobContext:
    """What a handler receives: the job's identity, payload and resources.

    Each database method opens its own short session and commits.

    Attributes:
        job_id: The job's id.
        payload: The payload given to :meth:`JobWorker.enqueue`.
        resources: The worker's ``resources`` mapping, or an empty one.
    """

    def __init__(
        self,
        *,
        job_id: str,
        payload: dict[str, Any],
        resources: Mapping[str, object],
        sessions: async_sessionmaker[AsyncSession],
        token: CancelToken,
        cancel_poll: float,
    ) -> None:
        self.job_id = job_id
        self.payload = payload
        self.resources = resources
        self._sessions = sessions
        self._token = token
        self._cancel_poll = cancel_poll
        self._last_poll = float("-inf")

    async def progress(self, done: int, total: int, note: str | None = None) -> None:
        """Store ``done / total`` as a whole percentage clamped to 0-100.

        Args:
            done: Units finished.
            total: Units in all; a value of 0 or less stores 0.
            note: Text shown beside the percentage.
        """
        percent = 0 if total <= 0 else max(0, min(100, round(100 * done / total)))
        async with self._sessions() as session:
            await session.execute(
                update(Job)
                .where(Job.id == self.job_id)
                .values(progress=percent, progress_note=note)
            )
            await session.commit()
        _LOGGER.debug(
            "job.progress", extra={"job_id": self.job_id, "progress": percent}
        )

    async def log(self, level: str, message: str) -> None:
        """Append a line to the job's log."""
        async with self._sessions() as session:
            session.add(JobLog(job_id=self.job_id, level=level, message=message))
            await session.commit()

    async def cancelled(self) -> bool:
        """Whether cancel was requested, here or by another process.

        The database is read at most once per ``cancel_poll`` seconds.
        """
        if self._token.requested:
            return True
        now = time.monotonic()
        if now - self._last_poll >= self._cancel_poll:
            self._last_poll = now
            async with self._sessions() as session:
                with quiet_sql():
                    flag = await session.scalar(
                        select(Job.cancel_requested).where(Job.id == self.job_id)
                    )
            if flag:
                self._token.request()
        return self._token.requested

    async def checkpoint(self) -> None:
        """Return unless cancel was requested.

        Raises:
            JobCancelled: Cancel was requested.
        """
        if await self.cancelled():
            raise JobCancelled


type Handler = Callable[[JobContext], Awaitable[dict[str, Any] | None]]


@dataclass(frozen=True)
class WorkerStatus:
    """The worker's state and how many jobs it holds back."""

    state: Literal["held", "paused", "running"]
    held: int


def _now() -> datetime:
    return datetime.now(UTC)


def _job_fields(job_id: str, job_type: str) -> dict[str, Any]:
    return {"job_id": job_id, "job_type": job_type}


def _ended_fields(job_id: str, job_type: str, started: float | None) -> dict[str, Any]:
    fields = _job_fields(job_id, job_type)
    if started is not None:
        fields["duration_ms"] = round((time.monotonic() - started) * 1000, 3)
    return fields


class JobWorker:
    """Runs jobs stored in the application's database.

    Call :meth:`start` and :meth:`close` from the application's lifespan.

    Each job's lifecycle and the worker's failures are logged on
    ``rn_forge.jobs``, without payloads, results or progress notes.

    Each job runs in a span named ``job <type>``, with ``job_id`` and
    ``job_type`` attributes and an error status if the job fails.  The span
    continues the trace that was current at :meth:`enqueue` when this worker
    enqueued the job and still remembers it; otherwise it has no parent.  The
    last 10,000 are remembered, in memory.

    Args:
        sessions: Opens a session per database call.
        handlers: Handler per job type.
        resources: Mapping handlers reach through ``ctx.resources``.
        on_terminal: Called with the snapshot of each job that ends while this
            worker runs; an exception it raises is logged and swallowed.
        leftover_pending: What :meth:`start` does with jobs left ``pending`` by a
            previous process: ``"hold"`` keeps them until :meth:`release_held`,
            ``"run"`` runs them, ``"fail"`` fails them.
        max_workers: Most jobs running at once; at least 1.
        history_limit: Terminal jobs kept, newest first.
        idle_poll: Seconds between looks for pending jobs when not woken.
        cancel_poll: Seconds between a running job's reads of its cancel flag.
        shutdown_grace: Seconds :meth:`close` waits for running jobs to end.

    Raises:
        ValueError: ``leftover_pending``, ``max_workers`` or ``shutdown_grace`` is
            invalid.
    """

    def __init__(
        self,
        sessions: async_sessionmaker[AsyncSession],
        handlers: Mapping[str, Handler],
        *,
        resources: Mapping[str, object] | None = None,
        on_terminal: Callable[[JobSnapshot], None] | None = None,
        leftover_pending: Literal["hold", "run", "fail"] = "hold",
        max_workers: int = 2,
        history_limit: int = 500,
        idle_poll: float = 2.0,
        cancel_poll: float = 0.5,
        shutdown_grace: float = 10.0,
    ) -> None:
        if leftover_pending not in ("hold", "run", "fail"):
            raise ValueError(
                f"leftover_pending must be 'hold', 'run' or 'fail', "
                f"got {leftover_pending!r}"
            )
        self._runner = JobRunner(max_workers=max_workers, shutdown_grace=shutdown_grace)
        self._sessions = sessions
        self._handlers = handlers
        self._resources: Mapping[str, object] = resources or {}
        self._on_terminal = on_terminal
        self._leftover_pending = leftover_pending
        self._max_workers = max_workers
        self._history_limit = history_limit
        self._idle_poll = idle_poll
        self._cancel_poll = cancel_poll
        self._parents: dict[str, SpanContext] = {}
        self._held: set[str] = set()
        self._in_flight: set[str] = set()
        self._paused = False
        self._closing = False
        self._wake = asyncio.Event()
        self._poller: asyncio.Task[None] | None = None

    async def start(self) -> None:
        """Recover jobs a previous process left behind, prune, and start polling."""
        async with self._sessions() as session:
            interrupted = await self._fail_leftover(session, JobState.RUNNING)
            failed = 0
            if self._leftover_pending == "fail":
                failed = await self._fail_leftover(session, JobState.PENDING)
            if self._leftover_pending == "hold":
                rows = await session.scalars(
                    select(Job.id).where(Job.state == JobState.PENDING)
                )
                self._held = set(rows)
            await session.commit()
        held = len(self._held)
        if interrupted or failed or held:
            _LOGGER.warning(
                "job.recovered",
                extra={"interrupted": interrupted, "failed": failed, "held": held},
            )
        await self._prune()
        self._poller = asyncio.create_task(self._poll())

    async def _fail_leftover(self, session: AsyncSession, state: JobState) -> int:
        result = cast(
            CursorResult[Any],
            await session.execute(
                update(Job)
                .where(Job.state == state)
                .values(state=JobState.FAILED, error=_INTERRUPTED, finished_at=_now())
            ),
        )
        return result.rowcount

    async def enqueue(self, job_type: str, payload: Mapping[str, Any]) -> str:
        """Insert a ``pending`` job and wake the poller.

        If this worker runs the job, it runs in the trace of the span that is
        current now.  No other part of the caller's context reaches the job.

        Returns:
            The new job's id.

        Raises:
            ValueError: No handler is registered for ``job_type``.
        """
        if job_type not in self._handlers:
            raise ValueError(f"no handler for job type {job_type!r}")
        job = Job(type=job_type, payload=dict(payload))
        parent = trace.get_current_span().get_span_context()
        async with self._sessions() as session:
            session.add(job)
            await session.flush()
            job_id = job.id
            # Before the commit: the poller can claim the job before it returns.
            self._remember(job_id, parent)
            try:
                await session.commit()
            except BaseException:
                self._parents.pop(job_id, None)
                raise
        _LOGGER.info("job.enqueued", extra=_job_fields(job_id, job_type))
        self.notify()
        return job_id

    def _remember(self, job_id: str, parent: SpanContext) -> None:
        if not parent.is_valid:
            return
        self._parents[job_id] = parent
        if len(self._parents) > _MAX_PARENTS:
            del self._parents[next(iter(self._parents))]

    async def cancel(self, job_id: str) -> bool:
        """Cancel a job.

        A pending job becomes ``cancelled`` at once. A running job has its cancel
        flag set and ends at its next checkpoint.

        Returns:
            ``False`` for an unknown or finished job.
        """
        async with self._sessions() as session:
            claimed = cast(
                CursorResult[Any],
                await session.execute(
                    update(Job)
                    .where(Job.id == job_id, Job.state == JobState.PENDING)
                    .values(
                        state=JobState.CANCELLED,
                        cancel_requested=True,
                        finished_at=_now(),
                    )
                ),
            )
            if claimed.rowcount == 1:
                job = await session.get_one(Job, job_id)
                snapshot = JobSnapshot.from_job(job)
                await session.commit()
                self._held.discard(job_id)
                _LOGGER.warning(
                    "job.cancelled", extra=_job_fields(job_id, snapshot.type)
                )
                await self._after_terminal(snapshot)
                return True
            flagged = cast(
                CursorResult[Any],
                await session.execute(
                    update(Job)
                    .where(Job.id == job_id, Job.state == JobState.RUNNING)
                    .values(cancel_requested=True)
                ),
            )
            await session.commit()
        if flagged.rowcount != 1:
            return False
        self._runner.cancel(job_id)
        return True

    def notify(self) -> None:
        """Wake the poller, for jobs another process inserted."""
        self._wake.set()

    def set_paused(self, paused: bool) -> None:
        """Stop or resume claiming; running jobs continue."""
        self._paused = paused
        if not paused:
            self.notify()

    def release_held(self) -> None:
        """Let jobs held at start-up run."""
        self._held.clear()
        self.notify()

    def status(self) -> WorkerStatus:
        """The worker's state and the count of held jobs."""
        held = len(self._held)
        if self._paused:
            return WorkerStatus("paused", held)
        return WorkerStatus("held" if held else "running", held)

    async def close(self) -> None:
        """Stop claiming and close the runner.

        A job that outlives ``shutdown_grace`` stays ``running`` in the database.
        """
        self._closing = True
        self.notify()
        if self._poller is not None:
            await self._poller
        await self._runner.close()

    async def _poll(self) -> None:
        while not self._closing:
            self._wake.clear()
            if not self._paused:
                try:
                    await self._claim()
                except Exception:
                    _LOGGER.exception("job.claim_failed")
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self._wake.wait(), self._idle_poll)

    async def _claim(self) -> None:
        while not self._closing and not self._paused:
            free = self._max_workers - len(self._in_flight)
            if free <= 0:
                return
            query = (
                select(Job.id, Job.type, Job.payload)
                .where(Job.state == JobState.PENDING)
                .order_by(Job.created_at, Job.id)
                .limit(free)
            )
            if self._held:
                query = query.where(Job.id.not_in(self._held))
            claimed: list[tuple[str, str, dict[str, Any]]] = []
            async with self._sessions() as session:
                with quiet_sql():
                    candidates = (await session.execute(query)).all()
                for job_id, job_type, payload in candidates:
                    result = cast(
                        CursorResult[Any],
                        await session.execute(
                            update(Job)
                            .where(Job.id == job_id, Job.state == JobState.PENDING)
                            .values(state=JobState.RUNNING, started_at=_now())
                        ),
                    )
                    if result.rowcount == 1:
                        claimed.append((job_id, job_type, payload))
                await session.commit()
            for job_id, job_type, payload in claimed:
                self._in_flight.add(job_id)
                self._runner.start(
                    job_id,
                    self._job_fn(job_id, job_type, payload),
                    always_call=True,
                )
            if not candidates:
                return

    def _job_fn(
        self, job_id: str, job_type: str, payload: dict[str, Any]
    ) -> Callable[[CancelToken], Awaitable[None]]:
        parent = self._parents.pop(job_id, None)

        async def run(token: CancelToken) -> None:
            # Always passed, or the poller's span would be the parent.
            context = Context()
            if parent is not None:
                context = trace.set_span_in_context(NonRecordingSpan(parent), context)
            try:
                with _TRACER.start_as_current_span(
                    f"job {job_type}",
                    context=context,
                    attributes=_job_fields(job_id, job_type),
                ):
                    await body(token)
            finally:
                # A failed terminal write must not hold the slot for good.
                self._in_flight.discard(job_id)
                self.notify()

        async def body(token: CancelToken) -> None:
            started: float | None = None

            def begin() -> None:
                nonlocal started
                started = time.monotonic()
                _LOGGER.info("job.started", extra=_job_fields(job_id, job_type))

            def log_failed(reason: str, exc: Exception | None = None) -> None:
                trace.get_current_span().set_status(Status(StatusCode.ERROR))
                _LOGGER.error(
                    "job.failed",
                    exc_info=exc,
                    extra={
                        **_ended_fields(job_id, job_type, started),
                        "reason": reason,
                    },
                )

            handler = self._handlers.get(job_type)
            if handler is None:
                begin()
                log_failed("no_handler")
                await self._finish(
                    job_id,
                    JobState.FAILED,
                    started=started,
                    error=f"no handler for job type '{job_type}'",
                )
                return
            ctx = JobContext(
                job_id=job_id,
                payload=payload,
                resources=self._resources,
                sessions=self._sessions,
                token=token,
                cancel_poll=self._cancel_poll,
            )
            try:
                await ctx.checkpoint()
                begin()
                result = await handler(ctx)
            except JobCancelled:
                await self._finish(job_id, JobState.CANCELLED, started=started)
                return
            except Exception as exc:  # noqa: BLE001  # recorded on the job
                log_failed("exception", exc)
                await ctx.log("error", traceback.format_exc())
                await self._finish(
                    job_id,
                    JobState.FAILED,
                    started=started,
                    error=str(exc) or type(exc).__name__,
                )
                return
            try:
                JsonUtils.serialize(result, default=None)
            except (TypeError, ValueError) as exc:
                log_failed("result_not_json", exc)
                await self._finish(
                    job_id,
                    JobState.FAILED,
                    started=started,
                    error=f"result is not JSON serialisable: {exc}",
                )
                return
            await self._finish(
                job_id, JobState.SUCCEEDED, started=started, result=result
            )

        return run

    async def _finish(
        self,
        job_id: str,
        state: JobState,
        *,
        started: float | None,
        result: dict[str, Any] | None = None,
        error: str | None = None,
    ) -> None:
        async with self._sessions() as session:
            job = await session.get_one(Job, job_id)
            job.state = state
            job.result = result
            job.error = error
            job.finished_at = _now()
            snapshot = JobSnapshot.from_job(job)
            await session.commit()
        # A failure is logged before these writes, so they cannot lose it.
        if state is JobState.SUCCEEDED:
            _LOGGER.info(
                "job.finished", extra=_ended_fields(job_id, snapshot.type, started)
            )
        elif state is JobState.CANCELLED:
            _LOGGER.warning(
                "job.cancelled", extra=_ended_fields(job_id, snapshot.type, started)
            )
        await self._after_terminal(snapshot)

    async def _after_terminal(self, snapshot: JobSnapshot) -> None:
        self.notify()
        if self._on_terminal is not None:
            try:
                self._on_terminal(snapshot)
            except Exception:
                _LOGGER.exception("job.callback_failed", extra={"job_id": snapshot.id})
        await self._prune()

    async def _prune(self) -> None:
        async with self._sessions() as session:
            stale = list(
                await session.scalars(
                    select(Job.id)
                    .where(Job.state.in_(TERMINAL))
                    .order_by(Job.finished_at.desc(), Job.created_at.desc())
                    .offset(self._history_limit)
                )
            )
            for i in range(0, len(stale), _PRUNE_CHUNK):
                chunk = stale[i : i + _PRUNE_CHUNK]
                await session.execute(delete(JobLog).where(JobLog.job_id.in_(chunk)))
                await session.execute(delete(Job).where(Job.id.in_(chunk)))
            await session.commit()
