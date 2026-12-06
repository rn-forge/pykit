"""Tests for rn_forge.web.problem."""

import pytest
import rn_forge.web
from assertpy import assert_that
from opentelemetry import trace
from rn_forge.commons.exceptions import AppException
from rn_forge.web.auth import AUTH_FAILED_DETAIL
from rn_forge.web.exceptions import (
    AuthenticationFailed,
    BadRequest,
    DomainConflict,
    IdempotencyKeyReuse,
    NotFound,
    PermissionDenied,
    PreconditionRequired,
    ProblemError,
    RemoteProblem,
    ValidationFailed,
    VersionConflict,
    WebError,
)
from rn_forge.web.problem import (
    BLANK_TYPE,
    CONFLICT,
    GENERIC_SERVER_DETAIL,
    INTERNAL_ERROR,
    NOT_FOUND,
    PRECONDITION_FAILED,
    VALIDATION_ERROR,
    ProblemDetail,
    ProblemRegistry,
    ProblemType,
    default_registry,
    field_error,
    problem_from_body,
    render_problem,
    unmapped_exceptions,
)
from rn_forge.web.tracing import current_trace_id

_TRACER = trace.get_tracer(__name__)

pytestmark = pytest.mark.unit


# --- the wire shape -------------------------------------------------------


def test_as_body_flattens_extensions_to_the_top_level():
    problem = ProblemDetail(
        type="about:blank",
        title="Conflict",
        status=409,
        detail="nope",
        instance="/orders/1",
        extensions={"trace_id": "abc", "errors": [{"pointer": "/x"}]},
    )
    assert_that(problem.as_body()).is_equal_to(
        {
            "type": "about:blank",
            "title": "Conflict",
            "status": 409,
            "detail": "nope",
            "instance": "/orders/1",
            "trace_id": "abc",
            "errors": [{"pointer": "/x"}],
        }
    )


def test_core_members_win_a_collision_with_an_extension():
    problem = ProblemDetail(
        type="about:blank",
        title="Conflict",
        status=409,
        detail="nope",
        instance="/orders/1",
        extensions={"status": 500, "title": "Wrong"},
    )
    body = problem.as_body()
    assert_that(body["status"]).is_equal_to(409)
    assert_that(body["title"]).is_equal_to("Conflict")


def test_a_body_round_trips_and_extensions_are_a_property():
    body = {
        "type": "about:blank",
        "title": "Conflict",
        "status": 409,
        "detail": "nope",
        "instance": "/orders/1",
        "traceId": "abc",
    }
    problem = ProblemDetail.model_validate(body)
    assert_that(problem.as_body()).is_equal_to(body)
    assert_that(problem.extensions).is_equal_to({"traceId": "abc"})


# --- the registry ---------------------------------------------------------


def test_mro_resolution_finds_a_base_class_row():
    class AdapterConflict(DomainConflict):
        pass

    registry = default_registry()
    assert_that(registry.problem_for(AdapterConflict("x"))).is_equal_to(CONFLICT)


def test_the_most_derived_registration_wins_over_a_base():
    """VersionConflict subclasses DomainConflict; it must resolve to 412, not 409."""
    registry = default_registry()
    assert_that(registry.problem_for(VersionConflict("x"))).is_equal_to(
        PRECONDITION_FAILED
    )


def test_an_unregistered_exception_falls_back():
    registry = ProblemRegistry()
    assert_that(registry.problem_for(RuntimeError("x"))).is_equal_to(INTERNAL_ERROR)


def test_a_custom_fallback_is_honoured():
    row = ProblemType("teapot", 418, "I'm a teapot")
    registry = ProblemRegistry(fallback=row)
    assert_that(registry.problem_for(RuntimeError("x"))).is_equal_to(row)


def test_register_returns_self_for_chaining():
    registry = ProblemRegistry()
    assert_that(registry.register(RuntimeError, CONFLICT)).is_same_as(registry)


def test_type_is_about_blank_without_a_type_base():
    registry = default_registry()
    problem = registry.build(DomainConflict("clash"), instance="/x")
    assert_that(problem.type).is_equal_to(BLANK_TYPE)


