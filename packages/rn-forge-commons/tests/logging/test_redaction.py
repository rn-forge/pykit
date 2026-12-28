"""Tests for rn_forge.commons.logging.redaction and RedactFilter."""

from __future__ import annotations

import copy
import io
import json
import logging
import re
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from rich.logging import RichHandler
from rn_forge.commons.logging import (
    REDACTED,
    AppLogger,
    LoggingConfig,
    RedactFilter,
    RedactionPolicy,
    redact,
)


@pytest.fixture(autouse=True)
def reset_logger_state():
    AppLogger._configured = False
    yield
    AppLogger._configured = False
    logging.getLogger().handlers.clear()


def _record(msg: str, args: Any = (), **extra: Any) -> logging.LogRecord:
    record = logging.LogRecord("t", logging.INFO, __file__, 1, msg, args, None)
    for name, value in extra.items():
        setattr(record, name, value)
    return record


class TestKeyMatching:
    @pytest.mark.parametrize(
        "key",
        [
            "password",
            "Authorization",
            "access_token",
            "accessToken",
            "client_secret",
            "set-cookie",
            "x-csrf-token",
            "TOKEN",
            "tokens",
            "x-api-key",
            "X-API-Key",
            "api_key",
            "apiKey",
            "xApiKey",
            "api_keys",
        ],
    )
    def test_secret_keys_are_redacted(self, key: str) -> None:
        assert redact({key: "v"}) == {key: REDACTED}

    @pytest.mark.parametrize(
        "key",
        [
            "token_count",
            "tokenCount",
            "password_hint",
            "secret_santa",
            "cookie_jar",
            "key",
            "sort_key",
            "api_key_id",
            "therapikey",
        ],
    )
    def test_other_keys_are_kept(self, key: str) -> None:
        assert redact({key: "v"}) == {key: "v"}

    def test_matched_value_of_any_type_is_replaced(self) -> None:
        data = {"token": {"a": 1}, "password": [1, 2], "secret": 42}
        assert redact(data) == dict.fromkeys(data, REDACTED)

    def test_none_and_empty_string_are_preserved(self) -> None:
        assert redact({"token": None, "password": ""}) == {
            "token": None,
            "password": "",
        }

    def test_key_argument_applies_to_a_bare_value(self) -> None:
        assert redact("x", key="api_token") == REDACTED


class TestStructure:
    def test_nested_mixes_are_redacted_at_depth(self) -> None:
        data = {
            "a": [{"password": "p"}, ("keep", {"token": "t"})],
            "b": ({"secret": "s"},),
        }
        assert redact(data) == {
            "a": [{"password": REDACTED}, ("keep", {"token": REDACTED})],
            "b": ({"secret": REDACTED},),
        }

    def test_input_is_not_mutated(self) -> None:
        data = {"a": [{"password": "p", "u": "http://x:y@h"}], "t": ("Bearer abc123",)}
        before = copy.deepcopy(data)
        redact(data)
        assert data == before

    def test_unmatched_fields_and_other_types_untouched(self) -> None:
        obj = object()
        assert redact({"n": 1, "o": obj, "f": 1.5}) == {"n": 1, "o": obj, "f": 1.5}


class TestValueScrubbing:
    def test_bearer_credential_keeps_scheme(self) -> None:
        assert (
            redact("Authorization: Bearer abc.d3f")
            == f"Authorization: Bearer {REDACTED}"
        )

    def test_basic_credential_keeps_scheme(self) -> None:
        assert redact("Basic dXNlcjpwYXNz") == f"Basic {REDACTED}"

    @pytest.mark.parametrize(
        "prose",
        [
            "bearer token expired",
            "basic authentication failed",
            "Basic configuration loaded",
            "Bearer token.",
        ],
    )
    def test_prose_after_a_scheme_word_is_kept(self, prose: str) -> None:
        assert redact(prose) == prose

    def test_url_password_only(self) -> None:
        assert (
            redact("postgres://ann:hunter2@db:5432/x")
            == f"postgres://ann:{REDACTED}@db:5432/x"
        )

    def test_url_password_without_a_user(self) -> None:
        assert redact("redis://:s3cret@host:6379/0") == (
            f"redis://:{REDACTED}@host:6379/0"
        )

    def test_url_without_password_is_kept(self) -> None:
        assert redact("https://ann@host/p") == "https://ann@host/p"

    def test_scrubs_under_unmatched_key_and_in_containers(self) -> None:
        assert redact({"note": ["Bearer z3z"]}) == {"note": [f"Bearer {REDACTED}"]}

    def test_idempotent(self) -> None:
        once = redact({"password": "p", "u": "s://a:b@h", "h": "Bearer t0k"})
        assert redact(once) == once


