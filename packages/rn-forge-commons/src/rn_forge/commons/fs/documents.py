"""JSON, YAML, and TOML serialization and round-trip document editing.

Plain reads return regular mappings and discard comments. Round-trip reads use
``ruamel.yaml`` or ``tomlkit`` to preserve comments and formatting across an
edit. YAML also supports multi-document streams.
"""

from __future__ import annotations

import json
import tomllib
from collections.abc import Mapping, MutableMapping
from dataclasses import asdict, is_dataclass
from datetime import date, datetime, time
from decimal import Decimal
from enum import Enum, StrEnum
from importlib.resources.abc import Traversable
from io import StringIO
from pathlib import Path, PurePath
from typing import Any, Self, cast

import tomlkit
from rn_forge.commons.exceptions import AppException
from rn_forge.commons.fs.paths import PathUtils
from rn_forge.commons.lang.collections import DictUtils
from rn_forge.commons.logging import AppLogger
from ruamel.yaml import YAML
from ruamel.yaml.comments import CommentedMap
from ruamel.yaml.emitter import Emitter
from tomlkit import TOMLDocument
from tomlkit.items import AoT, InlineTable
from tomlkit.items import Array as TomlArray

_LOGGER = AppLogger.get_logger(__name__)

__all__ = [
    "CommentedMap",
    "ConfigFormat",
    "DocumentError",
    "DocumentUtils",
    "JsonUtils",
    "TOMLDocument",
    "YamlUtils",
]


class DocumentError(AppException):
    """A configuration document cannot be read, parsed, or encoded."""


class ConfigFormat(StrEnum):
    """A configuration document's serialization format."""

    TOML = "toml"
    YAML = "yaml"
    JSON = "json"

    @classmethod
    def of(cls, path: Path, override: str | None = None) -> Self:
        """Resolve the format from *path*'s suffix, or *override* if given.

        ``.yml`` is treated as an alias for ``yaml``.

        Raises:
            DocumentError: The resolved suffix does not match a known format.
        """
        raw = (override or path.suffix.lstrip(".")).lower()
        raw = "yaml" if raw == "yml" else raw
        try:
            return cls(raw)
        except ValueError:
            raise DocumentError("Unsupported document format: {!r}", raw) from None


