"""Tests for the library types re-exported by the replacement modules."""

from __future__ import annotations

import subprocess
import sys
from importlib import import_module

import pytest

_OPTIONAL_LIBRARIES = {
    "rn_forge.commons.integration.resilience": "httpx",
    "rn_forge.commons.lang.settings": "pydantic_settings",
    "rn_forge.commons.logging.structlog": "structlog",
}


@pytest.mark.parametrize(
    ("module", "name", "source_module"),
    [
        ("rn_forge.commons.fs.documents", "TOMLDocument", "tomlkit"),
        ("rn_forge.commons.fs.documents", "CommentedMap", "ruamel.yaml.comments"),
        ("rn_forge.commons.integration.resilience", "Response", "httpx"),
        ("rn_forge.commons.integration.resilience", "AsyncClient", "httpx"),
        ("rn_forge.commons.runtime.console", "Console", "rich.console"),
        ("rn_forge.commons.logging.structlog", "BoundLogger", "structlog.stdlib"),
        ("rn_forge.commons.lang.settings", "SettingsConfigDict", "pydantic_settings"),
        ("rn_forge.commons.lang.dataclasses", "Config", "dacite"),
    ],
)
def test_type_is_importable_and_the_library_object(
    module: str, name: str, source_module: str
) -> None:
    if module in _OPTIONAL_LIBRARIES:
        pytest.importorskip(_OPTIONAL_LIBRARIES[module])
    reexporting = import_module(module)
    assert getattr(reexporting, name) is getattr(import_module(source_module), name)
    assert name in reexporting.__all__


def test_importing_a_reexport_needs_no_library_import_by_the_consumer() -> None:
    result = subprocess.run(
        [
            sys.executable,
            "-I",
            "-c",
            "from rn_forge.commons.fs.documents import TOMLDocument",
        ],
        check=False,
        capture_output=True,
    )
    assert result.returncode == 0
