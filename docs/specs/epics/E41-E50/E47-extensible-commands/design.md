# E47 — Command extension design

|  |  |
| -- | -- |
| **Epic** | [E47](index.md) |
| **Settled by** | [F47.1](F47.1-command-extensions.md) |
| **Depends on** | [ADR-0001](../../../../adr/ADR-0001.md), [ADR-0002](../../../../adr/ADR-0002.md) |

How a tool adds its own flags and behaviour to a command a library gives it, at
any level, without knowing Typer. The owner agreed the approach on 2026-12-09:
the libraries exist so that tools do not implement the same thing differently
and do not carry the same boilerplate, and they must not stop a tool doing what
is its own.

[Back to E47](index.md)

## Problem

A tool owns the commands it declares in `[[cli.commands]]`, and since E38 and
E44 it writes them with `Option` and `Argument` markers and `CliOptions.current`
instead of Typer. It owns nothing the libraries build for it:

- **The root.** `CliApp.__init__` builds the root callback with the standard
  options. A tool cannot add a global flag or run its own setup per
  invocation.
- **Groups.** `CliGroup` has no callback, and its `callback` does not translate
  markers, so a group cannot take options without Typer.
- **Library commands.** Each lifecycle verb in `rn_forge.tooling.cli.lifecycle`
  is a private closure with a fixed Typer signature. A tool can pick which
  verbs appear and the group's name, nothing else. To add a flag to
  `self install` it would have to switch the verb off and rewrite it, which is
  the duplication the libraries are there to stop.

The next requirement may be any flag at any of these levels, so the answer is
one mechanism, not a flag.

## The mechanism

**Extension.** A plain function a tool writes. Its keyword parameters carry
`Option` markers and become extra options of the command it extends. It may take
one parameter annotated `BaseCommand`, the command it extends:

```python
from typing import Annotated

from rn_forge.cli import BaseCommand, Option


def install(
    base: BaseCommand,
    source: Annotated[str | None, Option("--source", help="Where from.")] = None,
) -> None:
    """Install, then record where the tool's files come from."""
    result = base()          # the library's behaviour, with the parsed base flags
    if source:
        record_source(source)
```

- **Without a `BaseCommand` parameter,** the base runs, its result is rendered,
  then the extension runs. The extension runs only when the base returned and
  its renderer gave no non-zero exit code. Its return value is not used.
- **With one,** the extension decides: call `base()` before, after or around its
  own work, call `base(force=True)` to change a base input, read
  `base.params`, or not call it at all. Calling it returns the base's result
  unrendered. `base(...)` takes only the base's own parameter names; any other
  name raises `AppException` naming it.
- **What a tool cannot do** is remove or change the base's own flags, or print
  another kind of result. A library verb therefore takes the same flags and
  prints the same kind of result in every tool. An extension may leave
  `base()` uncalled; what the command then does is the tool's, and the base's
  flags are still accepted.

**Around a verb, and inside it.** An extension works around its base. It cannot
run between a verb's confirmation and its action, and after `uninstall` the
tool's own environment is gone, so code not yet imported cannot run. A step that
belongs inside a verb is a `ToolProduct` hook, as `preflight`, `build`,
`migrate` and `checks` already are. F47.2 adds `teardown`, which `uninstall`
calls after the confirmation and before anything is removed. An extension hands
a flag's value to a hook by calling `CliState.put` before `base()`.

**Composition.** `rn_forge.cli.extend(base, extension)` returns one command
whose options are the base's followed by the extension's. It builds the
signature the way `translate` already does for markers, so Typer sees an
ordinary function. It refuses, when the app is built, an extension parameter
whose name or flag the base already uses, a positional `Argument` on an
extension, more than one `BaseCommand` parameter, and a `BaseCommand` parameter
on a root or group extension. The base's help text is kept.

**Result and output.** A library command separates what it does from what it
prints: it returns a result, and a renderer it declares with `@renders(render)`
prints that result in text or `--json`. `render(result)` may return an exit
code; a non-zero one becomes the command's exit code after printing. A command
that reports failure through its result, as `doctor` does through its findings,
returns the result instead of raising.

