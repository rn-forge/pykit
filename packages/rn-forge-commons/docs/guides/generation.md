# Generation

Two kinds of user share this engine: a tool that writes a repository's standard
files, and an application that writes the files it owns into a directory. Both
want a plan before any write, a diff, an atomic apply with rollback, and drift
detection. Import it directly; `rn_forge.commons` does not re-export it.

`rn_forge.commons.generation` is the engine behind "write a repository's
standard files, and refuse to silently clobber a hand edit". It decides what a
write *would* do before doing anything, and makes a batch of writes
all-or-nothing.

## Artifacts

Every artifact declares who owns its bytes:

| Kind | Owner | Hand edits are |
| -- | -- | -- |
| `MANAGED` | the generator owns the whole file | drift |
| `SEEDED` | written once if absent, then the repository's | expected — never inspected |
| `BLOCK` | the generator owns one fenced block inside a repo-owned file | drift, inside the block only |
| `KEYS` | the generator owns named key paths inside a JSON or TOML file | drift, at the owned paths only |

```python
from rn_forge.commons.fs.blocks import ManagedBlock
from rn_forge.commons.generation import Artifact, ArtifactKind

taskfile = Artifact(path="Taskfile.yml", kind=ArtifactKind.MANAGED, content=rendered)
ignore = Artifact(
    path=".gitignore",
    kind=ArtifactKind.BLOCK,
    content=".tmp/\n",
    block=ManagedBlock("golden-tool"),
)
```

A block artifact's `content` is the block *body*, not the whole file: everything
outside the markers is preserved byte for byte.

## Key paths in a shared file

A file such as an application's `settings.json` is written by the application
too, so neither `MANAGED` (every added key is drift) nor `BLOCK` (JSON has no
comments) fits it. A `KEYS` artifact owns only the dotted key paths it names:

```python
settings = Artifact(
    path="settings.json",
    kind=ArtifactKind.KEYS,
    content="",
    keys={"editor.theme": "dark", "formatter.args": ["--strict"]},
)
```

- Paths use the `DictUtils` dotted form, and `\.` escapes a literal dot.
- A value is owned whole: a list or table is compared and written as a unit.
- Only the owned paths are hashed, so a key the application adds elsewhere is
  not drift, while a hand edit to an owned value is.
- Applying sets the owned paths and leaves every other key. Dropping a path from
  the render removes it and prunes any table left empty. Removing the artifact
  removes every owned key but never deletes the file.
- JSON is written with sorted keys, so key order is not preserved; TOML keeps
  its comments and order. YAML is not supported.
- A keys artifact cannot share a path with a block or a whole-file artifact.
- `diff(root, change, entries=entries)` previews the whole file; pass the
  previous state so a dropped path shows as removed.

## Rendering artifacts from templates

With the `templates` extra, `TemplateArtifact` describes an artifact as a row
and `render_artifacts` renders the enabled rows, in order. `templated` is
imported directly; `rn_forge.commons.generation` does not load Jinja.

```python
from rn_forge.commons.fs.blocks import ManagedBlock
from rn_forge.commons.generation import ArtifactKind
from rn_forge.commons.generation.templated import TemplateArtifact, render_artifacts
from rn_forge.commons.text.templates import TemplateEngine

engine = TemplateEngine.cached(package="golden_tool")
artifacts = render_artifacts(
    engine,
    {"name": "demo", "docs": False},
    [
        TemplateArtifact("Taskfile.yml"),
        TemplateArtifact("docs/index.md", ArtifactKind.SEEDED, enabled=False),
        TemplateArtifact(
            ".gitignore",
            ArtifactKind.BLOCK,
            template="gitignore.j2",
            block=ManagedBlock("golden-tool"),
        ),
    ],
)
```

A row without `template` renders `<path>.j2`. `context` replaces the shared
context for that row alone. A template failure raises `RenderError` whose
message starts with the row's path.

## Classify, then plan, then apply

```python
from rn_forge.commons.generation import StateEntry, apply, plan
from rn_forge.commons.fs.state import StateStore

store = StateStore(
    root / ".golden-tool/state.json",
    entry_type=StateEntry,
    metadata={"tool_version": version, "config_hash": config_hash},
)
entries = store.load()
planned = plan(root, artifacts, entries, force=approved_paths)
```

