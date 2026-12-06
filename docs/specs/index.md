# Pykit work

What pykit is made of and what is left to do. The board says what is next; the
epic says how; its ADRs say why. `Closed` means implemented; the Releases and
Backlog sections below are derived from the epic, feature and release pages by
`task docs:generate`; never edit inside their fence.

<!-- BEGIN derived board -->

## Releases

| Release | Status | Features |
| -- | -- | -- |
| [Release 15 — Commons seams for consumers](../releases/release-15/index.md) | in progress | 3 Closed |
| [Release 14 — Tool lifecycle under self](../releases/release-14/index.md) | shipped (2026-12-03) | 4 Closed |
| [Release 13 — Explicit client errors](../releases/release-13/index.md) | shipped (2026-12-03) | 3 Closed |
| [Release 12 — Dependency updates in the release cut](../releases/release-12/index.md) | shipped (2026-11-24) | 6 Closed |
| [Release 11 — Dependency updates, Sonar debt and key-path artifacts](../releases/release-11/index.md) | shipped (2026-11-21) | 4 Closed |
| [Release 10 — Typed application state and faster XLSX transfer](../releases/release-10/index.md) | shipped (2026-11-19) | 2 Closed |
| [Release 9 — pykit simplification](../releases/release-9/index.md) | shipped (2026-11-18) | 19 Closed |
| [Release 8 — kiln adoption and local-first extraction](../releases/release-8/index.md) | shipped (2026-11-14) | 12 Closed |
| [Release 7 — authentication and PyPI distribution](../releases/release-7/index.md) | shipped (2026-10-30) | 16 Closed |
| [Release 6 — kit upgrades for kiln](../releases/release-6/index.md) | shipped (2026-10-25) | 7 Closed |
| [Release 5 — rn-forge-devops meets kiln's CI contract](../releases/release-5/index.md) | shipped (2026-10-18) | 2 Closed |
| [Release 4 — kiln readiness](../releases/release-4/index.md) | shipped (2026-10-16) | 4 Closed |
| [Release 3 — HTTP contract extensions](../releases/release-3/index.md) | shipped (2026-10-12) | 8 Closed |
| [Release 2 — workspace automation](../releases/release-2/index.md) | shipped (2026-10-03) | 4 Closed |
| [Release 1 — the first coordinated tags](../releases/release-1/index.md) | shipped (2026-09-28) | 9 Closed |

## Backlog

Features with no Iteration, by State and epic.

### New

| Epic | Features |
| -- | -- |
| [E40 — Replacement map and opportunity skill](epics/E40-replacement-map-and-opportunity-skill/index.md) | [F40.1](epics/E40-replacement-map-and-opportunity-skill/F40.1-replacement-map.md), [F40.2](epics/E40-replacement-map-and-opportunity-skill/F40.2-type-re-exports.md), [F40.3](epics/E40-replacement-map-and-opportunity-skill/F40.3-opportunity-skill.md) |
| [E41 — Application error base](epics/E41-application-error-base/index.md) | [F41.1](epics/E41-application-error-base/F41.1-problem-error-base.md) |

### Deferred

| Epic | Features | Entry criteria |
| -- | -- | -- |
| [E7 — Azure adapters](epics/E7-azure-adapters/index.md) | F7.1, F7.2, F7.3, F7.4, F7.5, F7.6, F7.7, F7.8 | the owner schedules the package and settles its namespace |
| [E11 — Framework codegen](epics/E11-framework-codegen/index.md) | — | the owner schedules it with a concrete framework template to generate |
| [E15 — Package boundaries](epics/E15-package-boundaries/index.md) | [F15.4](epics/E15-package-boundaries/F15.4-domain-errors.md), [F15.5](epics/E15-package-boundaries/F15.5-neutral-messaging.md), [F15.6](epics/E15-package-boundaries/F15.6-neutral-fixtures.md), [F15.7](epics/E15-package-boundaries/F15.7-neutral-celery.md) | Per feature; see the epic. |
| [E17 — Local-first web-app extraction](epics/E17-local-first-web-app-extraction/index.md) | [F17.6](epics/E17-local-first-web-app-extraction/F17.6-durable-job-queue.md) | Per feature; see the epic. |

<!-- END derived board -->

E8 — Django scope and auth was retired on 2026-09-28. Its auth review is
[E13](epics/E13-auth/index.md); its package-boundary question is part of
[E15](epics/E15-package-boundaries/index.md).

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
