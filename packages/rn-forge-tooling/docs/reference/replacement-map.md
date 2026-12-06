# Replacement map

`rn_forge/tooling/replaces.toml` ships with the package and lists the raw
imports that `rn-forge-tooling` replaces. kiln reads it to ban those raw imports
in a consumer. The file has `schema = 1` and no entries.

It has none because `rn-forge-tooling` replaces no third-party import and no
standard-library name that can be banned as an import: `extract_archive` covers
one use of `tarfile` and `zipfile`, which stay free for everything else. An
entry lands the day a replacement does.

Each entry is a `[[replace]]` table with `name` (the dotted import name being
replaced), `use` (the dotted path of the replacement), `since` (the first
package version that ships `use`) and `distribution` (the PyPI distribution that
provides a third-party `name`).