def test_type_base_is_prefixed_to_the_slug():
    registry = default_registry(type_base="https://errors.example.com/")
    problem = registry.build(DomainConflict("clash"), instance="/x")
    assert_that(problem.type).is_equal_to("https://errors.example.com/conflict")


def test_default_registry_returns_independent_instances():
    first, second = default_registry(), default_registry()
    first.register(RuntimeError, CONFLICT)
    assert_that(second.problem_for(RuntimeError("x"))).is_equal_to(INTERNAL_ERROR)


@pytest.mark.parametrize(
    ("exc", "expected"),
    [
        (DomainConflict("x"), 409),
        (VersionConflict("x"), 412),
        (PreconditionRequired("x"), 428),
        (IdempotencyKeyReuse("x"), 422),
        (AuthenticationFailed("x"), 401),
        (PermissionDenied("x"), 403),
        (BadRequest("x"), 400),
        (NotFound("x"), 404),
        (ValidationFailed("x"), 422),
        (ValueError("x"), 500),
        (KeyError("x"), 500),
        (IndexError("x"), 500),
        (LookupError("x"), 500),
    ],
)
def test_default_registry_status_codes(exc, expected):
    assert_that(default_registry().problem_for(exc).status).is_equal_to(expected)


def test_the_new_classes_render_their_rows():
    registry = default_registry(type_base="https://errors.example.com/")
    cases = [
        (BadRequest("Bad id"), "bad-request", 400, "Bad id"),
        (NotFound("Order 7 not found"), "not-found", 404, "Order 7 not found"),
        (
            ValidationFailed("Trim range is empty"),
            "validation-error",
            422,
            "Trim range is empty",
        ),
    ]
    for exc, slug, status, detail in cases:
        body = registry.build(exc, instance="/x").as_body()
        assert_that(body["type"]).ends_with(slug)
        assert_that(body["status"]).is_equal_to(status)
        assert_that(body["detail"]).is_equal_to(detail)


def test_bad_request_and_validation_failed_carry_errors():
    registry = default_registry()
    for cls in (BadRequest, ValidationFailed):
        with_errors = cls("x", errors=[field_error(("end",), "must follow start")])
        body = registry.build(with_errors, instance="/x").as_body()
        assert_that(body["errors"]).is_equal_to(
            [{"pointer": "/end", "detail": "must follow start"}]
        )
        assert_that(
            registry.build(cls("x"), instance="/x").as_body()
        ).does_not_contain_key("errors")
    assert_that(
        registry.build(NotFound("x"), instance="/x").as_body()
    ).does_not_contain_key("errors")


@pytest.mark.parametrize("exc", [ValueError, KeyError, IndexError, LookupError])
def test_built_ins_are_never_client_errors(exc):
    registry = default_registry(type_base="https://errors.example.com/")

    body = registry.build(exc("x"), instance="/x").as_body()

    assert_that(body["status"]).is_equal_to(500)
    assert_that(body["type"]).ends_with("internal-error")
    assert_that(body["detail"]).is_equal_to(GENERIC_SERVER_DETAIL)


def test_every_public_web_error_has_a_row():
    """Every public ``WebError`` subclass resolves to a registered row."""
    # ProblemError is an application's base, registered by the application with
    # register_hierarchy, like the private _PointedError is left out.
    unmapped = [
        cls
        for cls in unmapped_exceptions(default_registry(), WebError)
        if not cls.__name__.startswith("_") and not issubclass(cls, ProblemError)
    ]
    assert_that(unmapped).is_equal_to([])


def test_new_classes_are_exported_from_the_facade():
    for name, cls in (
        ("BadRequest", BadRequest),
        ("NotFound", NotFound),
        ("ValidationFailed", ValidationFailed),
    ):
        assert_that(getattr(rn_forge.web, name)).is_same_as(cls)
        assert_that(rn_forge.web.__all__).contains(name)


def test_remote_problem_maps_to_502():
    upstream = problem_from_body(409, {"title": "Conflict", "status": 409})
    exc = RemoteProblem(upstream)
    assert_that(default_registry().problem_for(exc).status).is_equal_to(502)
    assert_that(exc.problem).is_equal_to(upstream)


