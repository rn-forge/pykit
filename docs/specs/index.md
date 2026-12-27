# Pykit work

What pykit is made of and what is left to do. The board says what is next; the
epic says how; its ADRs say why. `Closed` means implemented; the Releases and
Backlog sections below are derived from the epic, feature and release pages by
`task docs:generate`; never edit inside their fence.

<!-- BEGIN derived board -->

## Releases

| Release | Status | Features |
| -- | -- | -- |
| [Release 20 — Boundary logging and dependency updates](../releases/R11-R20/release-20/index.md) | in progress | 1 Active · 4 New · 1 Closed |
| [Release 19 — Docs-only CI and dependency updates](../releases/R11-R20/release-19/index.md) | shipped (2026-12-23) | 2 Closed |
| [Release 18 — Dependency updates, approval wording and extensible commands](../releases/R11-R20/release-18/index.md) | shipped (2026-12-12) | 8 Closed |
| [Release 17 — Approving changes, menus and Typer-free command context](../releases/R11-R20/release-17/index.md) | shipped (2026-12-09) | 5 Closed |
| [Release 16 — kiln pin, dependency updates and Sonar debt](../releases/R11-R20/release-16/index.md) | shipped (2026-12-07) | 3 Closed |
| [Release 15 — Commons seams for consumers](../releases/R11-R20/release-15/index.md) | shipped (2026-12-06) | 8 Closed |
| [Release 14 — Tool lifecycle under self](../releases/R11-R20/release-14/index.md) | shipped (2026-12-03) | 4 Closed |
| [Release 13 — Explicit client errors](../releases/R11-R20/release-13/index.md) | shipped (2026-12-03) | 3 Closed |
| [Release 12 — Dependency updates in the release cut](../releases/R11-R20/release-12/index.md) | shipped (2026-11-24) | 6 Closed |
| [Release 11 — Dependency updates, Sonar debt and key-path artifacts](../releases/R11-R20/release-11/index.md) | shipped (2026-11-21) | 4 Closed |
| [Release 10 — Typed application state and faster XLSX transfer](../releases/R1-R10/release-10/index.md) | shipped (2026-11-19) | 2 Closed |
| [Release 9 — pykit simplification](../releases/R1-R10/release-9/index.md) | shipped (2026-11-18) | 19 Closed |
| [Release 8 — kiln adoption and local-first extraction](../releases/R1-R10/release-8/index.md) | shipped (2026-11-14) | 12 Closed |
| [Release 7 — authentication and PyPI distribution](../releases/R1-R10/release-7/index.md) | shipped (2026-10-30) | 16 Closed |
| [Release 6 — kit upgrades for kiln](../releases/R1-R10/release-6/index.md) | shipped (2026-10-25) | 7 Closed |
| [Release 5 — rn-forge-devops meets kiln's CI contract](../releases/R1-R10/release-5/index.md) | shipped (2026-10-18) | 2 Closed |
| [Release 4 — kiln readiness](../releases/R1-R10/release-4/index.md) | shipped (2026-10-16) | 4 Closed |
| [Release 3 — HTTP contract extensions](../releases/R1-R10/release-3/index.md) | shipped (2026-10-12) | 8 Closed |
| [Release 2 — workspace automation](../releases/R1-R10/release-2/index.md) | shipped (2026-10-03) | 4 Closed |
| [Release 1 — the first coordinated tags](../releases/R1-R10/release-1/index.md) | shipped (2026-09-28) | 9 Closed |

## Backlog

Features with no Iteration, by State and epic.

### Deferred

| Epic | Features | Entry criteria |
| -- | -- | -- |
| [E7 — Azure adapters](epics/E1-E10/E7-azure-adapters/index.md) | F7.1, F7.2, F7.3, F7.4, F7.5, F7.6, F7.7, F7.8 | the owner schedules the package and settles its namespace |
| [E11 — Framework codegen](epics/E11-E20/E11-framework-codegen/index.md) | — | the owner schedules it with a concrete framework template to generate |
| [E15 — Package boundaries](epics/E11-E20/E15-package-boundaries/index.md) | [F15.4](epics/E11-E20/E15-package-boundaries/F15.4-domain-errors.md), [F15.5](epics/E11-E20/E15-package-boundaries/F15.5-neutral-messaging.md), [F15.6](epics/E11-E20/E15-package-boundaries/F15.6-neutral-fixtures.md), [F15.7](epics/E11-E20/E15-package-boundaries/F15.7-neutral-celery.md) | Per feature; see the epic. |

<!-- END derived board -->

E8 — Django scope and auth was retired on 2026-09-28. Its auth review is
[E13](epics/E11-E20/E13-auth/index.md); its package-boundary question is part of
[E15](epics/E11-E20/E15-package-boundaries/index.md).

Ideas not yet agreed as work are parked in the [ideas list](ideas/index.md).

## Conventions

`docs/specs/_structure.md`, which the site does not publish, holds the full
rules; this is the short form.

- **Taxonomy.** Epic `E<n>` → feature `F<n>.<m>` → story `S<n>.<m>.<k>` (an ADO
  User Story). IDs are permanent once a commit names them or work starts; a
  `New`, uncommitted item that moves takes its new parent's next ID. This maps
  1:1 to Azure DevOps's Agile process; see `specs/_structure.md`, Tracker
  mapping.
- **State.** `New`, `Active`, `Closed`, or `Removed` (retired in place, with a
  reason). A feature tagged `deferred` is not scheduled and carries entry
  criteria; stories carry their own state. A feature's `Iteration` field is
  the single source of truth for release assignment — the release page's Scope
  table is generated from it.
- **A decision is its own story**, so work can depend on the decision without
  depending on its implementation.
- **Open questions live on the feature or epic they block.** An answered
  question becomes an ADR or a rejected option.
- **Acceptance is checked inside pykit** ([ADR-0008](../adr/ADR-0008.md));
  another repository's work never gates a feature or release.
- **Ideas start in the [ideas list](ideas/index.md)**, without an ID. Promoting
  one creates a `New` epic or feature and deletes the entry.
- **Do not start or elaborate a `deferred`-tagged epic or an idea unless the
  owner asks.**

The [decision log](../adr/index.md) records the durable constraints.