class TestPolicy:
    def test_custom_pattern(self) -> None:
        policy = RedactionPolicy(re.compile("^ssn$"), False, False)
        data = {"ssn": "1", "password": "p", "h": "Bearer t0k", "u": "s://a:b@h"}
        assert redact(data, policy=policy) == {
            "ssn": REDACTED,
            "password": "p",
            "h": "Bearer t0k",
            "u": "s://a:b@h",
        }

    def test_scrub_flags_are_independent(self) -> None:
        policy = RedactionPolicy(re.compile("^$"), True, False)
        assert (
            redact("Bearer t0k s://a:b@h", policy=policy)
            == f"Bearer {REDACTED} s://a:b@h"
        )


class TestRedactFilter:
    def test_always_returns_true(self) -> None:
        assert RedactFilter().filter(_record("m")) is True

    def test_message_with_bearer_token(self) -> None:
        record = _record("sent Bearer abc123 to api")
        RedactFilter().filter(record)
        assert record.getMessage() == f"sent Bearer {REDACTED} to api"

    def test_tuple_args_keep_shape_and_non_string_types(self) -> None:
        record = _record("%d items for %s", (3, "Bearer abc123"))
        RedactFilter().filter(record)
        assert record.args == (3, f"Bearer {REDACTED}")
        assert record.getMessage() == f"3 items for Bearer {REDACTED}"

    def test_mapping_args_are_redacted(self) -> None:
        args = {"user": "ann", "password": "p"}
        record = _record("%(user)s %(password)s", (args,))
        RedactFilter().filter(record)
        assert record.args == {"user": "ann", "password": REDACTED}
        assert args == {"user": "ann", "password": "p"}

    def test_credential_formed_only_by_formatting(self) -> None:
        record = _record("Bearer %s", ("abc123",))
        RedactFilter().filter(record)
        assert record.getMessage() == f"Bearer {REDACTED}"

    def test_extra_fields_are_redacted_without_mutating_caller(self) -> None:
        payload = {"token": "t", "n": 1}
        record = _record("m", ctx=payload, api_key_secret="s")
        RedactFilter().filter(record)
        assert record.ctx == {"token": REDACTED, "n": 1}  # pyright: ignore[reportAttributeAccessIssue]
        assert record.api_key_secret == REDACTED  # pyright: ignore[reportAttributeAccessIssue]
        assert payload == {"token": "t", "n": 1}

    def test_idempotent(self) -> None:
        record = _record("Bearer %s", ("abc123",), ctx={"password": "p"})
        flt = RedactFilter()
        flt.filter(record)
        snapshot = (record.msg, record.args, record.ctx)  # pyright: ignore[reportAttributeAccessIssue]
        flt.filter(record)
        current = (record.msg, record.args, record.ctx)  # pyright: ignore[reportAttributeAccessIssue]
        assert current == snapshot

    def test_non_string_message_is_left_alone(self) -> None:
        record = _record("x")
        record.msg = 42
        assert RedactFilter().filter(record) is True
        assert record.msg == 42

    def test_failure_fails_closed_without_raising(self) -> None:
        class Boom:
            def __str__(self) -> str:
                raise RuntimeError("boom")

        record = _record("%s", (Boom(),))
        assert RedactFilter().filter(record) is True
        assert record.msg == REDACTED


