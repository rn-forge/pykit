# Declaring a CLI

`CliApp.from_config` builds a Typer application from a `[cli]` table in a TOML,
YAML or JSON document. You write the command functions; the table names them,
and `CliApp` supplies the app, the standard options and exit-code handling.

## The `[cli]` table

```toml
[cli]
name = "golden-app"
help = "Do the thing."
default_log_level = "verbose"

[[cli.commands]]
name = "sync"
target = "golden_app.commands.sync:sync"

[[cli.commands]]
name = "db"
help = "Database maintenance."
target = "golden_app.commands.db:app"
```

| Key | Meaning |
| -- | -- |
| `name` | application name, also the root logger name |
| `help` | the application's `--help` text |
| `default_log_level` | default value of `--log-level` (default `verbose`) |
| `distribution` | the installed distribution whose version `--version` prints; without it, no `--version` |
| `extend` | import path of a function that adds options to the root and runs after the standard root setup on every invocation; see [Extending a command](#extending-a-command) |
| `commands[].name` | the name the command is invoked by |
| `commands[].target` | import path, as `module:attribute` or a dotted path |
| `commands[].help` | help text, used as written; defaults to the target's docstring, cut before its first section |
| `commands[].extend` | import path of a function that adds options to the command, or to the group when the target is a `Typer` |

A `target` that is a `typer.Typer` becomes a subcommand group (build one with
`CliGroup` when `typer` is off limits); a target that is a function becomes a
single command.

## Where help text comes from

An explicit `help` is used as written. Without one, a function target's
docstring is used, cut before its first `Args:`, `Arguments:`, `Returns:`,
`Raises:`, `Yields:`, `Examples:` or `Note:` line, so those sections stay in the
docstring and out of `--help`. A `typer.Typer` target's own help text is used as
it is. Square brackets that are not Rich markup, such as `[kiln]`, show
literally. This applies to declared commands, not to commands registered with
`@app.command()`.

## Parameters without typer

A consumer whose import contract forbids `typer` declares a parameter's flags,
help or positional form with `Option` and `Argument` from `rn_forge.cli`:

```python
from typing import Annotated

from rn_forge.cli import Argument, Option


def push(
    name: Annotated[str, Argument(help="The entry to push.")],
    message: Annotated[
        str | None, Option("-m", "--message", help="The commit message.")
    ] = None,
    label: Annotated[str | None, Option(help="A label.")] = None,
) -> None: ...
```

`Option(help=...)` with no flags keeps the flag derived from the parameter name
(`--label`). Only flags and help are mirrored, and two declarations on one
parameter are rejected at registration.

## Groups without typer

A consumer whose import contract forbids `typer` builds a subcommand group with
`CliGroup`; a `CliApp` would not do, because as a group it would add the root
options a second time.

```python
from pathlib import Path

from rn_forge.cli import CliGroup

repo_app = CliGroup(help="Act on a git repository.")


@repo_app.command("sync")
def repo_sync(path: Path | None = None) -> None: ...
```

```toml
[[cli.commands]]
name = "repo"
target = "agentkit.commands:repo_app"
```

The root's options and exit codes apply to the group's commands, and `Option`
and `Argument` markers work on them. A `CliGroup` may also have a callback,
registered with `@repo_app.callback()`, whose parameters take the same markers.

## Extending a command

A tool adds options and behaviour to a command it did not write with
`extend(base, extension)`. The extension is a plain function whose keyword
parameters, declared with `Option`, become extra options after the base's own.
The base's name and help text are kept.

```python
from typing import Annotated

from rn_forge.cli import CliApp, Option, extend

app = CliApp("demo", "A demo.")


def note(text: Annotated[str, Option("--note", help="A note.")] = "") -> None:
    print(f"note: {text}")


app.command("x")(extend(base, note))
```

Without a `BaseCommand` parameter the base runs first, its result is rendered,
and then the extension runs. The extension does not run when the base raises or
its renderer returns a non-zero exit code.

An extension that takes a parameter annotated `BaseCommand` decides when the
base runs:

```python
from rn_forge.cli import BaseCommand


def note_after(base: BaseCommand, text: Annotated[str, Option("--note")] = "") -> None:
    base(force=True)  # run the base with one input changed
    print(f"note: {text} for {base.params['name']}")
```

`base()` returns the base's result unrendered, `base(name=value)` replaces one
of the base's parameters and `base.params` is a read-only mapping of the parsed
base values. A name that is not a base parameter raises `AppException`. An
extension may leave `base()` uncalled; the base's options are still accepted.

A library command separates its result from its output with `@renders(render)`:
the function returns a result and `render(result)` prints it, as text or JSON. A
non-zero `int` from `render` becomes the exit code after it printed.

```python
from rn_forge.cli import renders


def show(report: Report) -> None:
    print(report.name)


@renders(show)
def report_command(name: str = "n") -> Report:
    return Report(name)
```

Under a `BaseCommand` extension the result is rendered once, after the extension
returns: its returned value, which must be of the type the base returns, or else
the last `base()` result.

An extension cannot remove or change the base's options, take an `Argument`,
reuse a base parameter's name or flag, or print another kind of result; `extend`
raises `AppException` naming the parameter at registration.

### At the root, on a group, on a library command

Each level takes an extension declared in the TOML. The functions are plain and
import nothing from `typer`:

```python
from typing import Annotated

from rn_forge.cli import CliOptions, Option


def root(profile: Annotated[str | None, Option("--profile")] = None) -> None:
    """Runs after the standard root setup, on every invocation."""
    print(CliOptions.current().json_output, profile)


def repo_flag(flag: Annotated[str | None, Option("--flag")] = None) -> None:
    """Runs before any command of the group."""


def report_note(note: Annotated[str, Option("--note")] = "") -> None:
    """Runs after a command another package provides."""
```

```toml
[cli]
name = "demo"
extend = "demo.cli:root"                   # demo --profile p ...

[[cli.commands]]
name = "repo"
target = "demo.commands:repo_app"
extend = "demo.cli:repo_flag"              # demo repo --flag v sync

[[cli.commands]]
name = "report"
target = "some_library.cli:report"         # a command another package provides
extend = "demo.cli:report_note"            # demo report --note x
```

The root extension runs after the standard setup, so `CliOptions.current()`
already holds the root flags. A group extension runs after the group's own
callback, when it has one, and before the group's commands. Root and group
extensions cannot take a `BaseCommand` parameter; the build fails with an
`AppException` naming the key. An extension that cannot be imported or is not
callable fails the build the same way.

In code, `CliApp("demo", extend=fn)` does the same for the root, `extend` does
it for a command, and `CliGroup.callback` with markers does it for a group.

### Values across levels

`CliState` hands a value of the tool's own type from the root or a group to the
commands below it, or from a command extension to the base it calls:

```python
from dataclasses import dataclass
from typing import Annotated

from rn_forge.cli import CliState, Option


@dataclass(frozen=True)
class Settings:
    profile: str | None


def root(profile: Annotated[str | None, Option("--profile")] = None) -> None:
    CliState.put(Settings(profile=profile))


def sync() -> None:
    settings = CliState.get(Settings)
    print(settings.profile if settings else None)
```

`get` returns `None` when nothing of that exact type was put, and a second `put`
of the same type replaces the first. Both raise `RuntimeError` outside a running
command. `CliOptions` keeps the standard flags; `CliState` holds the tool's own.

## Refusing a flag combination

A command reads the standard flags and refuses a combination without a `Context`
or an import from `typer`. `UsageError` exits with code 2 and prints the
command's usage line before the message.

```python
from rn_forge.cli import CliGroup, CliOptions, JsonOption, UsageError

repo_app = CliGroup(help="Act on a git repository.")


@repo_app.command("sync")
def repo_sync(
    json: JsonOption = False, force: bool = False, reset: bool = False
) -> None:
    CliOptions.current(json_output=json).apply()
    if force and reset:
        raise UsageError("--force and --reset are mutually exclusive")
```

`CliOptions.apply` itself refuses `--quiet` together with `--json`.

## The whole of `cli.py`

```python
from pathlib import Path

from rn_forge.cli import CliApp

app = CliApp.from_config(Path(__file__).parent / "cli.toml")
```

with `golden-app = "golden_app.cli:app"` under `[project.scripts]`. There is no
`main()` — the generated console script is `sys.exit(app())`, and `CliApp`
returns an exit code.

## Validation

The table is validated when it is loaded. A value of the wrong type is rejected
with the offending key named:

```text
AppException: Invalid CliSurface: wrong value type for field "commands.target"
              - should be "str" instead of value "1" of type "int"
```

A missing `[cli]` table, a blank name, duplicate command names and a target that
cannot be imported are rejected the same way.

## Loading from a mapping

`CliSurface.load` also accepts an already-parsed mapping, for a test or an
application with its own config loader. Loading and building are separate steps,
so a configuration can be validated without building the app:

```python
from rn_forge.cli import CliApp, CliSurface

surface = CliSurface.load({"name": "demo", "commands": [...]})   # validates
app = CliApp.from_surface(surface)                                # builds
```

## Building the app in code

When a table is not enough, construct `CliApp` directly, or use a plain
`typer.Typer` and wrap it in [`run`](cli.md#exit-codes) to get the same
exit-code handling.
