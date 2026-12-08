"""Give an apply verb's ``--force`` and ``--force-all`` flags and the prompt."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from pathlib import Path

from rn_forge.commons import generation
from rn_forge.commons.exceptions import AppException
from rn_forge.commons.generation import Action, ApprovalError, Change, Plan
from rn_forge.commons.runtime.console import console

__all__ = ["approve_blocking"]


def approve_blocking(
    root: Path,
    planned: Plan,
    *,
    force: Iterable[str] = (),
    force_all: bool = False,
    ask: bool = False,
) -> Plan:
    """Approve or decline the blocking changes of *planned* for an apply verb.

    Args:
        root: The directory the plan's paths are relative to; used to show a diff.
        planned: The plan to resolve.
        force: Paths or keys of blocking changes to approve (``--force``).
        force_all: Approve every blocking change (``--force-all``) and print an
            ``Overwriting <path> (<action>)`` line for each one approved. Never
            asks, even with *ask*.
        ask: Ask about each remaining blocking change at the terminal. The
            answers are ``y``, ``n``, ``a`` (approve this and every remaining
            change) and ``d`` (show the diff, then ask again); an empty answer
            approves a missing file and declines any other change.

    Returns:
        A new plan. Without *force*, *force_all* or *ask*, blocking changes stay
        blocking.

    Raises:
        AppException: A *force* name does not name a blocking change; the message
            starts with ``--force``.
    """
    decide = _asker(root) if ask and not force_all else None
    try:
        result = generation.approve(
            planned, names=force, every=force_all, decide=decide
        )
    except ApprovalError as error:
        # AppException formats its message, so literal braces must be doubled.
        wrapped = f"--force {error.message}".replace("{", "{{").replace("}", "}}")
        raise AppException(wrapped) from error

    if force_all:
        for before, after in zip(planned.changes, result.changes, strict=True):
            if before.is_blocking and after.approved:
                console.info(
                    "Overwriting {} ({})", console.escape(after.path), after.action
                )
    return result


def _asker(root: Path) -> Callable[[Change], bool]:
    everything = False

    def decide(change: Change) -> bool:
        nonlocal everything
        if everything:
            return True
        missing = change.action is Action.MISSING
        choices = "Y/n/a/d" if missing else "y/N/a/d"
        text = console.escape(f"Overwrite {change.path} ({change.action})? [{choices}]")
        while True:
            answer = console.prompt(text).strip().lower()
            if answer == "":
                return missing
            if answer == "y":
                return True
            if answer == "n":
                return False
            if answer == "a":
                everything = True
                return True
            if answer == "d":
                console.diff(generation.diff(root, change), title=change.path)
            else:
                console.info(
                    "{} is not one of y, n, a, d", console.escape(repr(answer))
                )

    return decide
