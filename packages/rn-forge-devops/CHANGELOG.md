# Changelog

Notable changes to `rn-forge-devops`, newest first, in the
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) format.

## [Unreleased]

## [0.5.2] - 2026-12-03

### Changed

- Requires `packaging>=26.4`.

## [0.5.1] - 2026-11-22

### Changed

- Requires `packaging>=26.3`.

## [0.5.0] - 2026-11-17

### Changed

- `requirements` returns exit 2 for invalid input, with a manifest diagnostic
  and no traceback; incompatible requirements still return exit 1.

## [0.4.0] - 2026-11-13

### Removed

- Breaking: the planner moved to kiln as `kiln-devops`. The `plan`,
  `releasable`, `released`, `smoke`, `adapters`, `sonar-target` and `notes`
  subcommands and the modules `rn_forge.devops.ci`, `.uv` and `.github` are
  gone, and the package facade re-exports nothing. The package keeps the
  `requirements` and `umbrella` subcommands. A consumer of the planner runs
  kiln's `kiln-devops`.

- Breaking: the `index` subcommand and the `rn_forge.devops.index` and
  `rn_forge.devops.releases` modules. The package index at
  `https://rn-forge.github.io/pykit/simple/` is retired; packages resolve from
  PyPI. A consumer that still declares the index deletes its
  `[[tool.uv.index]]` table and runs `uv lock`.

## [0.3.1] - 2026-10-29

### Fixed

- `plan` no longer hangs on a dependency cycle. Release order and `releasable`
  follow dependencies and optional dependencies only, not dependency groups;
  selection still follows all three. A cycle among the former raises a
  `ValueError` naming the packages.

### Added

- `[tool.workspace-ci.redis]`: a package's tests run again against a Redis
  service, with the URL in the variable `env` names. The `plan` output gains
  `redis`, and the check marker is `<package>.redis`.
- The `notes` subcommand: `rn-forge-devops notes CHANGELOG VERSION` prints a
  changelog version's section.
- The `umbrella` subcommand:
  `rn-forge-devops umbrella RELEASES_DIR BODY_FILE --site-url URL` writes the
  release notes for the newest shipped release page whose tag is not among the
  tags read from stdin, and prints its `tag=` and `title=` lines.

### Changed

- The package declares the MIT licence and is published to PyPI.

## [0.3.0] - 2026-10-25

### Added

- The `index` subcommand: `rn-forge-devops index --repo OWNER/NAME --out DIR`
  writes a PEP 503 simple index of the repository's published `rn-forge-*`
  release files.
- The `requirements` subcommand: it fails when a workspace member's requirement
  on another member is a URL, excludes that member's current version or has no
  upper bound.

## [0.2.0] - 2026-10-18

### Changed

- A package with no `[tool.workspace-ci.smoke]` table is still smoke-tested:
  `plan` lists its empty-extra smoke entry, `releasable` requires its
  `<name>.smoke` marker, and `smoke` imports the package's own module.

## [0.1.0] - 2026-10-16

### Added

- The `rn-forge-devops` package: CI and release automation for rn-forge
  repositories in any language, run with uv. It holds the workspace planner
  that was `.github/scripts/workspace_ci.py`, split into a core
  (`rn_forge.devops.ci`), a uv workspace adapter (`rn_forge.devops.uv`), a
  GitHub Actions adapter (`rn_forge.devops.github`) and the `rn-forge-devops`
  console script (`rn_forge.devops.cli`).
- The `adapters` subcommand and the `adapters` key of `[tool.workspace-ci]`: a
  package lists its adapter names, and the command fails when a name has no
  module or no extra of the same name, or is repeated.
