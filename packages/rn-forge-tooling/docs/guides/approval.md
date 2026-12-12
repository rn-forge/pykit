# Approving blocking changes

A plan from `rn-forge-commons`' generation engine can hold blocking changes: a
file with a hand edit (`drift`), one the generator never wrote (`conflict`) or
one that has gone (`missing`). `approve_blocking` is the shared half of an apply
verb that lets the user resolve them. It calls `rn-forge-commons`' `approve` and
adds the flag wording, the `--force-all` lines and the prompt.

## Declaring the flags

The verb declares `--force` (repeatable) and `--force-all` with the markers from
`rn-forge-cli`, decides whether it may ask, and hands all three to
`approve_blocking`:

```python
import sys
from pathlib import Path
from typing import Annotated

from rn_forge.cli import DryRunOption, JsonOption, Option
from rn_forge.commons import generation
from rn_forge.tooling.cli.approval import approve_blocking


def apply(
    force: Annotated[list[str] | None, Option("--force")] = None,
    force_all: Annotated[bool, Option("--force-all")] = False,
    dry_run: DryRunOption = False,
    json_output: JsonOption = False,
) -> None:
    root = Path.cwd()
    entries = store.load()  # the state entries the tool gave `plan`
    planned = build_plan(root, entries)  # the tool's own plan
    ask = sys.stdin.isatty() and not json_output and not dry_run
    planned = approve_blocking(
        root,
        planned,
        force=force or (),
        force_all=force_all,
        ask=ask,
        entries=entries,
    )
    planned.check()
    generation.apply(root, planned)
```

`planned.check()` still raises when a blocking change is left unapproved, so a
run without a terminal and without a flag stops there.

## What each input does

- `--force <name>` approves the blocking changes whose path or key is `<name>`.
  A name that matches no change, or only changes that do not block, raises an
  `AppException` whose message starts with `--force`.
- `--force-all` approves every blocking change and prints
  `Overwriting <path> (<action>)` for each one approved, `--force` names
  included. A deletion prints `Deleting`, a block removal
  `Removing the block from` and a keys removal `Removing the owned keys from`.
  It never asks.
- `entries` is the mapping the tool gave `plan`; `d` passes it to the diff so a
  keys artifact shows the keys it drops.
- `ask=True` without `--force-all` asks about each change still blocking.

## The prompt

```text
Overwrite Taskfile.yml (drift)? [y/N/a/d]
```

The first word follows what approving does:

- `Overwrite <path>` for a file written over.
- `Delete <path>` for a file removed.
- `Remove the block from <path>` for a managed block taken out.
- `Remove the owned keys from <path>` for owned keys taken out.

| Answer | Effect |
| -- | -- |
| `y` | Approve this change. |
| `n` | Decline it; it is kept as it is. |
| `a` | Approve this change and every remaining one without asking. |
| `d` | Show the diff, then ask again; a change with nothing to diff says so. |
| Enter | The default: approve a `missing` file (`[Y/n/a/d]`), else decline. |

Any other answer is named in a message and the prompt repeats.
