# Release 15 — Commons seams for consumers

|  |  |
| -- | -- |
| **Status** | in progress |
| **Start Date** | 2026-12-04 |

`rn-forge-commons` closes the gaps that make a consumer import `rich` or
`subprocess` itself, found in the macsetup review
([E39](../../specs/epics/E39-consumer-gaps-from-macsetup-review/index.md)): a
public markup escape on the console, a process runner seam with a test double,
and a guide to both.

[Back to releases](../index.md) ·
[Release runbook](../../runbooks/releasing-packages.md)

## Entry criteria

- Release 14 is shipped.

## Scope

<!-- BEGIN derived scope -->

| Feature | Epic | State |
| -- | -- | -- |
| [F39.1 — Markup escape on the console](../../specs/epics/E39-consumer-gaps-from-macsetup-review/F39.1-markup-escape-on-the-console.md) | E39 | Closed |
| [F39.2 — Process runner seam in commons](../../specs/epics/E39-consumer-gaps-from-macsetup-review/F39.2-process-runner-seam.md) | E39 | Closed |
| [F39.3 — Consumer guidance](../../specs/epics/E39-consumer-gaps-from-macsetup-review/F39.3-consumer-guidance.md) | E39 | Closed |

<!-- END derived scope -->

## Decisions

None so far.

## Breaking changes

None.

## Progress

E39 is specced and its design settled. F39.1 and F39.2 build first, in parallel;
F39.3's guide follows them.

## Commits

Commits whose subject names a scope ID, newest first:

```bash
git log --format='%h %ad %s' --date=short -E --grep='[FS]39\.'
```

## Exit criteria

- Every feature on this page's Scope is `Closed`.
- `task docs:generate` leaves the working tree unchanged.
- The main CI, including the Sonar gate, passes on the release's version bumps.
- Each changed package is tagged on the remote and installs from PyPI.
- No Dependabot pull request is open against `main`, or each open one is listed
  on this page as deferred with its reason.
