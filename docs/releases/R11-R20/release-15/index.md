# Release 15 — Commons seams for consumers

|  |  |
| -- | -- |
| **Status** | shipped |
| **Start Date** | 2026-12-04 |
| **Finish Date** | 2026-12-06 |

`rn-forge-commons` closes the gaps that make a consumer import `rich` or
`subprocess` itself, found in the macsetup review
([E39](../../../specs/epics/E31-E40/E39-consumer-gaps-from-macsetup-review/index.md)):
a public markup escape on the console, a process runner seam with a test double,
and a guide to both. Each of commons, cli and tooling ships `replaces.toml`, a
map of the raw imports it replaces, and commons re-exports the library types its
replacements return
([E40](../../../specs/epics/E31-E40/E40-replacement-map-and-opportunity-skill/index.md)).
`rn-forge-web` gains `ProblemError`, a base for an application's problem
hierarchy, and camelCases problem extension keys
([E41](../../../specs/epics/E41-E50/E41-application-error-base/index.md)). Long
work in a local-first application gets an async job runner in commons and an
optional durable queue in `rn-forge-sqlalchemy`
([F17.6](../../../specs/epics/E11-E20/E17-local-first-web-app-extraction/F17.6-durable-job-queue.md)).

[Back to releases](../../index.md) ·
[Release runbook](../../../runbooks/releasing.md) ·
[Security evidence](security.md)

## Entry criteria

- Release 14 is shipped.

## Scope

<!-- BEGIN derived scope -->

| Feature | Epic | State |
| -- | -- | -- |
| [F17.6 — Durable in-process job queue](../../../specs/epics/E11-E20/E17-local-first-web-app-extraction/F17.6-durable-job-queue.md) | E17 | Closed |
| [F39.1 — Markup escape on the console](../../../specs/epics/E31-E40/E39-consumer-gaps-from-macsetup-review/F39.1-markup-escape-on-the-console.md) | E39 | Closed |
| [F39.2 — Process runner seam in commons](../../../specs/epics/E31-E40/E39-consumer-gaps-from-macsetup-review/F39.2-process-runner-seam.md) | E39 | Closed |
| [F39.3 — Consumer guidance](../../../specs/epics/E31-E40/E39-consumer-gaps-from-macsetup-review/F39.3-consumer-guidance.md) | E39 | Closed |
| [F40.1 — Replacement map](../../../specs/epics/E31-E40/E40-replacement-map-and-opportunity-skill/F40.1-replacement-map.md) | E40 | Closed |
| [F40.2 — Type re-exports](../../../specs/epics/E31-E40/E40-replacement-map-and-opportunity-skill/F40.2-type-re-exports.md) | E40 | Closed |
| [F40.3 — Opportunity skill](../../../specs/epics/E31-E40/E40-replacement-map-and-opportunity-skill/F40.3-opportunity-skill.md) | E40 | Closed |
| [F41.1 — Problem error base](../../../specs/epics/E41-E50/E41-application-error-base/F41.1-problem-error-base.md) | E41 | Closed |

<!-- END derived scope -->

## Decisions

- 2026-12-05, owner: E40 and E41 join this release's scope.
- 2026-12-06, owner: F17.6 joins this release's scope, settled against Apollo,
  TwinPath and PhotoTidy; F15.5 and F15.7 stay deferred after the same review.

## Breaking changes

