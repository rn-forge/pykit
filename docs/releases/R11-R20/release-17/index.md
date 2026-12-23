# Release 17 — Approving changes, menus and Typer-free command context

|  |  |
| -- | -- |
| **Status** | shipped |
| **Start Date** | 2026-12-07 |
| **Finish Date** | 2026-12-09 |

Tools approve blocking generation changes at a terminal instead of copying paths
into `--force`
([F18.8](../../../specs/epics/E11-E20/E18-kiln-extraction/F18.8-approving-blocking-changes.md)),
and `rn-forge-tooling` is stated as the blueprint every rn-forge developer tool
shares
([F15.8](../../../specs/epics/E11-E20/E15-package-boundaries/F15.8-tooling-is-the-tool-blueprint.md)).
The console gains an arrow-key menu
([F43.1](../../../specs/epics/E41-E50/E43-interactive-choice/F43.1-console-select.md)),
and a command reads its options and raises a usage error without importing
`typer`
([F44.1](../../../specs/epics/E41-E50/E44-typer-free-command-context/F44.1-cli-context-without-typer.md)).
Console output honours `NO_COLOR` and `--no-color`, uses named styles and status
symbols, and gains `panel` and `kv`
([F45.1](../../../specs/epics/E41-E50/E45-console-presentation/F45.1-console-styles-and-colour.md)).

[Back to releases](../../index.md) ·
[Release runbook](../../../runbooks/releasing.md) ·
[Security evidence](security.md)

## Entry criteria

- Release 16 is shipped.

## Scope

<!-- BEGIN derived scope -->

| Feature | Epic | State |
| -- | -- | -- |
| [F15.8 — `rn-forge-tooling` is the tool blueprint](../../../specs/epics/E11-E20/E15-package-boundaries/F15.8-tooling-is-the-tool-blueprint.md) | E15 | Closed |
| [F18.8 — Approving blocking changes on a terminal](../../../specs/epics/E11-E20/E18-kiln-extraction/F18.8-approving-blocking-changes.md) | E18 | Closed |
| [F43.1 — `console.select` picks from a list with the arrow keys](../../../specs/epics/E41-E50/E43-interactive-choice/F43.1-console-select.md) | E43 | Closed |
| [F44.1 — Command options and usage errors without `typer`](../../../specs/epics/E41-E50/E44-typer-free-command-context/F44.1-cli-context-without-typer.md) | E44 | Closed |
| [F45.1 — Console styles, symbols and colour control](../../../specs/epics/E41-E50/E45-console-presentation/F45.1-console-styles-and-colour.md) | E45 | Closed |

<!-- END derived scope -->

## Decisions

None yet.

## Breaking changes

None.

## Progress

Every feature in scope is closed (2026-12-08) and merged on
`feature/release-17`, the release is cut to `main` on 2026-12-08, and it is
shipped on 2026-12-09. F45.1 joined the scope on 2026-12-08 and ships within the
unreleased commons 0.10.8 and cli 0.2.6. Versions in the tree:
`rn-forge-commons` 0.10.8 (0.10.7 for F18.8, then 0.10.8 for F43.1, which adds
the `prompts` extra with `questionary`), `rn-forge-tooling` 0.5.2 and
`rn-forge-cli` 0.2.6, and `rn-forge-data` 0.1.8 for the Dependabot update.

Dependabot pull requests:

