# E45 — Console presentation

|  |  |
| -- | -- |
| **State** | New |

<!-- BEGIN derived features -->

| Feature | State | Iteration | Stories |
| -- | -- | -- | -- |
| [F45.1 — Console styles, symbols and colour control](F45.1-console-styles-and-colour.md) | New | release-17 | 3 New |

<!-- END derived features -->

`AppConsole` output reads well at a terminal and stays quiet when asked: colour
follows `NO_COLOR` and a `--no-color` option, messages share named styles an
application can restyle in one place, status lines carry a symbol, and two
common shapes, a callout panel and a key/value list, take one call
([F45.1](F45.1-console-styles-and-colour.md)).
