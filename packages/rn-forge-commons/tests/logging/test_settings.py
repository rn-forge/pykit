"""Tests for rn_forge.commons.logging.settings and options."""

from __future__ import annotations

import json
import logging
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest
from pydantic_settings import SettingsConfigDict
from rn_forge.commons.lang.settings import SettingsError
from rn_forge.commons.logging import AppLogger, LogOptions, log_options
from rn_forge.commons.logging import options as options_module
from rn_forge.commons.logging.settings import LogSettings

_LEVELS = {
    "TRACE": AppLogger.TRACE,
    "SPAM": AppLogger.SPAM,
    "DEBUG": AppLogger.DEBUG,
    "VERBOSE": AppLogger.VERBOSE,
    "INFO": AppLogger.INFO,
    "NOTICE": AppLogger.NOTICE,
    "WARNING": AppLogger.WARNING,
    "SUCCESS": AppLogger.SUCCESS,
    "ERROR": AppLogger.ERROR,
    "CRITICAL": AppLogger.CRITICAL,
    "OFF": AppLogger.CRITICAL + 1,
}
_TOUCHED = (
    "rn_forge.sql",
    "rn_forge.http",
    "rn_forge.jobs",
    "rn_forge.actor",
    "rn_forge.process",
    "rn_forge.client",
    "httpx",
    "stamina",
    "uvicorn",
)
_TRACE_ID = "00000000000000000000000000000123"
_FIELDS = {
    "url.path": "/a",
    "duration_ms": 1.5,
    "note": "two words\nhere",
    "color_message": "coloured",
}


class AppSettings(LogSettings):
    model_config = SettingsConfigDict(env_prefix="APP_")