- [#59](https://github.com/rn-forge/pykit/pull/59) (python group) was taken on
  the release branch and is closed: `pydantic>=2.14.4` in commons' `pydantic`
  extra (within 0.10.8), `pandas>=3.1.2` in data's `pandas` extra (0.1.8), and
  the matching `uv.lock` update.
- [#47](https://github.com/rn-forge/pykit/pull/47) (`upload-sarif` 4.39.5) was
  superseded by the kiln upgrade, which generates the same pin in
  `scorecard.yml`, and is closed.
- [#62](https://github.com/rn-forge/pykit/pull/62) (python group:
  `opentelemetry-sdk` 1.45.3, `opentelemetry-instrumentation-logging` 0.66b3
  and `markdown`) opened after the cut merged. It is deferred to the next
  release: taking it changes the floors in commons, django, fastapi and web,
  which needs new versions of those packages.

The owner's terminal check of the approval prompt found that pressing Enter
raised `AttributeError`: `AppConsole.prompt` returned `None` for an empty answer
without a default. Commons 0.10.8 fixes it, and `select` now highlights the row
the arrow keys point at.

Commons 0.10.8 also stops `JsonUtils.load` from logging an error with a
traceback when it is given malformed JSON: callers that parse client input
already turn the `json.JSONDecodeError` into a 400 response.

## Commits

Commits whose subject names a scope ID, newest first:

```bash
git log --format='%h %ad %s' --date=short -E --grep='[FS](15\.8|18\.8|43\.1|44\.1|45\.1)'
```

```text
40e8a2e3 2026-12-08 Release 17 progress: F45.1 closed
e2715f5c 2026-12-08 S45.1.3, F45.1, E45 close
1cadf903 2026-12-08 S45.1.3 brief
7c4e64bd 2026-12-08 S45.1.2
b571d5f5 2026-12-08 S45.1.2 brief
3d6908b1 2026-12-08 S45.1.1
40d00b65 2026-12-08 F45.1 spec, S45.1.1 brief
d44f7c9d 2026-12-08 S15.8.1, F15.8 close
d60628ab 2026-12-08 S43.1.1, F43.1, E43 close
d18552c9 2026-12-08 S18.8.3, F18.8, E18 close
9486a1fa 2026-12-08 S15.8.1 brief
a95fb845 2026-12-08 S44.1.1, F44.1, E44 close
77e26f9f 2026-12-08 S18.8.1
519a5d75 2026-12-08 S18.8.2
dfa8d237 2026-12-08 S18.8.3, S43.1.1 briefs
13a241c5 2026-12-08 S18.8.1, S18.8.2, S44.1.1 briefs
f98c708d 2026-12-07 Release 17 scope: F15.8, F18.8, F43.1, F44.1
afdfc228 2026-12-07 F18.8, F43.1, F15.8
```

## Exit criteria

- Every feature on this page's Scope is `Closed`.
- No Dependabot pull request is open against `main`, or each open one is listed
  on this page as deferred, with its reason.
- `task docs:generate` leaves the working tree unchanged.
- The main CI, including the Sonar gate, passes on the release's version bumps.

## Shipped

Shipped 2026-12-09. Every feature in scope is closed. The pull request
[#61](https://github.com/rn-forge/pykit/pull/61) merged into `main` as
`bd64f09d`, and
[run 48239445757](https://github.com/rn-forge/pykit/actions/runs/48239445757) at
`bd64f09d` passed every job on its first attempt, including `release`,
`verify-release`, `umbrella`, `sonar` and `docs`. The
[security evidence](security.md) records each baseline control's result.

PyPI serves these versions, each with a tag at `bd64f09d` and a published GitHub
release carrying its wheel, sdist and SBOM:

| Deliverable | Version | Tag | Commit | Verification |
| -- | -- | -- | -- | -- |
| `rn-forge-commons` | `0.10.8` | `rn-forge-commons-v0.10.8` | `bd64f09d` | Installs from PyPI and imports `rn_forge.commons` on Python 3.14 |
| `rn-forge-cli` | `0.2.6` | `rn-forge-cli-v0.2.6` | `bd64f09d` | Installs from PyPI and imports `rn_forge.cli` on Python 3.14 |
| `rn-forge-data` | `0.1.8` | `rn-forge-data-v0.1.8` | `bd64f09d` | Installs from PyPI and imports `rn_forge.data` on Python 3.14 |
| `rn-forge-tooling` | `0.5.2` | `rn-forge-tooling-v0.5.2` | `bd64f09d` | Installs from PyPI and imports `rn_forge.tooling` on Python 3.14 |

The other packages did not change and keep their earlier versions. The
`verify-release` job confirmed the remote tags and clean installs. Dependabot
pull request [#62](https://github.com/rn-forge/pykit/pull/62) is deferred as
described under Progress. `task kiln:apply` finds nothing stale after commons
0.10.8 reached PyPI. The `release-17` umbrella tag is created by the first
`main` run after this page says `shipped`.
