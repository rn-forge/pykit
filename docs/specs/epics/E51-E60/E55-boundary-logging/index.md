# E55 — Boundary logging

|  |  |
| -- | -- |
| **State** | Closed |
| **Start Date** | 2026-12-26 |
| **Closed Date** | 2026-12-27 |

<!-- BEGIN derived features -->

| Feature | State | Iteration | Stories |
| -- | -- | -- | -- |
| [F55.1 — Logging settings and outputs](F55.1-logging-settings.md) | Closed | release-20 | 5 Closed |
| [F55.2 — Request logging](F55.2-request-logging.md) | Closed | release-20 | 5 Closed |
| [F55.3 — SQL logging](F55.3-sql-logging.md) | Closed | release-20 | 3 Closed |
| [F55.4 — Jobs, actors, commands and outbound calls](F55.4-jobs-actor-process-client.md) | Closed | release-20 | 3 Closed |
| [F55.5 — One trace ID per request and its jobs](F55.5-correlation.md) | Closed | release-20 | 3 Closed · 1 Removed |

<!-- END derived features -->

An application built on pykit gets request, SQL, job, actor, command and
outbound HTTP logs, and trace IDs, from one call at startup, and turns each one
up, down or off through its settings. With tracing set up, every line of one
request, and of the job it starts in the same process, can be found by one trace
ID.

Decision: [ADR-0020](../../../../adr/ADR-0020.md). Shared design:
[design.md](design.md).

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
| `SubprocessRunner` | nothing; the separate `Process` class logs its start and failures |
| `ResilientAsyncHttpClient` | circuit changes; `httpx` itself logs each request's full URL at `INFO` |

Further defects were reproduced on 2026-12-25 and 2026-12-26, and the features
fix them:

- `update_loggers={"rn_forge.sql": DEBUG}` with an overall level of `INFO`
  prints nothing: the handlers are given the overall level and drop the record
  ([F55.1](F55.1-logging-settings.md)).
- `uvicorn.error` records never reach the application's log file, because the
  parent `uvicorn` logger keeps its own handler and does not propagate
  ([F55.1](F55.1-logging-settings.md)).
- A SQLAlchemy error's message contains the statement's bound values, so a
  logged traceback can leak them ([F55.3](F55.3-sql-logging.md)).
- PostgreSQL's unique-violation message contains the conflicting value even with
  SQLAlchemy's `hide_parameters`, and no traceback is redacted
  ([F55.1](F55.1-logging-settings.md)).
- With `uvicorn.error` reaching the application's handlers, an unhandled
  exception logs two tracebacks ([F55.2](F55.2-request-logging.md)).
- `uvicorn.run(app)` configures logging after the application is built, and
  undoes a level set in its constructor ([F55.2](F55.2-request-logging.md)).
- A context variable set by a request is unset inside a `ThreadActor` call
  ([F55.5](F55.5-correlation.md)).

## Considered and rejected

- **SQL logging for Django.** Django has its own `django.db.backends` logger.
- **Log shipping, metrics and exporters.** They belong to the deployment.
- **Redacting spans.** A span sent to a backend holds the full query string, and
  an exception event the exception's text. The logging guide names the gap and
  the two places to close it: a wrapper around the exporter, since a finished
  span cannot be edited in a span processor, or a transformation when the
  backend ingests. A redacting wrapper in pykit waits for a consumer that
  needs it.

## Known limit

One database supports one running `JobWorker`. On 2026-12-26 a second worker's
`start()` marked the first one's running job as failed,
`interrupted by restart`, and the job then succeeded. This predates E55, which
does not fix it; with several replicas, the counts `start()` logs would be wrong
([F55.4](F55.4-jobs-actor-process-client.md)).
