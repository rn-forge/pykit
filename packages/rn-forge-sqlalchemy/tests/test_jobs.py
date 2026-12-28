import ast
import asyncio
import json
import logging
import os
import subprocess
import sys
import threading
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
import pytest_asyncio
import rn_forge.sqlalchemy
import rn_forge.sqlalchemy.jobs.worker as worker_module
from assertpy import assert_that
from opentelemetry import trace
from rn_forge.commons.runtime.jobs import CancelToken, JobFn
from rn_forge.sqlalchemy import Base, create_sqlite_engine
from rn_forge.sqlalchemy.jobs import (
    Job,
    JobContext,
    JobLog,
    JobSnapshot,
    JobState,
    JobWorker,
)
from sqlalchemy import event, func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

pytestmark = pytest.mark.unit

Sessions = async_sessionmaker[AsyncSession]


@pytest_asyncio.fixture
async def sessions(tmp_path: Path) -> AsyncIterator[Sessions]:
    engine = create_sqlite_engine(tmp_path / "jobs.db")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    yield async_sessionmaker(engine, expire_on_commit=False)
    await engine.dispose()


async def _state(sessions: Sessions, job_id: str) -> JobState:
    async with sessions() as session:
        return (await session.get_one(Job, job_id)).state


async def _job(sessions: Sessions, job_id: str) -> Job:
    async with sessions() as session:
        return await session.get_one(Job, job_id)


async def _wait_state(sessions: Sessions, job_id: str, state: JobState) -> None:
    async def poll() -> None:
        while await _state(sessions, job_id) != state:
            await asyncio.sleep(0.01)

    await asyncio.wait_for(poll(), timeout=2)


async def _wait_until(condition: Callable[[], Awaitable[bool]]) -> None:
    async def poll() -> None:
        while not await condition():
            await asyncio.sleep(0.01)

    await asyncio.wait_for(poll(), timeout=2)


async def _ok(ctx: JobContext) -> dict[str, Any] | None:
    return {"ok": True}


async def _count_jobs(sessions: Sessions) -> int:
    async with sessions() as session:
        return await session.scalar(select(func.count()).select_from(Job)) or 0


def _worker(sessions: Sessions, handlers: Any, **kwargs: Any) -> JobWorker:
    kwargs.setdefault("idle_poll", 0.05)
    kwargs.setdefault("cancel_poll", 0.05)
    return JobWorker(sessions, handlers, **kwargs)


def _run_child(code: str) -> str:
    result = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=False
    )
    assert_that(result.returncode).described_as(result.stderr).is_equal_to(0)
    return result.stdout.strip()


def test_s17_6_2_1_tables_join_metadata_only_on_import() -> None:
    before = _run_child(
        "import rn_forge.sqlalchemy as s\nprint(sorted(s.Base.metadata.tables))"
    )
    after = _run_child(
        "import rn_forge.sqlalchemy as s\n"
        "import rn_forge.sqlalchemy.jobs\n"
        "print(sorted(s.Base.metadata.tables))"
    )

    assert_that(before).does_not_contain("job")
    assert_that(after).contains("'job'", "'job_log'")


