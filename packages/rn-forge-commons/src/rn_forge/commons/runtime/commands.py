"""Process runner seam: run external commands through an injectable runner.

Typical usage::

    from rn_forge.commons import CommandRunner, SubprocessRunner

    def branch(runner: CommandRunner) -> str:
        return runner.run(["git", "branch", "--show-current"]).stdout.strip()

    branch(SubprocessRunner())
"""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, Protocol

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

__all__ = ["NOT_FOUND", "CommandResult", "CommandRunner", "SubprocessRunner"]

NOT_FOUND: Final = 127
"""Return code reported when a command cannot be started."""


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
    """A `CommandRunner` that starts real processes."""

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
            return CommandResult(NOT_FOUND, "", str(error))
        return CommandResult(done.returncode, done.stdout, done.stderr)

    def stream(self, args: Sequence[str], *, cwd: Path | None = None) -> int:
        """Run a command with its output passed through to the caller.

        Args:
            args: The command and its arguments, never interpreted by a shell.
            cwd: Working directory for the command.

        Returns:
            The exit code, or `NOT_FOUND` when the command could not be started.
        """
        try:
            return subprocess.run(  # noqa: S603  # argv list, no shell
                list(args), cwd=cwd, check=False
            ).returncode
        except OSError:
            return NOT_FOUND

    def which(self, name: str) -> bool:
        """Report whether an executable is available on the search path.

        Args:
            name: The executable name.

        Returns:
            True when the executable is found.
        """
        return shutil.which(name) is not None
