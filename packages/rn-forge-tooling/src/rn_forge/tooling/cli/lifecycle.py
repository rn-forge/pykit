"""Typer commands for a declared tool lifecycle."""

from __future__ import annotations

import inspect
import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from functools import partial
from pathlib import Path
from typing import Annotated, Any, Self, cast

import typer
from rn_forge.cli import (
    CliApp,
    CliGroup,
    CliOptions,
    CliSurface,
    Option,
    UsageError,
    YesOption,
    extend,
    renders,
)
from rn_forge.cli.extend import takes_base_command
from rn_forge.commons.exceptions import AppException
from rn_forge.commons.findings import Finding
from rn_forge.commons.fs.documents import DocumentUtils
from rn_forge.commons.lang.dataclasses import DataclassMixin
from rn_forge.commons.lang.utils import AppUtils
from rn_forge.commons.runtime.console import OutputMode, console
from rn_forge.tooling.install import lifecycle
from rn_forge.tooling.install.home import ToolHome
from rn_forge.tooling.install.product import ToolProduct
from rn_forge.tooling.install.release import LocalArchive

__all__ = [
    "VERBS",
    "LifecycleCommand",
    "LifecycleSurface",
    "build_tool_app",
    "lifecycle_commands",
]

LIFECYCLE_KEY = "lifecycle"
"""The table :meth:`LifecycleSurface.load` reads by default."""


@dataclass(frozen=True, slots=True)
class LifecycleCommand(DataclassMixin):
    """A declared ``[lifecycle.commands.<name>]`` entry.

    Exactly one of *extend* and *target* is set: *extend* names a lifecycle
    verb and adds to it, *target* names a command of the tool's own.

    Args:
        name: The verb extended, or the name of the added command.
        extend: Import path of the extension function for the verb *name*.
        target: Import path of the command function added under the name.
    """

    name: str
    extend: str | None = None
    target: str | None = None


@dataclass(frozen=True, slots=True)
class LifecycleSurface(DataclassMixin):
    """A declared ``[lifecycle]`` table: which verbs a tool exposes, and where.

    Args:
        product: Import path of the :class:`ToolProduct` the verbs act on.
        verbs: Which of :data:`VERBS` to expose. Default: all six.
        namespace: Sub-command group the verbs are mounted under. Default:
            ``"self"``, giving ``<tool> self status``. The verbs cannot be
            mounted at the root.
        commands: Entries from ``[lifecycle.commands.<name>]``, in
            declaration order. Default: none.
        extend: Import path of a function whose options go on the group
            itself and which runs before any verb. Default: none.
    """

    product: str
    verbs: tuple[str, ...] = field(default_factory=lambda: VERBS)
    namespace: str = "self"
    commands: tuple[LifecycleCommand, ...] = ()
    extend: str | None = None

    def __post_init__(self) -> None:
        unknown = [verb for verb in self.verbs if verb not in VERBS]
        if unknown:
            raise AppException(
                "Unknown lifecycle verb(s): {} (expected any of {})",
                ", ".join(unknown),
                ", ".join(VERBS),
            )
        duplicates = _duplicates(self.verbs)
        if duplicates:
            raise AppException("Duplicate lifecycle verb(s): {}", ", ".join(duplicates))
        if not self.namespace.strip() or any(char.isspace() for char in self.namespace):
            raise AppException("Invalid lifecycle namespace: {!r}", self.namespace)
        for command in self.commands:
            self._check_command(command)

    def _check_command(self, command: LifecycleCommand) -> None:
        entry = f"[lifecycle.commands.{command.name}]"
        if (command.extend is None) == (command.target is None):
            raise AppException("{} needs exactly one of extend and target", entry)
        if command.target is not None and command.name in VERBS:
            raise AppException(
                "{} target cannot replace a lifecycle verb; use extend", entry
            )
        if command.extend is not None:
            if command.name not in VERBS:
                raise AppException("{} extend names no lifecycle verb", entry)
            if command.name not in self.verbs:
                raise AppException("{} extends a verb not in verbs", entry)

    @classmethod
    def load(
        cls, source: str | Path | Mapping[str, Any], *, key: str = LIFECYCLE_KEY
    ) -> Self:
        """Read a lifecycle surface from a config document or an in-memory mapping.

        Args:
            source: A path to a TOML/YAML/JSON document, or an already-parsed
                mapping. Either may be the whole document (with the table
                under *key*) or the table itself.
            key: The table the surface lives under. Ignored when *source* is
                already the table.

        Raises:
            AppException: The document has no *key* table, or a declared
                value does not match its field's type.
        """
        data = (
            dict(source) if isinstance(source, Mapping) else DocumentUtils.read(source)
        )
        if key in data:
            table = data[key]
            if not isinstance(table, Mapping):
                raise AppException("[{}] must be a table", key)
            data = dict(cast(Mapping[str, Any], table))
        elif "product" not in data:
            raise AppException("No [{}] table to build lifecycle verbs from", key)
        if "verbs" in data:
            verbs = data["verbs"]
            if not isinstance(verbs, list) or not all(
                isinstance(verb, str) for verb in cast(list[object], verbs)
            ):
                raise AppException("Lifecycle verbs must be a list of strings")
        if "commands" in data:
            data["commands"] = _load_commands(data["commands"], key)
        return cls.from_dict(dict(data))