@pytest.fixture(autouse=True)
def restore_logging(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    root = logging.getLogger()
    handlers, root_level = root.handlers[:], root.level
    factory = logging.getLogRecordFactory()
    loggers = [logging.getLogger(name) for name in _TOUCHED]
    states = [(lg.level, lg.handlers[:], lg.propagate) for lg in loggers]
    monkeypatch.setattr(AppLogger, "_configured", False)
    monkeypatch.setattr(AppLogger, "_root_configured", False)
    monkeypatch.setattr(AppLogger, "_rich_tracebacks_installed", False)
    monkeypatch.setattr(sys, "excepthook", sys.excepthook)
    monkeypatch.setattr(options_module, "_current", LogOptions())
    yield
    _uninstrument()
    logging.setLogRecordFactory(factory)
    root.handlers[:] = handlers
    root.setLevel(root_level)
    for logger, (level, own, propagate) in zip(loggers, states, strict=True):
        logger.setLevel(level)
        logger.handlers[:] = own
        logger.propagate = propagate


def _uninstrument() -> None:
    try:
        from opentelemetry.instrumentation.logging import LoggingInstrumentor
    except ImportError:
        return
    instrumentor = LoggingInstrumentor()
    if instrumentor.is_instrumented_by_opentelemetry:
        instrumentor.uninstrument()


def _initialize(environ: dict[str, str], **kwargs: Any) -> None:
    AppSettings.load(environ).initialize_logging("app", **kwargs)


def _log_failure() -> None:
    try:
        raise ValueError("boom")
    except ValueError:
        logging.getLogger("app.text").exception("failed", extra=_FIELDS)


def test_an_area_can_be_more_verbose_than_the_application(
    capsys: pytest.CaptureFixture[str],
) -> None:
    _initialize({"APP_LOG_LEVEL": "WARNING", "APP_LOG_SQL": "debug"})

    logging.getLogger("rn_forge.sql").debug("from-sql")
    logging.getLogger("app.other").info("from-other")

    output = capsys.readouterr().err
    assert "from-sql" in output
    assert "from-other" not in output


def test_off_silences_an_area(capsys: pytest.CaptureFixture[str]) -> None:
    _initialize({"APP_LOG_HTTP": "OFF"})

    logging.getLogger("rn_forge.http").error("http-error")
    logging.getLogger("rn_forge.http").critical("http-critical")
    logging.getLogger("app.other").error("other-error")

    output = capsys.readouterr().err
    assert "other-error" in output
    assert "http-error" not in output
    assert "http-critical" not in output


@pytest.mark.parametrize("name", [*_LEVELS, *(name.lower() for name in _LEVELS)])
def test_every_level_name_is_accepted(name: str) -> None:
    settings = AppSettings.load({"APP_LOG_LEVEL": name, "APP_LOG_SQL": name})

    assert settings.log_level == settings.log_sql == _LEVELS[name.upper()]


def test_an_int_level_is_accepted_in_code() -> None:
    assert AppSettings(log_level=7, log_http=8).log_level == 7


@pytest.mark.parametrize(
    ("variable", "value"),
    [
        ("APP_LOG_LEVEL", "LOUD"),
        ("APP_LOG_LEVEL", "10"),
        ("APP_LOG_SQL", "LOUD"),
        ("APP_LOG_FORMAT", "xml"),
        ("APP_LOG_SLOW_MS", "-1"),
    ],
)
def test_an_invalid_value_names_its_variable(variable: str, value: str) -> None:
    with pytest.raises(SettingsError) as raised:
        AppSettings.load({variable: value})

    assert raised.value.variables == (variable,)


def test_json_output_has_the_fields_as_keys(
    capsys: pytest.CaptureFixture[str],
) -> None:
    _initialize({"APP_LOG_FORMAT": "json"})

    logging.getLogger("app.json").info("request", extra=_FIELDS)

    lines = [json.loads(line) for line in capsys.readouterr().err.splitlines()]
    record = next(line for line in lines if line["message"] == "request")
    assert record["url.path"] == "/a"
    assert record["duration_ms"] == 1.5
    assert "color_message" not in record


@pytest.mark.parametrize("output", ["plain", "rich", "file"])
def test_text_output_appends_the_fields(
    output: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("COLUMNS", "400")
    monkeypatch.delenv("FORCE_COLOR", raising=False)
    monkeypatch.delenv("TTY_COMPATIBLE", raising=False)
    log_file = tmp_path / "app.log"
    rich = output == "rich"
    _initialize(
        {},
        enable_color=rich,
        isatty=rich,
        file=str(log_file) if output == "file" else None,
    )

    _log_failure()

    text = log_file.read_text() if output == "file" else capsys.readouterr().err
    line = next(line for line in text.splitlines() if "failed" in line)
    assert "failed url.path=/a duration_ms=1.5" in line
    assert 'note="two words\\nhere"' in line
    assert "service=" not in line
    assert "color_message" not in line
    assert text.index(line) < text.index("Traceback")


def test_a_redacted_field_stays_redacted_in_text(
    capsys: pytest.CaptureFixture[str],
) -> None:
    _initialize({})

    logging.getLogger("app.redact").info("login", extra={"password": "hunter2"})

    output = capsys.readouterr().err
    assert "password=[redacted]" in output
    assert "hunter2" not in output


@pytest.mark.parametrize("log_format", ["text", "json"])
def test_a_record_carries_the_trace_id(
    log_format: str, capsys: pytest.CaptureFixture[str]
) -> None:
    pytest.importorskip("opentelemetry.instrumentation.logging")
    from opentelemetry.trace import (
        NonRecordingSpan,
        SpanContext,
        TraceFlags,
        use_span,
    )

    _initialize({"APP_LOG_FORMAT": log_format})
    span = NonRecordingSpan(SpanContext(0x123, 0x456, False, TraceFlags(1)))

    with use_span(span):
        logging.getLogger("app.trace").info("traced")

    assert _TRACE_ID in capsys.readouterr().err


def test_options_have_defaults_and_then_the_loaded_values() -> None:
    def read() -> LogOptions:
        return log_options()

    assert read() == LogOptions(
        http_bodies=False, sql_parameters=False, slow_ms=500, hung_seconds=30
    )

    _initialize(
        {
            "APP_LOG_HTTP_BODIES": "true",
            "APP_LOG_SQL_PARAMETERS": "yes",
            "APP_LOG_SLOW_MS": "5",
            "APP_LOG_HUNG_SECONDS": "1.5",
        }
    )

    assert read() == LogOptions(
        http_bodies=True, sql_parameters=True, slow_ms=5, hung_seconds=1.5
    )


def test_a_second_call_changes_nothing() -> None:
    _initialize({"APP_LOG_LEVEL": "WARNING", "APP_LOG_SLOW_MS": "1"})
    second = {"APP_LOG_LEVEL": "DEBUG", "APP_LOG_SLOW_MS": "2"}

    _initialize(second)

    assert logging.getLogger().level == logging.WARNING
    assert log_options().slow_ms == 1

    _initialize(second, force_reconfigure=True)

    assert logging.getLogger().level == logging.DEBUG
    assert log_options().slow_ms == 2


@pytest.mark.parametrize(
    ("kwargs", "lines"),
    [({}, 0), ({"update_loggers": {"httpx": logging.INFO}}, 1)],
)
def test_httpx_is_quiet_unless_asked(
    kwargs: dict[str, Any], lines: int, capsys: pytest.CaptureFixture[str]
) -> None:
    _initialize({}, **kwargs)
    transport = httpx.MockTransport(lambda _: httpx.Response(200))

    with httpx.Client(transport=transport) as client:
        client.get("http://example.test/path")

    assert capsys.readouterr().err.count("HTTP Request") == lines


@pytest.mark.parametrize(
    ("level", "kwargs", "expected"),
    [
        ("INFO", {}, logging.ERROR),
        ("OFF", {}, logging.CRITICAL + 1),
        ("INFO", {"update_loggers": {"stamina": logging.INFO}}, logging.INFO),
    ],
)
def test_stamina_is_quiet_by_default(
    level: str, kwargs: dict[str, Any], expected: int
) -> None:
    _initialize({"APP_LOG_LEVEL": level}, **kwargs)

    assert logging.getLogger("stamina").level == expected


def test_an_explicit_argument_wins() -> None:
    AppSettings.load({"APP_LOG_LEVEL": "WARNING"}).initialize_logging(
        "x", level=logging.DEBUG
    )

    assert logging.getLogger().level == logging.DEBUG


@pytest.mark.parametrize("level", ["ERROR", "OFF"])
def test_httpx_is_never_louder_than_the_application(
    level: str, capsys: pytest.CaptureFixture[str]
) -> None:
    _initialize({"APP_LOG_LEVEL": level})

    logging.getLogger("httpx").warning("from-httpx")

    assert "from-httpx" not in capsys.readouterr().err


@pytest.mark.parametrize(
    ("environ", "kwargs", "stream"),
    [
        ({"APP_LOG_STREAM": "stdout"}, {}, "stdout"),
        ({}, {}, "stderr"),
        ({"APP_LOG_STREAM": "stdout"}, {"stream": "stderr"}, "stderr"),
    ],
    ids=["setting", "unset", "argument"],
)
def test_log_stream_chooses_the_console_stream(
    environ: dict[str, str],
    kwargs: dict[str, Any],
    stream: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _initialize(environ, **kwargs)

    logging.getLogger("app.stream").info("chosenline")

    captured = capsys.readouterr()
    output = {"stdout": captured.out, "stderr": captured.err}
    assert "chosenline" in output.pop(stream)
    assert "chosenline" not in output.popitem()[1]


def test_an_unknown_stream_names_the_variable() -> None:
    with pytest.raises(SettingsError, match="APP_LOG_STREAM"):
        AppSettings.load({"APP_LOG_STREAM": "nowhere"})