# ---------------------------------------------------------------------------
# JsonUtils — JSON load / serialize / file I/O
# ---------------------------------------------------------------------------
class JsonUtils:
    """JSON helpers with dataclass-aware serialisation and file I/O."""

    @staticmethod
    def load(text: str, *, root_key: str | None = None) -> Any:
        """Parse a JSON string and return the resulting Python object.

        Args:
            text: Raw JSON text.
            root_key: When provided, return only the value at this top-level
                key from the parsed object.

        Returns:
            The parsed Python object, or the value at *root_key* if given.

        Raises:
            json.JSONDecodeError: If *text* is not valid JSON.
            KeyError: If *root_key* is provided but absent from the parsed
                object.
        """
        _LOGGER.trace(
            "JsonUtils.load | root_key={} | text_length={}",
            root_key,
            len(text),
        )
        try:
            obj = json.loads(text)
        except Exception:
            _LOGGER.exception(  # noqa: PLE1205  # brace-style log format
                "JsonUtils.load failed | root_key={} | text_length={}",
                root_key,
                len(text),
            )
            raise
        if root_key is not None:
            _LOGGER.trace("JsonUtils.load selecting root key | root_key={}", root_key)
            return obj[root_key]
        return obj

    @staticmethod
    def serialize(obj: Any, **kwargs: Any) -> str:
        """Serialise *obj* to a JSON string.

        Dataclasses are automatically converted via ``dataclasses.asdict()``.
        Other non-serialisable objects fall back to ``repr()``.

        Args:
            obj: The Python object to serialise.
            **kwargs: Forwarded to :func:`json.dumps` (e.g. ``indent``,
                ``sort_keys``).

        Returns:
            A JSON string representation of *obj*.
        """
        kwargs.setdefault("default", _json_default)
        _LOGGER.trace(
            "JsonUtils.serialize | type={} | kwargs={}",
            type(obj).__name__,
            sorted(kwargs),
        )
        try:
            return json.dumps(obj, **kwargs)
        except Exception:
            _LOGGER.exception(  # noqa: PLE1205  # brace-style log format
                "JsonUtils.serialize failed | type={}",
                type(obj).__name__,
            )
            raise

    @staticmethod
    def read_file(path: str | Path, *, encoding: str | None = None) -> Any:
        """Read and parse a JSON file.

        Args:
            path: Path to the ``.json`` file.
            encoding: Text encoding passed to :meth:`~pathlib.Path.read_text`.
                Defaults to the platform default when ``None``.

        Returns:
            The parsed Python object.

        Raises:
            FileNotFoundError: If *path* does not exist.
            json.JSONDecodeError: If the file content is not valid JSON.
        """
        _LOGGER.verbose("JsonUtils.read_file | path={} | encoding={}", path, encoding)
        try:
            return JsonUtils.load(Path(path).read_text(encoding=encoding))
        except Exception:
            _LOGGER.exception("JsonUtils.read_file failed | path={}", path)  # noqa: PLE1205  # brace-style log format
            raise

    @staticmethod
    def write_file(
        obj: Any,
        path: str | Path,
        *,
        indent: str | int = "\t",
        encoding: str | None = None,
        **kwargs: Any,
    ) -> Path:
        """Serialise *obj* to JSON and write to *path*, creating parents as needed.

        Args:
            obj: The Python object to serialise.
            path: Destination file path.
            indent: Indentation for pretty-printing. Defaults to a tab
                character (``"\\t"``).
            encoding: Text encoding for the output file. Defaults to the
                platform default when ``None``.
            **kwargs: Additional keyword arguments forwarded to
                :meth:`JsonUtils.serialize`.

        Returns:
            The resolved :class:`~pathlib.Path` that was written.
        """
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        _LOGGER.verbose(
            "JsonUtils.write_file | path={} | indent={} | type={}",
            p,
            indent,
            type(obj).__name__,
        )
        try:
            p.write_text(
                JsonUtils.serialize(obj, indent=indent, **kwargs),
                encoding=encoding,
            )
        except Exception:
            _LOGGER.exception("JsonUtils.write_file failed | path={}", p)  # noqa: PLE1205  # brace-style log format
            raise
        return p


# ---------------------------------------------------------------------------
# YamlUtils — YAML load / serialize / file I/O (safe mode, ruamel.yaml)
# ---------------------------------------------------------------------------