def test_s17_6_2_2_no_actor_import() -> None:
    root = Path(rn_forge.sqlalchemy.__file__).parent / "jobs"
    names: list[str] = []
    for path in root.glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.Import):
                names += [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                names.append(node.module or "")
                names += [alias.name for alias in node.names]

    assert_that(names).is_not_empty()
    for name in names:
        assert_that(name).does_not_contain("runtime.actor").is_not_equal_to(
            "ThreadActor"
        )


@pytest.mark.asyncio
async def test_s17_6_2_3_bounded_claim(sessions: Sessions) -> None:
    release = asyncio.Event()
    started = 0
    max_seen = 0

    async def hold(ctx: JobContext) -> None:
        nonlocal started
        started += 1
        await release.wait()

    worker = _worker(sessions, {"hold": hold}, max_workers=2)
    await worker.start()
    try:
        ids = [await worker.enqueue("hold", {}) for _ in range(5)]
        await _wait_until(_two_running(sessions))
        for _ in range(10):
            async with sessions() as session:
                running = await session.scalar(
                    select(func.count())
                    .select_from(Job)
                    .where(Job.state == JobState.RUNNING)
                )
            max_seen = max(max_seen, running or 0)
            await asyncio.sleep(0.01)
        release.set()
        for job_id in ids:
            await _wait_state(sessions, job_id, JobState.SUCCEEDED)
    finally:
        release.set()
        await worker.close()

    assert_that(max_seen).is_equal_to(2)


def _two_running(sessions: Sessions) -> Callable[[], Awaitable[bool]]:
    async def check() -> bool:
        async with sessions() as session:
            running = await session.scalar(
                select(func.count())
                .select_from(Job)
                .where(Job.state == JobState.RUNNING)
            )
        return running == 2

    return check


@pytest.mark.asyncio
async def test_s17_6_2_4_enqueue_runs_before_idle_poll(sessions: Sessions) -> None:
    worker = _worker(sessions, {"ok": _ok}, idle_poll=5)
    await worker.start()
    try:
        job_id = await worker.enqueue("ok", {})
        await asyncio.wait_for(_wait_state(sessions, job_id, JobState.SUCCEEDED), 1)
    finally:
        await worker.close()


@pytest.mark.asyncio
async def test_s17_6_2_5_unregistered_type(sessions: Sessions) -> None:
    worker = _worker(sessions, {"ok": _ok})
    await worker.start()
    try:
        with pytest.raises(ValueError, match="nope"):
            await worker.enqueue("nope", {})
    finally:
        await worker.close()

    assert_that(await _count_jobs(sessions)).is_equal_to(0)


@pytest.mark.asyncio
async def test_s17_6_2_6_progress_and_log_visible_while_running(
    sessions: Sessions,
) -> None:
    reported = asyncio.Event()
    release = asyncio.Event()

    async def handler(ctx: JobContext) -> None:
        await ctx.progress(3, 4, "three")
        await ctx.log("info", "hi")
        reported.set()
        await release.wait()

    worker = _worker(sessions, {"h": handler})
    await worker.start()
    try:
        job_id = await worker.enqueue("h", {})
        await asyncio.wait_for(reported.wait(), 2)
        job = await _job(sessions, job_id)
        async with sessions() as session:
            logs = list(await session.scalars(select(JobLog.message)))
        release.set()
    finally:
        release.set()
        await worker.close()

    assert_that((job.state, job.progress, job.progress_note)).is_equal_to(
        (JobState.RUNNING, 75, "three")
    )
    assert_that(logs).is_equal_to(["hi"])


@pytest.mark.asyncio
async def test_s17_6_2_7_to_thread_does_not_block_progress(sessions: Sessions) -> None:
    blocker = threading.Event()
    blocked = asyncio.Event()
    loop = asyncio.get_running_loop()

    async def slow(ctx: JobContext) -> None:
        loop.call_soon_threadsafe(blocked.set)
        await asyncio.to_thread(blocker.wait, 5)

    async def quick(ctx: JobContext) -> None:
        await ctx.progress(1, 2)

    worker = _worker(sessions, {"slow": slow, "quick": quick})
    await worker.start()
    try:
        slow_id = await worker.enqueue("slow", {})
        await asyncio.wait_for(blocked.wait(), 2)
        quick_id = await worker.enqueue("quick", {})
        await _wait_state(sessions, quick_id, JobState.SUCCEEDED)
        slow_state = await _state(sessions, slow_id)
        quick_progress = (await _job(sessions, quick_id)).progress
    finally:
        blocker.set()
        await worker.close()

    assert_that(slow_state).is_equal_to(JobState.RUNNING)
    assert_that(quick_progress).is_equal_to(50)


async def _loop_until_cancelled(ctx: JobContext) -> None:
    while True:
        await ctx.checkpoint()
        await asyncio.sleep(0.01)


@pytest.mark.asyncio
async def test_s17_6_2_8_cancel_running_at_checkpoint(sessions: Sessions) -> None:
    worker = _worker(sessions, {"loop": _loop_until_cancelled})
    await worker.start()
    try:
        job_id = await worker.enqueue("loop", {})
        await _wait_state(sessions, job_id, JobState.RUNNING)
        cancelled = await worker.cancel(job_id)
        await _wait_state(sessions, job_id, JobState.CANCELLED)
    finally:
        await worker.close()

    assert_that(cancelled).is_true()


@pytest.mark.asyncio
async def test_s17_6_2_9_cancel_from_another_session(sessions: Sessions) -> None:
    worker = _worker(sessions, {"loop": _loop_until_cancelled})
    await worker.start()
    try:
        job_id = await worker.enqueue("loop", {})
        await _wait_state(sessions, job_id, JobState.RUNNING)
        async with sessions() as session:
            job = await session.get_one(Job, job_id)
            job.cancel_requested = True
            await session.commit()
        await asyncio.wait_for(
            _wait_state(sessions, job_id, JobState.CANCELLED), timeout=1
        )
    finally:
        await worker.close()


@pytest.mark.asyncio
async def test_s17_6_2_10_cancel_pending_and_terminal(sessions: Sessions) -> None:
    worker = _worker(sessions, {"ok": _ok})
    await worker.start()
    try:
        worker.set_paused(True)
        job_id = await worker.enqueue("ok", {})
        first = await worker.cancel(job_id)
        state = await _state(sessions, job_id)
        again = await worker.cancel(job_id)
        unknown = await worker.cancel("0" * 32)
    finally:
        await worker.close()

    assert_that((first, state, again, unknown)).is_equal_to(
        (True, JobState.CANCELLED, False, False)
    )


@pytest.mark.asyncio
async def test_s17_6_2_11_failure_logs_traceback(sessions: Sessions) -> None:
    async def boom(ctx: JobContext) -> None:
        raise RuntimeError("boom")

    worker = _worker(sessions, {"boom": boom})
    await worker.start()
    try:
        job_id = await worker.enqueue("boom", {})
        await _wait_state(sessions, job_id, JobState.FAILED)
        job = await _job(sessions, job_id)
        async with sessions() as session:
            logs = list(await session.scalars(select(JobLog)))
    finally:
        await worker.close()

    assert_that(job.error).is_equal_to("boom")
    assert_that(logs).is_length(1)
    assert_that(logs[0].level).is_equal_to("error")
    assert_that(logs[0].message).contains("Traceback")


@pytest.mark.asyncio
async def test_s17_6_2_12_unserialisable_result_fails(sessions: Sessions) -> None:
    async def bad(ctx: JobContext) -> dict[str, Any]:
        return {"x": object()}

    worker = _worker(sessions, {"bad": bad})
    await worker.start()
    try:
        job_id = await worker.enqueue("bad", {})
        await _wait_state(sessions, job_id, JobState.FAILED)
        job = await _job(sessions, job_id)
    finally:
        await worker.close()

    assert_that(job.error).contains("not JSON serialisable")
    assert_that(job.result).is_none()


@pytest.mark.asyncio
async def test_s17_6_2_13_on_terminal_once_per_job(sessions: Sessions) -> None:
    seen: list[JobSnapshot] = []

    async def boom(ctx: JobContext) -> None:
        raise RuntimeError("boom")

    worker = _worker(
        sessions,
        {"ok": _ok, "boom": boom, "loop": _loop_until_cancelled},
        on_terminal=seen.append,
    )
    await worker.start()
    try:
        ok_id = await worker.enqueue("ok", {})
        boom_id = await worker.enqueue("boom", {})
        await _wait_state(sessions, ok_id, JobState.SUCCEEDED)
        await _wait_state(sessions, boom_id, JobState.FAILED)
        loop_id = await worker.enqueue("loop", {})
        await _wait_state(sessions, loop_id, JobState.RUNNING)
        await worker.cancel(loop_id)
        await _wait_state(sessions, loop_id, JobState.CANCELLED)
        await _wait_until(_called(seen, 3))
    finally:
        await worker.close()

    assert_that({s.id: s.state for s in seen}).is_equal_to(
        {
            ok_id: JobState.SUCCEEDED,
            boom_id: JobState.FAILED,
            loop_id: JobState.CANCELLED,
        }
    )
    assert_that(seen).is_length(3)


def _called(seen: list[JobSnapshot], count: int) -> Callable[[], Awaitable[bool]]:
    async def check() -> bool:
        return len(seen) >= count

    return check


async def _insert(sessions: Sessions, state: JobState, age: int = 0) -> str:
    job = Job(
        type="ok",
        payload={},
        state=state,
        created_at=datetime.now(UTC) - timedelta(seconds=age),
    )
    async with sessions() as session:
        session.add(job)
        await session.commit()
        return job.id


@pytest.mark.asyncio
async def test_s17_6_2_14_restart_fails_running(sessions: Sessions) -> None:
    job_id = await _insert(sessions, JobState.RUNNING)
    seen: list[JobSnapshot] = []

    worker = _worker(sessions, {"ok": _ok}, on_terminal=seen.append)
    await worker.start()
    await worker.close()

    job = await _job(sessions, job_id)
    assert_that((job.state, job.error)).is_equal_to(
        (JobState.FAILED, "interrupted by restart")
    )
    assert_that(job.finished_at).is_not_none()
    assert_that(seen).is_empty()


@pytest.mark.asyncio
async def test_s17_6_2_15_leftover_hold(sessions: Sessions) -> None:
    leftover = await _insert(sessions, JobState.PENDING, age=10)

    worker = _worker(sessions, {"ok": _ok})
    await worker.start()
    try:
        status = worker.status()
        fresh = await worker.enqueue("ok", {})
        await _wait_state(sessions, fresh, JobState.SUCCEEDED)
        held_state = await _state(sessions, leftover)
        worker.release_held()
        await _wait_state(sessions, leftover, JobState.SUCCEEDED)
    finally:
        await worker.close()

    assert_that((status.state, status.held)).is_equal_to(("held", 1))
    assert_that(held_state).is_equal_to(JobState.PENDING)
    assert_that(worker.status().state).is_equal_to("running")


@pytest.mark.asyncio
async def test_s17_6_2_16_leftover_run_and_fail(sessions: Sessions) -> None:
    to_run = await _insert(sessions, JobState.PENDING)
    run_worker = _worker(sessions, {"ok": _ok}, leftover_pending="run")
    await run_worker.start()
    try:
        await _wait_state(sessions, to_run, JobState.SUCCEEDED)
    finally:
        await run_worker.close()

    to_fail = await _insert(sessions, JobState.PENDING)
    fail_worker = _worker(sessions, {"ok": _ok}, leftover_pending="fail")
    await fail_worker.start()
    await fail_worker.close()

    job = await _job(sessions, to_fail)
    assert_that((job.state, job.error)).is_equal_to(
        (JobState.FAILED, "interrupted by restart")
    )


@pytest.mark.asyncio
async def test_s17_6_2_17_pause(sessions: Sessions) -> None:
    worker = _worker(sessions, {"ok": _ok})
    await worker.start()
    try:
        worker.set_paused(True)
        job_id = await worker.enqueue("ok", {})
        await asyncio.sleep(0.2)
        waiting = await _state(sessions, job_id)
        status = worker.status()
        worker.set_paused(False)
        await _wait_state(sessions, job_id, JobState.SUCCEEDED)
    finally:
        await worker.close()

    assert_that(waiting).is_equal_to(JobState.PENDING)
    assert_that(status.state).is_equal_to("paused")


@pytest.mark.asyncio
async def test_s17_6_2_18_history_pruned(sessions: Sessions) -> None:
    async def noisy(ctx: JobContext) -> None:
        await ctx.log("info", "line")

    worker = _worker(sessions, {"noisy": noisy}, history_limit=2, max_workers=1)
    await worker.start()
    try:
        ids = []
        for _ in range(4):
            job_id = await worker.enqueue("noisy", {})
            ids.append(job_id)
            await _wait_until(_finished(sessions, job_id))
        await _wait_until(_pruned_to(sessions, 2))
    finally:
        await worker.close()

    async with sessions() as session:
        kept = set(await session.scalars(select(Job.id)))
        log_jobs = set(await session.scalars(select(JobLog.job_id)))
    assert_that(kept).is_equal_to(set(ids[2:]))
    assert_that(log_jobs).is_equal_to(set(ids[2:]))


def _finished(sessions: Sessions, job_id: str) -> Callable[[], Awaitable[bool]]:
    async def check() -> bool:
        async with sessions() as session:
            job = await session.get(Job, job_id)
        return job is None or job.state in (JobState.SUCCEEDED, JobState.FAILED)

    return check


def _pruned_to(sessions: Sessions, count: int) -> Callable[[], Awaitable[bool]]:
    async def check() -> bool:
        return await _count_jobs(sessions) == count

    return check


@pytest.mark.asyncio
async def test_s17_6_2_19_close_leaves_stubborn_job_running(
    sessions: Sessions,
) -> None:
    started = asyncio.Event()

    async def stubborn(ctx: JobContext) -> None:
        started.set()
        await asyncio.Event().wait()

    worker = _worker(sessions, {"stubborn": stubborn}, shutdown_grace=0.1)
    await worker.start()
    job_id = await worker.enqueue("stubborn", {})
    await asyncio.wait_for(started.wait(), 2)

    await asyncio.wait_for(worker.close(), timeout=1)

    assert_that(await _state(sessions, job_id)).is_equal_to(JobState.RUNNING)


@pytest.fixture
def jobs_log(caplog: pytest.LogCaptureFixture) -> Iterator[pytest.LogCaptureFixture]:
    with caplog.at_level(logging.DEBUG, logger="rn_forge.jobs"):
        yield caplog


def _records(
    caplog: pytest.LogCaptureFixture, event: str | None = None
) -> list[logging.LogRecord]:
    return [
        record
        for record in caplog.records
        if record.name == "rn_forge.jobs"
        and (event is None or record.getMessage() == event)
    ]


def _logged(
    caplog: pytest.LogCaptureFixture, event: str
) -> Callable[[], Awaitable[bool]]:
    async def check() -> bool:
        return bool(_records(caplog, event))

    return check


def _fields(record: logging.LogRecord, *names: str) -> tuple[Any, ...]:
    return tuple(getattr(record, name) for name in names)


@pytest.mark.asyncio
async def test_a_job_that_succeeds_logs_its_lifecycle(
    sessions: Sessions, jobs_log: pytest.LogCaptureFixture
) -> None:
    worker = _worker(sessions, {"ok": _ok})
    await worker.start()
    try:
        job_id = await worker.enqueue("ok", {})
        await _wait_state(sessions, job_id, JobState.SUCCEEDED)
    finally:
        await worker.close()

    records = _records(jobs_log)
    assert_that([(r.getMessage(), r.levelno) for r in records]).is_equal_to(
        [
            ("job.enqueued", logging.INFO),
            ("job.started", logging.INFO),
            ("job.finished", logging.INFO),
        ]
    )
    for record in records:
        assert_that(_fields(record, "job_id", "job_type")).is_equal_to((job_id, "ok"))
    duration = _fields(records[2], "duration_ms")[0]
    assert_that(duration).is_instance_of(float).is_greater_than_or_equal_to(0)
    assert_that(round(duration, 3)).is_equal_to(duration)


@pytest.mark.asyncio
async def test_a_handler_that_raises_logs_its_traceback(
    sessions: Sessions, jobs_log: pytest.LogCaptureFixture
) -> None:
    error = RuntimeError("boom")

    async def boom(ctx: JobContext) -> None:
        raise error

    worker = _worker(sessions, {"boom": boom})
    await worker.start()
    try:
        job_id = await worker.enqueue("boom", {})
        await _wait_state(sessions, job_id, JobState.FAILED)
    finally:
        await worker.close()

    job = await _job(sessions, job_id)
    async with sessions() as session:
        logs = list(await session.scalars(select(JobLog.message)))
    [record] = _records(jobs_log, "job.failed")
    assert_that(record.levelno).is_equal_to(logging.ERROR)
    assert_that(_fields(record, "job_id", "job_type", "reason")).is_equal_to(
        (job_id, "boom", "exception")
    )
    assert_that(_fields(record, "duration_ms")[0]).is_instance_of(float)
    assert record.exc_info is not None
    assert record.exc_info[1] is error
    assert_that(job.error).is_equal_to("boom")
    assert_that(logs).is_length(1)
    assert_that(logs[0]).contains("Traceback", "RuntimeError: boom")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("job_type", "reason", "exception"),
    [("gone", "no_handler", None), ("bad", "result_not_json", TypeError)],
)
async def test_other_failures_are_logged(
    sessions: Sessions,
    jobs_log: pytest.LogCaptureFixture,
    job_type: str,
    reason: str,
    exception: type[Exception] | None,
) -> None:
    async def bad(ctx: JobContext) -> dict[str, Any]:
        return {"x": object()}

    worker = _worker(sessions, {"bad": bad}, leftover_pending="run")
    async with sessions() as session:
        job = Job(type=job_type, payload={})
        session.add(job)
        await session.commit()
        job_id = job.id
    await worker.start()
    try:
        await _wait_state(sessions, job_id, JobState.FAILED)
    finally:
        await worker.close()

    [record] = _records(jobs_log, "job.failed")
    assert_that(record.levelno).is_equal_to(logging.ERROR)
    assert_that(_fields(record, "job_id", "job_type", "reason")).is_equal_to(
        (job_id, job_type, reason)
    )
    assert_that(_fields(record, "duration_ms")[0]).is_instance_of(float)
    if exception is None:
        assert not record.exc_info
    else:
        assert record.exc_info is not None
        assert record.exc_info[0] is exception


