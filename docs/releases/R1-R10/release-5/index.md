# Release 5 — rn-forge-devops meets kiln's CI contract

|  |  |
| -- | -- |
| **Status** | shipped |
| **Start Date** | 2026-10-16 |
| **Finish Date** | 2026-10-18 |

Make `rn-forge-devops` meet the CI contract kiln's generated workflows read
([E16](../../../specs/epics/E11-E20/E16-kiln-adoption/index.md)). Every member
passes its own gate (F16.4), and the planner emits a no-extras smoke entry for
every selected package, documents its `plan` outputs as a contract and ships as
`rn-forge-devops` 0.2.0 (F16.5), the version kiln pins. The cutover onto kiln,
authentication and the retirement of unread outputs are in
[Release 7](../release-7/index.md).

[Back to releases](../../index.md) ·
[Release runbook](../../../runbooks/releasing.md)

## Entry criteria

- Release 4 is shipped.

## Scope

<!-- BEGIN derived scope -->

| Feature | Epic | State |
| -- | -- | -- |
| [F16.4 — Every member passes its own gate](../../../specs/epics/E11-E20/E16-kiln-adoption/F16.4-member-gate.md) | E16 | Closed |
| [F16.5 — rn-forge-devops meets kiln's CI contract](../../../specs/epics/E11-E20/E16-kiln-adoption/F16.5-devops-meets-kiln-ci.md) | E16 | Closed |

<!-- END derived scope -->

## Order

1. **F16.4 first.** It fixes the two member suites that fail a member-directory
   run.
1. **F16.5** after F16.1. It makes `rn-forge-devops` meet kiln's CI contract and
   releases `rn-forge-devops-v0.2.0`.

## Decisions

- Owner decision, 2026-10-18: Release 5 ships now with F16.4 and F16.5 only,
  because `rn-forge-devops` 0.2.0 must publish for kiln, which pins it. It
  never met its entry criterion of kiln's release-1 tags. F16.3, F16.6, F13.1
  and F13.2 moved to [Release 6](../release-6/index.md).

## Breaking changes

None. `rn-forge-devops` 0.2.0 is a minor bump (a new smoke entry and
documentation, no removed key), and `rn-forge-fastapi` 0.3.1 is a patch.

## Progress

Shipped 2026-10-18. Every feature in scope is closed: F16.4 (2026-10-16) and
F16.5 (2026-10-18), once `rn-forge-devops-v0.2.0` was published. The
[push to `main`](https://github.com/rn-forge/pykit/actions/runs/39193046736) at
merge commit `4770dc6` passed every verify, postgres, smoke and suite job plus
`import-boundaries`, `external-install`, `docs` and the Sonar gate, and
published the two versions below. F16.3, F16.6, F13.1 and F13.2 are in
[Release 7](../release-7/index.md).

## Commits

Commits whose subject names a scope ID, newest first:

```bash
git log --format='%h %ad %s' --date=short -E --grep='F16\.[45]|S16\.[45]\.'
```

## Exit criteria

- Every feature on this page's Scope is `Closed`: F16.4 and F16.5.
- The tags `rn-forge-devops-v0.2.0` and `rn-forge-fastapi-v0.3.1` exist with
  published GitHub Releases, and the external install job passed for each.
- `docs/_update_board.sh --check` passes.
- The main CI, including the Sonar gate, passes on the release's version bumps.

## Shipped

The two packages below were tagged and published by
[run 39193046736](https://github.com/rn-forge/pykit/actions/runs/39193046736);
the other seven were already published and skipped. Each package's docs site
serves the new version as `latest`. `uvx` runs `rn-forge-devops` from its tag
outside the workspace and lists an empty-extra smoke entry for every package
(S16.5.3).

| Deliverable | Version | Tag | Commit | Verification |
| -- | -- | -- | -- | -- |
| `rn-forge-devops` | `0.2.0` | `rn-forge-devops-v0.2.0` | `4770dc6` | published; `external-install` and `docs` passed; `uvx` plan from the tag |
| `rn-forge-fastapi` | `0.3.1` | `rn-forge-fastapi-v0.3.1` | `4770dc6` | published; `external-install` and `docs` passed |
