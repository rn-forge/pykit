"""Tests for rn_forge.commons.runtime.jobs."""

import asyncio
import gc
import json
import logging
import time
from collections.abc import Iterator
from pathlib import Path

import pytest
from rn_forge.commons.logging import AppLogger
from rn_forge.commons.runtime.jobs import CancelToken, JobCancelled, JobRunner


async def _settle() -> None:
    for _ in range(5):
        await asyncio.sleep(0)


@pytest.mark.asyncio
async def test_s17_6_4_1_concurrency_cap() -> None:
    runner = JobRunner(max_workers=2)
    gate = asyncio.Event()
    active = 0
    peak = 0
    ran: list[int] = []

    def make(n: int):
        async def job(_token: CancelToken) -> None:
            nonlocal active, peak
            active += 1
            peak = max(peak, active)
            ran.append(n)
            await gate.wait()
            active -= 1

        return job

    for n in range(5):
        runner.start(f"j{n}", make(n))
    await _settle()
    assert peak == 2
    gate.set()
    while len(ran) < 5:
        await asyncio.sleep(0)
    await runner.close()
    assert sorted(ran) == [0, 1, 2, 3, 4]
    assert peak == 2


@pytest.mark.asyncio
async def test_s17_6_4_2_running_lists_slot_holders() -> None:
    runner = JobRunner(max_workers=1)
    gate = asyncio.Event()

    async def job(_token: CancelToken) -> None:
        await gate.wait()

    runner.start("first", job)
    runner.start("second", job)
    await _settle()
    assert runner.running() == frozenset({"first"})
    gate.set()
    await runner.close()


@pytest.mark.asyncio
async def test_s17_6_4_3_checkpoint_raises_after_cancel() -> None:
    runner = JobRunner()
    ended = asyncio.Event()
    cancelled = False

    async def loop(token: CancelToken) -> None:
        nonlocal cancelled
        try:
            while True:
                token.checkpoint()
                await asyncio.sleep(0)
        except JobCancelled:
            cancelled = True
            raise
        finally:
            ended.set()

    runner.start("loop", loop)
    await _settle()
    assert runner.cancel("loop") is True
    await asyncio.wait_for(ended.wait(), 1)
    assert cancelled

    after = asyncio.Event()

    async def next_job(_token: CancelToken) -> None:
        after.set()

    runner.start("after", next_job)
    await asyncio.wait_for(after.wait(), 1)
    await runner.close()


@pytest.mark.asyncio
async def test_s17_6_4_4_cancel_waiting_job_never_runs() -> None:
    runner = JobRunner(max_workers=1)
    gate = asyncio.Event()
    second_called = False

    async def first(_token: CancelToken) -> None:
        await gate.wait()

    async def second(_token: CancelToken) -> None:
        nonlocal second_called
        second_called = True

    runner.start("first", first)
    runner.start("second", second)
    await _settle()
    assert runner.cancel("second") is True
    gate.set()
    await runner.close()
    assert not second_called


@pytest.mark.asyncio
async def test_always_call_runs_a_job_cancelled_while_it_waited() -> None:
    runner = JobRunner(max_workers=1)
    gate = asyncio.Event()
    requested: list[bool] = []

    async def first(_token: CancelToken) -> None:
        await gate.wait()

    async def second(token: CancelToken) -> None:
        requested.append(token.requested)

    runner.start("first", first)
    runner.start("second", second, always_call=True)
    await _settle()
    assert runner.cancel("second") is True
    gate.set()
    await runner.close()
    assert requested == [True]


@pytest.mark.asyncio
async def test_s17_6_4_5_cancel_unknown_or_finished() -> None:
    runner = JobRunner()

    async def job(_token: CancelToken) -> None:
        return None

    assert runner.cancel("nope") is False
    runner.start("done", job)
    await _settle()
    assert runner.cancel("done") is False
    await runner.close()


@pytest.mark.asyncio
async def test_s17_6_4_6_failure_logged_runner_continues(
    caplog: pytest.LogCaptureFixture,
) -> None:
    runner = JobRunner()
    ran = asyncio.Event()

    async def bad(_token: CancelToken) -> None:
        raise RuntimeError("boom")

    async def good(_token: CancelToken) -> None:
        ran.set()

    with caplog.at_level(logging.ERROR):
        runner.start("bad-job", bad)
        await _settle()
    assert any(
        "bad-job" in r.getMessage() and r.exc_info is not None for r in caplog.records
    )
    runner.start("good", good)
    await asyncio.wait_for(ran.wait(), 1)
    await runner.close()


@pytest.mark.asyncio
async def test_s17_6_4_7_duplicate_live_id() -> None:
    runner = JobRunner()
    gate = asyncio.Event()

    async def job(_token: CancelToken) -> None:
        await gate.wait()

    runner.start("a", job)
    with pytest.raises(ValueError, match="a"):
        runner.start("a", job)
    gate.set()
    await _settle()
    runner.start("a", job)
    await runner.close()


