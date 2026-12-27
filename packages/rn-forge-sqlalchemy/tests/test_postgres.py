import logging
import os
import sys
from collections.abc import AsyncIterator, Callable
from typing import Any

import pytest
import pytest_asyncio
from assertpy import assert_that
from rn_forge.commons.logging import AppLogger
from rn_forge.sqlalchemy import create_postgres_engine
from sqlalchemy import event, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine

POSTGRES_DSN = "RN_FORGE_TEST_POSTGRES_DSN"

_URL = "postgresql://u:p@localhost/db"


class _Stop(Exception):
    pass


@pytest_asyncio.fixture
async def make_engine() -> AsyncIterator[Callable[..., AsyncEngine]]:
    engines: list[AsyncEngine] = []

    def make(url: Any = _URL, **kwargs: Any) -> AsyncEngine:
        engine = create_postgres_engine(url, **kwargs)
        engines.append(engine)
        return engine

    yield make
    for engine in engines:
        await engine.dispose()


async def _cparams(engine: AsyncEngine) -> dict[str, Any]:
    seen: dict[str, Any] = {}

    @event.listens_for(engine.sync_engine, "do_connect")
    def _record(_dialect: Any, _rec: Any, _cargs: Any, cparams: dict[str, Any]) -> None:
        seen.update(cparams)
        raise _Stop

    with pytest.raises(Exception):  # noqa: B017
        await engine.connect()
    return seen


@pytest.mark.unit
@pytest.mark.parametrize(
    "url", ["postgresql://u@h/d", "postgres://u@h/d", "postgresql+asyncpg://u@h/d"]
)
def test_create_postgres_engine_rewrites_accepted_schemes(make_engine, url) -> None:
    assert_that(make_engine(url).url.drivername).is_equal_to("postgresql+asyncpg")


@pytest.mark.unit
@pytest.mark.parametrize(
    ("url", "name"),
    [
        ("postgresql+psycopg://u@h/d", "postgresql+psycopg"),
        ("sqlite:///x.db", "sqlite"),
    ],
)
def test_create_postgres_engine_rejects_other_schemes(make_engine, url, name) -> None:
    assert_that(make_engine).raises(ValueError).when_called_with(url).contains(name)


@pytest.mark.unit
@pytest.mark.asyncio
async def test_create_postgres_engine_sets_utc_timezone_server_setting(
    make_engine,
) -> None:
    cparams = await _cparams(make_engine())

    assert_that(cparams["server_settings"]).is_equal_to({"timezone": "UTC"})


@pytest.mark.unit
@pytest.mark.asyncio
async def test_create_postgres_engine_adds_optional_server_settings_only_when_given(
    make_engine,
) -> None:
    engine = make_engine(application_name="svc", statement_timeout_ms=1500)

    cparams = await _cparams(engine)

    assert_that(cparams["server_settings"]).is_equal_to(
        {"timezone": "UTC", "application_name": "svc", "statement_timeout": "1500"}
    )


@pytest.mark.unit
def test_create_postgres_engine_passes_pool_arguments(make_engine) -> None:
    engine = make_engine(
        pool_size=3, max_overflow=7, pool_pre_ping=False, pool_recycle_s=60
    )
    pool: Any = engine.pool

    assert_that(pool.size()).is_equal_to(3)
    assert_that(pool._max_overflow).is_equal_to(7)
    assert_that(pool._pre_ping).is_false()
    assert_that(pool._recycle).is_equal_to(60)


@pytest.mark.unit
@pytest.mark.asyncio
@pytest.mark.parametrize("size", [0, 25])
async def test_create_postgres_engine_passes_prepared_statement_cache_size(
    make_engine, size
) -> None:
    cparams = await _cparams(make_engine(prepared_statement_cache_size=size))

    assert_that(cparams["prepared_statement_cache_size"]).is_equal_to(size)
    assert_that(cparams["statement_cache_size"]).is_equal_to(size)


