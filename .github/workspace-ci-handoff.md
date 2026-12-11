# Handoff to kiln: discovered workspace CI

The handoff is complete. kiln generates the workflow
(`.github/workflows/ci.yml`) and the planner now lives in kiln-devops, so
`main.yml`, `rn-forge-devops`'s planner and the steps below describe retired
files.

pykit's CI no longer names its packages. The `rn-forge-devops` package reads the
uv workspace and plans every job, so the workflow can be copied unchanged into
any uv monorepo whose packages are released separately. This note is for
bringing it into kiln's golden templates. The design and its reasons are in
pykit's
`docs/specs/epics/E11-E20/E14-workspace-automation/F14.1-discovered-pipeline.md`.

## Files to copy verbatim

The planner is the `rn-forge-devops` package (`packages/rn-forge-devops`), not a
file to copy. A generated repository reaches it through the version kiln pins,
as kiln's
[F6.4](https://github.com/rn-forge/kiln/blob/feature/v1/docs/specs/epics/E6-rebuild-the-repos/F6.4-workspace-pipeline.md)
specifies, and runs it with `uv run` or `uvx`.

| pykit file | Template file | Notes |
| -- | -- | -- |
| `.github/workflows/main.yml` | same path | Has no repository-specific values. |
| `.github/actions/setup/action.yml` | same path | Installs uv; `sync` defaults to `"true"`, with `"false"` for jobs that build or install separately. |
| `.github/dependabot.yml` | same path | Checks GitHub Actions weekly and groups all updates. |

Retire any per-package job template, reusable package workflow, or
`changed_packages.py` or `check_django_extra.py` copy. In the workflow,
`uv run rn-forge-devops` becomes the pinned `uvx` call.

## What a generated repository provides

Required:

- A root `pyproject.toml` with `[tool.uv.workspace].members` (globs and
  `exclude` work) and a committed `uv.lock`. CI runs
  `uv sync --all-packages --all-extras --locked`.
- In each member, `[project].name` and `version`. Set
  `[tool.uv.build-backend].module-name` when the import name is not the
  project name with `-` changed to `_`.
- Package tests under `<member>/tests/`. Sonar only lists test directories that
  exist.

Optional, each turned on by the file existing:

| File | Turns on |
| -- | -- |
| `.importlinter` | The `lint-imports` gate |
| `sonar-project.properties` | The `sonar` job. Keep only the project key, organization and settings; do not list sources or tests, because CI passes them. Needs the `SONAR_TOKEN` secret. |
| `mkdocs.yml` (root), `<member>/mkdocs.yml` | The `docs` job: `mike` sites per package, then the root site built with `--strict`. Needs a `docs` dependency group and GitHub Pages. |

Optional `[tool.workspace-ci]` settings:

```toml
# root pyproject.toml
[tool.workspace-ci]
pytest-args = ["-m", "not slow"]            # every package's pytest run

[tool.workspace-ci.suites]                   # one workspace-wide pytest job per key
e2e = ["-q", "-m", "e2e"]

# a member's pyproject.toml
[tool.workspace-ci.postgres]
env = "MYPKG_TEST_DATABASE_URL"              # receives postgresql://ci:ci@localhost:5432/ci

[tool.workspace-ci.redis]
env = "MYPKG_TEST_REDIS_URL"                 # receives redis://localhost:6379/0

[tool.workspace-ci.smoke]                    # install from built wheels, one extra at a time
setup = "tests/smoke_setup.py"               # optional; runs before the imports
modules = ["my_pkg"]                         # imported in every smoke run
[tool.workspace-ci.smoke.extras]
redis = ["my_pkg.cache.redis"]               # one job per extra
```

pykit's own settings are in its root `pyproject.toml` and in
`packages/rn-forge-django/pyproject.toml`, which uses every package-level
setting.

## Assumptions baked into the workflow

- A published GitHub Release with its assets marks `<project-name>-v<version>`
  as shipped. On a push to `main`, an already published release is skipped; a
  tag without a published release is rebuilt from its tagged source; a missing
  tag is created at the pushed commit. A leftover draft is replaced after the
  build succeeds. Rerunning the original push run recovers a failed release; a
  manual dispatch builds only. Resumed releases at older commits need the
  runbook's manual install and docs checks.
- A push is planned from the last successful `main.yml` push run on `main`; a
  pull request uses its base SHA; a manual dispatch selects all packages. A
  missing or non-ancestor baseline selects all packages. The plan job needs
  `actions: read` to resolve the previous successful run.
- Packages are installed from
  `git+<server>/<repo>@<tag>#subdirectory=<member dir>`, derived from the run.
  There is no PyPI publishing.
- A change under `docs/` selects no package; any other change outside the
  members selects every package. The prefix list is `UNSCOPED` in
  `rn_forge.devops.ci`.
- The docs job's step that copies package sites from `gh-pages` into the root
  site expects members under `packages/`.
- The services are `postgres:17` and `redis:7`; no other is supported.

## Setting up a repository

- Branch protection: make **`ci-ok`** the only required check. Matrix job names
  such as `verify (<name>)` change as packages are added.
- The workflow needs `contents: write` for publishing releases, and Pages
  permissions for the docs job. Both are already declared per job.

## Checking a generated repository

```bash
uv run rn-forge-devops plan        # every package; prints each job's matrix
actionlint .github/workflows/main.yml
uv run rn-forge-devops smoke <package> <extra>
```

After that, a pull request run should show one `verify` job per changed package
and its dependents, with `ci-ok` passing.
