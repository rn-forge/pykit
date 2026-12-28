# Quickstart

```python
from django.db import models

from rn_forge.django.models import BaseModel, EnumField, Status


class Order(BaseModel):
    reference = models.CharField(max_length=64, unique=True)

    def natural_keys(self) -> list[str]:
        return ["reference"]
```

`BaseModel` adds `status`,
`created_by`/`create_time`/`updated_by`/`update_time`, and a
`NaturalKeyLookupManager` default manager — see [Models](models.md).

Wire a DRF viewset over it:

```python
from rest_framework import serializers

from rn_forge.django.drf.serializers import BaseModelSerializer
from rn_forge.django.drf.views import BaseModelViewSet


class OrderSerializer(BaseModelSerializer):
    class Meta:
        model = Order
        fields = ["id", "reference", *BaseModelSerializer.BASE_MODEL_FIELDS]


class OrderViewSet(BaseModelViewSet):
    queryset = Order.objects.all()
    serializer_class = OrderSerializer
```

## Wire it to the shared API contract

Errors as RFC 9457 problems, W3C Trace Context on every request, AIP-158 cursor
pagination and camelCase JSON — the same wire an `rn-forge-fastapi` service
speaks:

```python
# wsgi.py, asgi.py — before Django loads
from rn_forge.commons.startup import initialize_app  # rn-forge-commons[otel,settings]
from rn_forge.django.tracing import instrument  # the `otel` extra

initialize_app("orders")  # logging, trace IDs and the server's access log
instrument()
```

`manage.py` makes the same calls with
`initialize_app("orders", stream="stderr")`, because its commands print their
results on stdout.

With a tracing backend, pass the function that configures it as `tracing`.

Django applies its `LOGGING` after this call. A project's own `LOGGING` must set
`disable_existing_loggers` to `False`, because it is `True` when left out and
then disables loggers that exist already. Leave `root` out of it to keep pykit's
output: a `root` entry replaces pykit's handlers, so the lines are written in
the project's format and pykit's log file gets none.

```python
from rn_forge.django.security import SECURITY_SETTINGS

MIDDLEWARE = [
    # DjangoInstrumentor (from instrument(), above) inserts its own middleware
    # at position 0 here, ahead of everything below.
    "rn_forge.django.middleware.RequestLogMiddleware",  # request.complete, one per request
    "django.middleware.http.ConditionalGetMiddleware",  # If-None-Match -> 304 on any ETag response
    "django.middleware.security.SecurityMiddleware",  # nosniff, Referrer-Policy, X-Frame-Options, HSTS
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "rn_forge.django.security.SecurityHeadersMiddleware",  # Cache-Control, CSP frame-ancestors
    # ... the rest of your middleware
]

globals().update(SECURITY_SETTINGS)  # or assign SECURE_CONTENT_TYPE_NOSNIFF etc. yourself
```

### Request logging

`RequestLogMiddleware` logs one `request.complete` record on `rn_forge.http` for
each request, under WSGI and ASGI. Section 22 of `rn-forge-web`'s API
conventions lists the fields. Nothing shows until logging is initialised, which
`initialize_app()` does.

The liveness and readiness paths log at `DEBUG`. To change which paths do,
subclass the middleware and list the subclass in `MIDDLEWARE` instead:

```python
from rn_forge.django.middleware import RequestLogMiddleware


class AppRequestLogMiddleware(RequestLogMiddleware):
    quiet_paths = ("/livez", "/readyz", "/metrics")
```

The middleware logs no traceback; `django.request` still does.

uvicorn's and gunicorn's access line repeats `request.complete`, and
`initialize_app()` drops it; `server_access_log="keep"` keeps it. The line is
dropped while the middleware is installed and `rn_forge.http` is enabled for
`INFO`, and comes back otherwise, such as with `LOG_HTTP=WARNING` or `OFF`. A
path that logs at `DEBUG` has no server line either. The call is process-wide,
so it also drops the access lines of an application without the middleware in
the same process.

Not reported: a request that hangs (the server's worker timeout covers WSGI), a
client that disconnects during a streamed response, and any disconnect under
WSGI.

### CORS

Opt-in (the `cors` extra, `django-cors-headers`), and the application owns the
origins:

```python
from rn_forge.django.cors import cors_settings

INSTALLED_APPS = [
    "corsheaders",
    # ...
]
MIDDLEWARE = [
    # ... CorsMiddleware goes above CommonMiddleware, if you use one
    "corsheaders.middleware.CorsMiddleware",
    # ...
]
globals().update(cors_settings(["https://app.example.com"]))

REST_FRAMEWORK = {
    "EXCEPTION_HANDLER": "rn_forge.django.drf.exceptions.problem_details_exception_handler",
    "DEFAULT_PAGINATION_CLASS": "rn_forge.django.drf.pagination.CursorPagination",
    "DEFAULT_RENDERER_CLASSES": ["rn_forge.django.drf.casing.CamelCaseJSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rn_forge.django.drf.casing.CamelCaseJSONParser"],
}
```

And in the root URLconf:

```python
from rn_forge.django.views import health_urlpatterns

handler404 = "rn_forge.django.exceptions.problem_details_handler404"
handler500 = "rn_forge.django.exceptions.problem_details_handler500"

urlpatterns = [
    *health_urlpatterns(checks={"database": ping_database}, required=["database"]),
]
```

`health_urlpatterns` serves `/livez` (liveness), `/readyz` (readiness) and
`/healthz` (a deprecated alias of `/livez`), each with no trailing slash — a
probe on every host fails on a redirect, and `APPEND_SLASH` would send one.

With the `otel` extra and `instrument()`, the request span carries the method,
path, status and duration; `request.complete` is the access record.

### Deprecating a view

```python
from datetime import UTC, datetime

from drf_spectacular.utils import extend_schema
from rn_forge.django.deprecation import deprecated

SUNSET_ANNOUNCED = datetime(2026, 1, 1, tzinfo=UTC)
SUNSET_DATE = datetime(2026, 7, 1, tzinfo=UTC)


class LegacySummaryView(APIView):
    @extend_schema(deprecated=True)  # marks the OpenAPI operation
    @deprecated(deprecated_at=SUNSET_ANNOUNCED, sunset=SUNSET_DATE)
    def get(self, request): ...
```

`@extend_schema(deprecated=True)` and `@deprecated(...)` are both needed: one
marks the document, the other stamps the `Deprecation`/`Sunset`/`Link` headers
on the wire (RFC 9745, RFC 8594).

Common imports:

```python
from rn_forge.django.models import BaseModel, DateModel, DateRangeModel, EnumField, Status
from rn_forge.django.settings import rn_forge_django_settings
from rn_forge.django.drf.views import BaseAPIView, BaseModelViewSet
from rn_forge.django.drf.serializers import BaseModelSerializer
```

See [Settings](settings.md), [Auth](auth.md), [DRF Views](drf-views.md), and
[Fixtures](fixtures.md) for the rest of the surface.

`rn-forge-web`'s "Deployment" guide maps `/livez`, `/readyz`, the security
headers' `hsts` setting, CORS and body-size limits onto Kubernetes, App Engine
and Azure App Service.