@pytest.mark.asyncio
async def test_a_failure_is_logged_when_the_database_write_fails(
    sessions: Sessions,
    jobs_log: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def broken_log(self: JobContext, level: str, message: str) -> None:
        raise OSError("database is gone")

    async def boom(ctx: JobContext) -> None:
        raise RuntimeError("boom")

    monkeypatch.setattr(JobContext, "log", broken_log)
    worker = _worker(sessions, {"boom": boom})
    await worker.start()
    try:
        await worker.enqueue("boom", {})
        await _wait_until(_logged(jobs_log, "job.failed"))
    finally:
        await worker.close()

    assert_that(_records(jobs_log, "job.failed")).is_length(1)


@pytest.mark.asyncio
@pytest.mark.parametrize("running", [False, True], ids=["pending", "running"])
async def test_a_cancelled_job_logs_one_warning(
    sessions: Sessions, jobs_log: pytest.LogCaptureFixture, running: bool
) -> None:
    worker = _worker(sessions, {"loop": _loop_until_cancelled})
    await worker.start()
    try:
        worker.set_paused(not running)
        job_id = await worker.enqueue("loop", {})
        if running:
            await _wait_state(sessions, job_id, JobState.RUNNING)
        await worker.cancel(job_id)
        await _wait_state(sessions, job_id, JobState.CANCELLED)
    finally:
        await worker.close()

    [record] = _records(jobs_log, "job.cancelled")
    assert_that(record.levelno).is_equal_to(logging.WARNING)
    assert_that(_fields(record, "job_id", "job_type")).is_equal_to((job_id, "loop"))
    assert_that(hasattr(record, "duration_ms")).is_equal_to(running)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("leftover", "counts"),
    [("hold", (1, 0, 2)), ("fail", (1, 2, 0)), ("run", (1, 0, 0))],
)
async def test_start_logs_what_it_recovered(
    sessions: Sessions,
    jobs_log: pytest.LogCaptureFixture,
    leftover: str,
    counts: tuple[int, int, int],
) -> None:
    empty = _worker(sessions, {"ok": _ok}, leftover_pending=leftover)
    await empty.start()
    await empty.close()
    assert_that(_records(jobs_log)).is_empty()
    await _insert(sessions, JobState.RUNNING)
    await _insert(sessions, JobState.PENDING)
    await _insert(sessions, JobState.PENDING)

    worker = _worker(sessions, {"ok": _ok}, leftover_pending=leftover)
    await worker.start()
    await worker.close()

    [record] = _records(jobs_log, "job.recovered")
    assert_that(record.levelno).is_equal_to(logging.WARNING)
    assert_that(_fields(record, "interrupted", "failed", "held")).is_equal_to(counts)


