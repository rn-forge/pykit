from __future__ import annotations

import json
import logging

import pytest

django = pytest.importorskip("django")
rest_framework = pytest.importorskip("rest_framework")

from django.http import HttpRequest
from django.urls.exceptions import Resolver404
from rest_framework.request import Request
from rest_framework.test import APIRequestFactory
from rn_forge.django.drf.exceptions import drf_exception_handler
from rn_forge.django.exceptions import (
    django_exception_handler,
    json_exception_response,
    problem_details_response,
)
from rn_forge.web import default_registry

pytestmark = pytest.mark.unit


class TestJsonExceptionResponse:
    def test_builds_json_response_for_http_request(self) -> None:
        request = HttpRequest()
        request.path = "/widgets/"

        response = json_exception_response(
            request,
            "ValidationError",
            "bad payload",
            400,
        )

        assert response.status_code == 400
        assert json.loads(response.content) == {
            "path": "/widgets/",
            "error": "ValidationError",
            "message": "bad payload",
        }


class TestProblemDetailsResponse:
    def test_a_5xx_problem_logs_on_the_http_logger(self, caplog) -> None:
        caplog.set_level(logging.DEBUG, logger="rn_forge.http")
        registry = default_registry()
        error = RuntimeError("boom")

        problem_details_response(error, instance="/widgets/", registry=registry)
        problem_details_response(
            Resolver404(),
            instance="/missing/",
            registry=registry,
            problem=registry.problem_for_status(404),
        )

        [record] = [r for r in caplog.records if r.name == "rn_forge.http"]
        assert record.levelno == logging.ERROR
        assert record.getMessage() == "problem.server_error"
        assert vars(record)["http.response.status_code"] == 500
        assert vars(record)["url.path"] == "/widgets/"
        assert "trace_id" not in vars(record)
        assert record.exc_info is not None
        assert record.exc_info[1] is error


class TestDjangoExceptionHandler:
    def test_maps_resolver404(self) -> None:
        request = HttpRequest()
        request.path = "/missing/"

        response = django_exception_handler(request, Resolver404())

        assert response.status_code == 404
        assert json.loads(response.content)["error"] == "Path Not Found"


class TestDrfExceptionHandler:
    def test_uses_context_message(self) -> None:
        request = Request(APIRequestFactory().get("/widgets/"))  # pyright: ignore[reportArgumentType]
        exc = RuntimeError("boom")

        response = drf_exception_handler(
            exc,
            {
                "request": request,
                "message": "custom message",
            },
        )

        assert response.status_code == 500
        assert json.loads(response.content) == {
            "path": "/widgets/",
            "error": "boom",
            "message": "custom message",
        }
