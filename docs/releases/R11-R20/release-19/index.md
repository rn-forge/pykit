# Release 19 — Docs-only CI and dependency updates

|  |  |
| -- | -- |
| **Status** | shipped |
| **Start Date** | 2026-12-12 |
| **Finish Date** | 2026-12-23 |

kiln moves to a pin that runs no package tests for a change to documentation
alone, and the tests that read pykit's documentation run as a `docs` suite of
their own ([E52](../../../specs/epics/E51-E60/E52-docs-only-ci/index.md)). The
Dependabot update deferred from Release 18 is taken
([E53](../../../specs/epics/E51-E60/E53-release-19-maintenance/index.md)).

[Back to releases](../../index.md) ·
[Release runbook](../../../runbooks/releasing.md) ·
[Security evidence](security.md)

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

E52 and E53 joined the scope on 2026-12-12 and closed the same day. The cut pull
request [#69](https://github.com/rn-forge/pykit/pull/69) merged on 2026-12-23,
and the release shipped the same day. Versions in the tree: `rn-forge-auth`
0.2.6, `rn-forge-commons` 0.10.10, `rn-forge-data` 0.1.10, `rn-forge-django`
0.7.7, `rn-forge-fastapi` 0.5.9 and `rn-forge-web` 0.5.3.

Two commits joined the cut before it merged. `b0ac572a` moves the lock's
`sqlparse` from 0.6.0 to 0.6.1 for CVE-2026-112307; no package's requirements
change. `d75c7c58` moves the kiln pin from `356c962b` to `4b495062` with
`kiln upgrade`, which puts release pages in range folders of ten.

## Deferred Dependabot pull requests

- [#71](https://github.com/rn-forge/pykit/pull/71) (python group: `django-stubs`
  6.1.3, `ruff` 0.17.7, `types-authlib`) opened after the cut merged. It is
  deferred to the next release, which absorbs it on its branch.

[#67](https://github.com/rn-forge/pykit/pull/67), deferred from Release 18, was
taken on the release branch
([F53.1](../../../specs/epics/E51-E60/E53-release-19-maintenance/F53.1-dependency-updates.md))
and is closed.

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

## Shipped

Shipped 2026-12-23. Every feature in scope is closed. The cut pull request
[#69](https://github.com/rn-forge/pykit/pull/69) merged into `main` as
`432331a0`.
[Run 51383746411](https://github.com/rn-forge/pykit/actions/runs/51383746411) at
`432331a0` passed every job on attempt 1, including `release`, `verify-release`,
`umbrella`, `sonar` and `docs`. The [security evidence](security.md) records
each baseline control's result.

PyPI serves these versions, each with a tag at `432331a0` and a published GitHub
release carrying its wheel, sdist and SBOM:

| Deliverable | Version | Tag | Commit | Verification |
| -- | -- | -- | -- | -- |
| `rn-forge-auth` | `0.2.6` | `rn-forge-auth-v0.2.6` | `432331a0` | Installs from PyPI and imports `rn_forge.auth` on Python 3.14 |
| `rn-forge-commons` | `0.10.10` | `rn-forge-commons-v0.10.10` | `432331a0` | Installs from PyPI and imports `rn_forge.commons` on Python 3.14 |
| `rn-forge-data` | `0.1.10` | `rn-forge-data-v0.1.10` | `432331a0` | Installs from PyPI and imports `rn_forge.data` on Python 3.14 |
| `rn-forge-django` | `0.7.7` | `rn-forge-django-v0.7.7` | `432331a0` | Installs from PyPI and imports `rn_forge.django` on Python 3.14 |
| `rn-forge-fastapi` | `0.5.9` | `rn-forge-fastapi-v0.5.9` | `432331a0` | Installs from PyPI and imports `rn_forge.fastapi` on Python 3.14 |
| `rn-forge-web` | `0.5.3` | `rn-forge-web-v0.5.3` | `432331a0` | Installs from PyPI and imports `rn_forge.web` on Python 3.14 |

`rn-forge-cli`, `rn-forge-sqlalchemy` and `rn-forge-tooling` did not change and
keep their earlier versions. The `verify-release` job confirmed the remote tags
and clean installs, and `docs` deployed each released package's site from
`432331a0`. commons 0.10.10 does not change `replaces.toml`, so
`task kiln:apply` has nothing to refresh. The `release-19` umbrella tag is
created by the first `main` run after this page says `shipped`.
