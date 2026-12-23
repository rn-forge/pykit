# Release 13 — security evidence

The result of each [ADR-0015](../../../adr/ADR-0015.md) control for this
release. Passing the baseline is not a claim that the release is secure. The
rows record
[run 47045606941](https://github.com/rn-forge/pykit/actions/runs/47045606941)
(attempt 1) on `0eb0b471`.

[Back to the release](index.md)

| Control | Effect | Result | Evidence |
| -- | -- | -- | -- |
| Dependency audit | Fails on a known vulnerability | Passed on `0eb0b471`: the `validate` job, which runs `task lint` including `python:lint:audit`, succeeded. | [`validate` job](https://github.com/rn-forge/pykit/actions/runs/47045606941/job/144044491052) |
| Licence inventory | Fails on GPL, AGPL, SSPL or an unknown licence | Passed on `0eb0b471`: `python:lint:licenses` is part of the same `task lint`. | [`validate` job](https://github.com/rn-forge/pykit/actions/runs/47045606941/job/144044491052) |
| Source scan | Fails | Passed on `0eb0b471`: ruff with the `S` rules is part of the same `task lint`. | [`validate` job](https://github.com/rn-forge/pykit/actions/runs/47045606941/job/144044491052) |
| Secret scan | Fails | Passed on `0eb0b471`. | [`secret-scan` job](https://github.com/rn-forge/pykit/actions/runs/47045606941/job/144044490798) |
| Push protection | Blocks the push; not in CI | Enabled. | `gh api repos/rn-forge/pykit --jq .security_and_analysis` returns `secret_scanning_push_protection` `enabled` on 2026-12-03 |
| Dependency review | Fails on a vulnerable or disallowed new dependency | Skipped: the job runs on pull requests only, and this is a push to `main`. | [`dependency-review` job](https://github.com/rn-forge/pykit/actions/runs/47045606941) |
| SBOM | Reports; the release fails if it cannot be generated | Generated for all seven released packages and attached to each GitHub release as `<name>.cdx.json`. | [`release` job](https://github.com/rn-forge/pykit/actions/runs/47045606941/job/144049792123) |
| Attestation | The release fails if it cannot be produced | GitHub build provenance and PyPI PEP 740 attestations are both present. `gh attestation verify -R rn-forge/pykit` on the `rn-forge-commons` 0.10.3 wheel exits 0. PyPI's integrity API returns provenance (HTTP 200) for all seven wheels. | [`release` job](https://github.com/rn-forge/pykit/actions/runs/47045606941/job/144049792123) (steps `Generate provenance` and `Attest PyPI publish`), and `https://pypi.org/integrity/<name>/<version>/<wheel>/provenance` |
| Sonar gate | Fails | Passed on `0eb0b471`. | [`sonar` job](https://github.com/rn-forge/pykit/actions/runs/47045606941/job/144046664897); the `SonarCloud Code Analysis` check run on `0eb0b471` concluded `success` |
| `SECURITY.md` | Reports | Present at the repository root. | [`SECURITY.md`](https://github.com/rn-forge/pykit/blob/main/SECURITY.md) |
| Scorecard | Reports; no threshold | Score 7.2 (Scorecard v5.6.0) on `1383ebfa`, the weekly run of 2026-11-30. Scorecard runs on a schedule, so no run is at `0eb0b471`. | [Scorecard run](https://github.com/rn-forge/pykit/actions/runs/46450742020) |