@pytest.mark.unit
@pytest.mark.parametrize(
    "name",
    [
        "pool_size",
        "max_overflow",
        "pool_recycle_s",
        "prepared_statement_cache_size",
        "statement_timeout_ms",
    ],
)
def test_create_postgres_engine_rejects_negative_arguments(make_engine, name) -> None:
    assert_that(make_engine).raises(ValueError).when_called_with(
        _URL, **{name: -1}
    ).contains(name)


@pytest.mark.unit
def test_create_postgres_engine_without_asyncpg_names_the_extra(monkeypatch) -> None:
    monkeypatch.setitem(sys.modules, "asyncpg", None)

    assert_that(create_postgres_engine).raises(ImportError).when_called_with(
        "postgresql://u@h/d"
    ).contains("rn-forge-sqlalchemy[postgres]")


@pytest.mark.asyncio
@pytest.mark.postgres
async def test_create_postgres_engine_connection_reports_utc(make_engine) -> None:
    dsn = os.environ.get(POSTGRES_DSN)
    if not dsn:
        pytest.skip(f"{POSTGRES_DSN} is not set")
    engine = make_engine(dsn, application_name="rn-forge-test")

    async with engine.connect() as connection:
        tz = (await connection.execute(text("SHOW timezone"))).scalar_one()
        app = (
            await connection.execute(text("SELECT current_setting('application_name')"))
        ).scalar_one()

    assert_that(tz).is_equal_to("UTC")
    assert_that(app).is_equal_to("rn-forge-test")


@pytest.mark.unit
@pytest.mark.asyncio
async def test_postgres_engine_search_path_in_server_settings(make_engine) -> None:
    with_path = await _cparams(make_engine(search_path="s1"))
    without = await _cparams(make_engine())

    assert_that(with_path["server_settings"]["search_path"]).is_equal_to("s1")
    assert_that(without["server_settings"]).does_not_contain_key("search_path")


@pytest.mark.unit
def test_postgres_engine_rejects_empty_search_path(make_engine) -> None:
    assert_that(make_engine).raises(ValueError).when_called_with(
        _URL, search_path=""
    ).matches("search_path")


@pytest.mark.asyncio
@pytest.mark.postgres
async def test_postgres_engine_connection_uses_search_path(make_engine) -> None:
    dsn = os.environ.get(POSTGRES_DSN)
    if not dsn:
        pytest.skip(f"{POSTGRES_DSN} is not set")
    engine = make_engine(dsn, search_path="rn_forge_probe")

    async with engine.connect() as connection:
        path = (await connection.execute(text("SHOW search_path"))).scalar_one()

    assert_that(path).is_equal_to("rn_forge_probe")


@pytest.mark.unit
def test_an_engine_hides_parameters(make_engine) -> None:
    assert_that(make_engine().sync_engine.hide_parameters).is_true()


@pytest.mark.asyncio
@pytest.mark.postgres
async def test_a_unique_violation_is_logged_without_its_value(
    make_engine, monkeypatch, capsys
) -> None:
    dsn = os.environ.get(POSTGRES_DSN)
    if not dsn:
        pytest.skip(f"{POSTGRES_DSN} is not set")
    engine = make_engine(dsn)
    statement = text("INSERT INTO probe VALUES (:email)")
    # A variable, because the traceback prints the source line of the call.
    email = "ada@example.com"
    root = logging.getLogger()
    handlers, level = root.handlers[:], root.level
    monkeypatch.setattr(AppLogger, "_configured", AppLogger._configured)
    try:
        logger = AppLogger.initialize(
            root_logger_name="rn-forge-test",
            enable_color=False,
            force_reconfigure=True,
        )
        async with engine.connect() as connection:
            await connection.execute(
                text(
                    "CREATE TEMPORARY TABLE probe "
                    "(email TEXT CONSTRAINT probe_email_key UNIQUE)"
                )
            )
            await connection.execute(statement, {"email": email})
            try:
                await connection.execute(statement, {"email": email})
            except IntegrityError:
                logger.exception("insert failed")
        captured = capsys.readouterr()
    finally:
        root.handlers[:] = handlers
        root.setLevel(level)

    output = captured.out + captured.err
    assert_that(output).contains("probe_email_key")
    assert_that(output).does_not_contain(email)
