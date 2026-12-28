# E55 design — areas, settings and record shape

Covers what F55.1 to F55.5 share. [ADR-0020](../../../../adr/ADR-0020.md) holds
the decision; each feature settles its own part.

## Areas

| Area logger | INFO | DEBUG | WARNING | ERROR |
| -- | -- | -- | -- | -- |
| `rn_forge.http` | request finished | request started, headers, query, health checks | request hung | 5xx, with traceback |
| `rn_forge.sql` | — | statement, duration, row count | slow or failed statement | — |
| `rn_forge.jobs` | enqueued, started, finished | progress | cancelled; jobs recovered at start | failed, with traceback |
| `rn_forge.actor` | — | each call: wait and run time | slow call | — |
| `rn_forge.process` | — | each command: exit code, duration, end of stderr | — | — |
| `rn_forge.client` | — | each attempt | retry; final failure; circuit change | — |

- A failed SQL statement is a `WARNING`, because callers often expect one, such
  as a unique-key conflict. If nothing handles it, the 5xx or the failed job
  reports it at `ERROR`.
- An unhandled exception is one traceback. Starlette re-raises it after pykit
  has logged it, and uvicorn logs it again as `Exception in ASGI application`,
  so `replace_server_access_log()` drops the second copy.
- pykit's existing loggers move under these names: `rn_forge.fastapi.problem`
  and the Django problem handlers to `rn_forge.http`, the job worker to
  `rn_forge.jobs`, `ThreadActor` to `rn_forge.actor`, `Process` and
  `SubprocessRunner` to `rn_forge.process`, `ResilientAsyncHttpClient` to
  `rn_forge.client`. Without this, `OFF` would leave some of an area's
  records.
- A command that exits non-zero stays at `DEBUG`. `SubprocessRunner` also runs
  inside command-line tools, where a non-zero exit is often an answer
  (`git diff --quiet`) and a warning would appear in the user's terminal.

## Settings

`LogSettings`, in `rn_forge.commons.logging.settings`, extends `EnvSettings`. An
application's settings class extends it, so the fields take the application's
prefix: with `env_prefix="APP_"`, `log_sql` is `APP_LOG_SQL`.

| Field | Default | Meaning |
| -- | -- | -- |
| `log_level` | `INFO` | every logger without a level of its own |
| `log_format` | `text` | `text` or `json` |
| `log_stream` | unset | `stdout` or `stderr`; unset is stdout with `initialize_app()` and stderr otherwise |
| `log_http`, `log_sql`, `log_jobs`, `log_actor`, `log_process`, `log_client` | unset | that area's level, or `OFF`; unset follows `log_level` |
| `log_http_bodies` | `false` | log request and response bodies, at `DEBUG` |
| `log_sql_parameters` | `false` | log bound values |
| `log_slow_ms` | `500` | when a statement or an actor call is slow; `0` turns the check off |
| `log_hung_seconds` | `30` | when a request with no response yet is reported as hung; `0` turns the check off |
| `log_file_max_bytes` | `10485760` | rotate the file at this size |
| `log_file_backups` | `5` | rotated files kept |

`settings.initialize_logging("app", file=...)` calls `AppLogger.initialize` with
them, and passes on any other argument. A change needs a restart. It also:

- keeps `log_http_bodies`, `log_sql_parameters`, `log_slow_ms` and
  `log_hung_seconds` as one process-wide, read-only value in
  `rn_forge.commons.logging`, which the packages read each time they log.
  Until it is called, they see the defaults.
- turns on trace IDs in log lines, which `AppLogger.initialize` leaves off. It
  installs no provider; that is `setup_tracing()`
  ([F55.5](F55.5-correlation.md)).
- appends each record's fields to text output.
- sets the `httpx` logger to `WARNING`, because its `INFO` line prints the full
  URL, and the `stamina` logger to `ERROR`, because its retry warning does. An
  `update_loggers` entry for either wins.

## Start-up

`initialize_app()`, in `rn-forge-commons`, is what an application calls, before
it builds its app object:

```python
initialize_app(
    "my-service",
    settings=settings,  # a LogSettings; the defaults when left out
    tracing=True,  # True, False, or a function that configures a backend
    server_access_log="replace",  # or "keep"
    file="logs/my-service",  # this and any other argument go to initialize_logging
)
```

It does this, in order, through functions that are public themselves:

1. `settings.initialize_logging(...)`.
1. The `tracing` function, when one is given, such as `configure_azure_monitor`.
1. `setup_tracing()`, unless `tracing=False`. It keeps a provider that is set.
1. `replace_server_access_log()`, unless `server_access_log="keep"`.

A second call changes nothing. It builds no application object: `FastApiApp` and
Django's settings stay the application's. A `CliApp` does not call it, because
it initialises logging from its own flags and serves no requests.

`replace_server_access_log()` adds a filter to `uvicorn.access` and
`gunicorn.access`. The filter decides for each record, so it can be installed
before the server configures logging and before the middleware exists. It drops
the record when a pykit request middleware has been installed in the process and
`rn_forge.http` is enabled for `INFO`. A second filter, on `uvicorn.error`,
drops the traceback of an exception pykit has already logged.

## Records

- The event name is the message, such as `request.complete`. Its fields are
  `extra` attributes, so JSON output has them as keys. Text output, Rich
  included, appends them as `key=value`.
- HTTP fields use OpenTelemetry's names: `http.request.method`, `url.path`,
  `http.response.status_code`. Durations are `duration_ms`.
- The query string is logged only at `DEBUG`, with its values redacted by key.
- Each package reads the levels and switches when it logs, not when it is
  imported, so the order of set-up does not matter.

## Redaction

Four layers, in order. Each covers what the one before it cannot:

1. **Do not log it.** Bodies and SQL parameters are off; the query string is
   absent at `INFO`; a job's payload is never logged.
1. **Ask the library to leave it out.** SQLAlchemy's `hide_parameters` is always
   on. When `log_sql_parameters` is true, pykit adds the values to its own
   records, so an exception's message never holds them.
1. **Redact by key**, for structured fields.
1. **Scrub known shapes** in messages and tracebacks: credentials, URL
   passwords, and PostgreSQL's `Key (…)=(…)` and `Failing row contains (…)`.
   This happens in the log filter, so it covers every engine and Django, and
   leaves the exception itself unchanged.

What remains: a value in free text, such as PostgreSQL's
`invalid input syntax for type uuid: "…"`. The guide says so, and points to the
log pipeline and access control for it.

## Assumptions

The owner may revise these:

- The defaults in the settings table, including 500 ms and five 10 MiB files.
- The hung-request check, 30 seconds by default, covers ASGI only. Under WSGI
  the server's own worker timeout reports a hung request.
- One slow threshold serves both SQL and actor calls.
- Health-check requests log at `DEBUG`, so a probe does not fill the log.
