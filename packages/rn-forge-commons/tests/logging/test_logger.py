"""Tests for rn_forge.commons.logging.logger."""

from __future__ import annotations

import builtins
import logging
import logging.config
import re
import subprocess
import sys
import types
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from typing import Any

import pytest
import rn_forge.commons.logging.logger as logging_module
from rich.logging import RichHandler
from rn_forge.commons import (
    AppLogger,
    LoggingConfig,
)
from rn_forge.commons.lang.reflection import ReflectUtils
from rn_forge.commons.logging.logger import (
    TRACE,
    BraceLogRecord,
    EnrichFilter,
    _enable_otel_log_correlation,
)
from rn_forge.commons.testing import raise_

# -- configuration helpers -------------------------------------------------


@pytest.fixture(autouse=True)
def restore_record_factory():
    saved = logging.getLogRecordFactory()
    yield
    logging.setLogRecordFactory(saved)


@pytest.fixture(autouse=True)
def reset_logger_state():
    AppLogger._configured = False
    yield
    AppLogger._configured = False
    logging.getLogger().handlers.clear()


def _configure(
    *,
    level: int = logging.INFO,
    fmt: str | None = None,
    enable_otel_correlation: bool = False,
) -> None:
    AppLogger._configured = False
    AppLogger.initialize(
        root_logger_name="test",
        level=level,
        fmt=fmt,
        enable_otel_correlation=enable_otel_correlation,
        force_reconfigure=True,
    )


def _logger(name: str) -> AppLogger:
    return AppLogger.get_logger(name)


class IncludeExcludeSample:
    def keep(self) -> str:
        return "keep"

    def skip(self) -> str:
        return "skip"


class BaseAuditSample:
    def inherited(self) -> str:
        return "inherited"


class ChildAuditSample(BaseAuditSample):
    def local(self) -> str:
        return "local"


# -- class API: AppLogger.get_logger / .initialize ------------------


def test_get_logger_returns_logger() -> None:
    _configure()
    logger = _logger("test.gl")
    assert isinstance(logger, AppLogger)
    assert logger.name == "test.gl"


def test_get_logger_has_verbose_level() -> None:
    _configure()
    logger = _logger("test.verbose")
    assert hasattr(logger, "verbose")


def test_initialize_sets_level() -> None:
    _configure(level=logging.DEBUG)
    root = logging.getLogger()
    assert root.level == logging.DEBUG


def test_initialize_sets_handler() -> None:
    _configure(level=logging.WARNING)
    root = logging.getLogger()
    assert len(root.handlers) == 1
    assert isinstance(root.handlers[0], logging.StreamHandler)


def test_initialize_no_duplicate_handlers() -> None:
    _configure()
    _configure()
    root = logging.getLogger()
    assert len(root.handlers) == 1


def test_initialize_leaves_the_record_factory_alone() -> None:
    logging.setLogRecordFactory(logging.LogRecord)
    factory = logging.getLogRecordFactory()
    _configure()
    assert logging.getLogRecordFactory() is factory


def test_get_logger_preserves_a_factory_installed_after_initialize() -> None:
    _configure()
    current = logging.getLogRecordFactory()

    def consumer_factory(*args, **kwargs):
        record = current(*args, **kwargs)
        record.trace_id = "t-1"
        return record

    logging.setLogRecordFactory(consumer_factory)
    _logger("test.keep")
    record = logging.getLogRecordFactory()("n", logging.INFO, "", 0, "m", (), None)
    assert hasattr(record, "trace_id")


def test_get_logger_preserves_a_factory_installed_before_first_retrieval() -> None:
    current = logging.getLogRecordFactory()

    def consumer_factory(*args, **kwargs):
        record = current(*args, **kwargs)
        record.trace_id = "t-1"
        return record

    logging.setLogRecordFactory(consumer_factory)
    _logger("test.keep2")
    assert logging.getLogRecordFactory() is consumer_factory


# -- TRACE level -----------------------------------------------------------


def test_trace_level_value() -> None:
    assert TRACE == 1
    _configure()
    assert logging.getLevelName(TRACE) == "TRACE"


def test_trace_level_differs_from_spam() -> None:
    import verboselogs

    assert TRACE != verboselogs.SPAM


def test_trace_method() -> None:
    _configure()
    logger = _logger("test.trace")
    logger.setLevel(TRACE)
    logger.trace("trace message")
    assert logger.isEnabledFor(TRACE)


# -- AppLogger.initialize -------------------------------------------


def test_initialize_idempotent() -> None:
    logger1 = AppLogger.initialize(root_logger_name="test")
    logger2 = AppLogger.initialize(root_logger_name="test")
    assert logger1.name == logger2.name


def test_initialize_with_name() -> None:
    logger = AppLogger.initialize(root_logger_name="myapp")
    assert logger.name == "myapp"


def test_initialize_force_reconfigure() -> None:
    AppLogger.initialize(root_logger_name="test")
    AppLogger.initialize(root_logger_name="test", force_reconfigure=True)


def _configure_plain(level: int) -> None:
    AppLogger.initialize(
        root_logger_name="test",
        level=level,
        isatty=False,
        force_reconfigure=True,
    )


def test_configuring_at_info_writes_nothing(
    capsys: pytest.CaptureFixture[str],
) -> None:
    _configure_plain(logging.INFO)
    captured = capsys.readouterr()
    assert "App Logger Configured" not in captured.out
    assert "App Logger Configured" not in captured.err


def test_configuring_at_debug_logs_the_notice(
    capsys: pytest.CaptureFixture[str],
) -> None:
    _configure_plain(logging.DEBUG)
    captured = capsys.readouterr()
    assert "App Logger Configured" in captured.out + captured.err


