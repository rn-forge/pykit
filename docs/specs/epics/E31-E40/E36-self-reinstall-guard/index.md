# E36 — Self-reinstall guard

|  |  |
| -- | -- |
| **State** | Closed |
| **Start Date** | 2026-12-03 |
| **Closed Date** | 2026-12-03 |

<!-- BEGIN derived features -->

| Feature | State | Iteration | Stories |
| -- | -- | -- | -- |
| [F36.1 — Refuse reinstalling the running version](F36.1-refuse-reinstalling-the-running-version.md) | Closed | release-14 | 2 Closed |

<!-- END derived features -->

Reported by the owner on 2026-12-03: `agentkit install --ref main --force`
failed with `ModuleNotFoundError: No module named 'rich._emoji_codes'`. A tool
that force-reinstalls the version it is running from moves its own environment
away mid-run. `install` refuses that case and names the bootstrap route instead,
and `uninstall` no longer crashes after deleting the environment it runs from
([F36.1](F36.1-refuse-reinstalling-the-running-version.md)).

[Back to the work index](../../../index.md)