# --- the 5xx detail policy ------------------------------------------------


def test_5xx_detail_is_suppressed():
    problem = default_registry().build(
        RuntimeError("connection string is postgres://user:hunter2@db"),
        instance="/x",
    )
    assert_that(problem.detail).is_equal_to(GENERIC_SERVER_DETAIL)
    assert_that(problem.detail).does_not_contain("hunter2")


def test_an_explicit_detail_overrides_the_5xx_policy():
    problem = default_registry().build(
        RuntimeError("boom"), instance="/x", detail="Upstream is down for maintenance."
    )
    assert_that(problem.detail).is_equal_to("Upstream is down for maintenance.")


def test_below_500_the_detail_is_the_exception_message():
    problem = default_registry().build(
        DomainConflict("Order dispatched"), instance="/x"
    )
    assert_that(problem.detail).is_equal_to("Order dispatched")


def test_an_empty_message_below_500_falls_back_to_the_title():
    problem = default_registry().build(DomainConflict(""), instance="/x")
    assert_that(problem.detail).is_equal_to("Conflict")


def test_build_carries_instance_and_extensions():
    problem = default_registry().build(
        DomainConflict("x"), instance="/orders/9", extensions={"trace_id": "abc"}
    )
    assert_that(problem.instance).is_equal_to("/orders/9")
    assert_that(problem.as_body()["traceId"]).is_equal_to("abc")


# --- exception-carried extensions and table audit -------------------------


def test_extensions_are_merged_from_the_exception():
    class TaggedConflict(DomainConflict):
        def problem_extensions(self):
            return {"current_version": 7}

    problem = default_registry().build(TaggedConflict("clash"), instance="/x")
    assert_that(problem.as_body()["currentVersion"]).is_equal_to(7)


def test_exception_extension_keys_are_camel_cased():
    class ChangedConflict(DomainConflict):
        def problem_extensions(self):
            return {"changed_paths": [1]}

    body = default_registry().build(ChangedConflict("clash"), instance="/x").as_body()
    assert_that(body["changedPaths"]).is_equal_to([1])
    assert_that(body).does_not_contain_key("changed_paths")


def test_explicit_extension_keys_are_camel_cased():
    body = (
        default_registry()
        .build(DomainConflict("x"), instance="/x", extensions={"retry_after": 5})
        .as_body()
    )
    assert_that(body["retryAfter"]).is_equal_to(5)
    assert_that(body).does_not_contain_key("retry_after")


def test_an_explicit_extension_overrides_the_exceptions_own():
    class TaggedConflict(DomainConflict):
        def problem_extensions(self):
            return {"current_version": 7}

    problem = default_registry().build(
        TaggedConflict("clash"), instance="/x", extensions={"current_version": 9}
    )
    assert_that(problem.as_body()["currentVersion"]).is_equal_to(9)


def test_nothing_is_merged_for_a_5xx_row():
    class TaggedError(RuntimeError):
        def problem_extensions(self):
            return {"leaked": "internal"}

    problem = default_registry().build(TaggedError("boom"), instance="/x")
    assert_that(problem.as_body()).does_not_contain_key("leaked")


def test_an_exception_without_the_method_is_unaffected():
    problem = default_registry().build(DomainConflict("clash"), instance="/x")
    assert_that(problem.as_body()).does_not_contain_key("current_version")


def test_unmapped_exceptions_finds_a_subclass_resolving_to_the_fallback():
    class Unregistered(RuntimeError):
        pass

    registry = ProblemRegistry().register(ValueError, CONFLICT)
    found = unmapped_exceptions(registry, RuntimeError, ValueError)
    assert_that(found).contains(Unregistered)


def test_unmapped_exceptions_excludes_a_subclass_resolving_through_its_base():
    class RegisteredChild(ValueError):
        pass

    registry = ProblemRegistry().register(ValueError, CONFLICT)
    found = unmapped_exceptions(registry, ValueError)
    assert_that(found).does_not_contain(RegisteredChild)


def test_fallback_property_returns_the_registrys_fallback_row():
    row = ProblemType("teapot", 418, "I'm a teapot")
    registry = ProblemRegistry(fallback=row)
    assert_that(registry.fallback).is_equal_to(row)