class YamlUtils:
    """YAML helpers with multi-document support and file I/O.

    Backed by ``ruamel.yaml`` in ``typ="safe"`` mode: only standard YAML tags
    are loaded and emitted, so untrusted input cannot instantiate arbitrary
    Python objects. Use :class:`DocumentUtils` when comments and formatting
    must survive a round trip.
    """

    @staticmethod
    def load(text: str, *, root_key: str | None = None) -> Any:
        """Parse a YAML string and return the resulting Python object.

        Args:
            text: Raw YAML text.
            root_key: When provided, return only the value at this top-level
                key from the parsed document.

        Returns:
            The parsed Python object, or the value at *root_key* if given.
            An empty document yields ``None``.

        Raises:
            ruamel.yaml.YAMLError: If *text* is not valid YAML.
            KeyError: If *root_key* is provided but absent from the parsed
                document.
        """
        _LOGGER.trace(
            "YamlUtils.load | root_key={} | text_length={}", root_key, len(text)
        )
        try:
            obj = _yaml_load(_safe_yaml(), text)
        except Exception:
            _LOGGER.exception(  # noqa: PLE1205  # brace-style log format
                "YamlUtils.load failed | root_key={} | text_length={}",
                root_key,
                len(text),
            )
            raise
        if root_key is not None:
            _LOGGER.trace("YamlUtils.load selecting root key | root_key={}", root_key)
            return obj[root_key]
        return obj

    @staticmethod
    def load_all(text: str) -> list[Any]:
        """Parse a multi-document YAML string.

        Args:
            text: Raw YAML text containing one or more ``---``-separated
                documents.

        Returns:
            A list of parsed Python objects, one per non-empty document.

        Raises:
            ruamel.yaml.YAMLError: If *text* is not valid YAML.
        """
        _LOGGER.trace("YamlUtils.load_all | text_length={}", len(text))
        try:
            docs = _yaml_load_all(_safe_yaml(), text)
        except Exception:
            _LOGGER.exception("YamlUtils.load_all failed | text_length={}", len(text))  # noqa: PLE1205  # brace-style log format
            raise
        return [doc for doc in docs if doc is not None]

    @staticmethod
    def serialize(obj: Any, *, sort_keys: bool = False, **kwargs: Any) -> str:
        """Serialise *obj* to a YAML string.

        Args:
            obj: The Python object to serialise. Only standard YAML types are
                supported; dataclasses must be converted first (e.g. via
                :meth:`~rn_forge.commons.lang.dataclasses.DataclassMixin.as_dict`).
            sort_keys: Sort mapping keys in the output. Defaults to ``False``,
                preserving insertion order.
            **kwargs: Set as attributes on the underlying ``ruamel.yaml.YAML``
                instance (e.g. ``indent``, ``width``, ``allow_unicode``,
                ``default_flow_style``).

        Returns:
            The YAML representation of *obj*, block-style by default.

        Raises:
            ruamel.yaml.YAMLError: If *obj* contains a type the safe
                representer cannot emit.
        """
        _LOGGER.trace(
            "YamlUtils.serialize | type={} | sort_keys={}",
            type(obj).__name__,
            sort_keys,
        )
        yaml = _safe_yaml(sort_keys=sort_keys, **kwargs)
        stream = StringIO()
        try:
            _yaml_dump(yaml, obj, stream)
        except Exception:
            _LOGGER.exception(  # noqa: PLE1205  # brace-style log format
                "YamlUtils.serialize failed | type={}", type(obj).__name__
            )
            raise
        return stream.getvalue()

    @staticmethod
    def serialize_all(*objs: Any, sort_keys: bool = False, **kwargs: Any) -> str:
        """Serialise *objs* to a single multi-document YAML string.

        Args:
            *objs: The Python objects to serialise, one document each.
            sort_keys: Sort mapping keys in the output. Defaults to ``False``.
            **kwargs: Set as attributes on the underlying ``ruamel.yaml.YAML``
                instance.

        Returns:
            The ``---``-separated YAML representation of *objs*.

        Raises:
            ruamel.yaml.YAMLError: If any object contains a type the safe
                representer cannot emit.
        """
        _LOGGER.trace("YamlUtils.serialize_all | count={}", len(objs))
        yaml = _safe_yaml(sort_keys=sort_keys, **kwargs)
        stream = StringIO()
        try:
            _yaml_dump_all(yaml, objs, stream)
        except Exception:
            _LOGGER.exception("YamlUtils.serialize_all failed | count={}", len(objs))  # noqa: PLE1205  # brace-style log format
            raise
        return stream.getvalue()

    @staticmethod
    def read_file(
        path: str | Path,
        *,
        root_key: str | None = None,
        encoding: str | None = None,
    ) -> Any:
        """Read and parse a YAML file.

        Args:
            path: Path to the ``.yaml`` / ``.yml`` file.
            root_key: When provided, return only the value at this top-level
                key from the parsed document.
            encoding: Text encoding passed to :meth:`~pathlib.Path.read_text`.
                Defaults to the platform default when ``None``.

        Returns:
            The parsed Python object, or the value at *root_key* if given.

        Raises:
            FileNotFoundError: If *path* does not exist.
        """
        _LOGGER.verbose(
            "YamlUtils.read_file | path={} | root_key={} | encoding={}",
            path,
            root_key,
            encoding,
        )
        try:
            return YamlUtils.load(
                Path(path).read_text(encoding=encoding), root_key=root_key
            )
        except Exception:
            _LOGGER.exception("YamlUtils.read_file failed | path={}", path)  # noqa: PLE1205  # brace-style log format
            raise

    @staticmethod
    def read_file_all(path: str | Path, *, encoding: str | None = None) -> list[Any]:
        """Read and parse a multi-document YAML file.

        Args:
            path: Path to the ``.yaml`` / ``.yml`` file.
            encoding: Text encoding passed to :meth:`~pathlib.Path.read_text`.
                Defaults to the platform default when ``None``.

        Returns:
            A list of parsed Python objects, one per non-empty YAML document
            in the file.

        Raises:
            FileNotFoundError: If *path* does not exist.
        """
        _LOGGER.verbose(
            "YamlUtils.read_file_all | path={} | encoding={}", path, encoding
        )
        try:
            return YamlUtils.load_all(Path(path).read_text(encoding=encoding))
        except Exception:
            _LOGGER.exception("YamlUtils.read_file_all failed | path={}", path)  # noqa: PLE1205  # brace-style log format
            raise

    @staticmethod
    def write_file(
        obj: Any,
        path: str | Path,
        *,
        encoding: str | None = None,
        **kwargs: Any,
    ) -> Path:
        """Serialise *obj* to YAML and write to *path*, creating parents as needed.

        Args:
            obj: The Python object to serialise.
            path: Destination file path.
            encoding: Text encoding for the output file. Defaults to the
                platform default when ``None``.
            **kwargs: Additional keyword arguments forwarded to
                :meth:`YamlUtils.serialize`.

        Returns:
            The resolved :class:`~pathlib.Path` that was written.
        """
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        _LOGGER.verbose(
            "YamlUtils.write_file | path={} | type={}",
            p,
            type(obj).__name__,
        )
        try:
            p.write_text(YamlUtils.serialize(obj, **kwargs), encoding=encoding)
        except Exception:
            _LOGGER.exception("YamlUtils.write_file failed | path={}", p)  # noqa: PLE1205  # brace-style log format
            raise
        return p


