# E44 — Typer-free command context

|  |  |
| -- | -- |
| **State** | Closed |
| **Start Date** | 2026-12-08 |
| **Closed Date** | 2026-12-08 |

<!-- BEGIN derived features -->

| Feature | State | Iteration | Stories |
| -- | -- | -- | -- |
| [F44.1 — Command options and usage errors without `typer`](F44.1-cli-context-without-typer.md) | Closed | release-17 | 1 Closed |

<!-- END derived features -->

A command built on `rn-forge-cli` reads its merged standard options and raises a
usage error without importing `typer`
([F44.1](F44.1-cli-context-without-typer.md)). It continues
[E38](../../E31-E40/E38-typer-free-parameters/index.md), which did the same for
a command's parameters and groups.

[Back to the work index](../../../index.md)
