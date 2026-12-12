# Releasing — this repository's steps

[releasing.md](releasing.md) holds the generic steps; this page holds the steps
that are this repository's own.

## Before the release

### Dependabot updates

A package whose runtime or extra requirement changed gets a patch bump and a
changelog entry. Record the pull request numbers the release absorbed on the
release page.

### Internal ranges

Run `task ci:internal-ranges`. It reads each member's published dependencies
(`dependencies` and `optional-dependencies`, never dependency groups) and
requires each internal range's floor to admit the member's current version. A
ceiling is the member's own choice under [ADR-0004](../adr/ADR-0004.md) and no
tool enforces it: a breaking release of a dependency needs each dependent to
widen its ceiling, after its tests pass on the new version, and to be released
with it.

### Proving the uploads on TestPyPI

Dispatch the workflow by hand from the release branch, with `testpypi` set,
before the merge. It uploads every package to TestPyPI instead, skipping
versions already there, and creates no tags or releases.

## After the release

### Package documentation

Check each tagged package's docs at
`https://rn-forge.github.io/pykit/packages/<package>/latest/` show the new
version
([F9.9](../specs/epics/E1-E10/E9-release-readiness/F9.9-package-docs.md)). The
docs job deploys each package's site with `mike` to `gh-pages` under
`packages/<package>/<major>.<minor>/`, moving `latest` to it
([S9.9.4](../specs/epics/E1-E10/E9-release-readiness/F9.9-package-docs.md)).

### A resumed older tag

A resumed tag at an older commit is outside that run's automatic
external-install and docs checks. Verify its published assets and package docs,
then check its install and import by hand, substituting the package, version and
import module:

```bash
package=rn-forge-web
version=0.1.0
module=rn_forge.web
tmp=$(mktemp -d)
python3 -m venv "$tmp/venv"
"$tmp/venv/bin/pip" install -q "$package==$version"
"$tmp/venv/bin/python" -c "import $module"
```

### Yanking a bad version

PyPI never accepts a version twice, even after a delete, so a bad release is
fixed forward:

1. Yank the version on pypi.org (the project's *Manage* page, then *Options*).
   Installers stop choosing it unless a requirement pins it exactly.
1. Fix the problem on `main` and release the next patch version of the package.

## Setup that is specific to this repository

### A new package on PyPI

The workflow's token cannot create a PyPI project, so before a package's first
upload the owner creates the empty project from the `rn-forge` organization's
*Projects* page and attaches the trusted publisher (owner `rn-forge`, repository
`pykit`, workflow `ci.yml`, environment `pypi`). That page allows the
organization 10 new projects a day. Do not create a project by uploading with a
user token: that path has a lower personal limit, and Release 7 hit
`429 Too many new projects created` after four projects, still in force 90
minutes later. The limits cover new projects only, so uploading a version to an
existing project is unaffected. An empty project has no JSON API page, so check
it at `https://pypi.org/simple/<name>/`
([F21.3](../specs/epics/E21-E30/E21-pypi-distribution/F21.3-publish-from-release.md#registering-the-publishers)).
