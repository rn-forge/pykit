"""Process runner seam: run external commands through an injectable runner.

Typical usage::

    from rn_forge.commons import CommandRunner, SubprocessRunner

    def branch(runner: CommandRunner) -> str:
        return runner.run(["git", "branch", "--show-current"]).stdout.strip()

    branch(SubprocessRunner())
"""

from __future__ import annotations

import logging
import shutil
import subprocess
import time
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, Protocol

from rn_forge.commons.logging import AppLogger
from rn_forge.commons.runtime._argv import redact_argv, redact_output

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

__all__ = ["NOT_FOUND", "CommandResult", "CommandRunner", "SubprocessRunner"]

NOT_FOUND: Final = 127
"""Return code reported when a command cannot be started."""

_LOGGER = AppLogger.get_logger("rn_forge.process")
_STDERR_BYTES: Final = 2048


def _log_complete(
    args: Sequence[str], exit_code: int, started: float, stderr: str = ""
) -> None:
    if not _LOGGER.isEnabledFor(logging.DEBUG):
        return
    fields: dict[str, object] = {
        "command": redact_argv(args),
        "exit_code": exit_code,
        "duration_ms": round((time.perf_counter() - started) * 1000, 3),
    }
    if exit_code != 0 and stderr:
        # Redacted before the cut, which could split a secret from its name.
        tail = redact_output(stderr, args).encode()[-_STDERR_BYTES:]
        fields["stderr"] = tail.decode(errors="ignore")
    _LOGGER.debug("process.complete", extra=fields)


@dataclass(frozen=True)
class CommandResult:
    """Outcome of a captured command.

    Attributes:
        returncode: The exit code, or `NOT_FOUND` when the command could not
            be started.
        stdout: Captured standard output.
        stderr: Captured standard error, or the start-up error message.
    """

    returncode: int
    stdout: str = ""
    stderr: str = ""

    @property
    def ok(self) -> bool:
        """Whether the command exited with code 0."""
        return self.returncode == 0


class CommandRunner(Protocol):
    """Runs external commands; inject it instead of calling `subprocess`."""

    def run(self, args: Sequence[str], *, cwd: Path | None = None) -> CommandResult:
        """Run a command and capture its output.

        Args:
            args: The command and its arguments, never interpreted by a shell.
            cwd: Working directory for the command.

        Returns:
            The result; it does not raise on a non-zero exit.
        """
        ...

    def stream(self, args: Sequence[str], *, cwd: Path | None = None) -> int:
        """Run a command with its output passed through to the caller.

        Args:
            args: The command and its arguments, never interpreted by a shell.
            cwd: Working directory for the command.

        Returns:
            The exit code, or `NOT_FOUND` when the command could not be started.
        """
        ...

    def which(self, name: str) -> bool:
        """Report whether an executable is available on the search path.

        Args:
            name: The executable name.

        Returns:
            True when the executable is found.
        """
        ...


class SubprocessRunner:
    """A `CommandRunner` that starts real processes.

    `run` and `stream` log one `DEBUG` record, `process.complete`, on the
    `rn_forge.process` logger, with the fields `command`, `exit_code` and
    `duration_ms`. A failed `run` adds `stderr`, the last 2048 bytes of it.
    Secrets in `command` and `stderr` are redacted.
    """

    def run(self, args: Sequence[str], *, cwd: Path | None = None) -> CommandResult:
        """Run a command and capture its output.

        Args:
            args: The command and its arguments, never interpreted by a shell.
            cwd: Working directory for the command.

        Returns:
            The result, with `NOT_FOUND` as the code and the error message as
            `stderr` when the command cannot be started. Undecodable output
            bytes are replaced.
        """
        started = time.perf_counter()
        try:
            done = subprocess.run(  # noqa: S603  # argv list, no shell
                list(args),
                capture_output=True,
                text=True,
                errors="replace",
                cwd=cwd,
                check=False,
            )
        except OSError as error:
            _log_complete(args, NOT_FOUND, started, str(error))
            return CommandResult(NOT_FOUND, "", str(error))
        _log_complete(args, done.returncode, started, done.stderr)
        return CommandResult(done.returncode, done.stdout, done.stderr)

    def stream(self, args: Sequence[str], *, cwd: Path | None = None) -> int:
        """Run a command with its output passed through to the caller.

        Args:
            args: The command and its arguments, never interpreted by a shell.
            cwd: Working directory for the command.

        Returns:
            The exit code, or `NOT_FOUND` when the command could not be started.
        """
        started = time.perf_counter()
        try:
            code = subprocess.run(  # noqa: S603  # argv list, no shell
                list(args), cwd=cwd, check=False
            ).returncode
        except OSError:
            code = NOT_FOUND
        _log_complete(args, code, started)
        return code

    def which(self, name: str) -> bool:
        """Report whether an executable is available on the search path.

        Args:
            name: The executable name.

        Returns:
            True when the executable is found.
        """
        return shutil.which(name) is not None
