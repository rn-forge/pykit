# Release 16 — kiln pin, dependency updates and Sonar debt

|  |  |
| -- | -- |
| **Status** | shipped |
| **Start Date** | 2026-12-07 |
| **Finish Date** | 2026-12-07 |

The kiln pin moves to kiln's current head, and the open Dependabot updates are
taken ([E42](../../../specs/epics/E41-E50/E42-release-16-maintenance/index.md)).
The open Sonar issues on `main` are fixed or given a recorded reason. For kiln,
the replacement map bans the five document parsers as whole modules
([F40.4](../../../specs/epics/E31-E40/E40-replacement-map-and-opportunity-skill/F40.4-document-parser-module-bans.md)).

[Back to releases](../../index.md) ·
[Release runbook](../../../runbooks/releasing.md) ·
[Security evidence](security.md)

## Entry criteria

- Release 15 is shipped.
- Release 16 waits for the Release 15 shipped pull request to merge into `main`.

## Scope

<!-- BEGIN derived scope -->

| Feature | Epic | State |
| -- | -- | -- |
| [F40.4 — The document parsers are banned as whole modules](../../../specs/epics/E31-E40/E40-replacement-map-and-opportunity-skill/F40.4-document-parser-module-bans.md) | E40 | Closed |
| [F42.1 — Kiln pin and dependency updates](../../../specs/epics/E41-E50/E42-release-16-maintenance/F42.1-dependency-updates.md) | E42 | Closed |
| [F42.2 — Sonar debt](../../../specs/epics/E41-E50/E42-release-16-maintenance/F42.2-sonar-debt.md) | E42 | Closed |

<!-- END derived scope -->

## Decisions

None yet.

## Breaking changes

None.

## Progress

E42 and F40.4 are closed, the cut is done and the release is shipped. Each
version below is dated 2026-12-07:

| Package | Version | Reason |
| -- | -- | -- |
| `rn-forge-commons` | `0.10.6` | The replacement map bans the document parsers as whole modules; `stamina>=26.2.0`. |
| `rn-forge-cli` | `0.2.5` | `CliGroup.command` uses a PEP 695 type parameter; no behaviour change. |
| `rn-forge-web` | `0.5.1` | JSON goes through `JsonUtils`. |
| `rn-forge-auth` | `0.2.5` | JSON goes through `JsonUtils`. |
| `rn-forge-django` | `0.7.5` | JSON goes through `JsonUtils`. |
| `rn-forge-fastapi` | `0.5.7` | JSON goes through `JsonUtils`. |
| `rn-forge-sqlalchemy` | `0.2.8` | JSON goes through `JsonUtils`. |

Dependabot pull request [#57](https://github.com/rn-forge/pykit/pull/57) was
taken at the cut and is closed: the `stamina` floor is `>=26.2.0` in
`rn-forge-commons`, and `uv.lock` is at sqlalchemy 2.1.10 and stamina 26.2.0.
The sqlalchemy floors stay `>=2.0`, as S42.1.2 decided. Pull request
[#47](https://github.com/rn-forge/pykit/pull/47), which bumps
`github/codeql-action/upload-sarif` from 4.39.3 to 4.39.5 in
`.github/workflows/scorecard.yml`, is deferred: kiln generates that file and
kiln's head (75452fd3) still pins v4.39.3, so it moves with a later kiln pin.
Sonar S5864 (`AaJNjDqRnnxvcmdShEpf`) is a false positive the owner marks in
Sonar.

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

## Shipped

Shipped 2026-12-07. Every feature in scope is closed. The pull request
[#58](https://github.com/rn-forge/pykit/pull/58) merged into `main` as
`e0596ef9`, and
[run 47895799134](https://github.com/rn-forge/pykit/actions/runs/47895799134) at
`e0596ef9` passed every job on its first attempt, including `release`,
`verify-release`, `umbrella`, `sonar` and `docs`. The
[security evidence](security.md) records each baseline control's result.

PyPI serves these versions, each with a tag at `e0596ef9` and a published GitHub
release carrying its wheel, sdist and SBOM:

| Package | Version | Tag | Commit | Verification |
| -- | -- | -- | -- | -- |
| `rn-forge-commons` | `0.10.6` | `rn-forge-commons-v0.10.6` | `e0596ef9` | Installs from PyPI and imports `rn_forge.commons` on Python 3.15 |
| `rn-forge-cli` | `0.2.5` | `rn-forge-cli-v0.2.5` | `e0596ef9` | Installs from PyPI and imports `rn_forge.cli` on Python 3.15 |
| `rn-forge-web` | `0.5.1` | `rn-forge-web-v0.5.1` | `e0596ef9` | Installs from PyPI and imports `rn_forge.web` on Python 3.15 |
| `rn-forge-auth` | `0.2.5` | `rn-forge-auth-v0.2.5` | `e0596ef9` | Installs from PyPI and imports `rn_forge.auth` on Python 3.15 |
| `rn-forge-django` | `0.7.5` | `rn-forge-django-v0.7.5` | `e0596ef9` | Installs from PyPI and imports `rn_forge.django` on Python 3.15 |
| `rn-forge-fastapi` | `0.5.7` | `rn-forge-fastapi-v0.5.7` | `e0596ef9` | Installs from PyPI and imports `rn_forge.fastapi` on Python 3.15 |
| `rn-forge-sqlalchemy` | `0.2.8` | `rn-forge-sqlalchemy-v0.2.8` | `e0596ef9` | Installs from PyPI and imports `rn_forge.sqlalchemy` on Python 3.15 |

`rn-forge-data`, `rn-forge-devops` and `rn-forge-tooling` did not change and
keep their earlier versions. The `verify-release` job confirmed the remote tags
and clean installs; its log shows one failed PyPI install each for `auth`,
`django`, `fastapi` and `sqlalchemy`, which are retries while the index caught
up after the upload, not failures. Each released package's docs at
`https://rn-forge.github.io/pykit/packages/rn-forge-<package>/latest/` are
deployed from `e0596ef9`. Dependabot pull request
[#57](https://github.com/rn-forge/pykit/pull/57) was taken at the cut and is
closed; [#47](https://github.com/rn-forge/pykit/pull/47) stays deferred as
described under Progress. The `release-16` umbrella tag is created by the first
`main` run after this page says `shipped`.

Once `rn-forge-commons` 0.10.6 was on PyPI, kiln's replacement map picked up
F40.4's five whole-module bans, so `kiln doctor` found the root `pyproject.toml`
stale. `task kiln:apply` added the `yaml`, `ruamel`, `tomlkit`, `markdown` and
`markdown_it` TID251 entries in this shipped change, and `task lint` passes with
them.
