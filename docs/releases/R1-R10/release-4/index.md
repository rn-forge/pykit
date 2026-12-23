# Release 4 — kiln readiness

|  |  |
| -- | -- |
| **Status** | shipped |
| **Start Date** | 2026-10-13 |
| **Finish Date** | 2026-10-16 |

Make pykit ready for kiln to render
([E16](../../../specs/epics/E11-E20/E16-kiln-adoption/index.md)). The workspace
CI planner moves into a new `rn-forge-devops` package that kiln's generated CI
can reach (F16.1), and pykit passes the shared standard on current lint and type
tools, mdformat and Keep a Changelog (F16.2).

The package boundaries kiln renders are settled too
([E15](../../../specs/epics/E11-E20/E15-package-boundaries/index.md)): the rule
for when a part of commons becomes a package (F15.1), and the `rn-forge-data`
package for the Excel and pandas helpers (F15.3). The cutover onto kiln (F16.3)
and authentication ([E13](../../../specs/epics/E11-E20/E13-auth/index.md)) are
in [Release 7](../release-7/index.md).

[Back to releases](../../index.md) ·
[Release runbook](../../../runbooks/releasing.md)

## Entry criteria

- Release 3 is shipped.

## Scope

<!-- BEGIN derived scope -->

| Feature | Epic | State |
| -- | -- | -- |
| [F15.1 — Package boundary rule](../../../specs/epics/E11-E20/E15-package-boundaries/F15.1-package-boundary-rule.md) | E15 | Closed |
| [F15.3 — rn-forge-data package](../../../specs/epics/E11-E20/E15-package-boundaries/F15.3-data-package.md) | E15 | Closed |
| [F16.1 — The workspace planner ships in rn-forge-devops](../../../specs/epics/E11-E20/E16-kiln-adoption/F16.1-devops-package.md) | E16 | Closed |
| [F16.2 — pykit passes the shared standard](../../../specs/epics/E11-E20/E16-kiln-adoption/F16.2-conform-to-the-standard.md) | E16 | Closed |

<!-- END derived scope -->

## Order

1. **F16.2 first.** It rewrites lint sites, `__all__` lists, every README and
   changelog and all Markdown, which are the files the moves touch. It has no
   predecessor.
1. **F16.1 in parallel.** It adds a package and touches `main.yml` and the
   runbooks. kiln's F6.4 waits on the `rn-forge-devops-v0.1.0` tag.
1. **F15.1** in parallel. It is a decision with no code, plus its import
   contracts.
1. **F15.3** after F15.1 and F16.2.

## Decisions

- [ADR-0011](../../../adr/ADR-0011.md), when a part of commons becomes its own
  package (accepted 2026-10-15, S15.1.1).
- [ADR-0012](../../../adr/ADR-0012.md), CI and release logic ships as the
  `rn-forge-devops` package, never as workflow logic or copied scripts
  (accepted 2026-10-15, S16.1.1).

## Breaking changes

- `rn-forge-commons` 0.6.0 loses its `excel` and `pandas` extras and the code
  behind them, which moved to the new `rn-forge-data` 0.1.0.
- `rn-forge-django` 0.5.0 repoints its `transfer` and `fixtures` extras to
  `rn-forge-data`; `transfer` no longer pulls `django-import-export[xlsx]`.
- `rn-forge-fastapi` 0.3.0 repoints its `transfer` extra to `rn-forge-data`.

Every internal pin to `rn-forge-commons` stays at `rn-forge-commons-v0.5.0`, so
`rn-forge-web`, `rn-forge-cli` and `rn-forge-tooling` are not re-released.
`rn-forge-data` needs nothing from commons that 0.5.0 lacks. Not breaking: the
new package `rn-forge-devops` 0.1.0 (F16.1) depends on no other rn-forge
package.

## Progress

Shipped 2026-10-16. Every feature in scope is closed: F16.2, F15.1 and F15.3
(2026-10-15), then F16.1 (2026-10-16) once `rn-forge-devops-v0.1.0` was
published. ADR-0011 and ADR-0012 are accepted. The
[push to `main`](https://github.com/rn-forge/pykit/actions/runs/38918392799) at
merge commit `4dadf2b` passed every verify, postgres, smoke and suite job plus
`import-boundaries`, `external-install`, `docs` and the Sonar gate, and
published the five versions below. F16.3 moved to Release 5.

## Commits

Commits whose subject names a scope ID, newest first:

```bash
git log --format='%h %ad %s' --date=short -E --grep='F15\.[13]|S15\.[13]\.|F16\.[12]|S16\.[12]\.'
```

## Exit criteria

- Every feature on this page's Scope is `Closed`: F15.1, F15.3, F16.1 and F16.2.
- `rn-forge-devops-v0.1.0` and the other tags in Shipped exist with published
  GitHub Releases, and the external install job passed for each.
- ADR-0011 and ADR-0012 are accepted.
- `docs/_update_board.sh --check` passes.
- The main CI, including the Sonar gate, passes on the release's version bumps.

## Shipped

The five packages below were tagged and published by
[run 38918392799](https://github.com/rn-forge/pykit/actions/runs/38918392799);
the other four were already published and skipped. Each package's docs site
serves the new version as `latest`. `uvx` runs `rn-forge-devops` from its tag
outside the workspace (S16.1.3).

| Deliverable | Version | Tag | Commit | Verification |
| -- | -- | -- | -- | -- |
| `rn-forge-commons` | `0.6.0` | `rn-forge-commons-v0.6.0` | `4dadf2b` | published; `external-install` and `docs` passed |
| `rn-forge-data` | `0.1.0` | `rn-forge-data-v0.1.0` | `4dadf2b` | published; `external-install` and `docs` passed |
| `rn-forge-devops` | `0.1.0` | `rn-forge-devops-v0.1.0` | `4dadf2b` | published; `external-install` and `docs` passed; `uvx` plan from the tag |
| `rn-forge-django` | `0.5.0` | `rn-forge-django-v0.5.0` | `4dadf2b` | published; `external-install` and `docs` passed |
| `rn-forge-fastapi` | `0.3.0` | `rn-forge-fastapi-v0.3.0` | `4dadf2b` | published; `external-install` and `docs` passed |
