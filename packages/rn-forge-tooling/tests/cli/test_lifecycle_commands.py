"""Tests for rn_forge.tooling.cli.lifecycle, mounted through a declared [lifecycle]."""

from __future__ import annotations

import dataclasses
import importlib.metadata
import io
import json
import os
import sys
import tarfile
from pathlib import Path
from typing import Annotated

import pytest
from rn_forge.cli import BaseCommand, ExitCode, Option
from rn_forge.commons.exceptions import AppException
from rn_forge.commons.findings import Finding, Severity
from rn_forge.commons.runtime.console import console
from rn_forge.tooling.cli.lifecycle import (
    VERBS,
    LifecycleSurface,
    build_tool_app,
    lifecycle_commands,
)
from rn_forge.tooling.install import Link, ToolProduct


class GoldenTool(ToolProduct):
    def artifacts(self):
        return (Link("bin/golden-tool", "bin/golden-tool"),)

    def checks(self):
        return (lambda home: [Finding("golden.config", Severity.INFO, "config ok")],)


class BrokenTool(GoldenTool):
    def checks(self):
        return (
            lambda home: [
                Finding("broken.config", Severity.ERROR, "config bad"),
                Finding("broken.note", Severity.INFO, "note ok"),
            ],
        )


PRODUCT = GoldenTool(name="golden-tool", version="1.0.0", repo="rn-forge/golden-tool")
BROKEN = BrokenTool(name="golden-tool", version="1.0.0", repo="rn-forge/golden-tool")

sys.modules.setdefault("rn_forge_tooling_test_lifecycle", sys.modules[__name__])
HERE = "rn_forge_tooling_test_lifecycle"


@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path):
    monkeypatch.setenv("RNF_HOME", str(tmp_path / "home"))
    mode = console.mode
    yield
    console.set_mode(mode)


def app(verbs=None, namespace=None, commands=None, extend=None):
    declared = {"product": f"{HERE}:PRODUCT"}
    if extend is not None:
        declared["extend"] = extend
    if commands is not None:
        declared["commands"] = commands
    if verbs is not None:
        declared["verbs"] = verbs
    if namespace is not None:
        declared["namespace"] = namespace
    return build_tool_app({"cli": {"name": "golden-tool"}, "lifecycle": declared})


def archive(tmp_path: Path, version: str) -> Path:
    path = tmp_path / f"golden-tool-{version}.tar.gz"
    payload = b"#!/bin/sh\n"
    with tarfile.open(path, "w:gz") as tar:
        info = tarfile.TarInfo(f"golden-tool-{version}/bin/golden-tool")
        info.size = len(payload)
        tar.addfile(info, io.BytesIO(payload))
    return path


def test_doctor_on_a_dev_checkout_exits_zero_and_shows_the_product_check(capsys):
    assert app().run(["self", "doctor"]) == ExitCode.OK
    assert "golden.config" in capsys.readouterr().out


def broken_app():
    return build_tool_app(
        {"cli": {"name": "golden-tool"}, "lifecycle": {"product": f"{HERE}:BROKEN"}}
    )


def test_doctor_exits_one_on_an_error_finding_and_prints_every_finding(capsys):
    assert broken_app().run(["self", "doctor"]) == 1
    out = capsys.readouterr().out
    assert "broken.config" in out
    assert "broken.note" in out


def test_doctor_json_exits_one_with_every_finding_in_one_document(capsys):
    assert broken_app().run(["--json", "self", "doctor"]) == 1
    payload = json.loads(capsys.readouterr().out)
    codes = {finding["code"] for finding in payload["findings"]}
    assert {"broken.config", "broken.note"} <= codes


def test_status_json_has_a_version(capsys):
    assert app().run(["--json", "self", "status"]) == ExitCode.OK
    payload = json.loads(capsys.readouterr().out)
    assert payload["version"] == "1.0.0"
    assert payload["installed"] is None


def test_install_from_an_archive_then_doctor_and_uninstall(tmp_path, capsys):
    built = archive(tmp_path, "1.0.0")
    assert (
        app().run(["self", "install", "--archive", str(built), "--version", "1.0.0"])
        == 0
    )
    assert (tmp_path / "home/bin/golden-tool").is_symlink()
    assert app().run(["self", "doctor"]) == ExitCode.OK
    assert app().run(["self", "uninstall", "--yes"]) == ExitCode.OK
    assert not (tmp_path / "home/golden-tool").exists()


def test_uninstall_names_the_data_it_kept(tmp_path, capsys):
    built = archive(tmp_path, "1.0.0")
    assert (
        app().run(["self", "install", "--archive", str(built), "--version", "1.0.0"])
        == 0
    )
    data = tmp_path / "home/golden-tool/config/x"
    data.parent.mkdir(parents=True)
    data.write_text("x")
    capsys.readouterr()
    assert app().run(["self", "uninstall", "--yes"]) == ExitCode.OK
    out = "".join(capsys.readouterr().out.split())
    assert "keptitsdatain" in out
    assert str(tmp_path / "home/golden-tool").replace(" ", "") in out
    assert data.exists()


