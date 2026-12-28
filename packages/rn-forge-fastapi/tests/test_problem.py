"""Tests for rn_forge.fastapi.problem."""

import logging
import traceback

import pytest
from assertpy import assert_that
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from rn_forge.commons.logging import AppLogger, replace_server_access_log
from rn_forge.fastapi import AppConfig, log_server_errors, register_problem_handlers
from rn_forge.fastapi.problem import _validation_errors
from rn_forge.web import (
    AUTH_FAILED_DETAIL,
    GENERIC_SERVER_DETAIL,
    PROBLEM_MEDIA_TYPE,
    REQUIRED_FIELD_DETAIL,
    AuthenticationFailed,
    DomainConflict,
    PermissionDenied,
    ProblemType,
    WireModel,
    default_registry,
)

pytestmark = pytest.mark.unit

CORE_MEMBERS = {"type", "title", "status", "detail", "instance", "traceId"}
TRACEPARENT = "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"


class Payload(WireModel):
    display_name: str


class OrderLocked(Exception):
    pass


class ChangedConflict(DomainConflict):
    def problem_extensions(self):
        return {"changed_paths": [1]}


def build(*, tracing=True, registry=None, log=None, raise_server_exceptions=False):
    app = FastAPI(telemetry={"tracing": False})
    register_problem_handlers(app, registry=registry, realm="api", log=log)

    @app.get("/conflict")
    async def conflict():
        raise DomainConflict("Order already dispatched")

    @app.get("/changed")
    async def changed():
        raise ChangedConflict("Plan is stale")

    @app.get("/gone")
    async def gone():
        raise HTTPException(status_code=404)

    @app.post("/validate")
    async def validate(body: Payload):
        return {}

    @app.get("/boom")
    async def boom():
        return 1 / 0

    @app.get("/locked")
    async def locked():
        raise OrderLocked("Order 17 is locked")

    @app.get("/unauthenticated")
    async def unauthenticated():
        raise AuthenticationFailed("token expired at 12:00")

    @app.get("/forbidden")
    async def forbidden():
        raise PermissionDenied("The authenticated principal lacks the required access")

    if tracing:
        FastAPIInstrumentor.instrument_app(app)
    return TestClient(app, raise_server_exceptions=raise_server_exceptions)


def assert_problem(response, status):
    assert_that(response.status_code).is_equal_to(status)
    assert_that(response.headers["content-type"]).is_equal_to(PROBLEM_MEDIA_TYPE)
    body = response.json()
    assert_that(set(body)).contains(*CORE_MEMBERS)
    assert_that(body["status"]).is_equal_to(status)
    return body


def test_a_registered_exception_renders_its_row():
    response = build().get("/conflict", headers={"traceparent": TRACEPARENT})
    body = assert_problem(response, 409)
    assert_that(body["detail"]).is_equal_to("Order already dispatched")
    assert_that(body["instance"]).is_equal_to("/conflict")
    assert_that(body["traceId"]).is_equal_to("4bf92f3577b34da6a3ce929d0e0e4736")


def test_exception_extension_keys_are_camel_cased():
    body = assert_problem(build().get("/changed"), 409)
    assert_that(body["changedPaths"]).is_equal_to([1])
    assert_that(body).does_not_contain_key("changed_paths")


def test_a_registered_exception_is_handled_not_re_raised():
    """Keyed on its own class, the handler runs in ExceptionMiddleware and swallows it."""
    client = build(raise_server_exceptions=True)
    assert_problem(client.get("/conflict"), 409)


def test_an_application_row_registered_first_is_honoured():
    registry = default_registry().register(
        OrderLocked, ProblemType("order-locked", 423, "Locked")
    )
    body = assert_problem(
        build(registry=registry, raise_server_exceptions=True).get("/locked"), 423
    )
    assert_that(body["detail"]).is_equal_to("Order 17 is locked")


def test_a_bare_http_exception_maps_through_its_status():
    body = assert_problem(build().get("/gone"), 404)
    assert_that(body["title"]).is_equal_to("Not Found")
    assert_that(body["detail"]).is_equal_to("Not Found")


def test_a_routing_404_is_a_problem_body():
    assert_problem(build().get("/nowhere"), 404)


def test_a_routing_405_keeps_its_allow_header():
    response = build().get("/validate")
    body = assert_problem(response, 405)
    assert_that(body["title"]).is_equal_to("Method Not Allowed")
    assert_that(response.headers["allow"]).is_equal_to("POST")


def test_a_validation_error_is_rfc6901_pointers():
    body = assert_problem(build().post("/validate", json={}), 422)
    assert_that(body["title"]).is_equal_to("Unprocessable Content")
    assert_that(body["detail"]).is_equal_to("Validation Error")
    assert_that(body["errors"]).is_equal_to(
        [{"pointer": "/displayName", "detail": "This field is required."}]
    )


def test_an_unhandled_exception_is_a_500_that_leaks_nothing():
    records = []
    response = build(log=lambda event, context: records.append((event, context))).get(
        "/boom", headers={"traceparent": TRACEPARENT}
    )
    body = assert_problem(response, 500)
    assert_that(body["detail"]).is_equal_to(GENERIC_SERVER_DETAIL)
    assert_that(response.text).does_not_contain("division")
    [(event, context)] = records
    assert_that(event).is_equal_to("problem.server_error")
    assert_that(context["exc"]).is_instance_of(ZeroDivisionError)
    assert_that(context["trace_id"]).is_equal_to("4bf92f3577b34da6a3ce929d0e0e4736")


def test_the_500_path_still_carries_the_trace_id():
    """ServerErrorMiddleware sits inside the OTel instrumentation's span."""
    response = build().get("/boom", headers={"traceparent": TRACEPARENT})
    assert_that(response.json()["traceId"]).is_equal_to(
        "4bf92f3577b34da6a3ce929d0e0e4736"
    )