@pytest.mark.asyncio
async def test_progress_logs_at_debug(
    sessions: Sessions, jobs_log: pytest.LogCaptureFixture
) -> None:
    async def handler(ctx: JobContext) -> None:
        await ctx.progress(3, 4, "private-note")

    worker = _worker(sessions, {"h": handler})
    await worker.start()
    try:
        job_id = await worker.enqueue("h", {})
        await _wait_state(sessions, job_id, JobState.SUCCEEDED)
    finally:
        await worker.close()

    [record] = _records(jobs_log, "job.progress")
    assert_that(record.levelno).is_equal_to(logging.DEBUG)
    assert_that(_fields(record, "job_id", "progress")).is_equal_to((job_id, 75))
    assert_that(str(vars(record))).does_not_contain("private-note")


@pytest.mark.asyncio
async def test_no_record_holds_the_payload_or_the_result(
    sessions: Sessions, jobs_log: pytest.LogCaptureFixture
) -> None:
    async def succeed(ctx: JobContext) -> dict[str, Any]:
        await ctx.progress(1, 2, "private-note")
        return {"value": "private-result"}

    async def fail(ctx: JobContext) -> None:
        raise RuntimeError("boom")

    worker = _worker(sessions, {"succeed": succeed, "fail": fail})
    await worker.start()
    try:
        payload = {"value": "private-payload"}
        ok_id = await worker.enqueue("succeed", payload)
        failed_id = await worker.enqueue("fail", payload)
        await _wait_state(sessions, ok_id, JobState.SUCCEEDED)
        await _wait_state(sessions, failed_id, JobState.FAILED)
    finally:
        await worker.close()

    records = _records(jobs_log)
    assert_that([r.getMessage() for r in records]).contains(
        "job.finished", "job.failed", "job.progress"
    )
    formatter = logging.Formatter()
    for record in records:
        written = str(vars(record)) + formatter.format(record)
        assert_that(written).does_not_contain(
            "private-payload", "private-result", "private-note"
        )


