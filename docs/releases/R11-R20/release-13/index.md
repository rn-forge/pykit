# Release 13 — Explicit client errors

|  |  |
| -- | -- |
| **Status** | shipped |
| **Start Date** | 2026-11-25 |
| **Finish Date** | 2026-12-03 |

`rn-forge-web` stops turning built-in exceptions into client errors
([E34](../../../specs/epics/E31-E40/E34-explicit-client-errors/index.md)). Three
kit exceptions, `BadRequest`, `NotFound` and `ValidationFailed`, answer 400, 404
and 422, and a `ValueError` or `LookupError` falls back to 500. The packages
that use `rn-forge-web` take the new floor. The release also moves the kiln pin
and clears the open Sonar issues
([E35](../../../specs/epics/E31-E40/E35-release-13-maintenance/index.md)).

[Back to releases](../../index.md) ·
[Release runbook](../../../runbooks/releasing.md) ·
[Security evidence](security.md)

## Entry criteria

- Release 12 is shipped.

## Scope

<!-- BEGIN derived scope -->

| Feature | Epic | State |
| -- | -- | -- |
| [F34.1 — Explicit client errors](../../../specs/epics/E31-E40/E34-explicit-client-errors/F34.1-explicit-client-errors.md) | E34 | Closed |
| [F35.1 — kiln pin to 9f1a6036](../../../specs/epics/E31-E40/E35-release-13-maintenance/F35.1-kiln-pin.md) | E35 | Closed |
| [F35.2 — Sonar debt](../../../specs/epics/E31-E40/E35-release-13-maintenance/F35.2-sonar-debt.md) | E35 | Closed |

<!-- END derived scope -->

## Decisions

None so far.

## Breaking changes

- `rn-forge-web`: `default_registry()` no longer maps `ValueError` to
  `validation-error` (422) or `LookupError` to `not-found` (404); both answer
  `internal-error` (500). An application that raised them to answer 422 or 404
  raises `ValidationFailed` or `NotFound` instead.

## Progress

All scope is closed and the release is shipped. E35 moved the kiln pin to
`9f1a6036` and fixed the 12 open Sonar issues. E34 added `BadRequest`,
`NotFound` and `ValidationFailed` to `rn-forge-web`, dropped the built-in rows
from `default_registry()`, and switched the kit's own raises on the web, FastAPI
and Django stacks.

The cut chose these versions, each dated 2026-12-02:

| Package | Version | Reason |
| -- | -- | -- |
| `rn-forge-web` | `0.4.0` | Breaking change; `secure>=2.0.2`. |
| `rn-forge-fastapi` | `0.5.4` | `rn-forge-web>=0.4.0`; `python-multipart>=0.0.34`. |
| `rn-forge-django` | `0.7.2` | `rn-forge-web>=0.4.0`; `django-import-export>=4.4.6`. |
| `rn-forge-auth` | `0.2.3` | `rn-forge-web>=0.4.0`; `joserfc>=1.8.0`. |
| `rn-forge-sqlalchemy` | `0.2.6` | `rn-forge-web>=0.4.0`. |
| `rn-forge-commons` | `0.10.3` | `purgatory>=3.0.2`; Sonar refactor. |
| `rn-forge-tooling` | `0.4.1` | Sonar refactor. |

`rn-forge-cli`, `rn-forge-data` and `rn-forge-devops` did not change.

