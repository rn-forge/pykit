import json
import logging
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import pytest
import pytest_asyncio
from assertpy import assert_that
from fastapi import FastAPI
from rn_forge.fastapi.sse import sse_response
from rn_forge.sqlalchemy import Base, create_sqlite_engine
from rn_forge.sqlalchemy.jobs import Job, JobState, job_deltas
from sqlalchemy import delete, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sse_starlette import ServerSentEvent

pytestmark = pytest.mark.unit

Sessions = async_sessionmaker[AsyncSession]


@pytest_asyncio.fixture
async def sessions(tmp_path: Path) -> AsyncIterator[Sessions]:
    engine = create_sqlite_engine(tmp_path / "deltas.db")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    yield async_sessionmaker(engine, expire_on_commit=False)
    await engine.dispose()


async def _insert(
    sessions: Sessions, state: JobState, age: int = 0, job_id: str | None = None
) -> str:
    job = Job(
        type="ok",
        payload={},
        state=state,
        created_at=datetime.now(UTC) - timedelta(seconds=age),
    )
    if job_id is not None:
        job.id = job_id
    async with sessions() as session:
        session.add(job)
        await session.commit()
        return job.id


async def _update(sessions: Sessions, job_id: str, **values: object) -> None:
    async with sessions() as session:
        await session.execute(update(Job).where(Job.id == job_id).values(**values))
        await session.commit()


@pytest.mark.asyncio
async def test_s17_6_3_1_first_tick_sends_active_only(sessions: Sessions) -> None:
    running = await _insert(sessions, JobState.RUNNING, age=30)
    pending = await _insert(sessions, JobState.PENDING, age=10)
    await _insert(sessions, JobState.SUCCEEDED, age=20)
    deltas = job_deltas(sessions, interval=0.01)
    first = await anext(deltas)
    assert_that([s.id for s in first]).is_equal_to([running, pending])
    await deltas.aclose()


@pytest.mark.asyncio
async def test_s17_6_3_2_unchanged_tick_is_empty(sessions: Sessions) -> None:
    await _insert(sessions, JobState.RUNNING)
    deltas = job_deltas(sessions, interval=0.01)
    await anext(deltas)
    assert_that(await anext(deltas)).is_empty()
    await deltas.aclose()


@pytest.mark.asyncio
async def test_s17_6_3_3_progress_change_sends_that_job(sessions: Sessions) -> None:
    changed = await _insert(sessions, JobState.RUNNING, age=20)
    await _insert(sessions, JobState.RUNNING, age=10)
    deltas = job_deltas(sessions, interval=0.01)
    await anext(deltas)

    await _update(sessions, changed, progress=40)
    second = await anext(deltas)
    assert_that([(s.id, s.progress) for s in second]).is_equal_to([(changed, 40)])

    await _update(sessions, changed, progress_note="halfway")
    third = await anext(deltas)
    assert_that([(s.id, s.progress_note) for s in third]).is_equal_to(
        [(changed, "halfway")]
    )

    await _update(sessions, changed, state=JobState.SUCCEEDED)
    fourth = await anext(deltas)
    assert_that([(s.id, s.state) for s in fourth]).is_equal_to(
        [(changed, JobState.SUCCEEDED)]
    )
    await deltas.aclose()


@pytest.mark.asyncio
async def test_s17_6_3_4_new_job_is_sent(sessions: Sessions) -> None:
    await _insert(sessions, JobState.RUNNING)
    deltas = job_deltas(sessions, interval=0.01)
    await anext(deltas)

    pending = await _insert(sessions, JobState.PENDING)
    assert_that([s.id for s in await anext(deltas)]).is_equal_to([pending])

    failed = await _insert(sessions, JobState.FAILED)
    assert_that([s.id for s in await anext(deltas)]).is_equal_to([failed])
    await deltas.aclose()


@pytest.mark.asyncio
async def test_s17_6_3_5_pruned_job_is_forgotten(sessions: Sessions) -> None:
    job_id = await _insert(sessions, JobState.RUNNING)
    deltas = job_deltas(sessions, interval=0.01)
    await anext(deltas)

    async with sessions() as session:
        await session.execute(delete(Job).where(Job.id == job_id))
        await session.commit()
    assert_that(await anext(deltas)).is_empty()

    await _insert(sessions, JobState.RUNNING, job_id=job_id)
    assert_that([s.id for s in await anext(deltas)]).is_equal_to([job_id])
    await deltas.aclose()


@pytest.mark.asyncio
async def test_s17_6_3_6_empty_table(sessions: Sessions) -> None:
    deltas = job_deltas(sessions, interval=0.01)
    assert_that(await anext(deltas)).is_empty()
    await deltas.aclose()


@pytest.mark.asyncio
async def test_s17_6_3_7_invalid_interval(sessions: Sessions) -> None:
    with pytest.raises(ValueError, match="interval"):
        await anext(job_deltas(sessions, interval=0))


@pytest.mark.asyncio
async def test_s17_6_3_8_feeds_sse_response(sessions: Sessions) -> None:
    first_id = await _insert(sessions, JobState.RUNNING, age=30)
    second_id = await _insert(sessions, JobState.PENDING, age=20)
    await _insert(sessions, JobState.SUCCEEDED, age=10)

    def frame(job_id: str, progress: int) -> ServerSentEvent:
        return ServerSentEvent(
            data=json.dumps({"id": job_id, "progress": progress}), event="job"
        )

    async def frames() -> AsyncIterator[ServerSentEvent]:
        ticks = 0
        async for snapshots in job_deltas(sessions, interval=0.01):
            for snapshot in snapshots:
                yield frame(snapshot.id, snapshot.progress)
            ticks += 1
            if ticks == 3:
                return
            if ticks == 1:
                await _update(sessions, first_id, progress=55)

    app = FastAPI()

    @app.get("/events")
    async def events():
        return sse_response(frames(), ping=None)

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.get("/events")

    payloads = [
        json.loads(line.removeprefix("data:").strip())
        for line in response.text.splitlines()
        if line.startswith("data:")
    ]
    assert_that(payloads).is_equal_to(
        [
            {"id": first_id, "progress": 0},
            {"id": second_id, "progress": 0},
            {"id": first_id, "progress": 55},
        ]
    )


def _sql_records(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    return [record for record in caplog.records if record.name == "rn_forge.sql"]


@pytest.mark.asyncio
async def test_an_idle_stream_logs_no_statement(
    sessions: Sessions, caplog: pytest.LogCaptureFixture
) -> None:
    await _insert(sessions, JobState.RUNNING)
    caplog.set_level(logging.DEBUG, logger="rn_forge.sql")
    deltas = job_deltas(sessions, interval=0.01)
    for _ in range(3):
        await anext(deltas)
    await deltas.aclose()

    assert_that(_sql_records(caplog)).is_empty()


@pytest.mark.asyncio
async def test_a_statement_between_two_ticks_is_logged(
    sessions: Sessions, caplog: pytest.LogCaptureFixture
) -> None:
    job_id = await _insert(sessions, JobState.RUNNING)
    caplog.set_level(logging.DEBUG, logger="rn_forge.sql")
    deltas = job_deltas(sessions, interval=0.01)
    await anext(deltas)
    await _update(sessions, job_id, progress=40)
    await anext(deltas)
    await deltas.aclose()

    [record] = _sql_records(caplog)
    assert_that(record.__dict__["statement"]).starts_with("UPDATE job")
