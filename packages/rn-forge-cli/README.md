# rn-forge-cli

[Documentation](https://rn-forge.github.io/pykit/packages/rn-forge-cli/latest/)
·
[Changelog](https://github.com/rn-forge/pykit/blob/main/packages/rn-forge-cli/CHANGELOG.md)
· [Source](https://github.com/rn-forge/pykit/tree/main/packages/rn-forge-cli) ·
[All pykit packages](https://rn-forge.github.io/pykit/)

The shared command-line layer for `rn-forge-*` applications: the Typer
application class, the standard option set and the error-to-exit-code mapping.

Where
[`rn-forge-commons`](https://github.com/rn-forge/pykit/tree/main/packages/rn-forge-commons)
is runtime-neutral — safe in a web server, a worker or a container — this
package is the *command-line shape*. An ordinary batch application wants it just
as much as a developer tool does, which is why it is separate from
[`rn-forge-tooling`](https://github.com/rn-forge/pykit/tree/main/packages/rn-forge-tooling),
the package holding what developer tools share. It owns:

- `app` — `CliApp`, a `typer.Typer` subclass wiring the standard options into
  logging and the console; `ExitCode`; and `run`, which applies the mapping to
  any Typer app. Calling a `CliApp` returns an exit code, so
  `[project.scripts]` points straight at the app object.
- `options` — `--log-level`, `--log-file`, `--quiet`, `--json`, `--dry-run`,
  `--yes`, `--set`, `CliOptions` and `parse_overrides`.
- `surface` — `CliSurface`/`CommandSurface`, the records behind a `[cli]` table
  in a config file, from which `CliApp.from_config` builds the app. Validated
  on load: a wrong type names the offending key.

This package names no verb; a verb that several tools share belongs in
`rn-forge-tooling`.

Console output is **not** here — `AppConsole` lives in `rn-forge-commons`,
because it is a property of the process rather than of the command-line parser,
and `rn_forge.django` may not import this package to reach one. This package
drives it: `--quiet`/`--json` set its mode.

`rn_forge.cli` may import `rn_forge.commons`. It must never import
`rn_forge.tooling`, and `rn_forge.commons` must never import either —
`.importlinter` proves all three.

## Installation

Require the package by version range:

```toml
dependencies = ["rn-forge-cli>=0.1,<0.2"]
```

No extra is needed to run a command line. The `testing` extra installs
`assertpy` and `pytest`.

## Usage

```python
from rn_forge.cli import CliApp
from rn_forge.commons import console

app = CliApp("golden-app", "Do the thing.")


@app.command()
def greet(name: str) -> None:
    """Greet someone."""
    console.success("Hello, {}", name)
```

```toml
[project.scripts]
golden-app = "golden_app.cli:app"
```

There is no `main()`: a generated console script is `sys.exit(app())`, and
`CliApp.__call__` returns the mapped exit code.

Or declare the commands in a `[cli]` table and build the app from it:

```python
app = CliApp.from_config("cli.toml")
```

## Errors

An `AppException` exits 1 as one line; a bad command line exits 2; `Ctrl-C`
exits 130; any other exception exits 1 with its traceback logged. A command that
raises `typer.Exit(n)` exits `n`.