# --- the two normalizers --------------------------------------------------


def test_rows_is_a_read_only_view_in_registration_order():
    registry = (
        ProblemRegistry()
        .register(KeyError, CONFLICT)
        .register(ValueError, INTERNAL_ERROR)
    )
    assert_that(list(registry.rows())).is_equal_to([KeyError, ValueError])
    with pytest.raises(TypeError):
        registry.rows()[RuntimeError] = CONFLICT  # type: ignore[index]


def test_problem_for_status_prefers_the_first_registered_row():
    """A framework 404 must render exactly like a registered ``NotFound``."""
    assert_that(default_registry().problem_for_status(404).slug).is_equal_to(
        "not-found"
    )
    assert_that(default_registry().problem_for_status(404)).is_equal_to(NOT_FOUND)
    assert_that(default_registry().problem_for_status(422)).is_equal_to(
        VALIDATION_ERROR
    )
    assert_that(default_registry().problem_for_status(409)).is_equal_to(CONFLICT)


def test_problem_for_status_derives_an_unregistered_row_from_the_reason_phrase():
    row = default_registry().problem_for_status(405)
    assert_that(row).is_equal_to(
        ProblemType("method-not-allowed", 405, "Method Not Allowed")
    )


def test_problem_for_status_slugs_punctuated_phrases():
    assert_that(ProblemRegistry().problem_for_status(418).slug).is_equal_to(
        "i-m-a-teapot"
    )


def test_problem_for_status_without_a_reason_phrase_falls_back():
    assert_that(ProblemRegistry().problem_for_status(499)).is_equal_to(INTERNAL_ERROR)


def test_build_uses_an_explicit_row_instead_of_resolving_one():
    problem = default_registry().build(
        RuntimeError("Not Found"),
        instance="/x",
        problem=ProblemType("not-found", 404, "Not Found"),
    )
    assert_that(problem.status).is_equal_to(404)
    assert_that(problem.detail).is_equal_to("Not Found")


def test_field_error_builds_an_rfc6901_pointer():
    assert_that(field_error(("items", 1, "qty"), "must be > 0")).is_equal_to(
        {"pointer": "/items/1/qty", "detail": "must be > 0"}
    )


def test_field_error_with_an_empty_path_points_at_the_root():
    assert_that(field_error((), "bad")).is_equal_to({"pointer": "", "detail": "bad"})


def test_field_error_escapes_rfc6901_reserved_characters():
    assert_that(field_error(("a/b~c",), "bad")["pointer"]).is_equal_to("/a~1b~0c")


# --- the rendered response ------------------------------------------------


def test_render_problem_carries_the_current_trace_id():
    with _TRACER.start_as_current_span("test-span"):
        trace_id = current_trace_id()
        rendered = render_problem(
            default_registry(), DomainConflict("taken"), instance="/x"
        )
    assert_that(rendered.status).is_equal_to(409)
    assert_that(rendered.body["traceId"]).is_equal_to(trace_id)


def test_render_problem_carries_null_outside_a_span():
    rendered = render_problem(default_registry(), DomainConflict("x"), instance="/")
    assert_that(rendered.body["traceId"]).is_none()


def test_render_problem_masks_a_401_detail_and_adds_a_challenge():
    rendered = render_problem(
        default_registry(),
        AuthenticationFailed("signature expired"),
        instance="/x",
        detail="signature expired",
        realm="api",
    )
    assert_that(rendered.body["detail"]).is_equal_to(AUTH_FAILED_DETAIL)
    assert_that(rendered.headers["WWW-Authenticate"]).contains('realm="api"')


def test_render_problem_keeps_a_challenge_the_caller_supplied():
    rendered = render_problem(
        default_registry(),
        AuthenticationFailed("x"),
        instance="/x",
        headers={"www-authenticate": 'Basic realm="own"'},
    )
    assert_that(rendered.headers).is_equal_to({"www-authenticate": 'Basic realm="own"'})


def test_render_problem_never_challenges_a_403():
    rendered = render_problem(default_registry(), PermissionDenied("no"), instance="/")
    assert_that(rendered.headers).does_not_contain_key("WWW-Authenticate")


