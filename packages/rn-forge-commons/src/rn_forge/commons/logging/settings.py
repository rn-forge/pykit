"""Logging configuration read from environment variables.

Provides:

- :class:`LogSettings` — an :class:`~rn_forge.commons.lang.settings.EnvSettings`
  that an application's settings class extends, with
  :meth:`LogSettings.initialize_logging` to configure logging from it.

Requires the ``settings`` extra. Not imported by
:mod:`rn_forge.commons.logging` or ``rn_forge.commons``; import this module
directly.

Example::

    from pydantic_settings import SettingsConfigDict
    from rn_forge.commons.logging.settings import LogSettings

    class AppSettings(LogSettings):
        model_config = SettingsConfigDict(env_prefix="APP_")

    logger = AppSettings.load().initialize_logging("my-service")
"""

from __future__ import annotations

import logging
from typing import Annotated, Any, Literal

import verboselogs
from pydantic import BeforeValidator, Field
from rn_forge.commons.lang.settings import EnvSettings
from rn_forge.commons.logging.logger import TRACE, AppLogger
from rn_forge.commons.logging.options import (
    LogOptions,
    _set_log_options,  # pyright: ignore[reportPrivateUsage]
)

__all__ = ["LogSettings"]

_LEVELS = {
    "TRACE": TRACE,
    "SPAM": verboselogs.SPAM,
    "DEBUG": logging.DEBUG,
    "VERBOSE": verboselogs.VERBOSE,
    "INFO": logging.INFO,
    "NOTICE": verboselogs.NOTICE,
    "WARNING": logging.WARNING,
    "SUCCESS": verboselogs.SUCCESS,
    "ERROR": logging.ERROR,
    "CRITICAL": logging.CRITICAL,
    "OFF": logging.CRITICAL + 1,
}


def _parse_level(value: Any) -> Any:
    if not isinstance(value, str):
        return value
    level = _LEVELS.get(value.upper())
    if level is None:
        raise ValueError(f"expected one of {', '.join(_LEVELS)}")
    return level


_Level = Annotated[int, BeforeValidator(_parse_level)]


class LogSettings(EnvSettings):
    """Logging settings; each field is a variable under the subclass's prefix.

    A level is given by name, in any case: ``TRACE``, ``SPAM``, ``DEBUG``,
    ``VERBOSE``, ``INFO``, ``NOTICE``, ``WARNING``, ``SUCCESS``, ``ERROR``,
    ``CRITICAL`` or ``OFF``, which lets nothing pass. Code may also pass an
    ``int``. The area fields set the level of the ``rn_forge.<area>`` logger.

    Attributes:
        log_level: Level of every logger without one of its own. Default
            ``INFO``.
        log_format: ``text`` or ``json``. Default ``text``.
        log_stream: The console's stream, ``stdout`` or ``stderr``. Default
            unset, which is stdout with
            :func:`~rn_forge.commons.startup.initialize_app` and stderr
            otherwise.
        log_http: Level of ``rn_forge.http``. Default unset, which follows
            *log_level*.
        log_sql: Level of ``rn_forge.sql``. Default unset.
        log_jobs: Level of ``rn_forge.jobs``. Default unset.
        log_actor: Level of ``rn_forge.actor``. Default unset.
        log_process: Level of ``rn_forge.process``. Default unset.
        log_client: Level of ``rn_forge.client``. Default unset.
        log_http_bodies: Log request and response bodies, at ``DEBUG``. Default
            ``false``.
        log_sql_parameters: Log bound values. Default ``false``.
        log_slow_ms: Milliseconds after which a statement or an actor call is
            slow; ``0`` turns the check off. Default ``500``.
        log_hung_seconds: Seconds after which a request with no response yet is
            reported as hung; ``0`` turns the check off. Default ``30``.
        log_file_max_bytes: Size at which the log file rotates. Default
            ``10485760``.
        log_file_backups: Number of rotated files kept. Default ``5``.
    """

    log_level: _Level = logging.INFO
    log_format: Literal["text", "json"] = "text"
    log_stream: Literal["stdout", "stderr"] | None = None
    log_http: _Level | None = None
    log_sql: _Level | None = None
    log_jobs: _Level | None = None
    log_actor: _Level | None = None
    log_process: _Level | None = None
    log_client: _Level | None = None
    log_http_bodies: bool = False
    log_sql_parameters: bool = False
    log_slow_ms: int = Field(500, ge=0)
    log_hung_seconds: float = Field(30, ge=0)
    log_file_max_bytes: int = Field(10_485_760, ge=0)
    log_file_backups: int = Field(5, ge=0)

    def initialize_logging(self, root_logger_name: str, **kwargs: Any) -> AppLogger:
        """Configure logging and the process's options from these settings.

        Calls :meth:`AppLogger.initialize` with the settings, with trace IDs and
        with text fields appended. An argument passed here wins over the
        setting. ``update_loggers`` is merged: ``httpx`` at ``WARNING`` and
        ``stamina`` at ``ERROR``, each at the overall level when that is higher,
        then the areas that are set, then the caller's, later ones winning.

        When logging is already configured and ``force_reconfigure`` is not
        true, nothing changes.

        Args:
            root_logger_name: Name for the root application logger.
            **kwargs: Other arguments of :meth:`AppLogger.initialize`; ``None``
                means not passed.

        Returns:
            The logger :meth:`AppLogger.initialize` returns.
        """
        if AppLogger.is_configured() and not kwargs.get("force_reconfigure"):
            return AppLogger.get_logger(root_logger_name)

        passed = {name: value for name, value in kwargs.items() if value is not None}
        areas = {
            "rn_forge.http": self.log_http,
            "rn_forge.sql": self.log_sql,
            "rn_forge.jobs": self.log_jobs,
            "rn_forge.actor": self.log_actor,
            "rn_forge.process": self.log_process,
            "rn_forge.client": self.log_client,
        }
        level = passed.get("level", self.log_level)
        update_loggers: dict[str, int] = {
            "httpx": max(logging.WARNING, level),
            # Its retry warning holds the full URL.
            "stamina": max(logging.ERROR, level),
            **{name: area for name, area in areas.items() if area is not None},
            **passed.get("update_loggers", {}),
        }
        arguments: dict[str, Any] = {
            "level": self.log_level,
            "use_json": self.log_format == "json",
            "file_max_bytes": self.log_file_max_bytes,
            "file_backups": self.log_file_backups,
            "enable_otel_correlation": True,
            "append_fields": True,
            "stream": self.log_stream,
            **passed,
            "update_loggers": update_loggers,
        }
        logger = AppLogger.initialize(root_logger_name=root_logger_name, **arguments)
        _set_log_options(
            LogOptions(
                http_bodies=self.log_http_bodies,
                sql_parameters=self.log_sql_parameters,
                slow_ms=self.log_slow_ms,
                hung_seconds=self.log_hung_seconds,
            )
        )
        return logger
