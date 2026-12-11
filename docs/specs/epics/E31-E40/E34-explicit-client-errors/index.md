# E34 — Explicit client errors

|  |  |
| -- | -- |
| **State** | Closed |
| **Start Date** | 2026-11-25 |
| **Closed Date** | 2026-11-25 |

<!-- BEGIN derived features -->

| Feature | State | Iteration | Stories |
| -- | -- | -- | -- |
| [F34.1 — Explicit client errors](F34.1-explicit-client-errors.md) | Closed | release-13 | 3 Closed |

<!-- END derived features -->

`default_registry()` maps two Python built-ins to client errors: `ValueError` to
`validation-error` (422) and `LookupError` to `not-found` (404). Any
`ValueError`, `KeyError` or `IndexError` that a bug raises therefore reaches the
client as a 4xx, blaming the caller for a server fault. This epic replaces the
built-in mappings with kit exceptions that an application raises on purpose:
`ValidationFailed` (422), `NotFound` (404) and `BadRequest` (400). A built-in
then falls back to `internal-error` (500), like every other unregistered
exception ([F34.1](F34.1-explicit-client-errors.md)).

[Back to the work index](../../../index.md)

## Context

Requested by the owner on 2026-11-25, from a review of apollo's backend. apollo
defines its own `NotFoundError`, `ConflictError` and `ValidationError` under
`ApolloError`. It would drop them in favour of the kit, but the kit's only 422
and 404 entry points are the built-ins.

The API conventions §2 already name the defect. "Keeping programming errors at
500" gives a recipe that registers `KeyError` and `IndexError` against
`INTERNAL_ERROR`, and it leaves `ValueError` at 422. An application has to know
the recipe to be safe, and the kit's own defaults are not safe.
