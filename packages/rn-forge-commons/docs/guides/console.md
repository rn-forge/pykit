# Console output

`AppConsole` is a thin facade over `rich.console.Console` with four output
modes:

```python
from rn_forge.commons import console, OutputMode

console.info("Starting {}", "job")
console.success("Done in {}s", 1.2)
console.table("name", "status", rows=[("alpha", "ok"), ("beta", "failed")])
```

## The quiet/JSON tri-mode pattern

A CLI typically needs three output personalities: normal (styled,
human-readable), `--quiet` (suppress everything but an optional one-line
summary), and `--json` (machine-readable only). Model that by switching
`console`'s mode instead of writing separate code paths:

```python
from rn_forge.commons import console, OutputMode

def run(*, quiet: bool = False, json_output: bool = False) -> None:
    if json_output:
        console.set_mode(OutputMode.JSON)
    elif quiet:
        console.set_mode(OutputMode.QUIET)

    result = do_work()

    # One call, three behaviours:
    # - RICH:  prints `result` as Rich would (a Table, a str, ...)
    # - QUIET: prints only quiet_text, or nothing
    # - JSON:  serializes `result` via JsonUtils.serialize
    console.emit(result, quiet_text="ok")
```

`table()` follows the same pattern — it renders a Rich table normally, and emits
`[{column: cell, ...}, ...]` in JSON mode, so call sites never need an
`if json: ...` branch:

```python
console.table("name", "status", rows=rows)
```

`warning()`/`error()` always go to stderr; `fail()` calls `error()` then raises
`SystemExit` — no Typer dependency, so it works the same from a plain script as
from a Typer command. The Typer-specific layer built on top of this one is
`rn-forge-cli`.

The underlying `rich.console.Console` is always reachable via `console.rich` for
anything this facade doesn't cover — a `Progress` bar, a `Live` display, or a
custom renderable.

## Styles

Every console defines seven named styles, usable in markup and as `style=`:
`success` (bold green), `warning` (yellow), `error` (bold red), `muted` (dim),
`highlight` (bold cyan), `path` (cyan) and `cmd` (bold). `success`, `detail`,
`warning` and `error` use `success`, `muted`, `warning` and `error`.

`AppConsole(theme=Theme({...}))` overlays the given styles on these defaults, so
a theme restyles only the names it defines. `DEFAULT_THEME` is exported from
`rn_forge.commons.runtime.console`.

```python
console.info("Wrote [path]{}[/path]", console.escape(path))
```

In `RICH` mode on a UTF-8 terminal, `success`, `warning` and `error` lines start
with `✓`, `!` and `✗`. In any other mode or encoding the message prints alone.

## Panels and key/value lists

`panel` prints a message inside a box, and `kv` prints a mapping as an aligned
list:

```python
console.panel("Deploy [highlight]{}[/highlight] finished", name, title="Done")
console.kv({"name": "alpha", "status": "ok"}, title="Summary")
```

`panel` interprets markup like `info`, so pass untrusted text through
`console.escape`. `kv` prints keys and values as literal text. Like `table`,
`kv` is silent in `QUIET` mode and, in `JSON` mode, emits the mapping as a JSON
object (without the title); `panel` prints nothing in either mode.

## Colour

In `RICH` mode, colour is off when the `NO_COLOR` environment variable is set to
a non-empty value. The mode stays `RICH`; only colour is dropped.

## Printing untrusted text

The message methods (`success`, `info`, `detail`, `warning`, `error`) interpret
Rich markup, so text such as `[bold]` in a path or in subprocess output is
consumed as a tag, and an unmatched `[/bold]` raises. Pass untrusted text
through `console.escape` as a `{}` argument:

```python
console.info("Wrote {}", console.escape(path))
```

Keep it out of the message itself: the message goes through `str.format`, so
only an argument is safe.

## Choosing from a list

`select` asks the user to pick one option and returns its `value`:

```python
from rn_forge.commons.runtime.console import Choice, console

env = console.select(
    "Deploy to",
    [Choice("staging", "the shared test environment"), Choice("production")],
    default="staging",
)
```

At a terminal with the `prompts` extra installed, it is an arrow-key menu;
otherwise it prints a numbered list and accepts a number or a value. It ignores
the output mode.

## Where the mode comes from in a CLI

Nothing in this package sets the mode for you — it is a plain facade, usable
from a script, a Django management command, a worker or a test. In an `rn-forge`
command-line application, `rn-forge-cli` drives it: its `--quiet` and `--json`
flags call `set_mode` before the command body runs, so a command just calls
`console.emit(...)` and gets the right personality.
