# Tool lifecycle

`rn_forge.tooling.install` gives an installable tool its `install`, `upgrade`,
`uninstall`, `cleanup`, `status` and `doctor` verbs. The tool describes itself
with a `ToolProduct`; this package owns every algorithm around that description.

## The layout under `$RNF_HOME`

The shared layout (`env.sh`, `bin/`, `completions/` and who owns what) is the
contract in [the rn-forge home](home.md). What this package keeps under
`<product>/`:

```text
$RNF_HOME/
  golden-tool/
    versions/1.0.0/             one directory per installed version
    current -> versions/1.0.0   swapped atomically
    state.json                  version, ref, commit, schema_version
    .lock/                      held by every verb that writes
```

`ToolHome` holds these paths. Links point *through* `current`, so an upgrade
changes what they resolve to without touching them.

## Describing a product

Every member except the name and version has a default:

```python
from rn_forge.tooling.install import ToolProduct

PRODUCT = ToolProduct(name="golden-tool", version=__version__, repo="rn-forge/golden-tool")
```

Override only what the tool needs:

```python
from collections.abc import Sequence

from rn_forge.commons.findings import Finding, Severity
from rn_forge.tooling.install import Check, Link, ToolHome, ToolProduct


def config_readable(home: ToolHome) -> list[Finding]:
    return [Finding("golden.config", Severity.INFO, "config is readable")]


class GoldenTool(ToolProduct):
    def artifacts(self) -> Sequence[Link]:
        return (Link("bin/golden-tool", "bin/golden-tool"),)

    def checks(self) -> Sequence[Check]:
        return (config_readable,)


PRODUCT = GoldenTool(name="golden-tool", version=__version__, repo="rn-forge/golden-tool")
```

| Member | Default | Override to |
| -- | -- | -- |
| `release_source` | `GitHubReleases(repo)` | publish somewhere else, or verify a checksum asset |
| `state_schema_version` | `1` | have `doctor` report an install recorded under an older schema |
| `artifacts()` | nothing | put links on `PATH` |
| `checks()` | none | add product rows to `doctor` |
| `preflight()` | nothing | refuse an install before it writes anything |
| `build(release_root, version_dir)` | copy the tree | build an environment in place |
| `migrate(frm, to)` | nothing | move state between versions |
| `teardown()` | nothing | remove what the tool keeps outside its home |

`uninstall` calls `teardown()` after the confirmation and before it removes any
link or directory. Raise `AppException` from it to refuse the uninstall; nothing
is removed. For example, a tool that keeps a file under `~/.config/golden-tool`:

```python
class GoldenTool(ToolProduct):
    def teardown(self) -> None:
        (Path.home() / ".config" / "golden-tool" / "token").unlink(missing_ok=True)
```

This is a hook and not an extension because an extension runs before the verb's
confirmation or after its action, never between, and after `uninstall` the
tool's own environment is gone.

Return an `info` finding from a passing check rather than nothing, so `doctor`
shows that the check ran.

## Installing on a new machine

