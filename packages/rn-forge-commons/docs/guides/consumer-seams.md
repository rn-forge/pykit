# Commons seams for consumers

Reach external commands and console output through commons, so tests can replace
the command and untrusted text cannot corrupt the output.

## Running external commands

Take a `CommandRunner` as a parameter and pass `SubprocessRunner()` in
production. `run` captures output and never raises, `stream` shows output live
and returns the exit code, and `which` probes `PATH`. A command that cannot
start reports `NOT_FOUND` (127).

```python
from rn_forge.commons import CommandRunner, SubprocessRunner


def current_branch(runner: CommandRunner) -> str | None:
    result = runner.run(["git", "branch", "--show-current"])
    return result.stdout.strip() if result.ok else None


current_branch(SubprocessRunner())
```

Arguments are an argv list and never pass through a shell.

## Faking commands in tests

`FakeRunner` from `rn_forge.commons.testing` returns scripted results by argv
prefix, and the longest matching prefix wins. `calls` records each argv as a
tuple, an unscripted command returns `NOT_FOUND`, and `which` is true only for
names in `tools`.

```python
from rn_forge.commons import CommandResult
from rn_forge.commons.testing import FakeRunner


def test_current_branch():
    runner = FakeRunner({("git", "branch"): CommandResult(0, "main\n")})
    assert current_branch(runner) == "main"
    assert runner.calls == [("git", "branch", "--show-current")]
```

## Runner or Process

Use the runner for new code and wherever a test must replace the command. Use
`Process.execute` when a raising call or its `Process` record (name, log lines,
`timeout` and `env` pass-through) is wanted. Both stay; see
[Processes and Tasks](processes-and-tasks.md).

## Printing untrusted text

Message methods interpret Rich markup, so pass untrusted text as an escaped
argument:

```python
from rn_forge.commons import console

text = "[/bold] from a subprocess"
console.info("{}", console.escape(text))
```

[Console](console.md#printing-untrusted-text) has the detail.

## Why not import rich or subprocess

kiln intends to forbid a consumer's direct imports of libraries commons wraps,
such as `rich` and `subprocess`, recorded as the kiln idea
`forbid-commons-wrapped-libraries`. Commons closes the gaps first, which is what
the runner and `console.escape` are for.
