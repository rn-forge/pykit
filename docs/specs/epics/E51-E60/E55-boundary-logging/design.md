# E55 design — areas, settings and record shape

Covers what F55.1 to F55.5 share. [ADR-0020](../../../../adr/ADR-0020.md) holds
the decision; each feature settles its own part.

## Areas

| Area logger | INFO | DEBUG | WARNING | ERROR |
| -- | -- | -- | -- | -- |
| `rn_forge.http` | request finished | request started, headers, query, health checks | — | 5xx, with traceback |
| `rn_forge.sql` | — | statement, duration, row count | slow or failed statement | — |
| `rn_forge.jobs` | enqueued, started, finished | progress | cancelled; jobs recovered at start | failed, with traceback |
| `rn_forge.actor` | — | each call: wait and run time | slow call | — |
| `rn_forge.process` | — | each command: exit code, duration, end of stderr | — | — |
| `rn_forge.client` | — | each attempt | retry; final failure; circuit change | — |

- A failed SQL statement is a `WARNING`, because callers often expect one, such
  as a unique-key conflict. If nothing handles it, the 5xx or the failed job
  reports it at `ERROR`.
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
| `log_http`, `log_sql`, `log_jobs`, `log_actor`, `log_process`, `log_client` | unset | that area's level, or `OFF`; unset follows `log_level` |
| `log_http_bodies` | `false` | log request and response bodies, at `DEBUG` |
| `log_sql_parameters` | `false` | log bound values |
| `log_slow_ms` | `500` | when a statement or an actor call is slow; `0` turns the check off |
| `log_file_max_bytes` | `10485760` | rotate the file at this size |
| `log_file_backups` | `5` | rotated files kept |

`settings.initialize_logging("app", file=...)` calls `AppLogger.initialize` with
them. A change needs a restart.

## Records

- The event name is the message, such as `request.complete`. Its fields are
  `extra` attributes, so JSON output has them as keys. Text output appends
  them as `key=value`.
- HTTP fields use OpenTelemetry's names: `http.request.method`, `url.path`,
  `http.response.status_code`. Durations are `duration_ms`.
- The query string is logged only at `DEBUG`, with its values redacted by key.
- Each package reads the levels and switches when it logs, not when it is
  imported, so the order of set-up does not matter.

## Assumptions

The owner may revise these:

- The defaults in the settings table, including 500 ms and five 10 MiB files.
- One slow threshold serves both SQL and actor calls.
- Health-check requests log at `DEBUG`, so a probe does not fill the log.
