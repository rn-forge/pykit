---
name: pykit-opportunities
description: Use from a pykit checkout to scan other repositories for raw 
  imports pykit already replaces and for boilerplate pykit could own, and to 
  write a ranked report of candidates.
---

# pykit opportunities

Scans the given repositories for raw uses that pykit's replacement maps already
cover (migrate) and for boilerplate they do not cover (propose), then ranks the
candidates across repositories. The owner promotes a candidate to a spec; this
skill never does, never edits a target repository and never writes a spec page.

## Inputs

One or more absolute repository paths.

- Refuse a path that does not exist, with one line naming it, and run the rest.
- Refuse a path that is the pykit checkout itself or one of its worktrees, with
  one line naming it, and run the rest. Compare
  `git -C <path> rev-parse --show-toplevel` with the pykit checkout's own top
  level and with each path listed by `git worktree list` there.
- Read only: nothing is written inside a target.

## Steps

1. **Read the maps.** Read the three files below from the pykit checkout and
   build one table of `name` to `use`, with the package each came from. Do not
   copy entries from memory; the maps grow.

    - `packages/rn-forge-commons/src/rn_forge/commons/replaces.toml`
    - `packages/rn-forge-cli/src/rn_forge/cli/replaces.toml`
    - `packages/rn-forge-tooling/src/rn_forge/tooling/replaces.toml`

1. **Scan each repository.** Start one subagent per accepted repository, all in
   one message, each with the instruction below. Replace `<REPO>` with the
   repository path and `<MAP TABLE>` with the table from step 1.

    - *Migrate scan:* raw uses of every mapped `name`, as `file:line` and the
      suggested `use`.
    - *Propose scan:* boilerplate in scope that the map does not cover.

    ```text
    Scan the repository at <REPO>. Read only; no code changes, and write nothing
    inside it. Return at most 40 lines in the format below and nothing else.

    1. Migrate scan. Find every raw use (import, or call of an imported name)
       of a `name` in this table:

       <MAP TABLE>

       Report call sites, one row each; do not list a bare import line. A use
       whose name is not in the table, such as subprocess.Popen, is never a
       MIGRATE item; report it under PROPOSE.

    2. Propose scan. Find boilerplate the table does not cover, only in these
       areas: io and files, processes, CLI, file formats, http, logging, retry.
       Each item is one pattern with its files, an occurrence count and a
       one-line summary.

    Return format:

    MIGRATE
    file:line | raw name | suggested use
    PROPOSE
    pattern | files | occurrences | one-line summary

    Use `none` under a heading with no items. If there are more items than fit
    in 40 lines, keep those with the most occurrences.
    ```

1. **Rank.** In this session, group the PROPOSE items of all repositories by
   pattern. Rank by number of repositories, then by total occurrences.

    - A pattern seen in two or more repositories goes under `## Propose` with a
      draft API: package, module, signature, defaults and the native object
      returned.
    - A pattern seen in one repository goes under `## Watch`, with no API.

1. **Write the report and the summary.** Write the report described under Output
   and Report format, then give the chat summary.

## Subagent model choices

Step 2 subagents run on `sonnet`, one per repository, started together. Step 3
runs in the session that was invoked, with no further subagent. Nothing runs on
a higher model than the invoking session.

## Output

- Find the pykit checkout's git directory with `git rev-parse --git-common-dir`,
  which also works from a worktree.
- Write `<git dir>/pykit-opportunities/report-<YYYY-MM-DD>.md`, creating the
  directory. Overwrite a report of the same date.
- Give a chat summary of at most ten lines: the counts per section and the top
  three candidates.

## Report format

```markdown
# pykit opportunities, <date>

## Repositories

path, commit scanned

## Migrate

| Repository | file:line | Raw name | Suggested use |
| -- | -- | -- | -- |

## Propose

| Rank | Pattern | Repositories | Occurrences | Draft API |
| -- | -- | -- | -- | -- |

## Watch

| Pattern | Repository | Files | One line |
| -- | -- | -- | -- |
```
