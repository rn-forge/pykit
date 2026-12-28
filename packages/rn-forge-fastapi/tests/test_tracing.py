"""Tests for FastApiApp's trace IDs and its startup check for a provider.

A provider can be set once per process, so each case runs in its own.
"""

import json
import os
import re
import subprocess
import sys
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


def run_script(script: str, *args: str) -> tuple[Any, str]:
    """Run *script* in a new interpreter.

    Returns the JSON on the last line of its standard output, and its standard
    error.
    """
    result = run_process(script, *args)
    return json.loads(result.stdout.splitlines()[-1]), result.stderr


LOGS_A_FAILING_REQUEST = """
import json
import sys

from fastapi.testclient import TestClient
from rn_forge.commons.logging.settings import LogSettings
from rn_forge.commons.tracing import setup_tracing
from rn_forge.fastapi import FastApiApp

LogSettings(log_format=sys.argv[1]).initialize_logging("app")
setup_tracing()
app = FastApiApp()


@app.get("/boom")
def boom():
    raise RuntimeError("boom")


with TestClient(app, raise_server_exceptions=False) as client:
    body = client.get("/boom").json()

print(json.dumps(body["traceId"]))
"""

CALLS_INITIALIZE_APP = """
import json

from fastapi.testclient import TestClient
from rn_forge.commons.startup import initialize_app
from rn_forge.fastapi import FastApiApp

initialize_app("app")
app = FastApiApp()


@app.get("/orders")
def orders():
    return {}


with TestClient(app) as client:
    response = client.get("/orders")

print(json.dumps(response.headers["traceresponse"]))
"""

RECEIVES_A_TRACEPARENT = """
import json
import sys

from fastapi.testclient import TestClient
from opentelemetry import trace
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from rn_forge.commons.tracing import setup_tracing
from rn_forge.fastapi import FastApiApp

setup_tracing()
exporter = InMemorySpanExporter()
trace.get_tracer_provider().add_span_processor(SimpleSpanProcessor(exporter))
app = FastApiApp()


@app.get("/boom")
def boom():
    raise RuntimeError("boom")


with TestClient(app, raise_server_exceptions=False) as client:
    body = client.get("/boom", headers={"traceparent": sys.argv[1]}).json()

print(json.dumps({
    "traceId": body["traceId"],
    "exported": len(exporter.get_finished_spans()),
}))
"""

HAS_NO_PROVIDER = """
import json
from contextlib import asynccontextmanager

from fastapi.testclient import TestClient
from rn_forge.fastapi import FastApiApp

events = []


@asynccontextmanager
async def lifespan(app):
    events.append("opened")
    try:
        yield
    finally:
        events.append("closed")


app = FastApiApp(lifespan=lifespan)
message = None
try:
    with TestClient(app):
        events.append("served")
except RuntimeError as error:
    message = str(error)

print(json.dumps({"message": message, "events": events}))
"""

HAS_A_PROVIDER = """
import json
import sys
from contextlib import asynccontextmanager

from fastapi.testclient import TestClient
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import SpanKind
from rn_forge.fastapi import FastApiApp

when = sys.argv[1]
exporter = InMemorySpanExporter()


def configure():
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    trace.set_tracer_provider(provider)


@asynccontextmanager
async def lifespan(app):
    if when == "in_lifespan":
        configure()
    yield


if when == "before":
    configure()
app = FastApiApp(lifespan=lifespan)
if when == "after":
    configure()


@app.get("/orders")
def orders():
    return {}


with TestClient(app) as client:
    status = client.get("/orders").status_code

print(json.dumps({
    "status": status,
    "servers": sum(
        span.kind == SpanKind.SERVER for span in exporter.get_finished_spans()
    ),
}))
"""

