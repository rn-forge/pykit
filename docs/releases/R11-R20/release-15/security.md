# Release 15 — security evidence

The result of each [ADR-0015](../../../adr/ADR-0015.md) control for this
release. Passing the baseline is not a claim that the release is secure. The
rows record
[run 47711212994](https://github.com/rn-forge/pykit/actions/runs/47711212994)
(attempt 1) on `8db94c1b`.

[Back to the release](index.md)

| Control | Effect | Result | Evidence |
| -- | -- | -- | -- |
| Dependency audit | Fails on a known vulnerability | Passed on `8db94c1b`: the `validate` job, which runs `task lint` including `python:lint:audit`, succeeded. | [`validate` job](https://github.com/rn-forge/pykit/actions/runs/47711212994/job/146277065548) |
| Licence inventory | Fails on GPL, AGPL, SSPL or an unknown licence | Passed on `8db94c1b`: `python:lint:licenses` is part of the same `task lint`. | [`validate` job](https://github.com/rn-forge/pykit/actions/runs/47711212994/job/146277065548) |
| Source scan | Fails | Passed on `8db94c1b`: ruff with the `S` rules is part of the same `task lint`. | [`validate` job](https://github.com/rn-forge/pykit/actions/runs/47711212994/job/146277065548) |
| Secret scan | Fails | Passed on `8db94c1b`. | [`secret-scan` job](https://github.com/rn-forge/pykit/actions/runs/47711212994/job/146277065231) |
| Push protection | Blocks the push; not in CI | Enabled. | `gh api repos/rn-forge/pykit --jq .security_and_analysis` returns `secret_scanning_push_protection` `enabled` on 2026-12-06 |
| Dependency review | Fails on a vulnerable or disallowed new dependency | Skipped: the job runs on pull requests only, and this is a push to `main`. | [`dependency-review` job](https://github.com/rn-forge/pykit/actions/runs/47711212994/job/146277357455) |
| SBOM | Reports; the release fails if it cannot be generated | Generated for all eight released packages and attached to each GitHub release as `<name>.cdx.json`. | [`release` job](https://github.com/rn-forge/pykit/actions/runs/47711212994/job/146281018647) |
| Attestation | The release fails if it cannot be produced | GitHub build provenance and PyPI PEP 740 attestations are both present. `gh attestation verify -R rn-forge/pykit` on the `rn-forge-commons` 0.10.5 wheel exits 0. PyPI's integrity API returns provenance (HTTP 200) for all eight wheels. | [`release` job](https://github.com/rn-forge/pykit/actions/runs/47711212994/job/146281018647) (steps `Generate provenance` and `Attest PyPI publish`), and `https://pypi.org/integrity/<name>/<version>/<wheel>/provenance` |
| Sonar gate | Fails | Passed on `8db94c1b`. | [`sonar` job](https://github.com/rn-forge/pykit/actions/runs/47711212994/job/146278581798) |
| `SECURITY.md` | Reports | Present at the repository root. | [`SECURITY.md`](https://github.com/rn-forge/pykit/blob/main/SECURITY.md) |
| Scorecard | Reports; no threshold | Score 7.2 (Scorecard v5.6.0) on `1383ebfa`, the weekly run of 2026-11-30, the latest scheduled run. Scorecard runs on a schedule, so no run is at `8db94c1b`. | [Scorecard run](https://github.com/rn-forge/pykit/actions/runs/46450742020) |
