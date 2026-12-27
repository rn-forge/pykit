"""Tests for standard FastAPI application construction."""

import asyncio
import logging
import logging.config
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import pytest
from assertpy import assert_that
from fastapi import APIRouter, FastAPI, Request
from fastapi.testclient import TestClient
from opentelemetry import trace
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import SpanKind
from rn_forge.commons import AppLogger
from rn_forge.commons.logging import LogOptions, options
from rn_forge.fastapi import AppConfig, CorsPolicy, FastApiApp
from rn_forge.web import (
    API_CATALOG_PATH,
    DOCS_PATH,
    LEGACY_LIVENESS_PATH,
    LINKSET_MEDIA_TYPE,
    LIVENESS_PATH,
    OPENAPI_PATH,
    READINESS_PATH,
    CheckResult,
    ProblemType,
    default_registry,
)

pytestmark = pytest.mark.unit


def test_fastapi_app_installs_the_standard_adapters():
    router = APIRouter()

    @router.get("/orders")
    async def orders() -> dict[str, str]:
        return {"id": "1"}

    @router.get("/locked")
    async def locked() -> None:
        raise OrderLocked()

    registry = default_registry().register(
        OrderLocked, ProblemType("order-locked", 423, "Locked")
    )
    app = FastApiApp(
        AppConfig(
            registry=registry,
            checks={"db": lambda: True},
            required_checks=("db",),
        ),
        routers=(router,),
        title="Orders",
    )

    client = TestClient(app, raise_server_exceptions=False)
    assert_that(client.get("/healthz").json()).is_equal_to({"status": "pass"})
    assert_that(client.get("/readyz").status_code).is_equal_to(200)
    assert_that(client.get("/orders").json()).is_equal_to({"id": "1"})
    assert_that(client.get("/locked").status_code).is_equal_to(423)
    schema = client.get("/openapi.json").json()
    assert_that(schema["openapi"]).is_equal_to("3.1.0")
    assert_that(schema["components"]["schemas"]).contains_key("ProblemDetail")
    assert_that(isinstance(app, FastAPI)).is_true()


class OrderLocked(Exception):
    pass


def test_fastapi_app_is_a_fastapi_instance_with_its_config_attached():
    config = AppConfig()
    app = FastApiApp(config)
    assert_that(isinstance(app, FastAPI)).is_true()
    assert_that(app.config).is_same_as(config)


def test_fastapi_app_with_no_argument_uses_a_default_config():
    app = FastApiApp()
    assert_that(app.config).is_instance_of(AppConfig)
    assert_that(TestClient(app).get("/healthz").status_code).is_equal_to(200)


def test_generate_unique_id_function_is_overridable():
    def custom_operation_id(route: Any) -> str:
        return f"custom_{route.name}"

    app = FastApiApp(generate_unique_id_function=custom_operation_id)
    router = APIRouter()

    @router.get("/thing")
    async def thing() -> dict[str, str]:
        return {}

    app.include_router(router)
    schema = TestClient(app).get("/openapi.json").json()
    assert_that(schema["paths"]["/thing"]["get"]["operationId"]).is_equal_to(
        "custom_thing"
    )


def test_a_subclass_of_fastapi_app_constructs_and_serves():
    class MyApp(FastApiApp):
        pass

    app = MyApp(AppConfig(checks={"db": lambda: True}, required_checks=("db",)))
    assert_that(TestClient(app).get("/readyz").status_code).is_equal_to(200)


def test_required_check_timeout_and_optional_failure_keep_health_semantics():
    async def hung() -> None:
        await asyncio.Event().wait()

    app = FastApiApp(
        AppConfig(
            checks={"db": hung, "queue": lambda: CheckResult(status="fail")},
            required_checks=("db",),
            check_timeout=0.01,
        )
    )
    response = TestClient(app).get("/readyz")
    assert_that(response.status_code).is_equal_to(503)
    assert_that(response.json()["checks"]["queue"]["status"]).is_equal_to("fail")


def test_lifespan_and_each_configuration_stay_with_its_own_app():
    events: list[str] = []

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        events.append("start")
        yield
        events.append("stop")

    first = FastApiApp(
        AppConfig(checks={"db": lambda: False}, required_checks=("db",)),
        lifespan=lifespan,
    )
    second = FastApiApp(AppConfig(checks={"db": lambda: True}, required_checks=("db",)))

    with TestClient(first) as client:
        assert_that(client.get("/readyz").status_code).is_equal_to(503)
    assert_that(events).is_equal_to(["start", "stop"])
    assert_that(TestClient(second).get("/readyz").status_code).is_equal_to(200)


def test_openapi_and_docs_defaults_equal_the_web_constants():
    app = FastApiApp()
    assert_that(app.openapi_url).is_equal_to(OPENAPI_PATH)
    assert_that(app.docs_url).is_equal_to(DOCS_PATH)


