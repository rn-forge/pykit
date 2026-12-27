"""Logging mechanisms: the configured stdlib front end and its structlog façade.

:mod:`~rn_forge.commons.logging.logger` owns process-wide initialisation and the
:class:`AppLogger` every package logs through; :mod:`~rn_forge.commons.logging.structlog`
(behind the ``structlog`` extra) binds context on top of the same handlers.
:mod:`~rn_forge.commons.logging.settings` (behind the ``settings`` extra, and not
imported here) configures them from environment variables, and
:mod:`~rn_forge.commons.logging.options` holds its switches that are not levels.
:mod:`~rn_forge.commons.logging.redaction` replaces secrets in log values, and
:mod:`~rn_forge.commons.logging.server` replaces the server's access log.

The curated names below are re-exported from :mod:`rn_forge.commons` as well.
"""

from __future__ import annotations

from rn_forge.commons.logging.logger import (
    TRACE,
    AppLogger,
    BraceLogRecord,
    EnrichFilter,
    LoggingConfig,
    RedactFilter,
)
from rn_forge.commons.logging.options import LogOptions, log_options
from rn_forge.commons.logging.redaction import REDACTED, RedactionPolicy, redact
from rn_forge.commons.logging.server import replace_server_access_log

__all__ = [
    "REDACTED",
    "TRACE",
    "AppLogger",
    "BraceLogRecord",
    "EnrichFilter",
    "LogOptions",
    "LoggingConfig",
    "RedactFilter",
    "RedactionPolicy",
    "log_options",
    "redact",
    "replace_server_access_log",
]
