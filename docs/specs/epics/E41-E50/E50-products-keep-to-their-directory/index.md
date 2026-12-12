# E50 — Products keep to their own directory in the home

|  |  |
| -- | -- |
| **State** | Closed |
| **Start Date** | 2026-12-10 |
| **Closed Date** | 2026-12-10 |

<!-- BEGIN derived features -->

| Feature | State | Iteration | Stories |
| -- | -- | -- | -- |
| [F50.1 — A product's data lives under the product](F50.1-product-data-under-the-product.md) | Closed | release-18 | 3 Closed |

<!-- END derived features -->

Every product keeps all of its files under `$RNF_HOME/<product>/`. The home's
top level holds only what the contract names, the names the contract uses cannot
be product names, and `uninstall` keeps a product's data
([ADR-0019](../../../../adr/ADR-0019.md),
[F50.1](F50.1-product-data-under-the-product.md)). It builds on the home
contract of [E28](../../E21-E30/E28-rn-forge-home/index.md).

[Back to the work index](../../../index.md)