def _install_output(tmp_path, capsys):
    built = archive(tmp_path, "1.0.0")
    code = app().run(["self", "install", "--archive", str(built), "--version", "1.0.0"])
    assert code == ExitCode.OK
    return capsys.readouterr().out


def test_install_ends_with_the_hint_when_bin_is_off_path(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("PATH", "/usr/bin")
    home = tmp_path / "home"
    out = _install_output(tmp_path, capsys)
    # The console wraps at terminal width, so compare without whitespace.
    squeeze = "".join
    assert squeeze(out.split()).endswith(
        squeeze(
            (
                f"{home}/bin is not on PATH. To use it in this shell, run:\n"
                f'  source "{home}/env.sh"\n'
                "and add that line to your shell's rc file, before compinit."
            ).split()
        )
    )


def test_install_force_on_the_running_version_fails_cleanly(
    tmp_path, capsys, monkeypatch
):
    _install_output(tmp_path, capsys)
    monkeypatch.setattr(
        sys, "prefix", str(tmp_path / "home/golden-tool/versions/1.0.0/venv")
    )
    built = archive(tmp_path, "1.0.0")
    code = app().run(
        ["self", "install", "--archive", str(built), "--version", "1.0.0", "--force"]
    )
    assert code == ExitCode.FAILURE
    err = capsys.readouterr().err
    assert "running version" in err
    # An earlier test can leave a log handler on a closed capture stream; its
    # "Logging error" report carries a traceback unrelated to the command.
    assert "Traceback" not in err.partition("--- Logging error ---")[0]


def test_install_prints_no_hint_when_bin_is_on_path(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("PATH", f"/usr/bin:{tmp_path}/home/bin")
    assert "env.sh" not in _install_output(tmp_path, capsys)


def test_archive_without_version_is_a_usage_error(tmp_path):
    assert (
        app().run(["self", "install", "--archive", str(tmp_path / "x")])
        == ExitCode.USAGE
    )


@pytest.mark.parametrize("other", [["--version", "1.0.0"], ["--archive", "x"]])
def test_ref_with_version_or_archive_is_a_usage_error(other):
    assert app().run(["self", "install", "--ref", "main", *other]) == ExitCode.USAGE


def _install_ref_state(tmp_path):
    built = archive(tmp_path, "1.0.0")
    assert (
        app().run(["self", "install", "--archive", str(built), "--version", "1.0.0"])
        == 0
    )
    state = tmp_path / "home/golden-tool/state.json"
    state.write_text(
        json.dumps(
            {
                "version": "1.1.0.dev0",
                "ref": "main",
                "commit": "0123456789abcdef0123456789abcdef01234567",
                "schema_version": 1,
            }
        )
    )


def test_status_text_names_the_ref_and_commit(tmp_path, capsys):
    _install_ref_state(tmp_path)
    capsys.readouterr()
    assert app().run(["self", "status"]) == ExitCode.OK
    assert "installed: 1.1.0.dev0 (main @ 0123456789ab)" in capsys.readouterr().out


def test_status_json_carries_ref_and_commit(tmp_path, capsys):
    _install_ref_state(tmp_path)
    capsys.readouterr()
    assert app().run(["--json", "self", "status"]) == ExitCode.OK
    payload = json.loads(capsys.readouterr().out)
    assert payload["ref"] == "main"
    assert payload["commit"] == "0123456789abcdef0123456789abcdef01234567"
    assert payload["package_version"] == "1.1.0.dev0"


def test_only_the_declared_verbs_are_mounted(capsys):
    assert app(["status"]).run(["self", "doctor"]) == ExitCode.USAGE


def test_an_unknown_verb_is_rejected():
    with pytest.raises(AppException, match="Unknown lifecycle verb"):
        lifecycle_commands(PRODUCT, ["explode"])


def test_the_advertised_verbs_are_the_mounted_ones():
    names = [
        command.name for command in lifecycle_commands(PRODUCT).registered_commands
    ]
    assert names == list(VERBS)
    assert LifecycleSurface(product="x:y").verbs == VERBS


@pytest.mark.parametrize(
    ("source", "message"),
    [
        ({"lifecycle": "x"}, "lifecycle"),
        ({"product": "a:b", "verbs": "status"}, "verbs"),
        ({"product": "a:b", "verbs": ["status", "status"]}, "Duplicate"),
        ({"product": "a:b", "verbs": ["explode"]}, "Unknown"),
    ],
)
def test_a_malformed_lifecycle_table_is_diagnosed(source, message):
    with pytest.raises(AppException, match=message):
        LifecycleSurface.load(source)


def test_a_non_product_is_rejected():
    with pytest.raises(AppException, match="not a ToolProduct"):
        lifecycle_commands(object(), ["status"])  # type: ignore[arg-type]


def test_a_document_with_no_lifecycle_table_builds_a_plain_app():
    plain = build_tool_app({"cli": {"name": "golden-tool"}})
    assert plain.run(["doctor"]) == ExitCode.USAGE


def test_verbs_are_mounted_under_self_by_default(capsys):
    mounted = app(verbs=["status", "doctor"])
    assert mounted.run(["self", "doctor"]) == ExitCode.OK
    assert "golden.config" in capsys.readouterr().out
    assert mounted.run(["doctor"]) == ExitCode.USAGE


def test_verbs_are_mounted_under_a_declared_namespace(capsys):
    mounted = app(verbs=["status", "doctor"], namespace="admin")
    assert mounted.run(["admin", "doctor"]) == ExitCode.OK
    assert "golden.config" in capsys.readouterr().out
    assert mounted.run(["self", "doctor"]) == ExitCode.USAGE
    assert mounted.run(["doctor"]) == ExitCode.USAGE


def test_a_namespaced_verb_may_share_a_root_command_name(capsys):
    mounted = build_tool_app(
        {
            "cli": {
                "name": "golden-tool",
                "commands": [{"name": "doctor", "target": f"{HERE}:greet"}],
            },
            "lifecycle": {
                "product": f"{HERE}:PRODUCT",
                "namespace": "self",
                "verbs": ["doctor"],
            },
        }
    )
    assert mounted.run(["self", "doctor"]) == ExitCode.OK
    assert "golden.config" in capsys.readouterr().out
    assert mounted.run(["doctor"]) == ExitCode.OK
    assert "hello" in capsys.readouterr().out


def test_a_namespace_colliding_with_a_command_is_rejected():
    with pytest.raises(AppException, match="Duplicate"):
        build_tool_app(
            {
                "cli": {
                    "name": "golden-tool",
                    "commands": [{"name": "self", "target": f"{HERE}:greet"}],
                },
                "lifecycle": {"product": f"{HERE}:PRODUCT", "namespace": "self"},
            }
        )


@pytest.mark.parametrize("verb", ["status", "upgrade", "doctor"])
def test_a_root_command_may_share_a_verb_name(verb, capsys):
    mounted = build_tool_app(
        {
            "cli": {
                "name": "golden-tool",
                "commands": [{"name": verb, "target": f"{HERE}:greet"}],
            },
            "lifecycle": {"product": f"{HERE}:PRODUCT"},
        }
    )
    assert mounted.run([verb]) == ExitCode.OK
    assert "hello" in capsys.readouterr().out
    mounted.run(["self", verb])
    assert "hello" not in capsys.readouterr().out


def test_the_namespace_defaults_to_self():
    assert LifecycleSurface(product="x:y").namespace == "self"


def test_a_null_namespace_is_rejected():
    with pytest.raises(AppException):
        LifecycleSurface.load({"product": "x:y", "namespace": None})


@pytest.mark.parametrize("namespace", ["", "  ", "a b"])
def test_a_blank_namespace_is_rejected(namespace):
    with pytest.raises(AppException):
        app(namespace=namespace)


def test_an_unimportable_product_is_reported():
    with pytest.raises(AppException, match="lifecycle product"):
        build_tool_app(
            {
                "cli": {"name": "golden-tool"},
                "lifecycle": {"product": "no.such.module:PRODUCT"},
            }
        )


def greet(name: str = "world") -> None:
    """Greet someone, for a root command sharing a verb's name."""
    print(f"hello {name}")


def test_build_tool_app_answers_version(capsys):
    versioned = build_tool_app(
        {
            "cli": {"name": "golden-tool", "distribution": "rn-forge-tooling"},
            "lifecycle": {"product": f"{HERE}:PRODUCT"},
        }
    )
    assert versioned.run(["--version"]) == ExitCode.OK
    expected = importlib.metadata.version("rn-forge-tooling")
    assert capsys.readouterr().out == f"golden-tool {expected}\n"


SEEN: list = []


@pytest.fixture(autouse=True)
def reset_seen():
    SEEN.clear()
    yield
    SEEN.clear()


def installed_now() -> bool:
    return (Path(os.environ["RNF_HOME"]) / "bin/golden-tool").is_symlink()


def note_after_install(
    note: Annotated[str | None, Option("--note", help="A note.")] = None,
) -> None:
    SEEN.append((installed_now(), note))


def note_around_install(
    base: BaseCommand,
    note: Annotated[str | None, Option("--note", help="A note.")] = None,
) -> object:
    result = base()
    SEEN.append(type(result).__name__)
    return dataclasses.replace(result, hint="x")


def broken_doctor(base: BaseCommand) -> list[Finding]:
    findings = base()
    findings.append(Finding("tool.broken", Severity.ERROR, "broken"))
    return findings


def repair() -> None:
    """Repair the install.

    Args:
        none: unused.
    """
    SEEN.append("repair")


def install_args(tmp_path):
    return [
        "self",
        "install",
        "--archive",
        str(archive(tmp_path, "1.0.0")),
        "--version",
        "1.0.0",
    ]


def test_an_install_extension_adds_its_option_and_runs_after_the_install(tmp_path):
    commands = {"install": {"extend": f"{HERE}:note_after_install"}}
    code = app(commands=commands).run([*install_args(tmp_path), "--note", "n"])
    assert code == ExitCode.OK
    assert SEEN == [(True, "n")]


def test_an_install_extension_keeps_json_output_to_the_install_record(tmp_path, capsys):
    commands = {"install": {"extend": f"{HERE}:note_after_install"}}
    args = install_args(tmp_path)
    code = app(commands=commands).run(["--json", *args, "--note", "n"])
    assert code == ExitCode.OK
    assert json.loads(capsys.readouterr().out)["outcome"] == "installed"


def test_an_install_extension_taking_the_base_command_can_replace_the_result(
    tmp_path, capsys
):
    commands = {"install": {"extend": f"{HERE}:note_around_install"}}
    code = app(commands=commands).run(["--json", *install_args(tmp_path)])
    assert code == ExitCode.OK
    assert SEEN == ["InstallResult"]
    assert json.loads(capsys.readouterr().out)["hint"] == "x"


def test_a_failing_base_does_not_run_the_extension():
    commands = {"install": {"extend": f"{HERE}:note_after_install"}}
    code = app(commands=commands).run(
        ["self", "install", "--ref", "main", "--version", "1.0.0"]
    )
    assert code == ExitCode.USAGE
    assert SEEN == []


def test_a_target_adds_a_command_after_the_verbs(capsys):
    commands = {"repair": {"target": f"{HERE}:repair"}}
    assert app(commands=commands).run(["self", "repair"]) == ExitCode.OK
    assert SEEN == ["repair"]
    app(commands=commands).run(["self", "--help"])
    out = capsys.readouterr().out
    assert out.index("doctor") < out.index("repair")
    assert "Repair the install." in out
    assert "unused" not in out


@pytest.mark.parametrize(
    ("commands", "verbs", "name"),
    [
        ({"install": {"target": f"{HERE}:repair"}}, None, "install"),
        ({"repair": {"extend": f"{HERE}:note_after_install"}}, None, "repair"),
        (
            {
                "repair": {
                    "extend": f"{HERE}:note_after_install",
                    "target": f"{HERE}:repair",
                }
            },
            None,
            "repair",
        ),
        ({"repair": {}}, None, "repair"),
        ({"install": {"extend": f"{HERE}:note_after_install"}}, ["status"], "install"),
    ],
)
def test_an_invalid_command_declaration_names_the_entry(commands, verbs, name):
    with pytest.raises(AppException, match=rf"\[lifecycle\.commands\.{name}\]"):
        app(verbs=verbs, commands=commands)


def test_an_unimportable_extension_names_the_entry_and_the_path():
    commands = {"install": {"extend": f"{HERE}:missing"}}
    with pytest.raises(AppException, match=rf"commands\.install\].*{HERE}:missing"):
        app(commands=commands)


def test_a_doctor_extension_adds_a_finding_and_fails_the_command(capsys):
    commands = {"doctor": {"extend": f"{HERE}:broken_doctor"}}
    assert app(commands=commands).run(["self", "doctor"]) == 1
    assert capsys.readouterr().out.count("tool.broken") == 1


def note_before_verb(
    flag: Annotated[str | None, Option("--flag", help="A group option.")] = None,
) -> None:
    SEEN.append(("group", flag))


def note_around_group(base: BaseCommand) -> None:
    SEEN.append("around")


def test_a_group_extension_adds_its_option_and_runs_before_the_verb(capsys):
    code = app(extend=f"{HERE}:note_before_verb").run(["self", "--flag", "v", "status"])
    assert code == ExitCode.OK
    assert SEEN == [("group", "v")]
    assert "golden-tool" in capsys.readouterr().out


def test_a_group_extension_taking_the_base_command_is_rejected():
    with pytest.raises(AppException, match=r"\[lifecycle\] extend.*BaseCommand"):
        app(extend=f"{HERE}:note_around_group")


def test_an_unimportable_group_extension_names_the_entry_and_the_path():
    with pytest.raises(AppException, match=rf"\[lifecycle\] extend.*{HERE}:missing"):
        app(extend=f"{HERE}:missing")