@pytest.mark.asyncio
async def test_s17_6_4_8_close_within_grace() -> None:
    runner = JobRunner(shutdown_grace=0.1)
    cooperative_ended: list[str] = []
    stubborn_started = asyncio.Event()
    hold = asyncio.Event()

    async def cooperative(token: CancelToken) -> None:
        try:
            while True:
                token.checkpoint()
                await asyncio.sleep(0.005)
        except JobCancelled:
            cooperative_ended.append("coop")
            raise

    async def stubborn(_token: CancelToken) -> None:
        stubborn_started.set()
        await hold.wait()

    runner.start("coop", cooperative)
    runner.start("stubborn", stubborn)
    await stubborn_started.wait()
    started = time.monotonic()
    leftover = await runner.close()
    assert time.monotonic() - started < 1
    assert leftover == frozenset({"stubborn"})
    assert cooperative_ended == ["coop"]


@pytest.mark.asyncio
async def test_s17_6_4_9_start_after_close() -> None:
    runner = JobRunner()
    await runner.close()

    async def job(_token: CancelToken) -> None:
        return None

    with pytest.raises(RuntimeError):
        runner.start("x", job)


@pytest.mark.asyncio
async def test_s17_6_4_10_task_reference_kept() -> None:
    runner = JobRunner()
    gate = asyncio.Event()
    done = asyncio.Event()

    async def job(_token: CancelToken) -> None:
        await gate.wait()
        done.set()

    runner.start("kept", job)
    gc.collect()
    await _settle()
    gate.set()
    await asyncio.wait_for(done.wait(), 1)
    await runner.close()


def test_s17_6_4_11_invalid_arguments() -> None:
    with pytest.raises(ValueError, match="max_workers"):
        JobRunner(max_workers=0)
    with pytest.raises(ValueError, match="shutdown_grace"):
        JobRunner(shutdown_grace=-1)


def test_s17_6_4_token_request_is_idempotent() -> None:
    token = CancelToken()
    assert token.requested is False
    assert token.checkpoint() is None
    token.request()
    token.request()
    assert token.requested is True
    with pytest.raises(JobCancelled):
        token.checkpoint()


@pytest.mark.asyncio
async def test_the_runner_logs_on_the_jobs_logger(
    caplog: pytest.LogCaptureFixture,
) -> None:
    runner = JobRunner()

    async def bad(_token: CancelToken) -> None:
        raise RuntimeError("boom")

    with caplog.at_level(logging.ERROR, logger="rn_forge.jobs"):
        runner.start("bad-job", bad)
        await _settle()
    await runner.close()

    assert [r.name for r in caplog.records if "bad-job" in r.getMessage()] == [
        "rn_forge.jobs"
    ]


@pytest.fixture
def restore_logging() -> Iterator[None]:
    root = logging.getLogger()
    handlers, level = root.handlers[:], root.level
    yield
    for handler in root.handlers:
        handler.close()
    root.handlers[:] = handlers
    root.setLevel(level)
    AppLogger._configured = False  # pyright: ignore[reportPrivateUsage]


@pytest.mark.asyncio
@pytest.mark.usefixtures("restore_logging")
@pytest.mark.parametrize("use_json", [False, True], ids=["text", "json"])
async def test_every_line_of_a_job_has_its_id(tmp_path: Path, use_json: bool) -> None:
    log_file = tmp_path / "jobs.log"
    AppLogger.initialize(
        root_logger_name="test",
        level=logging.INFO,
        file=str(log_file),
        isatty=False,
        use_json=use_json,
        append_fields=True,
        force_reconfigure=True,
    )
    app = AppLogger.get_logger("test.app")
    plain = logging.getLogger("third_party")
    barrier = asyncio.Barrier(2)

    def make(name: str):
        async def job(_token: CancelToken) -> None:
            await barrier.wait()
            app.info(f"app-{name}")
            plain.info(f"plain-{name}")
            await asyncio.to_thread(plain.info, f"thread-{name}")

        return job

    runner = JobRunner(max_workers=2)
    runner.start("job-one", make("one"))
    runner.start("job-two", make("two"))
    await asyncio.sleep(0.05)
    await runner.close()
    app.info("after-the-jobs")

    lines = log_file.read_text().splitlines()

    def job_id_of(marker: str) -> str | None:
        [line] = [line for line in lines if marker in line]
        if use_json:
            return json.loads(line).get("job_id")
        _, found, rest = line.partition("job_id=")
        return rest.split()[0] if found else None

    for name in ("one", "two"):
        for kind in ("app", "plain", "thread"):
            assert job_id_of(f"{kind}-{name}") == f"job-{name}"
    assert job_id_of("after-the-jobs") is None
