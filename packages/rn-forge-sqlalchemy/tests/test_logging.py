import asyncio
import logging
import os
import threading
import time
from collections.abc import AsyncIterator, Iterator
from typing import Any

import pytest
import pytest_asyncio
from assertpy import assert_that
from rn_forge.commons.logging import LogOptions
from rn_forge.sqlalchemy import (
    create_postgres_engine,
    create_sqlite_engine,
    log_sql,
    quiet_sql,
)
from sqlalchemy import create_engine, event, text
from sqlalchemy.exc import IntegrityError, StatementError
from sqlalchemy.ext.asyncio import AsyncEngine

POSTGRES_DSN = "RN_FORGE_TEST_POSTGRES_DSN"

_SECRET = "ada@example.com"
_INSERT = text("INSERT INTO probe VALUES (:email)")


@pytest.fixture(autouse=True)
def _restore_level() -> Iterator[None]:
    logger = logging.getLogger("rn_forge.sql")
    level = logger.level
    yield
    logger.setLevel(level)


@pytest.fixture
def options(monkeypatch):
    def set_options(**kwargs: Any) -> None:
        monkeypatch.setattr(
            "rn_forge.commons.logging.options._current", LogOptions(**kwargs)
        )

    set_options()
    return set_options


class _Nap:
    """A SQL function that sleeps and says when it has started."""

    def __init__(self) -> None:
        self.started = threading.Event()
        self.seconds = 0.05

    def __call__(self, value: Any) -> Any:
        self.started.set()
        time.sleep(self.seconds)
        return value


@pytest.fixture
def nap() -> _Nap:
    return _Nap()


@pytest_asyncio.fixture
async def engine(nap: _Nap) -> AsyncIterator[AsyncEngine]:
    engine = create_sqlite_engine(":memory:")

    @event.listens_for(engine.sync_engine, "connect")
    def _register(dbapi_connection: Any, _record: Any) -> None:
        dbapi_connection.create_function("nap", 1, nap)

    async with engine.begin() as connection:
        await connection.execute(text("CREATE TABLE probe (email TEXT UNIQUE)"))
    yield engine
    await engine.dispose()