def build_tool_app(
    source: str | Path | Mapping[str, Any],
    *,
    cli_key: str = "cli",
    lifecycle_key: str = LIFECYCLE_KEY,
    **typer_kwargs: Any,
) -> CliApp:
    """Build the application a repository's ``[cli]`` and ``[lifecycle]`` tables describe.

    This is the entry point for an installable tool. It builds the generic
    application `rn-forge-cli` describes from ``[cli]``, then — when the
    document also has a *lifecycle_key* table — mounts this module's verbs on
    top of it under `LifecycleSurface.namespace`, ``self`` by default.

    Args:
        source: A path to the configuration document, or an already-parsed
            mapping. See :meth:`~rn_forge.cli.CliSurface.load`.
        cli_key: The table the generic surface lives under.
        lifecycle_key: The table the lifecycle verbs live under. A document
            without this table builds a plain application.
        **typer_kwargs: Forwarded to the :class:`~rn_forge.cli.CliApp`
            constructor.

    Raises:
        AppException: Either table is malformed, the namespace or a verb
            collides with a declared command name, or the product cannot be
            imported.
    """
    document = (
        dict(source) if isinstance(source, Mapping) else DocumentUtils.read(source)
    )
    surface = CliSurface.load(document, key=cli_key)
    app = CliApp.from_surface(surface, **typer_kwargs)
    if lifecycle_key not in document:
        return app

    declared = LifecycleSurface.load(document, key=lifecycle_key)
    occupied = {declared.namespace}
    collisions = occupied & {command.name for command in surface.commands}
    if collisions:
        raise AppException(
            "Duplicate command name(s): {}", ", ".join(sorted(collisions))
        )

    try:
        product = AppUtils.import_string(declared.product)
    except Exception as error:
        raise AppException(
            "Cannot import lifecycle product {!r}: {}", declared.product, error
        ) from error
    extensions: dict[str, Callable[..., Any]] = {}
    targets: list[tuple[str, Callable[..., Any]]] = []
    for entry in declared.commands:
        if entry.extend is not None:
            extensions[entry.name] = _import_callable(
                f"[lifecycle.commands.{entry.name}] extend", entry.extend
            )
        elif entry.target is not None:
            targets.append(
                (
                    entry.name,
                    _import_callable(
                        f"[lifecycle.commands.{entry.name}] target", entry.target
                    ),
                )
            )
    commands = lifecycle_commands(product, declared.verbs, extensions=extensions)
    if declared.extend is not None:
        group_extension = _import_callable("[lifecycle] extend", declared.extend)
        if takes_base_command(group_extension):
            raise AppException(
                "[lifecycle] extend {!r} cannot take a BaseCommand parameter",
                declared.extend,
            )
        commands.callback()(group_extension)
    for name, target in targets:
        commands.command(name, help=_help_text(target))(target)
    app.add_typer(
        commands,
        name=declared.namespace,
        help="Install, upgrade and check this tool itself.",
    )
    return app


