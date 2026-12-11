# E39 — Consumer gaps from the macsetup review

|  |  |
| -- | -- |
| **State** | Closed |
| **Start Date** | 2026-12-04 |
| **Closed Date** | 2026-12-04 |

<!-- BEGIN derived features -->

| Feature | State | Iteration | Stories |
| -- | -- | -- | -- |
| [F39.1 — Markup escape on the console](F39.1-markup-escape-on-the-console.md) | Closed | release-15 | 1 Closed |
| [F39.2 — Process runner seam in commons](F39.2-process-runner-seam.md) | Closed | release-15 | 2 Closed |
| [F39.3 — Consumer guidance](F39.3-consumer-guidance.md) | Closed | release-15 | 1 Closed |

<!-- END derived features -->

`rn-forge-commons` closes the gaps that make a consumer import `rich` or
`subprocess` itself: a public markup escape on the console
([F39.1](F39.1-markup-escape-on-the-console.md)), and a process runner seam with
a test double ([F39.2](F39.2-process-runner-seam.md)). A guide tells consumers
which to use ([F39.3](F39.3-consumer-guidance.md)).

## Context

macsetup's E4 review found it hand-rolls both because commons lacks them. It
imports `rich.markup.escape` in three command modules to print subprocess
output, paths and config text through the markup console, and it defines its own
`Runner` protocol, `SubprocessRunner` and `FakeRunner`.

kiln records an idea, `forbid-commons-wrapped-libraries`
(`docs/specs/ideas/forbid-commons-wrapped-libraries.md` in the kiln repo): a
consumer's import contract would forbid libraries that commons wraps. Its
rollout needs commons to close these gaps first, or kiln would forbid `rich` and
`subprocess` before a consumer can do without them.

## Open questions

- **Should `Process.execute` be reimplemented on the runner, or deprecated?**
  Recommendation: reimplement it. See
  [F39.2](F39.2-process-runner-seam.md#open-questions).

[Back to the work index](../../../index.md)
