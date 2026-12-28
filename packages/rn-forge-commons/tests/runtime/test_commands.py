"""Tests for the process runner seam."""

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path

import pytest
from rn_forge.commons import (
    NOT_FOUND,
    CommandResult,
    CommandRunner,
    SubprocessRunner,
)

_MISSING = "__no_such_executable_xyz__"
_LOGGER = "rn_forge.process"


@pytest.fixture
def process_log(caplog: pytest.LogCaptureFixture) -> pytest.LogCaptureFixture:
    caplog.set_level(logging.DEBUG, logger=_LOGGER)
    return caplog


def _records(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    return [r for r in caplog.records if r.name == _LOGGER]


def _call(method: str, args: list[str]) -> int:
    if method == "run":
        return SubprocessRunner().run(args).returncode
    return SubprocessRunner().stream(args)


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


@pytest.mark.parametrize("method", ["run", "stream"])
def test_a_command_logs_at_debug(
    method: str, process_log: pytest.LogCaptureFixture
) -> None:
    args = _py("pass")

    _call(method, args)

    (record,) = _records(process_log)
    fields = vars(record)
    assert record.levelno == logging.DEBUG
    assert record.getMessage() == "process.complete"
    assert fields["command"] == args
    assert fields["exit_code"] == 0
    assert fields["duration_ms"] >= 0
    assert "stderr" not in fields


def test_a_failed_run_logs_the_end_of_stderr(
    process_log: pytest.LogCaptureFixture,
) -> None:
    code = (
        "import sys; sys.stderr.buffer.write("
        "('\\u20ac' * 1000 + 'THE-END').encode()); sys.exit(int(sys.argv[1]))"
    )

    SubprocessRunner().run(_py(code, "1"))
    SubprocessRunner().run(_py(code, "0"))

    failed, passed = _records(process_log)
    stderr = vars(failed)["stderr"]
    assert len(stderr.encode()) <= 2048
    assert stderr.startswith("\u20ac")
    assert stderr.endswith("THE-END")
    assert "stderr" not in vars(passed)


@pytest.mark.parametrize("method", ["run", "stream"])
def test_a_command_that_cannot_start_is_logged(
    method: str, process_log: pytest.LogCaptureFixture
) -> None:
    _call(method, [_MISSING])

    (record,) = _records(process_log)
    assert record.getMessage() == "process.complete"
    assert vars(record)["exit_code"] == NOT_FOUND
    assert vars(record)["command"] == [_MISSING]


@pytest.mark.parametrize("method", ["run", "stream"])
def test_a_secret_argument_is_not_logged(
    method: str, process_log: pytest.LogCaptureFixture
) -> None:
    code = "import sys; print(sys.argv[2], file=sys.stderr); sys.exit(1)"

    assert _call(method, _py(code, "--password", "s3cret")) == 1

    (record,) = _records(process_log)
    assert "s3cret" not in str(vars(record))


def test_nothing_is_logged_above_debug(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger=_LOGGER)

    for method in ("run", "stream"):
        _call(method, _py("import sys; sys.exit(1)"))
        _call(method, [_MISSING])

    assert _records(caplog) == []
