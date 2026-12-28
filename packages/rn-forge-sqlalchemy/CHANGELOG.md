# Changelog

Notable changes to `rn-forge-sqlalchemy`, newest first, in the
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) format.

## [Unreleased]

## [0.2.9] - 2026-12-28

### Added

- `log_sql` logs an engine's statements on `rn_forge.sql`: `sql.statement` at
  `DEBUG`, and `sql.slow` and `sql.failed` at `WARNING`. Both engine helpers
  apply it.
- `quiet_sql()` leaves `sql.statement` out for the statements run inside it. The
  job worker and `job_deltas` use it for their polling queries.
- `JobWorker` logs each job's lifecycle on `rn_forge.jobs`: `job.enqueued`,
  `job.started`, `job.finished`, `job.failed` with its traceback,
  `job.cancelled`, `job.recovered` and `job.progress`.
- `JobWorker` runs each job in a span named `job <type>`, which continues the
  trace that was current at `enqueue` in the same process. A tracing backend
  receives one span per job.
- Every line logged while a job runs has its `job_id`.

### Changed

- The worker's two failure records moved to the `rn_forge.jobs` logger and were
  renamed: `job claim failed` is now `job.claim_failed`, and
  `on_terminal failed` is now `job.callback_failed`.
- `create_sqlite_engine` and `create_postgres_engine` set
  `hide_parameters=True`, so a database error's message no longer carries the
  bound values.
- Requires `rn-forge-commons>=0.10.11`.

### Fixed

- A job cancelled after its claim and before it starts becomes `cancelled`. It
  stayed `running` and kept its worker slot until a restart.

## [0.2.8] - 2026-12-07

### Changed

- The job worker checks that a result is JSON serialisable through `JsonUtils`
  instead of `json`.

## [0.2.7] - 2026-12-06

### Added

- `rn_forge.sqlalchemy.jobs`, a durable job queue in the application's own
  database: `Job` and `JobLog` tables, a `JobWorker` that runs jobs through
  the commons `JobRunner`, and a `JobContext` for progress, logs and cancel.
  `job_deltas` is an iterator of changed jobs for an application's event
  stream.

### Changed

- Requires `rn-forge-commons>=0.10.5`.

- Requires `rn-forge-web>=0.5.0`.

## [0.2.6] - 2026-12-02

### Changed

- Requires `rn-forge-web>=0.4.0`.

## [0.2.5] - 2026-11-22

### Added

- `rn_forge.sqlalchemy.migrate.run_env`, a whole Alembic `env.py` in one call,
  with `target_metadata` for autogenerate.
- `run_migrations` takes `schema`, to upgrade a PostgreSQL database inside a
  named schema.
- `create_postgres_engine`, an async PostgreSQL engine on `asyncpg` with UTC
  sessions, pool settings and an optional statement timeout and application
  name.
- `create_postgres_engine` takes `search_path`.
- `rn_forge.sqlalchemy.testing`, a pytest plugin whose `postgres_schema` fixture
  gives each test its own PostgreSQL schema; needs the new `testing` extra.
- The `postgres` and `sqlite` extras install `asyncpg` and `aiosqlite`.

### Changed

- A missing driver raises `ImportError` naming the `postgres` or `sqlite` extra.

## [0.2.4] - 2026-11-17

### Fixed

- `upsert` raises `ValueError` for an empty `key`, instead of
  `ZeroDivisionError`.
- `upsert`'s docstring no longer calls its counts exact: they describe the rows
  read before the write, and a competing writer can change them.

## [0.2.3] - 2026-11-13

### Added

- `create_sqlite_engine` — an async SQLite engine that sets WAL, foreign keys,
  busy timeout and `synchronous` on every connection.
- `rn_forge.sqlalchemy.migrate.run_migrations` — runs Alembic migrations from
  the application process; needs the new `migrations` extra.

## [0.2.2] - 2026-10-29

### Changed

- The package declares the MIT licence and is published to PyPI.

## [0.2.1] - 2026-10-25

### Changed

- Requires its rn-forge dependencies by version range from pykit's index
  (ADR-0004), not by git URL.

## [0.2.0] - 2026-10-05

### Added

- Soft delete: `SoftDeleteMixin` (a nullable, indexed `delete_time`),
  `live(stmt, model, show_deleted=)`, `soft_delete(obj, actor=, now=)` and
  `undelete(obj, actor=, now=)`. Nothing hooks the session; a query asks for
  live rows with `live()`.

### Changed

- **Breaking:** `keyset` orders and resumes by every `orderBy` term, with `NULL`
  last in both directions, so a term's column may be nullable. It ordered by
  one term and required a non-null column.
- **Breaking:** `next_page_token(sort_value, entity_id, terms)` is now
  `next_page_token(row_values, entity_id, terms)`, with one value per term.
  Tokens issued before the change are rejected with 400.

## [0.1.0] - 2026-09-27

First release.
