"""Give an apply verb's ``--force`` and ``--force-all`` flags and the prompt."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from pathlib import Path

from rn_forge.commons import generation
from rn_forge.commons.exceptions import AppException
from rn_forge.commons.generation import (
    Action,
    ApprovalError,
    ArtifactKind,
    Change,
    Plan,
    StateEntry,
)
from rn_forge.commons.runtime.console import console

__all__ = ["approve_blocking"]


def approve_blocking(
    root: Path,
    planned: Plan,
    *,
    force: Iterable[str] = (),
    force_all: bool = False,
    ask: bool = False,
    entries: Mapping[str, StateEntry] | None = None,
) -> Plan:
    """Approve or decline the blocking changes of *planned* for an apply verb.

    Args:
        root: The directory the plan's paths are relative to; used to show a diff.
        planned: The plan to resolve.
        force: Paths or keys of blocking changes to approve (``--force``).
        force_all: Approve every blocking change (``--force-all``) and print a
            ``<verb> <path> (<action>)`` line for each one approved, where the
            verb is ``Overwriting``, ``Deleting``, ``Removing the block from``
            or ``Removing the owned keys from`` by the change's intent. Never
            asks, even with *ask*.
        ask: Ask about each remaining blocking change at the terminal. The
            answers are ``y``, ``n``, ``a`` (approve this and every remaining
            change) and ``d`` (show the diff, then ask again); an empty answer
            approves a missing file and declines any other change. The prompt
            reads ``Overwrite``, ``Delete``, ``Remove the block from`` or
            ``Remove the owned keys from`` by the change's intent; ``d`` says
            so when there is no diff to show.
        entries: The state entries the plan was built from; passed to the diff
            so a keys artifact shows the keys it drops.

    Returns:
        A new plan. Without *force*, *force_all* or *ask*, blocking changes stay
        blocking.

    Raises:
        AppException: A *force* name does not name a blocking change; the message
            starts with ``--force``.
    """
    decide = _asker(root, entries) if ask and not force_all else None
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
                    "{} {} ({})",
                    _wording(after)[1],
                    console.escape(after.path),
                    after.action,
                )
    return result


def _wording(change: Change) -> tuple[str, str]:
    """Return the prompt verb and the ``--force-all`` verb for *change*."""
    if change.intent is Action.DELETE:
        return "Delete", "Deleting"
    if change.intent is Action.REMOVE:
        if change.kind is ArtifactKind.BLOCK:
            return "Remove the block from", "Removing the block from"
        if change.kind is ArtifactKind.KEYS:
            return "Remove the owned keys from", "Removing the owned keys from"
    return "Overwrite", "Overwriting"


def _asker(
    root: Path, entries: Mapping[str, StateEntry] | None
) -> Callable[[Change], bool]:
    everything = False

    def decide(change: Change) -> bool:
        nonlocal everything
        if everything:
            return True
        missing = change.action is Action.MISSING
        choices = "Y/n/a/d" if missing else "y/N/a/d"
        verb = _wording(change)[0]
        text = console.escape(f"{verb} {change.path} ({change.action})? [{choices}]")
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
                text_diff = generation.diff(root, change, entries=entries)
                if text_diff:
                    console.diff(text_diff, title=change.path)
                else:
                    console.info("No diff to show for {}", console.escape(change.path))
            else:
                console.info(
                    "{} is not one of y, n, a, d", console.escape(repr(answer))
                )

    return decide
