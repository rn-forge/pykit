# Changelog

Notable changes to `rn-forge-commons`, newest first, in the
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) format.

## [Unreleased]

## [0.10.11] - 2026-12-28

### Added

- `JobRunner.start` takes `always_call`, to call a job that was cancelled before
  it got a slot.
- `initialize_app()` in `rn_forge.commons.startup` (`settings` and `otel`
  extras) sets up logging, tracing and the server's access log with one call.
  It logs to stdout.
- Lines logged in a `JobRunner` job have a `job_id` field on the handlers
  `AppLogger.initialize` configures.
- `setup_tracing()` in `rn_forge.commons.tracing` sets a tracer provider that
  exports nothing, for trace IDs with no tracing backend. The `otel` extra now
  includes `opentelemetry-sdk`.
- `replace_server_access_log()` drops uvicorn's and gunicorn's access lines
  while a pykit request middleware logs them, and uvicorn's traceback for an
  exception pykit has logged.
- `ThreadActor` logs each call on `rn_forge.actor`, with how long it waited and
  ran: `actor.call` at `DEBUG`, or `actor.slow` at `WARNING` past
  `LogOptions.slow_ms`.
- `SubprocessRunner` logs each command on `rn_forge.process` at `DEBUG`, as
  `process.complete`, with secrets passed by name redacted.
- `ResilientAsyncHttpClient` logs `client.attempt`, `client.retry` and
  `client.failed`, without query strings.
- `LogSettings` in `rn_forge.commons.logging.settings` (`settings` extra) reads
  the logging configuration from environment variables, and its
  `initialize_logging` configures logging with it. `LogSettings.log_stream`
  chooses the console's stream.
- `LogOptions` and `log_options()`, the logging switches that are not levels.
- `AppLogger.initialize` takes `stream`, the console's stream: `stderr` by
  default, or `stdout`.
- `AppLogger.initialize` takes `append_fields`, to write `extra` fields in text
  output, and `AppLogger.is_configured()` says whether it has run.
- `AppLogger.initialize` takes `file_max_bytes` and `file_backups`, to rotate
  the log file by size.
- `AppLogger.capture_server_log()` sends uvicorn's server records to the
  application's handlers.
- `RedactionPolicy.scrub_postgres_details`, on by default, replaces the key and
  row values PostgreSQL puts in an error.

### Changed

- `ThreadActor` runs and logs each call in a copy of the caller's `contextvars`
  context.
- `JobRunner` logs on `rn_forge.jobs`.
- `ThreadActor`'s two records moved to the `rn_forge.actor` logger and were
  renamed: `ThreadActor.close.timeout` is now `actor.close_timeout`, and
  `ThreadActor.on_close.error` is now `actor.close_failed`.
- `Process` logs on `rn_forge.process`, with secrets passed by name redacted,
  and `ResilientAsyncHttpClient` on `rn_forge.client`; its circuit record is
  now `client.circuit`.
- `LogSettings.initialize_logging` sets the `stamina` logger to at least
  `ERROR`, because its retry warning holds the full URL.
- `initialize` calls `capture_server_log()` when it configures the root logger.
  uvicorn's start-up lines now follow the application's level and format, so a
  level above `INFO` hides them.
- The default redaction policy redacts API keys by key name, such as
  `x-api-key`, `api_key` and `apiKey`.
- JSON output no longer has uvicorn's `color_message` field.

### Fixed

- Tracebacks are redacted in plain, JSON and Rich output, unless `redact=False`.
- uvicorn's own error records reach the application's console and file.
- An `update_loggers` level below `level` takes effect on the console and the
  file; the handlers no longer drop those records. A logger given a lower
  level in code, outside `update_loggers`, was dropped by the handlers before;
  once an override lowers them, its own level applies.

## [0.10.10] - 2026-12-12

### Changed

- The `settings` and `all` extras require `pydantic-settings>=2.16.4`.

## [0.10.9] - 2026-12-09

### Changed

- The `markdown` and `all` extras require `markdown>=3.11.4`.

## [0.10.8] - 2026-12-08

### Added

- `AppConsole.panel` and `AppConsole.kv`.
- `DEFAULT_THEME` and the named styles `success`, `warning`, `error`, `muted`,
  `highlight`, `path` and `cmd`, defined on every `AppConsole`; a `theme`
  argument overlays them.
- `Choice` and `AppConsole.select` in `rn_forge.commons.runtime.console`: pick
  one of several options with arrow keys at a terminal, or from a numbered
  list anywhere else.
- The `prompts` extra, which installs `questionary` for the arrow-key menu.

### Changed