`plan` classifies every artifact against three things — what was rendered, what
is on disk, and what was recorded the last time it was applied:

| Situation | Action |
| -- | -- |
| absent, never applied | `CREATE` / `INSERT` |
| disk, last-applied and render agree | `UNCHANGED` |
| disk matches last-applied, render moved on | `UPDATE` |
| disk was edited since the last apply | `DRIFT` |
| something exists at a managed path nobody recorded | `CONFLICT` |
| recorded as applied, gone from disk | `MISSING` |
| a seeded file that already exists | `SKIP` |
| recorded but no longer rendered | `DELETE` / `REMOVE` / `FORGET` |

`ApplyResult.written` reports paths according to `Plan.writes`:

| Action | Reported in `written` |
| -- | -- |
| `CREATE`, `INSERT`, `UPDATE`, `DELETE`, `REMOVE` | yes |
| `UNCHANGED`, `SKIP`, `FORGET` | no |
| `KEEP` (a declined blocking change) | no |
| approved `DRIFT`, `CONFLICT`, `MISSING` | yes |

Each path appears once, at its first position in plan order. Dry runs report
`written == ()` while `changes` retains the whole plan. An approved `MISSING`
that intends `DELETE` is still reported even though the file is already absent.

`DRIFT`, `CONFLICT` and `MISSING` are **blocking**: they abort the whole plan
before anything is written unless the caller passed that exact path in `force`.
There is no "force everything" value — approving a path approves that path.

```python
result = apply(
    root,
    planned,
    store,
    staging_dir=root / ".golden-tool/rendered",
    backup_dir=root / ".golden-tool/backups",
    entries=entries,
    verify=run_post_apply_checks,
    dry_run=options.dry_run,
)
```

Everything is rendered into `staging_dir` and every file about to be overwritten
or deleted is copied under a timestamped directory in `backup_dir` before the
first replacement happens. If a write or `verify` raises, the working tree and
the state file are restored and the exception surfaces as an `AppException`.

The state file is written last and never records itself — a baseline that hashed
its own bytes could never be consistent.

## Approving blocking changes

`approve(planned, names=..., every=..., decide=...)` returns a new plan with
blocking changes resolved, without re-classifying or printing anything:

- `names` approves the blocking changes matching each path or key. A name that
  matches no reported change, or only changes that are not blocking, raises
  `ApprovalError`, whose `name` is the offending value.
- `every=True` approves every blocking change still unapproved.
- `decide` is called once for each blocking change still unapproved, in plan
  order. Returning `True` approves it; returning `False` declines it, and its
  action becomes `KEEP`: `apply` leaves the file and its state entry as they
  were, and the next `plan` reports the same blocking change.

```python
from rn_forge.commons.generation import approve

planned = approve(planned, names=["Taskfile.yml"], decide=ask_the_user)
```

With no inputs, blocking changes stay blocking and `Plan.check()` refuses.
Terminal tools use `approve_blocking` from `rn-forge-tooling` instead of calling
`approve` directly.

## Previewing a plan

`diff` returns the unified diff from what is on disk to what a change would
write: a block diffs its body, and a missing file diffs from empty. A CLI prints
it, and a web page shows it before the user confirms `apply`. `disk_content`
returns the current content of an artifact, or `None` when it is absent.

```python
from rn_forge.commons.generation import diff, plan

planned = plan(root, artifacts, entries)
for change in planned.writes:
    print(diff(root, change))
```

`diff` reports what differs, whatever the artifact's kind; whether a preview
shows seeded files is the caller's choice.

## Generators

A generator is plain Python. It must not import a CLI framework and must not
write to the working tree:

```python
class TaskfileGenerator:
    name = "tasks"

    def generate(self, context):
        return [Artifact(path="Taskfile.yml", kind=ArtifactKind.MANAGED, content=...)]
```

That keeps command-line parsing out of the API: the CLI that mounts a generator
supplies its command surface, and the generator stays callable from a test, a
script, or another tool.