def test_a_plain_timestamp_has_one_millisecond_field() -> None:
    _configure_plain(logging.INFO)
    handler = next(
        h for h in logging.getLogger().handlers if type(h) is logging.StreamHandler
    )
    assert handler.formatter is not None
    record = logging.LogRecord("test", logging.INFO, __file__, 1, "msg", None, None)
    record.caller = "c"
    record.service = "s"
    record.env = "e"
    text = handler.formatter.format(record)
    assert re.match(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2},\d{3} ", text)
    assert not re.search(r",\d{3},\d{3}", text)


# -- DEFAULT_FORMAT vs OTEL_FORMAT -----------------------------------------


def test_default_format_has_no_otel_fields() -> None:
    assert "otelTraceID" not in AppLogger.DEFAULT_FORMAT
    assert "otelSpanID" not in AppLogger.DEFAULT_FORMAT


def test_otel_format_has_otel_fields() -> None:
    assert "otelTraceID" in AppLogger.OTEL_FORMAT
    assert "otelSpanID" in AppLogger.OTEL_FORMAT


# -- update_level / restore_level -----------------------------------------


def test_update_and_restore_level() -> None:
    _configure()
    logger = _logger("test.levels")
    logger.setLevel(logging.INFO)
    logger._init_level = logging.INFO

    logger.update_level(logging.DEBUG)
    assert logger.level == logging.DEBUG

    logger.restore_level()
    assert logger.level == logging.INFO


def test_update_level_noop_when_same() -> None:
    _configure()
    logger = _logger("test.levels.noop")
    logger.setLevel(logging.INFO)
    logger._init_level = logging.INFO
    logger.update_level(logging.INFO)
    assert logger.level == logging.INFO


def test_restore_level_noop_when_same() -> None:
    _configure()
    logger = _logger("test.levels.restore.noop")
    logger.setLevel(logging.INFO)
    logger._init_level = logging.INFO
    logger.restore_level()
    assert logger.level == logging.INFO


# -- BraceLogRecord --------------------------------------------------------


def test_brace_record_brace_style() -> None:
    record = BraceLogRecord("t", logging.INFO, "", 0, "hello {}", ("world",), None)
    assert record.getMessage() == "hello world"


def test_brace_record_percent_style() -> None:
    record = BraceLogRecord("t", logging.INFO, "", 0, "hello %s", ("world",), None)
    assert record.getMessage() == "hello world"


def test_brace_record_no_args() -> None:
    record = BraceLogRecord("t", logging.INFO, "", 0, "hello", None, None)
    assert record.getMessage() == "hello"


def test_brace_record_multiple_positional_args() -> None:
    record = BraceLogRecord("t", logging.INFO, "", 0, "{} + {} = {}", (1, 2, 3), None)
    assert record.getMessage() == "1 + 2 = 3"


def test_brace_record_passes_dict_as_positional_arg() -> None:
    d = {"a": 1}
    record = BraceLogRecord("t", logging.INFO, "", 0, "my dict: {}", (d,), None)
    assert record.getMessage() == f"my dict: {d}"


def test_brace_record_format_error_returns_fallback() -> None:
    record = BraceLogRecord("t", logging.INFO, "", 0, "bad {} {}", ("only_one",), None)
    msg = record.getMessage()
    assert "bad" in msg
    assert "format_args" in msg


# -- EnrichFilter ----------------------------------------------------------


def test_enrich_filter_adds_core_fields() -> None:
    filt = EnrichFilter(service_name="myapp", environment="test")
    record = logging.LogRecord("t", logging.INFO, "", 0, "msg", None, None)
    filt.filter(record)
    assert record.service == "myapp"
    assert record.env == "test"
    assert hasattr(record, "caller")


def test_enrich_filter_no_otel_by_default() -> None:
    filt = EnrichFilter(service_name="myapp")
    record = logging.LogRecord("t", logging.INFO, "", 0, "msg", None, None)
    filt.filter(record)
    assert not hasattr(record, "otelTraceID")


def test_enrich_filter_injects_otel_when_enabled() -> None:
    filt = EnrichFilter(service_name="myapp", inject_otel_defaults=True)
    record = logging.LogRecord("t", logging.INFO, "", 0, "msg", None, None)
    filt.filter(record)
    assert hasattr(record, "otelTraceID")
    assert hasattr(record, "otelSpanID")


def test_enrich_filter_does_not_overwrite_existing() -> None:
    filt = EnrichFilter(service_name="myapp")
    record = logging.LogRecord("t", logging.INFO, "", 0, "msg", None, None)
    record.caller = "custom.caller"
    filt.filter(record)
    assert record.caller == "custom.caller"


class _ListHandler(logging.Handler):
    def __init__(self) -> None:
        super().__init__()
        self.records: list[logging.LogRecord] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.records.append(record)


def test_brace_messages_format_under_the_stdlib_factory() -> None:
    logger = AppLogger("test.stdlib", logging.INFO)
    handler = _ListHandler()
    logger.addHandler(handler)
    logging.setLogRecordFactory(logging.LogRecord)
    logger.info("x={}", 1)  # noqa: PLE1205  # AppLogger supports brace arguments.
    assert handler.records[0].getMessage() == "x=1"


def test_a_consumer_factory_field_reaches_app_logger_records() -> None:
    def consumer_factory(*args, **kwargs):
        record = logging.LogRecord(*args, **kwargs)
        record.trace_id = "t-1"
        return record

    logging.setLogRecordFactory(consumer_factory)
    logger = _logger("test.consumer")
    logger.setLevel(logging.INFO)
    logger.propagate = False
    handler = _ListHandler()
    logger.addHandler(handler)
    logger.info("x={}", 1)  # noqa: PLE1205  # AppLogger supports brace arguments.
    assert handler.records[0].trace_id == "t-1"
    assert handler.records[0].getMessage() == "x=1"


