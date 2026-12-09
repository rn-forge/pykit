"""Tests for rn_forge.commons.generation.approve."""

from __future__ import annotations

import sys

import pytest
from rn_forge.commons.exceptions import AppException
from rn_forge.commons.generation import (
    Action,
    ApprovalError,
    ArtifactKind,
    Change,
    Plan,
    approve,
)


def change(path, action, key=None):
    return Change(key=key or path, path=path, kind=ArtifactKind.MANAGED, action=action)


def blocking_plan():
    return Plan(
        (
            change("a.txt", Action.DRIFT),
            change("b.txt", Action.CONFLICT),
            change("c.txt", Action.MISSING),
        )
    )


def forbidden(_change):
    pytest.fail("decide must not be called")


def test_approve_decide_approves_and_declines():
    calls = []
    answers = iter([True, False, True])

    def decide(item):
        calls.append(item)
        return next(answers)

    original = blocking_plan()
    result = approve(original, decide=decide)

    assert calls == list(original.changes)
    first, second, third = result.changes
    assert first.approved
    assert second.action is Action.KEEP
    assert third.approved
    result.check()


def test_approve_names_by_path_and_by_key():
    planned = Plan(
        (
            change("a.txt", Action.DRIFT),
            change(".gitignore", Action.CONFLICT, key=".gitignore#rn-forge kiln"),
        )
    )

    result = approve(
        planned, names=["a.txt", ".gitignore#rn-forge kiln"], decide=forbidden
    )

    assert all(item.approved for item in result.changes)


def test_approve_unknown_name_is_refused():
    with pytest.raises(ApprovalError) as raised:
        approve(blocking_plan(), names=["nope"])

    exc = raised.value
    assert exc.name == "nope"
    assert exc.message.startswith("'nope' does not name a reported change — reported:")
    for path in ("a.txt", "b.txt", "c.txt"):
        assert path in exc.message
    assert "--force" not in exc.message


def test_approve_non_blocking_name_is_refused():
    planned = Plan((change("a.txt", Action.UNCHANGED), change("b.txt", Action.DRIFT)))

    with pytest.raises(ApprovalError) as raised:
        approve(planned, names=["a.txt"])

    assert raised.value.message.startswith(
        "'a.txt' is not a blocking change (unchanged) — blocking:"
    )


def test_approve_every_approves_each_blocking_change():
    planned = Plan((*blocking_plan().changes, change("d.txt", Action.UNCHANGED)))

    result = approve(planned, every=True, decide=forbidden)

    assert [item.approved for item in result.changes] == [True, True, True, False]
    assert result.changes[3].action is Action.UNCHANGED


def test_approve_without_inputs_leaves_blocking_changes():
    planned = blocking_plan()

    result = approve(planned)

    assert result.changes == planned.changes
    with pytest.raises(AppException):
        result.check()


def test_approve_never_reclassifies(monkeypatch):
    def refuse(*_args, **_kwargs):
        pytest.fail("approve must not re-classify")

    module = sys.modules["rn_forge.commons.generation.plan"]
    monkeypatch.setattr(module, "classify", refuse)
    monkeypatch.setattr(module, "plan", refuse)
    monkeypatch.setattr("rn_forge.commons.generation.plan", refuse)

    result = approve(blocking_plan(), every=True)

    result.check()


def test_approve_prints_nothing(capsys):
    planned = blocking_plan()

    approve(planned, names=["a.txt"], decide=lambda _c: True)

    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == ""
