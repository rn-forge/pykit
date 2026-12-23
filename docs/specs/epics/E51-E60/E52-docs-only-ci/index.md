# E52 — Docs-only changes in CI

|  |  |
| -- | -- |
| **State** | Closed |
| **Start Date** | 2026-12-12 |
| **Closed Date** | 2026-12-12 |

<!-- BEGIN derived features -->

| Feature | State | Iteration | Stories |
| -- | -- | -- | -- |
| [F52.1 — Kiln pin and the `docs` suite](F52.1-kiln-pin-and-docs-suite.md) | Closed | release-19 | 2 Closed |

<!-- END derived features -->

kiln's F25.2 stops a pull request that changes only documentation from running
package tests, smoke or the scan. pykit takes that kiln and gives the tests that
read its documentation a workspace suite of their own, so a change to a page
they check still runs them ([F52.1](F52.1-kiln-pin-and-docs-suite.md)).
