# E43 — Interactive choice

|  |  |
| -- | -- |
| **State** | New |

<!-- BEGIN derived features -->

| Feature | State | Iteration | Stories |
| -- | -- | -- | -- |
| [F43.1 — `console.select` picks from a list with the arrow keys](F43.1-console-select.md) | New | release-17 | 1 New |

<!-- END derived features -->

`rn-forge-commons` gains a console menu: a person at a terminal picks one value
from a list with the arrow keys. kiln's `kiln new` asks for its archetype, docs
profile, backend and frontend with a typed number, and the owner found that
plain next to Angular CLI and JHipster. The menu lives on `AppConsole` beside
`prompt` and `confirm` ([F43.1](F43.1-console-select.md)).