# ---------------------------------------------------------------------------
# DocumentUtils — suffix-dispatched plain and round-trip document I/O
# ---------------------------------------------------------------------------


class DocumentUtils:
    """Config documents addressed by path, with an optional round-trip mode.

    The *plain* methods (:meth:`loads`, :meth:`dumps`, :meth:`read`,
    :meth:`write`) produce ordinary ``dict``/``list``/scalar trees and discard
    comments. The *document* methods (:meth:`read_document`,
    :meth:`write_document`, :meth:`update`) keep the backing library's own
    containers, so comments and formatting survive an edit.
    """

    # -- plain mappings (comments discarded) --------------------------------

    @staticmethod
    def loads(text: str, fmt: ConfigFormat | str) -> dict[str, Any]:
        """Parse *text* in format *fmt* into a plain, comment-free mapping.

        Raises:
            DocumentError: *text* is invalid for *fmt*, or its root is not a
                mapping.
        """
        fmt = ConfigFormat(fmt)
        try:
            match fmt:
                case ConfigFormat.TOML:
                    value: Any = tomllib.loads(text)
                case ConfigFormat.YAML:
                    value = YamlUtils.load(text)
                    if value is None:
                        value = {}
                case ConfigFormat.JSON:
                    value = JsonUtils.load(text)
        except Exception as exc:
            raise DocumentError(
                "Invalid {} document: {}", fmt.value.upper(), exc
            ) from exc
        if not isinstance(value, Mapping):
            raise DocumentError("Document root must be a mapping")
        return _to_plain_mapping(cast(Mapping[Any, Any], value))

    @staticmethod
    def dumps(
        data: Mapping[str, Any],
        fmt: ConfigFormat | str,
        *,
        header: str | None = None,
        multiline_arrays: bool = False,
    ) -> str:
        """Serialize *data* in format *fmt*, in a stable, human-readable form.

        Args:
            data: The mapping to serialize.
            fmt: The output format.
            header: Comment text without markers, written before the document
                with each line prefixed by ``# ``. TOML and YAML only.
            multiline_arrays: Write each non-empty TOML array one element per
                line. YAML and JSON already do, and ignore it.

        Raises:
            DocumentError: *header* is given for JSON.
        """
        fmt = ConfigFormat(fmt)
        if header is not None and fmt is ConfigFormat.JSON:
            raise DocumentError("JSON has no comments; header is not supported")
        plain = _to_plain_mapping(data)
        match fmt:
            case ConfigFormat.TOML:
                if multiline_arrays:
                    document = tomlkit.parse(tomlkit.dumps(plain))
                    DocumentUtils.multiline_arrays(document)
                    body = tomlkit.dumps(document)
                else:
                    body = tomlkit.dumps(plain)
            case ConfigFormat.YAML:
                body = YamlUtils.serialize(plain, default_flow_style=False)
            case ConfigFormat.JSON:
                body = _json_document(plain)
        if header is None:
            return body
        comment = "".join(
            f"# {line}\n" if line else "#\n" for line in header.split("\n")
        )
        return comment + body

    @staticmethod
    def multiline_arrays(document: Any, *key_paths: str) -> None:
        """Format arrays of a round-trip TOML *document* one element per line.

        With no *key_paths*, every non-empty array is formatted, found through
        tables and the tables of arrays of tables. With *key_paths* (dotted, as
        in :meth:`DictUtils.get`), only the arrays at those paths are formatted;
        a path that is missing or not a non-empty array is skipped. Inline table
        elements are rewritten with ``{ key = value }`` spacing.

        Args:
            document: A round-trip TOML document, such as the result of
                :meth:`read_document` or ``tomlkit.parse``.
            *key_paths: Dotted paths of the arrays to format.
        """
        if not key_paths:
            _multiline_tables(document)
            return
        for key_path in key_paths:
            value = DictUtils.get(document, key_path)
            if isinstance(value, TomlArray) and value:
                _multiline_array(value)

    @staticmethod
    def read(
        source: str | Path | Traversable, *, missing_ok: bool = False
    ) -> dict[str, Any]:
        """Read and parse the document at *source* into a plain mapping.

        Args:
            source: The document file, or a package resource.
            missing_ok: When ``True``, a missing file returns ``{}`` instead
                of raising.

        Raises:
            DocumentError: *source* does not exist (and ``missing_ok=False``),
                or the document is invalid; the message starts with *source*.

        Example:
            ``DocumentUtils.read(files("my_tool").joinpath("defaults.toml"))``
        """
        if isinstance(source, str):
            source = Path(source)
        if not source.is_file():
            if missing_ok:
                return {}
            raise DocumentError("Document does not exist: {}", source)
        text = source.read_text(encoding="utf-8")
        try:
            return DocumentUtils.loads(text, ConfigFormat.of(Path(source.name)))
        except DocumentError as exc:
            raise DocumentError("{}: {}", source, exc.message) from exc

    @staticmethod
    def write(
        path: str | Path,
        data: Mapping[str, Any],
        *,
        header: str | None = None,
        multiline_arrays: bool = False,
    ) -> None:
        """Atomically write *data* to *path*, formatted per its suffix.

        *header* and *multiline_arrays* are as in :meth:`dumps`.
        """
        p = Path(path)
        text = DocumentUtils.dumps(
            data,
            ConfigFormat.of(p),
            header=header,
            multiline_arrays=multiline_arrays,
        )
        PathUtils.atomic_write(text, p)

    # -- round-trip documents (comments and style preserved) -----------------

    @staticmethod
    def read_document(path: str | Path) -> Any:
        """Read *path* as a round-trip document, preserving comments and style.

        Raises:
            DocumentError: The document is invalid for its resolved format or
                its root is not a mapping.
        """
        p = Path(path)
        text = p.read_text(encoding="utf-8")
        fmt = ConfigFormat.of(p)
        try:
            match fmt:
                case ConfigFormat.TOML:
                    document: Any = tomlkit.loads(text)
                case ConfigFormat.YAML:
                    document = _yaml_load(_round_trip_yaml(), text)
                    if document is None:
                        document = {}
                case ConfigFormat.JSON:
                    document = json.loads(text)
        except Exception as exc:
            raise DocumentError("Invalid document {}: {}", p, exc) from exc
        if not isinstance(document, Mapping):
            raise DocumentError("Document root must be a mapping: {}", p)
        return cast(Mapping[str, Any], document)

    @staticmethod
    def serialize_document(path: str | Path, document: Any) -> str:
        """The text :meth:`write_document` would write for a round-trip *document*."""
        fmt = ConfigFormat.of(Path(path))
        match fmt:
            case ConfigFormat.TOML:
                return tomlkit.dumps(document)
            case ConfigFormat.YAML:
                stream = StringIO()
                _yaml_dump(_round_trip_yaml(), document, stream)
                return stream.getvalue()
            case ConfigFormat.JSON:
                return _json_document(document)

    @staticmethod
    def write_document(path: str | Path, document: Any) -> None:
        """Atomically write a round-trip *document* without flattening it."""
        p = Path(path)
        PathUtils.atomic_write(DocumentUtils.serialize_document(p, document), p)

    @staticmethod
    def update(path: str | Path, updates: Mapping[str, Any]) -> None:
        """Deep-update the document at *path* with *updates*, preserving comments.

        Creates *path* (via :meth:`write`) if it does not yet exist.

        Raises:
            DocumentError: The existing document's root is not a mutable
                mapping.
        """
        p = Path(path)
        if not p.exists():
            DocumentUtils.write(p, updates)
            return
        document = DocumentUtils.read_document(p)
        if not isinstance(document, MutableMapping):
            raise DocumentError("Document root must be a mutable mapping")
        _deep_update_document(cast(MutableMapping[str, Any], document), updates)
        DocumentUtils.write_document(p, document)

    @staticmethod
    def append_to_array(document: Any, key: str, fields: Mapping[str, Any]) -> None:
        """Append one table built from *fields* to the array-of-tables at *key*.

        Creates the array if *key* is absent. Intended for TOML documents —
        appending to an array-of-tables without disturbing surrounding
        comments is fiddly enough to be worth solving once.
        """
        table = tomlkit.table()
        for field_key, value in fields.items():
            if value is not None:
                table[field_key] = value
        existing: Any = document.get(key)
        if existing is None:
            array_of_tables: Any = tomlkit.aot()
            array_of_tables.append(table)
            document[key] = array_of_tables
        else:
            existing.append(table)


