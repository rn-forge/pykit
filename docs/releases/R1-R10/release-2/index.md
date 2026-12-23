# Release 2 — workspace automation

|  |  |
| -- | -- |
| **Status** | shipped |
| **Start Date** | 2026-09-29 |
| **Finish Date** | 2026-10-03 |

The discovered CI pipeline, its hardening, the generated spec board and Sonar
remediation: CI plans its jobs from the workspace manifests, releases become
safe to rerun, scope is generated from feature metadata, and Sonar findings are
resolved with local feedback and correct branch attribution.

[Back to releases](../../index.md) ·
[Release runbook](../../../runbooks/releasing.md)

## Entry criteria

- Release 1 is shipped.

## Scope

<!-- BEGIN derived scope -->

| Feature | Epic | State |
| -- | -- | -- |
| [F14.1 — Discovered pipeline](../../../specs/epics/E11-E20/E14-workspace-automation/F14.1-discovered-pipeline.md) | E14 | Closed |
| [F14.2 — Pipeline hardening](../../../specs/epics/E11-E20/E14-workspace-automation/F14.2-pipeline-hardening.md) | E14 | Closed |
| [F14.3 — Generated board](../../../specs/epics/E11-E20/E14-workspace-automation/F14.3-generated-board.md) | E14 | Closed |
| [F14.4 — Sonar remediation and analysis targeting](../../../specs/epics/E11-E20/E14-workspace-automation/F14.4-sonar-remediation.md) | E14 | Closed |

<!-- END derived scope -->

## Decisions

None yet.

## Breaking changes

None. F14.4 changed package source in six packages (commons, django, fastapi,
sqlalchemy, tooling, web), but no public signature or documented behavior
changed. The one behavior change: Django's `SequenceGenerator` revalidates
`name` and quotes it with `connection.ops.quote_name` before each PostgreSQL
statement, so a `name` reassigned to an unsafe value now raises `AppException`
before any SQL runs. The rest is refactors (helper extraction, PEP 695 generics,
module constants, `asyncio.timeout` in the private `_run_bounded`, a sync
private FastAPI catalog handler). No version changed, so none of it is published
yet; it ships with each package's next version bump.

## Progress

Shipped 2026-10-03. F14.1 to F14.4 are Closed. The
[push to `main`](https://github.com/rn-forge/pykit/actions/runs/37159567899) at
merge commit `ca04bca` planned all seven packages, skipped all seven as already
published, passed every verify, postgres, smoke and suite job plus
`external-install` and `docs`, and logged a failed Sonar gate that was then
cleared by owner-authorized false-positive dispositions on main. This close-out
PR's gate and the post-merge `main` push are the final confirmation; if that run
fails, F14.4 is reopened.

## Commits

Commits whose subject names a scope ID, newest first:

```bash
git log --format='%h %ad %s' --date=short -E --grep='F14\.[1234]|S14\.[1234]\.'
```

## Exit criteria

- F14.1, F14.2, F14.3 and F14.4 are `Closed`, and
  `docs/_update_board.sh --check` passes with all four on this page's Scope.
- F14.4's main analysis was reconciled at `ca04bca` after the dispositions: gate
  OK, no open valid finding. The final confirmation is the close-out PR's gate
  and the post-merge `main` push, whose `ci-ok` fails if the Sonar gate fails.
  If that run fails, F14.4 is reopened.

**Amended 2026-10-03:** this replaces "F14.4's final main analysis passes the
existing quality gate and has no unresolved valid Sonar findings", which a
pre-merge run cannot prove.

## Shipped

This release shipped no new package version. The workflow planned all seven
packages on the `main` push and skipped each as already published
([run 37159567899](https://github.com/rn-forge/pykit/actions/runs/37159567899)).

| Deliverable | Version | Tag | Commit | Verification |
| -- | -- | -- | -- | -- |
| `rn-forge-commons` | `0.5.0` (unchanged) | `rn-forge-commons-v0.5.0` | `f3d1757` | already published, skipped |
| `rn-forge-cli` | `0.1.0` (unchanged) | `rn-forge-cli-v0.1.0` | `f3d1757` | already published, skipped |
| `rn-forge-web` | `0.1.0` (unchanged) | `rn-forge-web-v0.1.0` | `f3d1757` | already published, skipped |
| `rn-forge-django` | `0.3.0` (unchanged) | `rn-forge-django-v0.3.0` | `f3d1757` | already published, skipped |
| `rn-forge-fastapi` | `0.1.0` (unchanged) | `rn-forge-fastapi-v0.1.0` | `f3d1757` | already published, skipped |
| `rn-forge-tooling` | `0.2.0` (unchanged) | `rn-forge-tooling-v0.2.0` | `f3d1757` | already published, skipped |
| `rn-forge-sqlalchemy` | `0.1.0` (unchanged) | `rn-forge-sqlalchemy-v0.1.0` | `f3d1757` | already published, skipped |

The workspace-ci automation, the generated board and the Sonar remediation are
repository changes, not packages.
