# Release 18 — Dependency updates and approval wording

|  |  |
| -- | -- |
| **Status** | in progress |

The Dependabot update deferred from Release 17 is taken
([E46](../../specs/epics/E46-release-18-maintenance/index.md)).
`approve_blocking` names a deletion or removal in its prompt, and its diff shows
the keys a keys artifact drops
([F18.9](../../specs/epics/E18-kiln-extraction/F18.9-approval-prompt-names-a-removal.md)).

[Back to releases](../index.md) ·
[Release runbook](../../runbooks/releasing-packages.md)

## Entry criteria

- Release 17 is shipped.

## Scope

<!-- BEGIN derived scope -->

| Feature | Epic | State |
| -- | -- | -- |
| [F18.9 — The approval prompt names a removal and diffs dropped keys](../../specs/epics/E18-kiln-extraction/F18.9-approval-prompt-names-a-removal.md) | E18 | Closed |
| [F46.1 — Dependency updates](../../specs/epics/E46-release-18-maintenance/F46.1-dependency-updates.md) | E46 | Closed |

<!-- END derived scope -->

## Decisions

None yet.

## Breaking changes

None.

## Progress

F46.1 is closed (2026-12-09) and merged on `feature/release-18`. F18.9 joined
the scope on 2026-12-09, is closed the same day and ships `rn-forge-tooling`
0.5.3.

## Exit criteria

- Every feature on this page's Scope is `Closed`.
- No Dependabot pull request is open against `main`, or each open one is listed
  on this page as deferred, with its reason.
- `task docs:generate` leaves the working tree unchanged.
- The main CI, including the Sonar gate, passes on the release's version bumps.

## Shipped

| Deliverable | Version | Tag | Commit | Verification |
| -- | -- | -- | -- | -- |
