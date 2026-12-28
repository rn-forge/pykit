# Release 20 — Boundary logging and dependency updates

|  |  |
| -- | -- |
| **Status** | in progress |
| **Start Date** | 2026-12-23 |

The packages log the requests, SQL statements, jobs, actor calls, commands and
outbound calls they own, and an application turns each area up, down or off
through its settings
([E55](../../../specs/epics/E51-E60/E55-boundary-logging/index.md)). The
Dependabot update deferred from Release 19 is taken
([E54](../../../specs/epics/E51-E60/E54-release-20-maintenance/index.md)).

[Back to releases](../../index.md) ·
[Release runbook](../../../runbooks/releasing.md)

## Entry criteria

- Release 19 is shipped.

## Scope

<!-- BEGIN derived scope -->

| Feature | Epic | State |
| -- | -- | -- |
| [F54.1 — Dependency updates](../../../specs/epics/E51-E60/E54-release-20-maintenance/F54.1-dependency-updates.md) | E54 | Closed |
| [F54.2 — Cancelled jobs that stay running](../../../specs/epics/E51-E60/E54-release-20-maintenance/F54.2-stuck-jobs.md) | E54 | Closed |
| [F55.1 — Logging settings and outputs](../../../specs/epics/E51-E60/E55-boundary-logging/F55.1-logging-settings.md) | E55 | Closed |
| [F55.2 — Request logging](../../../specs/epics/E51-E60/E55-boundary-logging/F55.2-request-logging.md) | E55 | Closed |
| [F55.3 — SQL logging](../../../specs/epics/E51-E60/E55-boundary-logging/F55.3-sql-logging.md) | E55 | Closed |
| [F55.4 — Jobs, actors, commands and outbound calls](../../../specs/epics/E51-E60/E55-boundary-logging/F55.4-jobs-actor-process-client.md) | E55 | Closed |
| [F55.5 — One trace ID per request and its jobs](../../../specs/epics/E51-E60/E55-boundary-logging/F55.5-correlation.md) | E55 | Closed |

<!-- END derived scope -->

## Decisions

- [ADR-0020](../../../adr/ADR-0020.md): pykit logs every boundary it owns by
  default, a logger's level is its switch, and one call at startup sets up
  logging and tracing.

## Breaking changes

- pykit's boundary loggers are renamed to their area, such as
  `rn_forge.fastapi.problem` to `rn_forge.http`. A level or filter set on an
  old name must move.
- A `FastApiApp` with tracing on, which is the default, and no OpenTelemetry
  provider fails at startup. Call `initialize_app()` or `setup_tracing()`,
  configure a backend, or set `AppConfig(tracing=False)`.

## Progress

E54 joined the scope on 2026-12-23. Its one update,
[#73](https://github.com/rn-forge/pykit/pull/73), which replaced #71 on
2026-12-26, changes dependency groups and the lock only, so it bumps no package
version. S54.1.1 took it and closed on 2026-12-26. The pull request itself stays
open until this release reaches `main`. F54.2, a fix for cancelled jobs that
stay `running`, joined the scope and closed on 2026-12-27.

E55 joined the scope on 2026-12-25. S55.1.1 and S55.1.4 closed on 2026-12-26.
The owner accepted [ADR-0020](../../../adr/ADR-0020.md) on 2026-12-27, so the
other stories can start. F55.1 to F55.5, and with them E55, closed on
2026-12-27.

At the cut, the `rn-forge-commons` floor of `rn-forge-web`, `rn-forge-fastapi`,
`rn-forge-django` and `rn-forge-sqlalchemy` rises to this release's version, and
so does `rn-forge-fastapi`'s floor on `rn-forge-web`: each imports names that
are new in it.

## Commits

Commits whose subject names a scope ID, newest first:

```bash
git log --format='%h %ad %s' --date=short -E --grep='(^|[ ,])[EFS]5[45](\.|,| |$)'
```

```text
```

## Exit criteria

- Every feature on this page's Scope is `Closed`.
- No Dependabot pull request is open against `main`, or each open one is listed
  on this page under `## Deferred Dependabot pull requests`, with its reason.
- `task docs:generate` leaves the working tree unchanged.
- The main CI, including the Sonar gate, passes on the release's version bumps.
