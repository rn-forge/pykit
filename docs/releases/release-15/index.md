# Release 15 — Commons seams for consumers

|  |  |
| -- | -- |
| **Status** | in progress |
| **Start Date** | 2026-12-04 |

`rn-forge-commons` closes the gaps that make a consumer import `rich` or
`subprocess` itself, found in the macsetup review
([E39](../../specs/epics/E39-consumer-gaps-from-macsetup-review/index.md)): a
public markup escape on the console, a process runner seam with a test double,
and a guide to both. Each of commons, cli and tooling ships `replaces.toml`, a
map of the raw imports it replaces, and commons re-exports the library types its
replacements return
([E40](../../specs/epics/E40-replacement-map-and-opportunity-skill/index.md)).
`rn-forge-web` gains `ProblemError`, a base for an application's problem
hierarchy, and camelCases problem extension keys
([E41](../../specs/epics/E41-application-error-base/index.md)). Long work in a
local-first application gets an async job runner in commons and an optional
durable queue in `rn-forge-sqlalchemy`
([F17.6](../../specs/epics/E17-local-first-web-app-extraction/F17.6-durable-job-queue.md)).

[Back to releases](../index.md) ·
[Release runbook](../../runbooks/releasing-packages.md)

## Entry criteria

- Release 14 is shipped.

## Scope

<!-- BEGIN derived scope -->

| Feature | Epic | State |
| -- | -- | -- |
| [F17.6 — Durable in-process job queue](../../specs/epics/E17-local-first-web-app-extraction/F17.6-durable-job-queue.md) | E17 | Active |
| [F39.1 — Markup escape on the console](../../specs/epics/E39-consumer-gaps-from-macsetup-review/F39.1-markup-escape-on-the-console.md) | E39 | Closed |
| [F39.2 — Process runner seam in commons](../../specs/epics/E39-consumer-gaps-from-macsetup-review/F39.2-process-runner-seam.md) | E39 | Closed |
| [F39.3 — Consumer guidance](../../specs/epics/E39-consumer-gaps-from-macsetup-review/F39.3-consumer-guidance.md) | E39 | Closed |
| [F40.1 — Replacement map](../../specs/epics/E40-replacement-map-and-opportunity-skill/F40.1-replacement-map.md) | E40 | Closed |
| [F40.2 — Type re-exports](../../specs/epics/E40-replacement-map-and-opportunity-skill/F40.2-type-re-exports.md) | E40 | Closed |
| [F40.3 — Opportunity skill](../../specs/epics/E40-replacement-map-and-opportunity-skill/F40.3-opportunity-skill.md) | E40 | Closed |
| [F41.1 — Problem error base](../../specs/epics/E41-application-error-base/F41.1-problem-error-base.md) | E41 | Closed |

<!-- END derived scope -->

## Decisions

- 2026-12-05, owner: E40 and E41 join this release's scope.
- 2026-12-06, owner: F17.6 joins this release's scope, settled against Apollo,
  TwinPath and PhotoTidy; F15.5 and F15.7 stay deferred after the same review.

## Breaking changes

- `rn-forge-web`: problem extension keys are camelCased on the wire
  ([S41.1.1](../../specs/epics/E41-application-error-base/F41.1-problem-error-base.md#s4111-extension-keys-are-camelcase-on-the-wire)).
  An application that publishes snake_case extension keys sees them
  camelCased.

## Progress

E39, E40 and E41 are closed. F17.6 is next: S17.6.4 (the runner in commons),
then S17.6.2 (the durable queue) and S17.6.3 (job deltas). Then the cut: commons
`0.10.5`, cli `0.2.4` and tooling `0.5.1` are already set; `rn-forge-web` takes
a minor bump for the extension casing, and `rn-forge-sqlalchemy` a minor bump
for the jobs subpackage.

## Commits

Commits whose subject names a scope ID, newest first:

```bash
git log --format='%h %ad %s' --date=short -E --grep='[FS](39|40|41|17\.6)\.'
```

## Exit criteria

- Every feature on this page's Scope is `Closed`.
- `task docs:generate` leaves the working tree unchanged.
- The main CI, including the Sonar gate, passes on the release's version bumps.
- Each changed package is tagged on the remote and installs from PyPI.
- No Dependabot pull request is open against `main`, or each open one is listed
  on this page as deferred with its reason.
