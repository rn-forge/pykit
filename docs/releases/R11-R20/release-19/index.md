# Release 19 — Docs-only CI and dependency updates

|  |  |
| -- | -- |
| **Status** | in progress |
| **Start Date** | 2026-12-12 |

kiln moves to a pin that runs no package tests for a change to documentation
alone, and the tests that read pykit's documentation run as a `docs` suite of
their own ([E52](../../../specs/epics/E51-E60/E52-docs-only-ci/index.md)). The
Dependabot update deferred from Release 18 is taken
([E53](../../../specs/epics/E51-E60/E53-release-19-maintenance/index.md)).

[Back to releases](../../index.md) ·
[Release runbook](../../../runbooks/releasing.md)

## Entry criteria

- Release 18 is shipped.

## Scope

<!-- BEGIN derived scope -->

| Feature | Epic | State |
| -- | -- | -- |
| [F52.1 — Kiln pin and the `docs` suite](../../../specs/epics/E51-E60/E52-docs-only-ci/F52.1-kiln-pin-and-docs-suite.md) | E52 | Closed |
| [F53.1 — Dependency updates](../../../specs/epics/E51-E60/E53-release-19-maintenance/F53.1-dependency-updates.md) | E53 | Closed |

<!-- END derived scope -->

## Decisions

None yet.

## Breaking changes

None.

## Progress

E52 and E53 joined the scope on 2026-12-12 and closed the same day. kiln is
pinned to `356c962b` (`feature/v1`), and the six tests that read pykit's
documentation run as the `docs` workspace suite. Dependabot #67 is taken on the
branch and is closed once the cut merges. Versions in the tree: `rn-forge-auth`
0.2.6, `rn-forge-commons` 0.10.10, `rn-forge-data` 0.1.10, `rn-forge-django`
0.7.7, `rn-forge-fastapi` 0.5.9 and `rn-forge-web` 0.5.3. Next is the cut.

## Commits

Commits whose subject names a scope ID, newest first:

```bash
git log --format='%h %ad %s' --date=short -E --grep='(^|[ ,])[EFS]5[23](\.|,| |$)'
```

```text
b103d9fb 2026-12-12 S53.1.1, F53.1, E53 close
1f7a4986 2026-12-12 S52.1.2, F52.1, E52 close
0ee9a7f9 2026-12-12 S52.1.2, S53.1.1 briefs
c13a3205 2026-12-12 S52.1.1
32345a13 2026-12-12 S52.1.1 brief, F52.1 and F53.1 active
1e37f399 2026-12-12 Release 19 scope: E52, F52.1, E53, F53.1
```

## Exit criteria

- Every feature on this page's Scope is `Closed`.
- No Dependabot pull request is open against `main`, or each open one is listed
  on this page under `## Deferred Dependabot pull requests`, with its reason.
- `task docs:generate` leaves the working tree unchanged.
- The main CI, including the Sonar gate, passes on the release's version bumps.
