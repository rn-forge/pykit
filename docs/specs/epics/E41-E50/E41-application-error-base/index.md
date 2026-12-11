# E41 — Application error base

|  |  |
| -- | -- |
| **State** | Closed |
| **Start Date** | 2026-12-05 |
| **Closed Date** | 2026-12-05 |

<!-- BEGIN derived features -->

| Feature | State | Iteration | Stories |
| -- | -- | -- | -- |
| [F41.1 — Problem error base](F41.1-problem-error-base.md) | Closed | release-15 | 3 Closed |

<!-- END derived features -->

`rn-forge-web` ships the base class every application writes for its own problem
hierarchy: a class-level `code` and `status_code` that subclasses override, and
an opt-in, per-field list of the `error_data` members that reach the wire. The
registry also camelCases problem extension keys, as the API conventions §8
already requires ([F41.1](F41.1-problem-error-base.md)).

## Context

Requested by the owner on 2026-12-05, from a review of apollo's error classes.
After [E34](../../E31-E40/E34-explicit-client-errors/index.md), apollo drops its
generic `NotFoundError`, `ConflictError` and `ValidationError` for the kit's
classes. It keeps 14 specific classes, because its UI branches on their slugs,
and the `ApolloError` base they share. That base does two things the kit leaves
to every application:

- it declares `code` and `status_code`, which
  [`register_hierarchy`](../../E11-E20/E17-local-first-web-app-extraction/F17.1-problem-rows-from-exceptions.md)
  requires on every class;
- it implements `problem_extensions()` by publishing all of `error_data`, with
  keys camelCased by hand.

The first is the pattern the kit documents, written out again by each
application. The second goes against §2's rule, *Exception-carried extension
members*: `error_data` routinely carries credentials and internal identifiers,
and the application chooses which members to publish. apollo's hand-written
camelCasing also shows a gap: `ProblemRegistry.build` publishes extension keys
exactly as they are given, so `{"changed_paths": [...]}` reaches the wire in
snake case, against §8.

[Back to the work index](../../../index.md)
