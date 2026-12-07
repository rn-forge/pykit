# Release 16 — kiln pin, dependency updates and Sonar debt

|  |  |
| -- | -- |
| **Status** | planned |

The kiln pin moves to kiln's current head, and the open Dependabot updates are
taken ([E42](../../specs/epics/E42-release-16-maintenance/index.md)). The open
Sonar issues on `main` are fixed or given a recorded reason. For kiln, the
replacement map bans the five document parsers as whole modules
([F40.4](../../specs/epics/E40-replacement-map-and-opportunity-skill/F40.4-document-parser-module-bans.md)).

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

None.

## Progress

E42 and F40.4 are closed, and the cut is done. Each version below is dated
2026-12-07:

| Package | Version | Reason |
| -- | -- | -- |
| `rn-forge-commons` | `0.10.6` | The replacement map bans the document parsers as whole modules; `stamina>=26.2.0`. |
| `rn-forge-cli` | `0.2.5` | `CliGroup.command` uses a PEP 695 type parameter; no behaviour change. |
| `rn-forge-web` | `0.5.1` | JSON goes through `JsonUtils`. |
| `rn-forge-auth` | `0.2.5` | JSON goes through `JsonUtils`. |
| `rn-forge-django` | `0.7.5` | JSON goes through `JsonUtils`. |
| `rn-forge-fastapi` | `0.5.7` | JSON goes through `JsonUtils`. |
| `rn-forge-sqlalchemy` | `0.2.8` | JSON goes through `JsonUtils`. |

Dependabot pull request [#57](https://github.com/rn-forge/pykit/pull/57) is
taken: the `stamina` floor is `>=26.2.0` in `rn-forge-commons`, and `uv.lock` is
at sqlalchemy 2.1.10 and stamina 26.2.0. The sqlalchemy floors stay `>=2.0`, as
S42.1.2 decided. Pull request [#47](https://github.com/rn-forge/pykit/pull/47),
which bumps `github/codeql-action/upload-sarif` from 4.39.3 to 4.39.5 in
`.github/workflows/scorecard.yml`, is deferred: kiln generates that file and
kiln's head (75452fd3) still pins v4.39.3, so it moves with a later kiln pin.
Sonar S5864 (`AaJNjDqRnnxvcmdShEpf`) is a false positive the owner marks in
Sonar.

Next is the owner's approval, the pull request to `main` and the merge.

## Commits

Commits whose subject names a scope ID, newest first:

```bash
git log --format='%h %ad %s' --date=short -E --grep='[FS](42|40\.4)[., ]'
```

```text
643c5336 2026-12-07 S40.4.1, F40.4, E40 close
3965b39e 2026-12-07 S40.4.1 brief
309e7099 2026-12-07 S42.2.2, F42.1, F42.2, E42 close
a920b771 2026-12-07 S42.2.2 brief
8e8a3782 2026-12-07 S42.1.1
ad8dae60 2026-12-07 S42.1.2
2e07d42f 2026-12-07 S42.2.1
efad4b93 2026-12-07 E42 wave 1 briefs: S42.1.1, S42.1.2, S42.2.1
```

## Exit criteria

- Every feature on this page's Scope is `Closed`.
- No Dependabot pull request is open against `main`, or each open one is listed
  on this page as deferred, with its reason.
- `task docs:generate` leaves the working tree unchanged.
- The main CI, including the Sonar gate, passes on the release's version bumps.
