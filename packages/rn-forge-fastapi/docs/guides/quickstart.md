# Quickstart

```python
from fastapi import Depends

from rn_forge.commons.tracing import setup_tracing
from rn_forge.fastapi import (
    AppConfig,
    FastApiApp,
    page_params,
)
from rn_forge.web import Page, WireModel, default_registry

setup_tracing()  # trace IDs with no tracing backend

app = FastApiApp(
    AppConfig(
        registry=default_registry(),
        checks={"db": db_reachable},
        required_checks=("db",),
    ),
    title="Orders",
)


class OrderOut(WireModel):
    order_id: str          # "orderId" on the wire


@app.get("/orders")
async def orders_list(page=Depends(page_params(cap=100, default=20))) -> Page[OrderOut]:
    size, cursor = page
    ...
```

That is an application with problem-details errors, W3C trace context, a
generated client that has an error type, readiness checks and AIP-158
pagination. The [wiring guide](wiring.md) explains each line and the rules they
depend on.

`setup_tracing` needs `rn-forge-commons[otel]`. With a tracing backend,
configure it first or leave the call out. An application with tracing on and no
tracer provider does not start.

A test that enters `TestClient` as a context manager runs the startup check, so
it needs a provider too: call `setup_tracing()` in `conftest.py`, or build the
application with `AppConfig(tracing=False)`.