def test_the_api_catalog_is_served_by_default():
    client = TestClient(FastApiApp())
    body = client.get(API_CATALOG_PATH).json()
    assert_that(body).is_equal_to(
        {
            "linkset": [
                {
                    "anchor": "/",
                    "service-desc": [{"href": OPENAPI_PATH}],
                    "service-doc": [{"href": DOCS_PATH}],
                    "status": [{"href": "/readyz"}],
                }
            ]
        }
    )
    assert_that(client.get(API_CATALOG_PATH).headers["content-type"]).is_equal_to(
        LINKSET_MEDIA_TYPE
    )
    assert_that(client.head(API_CATALOG_PATH).status_code).is_equal_to(200)


def test_the_api_catalog_is_excluded_from_the_openapi_document():
    schema = TestClient(FastApiApp()).get(OPENAPI_PATH).json()
    assert_that(schema["paths"]).does_not_contain_key(API_CATALOG_PATH)


def test_the_api_catalog_can_be_disabled():
    client = TestClient(FastApiApp(AppConfig(api_catalog=False)))
    assert_that(client.get(API_CATALOG_PATH).status_code).is_equal_to(404)


def test_security_headers_are_installed_by_default():
    response = TestClient(FastApiApp()).get("/healthz")
    assert_that(response.headers["cache-control"]).is_equal_to("no-store")
    assert_that(response.headers["content-security-policy"]).is_equal_to(
        "frame-ancestors 'none'"
    )
    assert_that(response.headers["x-content-type-options"]).is_equal_to("nosniff")
    assert_that(response.headers["x-frame-options"]).is_equal_to("DENY")
    assert_that(response.headers["referrer-policy"]).is_equal_to("no-referrer")
    assert_that(response.headers).does_not_contain_key("strict-transport-security")


def test_security_headers_can_be_disabled():
    response = TestClient(FastApiApp(AppConfig(security_headers=False))).get("/healthz")
    assert_that(response.headers).does_not_contain_key("cache-control")


def test_hsts_is_opt_in():
    response = TestClient(FastApiApp(AppConfig(hsts=True))).get("/healthz")
    assert_that(response.headers["strict-transport-security"]).is_equal_to(
        "max-age=31536000; includeSubDomains"
    )


def test_no_cors_policy_means_no_cors_middleware():
    response = TestClient(FastApiApp()).get(
        "/healthz", headers={"Origin": "https://example.com"}
    )
    assert_that(response.headers).does_not_contain_key("access-control-allow-origin")


def test_cors_is_applied_and_is_outermost():
    """The 404 problem response still carries CORS headers, proving the ordering."""
    app = FastApiApp(AppConfig(cors=CorsPolicy(allow_origins=("https://example.com",))))
    response = TestClient(app, raise_server_exceptions=False).get(
        "/nope", headers={"Origin": "https://example.com"}
    )
    assert_that(response.status_code).is_equal_to(404)
    assert_that(response.headers["access-control-allow-origin"]).is_equal_to(
        "https://example.com"
    )


def test_a_subclass_can_extend_openapi_through_super():
    """R1.2's composition: extend the repair rather than patch an attribute."""

    class MyApp(FastApiApp):
        def openapi(self):
            schema = super().openapi()
            schema["info"]["x-extra"] = "yes"
            return schema

    app = MyApp()
    schema = TestClient(app).get("/openapi.json").json()
    assert_that(schema["info"]["x-extra"]).is_equal_to("yes")
    assert_that(schema["components"]["schemas"]).contains_key("ProblemDetail")


@pytest.fixture
def spans():
    exporter = InMemorySpanExporter()
    provider = trace.get_tracer_provider()
    processor = SimpleSpanProcessor(exporter)
    provider.add_span_processor(processor)  # type: ignore[attr-defined]
    yield exporter
    processor.shutdown()


def test_tracing_off_records_no_span(spans):
    client = TestClient(FastApiApp(config=AppConfig(tracing=False)))
    client.get("/healthz")
    assert_that([span.name for span in spans.get_finished_spans()]).is_empty()


def test_tracing_on_records_one_server_span(spans):
    client = TestClient(FastApiApp(config=AppConfig(tracing=True)))
    client.get("/healthz")
    kinds = [span.kind for span in spans.get_finished_spans()]
    assert_that(kinds.count(SpanKind.SERVER)).is_equal_to(1)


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
def server_logging():
    names = ("uvicorn", "uvicorn.error", "uvicorn.access")
    saved = {name: _logger_state(name) for name in names}
    AppLogger._configured = False
    yield
    AppLogger._configured = False
    logging.getLogger().handlers.clear()
    for name, (handlers, level, propagate) in saved.items():
        logger = logging.getLogger(name)
        logger.handlers[:] = handlers
        logger.setLevel(level)
        logger.propagate = propagate