def _load_commands(value: Any, key: str) -> tuple[LifecycleCommand, ...]:
    """Turn a ``commands`` table of tables into entries, in declaration order."""
    if not isinstance(value, Mapping):
        raise AppException("[{}.commands] must be a table of tables", key)
    entries: list[LifecycleCommand] = []
    for name, entry in cast(Mapping[str, Any], value).items():
        if not isinstance(entry, Mapping):
            raise AppException("[{}.commands.{}] must be a table", key, name)
        fields = cast(Mapping[str, Any], entry)
        unknown = sorted(set(fields) - {"extend", "target"})
        if unknown or not all(isinstance(item, str) for item in fields.values()):
            raise AppException(
                "[{}.commands.{}] may hold only extend and target, as strings",
                key,
                name,
            )
        entries.append(LifecycleCommand(name=name, **fields))
    return tuple(entries)


def _import_callable(entry: str, path: str) -> Callable[..., Any]:
    """Import the callable the lifecycle table entry *entry* names."""
    try:
        target = AppUtils.import_string(path)
    except Exception as error:
        raise AppException("Cannot import {} {!r}: {}", entry, path, error) from error
    if not callable(target):
        raise AppException("{} {!r} is not callable", entry, path)
    return cast(Callable[..., Any], target)


_SECTION = re.compile(
    r"^(?:Args|Arguments|Returns|Raises|Yields|Examples|Note):\s*$", re.MULTILINE
)


def _help_text(target: Callable[..., Any]) -> str | None:
    """The docstring of *target* up to its first section header."""
    doc = inspect.getdoc(target) or ""
    header = _SECTION.search(doc)
    return (doc[: header.start()] if header else doc).rstrip() or None


def _duplicates(names: Iterable[str]) -> list[str]:
    """Names appearing more than once, in first-seen order."""
    seen: set[str] = set()
    repeated: list[str] = []
    for name in names:
        if name in seen and name not in repeated:
            repeated.append(name)
        seen.add(name)
    return repeated


def _emit(record: DataclassMixin, text: str) -> None:
    """Print *record* as JSON in ``--json`` mode, *text* otherwise."""
    if console.mode is OutputMode.JSON:
        console.emit(record.as_dict())
    else:
        console.success("{}", text)


def _load_emit_path() -> None:
    """Import what printing a result needs, before the running environment is deleted."""
    console.rich.render_str("{}")


def _emit_install(result: lifecycle.InstallResult, product: ToolProduct) -> None:
    """Emit an install's result, then any ``env.sh`` warning and the source hint."""
    _emit(result, _install_text(result))
    if console.mode is OutputMode.JSON:
        return
    if result.env == "foreign":
        console.warning(
            "{} has no rn-forge schema line; left it alone",
            ToolHome(product.name).env_path,
        )
    if result.hint:
        console.info("{}", result.hint)


def _install_command(product: ToolProduct) -> Callable[..., Any]:
    @renders(partial(_emit_install, product=product))
    def install(
        version: Annotated[
            str | None,
            Option("--version", help="Version to install. Default: latest."),
        ] = None,
        archive: Annotated[
            Path | None,
            Option("--archive", help="Install from a local archive instead."),
        ] = None,
        force: Annotated[
            bool,
            Option(
                "--force",
                help="Reinstall the active version; not the one this command runs from.",
            ),
        ] = False,
        ref: Annotated[
            str | None,
            Option(
                "--ref",
                help="Install a branch, tag or commit of the product's GitHub repository.",
            ),
        ] = None,
    ) -> lifecycle.InstallResult:
        """Install a release and make it the active version."""
        if ref is not None and (version is not None or archive is not None):
            raise UsageError("--ref cannot be combined with --version or --archive")
        source = None
        if archive is not None:
            if version is None:
                raise UsageError("--archive needs --version")
            source = LocalArchive(archive, version)
        return lifecycle.install(
            product, version=version, source=source, force=force, ref=ref
        )

    return install


def _upgrade_command(product: ToolProduct) -> Callable[..., Any]:
    @renders(partial(_emit_install, product=product))
    def upgrade() -> lifecycle.InstallResult:
        """Install the latest release, or the recorded ref's current commit, over the current install."""
        return lifecycle.upgrade(product)

    return upgrade


def _uninstall_command(product: ToolProduct) -> Callable[..., Any]:
    def render(result: lifecycle.InstallResult) -> None:
        if result.outcome != "removed":
            text = f"{product.name} is not installed"
        elif result.kept:
            text = f"{product.name} removed; kept its data in {result.kept}"
        else:
            text = f"{product.name} removed"
        _emit(result, text)

    @renders(render)
    def uninstall(yes: YesOption = False) -> lifecycle.InstallResult:
        """Remove every installed version and everything the install put in place."""
        if not CliOptions.current(yes=yes).yes and not console.confirm(
            f"Remove {product.name} and every installed version?"
        ):
            raise typer.Abort()
        _load_emit_path()
        return lifecycle.uninstall(product)

    return uninstall


