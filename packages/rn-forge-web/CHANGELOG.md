# Changelog

Notable changes to `rn-forge-web`, newest first, in the
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) format.

## [Unreleased]

## [0.5.4] - 2026-12-28

### Added

- `RequestLogMiddleware`, a plain ASGI middleware that logs `request.complete`
  on `rn_forge.http` for each request, with its method, path, status and
  duration, and `request.hung` while a request has no response. With
  `replace_server_access_log()` from `rn-forge-commons`, the server's access
  line is dropped.
- At `DEBUG`, `RequestLogMiddleware` logs `request.started` with the query and
  headers, and the response headers on `request.complete`; with
  `log_http_bodies` it logs JSON and text bodies too. Secrets are redacted.

### Changed

- Requires `rn-forge-commons>=0.10.11`.

## [0.5.3] - 2026-12-12

### Changed

- The `dev` and `docs` groups require
  `opentelemetry-instrumentation-asgi>=0.67b1`.

## [0.5.2] - 2026-12-09

### Changed

- The `dev` group requires `opentelemetry-sdk>=1.45.3`.

## [0.5.1] - 2026-12-07

### Changed

- JSON is parsed and serialized through `JsonUtils` instead of `json`.

## [0.5.0] - 2026-12-06

### Added

- `ProblemError`, the base class for an application's own problem hierarchy. A
  subclass overrides `code` and `status_code`, and `wire_fields` names the
  `error_data` members published as problem extensions; none are by default.

### Changed

- **Breaking:** problem extension keys are camelCased on the wire, so an
  application that publishes snake_case keys sees them camelCased. Keys
  already in camelCase, such as `traceId` and `errors`, are unchanged.

## [0.4.0] - 2026-12-02

### Added

- `BadRequest`, `NotFound` and `ValidationFailed`, the exceptions an application
  raises to answer 400, 404 and 422. The first and last take `errors=` built
  with `field_error`.

### Changed

- **Breaking:** `default_registry()` no longer maps `ValueError` or
  `LookupError`. They resolve to `internal-error` (500), like any other
  unregistered exception. Raise `ValidationFailed` or `NotFound` to answer 422
  or 404.
- The problems `row_errors_problem`, `export_cap_problem`, `row_cap_problem` and
  `parse_batch_update` render are built on `ValidationFailed` instead of
  `ValueError`. The bodies are unchanged.
- The `security` extra requires `secure>=2.0.2`.

## [0.3.3] - 2026-11-20

### Changed

- The `testing` extra requires `assertpy>=2.36.0`.

## [0.3.2] - 2026-11-17

### Fixed

- `run_checks_sync` returns at its deadline instead of waiting for stuck checks,
  and checks share one deadline.

### Changed

- The `rn-forge-commons` requirement admits 0.10 (`<0.11`).
- Sync checks run on a shared 32-worker pool; a check that finds the pool full
  fails as `not run: health check capacity exhausted`.

## [0.3.1] - 2026-11-13

### Added

- `ProblemRegistry.register_hierarchy`: registers a row for an exception class
  and every subclass from its `code` and `status_code` attributes.

### Changed

- The `rn-forge-commons` requirement admits 0.9 (`>=0.8.0,<0.10`).

## [0.3.0] - 2026-10-29

### Added

- `csrf-failed` problem type: `CsrfFailed` (403, in `default_registry()`), the
  `CSRF_FAILED` row and `CSRF_FAILED_DETAIL`. It is not a `PermissionDenied`,
  and its detail never says which check failed.
- Session-only 401: `SessionRequired`, an `AuthenticationFailed` whose new
  `challenge` class attribute is false, so `render_problem` sends no
  `WWW-Authenticate`. The API conventions record the deviation from RFC 9110
  §15.5.2.
- Conformance cases `auth.session-only-401-has-no-challenge` and
  `auth.csrf-rejection-is-403-csrf-failed`, with `ConformanceCase.requires`,
  `ConformanceCapability` and `cases_provided_by` so a binding runs only the
  cases for the capabilities it provides.

### Changed

- The package declares the MIT licence and is published to PyPI.

### Removed

- Breaking: `Principal`, `Requirement`, `Authenticator`, `AsyncAuthenticator`,
  `Authorizer`, `ScopeAuthorizer` and `principal_from_claims` moved to
  `rn_forge.auth` in `rn-forge-auth`, and `OidcAuthenticator` moved from
  `rn_forge.web.oidc` to `rn_forge.auth.oidc`. `rn_forge.web.oidc` and the
  `auth` extra are gone. `rn_forge.web.auth` keeps `Credentials`,
  `parse_authorization`, `challenge_header` and `AUTH_FAILED_DETAIL`.

## [0.2.1] - 2026-10-25

### Changed

- Requires its rn-forge dependencies by version range from pykit's index
  (ADR-0004), not by git URL.