class TestIntegration:
    def test_json_output_is_redacted(self, capsys: pytest.CaptureFixture[str]) -> None:
        pytest.importorskip("pythonjsonlogger")
        AppLogger.initialize(
            root_logger_name="redact_json",
            level=logging.INFO,
            use_json=True,
            force_reconfigure=True,
        )
        AppLogger.get_logger("redact_json").info(
            "login Bearer abc123", extra={"password": "hunter2", "user": "ann"}
        )
        line = next(ln for ln in capsys.readouterr().err.splitlines() if "login" in ln)
        assert "hunter2" not in line
        assert "abc" not in line
        assert json.loads(line)["message"] == f"login Bearer {REDACTED}"

    def test_plain_output_is_redacted(self, capsys: pytest.CaptureFixture[str]) -> None:
        AppLogger.initialize(
            root_logger_name="redact_plain",
            level=logging.INFO,
            fmt="%(message)s %(password)s",
            enable_color=False,
            force_reconfigure=True,
        )
        AppLogger.get_logger("redact_plain").info(
            "url s://a:pw@h", extra={"password": "hunter2"}
        )
        err = capsys.readouterr().err
        assert f"url s://a:{REDACTED}@h {REDACTED}" in err
        assert "hunter2" not in err

    def test_redact_false_disables_the_filter(
        self, capsys: pytest.CaptureFixture[str]
    ) -> None:
        AppLogger.initialize(
            root_logger_name="redact_off",
            level=logging.INFO,
            fmt="%(message)s",
            enable_color=False,
            redact=False,
            force_reconfigure=True,
        )
        AppLogger.get_logger("redact_off").info("Bearer abc123")
        assert "Bearer abc123" in capsys.readouterr().err

    def test_config_flag(self) -> None:
        assert LoggingConfig.defaults()["redact"] is True
        assert LoggingConfig.build(root_logger_name="x").redact is True
        assert LoggingConfig.build(root_logger_name="x", redact=False).redact is False

    def test_filter_registered_only_when_enabled(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        captured: dict[str, Any] = {}
        monkeypatch.setattr(logging.config, "dictConfig", captured.update)
        for flag in (True, False):
            AppLogger._configure_logging(
                LoggingConfig.build(root_logger_name="x", redact=flag), None
            )
            assert ("redact" in captured["filters"]) is flag
            assert ("redact" in captured["handlers"]["console"]["filters"]) is flag


class TestStructlogProcessor:
    def test_redacts_a_copy_of_the_event(self) -> None:
        pytest.importorskip("structlog")
        from rn_forge.commons.logging.structlog import redact_processor

        event = {"event": "Bearer abc123", "password": "p", "n": 1}
        out = redact_processor(None, "info", event)
        assert out == {"event": f"Bearer {REDACTED}", "password": REDACTED, "n": 1}
        assert event["password"] == "p"

    def test_structlogger_output_is_redacted(self) -> None:
        pytest.importorskip("structlog")
        from rn_forge.commons.logging.structlog import StructLogger

        stream = io.StringIO()
        AppLogger.initialize(
            root_logger_name="redact_struct",
            level=logging.INFO,
            force_reconfigure=True,
        )
        handler = logging.StreamHandler(stream)
        logging.getLogger().addHandler(handler)
        StructLogger("redact_struct").info("hi", password="hunter2", user="ann")
        out = stream.getvalue()
        assert "hunter2" not in out
        assert "user='ann'" in out


_OUTPUTS = ["plain", "json", "rich"]
# Joined at run time: Rich prints the source lines around each frame.
_PASSWORD = "hunt" + "er2"
_TOKEN = "abc" + "123"
_EMAIL = "ann" + "@x.org"


class _Capture(logging.Handler):
    def __init__(self) -> None:
        super().__init__()
        self.records: list[logging.LogRecord] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.records.append(record)


@pytest.fixture
def emitted(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> Callable[..., tuple[str, str]]:
    """Log from inside an ``except`` block; return the console and file text."""
    monkeypatch.setenv("COLUMNS", "200")
    monkeypatch.delenv("FORCE_COLOR", raising=False)

    def run(
        output: str,
        fail: Callable[[], None],
        message: str = "failed",
        *,
        redact: bool = True,
    ) -> tuple[str, str]:
        if output == "json":
            pytest.importorskip("pythonjsonlogger")
        path = tmp_path / "app.log"
        AppLogger.initialize(
            root_logger_name="redact_tb",
            level=logging.INFO,
            file=str(path),
            use_json=output == "json",
            enable_color=output == "rich",
            isatty=output == "rich",
            redact=redact,
            force_reconfigure=True,
        )
        try:
            fail()
        except Exception as exc:  # noqa: BLE001  # every failure is logged
            AppLogger.get_logger("redact_tb").exception(message, exc)
        console, file = capsys.readouterr().err, path.read_text()
        if output == "rich":
            console = "".join(console.split())
        return console, file

    return run


def _chained() -> None:
    token = f"Bearer {_TOKEN}"
    url = f"s://ann:{_PASSWORD}@db"
    try:
        raise ValueError(token)
    except ValueError as exc:
        raise RuntimeError(url) from exc


class TestPostgresDetails:
    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            (
                "Key (email)=(ann@x.org) already exists.",
                f"Key (email)=({REDACTED}) already exists.",
            ),
            (
                "Key (lower(email), n)=(a). b), 3) already exists.",
                f"Key (lower(email), n)=({REDACTED}) already exists.",
            ),
            (
                'Key (a)=(v1) is not present in table "t".',
                f'Key (a)=({REDACTED}) is not present in table "t".',
            ),
            (
                'Key (a)=(v1) is still referenced from table "t".',
                f'Key (a)=({REDACTED}) is still referenced from table "t".',
            ),
            (
                "Key (r)=([1,2)) conflicts with existing key (r)=([1,3)).",
                f"Key (r)=({REDACTED}) conflicts with existing key (r)=({REDACTED}).",
            ),
            (
                "Failing row contains (1, null, two\nlines).\n[SQL: INSERT]",
                f"Failing row contains ({REDACTED}).\n[SQL: INSERT]",
            ),
            (
                "Failing row contains (1, x\nnext",
                f"Failing row contains ({REDACTED}\nnext",
            ),
        ],
    )
    def test_a_policy_scrubs_postgres_details(self, text: str, expected: str) -> None:
        policy = RedactionPolicy.default()
        assert policy.scrub(text) == expected
        assert policy.scrub(expected) == expected

    def test_postgres_details_can_be_kept(self) -> None:
        policy = RedactionPolicy(re.compile("^x$"), scrub_postgres_details=False)
        text = "Key (a)=(v1) already exists. Failing row contains (1)."
        assert policy.scrub(text) == text


