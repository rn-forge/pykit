# Release 18 — Dependency updates, approval wording and extensible commands

|  |  |
| -- | -- |
| **Status** | shipped |
| **Start Date** | 2026-12-09 |
| **Finish Date** | 2026-12-12 |

The Dependabot update deferred from Release 17 is taken
([E46](../../../specs/epics/E41-E50/E46-release-18-maintenance/index.md)).
`approve_blocking` names a deletion or removal in its prompt, and its diff shows
the keys a keys artifact drops
([F18.9](../../../specs/epics/E11-E20/E18-kiln-extraction/F18.9-approval-prompt-names-a-removal.md)).
A tool adds its own flags and behaviour to any command the libraries give it,
including the lifecycle verbs
([E47](../../../specs/epics/E41-E50/E47-extensible-commands/index.md)). pykit
stops publishing `rn-forge-devops`, whose work kiln's release tool already does
in CI ([E48](../../../specs/epics/E41-E50/E48-retire-rn-forge-devops/index.md)),
and `rnf_home` resolves against an environment the caller passes
([E49](../../../specs/epics/E41-E50/E49-home-resolver-takes-the-environment/index.md)).
A product keeps its data under its own directory in the home, the home refuses
product names it uses itself, and `uninstall` keeps a product's data
([E50](../../../specs/epics/E41-E50/E50-products-keep-to-their-directory/index.md)).
`ExcelUtils.add_list_validation` limits a range of cells to a list of values,
which Excel shows as a dropdown
([E51](../../../specs/epics/E51-E60/E51-spreadsheet-dropdowns/index.md)).

[Back to releases](../../index.md) ·
[Release runbook](../../../runbooks/releasing.md) ·
[Security evidence](security.md)

## Entry criteria

- Release 17 is shipped.

## Scope

<!-- BEGIN derived scope -->

