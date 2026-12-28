"""Tests for calling ``initialize_app()`` before Django loads.

Logging, a tracer provider and Django's settings are set once per process, so
each case runs in its own.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from assertpy import assert_that

pytestmark = pytest.mark.unit

SETTINGS = """
from django.http import JsonResponse
from django.urls import path

SECRET_KEY = "startup-tests"
ALLOWED_HOSTS = ["testserver"]
ROOT_URLCONF = __name__
MIDDLEWARE = ["rn_forge.django.middleware.RequestLogMiddleware"]


def orders(request):
    return JsonResponse({})


urlpatterns = [path("orders", orders)]
"""

PROJECT_LOGGING = """
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "loggers": {"orders": {"handlers": ["console"], "level": "INFO"}},
}
"""

SERVES_A_REQUEST = """
import asyncio
import json
import sys
from wsgiref.util import setup_testing_defaults

from rn_forge.commons.startup import initialize_app
from rn_forge.django.tracing import instrument

initialize_app("app")
instrument()


def over_wsgi():
    from django.core.wsgi import get_wsgi_application

    application = get_wsgi_application()
    environ = {"PATH_INFO": "/orders", "HTTP_HOST": "testserver"}
    setup_testing_defaults(environ)
    sent = {}

    def start_response(status, headers, exc_info=None):
        sent.update({name.lower(): value for name, value in headers})

    response = application(environ, start_response)
    b"".join(response)
    response.close()
    return sent["traceresponse"]


async def over_asgi():
    from django.core.asgi import get_asgi_application

    application = get_asgi_application()
    scope = {
        "type": "http",
        "method": "GET",
        "path": "/orders",
        "query_string": b"",
        "headers": [(b"host", b"testserver")],
    }
    requests = [{"type": "http.request", "body": b"", "more_body": False}]
    sent = {}

    async def receive():
        if requests:
            return requests.pop()
        await asyncio.Event().wait()

    async def send(message):
        if message["type"] == "http.response.start":
            sent.update(
                {name.decode().lower(): value.decode()
                 for name, value in message["headers"]}
            )

    await application(scope, receive, send)
    return sent["traceresponse"]


header = over_wsgi() if sys.argv[1] == "wsgi" else asyncio.run(over_asgi())
print(json.dumps(header))
"""


@pytest.mark.parametrize("protocol", ["wsgi", "asgi"])
@pytest.mark.parametrize(
    "logging_settings", ["", PROJECT_LOGGING], ids=["default", "project"]
)
def test_it_works_before_django_loads(
    tmp_path: Path, protocol: str, logging_settings: str
):
    (tmp_path / "startup_settings.py").write_text(SETTINGS + logging_settings)
    env = {
        name: value
        for name, value in os.environ.items()
        if not name.startswith(("OTEL_", "LOG_"))
    }
    env["DJANGO_SETTINGS_MODULE"] = "startup_settings"
    env["PYTHONPATH"] = str(tmp_path)

    result = subprocess.run(
        [sys.executable, "-c", SERVES_A_REQUEST, protocol],
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    trace_id = json.loads(result.stdout.splitlines()[-1]).split("-")[1]
    lines = [line for line in result.stdout.splitlines() if "request.complete" in line]
    assert_that(lines).is_length(1)
    assert_that(lines[0]).contains(trace_id)
