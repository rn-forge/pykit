# E43 — Interactive choice

|  |  |
| -- | -- |
| **State** | Closed |
| **Start Date** | 2026-12-08 |
| **Closed Date** | 2026-12-08 |

<!-- BEGIN derived features -->

| Feature | State | Iteration | Stories |
| -- | -- | -- | -- |
| [F43.1 — `console.select` picks from a list with the arrow keys](F43.1-console-select.md) | Closed | release-17 | 1 Closed |

<!-- END derived features -->

`rn-forge-commons` gains a console menu: a person at a terminal picks one value
from a list with the arrow keys. kiln's `kiln new` asks for its archetype, docs
profile, backend and frontend with a typed number, and the owner found that
plain next to Angular CLI and JHipster. The menu lives on `AppConsole` beside
`prompt` and `confirm` ([F43.1](F43.1-console-select.md)).
