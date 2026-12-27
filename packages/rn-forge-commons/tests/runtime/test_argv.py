"""Tests for the redaction of command arguments."""

from __future__ import annotations

import pytest
from rn_forge.commons.logging.redaction import REDACTED
from rn_forge.commons.runtime._argv import redact_argv, redact_output


@pytest.mark.parametrize(
    ("args", "expected"),
    [
        (["--password", "s3cret"], ["--password", REDACTED]),
        (["--token=s3cret"], [f"--token={REDACTED}"]),
        (["PASSWORD=s3cret"], [f"PASSWORD={REDACTED}"]),
        (["-Dsonar.token=s3cret"], [f"-Dsonar.token={REDACTED}"]),
        (["--password", "-s3cret", "x"], ["--password", REDACTED, "x"]),
        (["login", "--password"], ["login", "--password"]),
        (["https://u:s3cret@h/"], [f"https://u:{REDACTED}@h/"]),
        (["--token-count", "5"], ["--token-count", "5"]),
        (["--name=ann", "token", "-v", "a b"], ["--name=ann", "token", "-v", "a b"]),
    ],
)
def test_redact_argv(args: list[str], expected: list[str]) -> None:
    assert redact_argv(args) == expected


def test_redact_output_hides_values_the_arguments_named() -> None:
    args = ["--password", "s3cret", "--token=t0ken", "plain"]

    text = redact_output("got s3cret and t0ken, plain, https://u:pw@h/", args)

    assert text == (f"got {REDACTED} and {REDACTED}, plain, https://u:{REDACTED}@h/")


def test_redact_output_ignores_an_empty_value() -> None:
    assert redact_output("some text", ["--password", "", "--token="]) == "some text"
