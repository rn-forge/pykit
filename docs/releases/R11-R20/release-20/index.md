# Release 20 — Boundary logging and dependency updates

|  |  |
| -- | -- |
| **Status** | shipped |
| **Start Date** | 2026-12-23 |
| **Finish Date** | 2026-12-28 |

The packages log the requests, SQL statements, jobs, actor calls, commands and
outbound calls they own, and an application turns each area up, down or off
through its settings
([E55](../../../specs/epics/E51-E60/E55-boundary-logging/index.md)). The
Dependabot update deferred from Release 19 is taken
([E54](../../../specs/epics/E51-E60/E54-release-20-maintenance/index.md)).

[Back to releases](../../index.md) ·
[Release runbook](../../../runbooks/releasing.md) ·
[Security evidence](security.md)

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
version. S54.1.1 took it and closed on 2026-12-26. The pull request itself was
closed once this release reached `main`. F54.2, a fix for cancelled jobs that
stay `running`, joined the scope and closed on 2026-12-27.

E55 joined the scope on 2026-12-25. S55.1.1 and S55.1.4 closed on 2026-12-26.
The owner accepted [ADR-0020](../../../adr/ADR-0020.md) on 2026-12-27, so the
other stories could start. F55.1 to F55.5, and with them E55, closed on
2026-12-27.