@pytest.mark.usefixtures("server_logging")
def test_uvicorn_errors_are_captured_when_the_app_starts(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
):
    AppLogger.initialize(
        root_logger_name="test",
        level=logging.INFO,
        file=str(tmp_path / "app.log"),
        enable_color=False,
    )
    app = FastApiApp()
    logging.config.dictConfig(UVICORN_LOGGING)

    with TestClient(app):
        logging.getLogger("uvicorn.error").error("server exploded")

    assert_that(capsys.readouterr().err.count("server exploded")).is_equal_to(1)
    assert_that(
        (tmp_path / "app.log").read_text().count("server exploded")
    ).is_equal_to(1)


@pytest.mark.usefixtures("server_logging")
def test_startup_leaves_uvicorn_alone_without_app_logging():
    app = FastApiApp()
    logging.config.dictConfig(UVICORN_LOGGING)
    before = _logger_state("uvicorn")

    with TestClient(app):
        assert_that(_logger_state("uvicorn")).is_equal_to(before)


def test_on_startup_handlers_and_lifespan_state_survive():
    events: list[str] = []

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        yield {"greeting": "hello"}

    router = APIRouter()

    @router.get("/greeting")
    async def greeting(request: Request) -> dict[str, str]:
        return {"greeting": request.state.greeting}

    with TestClient(FastApiApp(on_startup=[lambda: events.append("startup")])):
        assert_that(events).is_equal_to(["startup"])
    with TestClient(FastApiApp(routers=(router,), lifespan=lifespan)) as client:
        assert_that(client.get("/greeting").json()).is_equal_to({"greeting": "hello"})


@pytest.fixture
def http_log(caplog: pytest.LogCaptureFixture) -> pytest.LogCaptureFixture:
    caplog.set_level(logging.DEBUG, logger="rn_forge.http")
    return caplog


def _completed(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    return [
        record
        for record in caplog.records
        if record.name == "rn_forge.http" and record.msg == "request.complete"
    ]


def _raising_app(config: AppConfig | None = None) -> TestClient:
    router = APIRouter()

    @router.get("/boom")
    async def boom() -> None:
        raise RuntimeError("boom")

    app = FastApiApp(config, routers=(router,))
    return TestClient(app, raise_server_exceptions=False)


@pytest.mark.parametrize(
    ("method", "path", "body", "status"),
    [
        ("GET", "/openapi.json", None, 200),
        ("GET", "/nope", None, 404),
        ("POST", "/nope", b"x" * 1_048_577, 413),
    ],
)
def test_requests_are_logged_by_default(http_log, method, path, body, status):
    TestClient(FastApiApp()).request(method, path, content=body)

    [record] = _completed(http_log)
    assert_that(record.levelno).is_equal_to(logging.INFO)
    assert_that(record.__dict__["http.response.status_code"]).is_equal_to(status)


def test_a_cors_preflight_is_logged(http_log):
    app = FastApiApp(AppConfig(cors=CorsPolicy(allow_origins=("https://example.com",))))
    TestClient(app).options(
        "/nope",
        headers={
            "Origin": "https://example.com",
            "Access-Control-Request-Method": "GET",
        },
    )

    [record] = _completed(http_log)
    assert_that(record.__dict__["http.request.method"]).is_equal_to("OPTIONS")


def test_a_route_that_raises_logs_one_traceback(http_log):
    _raising_app().get("/boom")

    [error] = [record for record in http_log.records if record.exc_info]
    assert_that(error.levelno).is_equal_to(logging.ERROR)
    [complete] = _completed(http_log)
    assert_that(complete.__dict__["http.response.status_code"]).is_equal_to(500)


@pytest.mark.parametrize(
    ("config", "path"),
    [
        (AppConfig(), LIVENESS_PATH),
        (AppConfig(), READINESS_PATH),
        (AppConfig(), LEGACY_LIVENESS_PATH),
        (AppConfig(liveness_path="/alive"), "/alive"),
    ],
)
def test_health_paths_log_at_debug(http_log, config, path):
    TestClient(FastApiApp(config)).get(path)

    [record] = _completed(http_log)
    assert_that(record.levelno).is_equal_to(logging.DEBUG)


def test_log_none_logs_no_traceback(http_log):
    _raising_app(AppConfig(log=None)).get("/boom")

    assert_that([r for r in http_log.records if r.exc_info]).is_empty()
    assert_that(_completed(http_log)).is_length(1)


def test_bodies_are_logged_on_request(caplog, monkeypatch):
    monkeypatch.setattr(options, "_current", LogOptions(http_bodies=True))
    caplog.set_level(logging.DEBUG, logger="rn_forge.http")
    app = FastApiApp()

    @app.post("/login")
    async def login(payload: dict[str, str]) -> dict[str, str]:
        return payload

    sent = {"user": "ann", "password": "sekret"}
    response = TestClient(app).post("/login", json=sent)

    assert_that(response.json()).is_equal_to(sent)
    (record,) = [r for r in caplog.records if r.getMessage() == "request.complete"]
    for key in ("http.request.body", "http.response.body"):
        assert_that(record.__dict__[key]).contains("ann", "[redacted]")
        assert_that(record.__dict__[key]).does_not_contain("sekret")
