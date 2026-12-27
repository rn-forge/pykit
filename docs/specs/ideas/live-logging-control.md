# Live logging control

[Back to the ideas](index.md)

Two needs that change a log level while the application runs:

- **Operating:** a management console turns an area's logging up or down on a
  live application, without a restart.
- **Debugging:** code turns logging up for the one pass of a loop or recursion
  that matters, and back down after it.

`AppLogger.update_level` and `restore_level` were written for the second need.
The open question is what happens to them. Raised by the owner on 2026-12-27.
Nothing here is decided.

## What happens today

Run on 2026-12-27 against the code at `950211d8`:

- **Lowering one logger does nothing.** After `initialize(level=INFO)`, setting
  `rn_forge.sql` to `DEBUG` prints nothing, because the handlers keep the
  level they were given at startup and drop the record.
- **`update_level` lowers every root handler too,** so its records do print. It
  changes the logger for every thread and request, not only the caller.
- **It covers one logger.** A helper in another module, with its own logger,
  stays silent.
- **`restore_level` does not restore the handlers.** It sets them to the
  logger's level at construction, normally 0, and not to the level
  `initialize` gave them. From then on, any logger with a lower level of its
  own prints.
- **`update_level` ignores its call when the target is the logger's level at
  construction,** even when the current level is different.
- **An exception between the two calls leaves the level changed,** unless the
  caller uses `finally`. Nested calls do not nest.
- Each call logs an `INFO` line, which adds two lines per pass of a loop.
- Nothing in the packages calls either method.

## Operating: levels on a live application

### Proposal

A small Python API in `rn-forge-commons`, and no HTTP endpoint. The application
writes its own route, guarded by `requires_permission` on FastAPI or
`requires()` on Django, and a guide shows it.

- **Read** each area's level, the overall level and the thresholds.
- **Set** an area's level, `OFF` included, the overall level, `log_slow_ms` and
  `log_hung_seconds`, each with an optional expiry, so a forgotten `DEBUG`
  ends by itself.
- **Reset** to the startup settings.
- **Audit:** each change logs one line with the old value, the new value and who
  made it.

Setting a level must also lower the handlers, for the reason above.

### What stays fixed at startup

- `log_http_bodies`, `log_sql_parameters` and redaction. Otherwise access to the
  console is enough to put personal data in the log.
- The format, the file and the handlers.
- The tracing provider and exporter. OpenTelemetry refuses a second provider. A
  sampler pykit supplies can be switched live, and trace IDs stay valid while
  it is off, but only on a provider pykit creates, which has no exporter.

### The hard part: more than one process

A change reaches one process. With several workers or replicas, a console's
request lands on one of them. pykit has nothing that broadcasts a setting, so
either the console calls every process, or each process polls a shared store. An
endpoint that ignored this would appear to work and change a fraction of the
application.

### Effect on E55

[E55's design](../epics/E51-E60/E55-boundary-logging/design.md#settings) says
that a change needs a restart, and keeps the thresholds as one read-only value.
Packages read the levels and that value each time they log, so this idea can
follow E55 without changing it.

## Debugging: one pass of a loop or recursion

### Options

| Option | Suits | Limits |
| -- | -- | -- |
| A conditional breakpoint or a logpoint in the editor | Debugging on your own machine. No code change, and any expression as the condition | Not on a deployed application; slow in a hot loop |
| A scoped level: a context manager with a condition | Knowing beforehand which pass matters | New code in pykit |
| A flight recorder: keep the last N `DEBUG` records in memory, write them when an error occurs | Not knowing which pass will fail | New code in pykit; every `DEBUG` record is built, even when it is thrown away |
| Bound fields, then filtering the log: `StructLogger(...).bind(item=item.id)` | Comparing passes afterwards | Exists today; writes everything |
| `if condition: logger.debug(...)` | A single line | Exists today; does not reach the functions it calls |

### Proposal

A scoped level replaces the pair. The name and signature are not settled:

```python
for item in items:
    with logger.at_level(AppLogger.DEBUG, when=item.id == 42):
        process(item)  # DEBUG from this logger and its children, for this item
```

- It holds the level in a context variable, so it applies to the calling thread
  or task only, and ends on an exception. Nested uses nest, which suits
  recursion.
- It covers the logger and its children. `AppLogger.get_logger("app")` covers
  every module under `app`.

A prototype on 2026-12-27 did this in a recursion over four levels: with the
condition true for one, only that visit printed, with its child logger's line. A
thread started inside it printed nothing. The prototype showed two things to
solve:

- The handlers have to accept every record and leave the decision to the
  loggers. That also removes the first defect above, for both needs.
- The check lives in `AppLogger`, so a logger created before pykit registered
  that class, such as a library's own, is not affected.

For the flight recorder, the standard library's `MemoryHandler` is not enough:
when its buffer is full it writes the records instead of dropping the oldest. A
small handler over a bounded `deque` is needed.

### Where the two needs meet

The same scoped level could raise the detail of a single request on a live
application: one user or one trace, not every request. For a console, that may
be more useful than turning a whole area to `DEBUG`.

## Questions to settle

1. **What happens to `update_level` and `restore_level`?**
    - Remove both, and add the scoped level. *Suggested:* nothing in the packages
      calls them, and the scoped level covers their purpose. It is a breaking
      change for an application that does.
    - Keep the names and correct them: remember the handlers' levels, and restore
      those. They still affect every thread and still need `finally`.
    - Keep them as they are until the new API exists, then deprecate them.
1. Is the flight recorder wanted as well, or is the scoped level enough?
1. Should the handlers accept every record, or should each API lower and restore
   them? The first changes one behaviour: a logger given a lower level in code
   starts printing.
1. For several processes, does the console call each one, or do they poll a
   store? If they poll, which store?
1. Is the scoped level for one request part of this, or a later step?
1. Is this one feature or two? The debugging part does not need the operating
   part.
