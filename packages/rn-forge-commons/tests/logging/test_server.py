"""Tests for rn_forge.commons.logging.server."""

from __future__ import annotations

import logging
import logging.config
from collections.abc import Iterator

import pytest
from assertpy import assert_that
from rn_forge.commons.logging import replace_server_access_log, server

pytestmark = pytest.mark.unit

_ACCESS_LOGGERS = ["uvicorn.access", "gunicorn.access"]
_LOGGERS = ["uvicorn", "uvicorn.error", *_ACCESS_LOGGERS]


class _Capture(logging.Handler):
    def __init__(self) -> None:
        super().__init__()
        self.records: list[logging.LogRecord] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.records.append(record)


@pytest.fixture(autouse=True)
def _restore(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    loggers = [logging.getLogger(name) for name in [*_LOGGERS, "rn_forge.http"]]
    saved = [
        (lg, list(lg.handlers), list(lg.filters), lg.level, lg.propagate)
        for lg in loggers
    ]
    for logger in loggers:
        logger.filters.clear()
    logging.getLogger("rn_forge.http").setLevel(logging.INFO)
    monkeypatch.setattr(server, "_installed", False)
    yield
    for logger, handlers, filters, level, propagate in saved:
        logger.handlers[:] = handlers
        logger.filters[:] = filters
        logger.setLevel(level)
        logger.propagate = propagate


def _configure() -> _Capture:
    capture = _Capture()
    logger_config = {"handlers": ["capture"], "level": "INFO", "propagate": False}
    logging.config.dictConfig(
        {
            "version": 1,
            "disable_existing_loggers": False,
            "handlers": {"capture": {"()": lambda: capture}},
            "loggers": {
                "uvicorn": logger_config,
                "uvicorn.error": {"level": "INFO"},
                **{name: logger_config for name in _ACCESS_LOGGERS},
            },
        }
    )
    return capture


@pytest.mark.parametrize("call_first", [True, False])
@pytest.mark.parametrize("name", _ACCESS_LOGGERS)
def test_the_access_line_is_dropped(name: str, call_first: bool) -> None:
    server.mark_middleware_installed()
    if call_first:
        replace_server_access_log()
    capture = _configure()
    if not call_first:
        replace_server_access_log()

    logging.getLogger(name).info("GET /x 200")

    assert_that(capture.records).is_empty()


@pytest.mark.parametrize(
    ("installed", "level", "call"),
    [
        (False, logging.INFO, True),
        (True, logging.WARNING, True),
        (True, logging.CRITICAL + 1, True),
        (True, logging.INFO, False),
    ],
    ids=["no-middleware", "warning", "off", "no-call"],
)
def test_the_access_line_stays(installed: bool, level: int, call: bool) -> None:
    capture = _configure()
    logging.getLogger("rn_forge.http").setLevel(level)
    if installed:
        server.mark_middleware_installed()
    if call:
        replace_server_access_log()

    logging.getLogger("uvicorn.access").info("GET /x 200")

    assert_that(capture.records).is_length(1)


def test_the_level_is_read_for_each_record() -> None:
    capture = _configure()
    server.mark_middleware_installed()
    replace_server_access_log()
    access = logging.getLogger("uvicorn.access")

    access.info("first")
    logging.getLogger("rn_forge.http").setLevel(logging.WARNING)
    access.info("second")

    assert_that([r.getMessage() for r in capture.records]).is_equal_to(["second"])


def test_a_logged_exception_is_dropped() -> None:
    capture = _configure()
    replace_server_access_log()
    error = logging.getLogger("uvicorn.error")
    logged, other = ValueError("logged"), ValueError("other")
    server.mark_exception_logged(logged)

    error.error("Exception in ASGI application", exc_info=logged)
    error.error("Exception in ASGI application", exc_info=other)
    error.error("no exception")

    assert_that([r.getMessage() for r in capture.records]).is_equal_to(
        ["Exception in ASGI application", "no exception"]
    )
    assert capture.records[0].exc_info is not None
    assert capture.records[0].exc_info[1] is other


def test_a_second_call_changes_nothing() -> None:
    replace_server_access_log()
    replace_server_access_log()

    for name in [*_ACCESS_LOGGERS, "uvicorn.error"]:
        assert_that(logging.getLogger(name).filters).is_length(1)
