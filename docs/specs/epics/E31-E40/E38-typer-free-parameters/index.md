# E38 — Typer-free command parameters

|  |  |
| -- | -- |
| **State** | Closed |
| **Start Date** | 2026-12-03 |
| **Closed Date** | 2026-12-03 |

<!-- BEGIN derived features -->

| Feature | State | Iteration | Stories |
| -- | -- | -- | -- |
| [F38.1 — `Option` and `Argument` markers in `rn-forge-cli`](F38.1-option-and-argument-markers.md) | Closed | release-14 | 1 Closed |
| [F38.2 — Command groups in `rn-forge-cli`](F38.2-command-groups.md) | Closed | release-14 | 1 Closed |

<!-- END derived features -->

A command built on `rn-forge-cli` can give a parameter its own flags, help or
positional form without importing `typer`
([F38.1](F38.1-option-and-argument-markers.md)). Consumers whose import
contracts forbid a CLI toolkit can then offer the short flags and positional
arguments a hand-written Typer app would.

The same consumers build a subcommand group with `CliGroup`, also without
importing `typer` ([F38.2](F38.2-command-groups.md)).

[Back to the work index](../../../index.md)