Dependabot pull request [#48](https://github.com/rn-forge/pykit/pull/48), the
Python group, is taken at the cut: its floors are in the package manifests and
`uv.lock` carries the versions. Pull request #45 was closed. Pull request
[#47](https://github.com/rn-forge/pykit/pull/47), which bumps
`github/codeql-action/upload-sarif` in `.github/workflows/scorecard.yml`, is
deferred. kiln generates that file, so the pin moves with kiln, not by hand.

## Commits

Commits whose subject names a scope ID, newest first:

```bash
git log --format='%h %ad %s' --date=short -E --grep='[FS]3[45]\.'
```

```text
6ea6bd2c 2026-11-25 S34.1.3, F34.1, E34 close
8b4e2865 2026-11-25 Briefs: S34.1.3
7c5357b3 2026-11-25 S34.1.2
d4ac0ca7 2026-11-25 Briefs: S34.1.2
9f8b61fc 2026-11-25 S34.1.1
a9c0c8f4 2026-11-25 S35.2.1, F35.2, E35 close
fee3bad1 2026-11-25 Briefs: S34.1.1, S35.2.1; F34.1 kit call sites split by story
d5b18202 2026-11-25 S35.1.1, F35.1 close: kiln pin 9f1a6036 and apply
e9f1dd97 2026-11-25 Release 13 elaboration: E34 into scope; E35 (F35.1, F35.2)
```

## Exit criteria

- Every feature on this page's Scope is `Closed`.
- `task docs:generate` leaves the working tree unchanged.
- The main CI, including the Sonar gate, passes on the release's version bumps.
- Each changed package is tagged on the remote and installs from PyPI.
- No Dependabot pull request is open against `main`, or each open one is listed
  on this page as deferred with its reason.

## Shipped

Shipped 2026-12-03. Every feature in scope is closed. The pull request
[#49](https://github.com/rn-forge/pykit/pull/49) merged into `main` as
`0eb0b471`, and
[run 47045606941](https://github.com/rn-forge/pykit/actions/runs/47045606941) at
`0eb0b471` passed every job on its first attempt, including `release`,
`verify-release`, `umbrella`, `sonar` and `docs`. The
[security evidence](security.md) records each baseline control's result.

PyPI serves these versions (200), each with a tag at `0eb0b471` and a published
GitHub release carrying its wheel, sdist and SBOM:

| Package | Version | Tag | Commit | Verification |
| -- | -- | -- | -- | -- |
| `rn-forge-web` | `0.4.0` | `rn-forge-web-v0.4.0` | `0eb0b471` | Installs from PyPI and imports `rn_forge.web` on Python 3.14 |
| `rn-forge-fastapi` | `0.5.4` | `rn-forge-fastapi-v0.5.4` | `0eb0b471` | Installs from PyPI and imports `rn_forge.fastapi` on Python 3.14 |
| `rn-forge-django` | `0.7.2` | `rn-forge-django-v0.7.2` | `0eb0b471` | Installs from PyPI and imports `rn_forge.django` on Python 3.14 |
| `rn-forge-auth` | `0.2.3` | `rn-forge-auth-v0.2.3` | `0eb0b471` | Installs from PyPI and imports `rn_forge.auth` on Python 3.14 |
| `rn-forge-sqlalchemy` | `0.2.6` | `rn-forge-sqlalchemy-v0.2.6` | `0eb0b471` | Installs from PyPI and imports `rn_forge.sqlalchemy` on Python 3.14 |
| `rn-forge-commons` | `0.10.3` | `rn-forge-commons-v0.10.3` | `0eb0b471` | Installs from PyPI and imports `rn_forge.commons` on Python 3.14 |
| `rn-forge-tooling` | `0.4.1` | `rn-forge-tooling-v0.4.1` | `0eb0b471` | Installs from PyPI and imports `rn_forge.tooling` on Python 3.14 |

`rn-forge-cli`, `rn-forge-data` and `rn-forge-devops` did not change and keep
their earlier versions. The `verify-release` job confirmed the remote tags and
clean installs. Each released package's docs at
`https://rn-forge.github.io/pykit/packages/rn-forge-<package>/latest/` are
deployed from `0eb0b471`, and the root Pages deploy succeeded without the
artifact-listing retry. Dependabot pull request
[#47](https://github.com/rn-forge/pykit/pull/47) stays deferred as described
under Progress. The `release-13` umbrella tag is created by the first `main` run
after this page says `shipped`.
