# E55 — Boundary logging

|  |  |
| -- | -- |
| **State** | New |

<!-- BEGIN derived features -->

| Feature | State | Iteration | Stories |
| -- | -- | -- | -- |
| [F55.1 — Logging settings and outputs](F55.1-logging-settings.md) | New | release-20 | 4 New |
| [F55.2 — Request logging](F55.2-request-logging.md) | New | release-20 | 4 New |
| [F55.3 — SQL logging](F55.3-sql-logging.md) | New | release-20 | 3 New |
| [F55.4 — Jobs, actors, commands and outbound calls](F55.4-jobs-actor-process-client.md) | New | release-20 | 3 New |
| [F55.5 — One trace ID per request and its jobs](F55.5-correlation.md) | New | release-20 | 3 New |

<!-- END derived features -->

An application built on pykit gets request, SQL, job, actor, command and
outbound HTTP logs without writing code, and turns each one up, down or off
through its settings. Every line of one request, and of the job it starts, can
be found by one trace ID.

Decision: [ADR-0020](../../../../adr/ADR-0020.md), proposed; no story starts
until the owner accepts it. Shared design: [design.md](design.md).

## Context

Requested by the owner on 2026-12-25, after a consumer's log was found to hold
almost nothing but start-up lines. What the packages do today:

| Boundary | Logged today |
| -- | -- |
| HTTP request | nothing; the middleware was deleted in F4.8 |
| 5xx problem | only when the application passes `AppConfig(log=...)` |
| SQL statement | nothing |
| Job | a failed claim or callback; a handler's failure goes only to the job's own database log |
| `ThreadActor` call | a failed or timed-out close |
| `SubprocessRunner` | nothing |
| `ResilientAsyncHttpClient` | circuit changes |

Four further defects were reproduced the same day, and the features fix them:

- `update_loggers={"rn_forge.sql": DEBUG}` with an overall level of `INFO`
  prints nothing: the handlers are given the overall level and drop the record
  ([F55.1](F55.1-logging-settings.md)).
- `uvicorn.error` records never reach the application's log file, because the
  parent `uvicorn` logger keeps its own handler and does not propagate
  ([F55.1](F55.1-logging-settings.md)).
- A SQLAlchemy error's message contains the statement's bound values, so a
  logged traceback can leak them ([F55.3](F55.3-sql-logging.md)).
- A context variable set by a request is unset inside a `ThreadActor` call
  ([F55.5](F55.5-correlation.md)).

## Considered and rejected

- **SQL logging for Django.** Django has its own `django.db.backends` logger.
- **Log shipping, metrics and exporters.** They belong to the deployment.
