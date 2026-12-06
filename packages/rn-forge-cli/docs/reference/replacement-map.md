# Replacement map

`rn_forge/cli/replaces.toml` ships with the package and lists the raw imports
that `rn-forge-cli` replaces. kiln reads it to ban those raw imports in a
consumer, so the consumer uses the `rn-forge-cli` name instead.

| `name` | `use` | `since` | `distribution` |
| -- | -- | -- | -- |
| `typer.Option` | `rn_forge.cli.params.Option` | `0.2.3` | `typer` |
| `typer.Argument` | `rn_forge.cli.params.Argument` | `0.2.3` | `typer` |
| `typer.Typer` | `rn_forge.cli.app.CliGroup` | `0.2.3` | `typer` |

The file has `schema = 1`, then one `[[replace]]` table per entry with `name`
(the dotted import name being replaced), `use` (the dotted path of the
replacement), `since` (the first package version that ships `use`) and
`distribution` (the PyPI distribution that provides a third-party `name`).