def test_without_tracing_the_body_still_carries_a_null_trace_id():
    body = assert_problem(build(tracing=False).get("/conflict"), 409)
    assert_that(body["traceId"]).is_none()


def test_a_401_carries_the_challenge_and_not_the_reason():
    response = build().get("/unauthenticated")
    body = assert_problem(response, 401)
    assert_that(body["detail"]).is_equal_to(AUTH_FAILED_DETAIL)
    assert_that(response.text).does_not_contain("expired")
    assert_that(response.headers["www-authenticate"]).is_equal_to('Bearer realm="api"')


def test_a_403_carries_no_challenge():
    response = build().get("/forbidden")
    assert_problem(response, 403)
    assert_that("www-authenticate" in response.headers).is_false()


def test_nothing_is_registered_until_asked():
    app = FastAPI()
    before = dict(app.exception_handlers)
    register_problem_handlers(app)
    assert_that(len(app.exception_handlers)).is_greater_than(len(before))


# --- pydantic errors to field errors ---------------------------------------


def test_validation_errors_from_pydantic():
    """A missing field reads the same detail DRF gives it."""
    raw = [
        {"loc": ("body", "name"), "msg": "Field required", "type": "missing"},
        {"loc": ("body", "items", 0, "qty"), "msg": "must be > 0"},
    ]
    assert_that(_validation_errors(raw)).is_equal_to(
        [
            {"pointer": "/name", "detail": REQUIRED_FIELD_DETAIL},
            {"pointer": "/items/0/qty", "detail": "must be > 0"},
        ]
    )


def test_validation_errors_keep_the_prefix_of_a_non_body_location():
    raw = [{"loc": ("query", "pageSize"), "msg": "Input should be a valid integer"}]
    assert_that(_validation_errors(raw)).is_equal_to(
        [{"pointer": "/query/pageSize", "detail": "Input should be a valid integer"}]
    )


def test_validation_errors_handle_an_empty_loc():
    assert_that(_validation_errors([{"loc": (), "msg": "bad"}])).is_equal_to(
        [{"pointer": "", "detail": "bad"}]
    )


class _Capture(logging.Handler):
    def __init__(self) -> None:
        super().__init__()
        self.records: list[logging.LogRecord] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.records.append(record)


@pytest.fixture
def captured():
    logger = AppLogger.get_logger("tests.fastapi.log_server_errors")
    handler = _Capture()
    logger.addHandler(handler)
    logger.setLevel(logging.DEBUG)
    logger.propagate = False
    yield logger, handler
    logger.removeHandler(handler)


def test_log_server_errors_logs_a_5xx_with_the_original_traceback(captured):
    logger, handler = captured
    response = build(log=log_server_errors(logger)).get(
        "/boom", headers={"traceparent": TRACEPARENT}
    )

    assert_problem(response, 500)
    assert_that(response.text).does_not_contain("Traceback")
    assert_that(response.text).does_not_contain("division")
    [record] = handler.records
    assert_that(record.levelno).is_equal_to(logging.ERROR)
    assert_that(record.getMessage()).is_equal_to("problem.server_error")
    assert_that(record.__dict__["http.response.status_code"]).is_equal_to(500)
    assert_that(record.__dict__["url.path"]).is_equal_to("/boom")
    assert_that(record.__dict__["trace_id"]).is_equal_to(
        "4bf92f3577b34da6a3ce929d0e0e4736"
    )
    assert record.exc_info is not None
    frames = traceback.format_exception(*record.exc_info)
    assert_that("".join(frames)).contains("in boom", "ZeroDivisionError")


def test_log_server_errors_records_nothing_for_a_4xx(captured):
    logger, handler = captured
    client = build(log=log_server_errors(logger))

    assert_that(client.get("/conflict").status_code).is_equal_to(409)
    assert_that(client.get("/gone").status_code).is_equal_to(404)
    assert_that(handler.records).is_empty()


def test_log_server_errors_uses_the_http_logger(caplog: pytest.LogCaptureFixture):
    build(tracing=False, log=log_server_errors()).get("/boom")

    [record] = [r for r in caplog.records if r.exc_info]
    assert_that(record.name).is_equal_to("rn_forge.http")
    assert_that(record.__dict__).does_not_contain_key("trace_id")


def test_app_config_logs_server_errors_by_default():
    assert_that(AppConfig().log).is_not_none()


@pytest.fixture
def server_errors():
    logger = logging.getLogger("uvicorn.error")
    filters = list(logger.filters)
    logger.filters.clear()
    handler = _Capture()
    logger.addHandler(handler)
    yield logger, handler
    logger.removeHandler(handler)
    logger.filters[:] = filters


@pytest.mark.parametrize(
    ("sink", "level", "dropped"),
    [
        ("pykit", logging.DEBUG, True),
        ("none", logging.DEBUG, False),
        ("pykit", logging.CRITICAL + 1, False),
        ("own", logging.DEBUG, False),
    ],
    ids=["logged", "log-none", "logger-off", "own-sink"],
)
def test_the_sink_marks_what_it_logged(captured, server_errors, sink, level, dropped):
    logger, _ = captured
    logger.setLevel(level)
    server_logger, handler = server_errors
    log = {
        "pykit": log_server_errors(logger),
        "none": AppConfig(log=None).log,
        "own": lambda event, context: None,
    }[sink]
    replace_server_access_log()

    with pytest.raises(ZeroDivisionError) as raised:
        build(log=log, raise_server_exceptions=True).get("/boom")
    server_logger.error("Exception in ASGI application", exc_info=raised.value)

    assert_that(handler.records).is_length(0 if dropped else 1)