You need `uv` on `PATH`. For a tool whose lifecycle verbs live under `self`, the
default (see
[Exposing the verbs on a command line](#exposing-the-verbs-on-a-command-line)),
bootstrap it with:

```sh
uvx --from "git+https://github.com/<org>/<tool>@<ref>" <tool> self install --ref <ref>
source "$RNF_HOME/env.sh"
```

`uvx` runs the tool once from its repository, and the tool's own `install`
builds the tool home. `--ref` is described in
[Installing a branch, tag or commit](#installing-a-branch-tag-or-commit).

`--force` reinstalls the active version but cannot reinstall the version the
tool is running from; the bootstrap command above does that from outside.

After that, `<tool> self upgrade`, `self status` and `self doctor` manage the
install.

`uv tool install` and `uv add` are not supported routes. `uv tool install`
installs a wheel and writes console-script shims but runs none of the package's
code, because a wheel has no post-install hook. So there is no tool home, no
`state.json`, no `current` link for version switching, no completions and
nothing for `doctor` to check. `uv add` makes the tool a dependency of another
project, which is the route for libraries.

## Installing a branch, tag or commit

`install --ref <ref>` installs the commit a branch, tag or commit SHA of the
product's GitHub repository names, with no release needed. It is exclusive with
`--version` and `--archive`, and the product's source must be a
`GitHubReleases`. The version directory is named for the commit's first 12
characters.

`state.json` records what was asked for and what was installed:

| Key | Holds |
| -- | -- |
| `version` | the package version the build reports, from the built tree's `pyproject.toml`; the target when absent |
| `ref` | the ref as given, or the release tag for a release install |
| `commit` | the 40-character SHA for a ref install, `null` for a release install |
| `schema_version` | the product's state schema version |

A state recorded before `ref` existed reads as a release install whose `ref` is
the release tag.

- `upgrade` re-resolves a ref install's `ref`, and returns `already-current`
  when the commit has not moved. A release install moves to the newest
  release.
- `status` prints `installed: <version> (<ref> @ <commit 12>)` for a ref
  install; its `--json` carries `ref`, `commit` and `package_version`.
- `doctor`'s `install.version-mismatch` compares the running version with
  `state.json`'s `version`, not the directory name.

## Python tools

`PythonTool` is a `ToolProduct` for a tool released as a Python package:

```python
from rn_forge.tooling.install import PythonTool

PRODUCT = PythonTool(name="golden-tool", version=__version__, repo="rn-forge/golden-tool")
```

Its `build` runs `uv tool install` on the release tree with `UV_TOOL_DIR` and
`UV_TOOL_BIN_DIR` inside the version directory, so the console script lands in
`<version>/bin/<name>` and the default `artifacts()` link `bin/<name>` runs it
through `current`. The package must declare a console script named like the
product, and it must be a Typer or Click command. After the install, the build
asks the command for its zsh completion script (`_<NAME>_COMPLETE=source_zsh`,
Click's naming), strips leading blank lines and appends a call to the script's
function so the first `<TAB>` completes. The default `artifacts()` link
`completions/_<name>` beside `bin/<name>`, which puts the script where
[the home](home.md) expects it. A tool that ships its own script declares a
`completions/_<name>` link itself. `uv` must be on `PATH`; without it the
install is refused before anything is written. `uninstall` removes the uv
environment with the version directory.

## What `install` guarantees

`install` runs in the same shape as `rn_forge.commons.generation.apply`:

1. fetch into scratch space and verify the checksum, if the source publishes
   one;
1. set aside an existing directory for the same version, then build the new one;
1. put the links in place, backing up any link already there, and write `env.sh`
   (see [the home](home.md));
1. migrate from the active version, then write `state.json`;
1. swap `current` **last**.

If any step raises, every undo step is attempted in reverse, even if an undo
step fails. An `Exception` is re-raised as an `AppException` with the initiating
failure as its cause. Its message says "rolled back" only when every undo step
succeeded; otherwise it says `recovery is incomplete` and names each failed step
and its error. An interruption such as `KeyboardInterrupt` is re-raised as-is
after recovery, with recovery failures logged at error level.

If restoring a displaced version fails, it survives in a unique transaction
directory under `$RNF_HOME/<product>/.work`, at the reported path. `cleanup`
keeps that directory and warns with its path; later installs leave it alone.
Recover the previous version by hand, then remove the retained directory.
`uninstall` removes the versions, `current`, `state.json` and `.work`, including
retained versions, and keeps the product's own files. For interruptions, the
retained path is logged at error level.

Other verbs:

- `uninstall` and `cleanup` never touch `env.sh`.
- `uninstall` keeps a product's data under `<product>/` and names that path in
  its output.
- `uninstall` does not assume the install ever completed.
- `uninstall` removes a link only if it still points where the install put it.
- A regular file standing where a link should go aborts the install instead of
  being replaced.

## `doctor` in a development checkout

A product that is not installed is a **warning**, not an error. The same
`doctor` runs from a development checkout, where nothing is under `$RNF_HOME`
and nothing is wrong. The product's own checks run either way.

| Code | Severity | Meaning |
| -- | -- | -- |
| `install.not-installed` | warning | no `current` link |
| `install.ok` | info | the install checks found nothing |
| `install.current-broken` | error | `current` points at a missing version |
| `install.version-mismatch` | warning | the running code is not the installed version |
| `install.state-unreadable` | warning | `state.json` is missing or malformed |
| `install.state-schema` | error | state was recorded under another schema version |
| `install.link-missing` / `install.link-broken` | error | an artifact link is absent, foreign or dangling |
| `home.env-missing` | warning | `$RNF_HOME/env.sh` does not exist; any install writes it |
| `home.env-stale` | warning | `env.sh` is at an older schema than this version writes; any install rewrites it |
| `home.not-on-path` | warning | `$RNF_HOME/bin` is not on `PATH`; the message says how to source `env.sh` |

The `home.*` rows are warnings because a development checkout has no hooked-up
home. A foreign `env.sh`, with no schema line, is the user's file and gets no
row. See [the home](home.md).

## Exposing the verbs on a command line

The verbs are declared, not written. Add a `[lifecycle]` table beside the
repository's `[cli]` table, and build the application with `build_tool_app`
instead of `rn-forge-cli`'s own `CliApp.from_config`:

```toml
[cli]
name = "golden-tool"

[lifecycle]
product = "golden_tool.product:PRODUCT"
verbs = ["status", "doctor"]    # optional; default: all six
namespace = "self"              # optional; default: "self"
```

```python
from pathlib import Path

from rn_forge.tooling.cli.lifecycle import build_tool_app

app = build_tool_app(Path(__file__).parent / "cli.toml")
```

| Key | Meaning |
| -- | -- |
| `product` | import path of the `ToolProduct` |
| `verbs` | any of `install`, `upgrade`, `uninstall`, `cleanup`, `status`, `doctor` |
| `namespace` | optional sub-command group the verbs are mounted under; default `self` |
| `commands` | optional `[lifecycle.commands.<name>]` tables that extend a verb or add a command; see below |
| `extend` | optional import path of a function whose options go on the lifecycle group and which runs before any verb; see below |

`build_tool_app` always mounts the verbs as a group under the namespace, `self`
unless declared: `golden-tool self doctor`, the same shape as `uv self update`
or `rustup self update`. They cannot mount at the root.

Only the namespace itself occupies the root, so a `[[cli.commands]]` entry may
share a verb's name (e.g. a root `doctor` next to `self doctor`) but not the
namespace's own name. An unknown verb, a blank or whitespace-containing
namespace, or an unimportable product raises before the application is built.

`build_tool_app` builds the application from `[cli]` with `CliSurface.load` and
`CliApp.from_surface`, then adds the verbs with `CliApp.add_typer`. A repository
that declares `[lifecycle]` depends on `rn-forge-tooling`; one that only needs
`[cli]` uses `CliApp.from_config` and does not.

## Extending a verb

A tool adds its own options to a verb, or a command of its own beside the verbs,
with a `[lifecycle.commands.<name>]` table. Each entry holds exactly one of
`extend` and `target`, an import path to a function:

```toml
[lifecycle.commands.install]
extend = "golden_tool.lifecycle:install"

[lifecycle.commands.repair]
target = "golden_tool.lifecycle:repair"
```

An `extend` function adds options to `self install` and runs after the install
has run and printed its record. It imports nothing from `typer`:

```python
from typing import Annotated

from rn_forge.cli import Option


def install(
    source: Annotated[str | None, Option("--source", help="Where from.")] = None,
) -> None:
    """Record where the tool's files came from."""
    if source:
        record_source(source)
```

To act around the install, take a `BaseCommand`. Calling it runs the install and
returns its `InstallResult`; what the function returns is printed instead:

```python
import dataclasses

from rn_forge.cli import BaseCommand
from rn_forge.tooling.install.lifecycle import InstallResult


def install(base: BaseCommand) -> InstallResult:
    """Install, then add a hint."""
    result = base()
    return dataclasses.replace(result, hint="Run golden-tool self doctor.")
```

A `target` function becomes `self repair`, listed after the verbs, with its
docstring (up to the first `Args:` or `Returns:` line) as its help.

The build raises, naming `[lifecycle.commands.<name>]`, when:

- `target` names a verb, or `extend` names something that is not a verb;
- an entry holds both keys, or neither;
- an entry extends a verb that `verbs` leaves out;
- a path cannot be imported, or does not name a callable.

`[lifecycle] extend` does the same for the group itself: a plain function whose
options become options of `self`, run before the verb, as in
`golden-tool self --flag v status`. It imports nothing from `typer` and cannot
take a `BaseCommand`, since the group has nothing to run. To hand a value to a
verb, store it with `rn_forge.cli.CliState`.

```toml
[lifecycle]
product = "golden_tool.product:PRODUCT"
extend = "golden_tool.lifecycle:group"
```

```python
from typing import Annotated

from rn_forge.cli import Option


def group(
    flag: Annotated[str | None, Option("--flag", help="A group option.")] = None,
) -> None:
    """Record the flag before any verb runs."""
    if flag:
        record_flag(flag)
```

A step that belongs inside `uninstall`, between its confirmation and the
removal, is the product's `teardown`, not an extension.