- Without `BaseCommand`, the result is rendered straight after the base, so what
  the extension prints follows it.
- With `BaseCommand`, rendering happens once, after the extension returns: the
  extension's return value when it returns one, otherwise the result of its
  last `base()` call, and nothing when it neither called `base()` nor returned
  a value. The return value must be of the type the base returns; when the
  base ran, another type raises `AppException` naming the extension.

A plain tool command has no renderer and prints as it does today. So `--json`
stays one document on stdout however a command is extended.

**Levels.** Every level takes an extension, declared where the level is
declared:

| Level | Base | `BaseCommand` | Declared as |
| -- | -- | -- | -- |
| Root | the standard root setup: logging, output mode, `CliOptions`; it always runs first | no | `[cli] extend` |
| A declared group | the group's own callback when it has one (a group built as a `CliApp` has the standard one), otherwise nothing | no | `[[cli.commands]] extend` |
| A declared command | its target | yes | `[[cli.commands]] extend` |
| The lifecycle group | nothing to run | no | `[lifecycle] extend` |
| A lifecycle verb | the verb | yes | `[lifecycle.commands.<verb>] extend` |

For a group the target object is not changed: the composed callback is handed to
Typer's `add_typer(callback=...)`, which Typer uses ahead of the group's own.

A tool adds a command of its own under the lifecycle group with
`[lifecycle.commands.<name>] target`, for a name that is not a verb. Code that
builds an app without a declaration passes `CliApp(..., extend=...)` for the
root, calls `extend` directly for a command, and uses `CliGroup.callback` with
markers for a group; `callback` takes markers the way its `command` does.

**Values across levels.** An option given at the root or a group is read by the
commands below it. `CliState.put(value)` stores a value of the tool's own type
for the running invocation, and `CliState.get(MyType)` returns it, or `None`.
Like `CliOptions.current`, both raise `RuntimeError` outside a running command.
`CliOptions` keeps the standard flags; `CliState` holds everything a tool
declares. `CliState` keeps its values in Click's `ctx.meta`, the dictionary
Click shares between nested contexts, under one key of this package's; the root
`ctx.obj` stays the `CliOptions`.

## Where each part lives

- **`rn-forge-cli`** ([F47.1](F47.1-command-extensions.md)): `BaseCommand`,
  `extend`, `renders`, `CliState`, marker translation on group callbacks, the
  `extend` argument of `CliApp`, and the `extend` keys in `[cli]`. It names no
  verb (ADR-0002, rule 3).
- **`rn-forge-tooling`** ([F47.2](F47.2-extensible-lifecycle-verbs.md)): the
  lifecycle verbs rebuilt as rendered library commands, the
  `[lifecycle] extend` and `[lifecycle.commands]` keys, composed with F47.1's
  `extend`, and `ToolProduct.teardown`.

Nothing here wraps a second library: Typer has no extension point for adding
parameters to a command another package defined, and composing the signature is
the mechanism `translate` already uses (ADR-0001, rule 2).

## Consequences

- The parameter names of an extensible library command and the type it returns
  are public API, because `base(force=True)` and an extension's return value
  depend on them. Renaming one is a breaking change.
- An option the library later adds to a verb fails the build of any tool whose
  extension already uses that name or flag. Failing at build is intended; such
  an addition is recorded as breaking in the release notes.
- A tool whose declaration is generated can declare an extension once its
  generator carries the new keys through and pins the releases that read them;
  that work is outside this repository.

## Declaration

```toml
[cli]
name = "golden-tool"
extend = "golden_tool.cli:root"            # global options and per-run setup

[[cli.commands]]
name = "report"
target = "some_library.cli:report"         # a command another package provides
extend = "golden_tool.cli:report"          # the tool's flags on it

[lifecycle]
product = "golden_tool.product:PRODUCT"
extend = "golden_tool.cli:self_group"      # options on `self` itself

[lifecycle.commands.install]
extend = "golden_tool.cli:install"         # the tool's flags on `self install`

[lifecycle.commands.repair]
target = "golden_tool.cli:repair"          # a new `self repair`
```

Every key is optional, and a declaration without them builds the app it builds
today.