## [0.2.0] - 2026-10-05

### Added

- AIP-164 soft delete rules in `rn_forge.web.soft_delete` and
  `rn_forge.web.exceptions`: `ResourceDeleted` and `ResourceNotDeleted` (409,
  both in `default_registry()`), `SHOW_DELETED_PARAM` and `require_live`. The
  `soft-delete` conformance area has thirteen `soft-delete.*` cases, and the
  API conventions gain a *Soft delete* section; `DELETE` of a soft-deleting
  resource is 200 with the resource, and `deleteTime` is a standard field.
- AIP-157 `readMask` partial responses in `rn_forge.web.read_mask`:
  `READ_MASK_PARAM`, `FieldTree`, `ReadMask`, `parse_read_mask` and
  `InvalidReadMask` (400) in `default_registry()`. Eleven `read-mask.*`
  conformance cases, and a *Partial responses* section in the API conventions.
- `:batchGet` and `:batchUpdate` wire rules in `rn_forge.web.transfer`:
  `batch_get_ids`, `parse_batch_update`, `BatchUpdateItem`,
  `NON_EMPTY_IDS_DETAIL` and `DUPLICATE_ID_DETAIL`, with
  `check_item_precondition` in `rn_forge.web.concurrency` and
  `InvalidBatchGet` (400) in `default_registry()`.
- `PreconditionRequired`, `MalformedPrecondition` and `VersionConflict` take an
  optional `errors` argument that renders as the problem's `errors` member.
  Without it their bodies are unchanged.
- Eleven `transfer.*` conformance cases for `:batchGet` and `:batchUpdate`, from
  `batch-get-returns-resources-in-request-order` to
  `batch-update-with-an-empty-list-is-422`. `RequestSpec.query` accepts a
  tuple of values for a repeated parameter.
- Shared transfer rules in `rn_forge.web.transfer`: `ImportCounts`,
  `parse_flag`, `row_cap_problem`, `NON_EMPTY_LIST_DETAIL`,
  `unsupported_file_detail` and `unreadable_file_detail`.
- `RowsInvalid` (422) and `ItemsDenied` (403) in `rn_forge.web.exceptions`, both
  in `default_registry()`.
- JSON Merge Patch (RFC 7396), framework-neutral, in `rn_forge.web.merge_patch`:
  `MERGE_PATCH_MEDIA_TYPE`, `apply_merge_patch`, `merge_representation` and
  `require_patch_object`. A top-level `null` sets a field to `null`; below the
  top level `null` removes the member.
- `UNSUPPORTED_MEDIA_TYPE` and `NULL_FIELD_DETAIL` in `rn_forge.web.problem`.
- `UnsupportedMediaType` (415, with `Accept-Patch`) and `InvalidMergePatch`
  (422) in `rn_forge.web.exceptions`, both in `default_registry()`.
- The `patch` conformance area, with ten `patch.*` cases.
- Eight `transfer.*` conformance cases: `import-without-a-file-is-422`,
  `import-over-the-cap-is-422`, `import-template-is-the-import-columns`,
  `import-template-prefill-adds-the-rows`,
  `batch-create-with-an-empty-list-is-422`,
  `batch-create-over-the-cap-is-422`, `batch-create-denied-item-is-403-pointer`
  and `denied-batch-create-persists-nothing`.
- A reference page for `rn_forge.web.transfer`.

### Changed

- **Breaking:** `orderBy` takes a comma-separated list of terms, and `null`
  sorts last in both directions.
    - `parse_order_by` accepts many terms and rejects a repeated field with
      `orderBy names '{field}' more than once`. It rejected a second term.
    - `Cursor(sort_key: str, ...)` is now
      `Cursor(sort_keys: tuple[SortValue, ...], ...)`, and
      `encode_cursor(sort_key, ...)` is now `encode_cursor(sort_keys, ...)`.
      `SortValue` (`str | int | float | bool | None`) is exported.
    - The token's JSON is `{"k": [<values>], "id": ..., "o": ...}`. Tokens issued
      before the change are rejected with 400.
    - `check_cursor_order` also rejects a token whose value count does not match
      the terms, with `Malformed page token`.
    - New conformance cases:
      `pagination.order-by-several-fields-sorts-by-each-in-turn`,
      `nulls-sort-last-ascending`, `nulls-sort-last-descending`,
      `first-page-carries-a-composite-token`,
      `composite-token-resumes-within-a-tie`,
      `composite-token-resumes-after-a-null`, `repeated-order-by-field-is-400`
      and `token-with-the-wrong-number-of-values-is-400`. The case that asserted
      the one-field rule is removed.
- `EXPOSED_HEADERS` now ends with `Content-Disposition`, so a cross-origin
  browser client can read the file name of an export or an import template.

## [0.1.0] - 2026-09-27

First release.
