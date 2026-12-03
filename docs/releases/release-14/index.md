# Release 14 — Tool lifecycle under self

|  |  |
| -- | -- |
| **Status** | in progress |
| **Start Date** | 2026-12-03 |

Two changes to the lifecycle verbs that `rn-forge-tooling` gives every tool, and
one addition to `rn-forge-cli`. `install --force` refuses to rebuild the version
the tool is running from and names the bootstrap command that does it from
outside ([E36](../../specs/epics/E36-self-reinstall-guard/index.md)). A tool
built with `build_tool_app` mounts its lifecycle verbs under `self` unless it
says otherwise ([E37](../../specs/epics/E37-lifecycle-under-self/index.md)). A
command built on `rn-forge-cli` declares its own flags and positional arguments
without importing `typer`
([E38](../../specs/epics/E38-typer-free-parameters/index.md)).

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
`Option` and `Argument` markers, macsetup's request. The cut is next:
`rn-forge-tooling` takes 0.5.0 for the breaking change and `rn-forge-cli` a
patch for the addition.

## Commits

Commits whose subject names a scope ID, newest first:

```bash
git log --format='%h %ad %s' --date=short -E --grep='[FS]3[678]\.'
```

## Exit criteria

- Every feature on this page's Scope is `Closed`.
- `task docs:generate` leaves the working tree unchanged.
- The main CI, including the Sonar gate, passes on the release's version bumps.
- Each changed package is tagged on the remote and installs from PyPI.
- No Dependabot pull request is open against `main`, or each open one is listed
  on this page as deferred with its reason.