class TestTracebacks:
    @pytest.mark.parametrize("output", _OUTPUTS)
    def test_a_traceback_is_redacted(
        self, output: str, emitted: Callable[..., tuple[str, str]]
    ) -> None:
        capture = _Capture()
        raised: list[BaseException] = []

        def fail() -> None:
            logging.getLogger().addHandler(capture)
            try:
                _chained()
            except RuntimeError as exc:
                raised.extend([exc, exc.__cause__])  # pyright: ignore[reportArgumentType]
                raise

        for text in emitted(output, fail):
            assert _PASSWORD not in text
            assert _TOKEN not in text
            assert "RuntimeError" in text
            assert "ValueError" in text
            assert REDACTED in text
        assert [str(e) for e in raised] == [
            f"s://ann:{_PASSWORD}@db",
            f"Bearer {_TOKEN}",
        ]
        exc_info = capture.records[0].exc_info
        assert exc_info is not None
        assert exc_info[1] is raised[0]

    @pytest.mark.parametrize("output", _OUTPUTS)
    @pytest.mark.parametrize(
        ("template", "kept"),
        [
            (
                (
                    'duplicate key value violates unique constraint "users_email_key"\n'
                    "DETAIL:  Key (email)=({}) already exists."
                ),
                ["users_email_key", "(email)"],
            ),
            (
                (
                    'null value in column "name" of relation "users" violates '
                    "not-null constraint\nDETAIL:  Failing row contains ({}, null)."
                ),
                ["name", "users"],
            ),
        ],
    )
    def test_postgres_values_leave_the_message_and_the_traceback(
        self,
        output: str,
        template: str,
        kept: list[str],
        emitted: Callable[..., tuple[str, str]],
    ) -> None:
        def fail() -> None:
            raise RuntimeError(template.format(_EMAIL))

        for text in emitted(output, fail, "save failed: {}"):
            assert _EMAIL not in text
            assert "savefailed" in "".join(text.split())
            for name in kept:
                assert name in text

    @pytest.mark.parametrize("output", _OUTPUTS)
    def test_an_exception_group_and_its_notes_are_redacted(
        self, output: str, emitted: Callable[..., tuple[str, str]]
    ) -> None:
        def fail() -> None:
            nested = ValueError(f"Bearer {_TOKEN}")
            group = ExceptionGroup("many", [nested])
            group.add_note(f"s://ann:{_PASSWORD}@db")
            raise group

        for text in emitted(output, fail):
            assert _TOKEN not in text
            assert _PASSWORD not in text
            assert "ValueError" in text
            assert REDACTED in text

    @pytest.mark.parametrize("output", _OUTPUTS)
    def test_a_traceback_is_untouched_without_redaction(
        self, output: str, emitted: Callable[..., tuple[str, str]]
    ) -> None:
        for text in emitted(output, _chained, redact=False):
            assert _PASSWORD in text
            assert _TOKEN in text
        console = logging.getLogger().handlers[0]
        if output == "rich":
            assert type(console) is RichHandler
        if output == "json":
            from pythonjsonlogger.json import JsonFormatter

            assert type(console.formatter) is JsonFormatter

    def test_redaction_that_fails_hides_the_traceback(self) -> None:
        class Boom(RedactionPolicy):
            def scrub(self, text: str) -> str:
                raise RuntimeError("boom")

        try:
            _chained()
        except RuntimeError:
            record = _record("x")
            record.exc_info = sys.exc_info()
        assert RedactFilter(Boom(re.compile("^x$"))).filter(record) is True
        assert record.exc_text == REDACTED
