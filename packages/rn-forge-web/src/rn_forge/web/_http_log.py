"""Redacted log values for a request's headers, query and bodies."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any, cast
from urllib.parse import parse_qsl

from rn_forge.commons.fs.documents import JsonUtils
from rn_forge.commons.logging.redaction import REDACTED, redact

_BODY_LIMIT = 4096

_URL_HEADERS = frozenset({"content-location", "location", "referer"})
# An OIDC callback carries ``code``, and a signed URL the others; the default
# redaction policy does not match them.
_QUERY_SECRETS = frozenset({"code", "sig", "signature", "x-amz-signature"})


def headers(raw: object) -> dict[str, str]:
    """Return a raw ASGI header list as one redacted mapping.

    Names are lower case and repeated names are joined with ``", "``. A value of
    *raw* that is not a list or a tuple gives an empty mapping.
    """
    found: dict[str, str] = {}
    # Any other iterable could be read only once, and the server still needs it.
    if not isinstance(raw, (list, tuple)):
        return found
    for key, value in cast("Iterable[tuple[bytes, bytes]]", raw):
        name = key.decode("latin-1").lower()
        text = value.decode("latin-1")
        if name in _URL_HEADERS:
            text = _url(text)
        found[name] = f"{found[name]}, {text}" if name in found else text
    return redact(found)


def query(raw: str) -> str:
    """Return the query string *raw*, decoded and with its secrets redacted."""
    pairs: list[str] = []
    for name, value in parse_qsl(raw, keep_blank_values=True):
        if value and name.lower() in _QUERY_SECRETS:
            value = REDACTED
        else:
            value = redact(value, key=name)
        pairs.append(f"{redact(name)}={value}")
    return "&".join(pairs)


def _url(url: str) -> str:
    # Not urlsplit, which raises on a malformed host.
    base, hash_mark, fragment = url.partition("#")
    path, mark, params = base.partition("?")
    # An OAuth implicit-flow redirect carries its token in the fragment.
    if "?" in fragment:
        fragment = _url(fragment)
    elif "=" in fragment:
        fragment = query(fragment)
    return f"{path}{mark}{query(params)}{hash_mark}{fragment}"


class Body:
    """The size of one body, and as much of its start as can be logged."""

    def __init__(self) -> None:
        self.size = 0
        self._start = bytearray()

    def add(self, chunk: bytes) -> None:
        """Count *chunk*, the next part of the body."""
        self.size += len(chunk)
        self._start += chunk[: _BODY_LIMIT + 1 - len(self._start)]

    def fields(self, prefix: str, headers: Mapping[str, str]) -> dict[str, Any]:
        """Return the log fields for the body, named from *prefix*.

        Args:
            prefix: The name of the content field.
            headers: The headers sent with the body, as :func:`headers` gives
                them.

        Returns:
            No field for an empty body. Otherwise ``<prefix>.size``,
            ``<prefix>.type`` when there is a ``content-type``, the redacted
            content under *prefix* when it can be logged, and
            ``<prefix>.truncated`` when that content was cut.
        """
        if not self.size:
            return {}
        fields: dict[str, Any] = {f"{prefix}.size": self.size}
        media_type = headers.get("content-type", "").partition(";")[0].strip().lower()
        if media_type:
            fields[f"{prefix}.type"] = media_type
        if headers.get("content-encoding", "identity").strip().lower() != "identity":
            return fields
        if media_type == "application/json" or media_type.endswith("+json"):
            content = self._json()
            if content is not None:
                fields[prefix] = content
        elif media_type.startswith("text/"):
            content = self._text()
            if content is not None:
                fields[prefix] = content
                if self.size > _BODY_LIMIT:
                    fields[f"{prefix}.truncated"] = True
        return fields

    def _json(self) -> str | None:
        if self.size > _BODY_LIMIT:
            return None
        try:
            parsed = JsonUtils.load(self._start.decode())
            return JsonUtils.serialize(redact(parsed))
        except ValueError, RecursionError:
            return None

    def _text(self) -> str | None:
        text = self._start[:_BODY_LIMIT].decode(errors="replace")
        if self.size > _BODY_LIMIT:
            # Half a secret may not be recognised, so drop the cut word.
            end = max((i for i, char in enumerate(text) if char.isspace()), default=-1)
            if end < 0:
                return None
            text = text[:end]
        return redact(text)
