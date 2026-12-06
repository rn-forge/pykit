"""Tests for the process runner seam."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from rn_forge.commons import (
    NOT_FOUND,
    CommandResult,
    CommandRunner,
    SubprocessRunner,
)

_MISSING = "__no_such_executable_xyz__"


def _py(code: str, *extra: str) -> list[str]:
    return [sys.executable, "-c", code, *extra]


def test_result_ok_is_true_only_for_zero() -> None:
    assert CommandResult(0).ok
    assert not CommandResult(1).ok
    result = CommandResult(0)
    assert result.stdout == ""
    assert result.stderr == ""


def test_run_captures_output_of_a_succeeding_command() -> None:
    code = "import sys; print('out'); print('err', file=sys.stderr)"
    result = SubprocessRunner().run(_py(code))
    assert result.returncode == 0
    assert "out" in result.stdout
    assert "err" in result.stderr


def test_run_returns_a_failing_code_without_raising() -> None:
    result = SubprocessRunner().run(_py("import sys; sys.exit(3)"))
    assert result.returncode == 3
    assert not result.ok


def test_run_returns_not_found_for_a_missing_command() -> None:
    result = SubprocessRunner().run([_MISSING])
    assert result.returncode == NOT_FOUND == 127
    assert result.stderr


def test_stream_returns_not_found_for_a_missing_command() -> None:
    assert SubprocessRunner().stream([_MISSING]) == 127


def test_stream_returns_the_exit_code() -> None:
    assert SubprocessRunner().stream(_py("import sys; sys.exit(5)")) == 5


def test_run_decodes_invalid_bytes_with_replacement() -> None:
    code = "import sys; sys.stdout.buffer.write(b'\\xff\\xfe')"
    result = SubprocessRunner().run(_py(code))
    assert "�" in result.stdout


def test_argument_is_never_interpreted_by_a_shell() -> None:
    arg = "a b; echo hacked $HOME"
    result = SubprocessRunner().run(_py("import sys; print(sys.argv[1])", arg))
    assert result.stdout == arg + "\n"


def test_run_and_stream_honour_cwd(tmp_path: Path) -> None:
    runner = SubprocessRunner()
    result = runner.run(_py("import os; print(os.getcwd())"), cwd=tmp_path)
    assert Path(result.stdout.strip()).resolve() == tmp_path.resolve()
    code = (
        "import sys; from pathlib import Path; "
        "sys.exit(0 if Path.cwd().resolve() == Path(sys.argv[1]) else 1)"
    )
    argv = _py(code, str(tmp_path.resolve()))
    assert runner.stream(argv, cwd=tmp_path) == 0
    assert os.getcwd() != str(tmp_path.resolve())


def test_which_finds_python_and_not_a_missing_name() -> None:
    runner = SubprocessRunner()
    assert runner.which(Path(sys.executable).name)
    assert not runner.which(_MISSING)


def _use(runner: CommandRunner) -> None:
    runner.which("python")


def test_subprocess_runner_satisfies_the_protocol() -> None:
    _use(SubprocessRunner())


def test_names_are_exported_from_the_facade() -> None:
    import rn_forge.commons as facade

    for name in ("CommandResult", "CommandRunner", "NOT_FOUND", "SubprocessRunner"):
        assert name in facade.__all__
