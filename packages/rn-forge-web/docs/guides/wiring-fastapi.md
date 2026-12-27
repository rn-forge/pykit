# Wiring rn-forge-web into FastAPI

**This guide moved.** The adapter layer now ships in `rn-forge-fastapi`. Use
that package's "Wiring an application" guide for current setup and its API
reference for the adapter calls. (It is not linked from here: a per-package docs
build cannot link across packages.)

The [API conventions](api-conventions.md) remain the shared wire contract for
both framework adapters.

## If your application predates rn-forge-fastapi

An older application may still carry the hand-written layer this page used to
describe. Each piece maps to one `rn-forge-fastapi` call:

| Hand-written here before | `rn-forge-fastapi` |
| -- | -- |
| the three exception handlers | `register_problem_handlers(app, registry=...)` |
| `page_params`, `require_idempotency_key`, `require_if_match` | the same names, as factories |
| the `/healthz` + `/readyz` router | `health_router(checks=..., required=..., timeout=...)` |
| the camelCase alias generator on each model | `rn_forge.web.WireModel` |
| the `ProblemDetail` injection into `components/schemas` | `FastApiApp.openapi()`, which also declares the problem responses |
| the `operationId` convention | `operation_id`, passed as `generate_unique_id_function` |

Tracing is W3C Trace Context through OpenTelemetry: `FastApiApp` calls
`FastAPIInstrumentor.instrument_app(self)` by default, which wraps the whole
middleware stack. `rn_forge.web` and `rn_forge.fastapi` set no `TracerProvider`
and no exporter, and a `FastApiApp` with tracing on does not start without a
provider. Set the application up before building it:

```python
from rn_forge.commons.startup import initialize_app  # rn-forge-commons[otel,settings]

initialize_app("orders")
```

With a tracing backend, pass the function that configures it as `tracing`; under
`opentelemetry-instrument`, the provider it set is kept.
`AppConfig(tracing=False)` turns the check and the instrumentation off, but a
distribution that instruments FastAPI, configured before `rn_forge.fastapi` is
imported, still traces the application.
