# Changelog

Notable changes to `rn-forge-cli`, newest first, in the
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) format.

## [Unreleased]

## [0.2.7] - 2026-12-10

### Added

- `extend`, `BaseCommand` and `renders`, which let a tool add options and
  behaviour to a command it did not write, and let a library command return
  its result and print it through a renderer.
- The `extend` key in `[cli]` and in `[[cli.commands]]`, `CliApp`'s `extend`
  argument, and `Option` and `Argument` markers on `CliGroup.callback`, which
  add options to the root, a group or a declared command.
- `CliState`, which carries a tool's own values from the root or a group to the
  commands below it.

## [0.2.6] - 2026-12-08

### Added

- The `--no-color` root option, `NoColorOption` and `CliOptions.no_color`, which
  switch the console to `PLAIN` unless `--json` or `--quiet` is given.
- `CliOptions.current`, which returns the options for the running command
  without a `Context`, the optional `ctx` on `CliOptions.apply`, and
  `UsageError`, which exits with `ExitCode.USAGE`.

## [0.2.5] - 2026-12-07

### Changed

- `CliGroup.command` uses a PEP 695 type parameter instead of a module
  `TypeVar`; no behaviour change.

## [0.2.4] - 2026-12-06

### Added

- `rn_forge/cli/replaces.toml`, shipped as package data, listing the `typer`
  names that `Option`, `Argument` and `CliGroup` replace.

### Changed

- Requires `typer>=0.29.3`.

## [0.2.3] - 2026-12-03

### Added

- `Option` and `Argument` markers that declare a command parameter's flags, help
  or positional form without importing `typer`.
- `CliGroup`, a subcommand group to declare as a `[cli]` target without
  importing `typer`.

## [0.2.2] - 2026-11-22

### Added

- `CliApp(version=...)` adds an eager `--version` that prints
  `<name> <version>`.
- The `[cli]` table's `distribution` key supplies that version from the
  installed distribution.

### Changed

- Requires `typer>=0.29.1`.

## [0.2.1] - 2026-11-20

### Changed

- The `testing` extra requires `assertpy>=2.36.0`.

## [0.2.0] - 2026-11-17

### Changed

- The `rn-forge-commons` requirement admits 0.10 (`<0.11`).
- A declared command's default `--help` ends before the first docstring section
  (`Args:`, `Returns:`, `Raises:` and the like).
- Malformed `commands` values in a declared CLI surface name the table and key
  in errors, including the index of a non-table entry.
- A `[cli]` table with a key that names no field fails to load.

### Fixed

- Square brackets that are not Rich markup, such as `[kiln]`, show in a declared
  command's `--help` instead of being dropped.
- Restore the console mode after each invocation, including failed and nested
  commands.
- Honor explicit logging level and file options on each invocation, preserving
  existing logging when neither option is passed.

## [0.1.3] - 2026-11-13

### Changed

- The `rn-forge-commons` requirement admits 0.9 (`>=0.8.0,<0.10`).

## [0.1.2] - 2026-10-29

### Changed

- The package declares the MIT licence and is published to PyPI.

## [0.1.1] - 2026-10-25

### Changed

- Requires its rn-forge dependencies by version range from pykit's index
  (ADR-0004), not by git URL.

## [0.1.0] - 2026-09-27

First release.
