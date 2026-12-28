"""Tests for setting an application up with one call.

Logging and a tracer provider are set once per process, so each case runs in its
own.
"""

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from assertpy import assert_that

pytestmark = pytest.mark.unit


def run_process(script: str, *args: str) -> subprocess.CompletedProcess[str]:
    """Run *script* in a new interpreter that exits successfully."""
    env = {
        name: value
        for name, value in os.environ.items()
        if not name.startswith(("OTEL_", "LOG_"))
    }
    result = subprocess.run(
        [sys.executable, "-c", script, *args],
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    return result


def run_script(script: str, *args: str) -> Any:
    """Run *script* in a new interpreter and return the JSON on its last line."""
    return json.loads(run_process(script, *args).stdout.splitlines()[-1])


PRELUDE = """
import json
import logging
import sys

from opentelemetry import trace
from rn_forge.commons.logging.logger import AppLogger
from rn_forge.commons.logging.server import mark_middleware_installed
from rn_forge.commons.startup import initialize_app


def span_is_valid():
    with trace.get_tracer("test").start_as_current_span("span") as span:
        return span.get_span_context().is_valid


def has_provider():
    return not isinstance(trace.get_tracer_provider(), trace.ProxyTracerProvider)


def access_lines():
    records = []

    class Capture(logging.Handler):
        def emit(self, record):
            records.append(record.getMessage())

    mark_middleware_installed()
    logger = logging.getLogger("uvicorn.access")
    logger.setLevel(logging.INFO)
    logger.addHandler(Capture())
    logger.info("access")
    return records
"""

NAME_ONLY = """
logger = initialize_app("app")

print(json.dumps({
    "logger": logger.name,
    "configured": AppLogger.is_configured(),
    "valid": span_is_valid(),
    "access": access_lines(),
}))
"""

TRACING_FUNCTION = """
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

exporter = InMemorySpanExporter()
provider = TracerProvider()
provider.add_span_processor(SimpleSpanProcessor(exporter))
at_call = {}


def configure():
    at_call["configured"] = AppLogger.is_configured()
    at_call["provider"] = has_provider()
    trace.set_tracer_provider(provider)


initialize_app("app", tracing=configure)
span_is_valid()

print(json.dumps({
    "at_call": at_call,
    "kept": trace.get_tracer_provider() is provider,
    "exported": [span.name for span in exporter.get_finished_spans()],
}))
"""

SETS_NOTHING = """
calls = []
initialize_app("app", tracing=lambda: calls.append("called"))

print(json.dumps({"calls": calls, "valid": span_is_valid()}))
"""

RAISES = """
calls = []


def configure():
    calls.append("called")
    if len(calls) == 1:
        raise RuntimeError("boom")


errors = []
try:
    initialize_app("app", tracing=configure)
except RuntimeError as error:
    errors.append(str(error))
initialize_app("app", tracing=configure)

print(json.dumps({"errors": errors, "calls": len(calls), "valid": span_is_valid()}))
"""

TRACING_OFF = """
initialize_app("app", tracing=False)

print(json.dumps({"provider": has_provider()}))
"""

KEEPS_THE_SERVER_LINE = """
initialize_app("app", server_access_log="keep")

print(json.dumps({"access": access_lines()}))
"""

UNKNOWN_CHOICE = """
message = None
try:
    initialize_app("app", **json.loads(sys.argv[1]))
except ValueError as error:
    message = str(error)

print(json.dumps({
    "message": message,
    "configured": AppLogger.is_configured(),
    "provider": has_provider(),
}))
"""

OTHER_ARGUMENTS = """
from pathlib import Path

from rn_forge.commons.logging.settings import LogSettings

logger = initialize_app(
    "app", settings=LogSettings(log_level="WARNING"), file=sys.argv[1]
)
logger.info("quiet")
logger.warning("loud")

print(json.dumps(Path(sys.argv[1]).read_text()))
"""

SECOND_CALL = """
from pathlib import Path

from rn_forge.commons.logging.settings import LogSettings

initialize_app("app")
handlers = list(logging.getLogger().handlers)
provider = trace.get_tracer_provider()
calls = []
logger = initialize_app(
    "other",
    settings=LogSettings(log_level="DEBUG"),
    file=sys.argv[1],
    tracing=lambda: calls.append("called"),
)

print(json.dumps({
    "logger": logger.name,
    "handlers": [id(h) for h in logging.getLogger().handlers]
    == [id(h) for h in handlers],
    "level": logging.getLogger().level,
    "provider": trace.get_tracer_provider() is provider,
    "calls": calls,
    "file": Path(sys.argv[1]).exists(),
}))
"""


LOGS_A_LINE = """
from rn_forge.commons.logging.settings import LogSettings

arguments = json.loads(sys.argv[1])
if "setting" in arguments:
    arguments["settings"] = LogSettings(log_stream=arguments.pop("setting"))
initialize_app("app", **arguments).info("chosenline")
"""


def test_a_name_is_enough():
    result = run_script(PRELUDE + NAME_ONLY)

    assert_that(result).is_equal_to(
        {"logger": "app", "configured": True, "valid": True, "access": []}
    )


def test_the_tracing_function_runs_between_logging_and_the_fallback():
    result = run_script(PRELUDE + TRACING_FUNCTION)

    assert_that(result).is_equal_to(
        {
            "at_call": {"configured": True, "provider": False},
            "kept": True,
            "exported": ["span"],
        }
    )


def test_a_tracing_function_that_sets_nothing_gets_the_fallback():
    result = run_script(PRELUDE + SETS_NOTHING)

    assert_that(result).is_equal_to({"calls": ["called"], "valid": True})


def test_a_tracing_function_that_raises():
    result = run_script(PRELUDE + RAISES)

    assert_that(result).is_equal_to({"errors": ["boom"], "calls": 2, "valid": True})


def test_tracing_off_sets_no_provider():
    assert_that(run_script(PRELUDE + TRACING_OFF)["provider"]).is_false()


def test_keep_leaves_the_server_access_line():
    result = run_script(PRELUDE + KEEPS_THE_SERVER_LINE)

    assert_that(result["access"]).is_equal_to(["access"])


@pytest.mark.parametrize(
    ("arguments", "choices"),
    [
        ({"tracing": "yes"}, ("True", "False", "callable")),
        ({"server_access_log": "drop"}, ("'replace'", "'keep'")),
    ],
    ids=["tracing", "server_access_log"],
)
def test_an_unknown_choice_names_the_valid_ones(arguments, choices):
    result = run_script(PRELUDE + UNKNOWN_CHOICE, json.dumps(arguments))

    assert_that(result["message"]).contains(*choices)
    assert_that(result["configured"]).is_false()
    assert_that(result["provider"]).is_false()


def test_other_arguments_reach_initialize_logging(tmp_path: Path):
    logged = run_script(PRELUDE + OTHER_ARGUMENTS, str(tmp_path / "app.log"))

    assert_that(logged).contains("loud").does_not_contain("quiet")


@pytest.mark.parametrize(
    ("arguments", "stream"),
    [
        ({}, "stdout"),
        ({"setting": "stderr"}, "stderr"),
        ({"stream": "stderr"}, "stderr"),
        ({"setting": "stderr", "stream": "stdout"}, "stdout"),
    ],
    ids=["nothing", "setting", "argument", "argument-over-setting"],
)
def test_the_log_goes_to_stdout_unless_told_otherwise(arguments, stream):
    result = run_process(PRELUDE + LOGS_A_LINE, json.dumps(arguments))

    output = {"stdout": result.stdout, "stderr": result.stderr}
    assert_that(output.pop(stream)).contains("chosenline")
    assert_that(output.popitem()[1]).does_not_contain("chosenline")


def test_a_second_call_changes_nothing(tmp_path: Path):
    result = run_script(PRELUDE + SECOND_CALL, str(tmp_path / "second.log"))

    assert_that(result).is_equal_to(
        {
            "logger": "other",
            "handlers": True,
            "level": 20,
            "provider": True,
            "calls": [],
            "file": False,
        }
    )
