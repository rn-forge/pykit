# Guides

Start here for the main usage flows:

- [installation](installation.md) and what this package is for
- [the rn-forge home](home.md): the contract every installer implements
- [tool lifecycle](lifecycle.md): `ToolProduct`, `$RNF_HOME` and the
  install/upgrade/uninstall/cleanup/status/doctor verbs
- [approving blocking changes](approval.md): `--force`, `--force-all` and the
  per-change prompt of an apply verb

The console and the Typer wiring these commands are built on live in
`rn-forge-cli`, which this package depends on.