def _render_cleanup(result: lifecycle.CleanupResult) -> None:
    _emit(result, f"removed {len(result.removed)} version(s), kept {result.kept}")


def _cleanup_command(product: ToolProduct) -> Callable[..., Any]:
    @renders(_render_cleanup)
    def cleanup(yes: YesOption = False) -> lifecycle.CleanupResult:
        """Remove every installed version except the active one."""
        planned = lifecycle.cleanup(product, dry_run=True)
        if planned.removed and not (
            CliOptions.current(yes=yes).yes
            or console.confirm(
                f"Remove {', '.join(planned.removed)} (keeping {planned.kept})?"
            )
        ):
            raise typer.Abort()
        return lifecycle.cleanup(product)

    return cleanup


def _render_status(result: lifecycle.InstallStatus) -> None:
    installed = result.installed or "none"
    if result.commit is not None:
        installed = (
            f"{result.package_version or installed} "
            f"({result.ref} @ {result.commit[:12]})"
        )
    _emit(
        result,
        f"{result.product} {result.version} — installed: {installed} ({result.home})",
    )


def _status_command(product: ToolProduct) -> Callable[..., Any]:
    @renders(_render_status)
    def status() -> lifecycle.InstallStatus:
        """Show the running version and what is installed."""
        return lifecycle.status(product)

    return status


def _render_doctor(findings: list[Finding]) -> int | None:
    if console.mode is OutputMode.JSON:
        console.emit({"findings": [finding.as_dict() for finding in findings]})
    else:
        for finding in findings:
            # `markup=False`: a finding's `[code]` is not Rich markup, and
            # the code is the part a reader searches for.
            console.print(f"{finding.severity}: {finding}", markup=False)
    return 1 if any(finding.is_error for finding in findings) else None


def _doctor_command(product: ToolProduct) -> Callable[..., Any]:
    @renders(_render_doctor)
    def doctor() -> list[Finding]:
        """Check the install and the product's own health."""
        return lifecycle.doctor(product)

    return doctor


def _install_text(result: lifecycle.InstallResult) -> str:
    if result.outcome == "already-current":
        return f"{result.product} {result.version} is already active"
    return (
        f"{result.product} {result.version} installed (was {result.previous or 'none'})"
    )


_COMMANDS: dict[str, Callable[[ToolProduct], Callable[..., Any]]] = {
    "install": _install_command,
    "upgrade": _upgrade_command,
    "uninstall": _uninstall_command,
    "cleanup": _cleanup_command,
    "status": _status_command,
    "doctor": _doctor_command,
}
"""Command builders in ``--help`` order."""

VERBS = tuple(_COMMANDS)
"""Every verb this module can mount, in ``--help`` order."""


def lifecycle_commands(
    product: ToolProduct,
    verbs: Sequence[str] = VERBS,
    *,
    extensions: Mapping[str, Callable[..., Any]] | None = None,
) -> CliGroup:
    """Return a command group holding *verbs* as commands over *product*.

    Args:
        product: The product the commands act on.
        verbs: Which of :data:`VERBS` to include.
        extensions: Extension functions by verb, each composed with its verb
            through :func:`rn_forge.cli.extend`.

    Raises:
        AppException: *product* is not a :class:`ToolProduct`, a verb is not
            one of :data:`VERBS`, or an extension names a verb not in *verbs*.
    """
    if not isinstance(product, ToolProduct):  # pyright: ignore[reportUnnecessaryIsInstance] - named by a config string
        raise AppException("{!r} is not a ToolProduct", product)
    unknown = sorted(set(verbs) - set(VERBS))
    if unknown:
        raise AppException("Unknown lifecycle verb(s): {}", ", ".join(unknown))

    extensions = extensions or {}
    unselected = sorted(set(extensions) - set(verbs))
    if unselected:
        raise AppException(
            "Extension(s) for verb(s) not selected: {}", ", ".join(unselected)
        )

    app = CliGroup(no_args_is_help=False)
    for verb, build in _COMMANDS.items():
        if verb in verbs:
            command = build(product)
            if verb in extensions:
                command = extend(command, extensions[verb])
            app.command(verb)(command)
    return app