- `rn-forge-web`: problem extension keys are camelCased on the wire
  ([S41.1.1](../../../specs/epics/E41-E50/E41-application-error-base/F41.1-problem-error-base.md#s4111-extension-keys-are-camelcase-on-the-wire)).
  An application that publishes snake_case extension keys sees them
  camelCased.
- `rn-forge-auth`, `rn-forge-django`, `rn-forge-fastapi` and
  `rn-forge-sqlalchemy` require `rn-forge-web>=0.5.0,<0.6`; they no longer
  install beside `rn-forge-web` 0.4.

## Progress

E39, E40, E41 and F17.6 are closed, the cut is done and the release is shipped.
Each version below is dated 2026-12-06:

| Package | Version | Reason |
| -- | -- | -- |
| `rn-forge-commons` | `0.10.5` | `JobRunner`, `replaces.toml`, type re-exports and `AppConsole.escape`; `dacite>=1.9.3`. |
| `rn-forge-cli` | `0.2.4` | `replaces.toml`; `typer>=0.29.3`. |
| `rn-forge-tooling` | `0.5.1` | `replaces.toml`. |
| `rn-forge-web` | `0.5.0` | Breaking change: problem extension keys are camelCased; adds `ProblemError`. |
| `rn-forge-sqlalchemy` | `0.2.7` | The `jobs` subpackage; requires `rn-forge-web>=0.5.0`. |
| `rn-forge-auth` | `0.2.4` | Requires `rn-forge-web>=0.5.0` and `redis>=8.2.0` for the `redis` extra. |
| `rn-forge-django` | `0.7.4` | Requires `rn-forge-web>=0.5.0`. |
| `rn-forge-fastapi` | `0.5.6` | Requires `rn-forge-web>=0.5.0` and `httpx>=0.29.0` for the `testing` extra. |

Dependabot pull request [#53](https://github.com/rn-forge/pykit/pull/53) was
taken at the cut and is closed: its floors are in the package manifests and
`uv.lock` carries the versions. Pull request
[#47](https://github.com/rn-forge/pykit/pull/47), which bumps
`github/codeql-action/upload-sarif` in `.github/workflows/scorecard.yml`, is
deferred until kiln's pin moves: kiln generates that file, so the pin moves with
kiln, not by hand.

## Commits

Commits whose subject names a scope ID, newest first:

```bash
git log --format='%h %ad %s' --date=short -E --grep='[FS](39|40|41|17\.6)[., ]'
```

```text
232d8b6c 2026-12-06 F17.6, E17 close
c6c1adc0 2026-12-06 S17.6.3
b4740f72 2026-12-06 Briefs: S17.6.3
dae2f243 2026-12-06 S17.6.2
f92f2e5a 2026-12-06 Briefs: S17.6.2
d9b3d7f2 2026-12-06 S17.6.4
f8521121 2026-12-06 Briefs: S17.6.4
a4730c54 2026-12-06 Release 15 elaboration: F17.6 into scope, S17.6.1 close; F15.5, F15.7 review
a090dbc1 2026-12-05 F40.1, F40.2, F40.3, E40, F41.1, E41 close
83562a6a 2026-12-05 S40.3.1
28ff500f 2026-12-05 S40.1.4
232030e3 2026-12-05 S41.1.3
a3462b3b 2026-12-05 Briefs: S40.3.1
aafdc5cb 2026-12-05 S40.2.1
3711add0 2026-12-05 Briefs: S40.1.4, S41.1.3
de6d7210 2026-12-05 S40.1.3
b6a189c0 2026-12-05 S41.1.2
3fdc4113 2026-12-05 Briefs: S40.2.1
1396508f 2026-12-05 S40.1.1
0b70fa6f 2026-12-05 S40.1.2
a6509072 2026-12-05 Briefs: S41.1.2
568f6937 2026-12-05 S41.1.1
d59c6a9b 2026-12-05 Briefs: S40.1.1, S40.1.2, S40.1.3, S41.1.1
7b0c1beb 2026-12-04 S39.3.1, F39.3, E39 close
7561bcd7 2026-12-04 Briefs: S39.3.1
88ade32d 2026-12-04 S39.2.2, F39.2 close
31b7f032 2026-12-04 Briefs: S39.2.2
f0b747b7 2026-12-04 S39.2.1
83a7ead8 2026-12-04 S39.1.1, F39.1 close
d5810d66 2026-12-04 Briefs: S39.1.1, S39.2.1
92bb93ab 2026-12-04 Release 15 elaboration: E39 (F39.1, F39.2, F39.3) into scope
```

## Exit criteria

- Every feature on this page's Scope is `Closed`.
- `task docs:generate` leaves the working tree unchanged.
- The main CI, including the Sonar gate, passes on the release's version bumps.
- Each changed package is tagged on the remote and installs from PyPI.
- No Dependabot pull request is open against `main`, or each open one is listed
  on this page as deferred with its reason.

## Shipped

Shipped 2026-12-06. Every feature in scope is closed. The pull request
[#55](https://github.com/rn-forge/pykit/pull/55) merged into `main` as
`8db94c1b`, and
[run 47711212994](https://github.com/rn-forge/pykit/actions/runs/47711212994) at
`8db94c1b` passed every job on its first attempt, including `release`,
`verify-release`, `umbrella`, `sonar` and `docs`. The
[security evidence](security.md) records each baseline control's result.

PyPI serves these versions (200), each with a tag at `8db94c1b` and a published
GitHub release carrying its wheel, sdist and SBOM:

| Package | Version | Tag | Commit | Verification |
| -- | -- | -- | -- | -- |
| `rn-forge-commons` | `0.10.5` | `rn-forge-commons-v0.10.5` | `8db94c1b` | Installs from PyPI and imports `rn_forge.commons` on Python 3.15 |
| `rn-forge-cli` | `0.2.4` | `rn-forge-cli-v0.2.4` | `8db94c1b` | Installs from PyPI and imports `rn_forge.cli` on Python 3.15 |
| `rn-forge-tooling` | `0.5.1` | `rn-forge-tooling-v0.5.1` | `8db94c1b` | Installs from PyPI and imports `rn_forge.tooling` on Python 3.15 |
| `rn-forge-web` | `0.5.0` | `rn-forge-web-v0.5.0` | `8db94c1b` | Installs from PyPI and imports `rn_forge.web` on Python 3.15 |
| `rn-forge-sqlalchemy` | `0.2.7` | `rn-forge-sqlalchemy-v0.2.7` | `8db94c1b` | Installs from PyPI and imports `rn_forge.sqlalchemy` on Python 3.15 |
| `rn-forge-auth` | `0.2.4` | `rn-forge-auth-v0.2.4` | `8db94c1b` | Installs from PyPI and imports `rn_forge.auth` on Python 3.15 |
| `rn-forge-django` | `0.7.4` | `rn-forge-django-v0.7.4` | `8db94c1b` | Installs from PyPI and imports `rn_forge.django` on Python 3.15 |
| `rn-forge-fastapi` | `0.5.6` | `rn-forge-fastapi-v0.5.6` | `8db94c1b` | Installs from PyPI and imports `rn_forge.fastapi` on Python 3.15 |

`rn-forge-data` and `rn-forge-devops` did not change and keep their earlier
versions. The `verify-release` job confirmed the remote tags and clean installs.
Each released package's docs at
`https://rn-forge.github.io/pykit/packages/rn-forge-<package>/latest/` are
deployed from `8db94c1b`. Dependabot pull request
[#53](https://github.com/rn-forge/pykit/pull/53) was taken at the cut and is
closed; [#47](https://github.com/rn-forge/pykit/pull/47) stays deferred as
described under Progress. The `release-15` umbrella tag is created by the first
`main` run after this page says `shipped`.
