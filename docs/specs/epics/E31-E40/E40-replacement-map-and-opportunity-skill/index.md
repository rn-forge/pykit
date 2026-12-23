# E40 — Replacement map and opportunity skill

|  |  |
| -- | -- |
| **State** | Closed |
| **Start Date** | 2026-12-05 |
| **Closed Date** | 2026-12-07 |

<!-- BEGIN derived features -->

| Feature | State | Iteration | Stories |
| -- | -- | -- | -- |
| [F40.1 — Replacement map](F40.1-replacement-map.md) | Closed | release-15 | 4 Closed |
| [F40.2 — Type re-exports](F40.2-type-re-exports.md) | Closed | release-15 | 1 Closed |
| [F40.3 — Opportunity skill](F40.3-opportunity-skill.md) | Closed | release-15 | 1 Closed |
| [F40.4 — The document parsers are banned as whole modules](F40.4-document-parser-module-bans.md) | Closed | release-16 | 1 Closed |

<!-- END derived features -->

`rn-forge-commons`, `rn-forge-cli` and `rn-forge-tooling` each ship a
replacement map, `replaces.toml`, that names every raw import a released pykit
replaces ([F40.1](F40.1-replacement-map.md)). Where a replacement returns a
native object of a mapped library, the module holding it re-exports that type,
so a consumer never has to import the library to annotate or configure it
([F40.2](F40.2-type-re-exports.md)). A skill finds what else pykit could own
([F40.3](F40.3-opportunity-skill.md)). The five document-parser libraries are
banned as whole modules ([F40.4](F40.4-document-parser-module-bans.md)).

## Context

pykit owns a capability once it has written the boilerplate for it with sound
defaults; a consumer then calls pykit, not the raw standard-library module or
library. Four rules follow.

- **Covered means shipped.** A name is in the map only once a released pykit has
  its replacement.
- **Native objects out.** A wrapper returns the native object (a `Path`, a
  tomlkit document, a completed-process result, a Rich renderable), so a
  consumer configures that object instead of importing the raw module.
- **Types re-exported.** pykit re-exports the types its wrappers return or need.
- **`pydantic`, `pathlib` and `io` stay directly usable**, as base classes and
  argument types.

kiln reads each map from the pykit packages installed in its own environment, to
generate its consumers' lint bans.
[E39](../E39-consumer-gaps-from-macsetup-review/index.md) is the precedent: it
closed the gaps (a console escape, a process runner) that made a consumer import
`rich` or `subprocess`, so a ban would not come before its replacement.

## Release

E40 ships in [Release 15](../../../../releases/R11-R20/release-15/index.md)
(owner, 2026-12-05), with E39: commons, cli and tooling go to pypi.org together,
because kiln pins the map and the type re-exports from PyPI. F40.3 is not part
of any package release: the skill is a file in this repository.

[Back to the work index](../../../index.md)