def _records(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    return [record for record in caplog.records if record.name == "rn_forge.sql"]


def _messages(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [record.getMessage() for record in _records(caplog)]


async def _run(engine: AsyncEngine, statement: str, **parameters: Any) -> None:
    async with engine.connect() as connection:
        await connection.execute(text(statement), parameters)


def _errors_seen(engine: AsyncEngine) -> list[BaseException]:
    seen: list[BaseException] = []

    @event.listens_for(engine.sync_engine, "handle_error")
    def _record(context: Any) -> None:
        seen.append(context.original_exception)

    return seen


@pytest.mark.unit
@pytest.mark.asyncio
async def test_a_statement_logs_at_debug(engine, options, caplog) -> None:
    caplog.set_level(logging.DEBUG, logger="rn_forge.sql")

    async with engine.connect() as connection:
        await connection.execute(_INSERT, {"email": _SECRET})
        await connection.execute(text("SELECT email FROM probe"))

    insert, select = _records(caplog)
    assert_that(_messages(caplog)).is_equal_to(["sql.statement", "sql.statement"])
    assert_that(insert.levelno).is_equal_to(logging.DEBUG)
    assert_that(insert.__dict__["statement"]).is_equal_to(
        "INSERT INTO probe VALUES (?)"
    )
    assert_that(insert.__dict__["duration_ms"]).is_instance_of(float)
    assert_that(insert.__dict__["row_count"]).is_equal_to(1)
    assert_that(select.__dict__).does_not_contain_key("row_count")


@pytest.mark.unit
@pytest.mark.asyncio
@pytest.mark.parametrize("level", [logging.INFO, logging.DEBUG])
async def test_a_slow_statement_warns_in_place_of_the_debug_line(
    engine, options, caplog, level
) -> None:
    options(slow_ms=10)
    caplog.set_level(level, logger="rn_forge.sql")

    await _run(engine, "SELECT nap(1)")

    assert_that(_messages(caplog)).is_equal_to(["sql.slow"])
    assert_that(_records(caplog)[0].levelno).is_equal_to(logging.WARNING)
    assert_that(_records(caplog)[0].__dict__["duration_ms"]).is_greater_than(10)


@pytest.mark.unit
@pytest.mark.asyncio
async def test_nothing_is_logged_at_info(engine, options, caplog) -> None:
    caplog.set_level(logging.INFO, logger="rn_forge.sql")

    await _run(engine, "SELECT 1")

    assert_that(_records(caplog)).is_empty()


@pytest.mark.unit
@pytest.mark.asyncio
async def test_slow_ms_zero_turns_the_check_off(engine, options, caplog) -> None:
    options(slow_ms=0)
    caplog.set_level(logging.INFO, logger="rn_forge.sql")

    await _run(engine, "SELECT nap(1)")

    assert_that(_records(caplog)).is_empty()


@pytest.mark.unit
@pytest.mark.asyncio
async def test_a_failed_statement_warns_and_propagates(engine, options, caplog) -> None:
    caplog.set_level(logging.INFO, logger="rn_forge.sql")

    async with engine.connect() as connection:
        await connection.execute(_INSERT, {"email": _SECRET})
        with pytest.raises(IntegrityError):
            await connection.execute(_INSERT, {"email": _SECRET})

    (record,) = _records(caplog)
    assert_that(record.getMessage()).is_equal_to("sql.failed")
    assert_that(record.levelno).is_equal_to(logging.WARNING)
    assert_that(record.__dict__["statement"]).is_equal_to(
        "INSERT INTO probe VALUES (?)"
    )
    assert_that(record.__dict__["error"]).is_equal_to("IntegrityError")
    assert_that(record.__dict__["duration_ms"]).is_instance_of(float)
    assert_that(record.__dict__).does_not_contain_key("row_count")


@pytest.mark.unit
@pytest.mark.asyncio
async def test_a_failed_reconnect_warns_without_a_duration(
    engine, options, caplog
) -> None:
    caplog.set_level(logging.INFO, logger="rn_forge.sql")

    def _refuse(*_: Any) -> None:
        raise ConnectionRefusedError

    async with engine.connect() as connection:
        await connection.invalidate()
        event.listen(engine.sync_engine, "do_connect", _refuse)
        with pytest.raises(StatementError):
            await connection.execute(text("SELECT 1"))

    (record,) = _records(caplog)
    assert_that(record.__dict__["error"]).is_equal_to("ConnectionRefusedError")
    assert_that(record.__dict__).does_not_contain_key("duration_ms")


@pytest.mark.unit
@pytest.mark.asyncio
@pytest.mark.parametrize("enabled", [False, True])
@pytest.mark.parametrize("name", ["sql.statement", "sql.slow", "sql.failed"])
async def test_values_are_logged_only_on_request(
    engine, options, caplog, name, enabled
) -> None:
    async with engine.begin() as connection:
        await connection.execute(_INSERT, {"email": _SECRET})
    options(sql_parameters=enabled, slow_ms=10 if name == "sql.slow" else 0)
    caplog.set_level(logging.DEBUG, logger="rn_forge.sql")
    caplog.clear()

    if name == "sql.failed":
        with pytest.raises(IntegrityError):
            await _run(engine, "INSERT INTO probe VALUES (:email)", email=_SECRET)
    else:
        function = "nap" if name == "sql.slow" else "lower"
        await _run(engine, f"SELECT {function}(:email)", email=_SECRET)

    (record,) = _records(caplog)
    assert_that(record.getMessage()).is_equal_to(name)
    if enabled:
        assert_that(record.__dict__["parameters"]).is_equal_to((_SECRET,))
    else:
        assert_that(record.__dict__).does_not_contain_key("parameters")
        assert_that(str(record.__dict__)).does_not_contain(_SECRET)


@pytest.mark.unit
@pytest.mark.asyncio
async def test_a_cancelled_statement_logs_nothing(engine, options, caplog, nap) -> None:
    caplog.set_level(logging.DEBUG, logger="rn_forge.sql")
    nap.seconds = 0.5
    errors = _errors_seen(engine)

    async with engine.connect() as connection:
        caplog.clear()
        task = asyncio.create_task(connection.execute(text("SELECT nap(1)")))
        await asyncio.to_thread(nap.started.wait, 5)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    assert_that(errors).is_length(1)
    assert_that(errors[0]).is_instance_of(asyncio.CancelledError)
    assert_that(_records(caplog)).is_empty()


@pytest.mark.unit
@pytest.mark.asyncio
async def test_log_sql_twice_logs_once(engine, options, caplog) -> None:
    log_sql(engine)
    log_sql(engine.sync_engine)
    caplog.set_level(logging.DEBUG, logger="rn_forge.sql")

    await _run(engine, "SELECT 1")

    assert_that(_messages(caplog)).is_equal_to(["sql.statement"])


@pytest.mark.unit
def test_log_sql_accepts_a_sync_engine(options, caplog) -> None:
    engine = create_engine("sqlite://")
    log_sql(engine)
    caplog.set_level(logging.DEBUG, logger="rn_forge.sql")

    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
    engine.dispose()

    assert_that(_messages(caplog)).is_equal_to(["sql.statement"])


@pytest.mark.unit
@pytest.mark.asyncio
async def test_an_off_logger_logs_nothing(engine, options, caplog) -> None:
    caplog.set_level(logging.CRITICAL + 1, logger="rn_forge.sql")

    with pytest.raises(IntegrityError):
        async with engine.connect() as connection:
            await connection.execute(_INSERT, {"email": _SECRET})
            await connection.execute(_INSERT, {"email": _SECRET})

    assert_that(_records(caplog)).is_empty()


@pytest.mark.unit
@pytest.mark.asyncio
async def test_quiet_sql_hides_only_ordinary_statements(
    engine, options, caplog
) -> None:
    options(slow_ms=10)
    caplog.set_level(logging.DEBUG, logger="rn_forge.sql")

    with quiet_sql():
        await _run(engine, "SELECT 1")
        assert_that(_records(caplog)).is_empty()
        await _run(engine, "SELECT nap(1)")
        with pytest.raises(IntegrityError):
            async with engine.connect() as connection:
                await connection.execute(_INSERT, {"email": _SECRET})
                await connection.execute(_INSERT, {"email": _SECRET})
    await _run(engine, "SELECT 1")

    assert_that(_messages(caplog)).is_equal_to(
        ["sql.slow", "sql.failed", "sql.statement"]
    )

    sync_engine = create_engine("sqlite://")
    log_sql(sync_engine)
    caplog.clear()
    with sync_engine.connect() as connection, quiet_sql():
        connection.execute(text("SELECT 1"))
    sync_engine.dispose()

    assert_that(_records(caplog)).is_empty()


@pytest.mark.unit
@pytest.mark.asyncio
async def test_quiet_sql_ends_after_an_exception_and_nests(
    engine, options, caplog
) -> None:
    caplog.set_level(logging.DEBUG, logger="rn_forge.sql")

    with pytest.raises(RuntimeError), quiet_sql():
        raise RuntimeError
    await _run(engine, "SELECT 1")
    with quiet_sql():
        with quiet_sql():
            await _run(engine, "SELECT 2")
        await _run(engine, "SELECT 3")
    await _run(engine, "SELECT 4")

    statements = [record.__dict__["statement"] for record in _records(caplog)]
    assert_that(statements).is_equal_to(["SELECT 1", "SELECT 4"])


@pytest.mark.unit
@pytest.mark.asyncio
async def test_quiet_sql_does_not_reach_another_task(engine, options, caplog) -> None:
    caplog.set_level(logging.DEBUG, logger="rn_forge.sql")
    entered = asyncio.Event()
    ran = asyncio.Event()

    async def quiet() -> None:
        with quiet_sql():
            entered.set()
            await ran.wait()
            await _run(engine, "SELECT 'quiet'")

    async def loud() -> None:
        await entered.wait()
        await _run(engine, "SELECT 'loud'")
        ran.set()

    await asyncio.wait_for(asyncio.gather(quiet(), loud()), timeout=2)

    statements = [record.__dict__["statement"] for record in _records(caplog)]
    assert_that(statements).is_equal_to(["SELECT 'loud'"])


@pytest.mark.asyncio
@pytest.mark.postgres
async def test_postgres_statements_are_logged(options, caplog) -> None:
    dsn = os.environ.get(POSTGRES_DSN)
    if not dsn:
        pytest.skip(f"{POSTGRES_DSN} is not set")
    engine = create_postgres_engine(dsn)
    errors = _errors_seen(engine)
    try:
        async with engine.connect() as connection:
            await connection.execute(
                text("CREATE TEMPORARY TABLE probe (email TEXT UNIQUE)")
            )
            await connection.execute(_INSERT, {"email": _SECRET})
            caplog.set_level(logging.DEBUG, logger="rn_forge.sql")

            await connection.execute(text("SELECT email FROM probe"))
            with pytest.raises(IntegrityError):
                await connection.execute(_INSERT, {"email": _SECRET})

        select, failed = _records(caplog)
        assert_that(select.getMessage()).is_equal_to("sql.statement")
        assert_that(select.__dict__["row_count"]).is_equal_to(1)
        assert_that(failed.getMessage()).is_equal_to("sql.failed")
        assert_that(failed.__dict__["error"]).is_equal_to("UniqueViolationError")

        async with engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
            caplog.clear()
            task = asyncio.create_task(connection.execute(text("SELECT pg_sleep(5)")))
            await asyncio.sleep(0.3)
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task

        assert_that(errors[-1]).is_instance_of(asyncio.CancelledError)
        assert_that(_records(caplog)).is_empty()
    finally:
        await engine.dispose()