# ---------------------------------------------------------------------------
# Module-level helpers
# ---------------------------------------------------------------------------


def _json_document(value: Any) -> str:
    """Serialize *value* as sorted, indented JSON with a trailing newline."""
    return json.dumps(value, indent=2, sort_keys=True) + "\n"


def _multiline_tables(node: Any) -> None:
    """Format every non-empty array under *node*, recursing through tables."""
    for value in node.values():
        if isinstance(value, TomlArray):
            if value:
                _multiline_array(value)
        elif isinstance(value, AoT):
            for table in cast(list[Any], value):
                _multiline_tables(table)
        elif isinstance(value, Mapping) and not isinstance(value, InlineTable):
            _multiline_tables(value)


def _multiline_array(array: TomlArray) -> None:
    """Write *array* one element per line, with ``{ key = value }`` tables."""
    for index, element in enumerate(cast(list[Any], array)):
        if isinstance(element, InlineTable):
            pairs = cast(Mapping[str, Any], element)
            fields = ", ".join(
                f"{tomlkit.key(k).as_string()} = {cast(Any, tomlkit.item(v)).as_string()}"
                for k, v in pairs.items()
            )
            array[index] = tomlkit.parse(f"x = {{ {fields} }}")["x"]
    array.multiline(True)


def _safe_yaml(*, sort_keys: bool = False, **kwargs: Any) -> YAML:
    """Build a safe-mode ``YAML`` instance, block-style and insertion-ordered."""
    yaml = YAML(typ="safe")
    # libyaml loads; its emitter folds lines differently and rejects width=sys.maxsize.
    yaml.Emitter = Emitter
    yaml.default_flow_style = False
    yaml.representer.sort_base_mapping_type_on_output = sort_keys
    for name, value in kwargs.items():
        setattr(yaml, name, value)
    return yaml