- `AppConsole.success`, `detail`, `warning` and `error` use the named styles,
  and `success`/`warning`/`error` lines start with a symbol in `RICH` mode on
  UTF-8.
- The `pydantic` extra requires `pydantic>=2.14.4`.

### Fixed

- `AppConsole` honours `NO_COLOR` in `RICH` mode.
- `AppConsole.prompt` returns `""` for an empty answer when it has no default,
  instead of `None`.
- `JsonUtils.load` no longer logs an error with a traceback when the text is not
  valid JSON; it raises `json.JSONDecodeError` and the caller decides.

## [0.10.7] - 2026-12-08

### Added

- `approve` and `ApprovalError` in `rn_forge.commons.generation`: approve or
  decline blocking changes by name, for every change, or by a decision per
  change.
- `Action.KEEP`, the state of a declined blocking change: `apply` writes nothing
  for it and records no new state for it.

## [0.10.6] - 2026-12-07

### Added

- The replacement map bans `yaml`, `ruamel`, `tomlkit`, `markdown` and
  `markdown_it` as whole modules.

### Changed

- Requires `stamina>=26.2.0`.

## [0.10.5] - 2026-12-06

### Added

- `JobRunner`, `CancelToken` and `JobCancelled`, an async job runner with a
  concurrency cap, cooperative cancel and a bounded shutdown.

- The library types a replacement returns or needs are importable from the
  module that holds it: `TOMLDocument` and `CommentedMap` from `fs.documents`,
  `Response` and `AsyncClient` from `integration.resilience`, `Console` from
  `runtime.console`, `BoundLogger` from `logging.structlog`,
  `SettingsConfigDict` from `lang.settings` and dacite's `Config` from
  `lang.dataclasses`.

- `replaces.toml`, shipped at the package root: the raw imports this package
  replaces, each with the pykit name to use instead, for tooling to read.

- `AppConsole.escape` neutralises Rich markup in untrusted text so it prints
  literally through `info` and the other message methods.

- `CommandRunner`, `CommandResult`, `NOT_FOUND` and `SubprocessRunner`: a
  process runner seam a consumer injects instead of calling `subprocess`
  itself.

- `rn_forge.commons.testing.FakeRunner`: a scripted `CommandRunner` for tests
  that returns results by argv prefix and records every call.

### Changed

- Requires `dacite>=1.9.3`.

## [0.10.4] - 2026-12-03

### Changed

- Requires `tomlkit>=0.15.3`.

## [0.10.3] - 2026-12-02

### Changed

- Requires `purgatory>=3.0.2`.

- `render_keys` is split into private helpers, with no behaviour change.

## [0.10.2] - 2026-11-22

### Added

- `rn_forge.commons.lang.settings`: `EnvSettings` loads typed settings from
  prefixed environment variables, raising one `SettingsError` that names every
  invalid variable. Needs the new `settings` extra.

### Changed

- Requires `tomlkit>=0.15.2`.

## [0.10.1] - 2026-11-20

### Added

- `ArtifactKind.KEYS`, with `Artifact.keys` and `StateEntry.key_paths`: the
  generator owns named key paths in a JSON or TOML file. `diff` takes an
  optional `entries` keyword.
- `DocumentUtils.serialize_document`, the text `write_document` would write.

### Changed

- The `testing` extra requires `assertpy>=2.36.0`.

## [0.10.0] - 2026-11-17

### Changed

- File digests no longer read the whole file into memory.
- `TaskPool.submit` counts duplicate names in one pass.
- `DictUtils.merge` copies override values only when assigning them.
- `AppLogger` no longer replaces the process record factory; its own records
  format braces over any factory.
- `ApplyResult.written` reports each write path once in plan order and no longer
  lists unchanged, skipped, forgotten or dry-run paths.

### Fixed

- Configuring the logger no longer logs a `NOTICE`; it is `DEBUG` now. A
  plain-format timestamp shows its milliseconds once.
- `AppLogger` level methods report the caller's file, line and function.

## [0.9.0] - 2026-11-13

### Added

- Log redaction in `rn_forge.commons.logging.redaction`: `redact`,
  `RedactionPolicy` and `REDACTED`, exported from `rn_forge.commons`. A value
  under a key whose final segment is `authorization`, `cookie`, `password`,
  `secret` or `token` is replaced, and `Bearer`/`Basic` credentials and
  `scheme://user:password@host` passwords are scrubbed from any string.
- `RedactFilter` (exported from `rn_forge.commons`) applies redaction to a
  record's message, `args` and `extra` fields on every `AppLogger` handler.
  `LoggingConfig.redact` and `AppLogger.initialize(redact=...)` control it.
