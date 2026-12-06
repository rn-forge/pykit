"""Tests for the replacement map shipped as package data."""

from __future__ import annotations

import importlib
import importlib.metadata
import re
import sys
import tomllib
from importlib.resources import files
from typing import Any

ENTRY_KEYS = {"name", "use", "since", "distribution"}


def load() -> dict[str, Any]:
    text = (
        files("rn_forge.tooling").joinpath("replaces.toml").read_text(encoding="utf-8")
    )
    return tomllib.loads(text)


def entries() -> list[dict[str, Any]]:
    return load().get("replace", [])


def resolve(dotted: str) -> object:
    parts = dotted.split(".")
    for end in range(len(parts), 0, -1):
        try:
            target: object = importlib.import_module(".".join(parts[:end]))
        except ImportError:
            continue
        for part in parts[end:]:
            try:
                target = getattr(target, part)
            except AttributeError as error:
                raise LookupError(dotted) from error
        return target
    raise LookupError(dotted)


def version_tuple(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split(".")[:3])


def test_schema_is_valid() -> None:
    data = load()
    assert data["schema"] == 1
    assert set(data) <= {"schema", "replace"}
    names = [entry["name"] for entry in entries()]
    for entry in entries():
        assert set(entry) <= ENTRY_KEYS
        assert {"name", "use", "since"} <= set(entry)
        assert re.fullmatch(r"\d+\.\d+\.\d+", entry["since"])
        assert entry["use"].startswith("rn_forge.tooling.")
    assert len(names) == len(set(names))


def test_distribution_matches_name() -> None:
    for entry in entries():
        if entry["name"].split(".")[0] in sys.stdlib_module_names:
            assert "distribution" not in entry
        else:
            assert importlib.metadata.distribution(entry["distribution"])


def test_every_name_resolves() -> None:
    for entry in entries():
        resolve(entry["name"])


def test_every_use_resolves() -> None:
    for entry in entries():
        resolve(entry["use"])


def test_since_is_not_after_the_package_version() -> None:
    current = version_tuple(importlib.metadata.version("rn-forge-tooling"))
    for entry in entries():
        assert version_tuple(entry["since"]) <= current


def test_file_is_importable_package_data() -> None:
    assert files("rn_forge.tooling").joinpath("replaces.toml").is_file()


def test_has_no_entries_yet() -> None:
    assert not entries()
