# E51 — Dropdowns in generated workbooks

|  |  |
| -- | -- |
| **State** | Closed |
| **Start Date** | 2026-12-11 |
| **Closed Date** | 2026-12-11 |

<!-- BEGIN derived features -->

| Feature | State | Iteration | Stories |
| -- | -- | -- | -- |
| [F51.1 — `ExcelUtils.add_list_validation` limits cells to a list of values](F51.1-list-validation.md) | Closed | release-18 | 1 Closed |

<!-- END derived features -->

`rn-forge-data` gains a helper that restricts a range of cells to a fixed list
of values, which Excel shows as a dropdown. A consumer that generates blank
workbooks for people to fill in can then offer the allowed values and reject
anything else, without importing `openpyxl` itself
([F51.1](F51.1-list-validation.md)).
