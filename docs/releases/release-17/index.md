# Release 17 — Approving changes, menus and Typer-free command context

|  |  |
| -- | -- |
| **Status** | in progress |
| **Start Date** | 2026-12-07 |

Tools approve blocking generation changes at a terminal instead of copying paths
into `--force`
([F18.8](../../specs/epics/E18-kiln-extraction/F18.8-approving-blocking-changes.md)),
and `rn-forge-tooling` is stated as the blueprint every rn-forge developer tool
shares
([F15.8](../../specs/epics/E15-package-boundaries/F15.8-tooling-is-the-tool-blueprint.md)).
The console gains an arrow-key menu
([F43.1](../../specs/epics/E43-interactive-choice/F43.1-console-select.md)), and
a command reads its options and raises a usage error without importing `typer`
([F44.1](../../specs/epics/E44-typer-free-command-context/F44.1-cli-context-without-typer.md)).

[Back to releases](../index.md) ·
[Release runbook](../../runbooks/releasing-packages.md)

## Entry criteria

- Release 16 is shipped.

## Scope

<!-- BEGIN derived scope -->

| Feature | Epic | State |
| -- | -- | -- |
| [F15.8 — `rn-forge-tooling` is the tool blueprint](../../specs/epics/E15-package-boundaries/F15.8-tooling-is-the-tool-blueprint.md) | E15 | Closed |
| [F18.8 — Approving blocking changes on a terminal](../../specs/epics/E18-kiln-extraction/F18.8-approving-blocking-changes.md) | E18 | Closed |
| [F43.1 — `console.select` picks from a list with the arrow keys](../../specs/epics/E43-interactive-choice/F43.1-console-select.md) | E43 | Closed |
| [F44.1 — Command options and usage errors without `typer`](../../specs/epics/E44-typer-free-command-context/F44.1-cli-context-without-typer.md) | E44 | Closed |

<!-- END derived scope -->

## Decisions

None yet.

## Breaking changes

None.

## Progress

Every feature in scope is closed (2026-12-08) and merged on
`feature/release-17`; the release is not yet cut. Versions in the tree:
`rn-forge-commons` 0.10.8 (0.10.7 for F18.8, then 0.10.8 for F43.1, which adds
the `prompts` extra with `questionary`), `rn-forge-tooling` 0.5.2 and
`rn-forge-cli` 0.2.6.

Dependabot pull requests open at scoping:
[#59](https://github.com/rn-forge/pykit/pull/59) (python group; its CI run
failed, not yet examined) and [#47](https://github.com/rn-forge/pykit/pull/47)
(`upload-sarif`, deferred until a kiln pin moves it, as in Release 16).

## Commits

Commits whose subject names a scope ID, newest first:

```bash
git log --format='%h %ad %s' --date=short -E --grep='[FS](15\.8|18\.8|43\.1|44\.1)'
```

```text
afdfc228 2026-12-07 F18.8, F43.1, F15.8
```

## Exit criteria

- Every feature on this page's Scope is `Closed`.
- No Dependabot pull request is open against `main`, or each open one is listed
  on this page as deferred, with its reason.
- `task docs:generate` leaves the working tree unchanged.
- The main CI, including the Sonar gate, passes on the release's version bumps.

## Shipped

| Deliverable | Version | Tag | Commit | Verification |
| -- | -- | -- | -- | -- |
