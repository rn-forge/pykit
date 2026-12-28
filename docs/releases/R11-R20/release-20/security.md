# Release 20 — security evidence

The result of each [ADR-0015](../../../adr/ADR-0015.md) control for this
release. Passing the baseline is not a claim that the release is secure. The
rows record
[run 52228921716](https://github.com/rn-forge/pykit/actions/runs/52228921716)
(attempt 1) on `df15a75a`.

[Back to the release](index.md)

| Control | Effect | Result | Evidence |
| -- | -- | -- | -- |
| Dependency audit | Fails on a known vulnerability | Passed on `df15a75a`: the `validate` job, which runs `task lint` including `python:lint:audit`, succeeded. | [`validate` job](https://github.com/rn-forge/pykit/actions/runs/52228921716/job/161511979589) |
| Licence inventory | Fails on GPL, AGPL, SSPL or an unknown licence | Passed on `df15a75a`: `python:lint:licenses` is part of the same `task lint`. | [`validate` job](https://github.com/rn-forge/pykit/actions/runs/52228921716/job/161511979589) |
| Source scan | Fails | Passed on `df15a75a`: ruff with the `S` rules is part of the same `task lint`. | [`validate` job](https://github.com/rn-forge/pykit/actions/runs/52228921716/job/161511979589) |
| Secret scan | Fails | Passed on `df15a75a`. | [`secret-scan` job](https://github.com/rn-forge/pykit/actions/runs/52228921716/job/161511979827) |
| Push protection | Blocks the push; not in CI | Enabled. | `gh api repos/rn-forge/pykit --jq .security_and_analysis` returns `secret_scanning_push_protection` `enabled` on 2026-12-28 |
| Dependency review | Fails on a vulnerable or disallowed new dependency | Skipped: the job runs on pull requests only, and this is a push to `main`. | [`dependency-review` job](https://github.com/rn-forge/pykit/actions/runs/52228921716/job/161512570462) |
| SBOM | Reports; the release fails if it cannot be generated | Generated for all five released packages and attached to each GitHub release as `<name>.cdx.json`. | [`release` job](https://github.com/rn-forge/pykit/actions/runs/52228921716/job/161514188807) |
| Attestation | The release fails if it cannot be produced | GitHub build provenance and PyPI PEP 740 attestations are both present. `gh attestation verify -R rn-forge/pykit` exits 0 on each of the five wheels. PyPI's integrity API returns provenance (HTTP 200) for all five wheels. | [`release` job](https://github.com/rn-forge/pykit/actions/runs/52228921716/job/161514188807) (steps `Generate provenance` and `Attest PyPI publish`), and `https://pypi.org/integrity/<name>/<version>/<wheel>/provenance` |
| Sonar gate | Fails | Passed on `df15a75a`. | [`sonar` job](https://github.com/rn-forge/pykit/actions/runs/52228921716/job/161513501440) |
| `SECURITY.md` | Reports | Present at the repository root. | [`SECURITY.md`](https://github.com/rn-forge/pykit/blob/main/SECURITY.md) |
| Scorecard | Reports; no threshold | Score 7.2 (Scorecard v5.6.0) on `57f95d8f`, the weekly run of 2026-12-21, the latest scheduled run. Scorecard runs on a schedule, so no run is at `df15a75a`. | [Scorecard run](https://github.com/rn-forge/pykit/actions/runs/50794249453) |