The cut pull request [#74](https://github.com/rn-forge/pykit/pull/74) merged on
2026-12-28, and the release shipped the same day. Versions in the tree:
`rn-forge-commons` 0.10.11, `rn-forge-web` 0.5.4, `rn-forge-fastapi` 0.6.0,
`rn-forge-django` 0.7.8 and `rn-forge-sqlalchemy` 0.2.9. `rn-forge-fastapi`
takes a minor version for its startup failure. The `rn-forge-commons` floor of
the other four rises to 0.10.11, and `rn-forge-fastapi`'s floor on
`rn-forge-web` to 0.5.4: each imports names that are new in it. `rn-forge-auth`,
`rn-forge-cli`, `rn-forge-data` and `rn-forge-tooling` have no source change and
keep their versions.

The logger renames ship in patch versions of `rn-forge-commons`,
`rn-forge-django` and `rn-forge-sqlalchemy`, which departs from
[ADR-0004](../../../adr/ADR-0004.md)'s minor version for a breaking change. They
affect only levels and filters set on an old name, and no import or call. A
minor version of `rn-forge-commons` would make every other package widen its
range and be released again.

## Commits

Commits whose subject names a scope ID, newest first:

```bash
git log --format='%h %ad %s' --date=short -E --grep='(^|[ ,])[EFS]5[45](\.|,| |$)'
```

```text
0e392b53 2026-12-27 S55.1.6
5f79cd44 2026-12-27 S55.1.6 brief
450002a6 2026-12-27 S54.2.1
459fd60e 2026-12-27 S54.2.1 brief
00e81377 2026-12-27 S55.5.4
d6d82889 2026-12-27 S55.5.3
6133f84e 2026-12-27 S55.5.4 brief
e1203efb 2026-12-27 S55.5.2
eb8956e0 2026-12-27 S55.5.3 brief
4b59bb1e 2026-12-27 S55.3.3
cee96c45 2026-12-27 S55.2.5
0acee986 2026-12-27 S55.2.4 test at INFO
a6246d80 2026-12-27 S55.5.2 brief
fc655ec2 2026-12-27 S55.4.1
569659fa 2026-12-27 S55.2.5, S55.3.3 briefs
2ca30a75 2026-12-27 S55.2.3
cb1786d1 2026-12-27 S55.2.4
69500576 2026-12-27 S55.2.3, S55.4.1 briefs
dc58c712 2026-12-27 S55.3.2
e80887eb 2026-12-27 S55.2.2
ebb4c738 2026-12-27 S55.2.4 brief
11ca125a 2026-12-27 S55.4.3
a3272d62 2026-12-27 S55.2.2, S55.3.2, S55.4.3 briefs
0035ee90 2026-12-27 S55.2.1
23925ec3 2026-12-27 S55.3.1
411e1a7d 2026-12-27 S55.4.2
da64915f 2026-12-27 S55.2.1, S55.3.1, S55.4.2 briefs
e4f763bb 2026-12-27 S55.1.3, F55.1 closed
2ac47d31 2026-12-27 S55.1.3 brief
c195ac3a 2026-12-27 S55.1.5
950211d8 2026-12-27 S55.1.2
e98ff2ed 2026-12-27 S55.1.2, S55.1.5 briefs
8eb53189 2026-12-27 ADR-0020 accepted; E55, F55.1-F55.5: one start-up call, server access log opt-in
e69acaa3 2026-12-26 F54.1, E54 closed
5b254b60 2026-12-26 S54.1.1
b9ac51c5 2026-12-26 S54.1.1 brief
4bdfd8a9 2026-12-26 S55.1.4
824b0f5e 2026-12-26 S55.1.1
b664b1b4 2026-12-26 S54.1.1 takes Dependabot #73; S55.1.1, S55.1.4 briefs
b3656d9a 2026-12-26 E55, F55.1-F55.5, ADR-0020 review changes; S55.1.1, S55.1.4 exempt from the ADR gate
9966cb40 2026-12-25 Release 20 scope: E54, F54.1, E55, F55.1-F55.5, ADR-0020 proposed
```

## Exit criteria

- Every feature on this page's Scope is `Closed`.
- No Dependabot pull request is open against `main`, or each open one is listed
  on this page under `## Deferred Dependabot pull requests`, with its reason.
- `task docs:generate` leaves the working tree unchanged.
- The main CI, including the Sonar gate, passes on the release's version bumps.

## Shipped

Shipped 2026-12-28. Every feature in scope is closed. The cut pull request
[#74](https://github.com/rn-forge/pykit/pull/74) merged into `main` as
`df15a75a`.
[Run 52228921716](https://github.com/rn-forge/pykit/actions/runs/52228921716) at
`df15a75a` passed on attempt 1, including `release`, `verify-release`,
`umbrella`, `sonar` and `docs`. The [security evidence](security.md) records
each baseline control's result.

PyPI serves these versions, each with a tag at `df15a75a` and a published GitHub
release carrying its wheel, sdist and SBOM:

| Deliverable | Version | Tag | Commit | Verification |
| -- | -- | -- | -- | -- |
| `rn-forge-commons` | `0.10.11` | `rn-forge-commons-v0.10.11` | `df15a75a` | Installs from PyPI and imports `rn_forge.commons` on Python 3.14 |
| `rn-forge-django` | `0.7.8` | `rn-forge-django-v0.7.8` | `df15a75a` | Installs from PyPI and imports `rn_forge.django` on Python 3.14 |
| `rn-forge-fastapi` | `0.6.0` | `rn-forge-fastapi-v0.6.0` | `df15a75a` | Installs from PyPI and imports `rn_forge.fastapi` on Python 3.14 |
| `rn-forge-sqlalchemy` | `0.2.9` | `rn-forge-sqlalchemy-v0.2.9` | `df15a75a` | Installs from PyPI and imports `rn_forge.sqlalchemy` on Python 3.14 |
| `rn-forge-web` | `0.5.4` | `rn-forge-web-v0.5.4` | `df15a75a` | Installs from PyPI and imports `rn_forge.web` on Python 3.14 |

`rn-forge-auth`, `rn-forge-cli`, `rn-forge-data` and `rn-forge-tooling` did not
change and keep their earlier versions. The `verify-release` job confirmed the
remote tags and clean installs, and `docs` deployed each released package's site
from `df15a75a`. commons 0.10.11 does not change `replaces.toml`, so
`task kiln:apply` has nothing to refresh. The `release-20` umbrella tag is
created by the first `main` run after this page says `shipped`.
