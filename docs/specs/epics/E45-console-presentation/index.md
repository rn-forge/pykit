# E45 — Console presentation

|  |  |
| -- | -- |
| **State** | Closed |
| **Start Date** | 2026-12-08 |
| **Closed Date** | 2026-12-08 |

<!-- BEGIN derived features -->

| Feature | State | Iteration | Stories |
| -- | -- | -- | -- |
| [F45.1 — Console styles, symbols and colour control](F45.1-console-styles-and-colour.md) | Closed | release-17 | 3 Closed |

<!-- END derived features -->

`AppConsole` output reads well at a terminal and stays quiet when asked: colour
follows `NO_COLOR` and a `--no-color` option, messages share named styles an
application can restyle in one place, status lines carry a symbol, and two
common shapes, a callout panel and a key/value list, take one call
([F45.1](F45.1-console-styles-and-colour.md)).
