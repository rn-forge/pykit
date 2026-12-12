"""Tests for rn_forge.tooling.cli.approval."""

from __future__ import annotations

from pathlib import Path

import pytest
from rn_forge.commons.exceptions import AppException
from rn_forge.commons.generation import (
    Action,
    ApprovalError,
    ArtifactKind,
    Change,
    Plan,
    StateEntry,
)
from rn_forge.commons.runtime.console import OutputMode, console
from rn_forge.tooling.cli.approval import approve_blocking


@pytest.fixture(autouse=True)
def rich_mode():
    mode = console.mode
    console.set_mode(OutputMode.RICH)
    yield
    console.set_mode(mode)


def make_plan() -> Plan:
    return Plan(
        changes=(
            Change("a", "a.txt", ArtifactKind.MANAGED, Action.DRIFT),
            Change("b", "b.txt", ArtifactKind.MANAGED, Action.CONFLICT),
            Change("c", "c.txt", ArtifactKind.MANAGED, Action.MISSING),
        )
    )


def answer_with(monkeypatch, answers):
    prompts: list[str] = []
    queue = list(answers)

    def prompt(msg, **_kwargs):
        prompts.append(msg)
        if not queue:
            pytest.fail("prompted more often than expected")
        return queue.pop(0)

    monkeypatch.setattr(console, "prompt", prompt)
    return prompts


def forbid_prompt(monkeypatch):
    def prompt(*_args, **_kwargs):
        pytest.fail("console.prompt must not be called")

    monkeypatch.setattr(console, "prompt", prompt)


def test_approve_blocking_y_and_n(monkeypatch):
    prompts = answer_with(monkeypatch, ["y", "n", "y"])
    result = approve_blocking(Path("."), make_plan(), ask=True)
    first, second, third = result.changes
    assert first.approved
    assert second.action is Action.KEEP
    assert third.approved
    assert "a.txt" in prompts[0] and "drift" in prompts[0]
    assert "b.txt" in prompts[1] and "conflict" in prompts[1]
    assert "c.txt" in prompts[2] and "missing" in prompts[2]


def test_approve_blocking_a_takes_the_rest(monkeypatch):
    prompts = answer_with(monkeypatch, ["n", "a"])
    result = approve_blocking(Path("."), make_plan(), ask=True)
    first, second, third = result.changes
    assert first.action is Action.KEEP
    assert second.approved and third.approved
    assert len(prompts) == 2


@pytest.mark.parametrize("index", [0, 1])
def test_approve_blocking_enter_declines_a_drift(monkeypatch, index):
    plan = make_plan()
    plan = Plan(changes=(plan.changes[index],))
    prompts = answer_with(monkeypatch, [""])
    result = approve_blocking(Path("."), plan, ask=True)
    assert result.changes[0].action is Action.KEEP
    assert prompts[0].endswith("[y/N/a/d]")


def test_approve_blocking_enter_approves_a_missing_file(monkeypatch):
    plan = Plan(changes=(make_plan().changes[2],))
    prompts = answer_with(monkeypatch, [""])
    result = approve_blocking(Path("."), plan, ask=True)
    assert result.changes[0].approved
    assert prompts[0].endswith("[Y/n/a/d]")


def test_approve_blocking_d_prints_the_diff_and_asks_again(monkeypatch, capsys):
    monkeypatch.setattr(
        "rn_forge.commons.generation.diff",
        lambda root, change, entries=None: "-old\n+new\n",
    )
    plan = Plan(changes=(make_plan().changes[0],))
    prompts = answer_with(monkeypatch, ["d", "y"])
    result = approve_blocking(Path("."), plan, ask=True)
    assert "+new" in capsys.readouterr().out
    assert len(prompts) == 2
    assert result.changes[0].approved


def test_approve_blocking_invalid_answer_asks_again(monkeypatch, capsys):
    plan = Plan(changes=(make_plan().changes[0],))
    prompts = answer_with(monkeypatch, ["x", "y"])
    result = approve_blocking(Path("."), plan, ask=True)
    assert "'x' is not one of y, n, a, d" in capsys.readouterr().out
    assert len(prompts) == 2
    assert result.changes[0].approved


