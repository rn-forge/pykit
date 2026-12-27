"""Public API for ``rn_forge.commons``.

Import from this package when you want the common helpers without reaching
into individual modules::

    from rn_forge.commons import AppLogger, Config, DictUtils, JsonUtils

    logger = AppLogger.initialize(root_logger_name="my-service")
    cfg = Config("config")
    logger.info("database.host={}", cfg.get("database.host"))

The re-export surface covers configuration, collections, dataclasses,
logging, subprocesses, task execution, and general utility helpers.
"""

# Modules are grouped by kind of mechanism (lang, fs, logging, runtime,
# integration); public class names are unaffected and stay re-exported here.
# The developer-tooling surface lives in two packages that depend on this one:
# `rn-forge-cli` (Typer wiring, standard options, exit codes) and
# `rn-forge-tooling` holds the lifecycle verbs and install mechanics.
# `generation` and `text` are imported directly, never through this facade: it
# imports eagerly, so a re-export here would load them for every commons user.
# There are deliberately no compatibility re-exports in either direction.

from rn_forge.commons.config import Config
from rn_forge.commons.exceptions import AppException
from rn_forge.commons.findings import Finding, Severity
from rn_forge.commons.fs.blocks import ManagedBlock
from rn_forge.commons.fs.documents import (
    ConfigFormat,
    DocumentError,
    DocumentUtils,
    JsonUtils,
    YamlUtils,
)
from rn_forge.commons.fs.hashing import ContentHash
from rn_forge.commons.fs.locks import DirectoryLock, atomic_symlink
from rn_forge.commons.fs.paths import PathUtils
from rn_forge.commons.fs.state import StateStore
from rn_forge.commons.integration.messaging import (
    AsyncMessageBus,
    HandlerRegistry,
    InMemoryMessageBus,
    MessageBus,
)
from rn_forge.commons.integration.objects import (
    AsyncObjectStore,
    InMemoryObjectStore,
    ObjectNotFound,
    ObjectStore,
)
from rn_forge.commons.integration.secrets import (
    AsyncSecretStore,
    EnvSecretStore,
    SecretNotFound,
    SecretStore,
)
from rn_forge.commons.lang.collections import (
    DictUtils,
    ListUtils,
    MergeResult,
)
from rn_forge.commons.lang.dataclasses import (
    DataclassMixin,
    LenientDataclassMixin,
    StrictDataclassMixin,
)
from rn_forge.commons.lang.reflection import ReflectUtils
from rn_forge.commons.lang.types import JsonValue
from rn_forge.commons.lang.utils import AppUtils, Base64
from rn_forge.commons.logging import (
    REDACTED,
    AppLogger,
    LoggingConfig,
    LogOptions,
    RedactFilter,
    RedactionPolicy,
    log_options,
    redact,
)
from rn_forge.commons.runtime.actor import ThreadActor
from rn_forge.commons.runtime.commands import (
    NOT_FOUND,
    CommandResult,
    CommandRunner,
    SubprocessRunner,
)
from rn_forge.commons.runtime.console import AppConsole, OutputMode, console
from rn_forge.commons.runtime.environment import Environment
from rn_forge.commons.runtime.jobs import CancelToken, JobCancelled, JobRunner
from rn_forge.commons.runtime.plugins import EntryPointLoader, PluginError
from rn_forge.commons.runtime.subprocess import Process
from rn_forge.commons.runtime.tasks import (
    Failed,
    Settled,
    Succeeded,
    Task,
    TaskPool,
)

__all__ = [
    "NOT_FOUND",
    "REDACTED",
    "AppConsole",
    "AppException",
    "AppLogger",
    "AppUtils",
    "AsyncMessageBus",
    "AsyncObjectStore",
    "AsyncSecretStore",
    "Base64",
    "CancelToken",
    "CommandResult",
    "CommandRunner",
    "Config",
    "ConfigFormat",
    "ContentHash",
    "DataclassMixin",
    "DictUtils",
    "DirectoryLock",
    "DocumentError",
    "DocumentUtils",
    "EntryPointLoader",
    "EnvSecretStore",
    "Environment",
    "Failed",
    "Finding",
    "HandlerRegistry",
    "InMemoryMessageBus",
    "InMemoryObjectStore",
    "JobCancelled",
    "JobRunner",
    "JsonUtils",
    "JsonValue",
    "LenientDataclassMixin",
    "ListUtils",
    "LogOptions",
    "LoggingConfig",
    "ManagedBlock",
    "MergeResult",
    "MessageBus",
    "ObjectNotFound",
    "ObjectStore",
    "OutputMode",
    "PathUtils",
    "PluginError",
    "Process",
    "RedactFilter",
    "RedactionPolicy",
    "ReflectUtils",
    "SecretNotFound",
    "SecretStore",
    "Settled",
    "Severity",
    "StateStore",
    "StrictDataclassMixin",
    "SubprocessRunner",
    "Succeeded",
    "Task",
    "TaskPool",
    "ThreadActor",
    "YamlUtils",
    "atomic_symlink",
    "console",
    "log_options",
    "redact",
]
