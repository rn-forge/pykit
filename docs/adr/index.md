# Architecture decisions

Each record states one choice that constrains future work across pykit packages,
why it was made, and what it costs. Package guides describe the current APIs;
the [spec board](../specs/index.md) tracks work.

| Decision | Scope | Status |
| -- | -- | -- |
| [ADR-0001: Standards and proven libraries come first; pykit wraps, never reimplements](ADR-0001.md) | Design principles | accepted |
| [ADR-0002: Code is placed by what its API contains, and boundaries are one-way](ADR-0002.md) | Package placement and imports | accepted |
| [ADR-0003: Optional integrations stay behind explicit extras and outside the facade](ADR-0003.md) | Optional dependencies | accepted |
| [ADR-0004: Packages release independently under their own tags and version ranges](ADR-0004.md) | Package distribution | accepted |
| [ADR-0005: One framework-neutral HTTP contract, adapted natively by each framework](ADR-0005.md) | HTTP contract | accepted |
| [ADR-0006: pykit verifies tokens an authorization server issued and never issues its own; browsers hold a session, not a token](ADR-0006.md) | Authentication scope | accepted |
| [ADR-0007: pykit's docs follow the shared rn-forge docs standard](ADR-0007.md) | Documentation structure | accepted |
| [ADR-0008: pykit is accepted by its own specs and tests](ADR-0008.md) | Specs, acceptance and releases | accepted |
| [ADR-0009: Each package publishes its own versioned docs; the root site browses them all](ADR-0009.md) | Package documentation | accepted |
| [ADR-0010: Soft delete is a nullable `delete_time` column, in AIP-164's shape](ADR-0010.md) | Soft delete | accepted |
| [ADR-0011: A part of commons becomes its own package only when it passes three tests, and every package takes adapters the same way](ADR-0011.md) | Package boundaries | accepted |
| [ADR-0012: CI and release logic ships as the rn-forge-devops package, never as workflow logic or copied scripts](ADR-0012.md) | CI and release automation | deprecated |
| [ADR-0013: Every caller resolves to an internal account, and authorization is computed on the server per request](ADR-0013.md) | Identity resolution and authorization | accepted |
| [ADR-0014: Django and FastAPI expose the same auth HTTP surface and security defaults, over whichever library fits each framework](ADR-0014.md) | Auth framework parity | accepted |
| [ADR-0015: The security baseline is nine named controls, each either failing the build or only reporting, with evidence per release](ADR-0015.md) | Security baseline | accepted |
| [ADR-0016: AppLogger formats braces on its own records and never replaces the process record factory](ADR-0016.md) | Logging record factories | accepted |
| [ADR-0017: The rn-forge home is a written contract that every installer implements, and the home owns the shell hookup](ADR-0017.md) | Tool install home | accepted |
| [ADR-0018: Typed settings wrap pydantic-settings behind a commons extra](ADR-0018.md) | Typed settings | accepted |
| [ADR-0019: A product keeps everything under its own directory in the home, and uninstall keeps its data](ADR-0019.md) | Tool install home | accepted |
| [ADR-0020: pykit logs every boundary it owns by default, and a logger's level is its switch](ADR-0020.md) | Boundary logging | proposed |

<!-- BEGIN rn-forge kiln -->

## kiln's architecture baseline

kiln's canon decides part of this repository's product design, in
[kiln's architecture baseline](kiln/index.md). A decision here that departs from
one of those records names it, and says which part it supersedes.

<!-- END rn-forge kiln -->