def test_approve_blocking_force_unknown_name_names_the_flag():
    with pytest.raises(AppException) as raised:
        approve_blocking(Path("."), make_plan(), force=["nope"])
    assert raised.value.message.startswith(
        "--force 'nope' does not name a reported change — reported:"
    )
    cause = raised.value.__cause__
    assert isinstance(cause, ApprovalError)
    assert cause.name == "nope"


def test_approve_blocking_force_all_prints_each(monkeypatch, capsys):
    forbid_prompt(monkeypatch)
    result = approve_blocking(Path("."), make_plan(), force_all=True, ask=True)
    assert all(change.approved for change in result.changes)
    out = capsys.readouterr().out
    for path, action in [
        ("a.txt", "drift"),
        ("b.txt", "conflict"),
        ("c.txt", "missing"),
    ]:
        assert out.count(f"Overwriting {path} ({action})") == 1


def test_approve_blocking_ask_false_never_prompts(monkeypatch):
    forbid_prompt(monkeypatch)
    result = approve_blocking(Path("."), make_plan())
    with pytest.raises(AppException):
        result.check()


@pytest.mark.parametrize(
    "entries",
    [None, {"a": StateEntry("a.txt", ArtifactKind.MANAGED, "h")}],
)
def test_approve_blocking_d_passes_entries(monkeypatch, entries):
    seen: list[object] = []

    def fake_diff(_root, _change, *, entries=None):
        seen.append(entries)
        return "-old\n+new\n"

    monkeypatch.setattr("rn_forge.commons.generation.diff", fake_diff)
    plan = Plan(changes=(make_plan().changes[0],))
    answer_with(monkeypatch, ["d", "y"])
    if entries is None:
        approve_blocking(Path("."), plan, ask=True)
    else:
        approve_blocking(Path("."), plan, ask=True, entries=entries)
    assert seen == [entries]
    if entries is not None:
        assert seen[0] is entries


def test_approve_blocking_names_a_delete_intent(monkeypatch, capsys):
    change = Change(
        "a", "a.txt", ArtifactKind.MANAGED, Action.DRIFT, intent=Action.DELETE
    )
    plan = Plan(changes=(change,))
    prompts = answer_with(monkeypatch, ["y"])
    approve_blocking(Path("."), plan, ask=True)
    assert prompts == [console.escape("Delete a.txt (drift)? [y/N/a/d]")]
    forbid_prompt(monkeypatch)
    approve_blocking(Path("."), plan, force_all=True)
    out = capsys.readouterr().out
    assert "Deleting a.txt (drift)" in out
    assert "Overwriting" not in out


@pytest.mark.parametrize(
    ("kind", "path", "wording", "line"),
    [
        (
            ArtifactKind.BLOCK,
            "a.md",
            "Remove the block from a.md (drift)? [y/N/a/d]",
            "Removing the block from a.md (drift)",
        ),
        (
            ArtifactKind.KEYS,
            "s.json",
            "Remove the owned keys from s.json (drift)? [y/N/a/d]",
            "Removing the owned keys from s.json (drift)",
        ),
    ],
)
def test_approve_blocking_names_a_removal(
    monkeypatch, capsys, kind, path, wording, line
):
    change = Change("k", path, kind, Action.DRIFT, intent=Action.REMOVE)
    plan = Plan(changes=(change,))
    prompts = answer_with(monkeypatch, ["y"])
    approve_blocking(Path("."), plan, ask=True)
    assert prompts == [console.escape(wording)]
    forbid_prompt(monkeypatch)
    approve_blocking(Path("."), plan, force_all=True)
    assert line in capsys.readouterr().out


def test_approve_blocking_d_without_a_diff_says_so(monkeypatch, capsys):
    monkeypatch.setattr(
        "rn_forge.commons.generation.diff", lambda root, change, entries=None: ""
    )
    plan = Plan(changes=(make_plan().changes[0],))
    prompts = answer_with(monkeypatch, ["d", "y"])
    result = approve_blocking(Path("."), plan, ask=True)
    assert "No diff to show for a.txt" in capsys.readouterr().out
    assert len(prompts) == 2
    assert result.changes[0].approved