def _round_trip_yaml() -> YAML:
    """Build a round-trip ``YAML`` instance that preserves comments and style."""
    yaml = YAML(typ="rt")
    yaml.default_flow_style = False
    yaml.preserve_quotes = True
    return yaml


def _yaml_load(yaml: YAML, text: str) -> Any:
    """Load one YAML document. Isolates ruamel's partially-unknown ``load`` type."""
    return cast(Any, yaml).load(text)


def _yaml_load_all(yaml: YAML, text: str) -> list[Any]:
    """Load every YAML document in *text*."""
    return list(cast(Any, yaml).load_all(text))


def _yaml_dump(yaml: YAML, data: object, stream: StringIO) -> None:
    """Dump one YAML document. Isolates ruamel's partially-unknown ``dump`` type."""
    cast(Any, yaml).dump(data, stream)


def _yaml_dump_all(yaml: YAML, documents: tuple[Any, ...], stream: StringIO) -> None:
    """Dump *documents* as a ``---``-separated YAML stream."""
    cast(Any, yaml).dump_all(documents, stream)


def _to_plain(value: Any) -> Any:
    """Recursively coerce a tomlkit/ruamel container tree into plain dict/list/scalars."""
    if isinstance(value, Mapping):
        mapping = cast(Mapping[Any, Any], value)
        return {str(key): _to_plain(item) for key, item in mapping.items()}
    if isinstance(value, (list, tuple)):
        sequence = cast("list[Any] | tuple[Any, ...]", value)
        return [_to_plain(item) for item in sequence]
    return value


