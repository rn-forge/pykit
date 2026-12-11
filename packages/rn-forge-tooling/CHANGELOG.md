# Changelog

Notable changes to `rn-forge-tooling`, newest first, in the
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) format.

## [Unreleased]

### Changed

- `uninstall` keeps a product's own files under its directory in the home and
  reports their path; it removes only what the installer put there.
- `ToolHome` refuses the product names `bin`, `completions` and `env.sh`, which
  the home uses itself.

## [0.5.3] - 2026-12-09

### Added

- `rnf_home` takes the environment mapping it resolves against, expanding a
  leading `~` with that mapping's `HOME`.
- `[lifecycle.commands]`, which adds a tool's options to a lifecycle verb or a
  command of its own beside the verbs.
- `[lifecycle] extend`, which adds a tool's options to the lifecycle group.
- `ToolProduct.teardown`, which `uninstall` calls before it removes anything,
  for what a tool keeps outside its home.
- `approve_blocking` takes `entries`, so `d` shows the keys a keys artifact
  drops.

### Changed

- The lifecycle verbs return their results and print them through renderers.
  `rn-forge-tooling` needs `rn-forge-cli` 0.2.7.

### Fixed

- The prompt and the `--force-all` line name a deletion or removal instead of
  `Overwrite`; `d` says when there is no diff to show.

## [0.5.2] - 2026-12-08

### Added

- `rn_forge.tooling.cli.approval.approve_blocking`, the shared half of a tool's
  apply verb: it gives `--force <name>` and `--force-all` their meaning and
  wording and asks about each blocking change at a terminal. It requires
  `rn-forge-commons` 0.10.7.

## [0.5.1] - 2026-12-06

### Added

- `rn_forge/tooling/replaces.toml`, shipped as package data, the replacement map
  that kiln reads; it has no entries yet.

## [0.5.0] - 2026-12-03

### Changed

- **Breaking:** the lifecycle verbs mount under `self` by default and can no
  longer mount at the root. A tool whose `[lifecycle]` table omits `namespace`
  moves from `<tool> <verb>` to `<tool> self <verb>`.

### Fixed

- `install --force` refuses to rebuild the version it is running from, which
  crashed with a `ModuleNotFoundError`, and names the bootstrap command
  instead.
- `uninstall` imports what it needs to print its result before it deletes the
  environment it is running from, which crashed with a `ModuleNotFoundError`.

## [0.4.1] - 2026-12-02

### Changed

- The `env.sh` file name is one constant in `rn_forge.tooling.install.home`,
  with no behaviour change.

## [0.4.0] - 2026-11-20

### Added

- `PythonTool` writes and links a zsh completion script.
- `install` and `upgrade` write `$RNF_HOME/env.sh` and print how to source it
  when `$RNF_HOME/bin` is not on `PATH`; the home contract is a guide page.
- `doctor` reports `home.env-missing`, `home.env-stale` and `home.not-on-path`.

### Changed

- The `testing` extra requires `assertpy>=2.36.0`.
- `PythonTool.artifacts()` also links `completions/_<name>`; a product that
  asserts its exact links sees a second one.
- A `PythonTool`'s console script must answer Typer's completion variable, or
  the install rolls back.

## [0.3.3] - 2026-11-17

### Added

- `install --ref` installs a branch, tag or commit of a GitHub repository, and
  `state.json` records `ref` and `commit`.
- `PythonTool` builds a Python tool's runnable command with `uv`, and
  `ToolProduct.preflight` lets a product refuse an install before anything is
  written.

### Changed

- The `rn-forge-commons` requirement admits 0.10 (`<0.11`).
- The `rn-forge-cli` requirement admits 0.2 (`<0.3`).
- `upgrade` follows an install's recorded ref, `status` reports it, and `doctor`
  compares the running version with the recorded package version.

### Fixed

- A failed undo step no longer stops install recovery or hides the initiating
  failure, and a failed restoration no longer deletes the displaced version.

## [0.3.2] - 2026-11-13

### Changed

- The `rn-forge-commons` requirement admits 0.9 (`>=0.8.0,<0.10`).

## [0.3.1] - 2026-10-29

### Changed

- The package declares the MIT licence and is published to PyPI.

## [0.3.0] - 2026-10-25

### Removed

- Breaking: `rn_forge.tooling.generation`, `rn_forge.tooling.state` and
  `rn_forge.tooling.templates`. Import them from
  `rn_forge.commons.generation`, `rn_forge.commons.fs.state` and
  `rn_forge.commons.text.templates` (extra `templates`); the names are
  unchanged. Tooling no longer depends on `jinja2`.

### Changed

- Requires its rn-forge dependencies by version range from pykit's index
  (ADR-0004), not by git URL.

## [0.2.0] - 2026-09-27

Released with pykit's first coordinated set of tags (release-1).
