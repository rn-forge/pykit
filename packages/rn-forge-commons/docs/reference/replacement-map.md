# Replacement map

`rn_forge/commons/replaces.toml` lists the raw imports that `rn-forge-commons`
replaces, each with the name to use instead. It ships as package data and is
read with `importlib.resources.files("rn_forge.commons")`; there is no accessor
API. kiln reads it to ban the raw import in a consumer.

## Schema

```toml
schema = 1

[[replace]]
name = "shutil.rmtree"
use = "rn_forge.commons.fs.paths.PathUtils.delete"
since = "0.1.0"
```

- `schema`: the integer `1`. The only top-level keys are `schema` and `replace`.
- `name`: the dotted import name of a whole module (`tomlkit`) or of one member
  (`rich.markup.escape`). Unique within the file.
- `use`: the dotted path of the replacement. It begins with `rn_forge.commons.`.
- `since`: the version of `rn-forge-commons` that first shipped `use`, as
  `<major>.<minor>.<patch>`.
- `distribution`: the PyPI distribution that provides `name`. Present for a
  third-party `name`, absent for a standard-library one.

A file with no `[[replace]]` table is valid.

## Rules

- **Only shipped replacements.** An entry exists only for a replacement that a
  released version of the package contains. `since` is the first release whose
  code holds `use`.
- **An entry bans exactly what pykit covers.** A whole module is a `name` only
  when the wrapper covers everything a consumer needs from it. Otherwise each
  covered member is its own entry and the rest of the module stays allowed.
  The whole-module entries are `yaml`, `ruamel`, `tomlkit`, `markdown` and
  `markdown_it`.
- **Importable names only.** A raw method call such as `Path.write_text` cannot
  be banned as an import, so it is not an entry.

A consumer's `raw_imports` escape hatch is for a single seam, such as one
process adapter. A gap in the map is a missing entry or a missing replacement,
never a reason to widen the escape hatch.

## Guarantees

The package tests check that the schema is valid, that every `name` and `use`
resolves by importing the longest importable prefix and reading the remaining
segments as attributes, that every `distribution` is installed, that `since` is
not after the package version, and that the file is readable as package data.

## Re-exported types

Each module that holds a replacement re-exports the types of the mapped library
that the replacement returns or needs, under the library's own name, so a
consumer never imports the library only to annotate or configure.

| Module | Re-exported name | Is |
| -- | -- | -- |
| `rn_forge.commons.fs.documents` | `TOMLDocument` | `tomlkit.TOMLDocument` |
| `rn_forge.commons.fs.documents` | `CommentedMap` | `ruamel.yaml.comments.CommentedMap` |
| `rn_forge.commons.integration.resilience` | `Response` | `httpx.Response` |
| `rn_forge.commons.integration.resilience` | `AsyncClient` | `httpx.AsyncClient` |
| `rn_forge.commons.runtime.console` | `Console` | `rich.console.Console` |
| `rn_forge.commons.logging.structlog` | `BoundLogger` | `structlog.stdlib.BoundLogger` |
| `rn_forge.commons.lang.settings` | `SettingsConfigDict` | `pydantic_settings.SettingsConfigDict` |
| `rn_forge.commons.lang.dataclasses` | `Config` | `dacite.Config` |

`rn_forge.commons.lang.dataclasses.Config` is not
`rn_forge.commons.config.Config`.
