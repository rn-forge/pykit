# Release 14 — Tool lifecycle under self

|  |  |
| -- | -- |
| **Status** | in progress |
| **Start Date** | 2026-12-03 |

Two changes to the lifecycle verbs that `rn-forge-tooling` gives every tool, and
two additions to `rn-forge-cli`. `install --force` refuses to rebuild the
version the tool is running from and names the bootstrap command that does it
from outside ([E36](../../specs/epics/E36-self-reinstall-guard/index.md)). A
tool built with `build_tool_app` mounts its lifecycle verbs under `self` unless
it says otherwise ([E37](../../specs/epics/E37-lifecycle-under-self/index.md)).
A command built on `rn-forge-cli` declares its own flags and positional
arguments without importing `typer`
([E38](../../specs/epics/E38-typer-free-parameters/index.md)), and builds a
subcommand group the same way.

[Back to releases](../index.md) ·
[Release runbook](../../runbooks/releasing-packages.md)

## Entry criteria

- Release 13 is shipped.

## Scope

<!-- BEGIN derived scope -->

| Feature | Epic | State |
| -- | -- | -- |
| [F36.1 — Refuse reinstalling the running version](../../specs/epics/E36-self-reinstall-guard/F36.1-refuse-reinstalling-the-running-version.md) | E36 | Closed |
| [F37.1 — `self` is the default lifecycle namespace](../../specs/epics/E37-lifecycle-under-self/F37.1-self-is-the-default-namespace.md) | E37 | Closed |
| [F38.1 — `Option` and `Argument` markers in `rn-forge-cli`](../../specs/epics/E38-typer-free-parameters/F38.1-option-and-argument-markers.md) | E38 | Closed |
| [F38.2 — Command groups in `rn-forge-cli`](../../specs/epics/E38-typer-free-parameters/F38.2-command-groups.md) | E38 | Closed |

<!-- END derived scope -->

## Decisions

None so far.

## Breaking changes

- `rn-forge-tooling`: `LifecycleSurface.namespace` defaults to `"self"`. A tool
  whose `[lifecycle]` table omits `namespace` moves its lifecycle verbs from
  `<tool> <verb>` to `<tool> self <verb>`.

## Progress

All scope is closed. E36 made `install --force` refuse the running version and
name the bootstrap command, and stopped `self uninstall` crashing with
`ModuleNotFoundError` after deleting its own environment. E37 made `self` the
default lifecycle namespace and dropped root mounting. E38 gave `rn-forge-cli`
`Option` and `Argument` markers, macsetup's request, and `CliGroup`, a
subcommand group built without `typer`, agentkit's request.

The cut chose these versions, each dated 2026-12-03:

| Package | Version | Reason |
| -- | -- | -- |
| `rn-forge-tooling` | `0.5.0` | Breaking change: `self` is the default lifecycle namespace. |
| `rn-forge-cli` | `0.2.3` | Added `Option` and `Argument` markers and `CliGroup`. |
| `rn-forge-commons` | `0.10.4` | `tomlkit>=0.15.3`. |
| `rn-forge-devops` | `0.5.2` | `packaging>=26.4`. |
| `rn-forge-django` | `0.7.3` | `celery>=5.7.0`. |
| `rn-forge-fastapi` | `0.5.5` | `sse-starlette>=3.7.1`. |

No other package changed. `rn-forge-auth` did not change: its
`types-authlib>=1.9.10.20261123` floor is in its `dev` dependency group, not a
runtime or extra requirement.

Dependabot pull request [#51](https://github.com/rn-forge/pykit/pull/51), the
Python group, is taken at the cut: its floors are in the package manifests and
`uv.lock` carries the versions. Pull request
[#47](https://github.com/rn-forge/pykit/pull/47), which bumps
`github/codeql-action/upload-sarif` in `.github/workflows/scorecard.yml`, is
deferred. kiln generates that file, so the pin moves with kiln, not by hand.

## Commits

Commits whose subject names a scope ID, newest first:

```bash
git log --format='%h %ad %s' --date=short -E --grep='[FS]3[678]\.'
```

```text
4f8dd12b 2026-12-03 Briefs: S38.2.1
d413c286 2026-12-03 Release 14 elaboration: E38 (F38.2) into scope
fa839240 2026-12-03 S38.1.1, F38.1, E38 close
e4aa8bfc 2026-12-03 Briefs: S38.1.1
648c945b 2026-12-03 Release 14 elaboration: E38 (F38.1) into scope
ca656c06 2026-12-03 S37.1.1, F37.1, E37 close
03150edf 2026-12-03 Briefs: S37.1.1
5bb66241 2026-12-03 S36.1.2, F36.1, E36 close
022c165a 2026-12-03 Briefs: S36.1.2
fd0f29c8 2026-12-03 S36.1.1
6df05c0f 2026-12-03 Briefs: S36.1.1
855a732c 2026-12-03 F36.1, F37.1: owner decisions; S36.1.2 uninstall survives deleting the running version
ce552ffa 2026-12-03 Release 14 elaboration: E36 (F36.1), E37 (F37.1) into scope
```

## Exit criteria

- Every feature on this page's Scope is `Closed`.
- `task docs:generate` leaves the working tree unchanged.
- The main CI, including the Sonar gate, passes on the release's version bumps.
- Each changed package is tagged on the remote and installs from PyPI.
- No Dependabot pull request is open against `main`, or each open one is listed
  on this page as deferred with its reason.
