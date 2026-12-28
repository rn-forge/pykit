"""Tests for setting a tracer provider with no tracing backend.

A provider can be set once per process, so each case runs in its own.
"""

import json
import os
import subprocess
import sys
from typing import Any

import pytest
from assertpy import assert_that

pytestmark = pytest.mark.unit


def run_script(script: str) -> Any:
    """Run *script* in a new interpreter and return the JSON on its last line."""
    env = {
        name: value
        for name, value in os.environ.items()
        if not name.startswith("OTEL_")
    }
    result = subprocess.run(
        [sys.executable, "-c", script],
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout.splitlines()[-1])


SETS_A_PROVIDER = """
import json

from opentelemetry import trace
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from rn_forge.commons.tracing import setup_tracing

setup_tracing()
provider = trace.get_tracer_provider()
processors = len(provider._active_span_processor._span_processors)
with trace.get_tracer("test").start_as_current_span("before") as span:
    valid = span.get_span_context().is_valid

exporter = InMemorySpanExporter()
provider.add_span_processor(SimpleSpanProcessor(exporter))
with trace.get_tracer("test").start_as_current_span("after"):
    pass

print(json.dumps({
    "valid": valid,
    "processors": processors,
    "exported": [span.name for span in exporter.get_finished_spans()],
}))
"""

KEEPS_A_PROVIDER = """
import json
import logging

from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider

from rn_forge.commons.tracing import setup_tracing

records = []


class Capture(logging.Handler):
    def emit(self, record):
        records.append([record.levelname, record.getMessage(), record.provider])


logger = logging.getLogger("rn_forge.tracing")
logger.setLevel(logging.INFO)
logger.addHandler(Capture())


class ApplicationProvider(TracerProvider):
    pass


provider = ApplicationProvider()
trace.set_tracer_provider(provider)
setup_tracing()

print(json.dumps({
    "kept": trace.get_tracer_provider() is provider,
    "records": records,
}))
"""

CALLS_TWICE = """
import json

from opentelemetry import trace

from rn_forge.commons.tracing import setup_tracing

setup_tracing()
first = trace.get_tracer_provider()
setup_tracing()

print(json.dumps({"same": trace.get_tracer_provider() is first}))
"""

WITHOUT_THE_SDK = """
import json
import sys

sys.modules["opentelemetry.sdk"] = None
sys.modules["opentelemetry.sdk.trace"] = None

from rn_forge.commons.tracing import setup_tracing

try:
    setup_tracing()
except ImportError as error:
    print(json.dumps(str(error)))
"""


def test_it_sets_a_provider_that_exports_nothing():
    result = run_script(SETS_A_PROVIDER)

    assert_that(result["valid"]).is_true()
    assert_that(result["processors"]).is_zero()
    assert_that(result["exported"]).is_equal_to(["after"])


def test_it_keeps_a_provider_that_is_set():
    result = run_script(KEEPS_A_PROVIDER)

    assert_that(result["kept"]).is_true()
    assert_that(result["records"]).is_equal_to(
        [["INFO", "tracing.provider_kept", "ApplicationProvider"]]
    )


def test_a_second_call_changes_nothing():
    assert_that(run_script(CALLS_TWICE)["same"]).is_true()


def test_without_the_sdk_it_names_the_extra():
    assert_that(run_script(WITHOUT_THE_SDK)).contains("rn-forge-commons[otel]")