TURNS_TRACING_OFF = """
import json

from fastapi.testclient import TestClient
from opentelemetry import trace
from rn_forge.fastapi import AppConfig, FastApiApp

app = FastApiApp(AppConfig(tracing=False))
valid = []


@app.get("/boom")
def boom():
    valid.append(trace.get_current_span().get_span_context().is_valid)
    raise RuntimeError("boom")


with TestClient(app, raise_server_exceptions=False) as client:
    body = client.get("/boom").json()

print(json.dumps({"valid": valid, "traceId": body["traceId"]}))
"""

INSTRUMENTS_FIRST = """
import json
import logging

from opentelemetry import trace
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import SpanKind

exporter = InMemorySpanExporter()
provider = TracerProvider()
provider.add_span_processor(SimpleSpanProcessor(exporter))
trace.set_tracer_provider(provider)

warnings = []


class Capture(logging.Handler):
    def emit(self, record):
        warnings.append(record.getMessage())


logging.getLogger("opentelemetry").addHandler(Capture(logging.WARNING))
FastAPIInstrumentor().instrument()

# Imported after instrument(), which replaces the class FastApiApp subclasses.
from fastapi.testclient import TestClient
from rn_forge.fastapi import FastApiApp

app = FastApiApp()


@app.get("/orders")
def orders():
    return {}


with TestClient(app) as client:
    client.get("/orders")

print(json.dumps({
    "warnings": warnings,
    "servers": sum(
        span.kind == SpanKind.SERVER for span in exporter.get_finished_spans()
    ),
}))
"""


@pytest.mark.parametrize("log_format", ["text", "json"])
def test_one_trace_id_in_the_body_and_the_log(log_format):
    trace_id, logged = run_script(LOGS_A_FAILING_REQUEST, log_format)

    assert_that(trace_id).matches(r"^[0-9a-f]{32}$")
    for event in ("request.complete", "problem.server_error"):
        lines = [line for line in logged.splitlines() if event in line]
        assert_that(lines).described_as(event).is_length(1)
        assert_that(re.findall(trace_id, lines[0])).described_as(event).is_not_empty()


@pytest.mark.parametrize(
    ("flags", "exported"), [("01", True), ("00", False)], ids=["sampled", "unsampled"]
)
def test_an_incoming_traceparent_is_kept(flags, exported):
    trace_id = "4bf92f3577b34da6a3ce929d0e0e4736"

    result, _ = run_script(
        RECEIVES_A_TRACEPARENT, f"00-{trace_id}-00f067aa0ba902b7-{flags}"
    )

    assert_that(result["traceId"]).is_equal_to(trace_id)
    assert_that(result["exported"] > 0).is_equal_to(exported)


def test_initialize_app_is_enough():
    output = run_process(CALLS_INITIALIZE_APP).stdout.splitlines()

    trace_id = json.loads(output[-1]).split("-")[1]
    lines = [line for line in output if "request.complete" in line]
    assert_that(lines).is_length(1)
    assert_that(lines[0]).contains(trace_id)


def test_no_provider_fails_at_startup():
    result, _ = run_script(HAS_NO_PROVIDER)

    assert_that(result["events"]).is_equal_to(["opened", "closed"])
    ways_out = (
        "rn_forge.commons.startup.initialize_app()",
        "setup_tracing()",
        "tracing backend",
        "AppConfig(tracing=False)",
    )
    assert_that(result["message"]).contains(*ways_out)
    assert_that(sorted(ways_out, key=result["message"].index)).is_equal_to(
        list(ways_out)
    )


@pytest.mark.parametrize("when", ["before", "after", "in_lifespan"])
def test_it_starts_with_a_provider(when):
    result, _ = run_script(HAS_A_PROVIDER, when)

    assert_that(result).is_equal_to({"status": 200, "servers": 1})


def test_tracing_off_needs_no_provider():
    result, _ = run_script(TURNS_TRACING_OFF)

    assert_that(result).is_equal_to({"valid": [False], "traceId": None})


def test_an_instrumented_application_is_left_alone():
    result, _ = run_script(INSTRUMENTS_FIRST)

    assert_that(result).is_equal_to({"warnings": [], "servers": 1})
