# E49 — One home resolver that takes the environment

|  |  |
| -- | -- |
| **State** | Closed |
| **Start Date** | 2026-12-10 |
| **Closed Date** | 2026-12-10 |

<!-- BEGIN derived features -->

| Feature | State | Iteration | Stories |
| -- | -- | -- | -- |
| [F49.1 — One home resolver that takes the environment](F49.1-home-resolver-takes-the-environment.md) | Closed | release-18 | 1 Closed |

<!-- END derived features -->

The library resolves the rn-forge home once, from any environment mapping a
caller holds, so no consumer re-implements the rule
([F49.1](F49.1-home-resolver-takes-the-environment.md)). It builds on the home
contract of [E28](../../E21-E30/E28-rn-forge-home/index.md).

[Back to the work index](../../../index.md)
