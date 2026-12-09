# rn-forge-tooling

`rn-forge-tooling` holds the verbs and helpers that two or more rn-forge
developer tools share, on top of the capabilities in `rn-forge-commons` and the
command-line shape in `rn-forge-cli`. File generation, local state and templates
live in `rn-forge-commons`.

It provides:

- the tool lifecycle: `$RNF_HOME` layout, release fetching and verification, and
  transactional install/upgrade/uninstall/cleanup/status/doctor verbs
- `build_tool_app`, which builds an `rn-forge-cli` application from a `[cli]`
  table and adds the lifecycle verbs declared in a `[lifecycle]` table
- approval of blocking changes: `rn_forge.tooling.cli.approval`
  (`approve_blocking`), described in [Approval](guides/approval.md)

A declared verb behaves the same for every tool: the tool switches it on in its
`[lifecycle]` table and `build_tool_app` adds it. A called verb acts on the
tool's own subject: the tool writes the command and calls a tooling helper such
as `approve_blocking` for the shared part.

Where `rn-forge-commons` is runtime-neutral — safe in a web server, a worker or
a container — and `rn-forge-cli` is the command-line shape every application
wants, this package is deliberately workstation-shaped: it assumes a developer's
filesystem and a tool that owns files in it. A repository that only needs a
command line takes `rn-forge-cli` and stops there. A package that ships into a
deployed runtime must not depend on this one outside a `codegen` extra;
`task lint` enforces that.

## Install

```toml
dependencies = ["rn-forge-tooling>=0.3,<0.4"]
```

The `testing` extra installs `assertpy` and `pytest`. Minimum example:
[Tool lifecycle](guides/lifecycle.md#exposing-the-verbs-on-a-command-line).
Errors:
[What `install` guarantees](guides/lifecycle.md#what-install-guarantees).

Use the guides for common workflows and the API reference for module details.
