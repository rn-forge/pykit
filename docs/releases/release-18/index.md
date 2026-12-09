# Release 18 — Dependency updates

|  |  |
| -- | -- |
| **Status** | in progress |

The Dependabot update deferred from Release 17 is taken
([E46](../../specs/epics/E46-release-18-maintenance/index.md)).

[Back to releases](../index.md) ·
[Release runbook](../../runbooks/releasing-packages.md)

## Entry criteria

- Release 17 is shipped.

## Scope

<!-- BEGIN derived scope -->

| Feature | Epic | State |
| -- | -- | -- |
| [F46.1 — Dependency updates](../../specs/epics/E46-release-18-maintenance/F46.1-dependency-updates.md) | E46 | Closed |

<!-- END derived scope -->

## Decisions

None yet.

## Breaking changes

None.

## Progress

F46.1 is closed (2026-12-09) and merged on `feature/release-18`.

## Exit criteria

- Every feature on this page's Scope is `Closed`.
- No Dependabot pull request is open against `main`, or each open one is listed
  on this page as deferred, with its reason.
- `task docs:generate` leaves the working tree unchanged.
- The main CI, including the Sonar gate, passes on the release's version bumps.

## Shipped

| Deliverable | Version | Tag | Commit | Verification |
| -- | -- | -- | -- | -- |