| Feature | Epic | State |
| -- | -- | -- |
| [F18.9 — The approval prompt names a removal and diffs dropped keys](../../../specs/epics/E11-E20/E18-kiln-extraction/F18.9-approval-prompt-names-a-removal.md) | E18 | Closed |
| [F46.1 — Dependency updates](../../../specs/epics/E41-E50/E46-release-18-maintenance/F46.1-dependency-updates.md) | E46 | Closed |
| [F47.1 — Command extensions in `rn-forge-cli`](../../../specs/epics/E41-E50/E47-extensible-commands/F47.1-command-extensions.md) | E47 | Closed |
| [F47.2 — Lifecycle verbs a tool can extend](../../../specs/epics/E41-E50/E47-extensible-commands/F47.2-extensible-lifecycle-verbs.md) | E47 | Closed |
| [F48.1 — Retire `rn-forge-devops`](../../../specs/epics/E41-E50/E48-retire-rn-forge-devops/F48.1-retire-rn-forge-devops.md) | E48 | Closed |
| [F49.1 — One home resolver that takes the environment](../../../specs/epics/E41-E50/E49-home-resolver-takes-the-environment/F49.1-home-resolver-takes-the-environment.md) | E49 | Closed |
| [F50.1 — A product's data lives under the product](../../../specs/epics/E41-E50/E50-products-keep-to-their-directory/F50.1-product-data-under-the-product.md) | E50 | Closed |
| [F51.1 — `ExcelUtils.add_list_validation` limits cells to a list of values](../../../specs/epics/E51-E60/E51-spreadsheet-dropdowns/F51.1-list-validation.md) | E51 | Closed |

<!-- END derived scope -->

## Decisions

None yet.

## Breaking changes

- `rn-forge-devops` is retired: pykit no longer releases it, its published
  versions stay on PyPI, and `task ci:internal-ranges` and
  `task ci:release:umbrella`, which run kiln's release tool, replace its
  `requirements` and `umbrella` commands.

## Progress

Every feature in scope is closed and merged on `feature/release-18`, and the
release is cut to `main` on 2026-12-11 and shipped on 2026-12-12. F46.1 closed
on 2026-12-09, and F18.9 joined the scope and closed the same day. E47 (F47.1,
F47.2), E48 (F48.1), E49 (F49.1) and E50 (F50.1) joined the scope on 2026-12-10
and closed the same day. E51 (F51.1) joined the scope on 2026-12-11, after the
cut, and closed the same day. Versions in the tree: `rn-forge-commons` 0.10.9,
`rn-forge-django` 0.7.6, `rn-forge-fastapi` 0.5.8 and `rn-forge-web` 0.5.2 for
the Dependabot update, `rn-forge-cli` 0.2.7 for E47, `rn-forge-data` 0.1.9 for
E51, and `rn-forge-tooling` 0.5.3 for F18.9, E47, E49 and E50.

kiln is pinned to `81bf73c1` (`feature/v1`). Its standard skips the Sonar scan
when `plan` selects no package, so a change that touches only `docs/` no longer
runs it, and its release runbook (`docs/runbooks/releasing.md`) now says how a
release branch absorbs Dependabot updates. `kiln upgrade` now reconciles the way
`kiln apply` does, and specs keep epics in range folders.

Dependabot pull requests:

- [#62](https://github.com/rn-forge/pykit/pull/62) (python group), deferred from
  Release 17, was taken on the release branch
  ([F46.1](../../../specs/epics/E41-E50/E46-release-18-maintenance/F46.1-dependency-updates.md))
  and is closed.
- [#65](https://github.com/rn-forge/pykit/pull/65) (python group) opened after
  the cut merged, and Dependabot closed it when it opened
  [#67](https://github.com/rn-forge/pykit/pull/67) in its place.
- [#67](https://github.com/rn-forge/pykit/pull/67) (python group, nine updates
  including `opentelemetry-sdk` 1.46.1, `fastapi` 0.165.1 and `authlib`
  1.9.11) opened after the cut merged. It is deferred to the next release: it
  raises floors in auth, commons, data, fastapi and web, which needs new
  versions of those packages.

The cut's `main` run
([48910486270](https://github.com/rn-forge/pykit/actions/runs/48910486270))
failed `validate` before `release`, so nothing was published: `pip-audit` found
seven CVEs in django 6.1.3. The fix went forward in
[#66](https://github.com/rn-forge/pykit/pull/66): `rn-forge-django` 0.7.6, still
unreleased, requires `django>=6.1.4`, and the lock moves to 6.1.4. The first
attempt of #66's `main` run failed when pytest crashed (exit 139) in the
`rn-forge-sqlalchemy` integration job before reporting a result. The same job
passed on the pull request and locally, and the rerun of the failed jobs passed.

## Commits

Commits whose subject names a scope ID, newest first:

```bash
git log --format='%h %ad %s' --date=short -E --grep='[EFS](18\.9|4[6-9]|5[01])'
```

```text
ac2647b2 2026-12-11 S51.1.1, F51.1, E51 close
a63382f2 2026-12-11 E51, F51.1 into Release 18, S51.1.1 brief
ffb78bb8 2026-12-10 F50.1, E50 close
3a5bd16a 2026-12-10 S50.1.3
d888ee5f 2026-12-10 S50.1.2
74bcf4fd 2026-12-10 S50.1.1
d9e1e592 2026-12-10 E50, ADR-0019, S50.1.1–S50.1.3 briefs
83a82d40 2026-12-10 S48.1.3, F48.1, E48 close
f599dd4c 2026-12-10 S48.1.3 brief
eaf33650 2026-12-10 S48.1.2
e04e99c7 2026-12-10 S49.1.1, F49.1, E49 close
20014d7b 2026-12-10 S48.1.2, S49.1.1 briefs
bfe67b80 2026-12-10 E48, E49 specs, Release 18 scope
a99d7930 2026-12-10 S47.2.3, F47.2, E47 close
ec0e88ad 2026-12-10 S47.2.3 brief
26384914 2026-12-10 S47.2.2
a717e37b 2026-12-10 S47.1.3, F47.1 close
0ce9d038 2026-12-10 S47.2.2 brief
864e3a56 2026-12-10 S47.2.1
fb3574c7 2026-12-10 S47.1.3 brief
4581b0b8 2026-12-10 S47.1.2
6eb825dc 2026-12-10 S47.2.1 brief
eda47fdc 2026-12-10 S47.2.4
819837c3 2026-12-10 S47.1.2 brief
559d84a7 2026-12-10 S47.1.1
8f6887ac 2026-12-10 E47 into Release 18, S47.1.1 and S47.2.4 briefs
27d34c72 2026-12-09 E47 spec: generated declarations carry the keys
ff5c8c5b 2026-12-09 E47 spec
a36b9c32 2026-12-09 S18.9.1, F18.9, E18 close
cf3e8385 2026-12-09 F18.9 spec, S18.9.1 brief
37974f8c 2026-12-09 S46.1.1, F46.1, E46 close
c2a7bb86 2026-12-09 S46.1.1 brief
bd8f7953 2026-12-09 Release 18 scope: E46, F46.1
```

## Exit criteria

- Every feature on this page's Scope is `Closed`.
- No Dependabot pull request is open against `main`, or each open one is listed
  on this page as deferred, with its reason.
- `task docs:generate` leaves the working tree unchanged.
- The main CI, including the Sonar gate, passes on the release's version bumps.

## Shipped

Shipped 2026-12-12. Every feature in scope is closed. The cut pull request
[#64](https://github.com/rn-forge/pykit/pull/64) merged into `main` as
`ed5164b8`, and the django fix [#66](https://github.com/rn-forge/pykit/pull/66)
merged as `1131da0a`.
[Run 48917877723](https://github.com/rn-forge/pykit/actions/runs/48917877723) at
`1131da0a` passed every job on attempt 2, including `release`, `verify-release`,
`umbrella`, `sonar` and `docs`. The [security evidence](security.md) records
each baseline control's result.

PyPI serves these versions, each with a tag at `1131da0a` and a published GitHub
release carrying its wheel, sdist and SBOM:

| Deliverable | Version | Tag | Commit | Verification |
| -- | -- | -- | -- | -- |
| `rn-forge-commons` | `0.10.9` | `rn-forge-commons-v0.10.9` | `1131da0a` | Installs from PyPI and imports `rn_forge.commons` on Python 3.14 |
| `rn-forge-cli` | `0.2.7` | `rn-forge-cli-v0.2.7` | `1131da0a` | Installs from PyPI and imports `rn_forge.cli` on Python 3.14 |
| `rn-forge-data` | `0.1.9` | `rn-forge-data-v0.1.9` | `1131da0a` | Installs from PyPI and imports `rn_forge.data` on Python 3.14 |
| `rn-forge-web` | `0.5.2` | `rn-forge-web-v0.5.2` | `1131da0a` | Installs from PyPI and imports `rn_forge.web` on Python 3.14 |
| `rn-forge-tooling` | `0.5.3` | `rn-forge-tooling-v0.5.3` | `1131da0a` | Installs from PyPI and imports `rn_forge.tooling` on Python 3.14 |
| `rn-forge-django` | `0.7.6` | `rn-forge-django-v0.7.6` | `1131da0a` | Installs from PyPI and imports `rn_forge.django` on Python 3.14 |
| `rn-forge-fastapi` | `0.5.8` | `rn-forge-fastapi-v0.5.8` | `1131da0a` | Installs from PyPI and imports `rn_forge.fastapi` on Python 3.14 |

`rn-forge-auth` and `rn-forge-sqlalchemy` did not change and keep their earlier
versions; `rn-forge-devops` is retired. The `verify-release` job confirmed the
remote tags and clean installs, and `docs` deployed each released package's site
from `1131da0a`. Dependabot pull request
[#67](https://github.com/rn-forge/pykit/pull/67) is deferred as described under
Progress. commons 0.10.9 does not change `replaces.toml`, so `task kiln:apply`
has nothing to refresh. The `release-18` umbrella tag is created by the first
`main` run after this page says `shipped`.
