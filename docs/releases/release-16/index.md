# Release 16 — kiln pin, dependency updates and Sonar debt

|  |  |
| -- | -- |
| **Status** | planned |

The kiln pin moves to kiln's current head, and the open Dependabot updates are
taken ([E42](../../specs/epics/E42-release-16-maintenance/index.md)). The open
Sonar issues on `main` are fixed or given a recorded reason.

[Back to releases](../index.md) ·
[Release runbook](../../runbooks/releasing-packages.md)

## Entry criteria

- Release 15 is shipped.
- Release 16 waits for the Release 15 shipped pull request to merge into `main`.

## Scope

<!-- BEGIN derived scope -->

| Feature | Epic | State |
| -- | -- | -- |
| [F40.4 — The document parsers are banned as whole modules](../../specs/epics/E40-replacement-map-and-opportunity-skill/F40.4-document-parser-module-bans.md) | E40 | Closed |
| [F42.1 — Kiln pin and dependency updates](../../specs/epics/E42-release-16-maintenance/F42.1-dependency-updates.md) | E42 | Closed |
| [F42.2 — Sonar debt](../../specs/epics/E42-release-16-maintenance/F42.2-sonar-debt.md) | E42 | Closed |

<!-- END derived scope -->

## Decisions

None yet.

## Breaking changes

None known. SQLAlchemy 2.1 may change `rn-forge-sqlalchemy`; S42.1.2 records it.

## Progress

Scoped on 2026-12-07. No story is started.

## Commits

Commits whose subject names a scope ID, newest first:

```bash
git log --format='%h %ad %s' --date=short -E --grep='[FS]42\.'
```

```text
```

## Exit criteria

- Every feature on this page's Scope is `Closed`.
- No Dependabot pull request is open against `main`, or each open one is listed
  on this page as deferred, with its reason.
- `task docs:generate` leaves the working tree unchanged.
- The main CI, including the Sonar gate, passes on the release's version bumps.
