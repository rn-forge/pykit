# Logging

## Setting an application up

An application sets up logging, tracing and the server's access log with one
call, before it builds its application object
(`rn-forge-commons[otel,settings]`):

```python
from rn_forge.commons.startup import initialize_app

logger = initialize_app("billing")
```

The log goes to stdout. A program whose stdout is its result passes
`stream="stderr"`.

The call makes these three, in this order:

```python
from rn_forge.commons.logging import replace_server_access_log
from rn_forge.commons.logging.settings import LogSettings
from rn_forge.commons.tracing import setup_tracing

settings = LogSettings.load()
settings.initialize_logging("billing", stream=settings.log_stream or "stdout")
setup_tracing()
replace_server_access_log()
```

- `name` names the application's logger, which the call returns.
- `settings` is the `LogSettings` to use, such as a subclass with a prefix.
  Without it, `LogSettings.load()` reads the environment.
- `tracing` is `True`, the default, `False`, which sets no tracer provider, or a
  function that configures a tracing backend. The function runs after logging
  is initialised, and the provider it sets is kept. If it sets none,
  `setup_tracing()` sets one that exports nothing. What it raises propagates.
- `server_access_log` is `"replace"`, the default, or `"keep"`, which leaves the
  [server's access log](#the-servers-access-log).
- Any other keyword argument, such as `file`, reaches `initialize_logging()`.

A call after one that succeeded changes nothing and does not run the `tracing`
function. After a call that raised, the next one runs every step again. A
command-line application built on `CliApp` does not call it.

## Initialising logging alone

Initialize logging once near process startup:

```python
from rn_forge.commons import AppLogger

logger = AppLogger.initialize(
    root_logger_name="billing",
    level=AppLogger.INFO,
    enable_color=True,
)
```

## Settings from the environment

`LogSettings` (`settings` extra) reads the logging configuration from
environment variables. Extend it with your application's prefix:

```python
from pydantic_settings import SettingsConfigDict
from rn_forge.commons.logging.settings import LogSettings


class AppSettings(LogSettings):
    model_config = SettingsConfigDict(env_prefix="APP_")


logger = AppSettings.load().initialize_logging("billing", file="logs/billing")
```

```bash
APP_LOG_LEVEL=WARNING
APP_LOG_SQL=DEBUG
APP_LOG_HTTP=OFF
APP_LOG_FORMAT=json
APP_LOG_STREAM=stderr
```

`APP_LOG_STREAM` is the console's stream, `stdout` or `stderr`. Unset, it is
stdout with `initialize_app()` and stderr otherwise.

`APP_LOG_LEVEL` applies to every logger without a level of its own. The area
variables, `LOG_HTTP`, `LOG_SQL`, `LOG_JOBS`, `LOG_ACTOR`, `LOG_PROCESS` and
`LOG_CLIENT`, set the level of `rn_forge.http`, `rn_forge.sql` and so on: they
turn one kind of record up or down without changing the rest. `OFF` lets nothing
pass, errors included. Every variable and its default is in the
[reference](../reference/logging/settings.md). An invalid value raises
`SettingsError`, which names the variable.

`initialize_logging` passes any other argument to `AppLogger.initialize`, and an
argument you pass wins over the setting. It also appends each record's `extra`
fields to text output as `key=value`, and sets the `httpx` logger to at least
`WARNING` and the `stamina` logger to at least `ERROR`, because the `INFO` line
of one and the retry warning of the other print the full URL.

`log_format=json` needs the `json` extra. Trace IDs in log lines need the `otel`
extra; without it, correlation is skipped and a line shows `-` in their place.
Logging sets no tracer provider;
[`initialize_app()`](#setting-an-application-up) sets one as well, so that
requests get trace IDs. Settings are read once, so a change needs a restart.

## In production

- Set `log_format=json` and pass no `file`; the console, which is stdout with
  `initialize_app()`, is the output. The rotating file is for a single
  process, because several would rotate it under each other.
- With a tracing backend, avoid recording a request twice. Either set `log_http`
  to `WARNING`, which relies on the span, and only when the backend samples
  every request; or keep the line and turn off one of the two log routes, the
  backend's log handler or the platform's collection of the console.
- Initialise logging before the backend. `AppLogger.initialize` called after
  `configure_azure_monitor` removes its log handler from the root logger, and
  no log line reaches Azure Monitor.

## Console rendering

The console handler is selected automatically from `use_json`, `enable_color`,
and TTY detection (`isatty`), in this precedence order:

1. `use_json=True` → a JSON formatter (`json` extra) on a plain `StreamHandler`.
   Machine output is never decorated — JSON always wins over Rich.
1. `enable_color=True` (default when the console's stream is a TTY) →
   [`rich.logging.RichHandler`][rich], with Rich's own time/level/path columns
   and `rich.traceback` exception rendering (`rich_tracebacks=True` by
   default, `show_locals=False` since tracebacks routinely carry credentials
   in locals).
1. Otherwise → a plain `StreamHandler` with the full format string.

The **file handler is never Rich**, whatever the console handler is doing, so
log files stay free of ANSI codes and column wrapping. It writes the full format
string, or JSON when `use_json=True`.

verboselogs' custom levels (`TRACE`, `SPAM`, `VERBOSE`, `NOTICE`, `SUCCESS`) are
styled via a built-in Rich theme. Override per-level styles with `level_styles`:

```python
AppLogger.initialize(
    root_logger_name="billing",
    level_styles={"critical": "bold white on red"},
)
```

Log messages are interpolated with untrusted values, so Rich markup is disabled
in the logging path (`markup=False`) — a value containing `[red]` is emitted
literally, never styled or crashing the markup parser.

Get module loggers later:

```python
logger = AppLogger.get_logger(__name__)
logger.info("request_id={}", request_id)
```

Audit a single method:

```python
logger = AppLogger.get_logger(__name__)

@logger.audit_method(exclude=["password"])
def authenticate(user: str, password: str) -> bool:
    return True
```

Audit a class:

```python
@logger.audit_class(exclude=["token"])
class Client:
    def fetch(self, token: str, resource_id: str) -> dict:
        return {}
```

## The log file

Pass `file` to log to a file as well as the console. A path without a suffix
gets a date stamp, `logs/billing_<YYYYmmddHHMMSS>.log`, so each start writes a
new file.

To rotate by size instead, pass `file_max_bytes`, and `file_backups` to change
the number of rotated files kept (default 5):

```python
AppLogger.initialize(
    root_logger_name="billing",
    file="logs/billing",
    file_max_bytes=10_000_000,
    file_backups=3,
)
```

The file rotates when `file_max_bytes` is above zero and `file_backups` is not
zero. A rotating file has no date stamp: a path without a suffix becomes
`logs/billing.log`, and the handler is a `logging.handlers.RotatingFileHandler`.
Otherwise it is a `logging.FileHandler`.

## Fields that follow the work

A line logged inside a `JobRunner` job has a `job_id` field, whichever logger
writes it: `AppLogger`, `StructLogger`, a third-party `logging` logger, or one
called from `asyncio.to_thread` or a `ThreadActor` call. A `job_id` passed in
`extra` wins. JSON output always has the field; text output has it with
`append_fields=True`.

The fields are added by the handlers `AppLogger.initialize` configures. A
handler of your own does not get them.

## Server errors

uvicorn's errors and start-up lines go to the application's console and file,
and follow its level and format, so a level above `INFO` hides the start-up
lines. uvicorn's access log is left as uvicorn configured it; see
[The server's access log](#the-servers-access-log). With `configure_root=False`,
both are left alone.

`AppLogger.initialize()` arranges this. If something configures logging for
uvicorn afterwards, as `uvicorn.run(app)` does, call
`AppLogger.capture_server_log()` once the server has started. `FastApiApp` from
`rn-forge-fastapi` calls it at startup.

## The server's access log

A pykit request middleware and uvicorn or gunicorn each write a line per
request. `replace_server_access_log()` drops the server's. `initialize_app()`
calls it; without that, call it right after logging is initialised:

```python
from rn_forge.commons.logging import replace_server_access_log

replace_server_access_log()
```

It drops:

- a record on `uvicorn.access` or `gunicorn.access`, while a pykit request
  middleware is installed and `rn_forge.http` is enabled for `INFO`;
- a record on `uvicorn.error` whose exception pykit has already logged.

The server's lines come back whenever pykit does not log. A path the middleware
logs at `DEBUG` has no server line either. The call is process-wide, so it also
drops the access lines of an application without the middleware in the same
process. Without the call, both lines appear.

## Levels per logger

`update_loggers` sets the level of individual loggers, below or above the
application's `level`. The console and the file both follow it:

```python
import logging
from rn_forge.commons import AppLogger

AppLogger.initialize(
    root_logger_name="billing",
    level=logging.INFO,
    update_loggers={
        "rn_forge.sql": logging.DEBUG,  # more verbose than the application
        "urllib3": logging.WARNING,  # quieter than the application
    },
)
```

A logger with no level of its own inherits `level`.

## Secret redaction

Redaction is **on by default**: `AppLogger.initialize()` registers a
`RedactFilter` on the console and file handlers, and JSON, Rich and plain output
all apply it, tracebacks included. Pass `redact=False` (or
`LoggingConfig.build(redact=False)`) to turn it off. Enabling it changes log
output, so a deployment that parses logs for a value now sees `[redacted]` in
its place.

The filter redacts four things on each record, assigning new objects and never
mutating what the caller passed:

- the message, when it is a string;
- `args`, keeping its tuple or mapping shape and any non-string values, so
  `%d`-style formatting still works;
- every `extra` field;
- the traceback text, which it puts in `record.exc_text`. The exception and
  `record.exc_info` are not changed.

It decides what to redact in three ways:

- **By key.** A value stored under a key whose *final segment* is
  `authorization`, `cookie`, `password`, `secret` or `token`, or that ends in
  an API key (plural allowed, any case), is replaced wholesale with
  `[redacted]`, whatever its type. Segments split on `_`, `-`, `.` and
  camelCase boundaries, so `access_token`, `accessToken`, `client_secret`,
  `set-cookie`, `x-csrf-token`, `x-api-key` and `apiKey` are redacted while
  `token_count`, `password_hint`, `cookie_jar` and `sort_key` are not. `None`
  and `""` are kept.
- **By value.** In any string, under any key, the credential in `Bearer <token>`
  or `Basic <credential>` and the password in `scheme://user:password@host`
  are replaced, and so is the password in `scheme://:password@host`. The
  scheme word and the rest of the text stay. A credential must contain a
  digit, a symbol or an inner capital, so prose such as "bearer token expired"
  is kept, and so is a short all-lowercase token: log it under a matching key
  instead.
- **PostgreSQL details.** In any string, the values in
  `Key (<columns>)=(<values>)` and `Failing row contains (<values>)` are
  replaced. The exception's class, the constraint and the column names stay.

Nested dicts, lists and tuples are redacted at any depth. Use `redact()` to
apply the same rules to your own data, and a `RedactionPolicy` to change them:

```python
import re
from rn_forge.commons import RedactFilter, RedactionPolicy, redact

policy = RedactionPolicy(re.compile(r"^ssn$"), scrub_credentials=True, scrub_url_passwords=True)
redact({"ssn": "123-45-6789", "user": "ann"}, policy=policy)
# {'ssn': '[redacted]', 'user': 'ann'}
```

`AppLogger.initialize()` always uses the default policy. To use another, build
your own handlers and attach `RedactFilter(policy)` to them.

Keeping a secret out of the log takes four layers, in this order. Each covers
what the one before it cannot:

1. **Do not log it.** Leave bodies, SQL parameters and job payloads out of your
   records. This depends on each call: nothing catches a value you do log in
   free text.
1. **Ask the library to leave it out**, such as SQLAlchemy's `hide_parameters`,
   so that the value never reaches an exception's message. It covers only what
   that library adds, not what the database server puts in its error.
1. **Redact by key**, for structured fields. It cannot see a secret inside a
   string, or under a key the policy does not match.
1. **Scrub known shapes** in messages and tracebacks. It cannot recognise a
   value that has no known shape.

What remains:

- a value in free text, such as PostgreSQL's
  `invalid input syntax for type uuid: "…"`, and PostgreSQL's messages in a
  language other than English;
- a secret written literally in source code, which Rich shows in its excerpt;
- a handler of your own with a JSON or Rich formatter, even with `RedactFilter`,
  because it formats the exception itself;
- an uncaught exception, which the interpreter prints and no log handler sees;
- spans: one sent to a tracing backend holds the full query string and the
  exception's text. Close this in a wrapper around the exporter, since a
  finished span cannot be edited in a span processor, or by a transformation
  when the backend ingests.

With the `structlog` extra,
`rn_forge.commons.logging.structlog.redact_processor` redacts each event
dictionary before it is rendered. `StructLogger` installs it automatically, and
`redact=False` does not remove it; add it yourself to any other structlog chain,
ahead of the renderer.

## StructLogger vs. AppLogger.get_logger

`AppLogger.get_logger(__name__)` is for one-off, unstructured log calls. Reach
for [`StructLogger`](../reference/logging/structlog.md) (`structlog` extra)
instead when you want context — a request id, a tenant — bound once and carried
across a chain of log calls:

```python
from rn_forge.commons.logging.structlog import StructLogger

log = StructLogger(__name__).bind(request_id=request_id)
log.info("processing order", order_id=order_id)
log.success("order processed")
```

Every `StructLogger` call still flows through whatever `AppLogger.initialize()`
configured — the same Rich console, file, or JSON output a plain
`AppLogger.get_logger(__name__)` call would use. `StructLogger` adds only
context binding (`bind`/`unbind`/`new`) and structured keyword fields on top; it
does not call `dictConfig` or install its own formatter. Call
`AppLogger.initialize()` before the first `StructLogger` log call — the
underlying logger is resolved lazily, on first use, so construction order
doesn't matter, only which one logs first.

[rich]: https://rich.readthedocs.io/en/stable/logging.html
