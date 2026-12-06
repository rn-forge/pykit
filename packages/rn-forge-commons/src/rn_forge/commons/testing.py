"""Test utilities: an output-path fixture, assertpy integration and a runner double.

Intended for use in ``conftest.py`` or test files — not imported by the main
package at runtime.

Usage::

    # conftest.py
    from rn_forge.commons.testing import output_path  # noqa: F401 — registers fixture

    # test_something.py
    from rn_forge.commons.testing import assert_that, soft_assertions

    def test_example(output_path):
        result_file = output_path / "result.json"
        result_file.write_text('{"ok": true}')
        assert_that(result_file.read_text()).contains("ok")

    # a scripted runner replaces real commands
    from rn_forge.commons.testing import FakeRunner
    from rn_forge.commons import CommandResult

    runner = FakeRunner({("git", "status"): CommandResult(0, "clean")})

Optional dependency: ``assertpy``.
Install with ``pip install rn-forge-commons[testing]``.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any, NoReturn, cast

import pytest
from rn_forge.commons.runtime.commands import NOT_FOUND, CommandResult

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Mapping, Sequence

type _Script = CommandResult | Callable[[tuple[str, ...]], CommandResult]

__all__ = [
    "FakeRunner",
    "assert_that",
    "output_path",
    "raise_",
    "soft_assertions",
]


def raise_(exc: BaseException) -> NoReturn:
    """Raise *exc*; usable from a ``lambda`` where a statement is not allowed."""
    raise exc


# ---------------------------------------------------------------------------
# output_path — persistent per-test output directory
# ---------------------------------------------------------------------------


@pytest.fixture
def output_path(request: pytest.FixtureRequest) -> Path:
    """Provide a persistent, per-test output directory under ``.tmp/<scope>/tests/output/``.

    Unlike ``tmp_path``, the directory is **not** cleaned up after the test
    run — useful for inspecting generated files when debugging failures.

    Path format: ``<rootdir>/.tmp/<scope>/tests/output/<sanitised-node-id>/``

    Import this fixture into ``conftest.py`` to make it available project-wide::

        # conftest.py
        from rn_forge.commons.testing import output_path  # noqa: F401
    """
    root = Path(str(request.config.rootpath))
    node_path = Path(cast(str, request.node.nodeid).split("::", maxsplit=1)[0])
    if len(node_path.parts) >= 2 and node_path.parts[0] == "packages":
        scope = node_path.parts[1]
    else:
        scope = "workspace"
    base = root / ".tmp" / scope / "tests" / "output"
    safe = (
        cast(str, request.node.nodeid)
        .replace("/", "_")
        .replace("::", "_")
        .replace("[", "_")
        .replace("]", "")
        .replace(".py", "")
    )
    path = base / safe
    path.mkdir(parents=True, exist_ok=True)
    return path


# ---------------------------------------------------------------------------
# assertpy integration
# ---------------------------------------------------------------------------


def assert_that(val: Any, description: str = "") -> Any:
    """Begin a fluent assertpy assertion chain on *val*.

    Supports chaining multiple assertions in a single readable statement::

        assert_that("foobar").is_length(6).starts_with("foo").ends_with("bar")
        assert_that([1, 2, 3]).is_not_empty().contains(2).is_sorted()
        assert_that(path).exists().is_file()

    Args:
        val: The value under test.
        description: Optional label included in failure messages.

    Raises:
        ImportError: If ``assertpy`` is not installed.
    """
    _check_assertpy_available()
    from assertpy import assert_that as _assert_that

    # With an `Any` argument assertpy 2's overloads resolve to Unknown.
    builder = cast(Any, _assert_that(val))
    return builder.described_as(description)


def soft_assertions() -> Any:
    """Return a context manager that collects all assertion failures before raising.

    Use when you want to verify multiple conditions and see all failures at
    once rather than stopping at the first::

        with soft_assertions():
            assert_that(response.status_code).is_equal_to(200)
            assert_that(response.json()).contains_key("data")
            assert_that(result.count).is_greater_than(0)

    Raises:
        ImportError: If ``assertpy`` is not installed.
    """
    _check_assertpy_available()
    from assertpy import soft_assertions as _soft_assertions

    return _soft_assertions()


# ---------------------------------------------------------------------------
# FakeRunner — scripted CommandRunner
# ---------------------------------------------------------------------------


class FakeRunner:
    """A `CommandRunner` that returns scripted results and records every call.

    A script is keyed by an argv prefix and is either a `CommandResult` or a
    callable that receives the full argv tuple and returns one. The longest
    matching prefix wins. A command with no matching script reports `NOT_FOUND`.
    `cwd` is accepted and ignored.

    Example::

        runner = FakeRunner(
            {("git", "status"): CommandResult(0, "clean")}, tools=["git"]
        )
        assert runner.run(["git", "status", "-s"]).stdout == "clean"
        assert runner.calls == [("git", "status", "-s")]

    Attributes:
        scripts: Scripted results keyed by argv prefix.
        tools: Names that `which` reports as available.
        calls: Every argv passed to `run` or `stream`, in order.
    """

    def __init__(
        self,
        scripts: Mapping[tuple[str, ...], _Script] | None = None,
        *,
        tools: Iterable[str] = (),
    ) -> None:
        self.scripts: dict[tuple[str, ...], _Script] = dict(scripts or {})
        self.tools: set[str] = set(tools)
        self.calls: list[tuple[str, ...]] = []

    def run(self, args: Sequence[str], *, cwd: Path | None = None) -> CommandResult:
        """Record the call and return the scripted result for *args*."""
        return self._resolve(args)

    def stream(self, args: Sequence[str], *, cwd: Path | None = None) -> int:
        """Record the call and return the scripted return code for *args*."""
        return self._resolve(args).returncode

    def which(self, name: str) -> bool:
        """Report whether *name* is in `tools`."""
        return name in self.tools

    def _resolve(self, args: Sequence[str]) -> CommandResult:
        argv = tuple(args)
        self.calls.append(argv)
        for size in range(len(argv), 0, -1):
            script = self.scripts.get(argv[:size])
            if script is not None:
                return script(argv) if callable(script) else script
        return CommandResult(NOT_FOUND, "", f"{argv[0]}: not found")


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _check_assertpy_available() -> None:
    """Raise a helpful ImportError if assertpy is not installed."""
    try:
        import assertpy  # noqa: F401  # pyright: ignore[reportUnusedImport]
    except ImportError:
        raise ImportError(
            "assert_that and soft_assertions require 'assertpy'. "
            "Install it with: pip install assertpy  "
            "(or add 'rn-forge-commons[testing]' to your dependencies)"
        ) from None
