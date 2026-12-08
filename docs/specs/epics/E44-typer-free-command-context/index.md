# E44 — Typer-free command context

|  |  |
| -- | -- |
| **State** | New |

<!-- BEGIN derived features -->

| Feature | State | Iteration | Stories |
| -- | -- | -- | -- |
| [F44.1 — Command options and usage errors without `typer`](F44.1-cli-context-without-typer.md) | New | release-17 | 1 New |

<!-- END derived features -->

A command built on `rn-forge-cli` reads its merged standard options and raises a
usage error without importing `typer`
([F44.1](F44.1-cli-context-without-typer.md)). It continues
[E38](../E38-typer-free-parameters/index.md), which did the same for a command's
parameters and groups.

[Back to the work index](../../index.md)
