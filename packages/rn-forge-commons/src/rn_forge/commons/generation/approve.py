"""Approve or decline the blocking changes of a plan."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import replace
from typing import Any

from rn_forge.commons.exceptions import AppException
from rn_forge.commons.generation.artifacts import BLOCKING_ACTIONS, Action, Change, Plan

__all__ = ["ApprovalError", "approve"]


class ApprovalError(AppException):
    """A name given to :func:`approve` does not name a blocking change.

    Attributes:
        name: The offending value.
    """

    name: str

    def __init__(self, name: str, message: str, *message_args: Any) -> None:
        super().__init__(message, name, *message_args)
        self.name = name


def approve(
    planned: Plan,
    *,
    names: Iterable[str] = (),
    every: bool = False,
    decide: Callable[[Change], bool] | None = None,
) -> Plan:
    """Return *planned* with its blocking changes approved or declined.

    Inputs apply in order. A blocking change is one whose action is in
    :data:`BLOCKING_ACTIONS`; an unapproved one has not been approved yet.
    Nothing is re-classified.

    Args:
        planned: The plan to resolve.
        names: Each names a reported change by path or key; every blocking
            change it matches becomes approved.
        every: Approve every blocking change still unapproved; *decide* is not
            called.
        decide: Called once for each blocking change still unapproved, in plan
            order. ``True`` approves it; ``False`` declines it, setting its
            action to :attr:`Action.KEEP`.

    Returns:
        A new plan. With no inputs, blocking changes stay blocking.

    Raises:
        ApprovalError: A name matches no reported change, or matches only
            changes that are not blocking.

    Example::

        resolved = approve(planned, names=["Taskfile.yml"])
        resolved = approve(resolved, decide=lambda change: ask(change.path))
    """
    changes = list(planned.changes)
    pending = {
        index
        for index, item in enumerate(changes)
        if item.action in BLOCKING_ACTIONS and not item.approved
    }

    for name in names:
        matches = [i for i, c in enumerate(changes) if name in (c.path, c.key)]
        if not matches:
            raise ApprovalError(
                name,
                "{!r} does not name a reported change — reported: {}",
                ", ".join(c.path for c in changes),
            )
        blocking = [i for i in matches if changes[i].action in BLOCKING_ACTIONS]
        if not blocking:
            raise ApprovalError(
                name,
                "{!r} is not a blocking change ({}) — blocking: {}",
                changes[matches[0]].action,
                ", ".join(c.path for c in changes if c.action in BLOCKING_ACTIONS),
            )
        for index in blocking:
            if index in pending:
                changes[index] = replace(changes[index], approved=True)
                pending.discard(index)

    if every:
        for index in sorted(pending):
            changes[index] = replace(changes[index], approved=True)
    elif decide is not None:
        for index in sorted(pending):
            if decide(changes[index]):
                changes[index] = replace(changes[index], approved=True)
            else:
                changes[index] = replace(changes[index], action=Action.KEEP)

    return Plan(tuple(changes))
