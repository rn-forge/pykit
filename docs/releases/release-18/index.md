# Release 18 — Dependency updates, approval wording and extensible commands

|  |  |
| -- | -- |
| **Status** | in progress |

The Dependabot update deferred from Release 17 is taken
([E46](../../specs/epics/E46-release-18-maintenance/index.md)).
`approve_blocking` names a deletion or removal in its prompt, and its diff shows
the keys a keys artifact drops
([F18.9](../../specs/epics/E18-kiln-extraction/F18.9-approval-prompt-names-a-removal.md)).
A tool adds its own flags and behaviour to any command the libraries give it,
including the lifecycle verbs
([E47](../../specs/epics/E47-extensible-commands/index.md)). pykit stops
publishing `rn-forge-devops`, whose work kiln's release tool already does in CI
([E48](../../specs/epics/E48-retire-rn-forge-devops/index.md)), and `rnf_home`
resolves against an environment the caller passes
([E49](../../specs/epics/E49-home-resolver-takes-the-environment/index.md)). A
product keeps its data under its own directory in the home, the home refuses
product names it uses itself, and `uninstall` keeps a product's data
([E50](../../specs/epics/E50-products-keep-to-their-directory/index.md)).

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
| [F47.1 — Command extensions in `rn-forge-cli`](../../specs/epics/E47-extensible-commands/F47.1-command-extensions.md) | E47 | Closed |
| [F47.2 — Lifecycle verbs a tool can extend](../../specs/epics/E47-extensible-commands/F47.2-extensible-lifecycle-verbs.md) | E47 | Closed |
| [F48.1 — Retire `rn-forge-devops`](../../specs/epics/E48-retire-rn-forge-devops/F48.1-retire-rn-forge-devops.md) | E48 | Closed |
| [F49.1 — One home resolver that takes the environment](../../specs/epics/E49-home-resolver-takes-the-environment/F49.1-home-resolver-takes-the-environment.md) | E49 | Closed |
| [F50.1 — A product's data lives under the product](../../specs/epics/E50-products-keep-to-their-directory/F50.1-product-data-under-the-product.md) | E50 | Active |

<!-- END derived scope -->

## Decisions

None yet.

## Breaking changes

- `rn-forge-devops` is retired: pykit no longer releases it, its published
  versions stay on PyPI, and `task ci:internal-ranges` and
  `task ci:release:umbrella`, which run kiln's release tool, replace its
  `requirements` and `umbrella` commands.

## Progress

F46.1 is closed (2026-12-09) and merged on `feature/release-18`. F18.9 joined
the scope on 2026-12-09, is closed the same day and ships `rn-forge-tooling`
0.5.3. E47 (F47.1, F47.2) joined the scope on 2026-12-10 and closed the same
day; it ships `rn-forge-cli` 0.2.7 and adds to the unreleased `rn-forge-tooling`
0.5.3. E48 (F48.1) and E49 (F49.1) joined the scope on 2026-12-10 and closed the
same day; E49 adds to the unreleased `rn-forge-tooling` 0.5.3.

## Exit criteria

- Every feature on this page's Scope is `Closed`.
- No Dependabot pull request is open against `main`, or each open one is listed
  on this page as deferred, with its reason.
- `task docs:generate` leaves the working tree unchanged.
- The main CI, including the Sonar gate, passes on the release's version bumps.

## Shipped

| Deliverable | Version | Tag | Commit | Verification |
| -- | -- | -- | -- | -- |