def test_percent_messages_on_a_plain_logger_are_unchanged() -> None:
    logging.setLogRecordFactory(logging.LogRecord)
    logger = logging.Logger("plain", logging.INFO)  # noqa: LOG001  # Require a plain Logger.
    handler = _ListHandler()
    logger.addHandler(handler)
    logger.info("x=%s", 1)
    assert handler.records[0].getMessage() == "x=1"


_LEVEL_METHODS = (
    "critical",
    "fatal",
    "error",
    "exception",
    "success",
    "warning",
    "notice",
    "info",
    "verbose",
    "debug",
    "spam",
    "trace",
)


@pytest.mark.parametrize("method", _LEVEL_METHODS)
def test_level_methods_report_the_callers_location(method: str) -> None:
    logger = AppLogger("test.location", TRACE)
    handler = _ListHandler()
    handler.addFilter(EnrichFilter(service_name="test"))
    logger.addHandler(handler)
    line = sys._getframe().f_lineno + 1
    getattr(logger, method)("message")
    record = handler.records[0]
    assert record.filename == Path(__file__).name
    assert record.lineno == line
    assert record.funcName == "test_level_methods_report_the_callers_location"
    assert record.caller == f"{logger.name}.{record.funcName}"


def test_a_caller_stacklevel_stays_relative_to_the_caller() -> None:
    logger = AppLogger("test.stacklevel", logging.INFO)
    handler = _ListHandler()
    logger.addHandler(handler)

    def helper() -> None:
        logger.info("message", stacklevel=2)

    line = sys._getframe().f_lineno + 1
    helper()
    record = handler.records[0]
    assert record.filename == Path(__file__).name
    assert record.lineno == line
    assert record.funcName == "test_a_caller_stacklevel_stays_relative_to_the_caller"