def _to_plain_mapping(value: Mapping[Any, Any]) -> dict[str, Any]:
    return cast(dict[str, Any], _to_plain(value))


def _deep_update_document(
    target: MutableMapping[str, Any], updates: Mapping[str, Any]
) -> None:
    """Deep-merge *updates* into *target* in place, preserving untouched keys' comments.

    Deliberately not :meth:`~rn_forge.commons.lang.collections.DictUtils.merge`:
    that helper is ``dict``-typed and deep-copies override values, which would
    replace the tomlkit/ruamel containers here with plain ones and discard the
    comments attached to them.
    """
    for key, value in updates.items():
        current = target.get(key)
        if isinstance(current, MutableMapping) and isinstance(value, Mapping):
            _deep_update_document(
                cast(MutableMapping[str, Any], current), cast(Mapping[str, Any], value)
            )
        else:
            target[key] = value


def _json_default(obj: object) -> Any:
    """Default JSON serialiser.

    dataclass -> dict, ``PurePath`` -> str, ``Enum`` -> its value,
    date/datetime/time -> ISO 8601, set/frozenset -> sorted list,
    ``Decimal`` -> float, otherwise ``repr()``.
    """
    if is_dataclass(obj) and not isinstance(obj, type):
        return asdict(obj)
    if isinstance(obj, PurePath):
        return str(obj)
    if isinstance(obj, Enum):
        return obj.value
    if isinstance(obj, (datetime, date, time)):
        return obj.isoformat()
    if isinstance(obj, (set, frozenset)):
        return sorted(cast(set[Any], obj), key=repr)
    if isinstance(obj, Decimal):
        return float(obj)
    return repr(obj)