- `redact_processor` in `rn_forge.commons.logging.structlog` redacts structlog
  events before they are rendered.
- `PathUtils.atomic_replace`: a context manager that yields a temporary sibling
  of a file, then publishes it over the file atomically; `atomic_write` is now
  built on it.
- `PathUtils.move_no_clobber`: moves a file without ever overwriting the
  destination, including across filesystems.
- `PathUtils.prune_empty_parents`: removes a directory and its empty ancestors
  up to, but never including, a stop directory.
- `ThreadActor` in `rn_forge.commons.runtime.actor`: builds a resource on a
  dedicated owner thread and runs every call against it there, through
  `submit` (a `Future`) or `run` (awaitable).
- `TaskPool.map_settled` runs a function over items on the pool and returns a
  `Succeeded` or `Failed` per item in input order; `Succeeded`, `Failed` and
  `Settled` are exported from `rn_forge.commons`.
- `ManagedBlock.end_indent`: leading whitespace of the end marker alone, for a
  block whose body is indented but whose end marker sits at a different
  indent. `None` (the default) uses `indent`, so existing blocks render the
  same bytes.

### Changed

- `output_path` now writes under `.tmp/<scope>/tests/output/` instead of
  `.out/`. **Breaking:** consumers that read or ignore `.out/` must use
  `.tmp/`.
- Log redaction is **on by default**, so secrets logged in messages, arguments
  or `extra` fields now appear as `[redacted]`. Pass `redact=False` to
  `AppLogger.initialize` to keep the old output. Exception tracebacks are not
  redacted.
- `MarkdownUtils` parses a document once and shares the result across
  `headings`, `anchors`, `title`, `links`, `tables` and `strip_fenced_code`,
  through a process-local cache of at most 2048 documents keyed by text. The
  API and its results are unchanged.

## [0.8.1] - 2026-10-30

### Changed

- Files on PyPI carry PEP 740 attestations. There is no code change.

## [0.8.0] - 2026-10-29

### Changed

- The package declares the MIT licence and is published to PyPI.

### Removed

- Breaking: `rn_forge.commons.integration.auth` and the `auth` extra.
  `JwtVerifier`, `discover_oidc`, `fetch_json`, `FetchJson`,
  `OidcConfiguration` and `TokenVerificationError` moved to
  `rn_forge.auth.oidc` in `rn-forge-auth`; `JwksCache` is deleted in favour of
  PyJWT's `PyJWKClient`.

## [0.7.0] - 2026-10-25

### Added

- `DocumentUtils.read` of a package resource; `header` and `multiline_arrays` on
  `dumps` and `write`; `DocumentUtils.multiline_arrays`;
  `DictUtils.as_mapping`, `ListUtils.as_list` and `ListUtils.as_strings`.
- `rn_forge.commons.generation`, moved from rn-forge-tooling.
- `StateStore` (`rn_forge.commons.fs.state`), moved from rn-forge-tooling.
- `rn_forge.commons.text.templates`, moved from rn-forge-tooling, with
  `autoescape` and `TemplateEngine.cached`.
- The `templates` extra.
- `rn_forge.commons.text.markdown` (`MarkdownUtils`, `MarkdownHeading`,
  `MarkdownTable`) and the `markdown` extra.
- `TemplateArtifact` and `render_artifacts` in
  `rn_forge.commons.generation.templated` (extra `templates`).
- `diff` and `disk_content` in `rn_forge.commons.generation`.

### Changed

- Plain YAML loads use libyaml (`ruamel.yaml[oldlibyaml]`); plain TOML reads use
  `tomllib`; `DocumentUtils.read` names the file in a parse error.
- Breaking: `DocumentUtils.read` treats a path that exists but is not a file as
  missing.

### Fixed

- A parser message containing a brace now raises `DocumentError`.
- A Jinja error whose message contains a brace now raises `RenderError`.

## [0.6.0] - 2026-10-16

### Removed

- Breaking: `rn_forge.commons.data.excel` and `rn_forge.commons.data.pandas`,
  and the pandas aliases `SeriesRow`, `series_value` and `series_columns` in
  `rn_forge.commons.lang.types`. They moved to `rn-forge-data`, with the same
  class names; import them from `rn_forge.data` and `rn_forge.data.pandas`.
- Breaking: the `excel` and `pandas` extras. Depend on `rn-forge-data`, or
  `rn-forge-data[pandas]`, instead.

## [0.5.0] - 2026-09-27

Released with pykit's first coordinated set of tags (release-1).

`rn-forge-commons-v0.1.0` to `rn-forge-commons-v0.2.2` predate this file; their
notes are on the [GitHub Releases](https://github.com/rn-forge/pykit/releases)
page.