def test_disabled_levels_do_not_look_up_frames_or_format_args(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    logger = AppLogger("test.disabled", logging.CRITICAL)

    class Unformattable:
        def __str__(self):
            raise AssertionError("argument converted to string")

        def __format__(self, spec):
            raise AssertionError("argument formatted")

    def fail_find_caller(*args, **kwargs):
        raise AssertionError("caller frame looked up")

    monkeypatch.setattr(logger, "findCaller", fail_find_caller)
    for method in _LEVEL_METHODS[2:]:
        getattr(logger, method)("x={}", Unformattable())


def test_concurrent_retrieval_keeps_a_consumer_factory() -> None:
    barrier = Barrier(8)

    def consumer_factory(*args, **kwargs):
        return logging.LogRecord(*args, **kwargs)

    def retrieve(index: int) -> AppLogger:
        barrier.wait()
        return _logger(f"test.thread.{index}")

    logging.setLogRecordFactory(consumer_factory)
    with ThreadPoolExecutor(max_workers=8) as executor:
        loggers = list(executor.map(retrieve, range(8)))
    assert all(isinstance(logger, AppLogger) for logger in loggers)
    assert logging.getLogRecordFactory() is consumer_factory


def test_exception_logs_the_traceback() -> None:
    logger = AppLogger("test.exception", logging.ERROR)
    handler = _ListHandler()
    logger.addHandler(handler)
    try:
        raise ValueError("failure")
    except ValueError as error:
        logger.exception("failed")
        record = handler.records[0]
        assert record.exc_info == (ValueError, error, error.__traceback__)
        assert record.exc_info[2] is not None


def test_debug_and_trace_variables() -> None:
    _configure(level=logging.DEBUG)
    logger = _logger("test.vars")
    value = 42  # NOSONAR: read via frame introspection by debug_variables/trace_variables, not statically
    _ = value
    handler = _ListHandler()
    logger.addHandler(handler)
    try:
        logger.debug_variables("value, missing", "dbg")
        messages = [rec.getMessage() for rec in handler.records]
        assert any("value=42" in msg for msg in messages)
        assert any("missing=<undefined>" in msg for msg in messages)

        handler.records.clear()
        logger.update_level(TRACE)
        logger.trace_variables("value", "trace")
        trace_messages = [rec.getMessage() for rec in handler.records]
        assert any("trace -> value=42" in msg for msg in trace_messages)
    finally:
        logger.restore_level()
        logger.removeHandler(handler)


# -- LoggingConfig ---------------------------------------------------------


def test_logging_config_defaults() -> None:
    defaults = LoggingConfig.defaults()
    assert defaults["root_logger_name"] == "rn-forge"
    assert defaults["configure_root"] is True
    assert defaults["use_json"] is False
    assert defaults["enable_otel_correlation"] is False


@pytest.mark.parametrize("stream", ["stdout", "stderr"])
def test_logging_config_defaults_handles_isatty_error(
    stream: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    class BadStream:
        def isatty(self):
            raise RuntimeError("boom")

    monkeypatch.setattr(logging_module.sys, stream, BadStream())
    defaults = LoggingConfig.defaults(stream)
    assert defaults["isatty"] is False


@pytest.mark.parametrize("stream", ["stdout", "stderr", None])
@pytest.mark.parametrize(
    "console",
    [{}, {"use_json": True}, {"enable_color": True, "isatty": True}],
    ids=["plain", "json", "rich"],
)
def test_the_console_writes_to_the_chosen_stream(
    stream: str | None,
    console: dict[str, bool],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("COLUMNS", "400")
    monkeypatch.delenv("FORCE_COLOR", raising=False)
    monkeypatch.delenv("TTY_COMPATIBLE", raising=False)
    monkeypatch.setattr(sys, "excepthook", sys.excepthook)
    monkeypatch.setattr(AppLogger, "_rich_tracebacks_installed", False)
    arguments: dict[str, Any] = {**console}
    if stream is not None:
        arguments["stream"] = stream
    AppLogger.initialize(root_logger_name="test", force_reconfigure=True, **arguments)

    _logger("test.stream").info("chosenline")

    captured = capsys.readouterr()
    chosen, other = (
        (captured.out, captured.err)
        if stream == "stdout"
        else (captured.err, captured.out)
    )
    assert "chosenline" in chosen
    assert "chosenline" not in other


@pytest.mark.parametrize("terminal", ["stdout", "stderr"])
def test_the_terminal_check_looks_at_the_chosen_stream(
    terminal: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name in ("stdout", "stderr"):
        stream = types.SimpleNamespace(isatty=lambda tty=name == terminal: tty)
        monkeypatch.setattr(logging_module.sys, name, stream)

    for name in ("stdout", "stderr"):
        config = LoggingConfig.build(stream=name)

        assert config.isatty is (name == terminal)
        assert config.enable_color is (name == terminal)


def test_logging_config_build_derives_otel_format() -> None:
    cfg = LoggingConfig.build(root_logger_name="x", enable_otel_correlation=True)
    assert cfg.fmt == logging_module._OTEL_FORMAT


def test_configure_logging_json_non_root(tmp_path: Path) -> None:
    log_path = str(tmp_path / "svc.log")
    logger = AppLogger.initialize(
        root_logger_name="svc",
        level=logging.INFO,
        use_json=True,
        configure_root=False,
        enable_otel_correlation=True,
        file=log_path,
        force_reconfigure=True,
    )
    assert logger.name == "svc"
    assert logging.getLogger().handlers == []
    assert logging.getLogger("svc").handlers  # console + file handlers present
    logging.getLogger().handlers.clear()


_ImportFn = Callable[
    [
        str,
        "Mapping[str, object] | None",
        "Mapping[str, object] | None",
        "Sequence[str] | None",
        int,
    ],
    types.ModuleType,
]


def _make_fake_import(block_prefix: str) -> _ImportFn:
    real_import = builtins.__import__

    def fake_import(
        name: str,
        globals: Mapping[str, object] | None = None,
        locals: Mapping[str, object] | None = None,
        fromlist: Sequence[str] | None = None,
        level: int = 0,
    ) -> types.ModuleType:
        if name.startswith(block_prefix):
            raise ImportError("missing")
        return real_import(name, globals, locals, fromlist, level)

    return fake_import


def test_enable_otel_optional_handles_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        logging_module.importlib,
        "import_module",
        lambda name: raise_(ImportError("missing")),
    )
    _enable_otel_log_correlation(optional=True)  # should not raise


def test_otel_correlation_injects_context_without_adding_handlers() -> None:
    pytest.importorskip("opentelemetry.instrumentation.logging")
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            """
import logging
from opentelemetry.trace import NonRecordingSpan, SpanContext, TraceFlags, use_span
from rn_forge.commons.logging.logger import _enable_otel_log_correlation

handler = logging.NullHandler()
logging.getLogger().addHandler(handler)
_enable_otel_log_correlation(optional=False)
assert logging.getLogger().handlers == [handler]
span = NonRecordingSpan(SpanContext(0x123, 0x456, False, TraceFlags(1)))
with use_span(span):
    record = logging.getLogger("correlation").makeRecord(
        "correlation", logging.INFO, "test", 1,
        "message", (), None,
    )
assert record.otelTraceID == "00000000000000000000000000000123"
assert record.otelSpanID == "0000000000000456"
assert record.otelTraceSampled is True
""",
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr


def test_enable_otel_required_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        logging_module.importlib,
        "import_module",
        lambda name: raise_(ImportError("missing")),
    )
    with pytest.raises(ImportError):
        _enable_otel_log_correlation(optional=False)


def test_enable_otel_optional_instrument_failure_is_suppressed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeInstrumentor:
        def instrument(self, **kwargs):
            raise RuntimeError("instrument fail")

    fake_module = types.SimpleNamespace(LoggingInstrumentor=FakeInstrumentor)
    monkeypatch.setattr(
        logging_module.importlib, "import_module", lambda name: fake_module
    )
    _enable_otel_log_correlation(optional=True)


def test_enable_otel_required_instrument_failure_raises(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeInstrumentor:
        def instrument(self, **kwargs):
            raise RuntimeError("instrument fail")

    fake_module = types.SimpleNamespace(LoggingInstrumentor=FakeInstrumentor)
    monkeypatch.setattr(
        logging_module.importlib, "import_module", lambda name: fake_module
    )
    with pytest.raises(RuntimeError, match="instrument fail"):
        _enable_otel_log_correlation(optional=False)


# -- audit_method decorator ------------------------------------------------


def test_audit_method_logs_entry_and_exit() -> None:
    _configure()
    logger = _logger("test.audit")
    logger.setLevel(TRACE)

    @logger.audit_method()
    def add(a: int, b: int) -> int:
        return a + b

    result = add(1, 2)
    assert result == 3


def test_audit_method_logs_on_exception() -> None:
    _configure()
    logger = _logger("test.audit.exc")
    logger.setLevel(TRACE)

    @logger.audit_method()
    def fail() -> None:
        raise ValueError("boom")

    try:
        fail()
    except ValueError:
        pass
    else:
        raise AssertionError("Expected ValueError")


def test_audit_method_logs_reraised_exception() -> None:
    _configure()
    logger = _logger("test.audit.reraise")
    module_logger = _logger(__name__)
    logger.setLevel(TRACE)
    module_logger.setLevel(TRACE)
    handler = _ListHandler()
    module_logger.addHandler(handler)

    @logger.audit_method()
    def inner() -> None:
        raise ValueError("boom")

    @logger.audit_method()
    def outer() -> None:
        inner()

    with pytest.raises(ValueError):
        outer()

    messages = [record.getMessage() for record in handler.records]
    assert any("re-raised ValueError" in message for message in messages)
    module_logger.removeHandler(handler)


def test_audit_method_exclude() -> None:
    _configure()
    logger = _logger("test.audit.excl")
    logger.setLevel(TRACE)

    @logger.audit_method(exclude=["secret"])
    def greet(name: str, secret: str = "hidden") -> str:
        return f"hi {name}"

    assert greet("alice", secret="s3cret") == "hi alice"


def test_audit_method_log_return_value() -> None:
    _configure()
    logger = _logger("test.audit.retval")
    logger.setLevel(TRACE)

    @logger.audit_method(log_return_value=True)
    def double(x: int) -> int:
        return x * 2

    assert double(5) == 10


def test_audit_method_return_value_is_logged() -> None:
    _configure()
    logger = _logger("test.audit.retval.assert")
    module_logger = _logger(__name__)
    logger.setLevel(TRACE)
    module_logger.setLevel(TRACE)
    handler = _ListHandler()
    module_logger.addHandler(handler)

    @logger.audit_method(log_return_value=True)
    def identity(x: int) -> int:
        return x

    assert identity(7) == 7
    assert any("ReturnValue -> 7" in record.getMessage() for record in handler.records)
    module_logger.removeHandler(handler)


def test_audit_class() -> None:
    _configure()
    logger = _logger("test.audit.cls")
    logger.setLevel(TRACE)

    @logger.audit_class()
    class Calc:
        def add(self, a: int, b: int) -> int:
            return a + b

    assert Calc().add(2, 3) == 5


def test_audit_class_skips_private_methods() -> None:
    _configure()
    logger = _logger("test.audit.cls.private")
    logger.setLevel(TRACE)

    @logger.audit_class()
    class MyClass:
        def public(self) -> str:
            return "public"

        def _private(self) -> str:
            return "private"

        def __dunder(self) -> str:
            return "dunder"

    obj = MyClass()
    assert obj.public() == "public"
    assert obj._private() == "private"
    assert not hasattr(obj._private, "__wrapped__")


def test_audit_class_include_and_exclude() -> None:
    _configure()
    logger = _logger("test.audit.cls.include")
    logger.setLevel(TRACE)
    decorated = logger.audit_class(include=["keep"], exclude=["skip"])(
        IncludeExcludeSample
    )
    obj = decorated()
    assert hasattr(obj.keep, "__wrapped__")
    assert not hasattr(obj.skip, "__wrapped__")


def test_audit_class_exclude_branch() -> None:
    _configure()
    logger = _logger("test.audit.cls.exclude")
    decorated = logger.audit_class(exclude=["skip"])(IncludeExcludeSample)
    obj = decorated()
    assert not hasattr(obj.skip, "__wrapped__")


def test_audit_class_defaults_to_class_only() -> None:
    _configure()
    logger = _logger("test.audit.cls.inherited.default")

    class _Base:
        def inherited(self) -> str:
            return "inherited"

    class _Child(_Base):
        def local(self) -> str:
            return "local"

    decorated = logger.audit_class()(_Child)
    obj = decorated()

    assert hasattr(obj.local, "__wrapped__")
    assert not hasattr(obj.inherited, "__wrapped__")


def test_audit_class_can_include_inherited_methods() -> None:
    _configure()
    logger = _logger("test.audit.cls.inherited.enabled")

    class _Base:
        def inherited(self) -> str:
            return "inherited"

    class _Child(_Base):
        def local(self) -> str:
            return "local"

    decorated = logger.audit_class(include_inherited=True)(_Child)
    obj = decorated()

    assert hasattr(obj.local, "__wrapped__")
    assert hasattr(obj.inherited, "__wrapped__")


# -- initialize with file output -------------------------------------------


def test_initialize_creates_log_file(tmp_path: Path) -> None:
    log_path = str(tmp_path / "app.log")
    AppLogger.initialize(
        root_logger_name="test",
        file=log_path,
        configure_root=True,
        force_reconfigure=True,
    )
    assert AppLogger.LOG_FILE is not None
    logging.getLogger().handlers.clear()


def test_initialize_file_without_extension_adds_timestamp(tmp_path: Path) -> None:
    log_path = str(tmp_path / "app")
    AppLogger.initialize(root_logger_name="test", file=log_path, force_reconfigure=True)
    assert AppLogger.LOG_FILE is not None
    assert AppLogger.LOG_FILE.suffix == ".log"
    logging.getLogger().handlers.clear()


# -- initialize configure_root=False ---------------------------------------


def test_initialize_configure_root_false() -> None:
    logger = AppLogger.initialize(
        root_logger_name="isolated", configure_root=False, force_reconfigure=True
    )
    assert logger.name == "isolated"
    assert logging.getLogger().handlers == []


# -- initialize with update_loggers ----------------------------------------


def test_initialize_update_loggers(monkeypatch: pytest.MonkeyPatch) -> None:
    AppLogger.initialize(
        root_logger_name="test",
        update_loggers={"urllib3": logging.ERROR, "boto3": logging.WARNING},
        force_reconfigure=True,
    )
    assert logging.getLogger("urllib3").level == logging.ERROR
    assert logging.getLogger("boto3").level == logging.WARNING
    logging.getLogger().handlers.clear()


def _initialize_with_overrides(
    tmp_path: Path,
    update_loggers: dict[str, int],
    *,
    root_logger_name: str,
    configure_root: bool = True,
    use_json: bool = False,
    rich: bool = False,
) -> Path:
    log_path = tmp_path / "app.log"
    AppLogger.initialize(
        root_logger_name=root_logger_name,
        level=logging.INFO,
        file=str(log_path),
        update_loggers=update_loggers,
        configure_root=configure_root,
        use_json=use_json,
        enable_color=rich,
        isatty=rich,
        force_reconfigure=True,
    )
    return log_path


@pytest.fixture
def restore_named_loggers():
    names: list[str] = []
    yield names.append
    for name in names:
        logger = logging.getLogger(name)
        logger.handlers.clear()
        logger.propagate = True


@pytest.mark.parametrize(
    ("use_json", "rich"),
    [(False, False), (True, False), (False, True)],
    ids=["plain", "json", "rich"],
)
def test_a_logger_below_the_level_reaches_the_console_and_the_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], use_json: bool, rich: bool
) -> None:
    log_path = _initialize_with_overrides(
        tmp_path,
        {"lowered.verbose": logging.DEBUG},
        root_logger_name="test",
        use_json=use_json,
        rich=rich,
    )
    logging.getLogger("lowered.verbose").debug("kept-detail")
    logging.getLogger("lowered.quiet").debug("dropped-detail")
    for output in (capsys.readouterr().err, log_path.read_text()):
        assert "kept-detail" in output
        assert "dropped-detail" not in output


def test_a_logger_below_the_level_works_without_the_root(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    restore_named_loggers: Callable[[str], None],
) -> None:
    restore_named_loggers("lowered_named")
    log_path = _initialize_with_overrides(
        tmp_path,
        {"lowered_named.verbose": logging.DEBUG},
        root_logger_name="lowered_named",
        configure_root=False,
    )
    logging.getLogger("lowered_named.verbose").debug("kept-detail")
    logging.getLogger("lowered_named.quiet").debug("dropped-detail")
    for output in (capsys.readouterr().err, log_path.read_text()):
        assert "kept-detail" in output
        assert "dropped-detail" not in output


@pytest.mark.parametrize("configure_root", [True, False])
def test_a_logger_above_the_level_still_drops_records(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    restore_named_loggers: Callable[[str], None],
    configure_root: bool,
) -> None:
    root_name = f"raised_{configure_root}"
    restore_named_loggers(root_name)
    log_path = _initialize_with_overrides(
        tmp_path,
        {f"{root_name}.noisy": logging.WARNING},
        root_logger_name=root_name,
        configure_root=configure_root,
    )
    logger = logging.getLogger(f"{root_name}.noisy")
    logger.info("dropped-detail")
    logger.warning("kept-detail")
    for output in (capsys.readouterr().err, log_path.read_text()):
        assert "kept-detail" in output
        assert "dropped-detail" not in output


def test_handler_levels_ignore_overrides_that_are_not_lower(tmp_path: Path) -> None:
    _initialize_with_overrides(
        tmp_path,
        {"unlowered.noisy": logging.WARNING, "unlowered.inherit": logging.NOTSET},
        root_logger_name="test",
    )
    assert [handler.level for handler in logging.getLogger().handlers] == [
        logging.INFO,
        logging.INFO,
    ]


def test_initialize_enables_optional_hooks(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, bool] = {"otel": False}

    monkeypatch.setattr(
        logging_module,
        "_enable_otel_log_correlation",
        lambda optional: seen.__setitem__("otel", True),
    )

    AppLogger.initialize(
        root_logger_name="test.hooks",
        enable_color=True,
        isatty=True,
        enable_otel_correlation=True,
        force_reconfigure=True,
    )
    assert seen == {"otel": True}
    root = logging.getLogger()
    assert isinstance(root.handlers[0], RichHandler)


# -- EnrichFilter environment variable fallback ----------------------------


def test_enrich_filter_env_from_environment_var(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ENVIRONMENT", "staging")
    monkeypatch.delenv("DJANGO_ENV", raising=False)
    monkeypatch.delenv("APP_ENV", raising=False)
    filt = EnrichFilter(service_name="svc")
    assert filt.environment == "staging"


def test_enrich_filter_env_from_django_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ENVIRONMENT", raising=False)
    monkeypatch.setenv("DJANGO_ENV", "production")
    monkeypatch.delenv("APP_ENV", raising=False)
    filt = EnrichFilter(service_name="svc")
    assert filt.environment == "production"


def test_enrich_filter_env_from_app_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ENVIRONMENT", raising=False)
    monkeypatch.delenv("DJANGO_ENV", raising=False)
    monkeypatch.setenv("APP_ENV", "dev")
    filt = EnrichFilter(service_name="svc")
    assert filt.environment == "dev"


def test_enrich_filter_env_defaults_to_unknown(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ENVIRONMENT", raising=False)
    monkeypatch.delenv("DJANGO_ENV", raising=False)
    monkeypatch.delenv("APP_ENV", raising=False)
    filt = EnrichFilter(service_name="svc")
    assert filt.environment == "unknown"


def test_enrich_filter_env_explicit_overrides_env_vars(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ENVIRONMENT", "should-not-be-used")
    filt = EnrichFilter(service_name="svc", environment="explicit-env")
    assert filt.environment == "explicit-env"


def test_enrich_filter_always_returns_true() -> None:
    filt = EnrichFilter(service_name="svc")
    record = logging.LogRecord("t", logging.INFO, "", 0, "msg", None, None)
    assert filt.filter(record) is True


# -- _configure_logging configure_root=True --------------------------------


def test_configure_logging_root_has_console_handler() -> None:
    AppLogger.initialize(
        root_logger_name="myapp",
        level=logging.INFO,
        configure_root=True,
        force_reconfigure=True,
    )
    assert (
        logging.getLogger().handlers
    )  # console handler present when configure_root=True
    logging.getLogger().handlers.clear()


# -- initialize with LoggingConfig (full fields) ---------------------------


def test_initialize_with_use_json() -> None:
    logger = AppLogger.initialize(
        root_logger_name="test.json",
        use_json=False,
        configure_root=True,
        force_reconfigure=True,
    )
    assert logger.name == "test.json"
    logging.getLogger().handlers.clear()


def test_configure_logging_use_json_builds_json_formatter(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, object] = {}

    def fake_dict_config(config):
        captured.update(config)

    config = LoggingConfig.build(
        root_logger_name="svc", use_json=True, configure_root=False
    )
    monkeypatch.setattr(logging.config, "dictConfig", fake_dict_config)
    AppLogger._configure_logging(config, None)

    assert "json" in captured["formatters"]


def test_logger_level_methods_smoke() -> None:
    _configure(level=TRACE)
    logger = _logger("test.methods")
    handler = _ListHandler()
    logger.addHandler(handler)
    try:
        logger.critical("critical")
        logger.fatal("fatal")
        logger.error("error")
        logger.warning("warning")
        logger.notice("notice")
        logger.info("info")
        logger.verbose("verbose")
        logger.debug("debug")
        logger.spam("spam")
        logger.trace("trace")
        assert len(handler.records) >= 10
    finally:
        logger.removeHandler(handler)


def test_log_variables_noop_when_disabled() -> None:
    _configure(level=logging.INFO)
    logger = _logger("test.vars.noop")
    handler = _ListHandler()
    logger.addHandler(handler)
    try:
        value = 1  # noqa: F841  # NOSONAR: read via frame introspection by debug_variables, not statically
        logger.debug_variables("value")
        assert handler.records == []
    finally:
        logger.removeHandler(handler)


@pytest.mark.parametrize(
    ("use_json", "enable_color", "isatty", "expected_type"),
    [
        (False, False, False, logging.StreamHandler),
        (False, True, False, logging.StreamHandler),  # not a tty -> no Rich
        (False, True, True, RichHandler),
        (False, False, True, logging.StreamHandler),  # color disabled -> no Rich
        (True, False, False, logging.StreamHandler),
        (True, True, True, logging.StreamHandler),  # json beats color+tty
    ],
)
def test_handler_selection_matrix(
    use_json: bool, enable_color: bool, isatty: bool, expected_type: type
) -> None:
    AppLogger.initialize(
        root_logger_name="test.handler_matrix",
        use_json=use_json,
        enable_color=enable_color,
        isatty=isatty,
        force_reconfigure=True,
    )
    root = logging.getLogger()
    assert len(root.handlers) == 1
    assert isinstance(root.handlers[0], expected_type)


def test_file_handler_is_never_rich_even_with_color(tmp_path: Path) -> None:
    log_path = str(tmp_path / "app.log")
    AppLogger.initialize(
        root_logger_name="test.file_never_rich",
        enable_color=True,
        isatty=True,
        file=log_path,
        force_reconfigure=True,
    )
    root = logging.getLogger()
    file_handlers = [h for h in root.handlers if isinstance(h, logging.FileHandler)]
    assert len(file_handlers) == 1
    file_handler = file_handlers[0]
    assert not isinstance(file_handler, RichHandler)
    assert file_handler.formatter is not None
    assert file_handler.formatter._fmt == logging_module._DEFAULT_FORMAT


def test_every_custom_level_has_a_theme_entry() -> None:
    custom_levels = [
        "trace",
        "spam",
        "debug",
        "verbose",
        "info",
        "notice",
        "success",
        "warning",
        "error",
        "critical",
    ]
    for level_name in custom_levels:
        assert f"logging.level.{level_name}" in logging_module._RICH_LEVEL_STYLES


def test_rich_console_markup_is_disabled_for_interpolated_values() -> None:
    console = logging_module._build_rich_console(
        LoggingConfig.build(root_logger_name="x")
    )
    with console.capture() as capture:
        console.print("[red]not styled[/red]", markup=False)
    assert "[red]not styled[/red]" in capture.get()


def test_build_rich_console_merges_level_style_overrides() -> None:
    config = LoggingConfig.build(
        root_logger_name="x", level_styles={"critical": "bold magenta"}
    )
    console = logging_module._build_rich_console(config)
    assert console.get_style("logging.level.critical") == console.get_style(
        "bold magenta"
    )


def test_audit_entry_error_is_logged(monkeypatch: pytest.MonkeyPatch) -> None:
    _configure()
    logger = _logger("test.audit.entryerr")
    module_logger = _logger(__name__)
    logger.setLevel(TRACE)
    module_logger.setLevel(TRACE)
    handler = _ListHandler()
    module_logger.addHandler(handler)
    monkeypatch.setattr(
        ReflectUtils,
        "inspect_method_arguments",
        lambda *args, **kwargs: raise_(RuntimeError("bad format")),
    )

    @logger.audit_method()
    def hello(name: str) -> str:
        return f"hi {name}"

    assert hello("alice") == "hi alice"
    assert any("audit_entry_error" in record.getMessage() for record in handler.records)
    module_logger.removeHandler(handler)


# Coverage ROI notes:
# - `logging.config.dictConfig`, Rich console rendering, and OpenTelemetry integration are
#   covered via branch-level fakes; exhaustive third-party behavior is out of scope.


# -- LoggingConfig additional fields ---------------------------------------


def test_logging_config_all_fields() -> None:
    cfg = LoggingConfig.build(
        root_logger_name="test",
        level=logging.DEBUG,
        file="app.log",
        fmt="%(message)s",
        enable_color=False,
        isatty=False,
        use_json=True,
        configure_root=False,
        update_loggers={"boto3": logging.ERROR},
        enable_otel_correlation=True,
        otel_optional=False,
    )
    assert cfg.root_logger_name == "test"
    assert cfg.level == logging.DEBUG
    assert cfg.file == "app.log"
    assert cfg.use_json is True
    assert cfg.configure_root is False
    assert cfg.update_loggers == {"boto3": logging.ERROR}
    assert cfg.enable_otel_correlation is True
    assert cfg.otel_optional is False


# -- uvicorn's loggers and file rotation -----------------------------------

UVICORN_LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {
        "default": {"class": "logging.StreamHandler", "stream": "ext://sys.stderr"},
        "access": {"class": "logging.StreamHandler", "stream": "ext://sys.stdout"},
    },
    "loggers": {
        "uvicorn": {"handlers": ["default"], "level": "INFO", "propagate": False},
        "uvicorn.error": {"level": "INFO"},
        "uvicorn.access": {"handlers": ["access"], "level": "INFO", "propagate": False},
    },
}


def _logger_state(name: str) -> tuple[list[logging.Handler], int, bool]:
    logger = logging.getLogger(name)
    return list(logger.handlers), logger.level, logger.propagate


@pytest.fixture
def restore_uvicorn_loggers():
    names = ("uvicorn", "uvicorn.error", "uvicorn.access")
    saved = {name: _logger_state(name) for name in names}
    yield
    for name, (handlers, level, propagate) in saved.items():
        logger = logging.getLogger(name)
        logger.handlers[:] = handlers
        logger.setLevel(level)
        logger.propagate = propagate


def _initialize_to_file(
    file: Path, *, root_logger_name: str = "test", **kwargs: Any
) -> None:
    AppLogger.initialize(
        root_logger_name=root_logger_name,
        level=logging.INFO,
        file=str(file),
        enable_color=False,
        **kwargs,
    )


def _file_handler(directory: Path) -> logging.FileHandler:
    [handler] = [
        handler
        for handler in logging.getLogger().handlers
        if isinstance(handler, logging.FileHandler)
        and Path(handler.baseFilename).parent == directory
    ]
    return handler


@pytest.mark.usefixtures("restore_uvicorn_loggers")
def test_uvicorn_errors_reach_the_console_and_the_file_once(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    logging.config.dictConfig(UVICORN_LOGGING)
    _initialize_to_file(tmp_path / "app.log")

    logging.getLogger("uvicorn.error").error("server exploded")

    assert capsys.readouterr().err.count("server exploded") == 1
    assert (tmp_path / "app.log").read_text().count("server exploded") == 1


@pytest.mark.usefixtures("restore_uvicorn_loggers")
def test_the_uvicorn_access_log_is_left_alone(tmp_path: Path) -> None:
    logging.config.dictConfig(UVICORN_LOGGING)
    before = _logger_state("uvicorn.access")

    _initialize_to_file(tmp_path / "app.log")

    assert _logger_state("uvicorn.access") == before


@pytest.mark.usefixtures("restore_uvicorn_loggers")
def test_uvicorn_is_left_alone_without_the_root(tmp_path: Path) -> None:
    logging.config.dictConfig(UVICORN_LOGGING)
    before = _logger_state("uvicorn")

    # A name of its own: this logger keeps its handlers and stops propagating.
    _initialize_to_file(
        tmp_path / "app.log", root_logger_name="rootless", configure_root=False
    )
    assert _logger_state("uvicorn") == before

    AppLogger.capture_server_log()
    assert _logger_state("uvicorn") == before


@pytest.mark.usefixtures("restore_uvicorn_loggers")
def test_capture_server_log_does_nothing_before_initialize() -> None:
    logging.config.dictConfig(UVICORN_LOGGING)
    before = _logger_state("uvicorn")

    AppLogger.capture_server_log()

    assert _logger_state("uvicorn") == before


def test_the_file_rotates_at_the_size_limit(tmp_path: Path) -> None:
    _initialize_to_file(tmp_path / "app", file_max_bytes=500, file_backups=2)

    for number in range(100):
        logging.getLogger("test.rotation").info("record %d", number)

    assert sorted(path.name for path in tmp_path.iterdir()) == [
        "app.log",
        "app.log.1",
        "app.log.2",
    ]


@pytest.mark.parametrize(
    "rotation",
    [{}, {"file_max_bytes": 0}, {"file_max_bytes": 500, "file_backups": 0}],
)
def test_the_file_does_not_rotate_without_a_size(
    tmp_path: Path, rotation: dict[str, int]
) -> None:
    _initialize_to_file(tmp_path / "app", **rotation)

    handler = _file_handler(tmp_path)

    assert re.fullmatch(r"app_\d{14}\.log", Path(handler.baseFilename).name)
    assert type(handler) is logging.FileHandler


def test_fields_are_not_appended_by_default(
    capsys: pytest.CaptureFixture[str],
) -> None:
    _configure()

    _logger("test.fields").info("plain message", extra={"url.path": "/a"})

    assert capsys.readouterr().err.rstrip("\n").endswith("plain message")


def test_an_explicit_field_wins_over_the_context() -> None:
    from rn_forge.commons.logging._context import log_fields

    enrich = EnrichFilter("svc")

    def enriched(**extra: str) -> dict[str, Any]:
        record = logging.makeLogRecord({"name": "test", **extra})
        enrich.filter(record)
        return vars(record)

    with log_fields(job_id="context", tenant="t"):
        fields = enriched(job_id="explicit")

    assert (fields["job_id"], fields["tenant"]) == ("explicit", "t")
    assert "job_id" not in enriched()


def test_nested_log_fields_give_the_outer_value_back() -> None:
    from rn_forge.commons.logging._context import log_fields

    enrich = EnrichFilter("svc")

    def fields() -> tuple[Any, Any]:
        record = logging.makeLogRecord({"name": "test"})
        enrich.filter(record)
        return vars(record).get("job_id"), vars(record).get("tenant")

    with log_fields(job_id="outer", tenant="t"):
        with log_fields(job_id="inner"):
            assert fields() == ("inner", "t")
        assert fields() == ("outer", "t")
        with pytest.raises(RuntimeError), log_fields(job_id="inner"):
            raise_(RuntimeError())
        assert fields() == ("outer", "t")
    assert fields() == (None, None)