# --- the client-side direction --------------------------------------------


def test_problem_from_body_parses_a_complete_body():
    problem = problem_from_body(
        409,
        {
            "type": "https://e.example/conflict",
            "title": "Conflict",
            "status": 409,
            "detail": "already dispatched",
            "instance": "/orders/1",
            "order_id": 1,
        },
    )
    assert_that(problem.type).is_equal_to("https://e.example/conflict")
    assert_that(problem.status).is_equal_to(409)
    assert_that(problem.extensions).is_equal_to({"order_id": 1})


def test_problem_from_body_tolerates_an_empty_body():
    problem = problem_from_body(404, {})
    assert_that(problem.type).is_equal_to(BLANK_TYPE)
    assert_that(problem.status).is_equal_to(404)
    assert_that(problem.title).is_empty()


def test_problem_from_body_falls_back_to_the_http_status():
    """An upstream that omits `status`, or sends a non-integer one, must not 500 us."""
    assert_that(problem_from_body(503, {"status": "oops"}).status).is_equal_to(503)


def test_problem_from_body_round_trips_through_as_body():
    original = default_registry().build(DomainConflict("clash"), instance="/x")
    assert_that(problem_from_body(409, original.as_body())).is_equal_to(original)


def test_unsupported_media_type_is_415_with_accept_patch():
    from rn_forge.web.exceptions import UnsupportedMediaType
    from rn_forge.web.problem import UNSUPPORTED_MEDIA_TYPE, default_registry

    exc = UnsupportedMediaType()
    assert_that(default_registry().problem_for(exc)).is_equal_to(UNSUPPORTED_MEDIA_TYPE)
    assert_that(UNSUPPORTED_MEDIA_TYPE.status).is_equal_to(415)
    assert_that(exc.response_headers()).is_equal_to(
        {"Accept-Patch": "application/merge-patch+json"}
    )
    assert_that(exc.message).is_equal_to(
        "Use Content-Type: application/merge-patch+json for PATCH"
    )


def test_invalid_merge_patch_is_422():
    from rn_forge.web.exceptions import InvalidMergePatch
    from rn_forge.web.problem import default_registry

    assert_that(default_registry().problem_for(InvalidMergePatch()).status).is_equal_to(
        422
    )


# --- register_hierarchy ---------------------------------------------------


class _AppError(Exception):
    code = "app-error"
    status_code = 500


class _MissingThing(_AppError):
    code = "missing-thing"
    status_code = 404


class _MissingFile(_MissingThing):
    code = "missing-file"


class _Locked(_AppError):
    code = "locked"
    status_code = 409


class _Both(_MissingThing, _Locked):
    code = "both"
    status_code = 404


def test_register_hierarchy_resolves_each_class_to_its_own_row():
    registry = ProblemRegistry().register_hierarchy(_AppError)

    assert_that(registry.problem_for(_AppError())).is_equal_to(
        ProblemType("app-error", 500, "Internal Server Error")
    )
    assert_that(registry.problem_for(_MissingThing())).is_equal_to(
        ProblemType("missing-thing", 404, "Not Found")
    )
    assert_that(registry.problem_for(_MissingFile())).is_equal_to(
        ProblemType("missing-file", 404, "Not Found")
    )


def test_register_hierarchy_honours_a_subclass_status_override():
    class _Gone(_MissingThing):
        code = "gone"
        status_code = 410

    registry = ProblemRegistry().register_hierarchy(_AppError)

    assert_that(registry.problem_for(_Gone())).is_equal_to(
        ProblemType("gone", 410, "Gone")
    )


def test_register_hierarchy_reaches_a_diamond_class_once():
    registry = ProblemRegistry().register_hierarchy(_AppError)

    both = [cls for cls in registry.rows() if cls is _Both]
    assert_that(both).is_length(1)
    assert_that(registry.problem_for(_Both()).slug).is_equal_to("both")


def test_register_hierarchy_walks_base_first():
    registry = ProblemRegistry().register_hierarchy(_AppError)

    assert_that(next(iter(registry.rows()))).is_equal_to(_AppError)


