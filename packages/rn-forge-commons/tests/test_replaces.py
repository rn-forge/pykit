"""Tests for the rn_forge.commons replacement map."""

from __future__ import annotations

import importlib
import importlib.metadata
import re
import sys
import tomllib
from importlib.resources import files
from typing import Any

import pytest

PREFIX = "rn_forge.commons."


def _load() -> dict[str, Any]:
    text = (
        files("rn_forge.commons").joinpath("replaces.toml").read_text(encoding="utf-8")
    )
    return tomllib.loads(text)


def resolve(dotted: str) -> object:
    """Import the longest importable prefix of ``dotted``, then walk the rest."""
    parts = dotted.split(".")
    for end in range(len(parts), 0, -1):
        try:
            obj: object = importlib.import_module(".".join(parts[:end]))
        except ImportError:
            continue
        for part in parts[end:]:
            try:
                obj = getattr(obj, part)
            except AttributeError as exc:
                raise LookupError(dotted) from exc
        return obj
    raise LookupError(dotted)


def _version_tuple(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split("."))


@pytest.fixture(scope="module")
def data() -> dict[str, Any]:
    return _load()


@pytest.fixture(scope="module")
def entries(data: dict[str, Any]) -> list[dict[str, Any]]:
    return data.get("replace", [])


def test_schema_is_valid(data: dict[str, Any], entries: list[dict[str, Any]]) -> None:
    assert data["schema"] == 1
    assert set(data) <= {"schema", "replace"}
    for entry in entries:
        assert set(entry) <= {"name", "use", "since", "distribution"}
        assert {"name", "use", "since"} <= set(entry)
        assert re.fullmatch(r"\d+\.\d+\.\d+", entry["since"])
        assert entry["use"].startswith(PREFIX)
    names = [entry["name"] for entry in entries]
    assert len(names) == len(set(names))


def test_distribution_matches_name(entries: list[dict[str, Any]]) -> None:
    for entry in entries:
        if entry["name"].split(".")[0] in sys.stdlib_module_names:
            assert "distribution" not in entry
        else:
            assert importlib.metadata.distribution(entry["distribution"])


def test_every_name_resolves(entries: list[dict[str, Any]]) -> None:
    for entry in entries:
        resolve(entry["name"])


def test_every_use_resolves(entries: list[dict[str, Any]]) -> None:
    for entry in entries:
        resolve(entry["use"])


def test_since_is_not_after_the_package_version(entries: list[dict[str, Any]]) -> None:
    current = _version_tuple(importlib.metadata.version("rn-forge-commons"))
    for entry in entries:
        assert _version_tuple(entry["since"]) <= current


def test_file_is_importable_package_data() -> None:
    assert files("rn_forge.commons").joinpath("replaces.toml").is_file()


def test_document_parsers_are_banned_as_whole_modules(
    entries: list[dict[str, Any]],
) -> None:
    yaml_utils = "rn_forge.commons.fs.documents.YamlUtils"
    markdown_utils = "rn_forge.commons.text.markdown.MarkdownUtils"
    expected = [
        ("yaml", yaml_utils, "0.5.0", "PyYAML"),
        ("ruamel", yaml_utils, "0.5.0", "ruamel.yaml"),
        (
            "tomlkit",
            "rn_forge.commons.fs.documents.DocumentUtils",
            "0.5.0",
            "tomlkit",
        ),
        ("markdown", markdown_utils, "0.7.0", "markdown"),
        ("markdown_it", markdown_utils, "0.7.0", "markdown-it-py"),
    ]
    names = [entry["name"] for entry in entries]
    start = names.index("ruamel.yaml.YAML") + 1
    window = entries[start : start + len(expected)]
    assert [
        (e["name"], e["use"], e["since"], e.get("distribution")) for e in window
    ] == expected