@pytest.mark.asyncio
async def test_a_failed_callback_logs_on_the_jobs_logger(
    sessions: Sessions, jobs_log: pytest.LogCaptureFixture
) -> None:
    def broken(snapshot: JobSnapshot) -> None:
        raise RuntimeError("callback")

    worker = _worker(sessions, {"ok": _ok}, on_terminal=broken)
    await worker.start()
    try:
        job_id = await worker.enqueue("ok", {})
        await _wait_until(_logged(jobs_log, "job.callback_failed"))
    finally:
        await worker.close()

    [record] = _records(jobs_log, "job.callback_failed")
    assert_that(record.levelno).is_equal_to(logging.ERROR)
    assert_that(_fields(record, "job_id")).is_equal_to((job_id,))
    assert record.exc_info is not None


@pytest.mark.asyncio
async def test_a_failed_claim_logs_on_the_jobs_logger(
    sessions: Sessions,
    jobs_log: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def broken(self: JobWorker) -> None:
        raise OSError("database is gone")

    monkeypatch.setattr(JobWorker, "_claim", broken)
    worker = _worker(sessions, {"ok": _ok})
    await worker.start()
    try:
        await _wait_until(_logged(jobs_log, "job.claim_failed"))
    finally:
        await worker.close()

    record = _records(jobs_log, "job.claim_failed")[0]
    assert_that(record.levelno).is_equal_to(logging.ERROR)
    assert record.exc_info is not None


def _sql_records(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    return [record for record in caplog.records if record.name == "rn_forge.sql"]


def _on_statements(
    sessions: Sessions, prefix: str, count: int, reached: asyncio.Event
) -> None:
    seen = 0

    def _count(_connection: Any, _cursor: Any, statement: str, *_: Any) -> None:
        nonlocal seen
        if statement.startswith(prefix):
            seen += 1
            if seen == count:
                reached.set()

    engine = sessions.kw["bind"].sync_engine
    event.listen(engine, "after_cursor_execute", _count)


@pytest.mark.asyncio
async def test_an_idle_worker_logs_no_statement(
    sessions: Sessions, caplog: pytest.LogCaptureFixture
) -> None:
    polled = asyncio.Event()
    worker = _worker(sessions, {"ok": _ok}, idle_poll=0.01)
    await worker.start()
    try:
        caplog.set_level(logging.DEBUG, logger="rn_forge.sql")
        _on_statements(sessions, "SELECT job.id, job.type", 3, polled)
        await asyncio.wait_for(polled.wait(), 2)

        assert_that(_sql_records(caplog)).is_empty()
    finally:
        await worker.close()


@pytest.mark.asyncio
async def test_checkpoints_log_no_statement(
    sessions: Sessions, caplog: pytest.LogCaptureFixture
) -> None:
    read = asyncio.Event()
    done = asyncio.Event()
    logged: list[logging.LogRecord] = []

    async def check(ctx: JobContext) -> None:
        caplog.set_level(logging.DEBUG, logger="rn_forge.sql")
        caplog.clear()
        _on_statements(sessions, "SELECT job.cancel_requested", 3, read)
        while not read.is_set():
            await ctx.checkpoint()
            await asyncio.sleep(0.01)
        logged.extend(_sql_records(caplog))
        done.set()

    worker = _worker(sessions, {"check": check}, cancel_poll=0.01)
    await worker.start()
    try:
        job_id = await worker.enqueue("check", {})
        await asyncio.wait_for(done.wait(), 2)
        await _wait_state(sessions, job_id, JobState.SUCCEEDED)
    finally:
        await worker.close()

    assert_that(logged).is_empty()


# A tracer provider can be set once per process, so each of these runs in its own.
_TRACED_PRELUDE = """
import asyncio
import json
import logging
import sys
from pathlib import Path

from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from rn_forge.commons.logging import AppLogger
from rn_forge.commons.runtime.actor import ThreadActor
from rn_forge.sqlalchemy import Base, create_sqlite_engine
from rn_forge.sqlalchemy.jobs import Job, JobWorker
from rn_forge.sqlalchemy.jobs.models import TERMINAL
from sqlalchemy.ext.asyncio import async_sessionmaker

DIR = Path(sys.argv[1])
AppLogger.initialize(
    root_logger_name="app",
    level=logging.INFO,
    file=str(DIR / "app.log"),
    use_json=True,
    enable_otel_correlation=True,
    otel_optional=False,
    update_loggers={"rn_forge.actor": logging.DEBUG},
)
LOG = AppLogger.get_logger("app.handler")
tracer = trace.get_tracer("test")


def hex_id(span):
    return format(span.get_span_context().trace_id, "032x")


async def open_db():
    engine = create_sqlite_engine(DIR / "jobs.db")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    return engine, async_sessionmaker(engine, expire_on_commit=False)


async def ended(sessions, *job_ids):
    for job_id in job_ids:
        while True:
            async with sessions() as session:
                if (await session.get_one(Job, job_id)).state in TERMINAL:
                    break
            await asyncio.sleep(0.01)


def lines():
    return [
        [line["message"], line.get("job_id"), line.get("otelTraceID")]
        for line in map(json.loads, (DIR / "app.log").read_text().splitlines())
    ]
"""

_ENQUEUED_IN_TRACES = """
from opentelemetry.trace import NonRecordingSpan, SpanContext, TraceFlags

trace.set_tracer_provider(TracerProvider())


async def main():
    engine, sessions = await open_db()
    actor = ThreadActor(object)

    async def handler(ctx):
        LOG.info("handler")
        await actor.run(lambda _: None)

    worker = JobWorker(sessions, {"h": handler}, idle_poll=0.05)
    await worker.start()
    with tracer.start_as_current_span("request") as span:
        sampled = await worker.enqueue("h", {})
        traces = {sampled: hex_id(span)}
    parent = NonRecordingSpan(SpanContext(0x1234, 0x5678, True, TraceFlags(0)))
    with trace.use_span(parent):
        unsampled = await worker.enqueue("h", {})
        traces[unsampled] = hex_id(parent)
    await ended(sessions, *traces)
    await worker.close()
    actor.close()
    await engine.dispose()
    print(json.dumps({"traces": traces, "lines": lines()}))


asyncio.run(main())
"""

_ENQUEUED_OUTSIDE_A_TRACE = """
trace.set_tracer_provider(TracerProvider())


async def main():
    engine, sessions = await open_db()

    async def handler(ctx):
        LOG.info("handler")

    worker = JobWorker(sessions, {"h": handler}, idle_poll=0.05)
    with tracer.start_as_current_span("around") as span:
        around = hex_id(span)
        await worker.start()
    job_ids = [await worker.enqueue("h", {}) for _ in range(2)]
    await ended(sessions, *job_ids)
    await worker.close()
    await engine.dispose()
    print(json.dumps({"jobs": job_ids, "around": around, "lines": lines()}))


asyncio.run(main())
"""

_RUN_AFTER_A_RESTART = """
trace.set_tracer_provider(TracerProvider())


async def main():
    engine, sessions = await open_db()

    async def handler(ctx):
        LOG.info("handler")

    first = JobWorker(sessions, {"h": handler})
    with tracer.start_as_current_span("request") as span:
        enqueued = hex_id(span)
        job_id = await first.enqueue("h", {})
    second = JobWorker(sessions, {"h": handler}, leftover_pending="run")
    await second.start()
    await ended(sessions, job_id)
    await second.close()
    await engine.dispose()
    print(json.dumps({"job": job_id, "enqueued": enqueued, "lines": lines()}))


asyncio.run(main())
"""

_WITHOUT_A_PROVIDER = """
async def main():
    engine, sessions = await open_db()

    async def handler(ctx):
        LOG.info("handler")

    worker = JobWorker(sessions, {"h": handler}, idle_poll=0.05)
    await worker.start()
    job_id = await worker.enqueue("h", {})
    await ended(sessions, job_id)
    await worker.close()
    await engine.dispose()
    print(json.dumps({"job": job_id, "lines": lines()}))


asyncio.run(main())
"""

_A_FAILED_JOB = """
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import (
    InMemorySpanExporter,
)

exporter = InMemorySpanExporter()
provider = TracerProvider()
provider.add_span_processor(SimpleSpanProcessor(exporter))
trace.set_tracer_provider(provider)


async def main():
    engine, sessions = await open_db()

    async def boom(ctx):
        raise RuntimeError("boom")

    worker = JobWorker(sessions, {"boom": boom}, idle_poll=0.05)
    await worker.start()
    with tracer.start_as_current_span("request") as span:
        parent = span.get_span_context().span_id
        job_id = await worker.enqueue("boom", {})
    await ended(sessions, job_id)
    await worker.close()
    await engine.dispose()
    spans = [
        {
            "name": span.name,
            "status": span.status.status_code.name,
            "parent": span.parent.span_id,
            "attributes": dict(span.attributes),
        }
        for span in exporter.get_finished_spans()
        if span.name.startswith("job ")
    ]
    print(json.dumps({"job": job_id, "parent": parent, "spans": spans}))


asyncio.run(main())
"""


def _run_traced(script: str, directory: Path) -> Any:
    env = {
        name: value
        for name, value in os.environ.items()
        if not name.startswith("OTEL_")
    }
    result = subprocess.run(
        [sys.executable, "-c", _TRACED_PRELUDE + script, str(directory)],
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert_that(result.returncode).described_as(result.stderr).is_equal_to(0)
    return json.loads(result.stdout.splitlines()[-1])


def _traces_of(lines: list[list[Any]], job_id: str, *messages: str) -> list[str]:
    found = {
        message: trace_id
        for message, line_job, trace_id in lines
        if line_job == job_id and message in messages
    }
    assert_that(found).contains_key(*messages)
    return [found[message] for message in messages]


def test_a_job_logs_under_the_trace_that_enqueued_it(tmp_path: Path) -> None:
    result = _run_traced(_ENQUEUED_IN_TRACES, tmp_path)

    assert_that(set(result["traces"].values())).is_length(2)
    for job_id, trace_id in result["traces"].items():
        traces = _traces_of(
            result["lines"],
            job_id,
            "handler",
            "job.started",
            "job.finished",
            "actor.call",
        )
        assert_that(set(traces)).is_equal_to({trace_id})


def test_jobs_enqueued_outside_a_trace_have_their_own(tmp_path: Path) -> None:
    result = _run_traced(_ENQUEUED_OUTSIDE_A_TRACE, tmp_path)

    traces = [
        trace_id
        for job_id in result["jobs"]
        for trace_id in _traces_of(result["lines"], job_id, "handler")
    ]
    assert_that(set(traces)).is_length(2).does_not_contain(result["around"])
    for trace_id in traces:
        assert_that(int(trace_id, 16)).is_not_zero()


def test_a_job_from_before_a_restart_has_a_new_trace(tmp_path: Path) -> None:
    result = _run_traced(_RUN_AFTER_A_RESTART, tmp_path)

    [trace_id] = _traces_of(result["lines"], result["job"], "handler")
    assert_that(int(trace_id, 16)).is_not_zero()
    assert_that(trace_id).is_not_equal_to(result["enqueued"])


def test_without_a_provider_a_job_has_only_its_id(tmp_path: Path) -> None:
    result = _run_traced(_WITHOUT_A_PROVIDER, tmp_path)

    traces = _traces_of(
        result["lines"], result["job"], "handler", "job.started", "job.finished"
    )
    for trace_id in traces:
        assert_that(int(trace_id, 16)).is_zero()


def test_a_failed_job_marks_its_span(tmp_path: Path) -> None:
    result = _run_traced(_A_FAILED_JOB, tmp_path)

    assert_that(result["spans"]).is_equal_to(
        [
            {
                "name": "job boom",
                "status": "ERROR",
                "parent": result["parent"],
                "attributes": {"job_id": result["job"], "job_type": "boom"},
            }
        ]
    )


@pytest.mark.asyncio
async def test_the_remembered_traces_are_bounded(
    sessions: Sessions, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(worker_module, "_MAX_PARENTS", 2)
    worker = _worker(sessions, {"ok": _ok})
    parent = trace.NonRecordingSpan(trace.SpanContext(1, 2, is_remote=True))

    with trace.use_span(parent):
        ids = [await worker.enqueue("ok", {}) for _ in range(3)]

    remembered = worker._parents  # pyright: ignore[reportPrivateUsage]
    assert_that(list(remembered)).is_equal_to(ids[1:])


async def _wait_for_a_slot(
    worker: JobWorker, sessions: Sessions, release: asyncio.Event
) -> str:
    """Enqueue an ``ok`` job that is claimed while the runner's one slot is taken."""

    async def other(_token: CancelToken) -> None:
        await release.wait()

    worker._runner.start("other", other)
    job_id = await worker.enqueue("ok", {})
    await _wait_state(sessions, job_id, JobState.RUNNING)
    return job_id


@pytest.mark.asyncio
async def test_a_claimed_job_cancelled_before_it_starts_is_cancelled(
    sessions: Sessions, jobs_log: pytest.LogCaptureFixture
) -> None:
    calls: list[str] = []
    ended: list[JobSnapshot] = []

    async def ok(ctx: JobContext) -> None:
        calls.append(ctx.job_id)

    release = asyncio.Event()
    worker = _worker(sessions, {"ok": ok}, max_workers=1, on_terminal=ended.append)
    await worker.start()
    try:
        job_id = await _wait_for_a_slot(worker, sessions, release)
        assert_that(await worker.cancel(job_id)).is_true()
        release.set()
        await _wait_state(sessions, job_id, JobState.CANCELLED)

        following = await worker.enqueue("ok", {})
        await _wait_state(sessions, following, JobState.SUCCEEDED)
    finally:
        release.set()
        await worker.close()

    assert_that(calls).is_equal_to([following])
    assert_that([job.id for job in ended]).is_equal_to([job_id, following])
    assert_that((await _job(sessions, job_id)).finished_at).is_not_none()
    [record] = _records(jobs_log, "job.cancelled")
    assert_that(record.__dict__).does_not_contain_key("duration_ms")
    [started] = _records(jobs_log, "job.started")
    assert_that(started.__dict__["job_id"]).is_equal_to(following)


@pytest.mark.asyncio
async def test_close_cancels_a_claimed_job_that_has_not_started(
    sessions: Sessions,
) -> None:
    release = asyncio.Event()
    worker = _worker(sessions, {"ok": _ok}, max_workers=1)
    await worker.start()
    job_id = await _wait_for_a_slot(worker, sessions, release)

    closing = asyncio.create_task(worker.close())
    await asyncio.sleep(0.1)
    release.set()
    await closing

    assert_that(await _state(sessions, job_id)).is_equal_to(JobState.CANCELLED)


@pytest.mark.asyncio
async def test_no_job_is_claimed_while_the_last_one_is_cleaned_up(
    sessions: Sessions, monkeypatch: pytest.MonkeyPatch
) -> None:
    worker = _worker(sessions, {"ok": _ok}, max_workers=1)
    await worker.start()
    prune = worker._prune
    pruning = asyncio.Event()
    release = asyncio.Event()

    async def slow_prune() -> None:
        pruning.set()
        await release.wait()
        await prune()

    monkeypatch.setattr(worker, "_prune", slow_prune)
    try:
        await worker.enqueue("ok", {})
        await asyncio.wait_for(pruning.wait(), timeout=2)
        following = await worker.enqueue("ok", {})
        await asyncio.sleep(0.2)
        assert_that(await _state(sessions, following)).is_equal_to(JobState.PENDING)

        release.set()
        await _wait_state(sessions, following, JobState.SUCCEEDED)
    finally:
        release.set()
        await worker.close()


@pytest.mark.asyncio
async def test_a_job_cancelled_between_its_claim_and_its_start_is_cancelled(
    sessions: Sessions, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[str] = []

    async def ok(ctx: JobContext) -> None:
        calls.append(ctx.job_id)

    worker = _worker(sessions, {"ok": ok}, max_workers=1)
    start = worker._runner.start
    late: list[asyncio.Task[None]] = []

    def start_after_cancel(job_id: str, fn: JobFn, **kwargs: Any) -> None:
        async def cancel_first() -> None:
            await worker.cancel(job_id)
            start(job_id, fn, **kwargs)

        late.append(asyncio.create_task(cancel_first()))

    monkeypatch.setattr(worker._runner, "start", start_after_cancel)
    await worker.start()
    try:
        job_id = await worker.enqueue("ok", {})
        await _wait_state(sessions, job_id, JobState.CANCELLED)
    finally:
        await worker.close()

    assert_that(calls).is_empty()


@pytest.mark.asyncio
async def test_a_job_whose_cancel_flag_cannot_be_read_fails(
    sessions: Sessions, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def unreadable(_self: JobContext) -> bool:
        raise OSError("database is away")

    monkeypatch.setattr(JobContext, "cancelled", unreadable)
    worker = _worker(sessions, {"ok": _ok})
    await worker.start()
    try:
        job_id = await worker.enqueue("ok", {})
        await _wait_state(sessions, job_id, JobState.FAILED)
    finally:
        await worker.close()

    assert_that((await _job(sessions, job_id)).error).is_equal_to("database is away")