def test_register_hierarchy_keeps_the_base_row_for_a_bare_status():
    class _Root(Exception):
        code = "root"
        status_code = 404

    class _Child(_Root):
        code = "child"

    registry = ProblemRegistry().register_hierarchy(_Root)

    assert_that(registry.problem_for_status(404).slug).is_equal_to("root")


def test_register_hierarchy_reads_custom_attribute_names():
    class _Custom(Exception):
        slug = "custom"
        http = 418

    registry = ProblemRegistry().register_hierarchy(
        _Custom, code_attr="slug", status_attr="http"
    )

    assert_that(registry.problem_for(_Custom())).is_equal_to(
        ProblemType("custom", 418, "I'm a Teapot")
    )


def test_register_hierarchy_without_a_code_raises_type_error():
    class _NoCode(Exception):
        status_code = 400

    with pytest.raises(TypeError, match=r"_NoCode.*'code'"):
        ProblemRegistry().register_hierarchy(_NoCode)


def test_register_hierarchy_without_a_status_raises_type_error():
    class _NoStatus(Exception):
        code = "no-status"

    with pytest.raises(TypeError, match=r"_NoStatus.*'status_code'"):
        ProblemRegistry().register_hierarchy(_NoStatus)


def test_register_hierarchy_code_reaches_the_type_with_a_type_base():
    registry = ProblemRegistry(type_base="/problems/").register_hierarchy(_AppError)

    body = registry.build(_MissingFile("x"), instance="/files/1").as_body()

    assert_that(body["type"]).is_equal_to("/problems/missing-file")
    assert_that(body["status"]).is_equal_to(404)


# --- ProblemError ---------------------------------------------------------


def _problem_body(exc_type, **error_data):
    registry = ProblemRegistry(type_base="/problems/").register_hierarchy(exc_type)
    return registry.build(exc_type("boom", **error_data), instance="/x").as_body()


def _plain_body_keys():
    registry = ProblemRegistry(type_base="/problems/")
    return set(registry.build(DomainConflict("x"), instance="/x").as_body())


def test_problem_error_is_exported_and_a_web_error():
    assert_that(rn_forge.web.ProblemError).is_subclass_of(WebError)
    assert_that(rn_forge.web.ProblemError).is_subclass_of(AppException)
    assert_that(rn_forge.web.__all__).contains("ProblemError")


def test_problem_error_publishes_only_its_wire_fields():
    class PlanStale(ProblemError):
        code = "plan-stale"
        status_code = 409
        wire_fields = ("changed_paths",)

    body = _problem_body(PlanStale, changed_paths=["a"], db_path="/x")
    assert_that(body["type"]).is_equal_to("/problems/plan-stale")
    assert_that(body["status"]).is_equal_to(409)
    assert_that(body["changedPaths"]).is_equal_to(["a"])
    assert_that(body).does_not_contain_key("dbPath").does_not_contain_key("db_path")


def test_problem_error_without_wire_fields_publishes_nothing():
    class PlanQuiet(ProblemError):
        code = "plan-quiet"
        status_code = 409

    body = _problem_body(PlanQuiet, changed_paths=["a"], db_path="/x")
    assert_that(set(body)).is_equal_to(_plain_body_keys())


def test_problem_error_5xx_publishes_nothing():
    class PlanBroken(ProblemError):
        code = "plan-broken"
        status_code = 500
        wire_fields = ("changed_paths",)

    body = _problem_body(PlanBroken, changed_paths=["a"])
    assert_that(set(body)).is_equal_to(_plain_body_keys())
    assert_that(body["detail"]).is_equal_to(GENERIC_SERVER_DETAIL)


def test_problem_error_defaults_to_internal_error():
    class PlanDefault(ProblemError):
        pass

    body = _problem_body(PlanDefault)
    assert_that(body["type"]).ends_with("internal-error")
    assert_that(body["status"]).is_equal_to(500)


def test_a_missing_wire_field_is_skipped():
    class PlanMissing(ProblemError):
        code = "plan-missing"
        status_code = 409
        wire_fields = ("changed_paths",)

    body = _problem_body(PlanMissing)
    assert_that(body).does_not_contain_key("changedPaths")
