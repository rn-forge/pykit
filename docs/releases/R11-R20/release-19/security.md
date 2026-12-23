# Release 19 — security evidence

The result of each [ADR-0015](../../../adr/ADR-0015.md) control for this
release. Passing the baseline is not a claim that the release is secure. The
rows record
[run 51383746411](https://github.com/rn-forge/pykit/actions/runs/51383746411)
(attempt 1) on `432331a0`.

[Back to the release](index.md)

| Control | Effect | Result | Evidence |
| -- | -- | -- | -- |
| Dependency audit | Fails on a known vulnerability | Passed on `432331a0`: the `validate` job, which runs `task lint` including `python:lint:audit`, succeeded. CVE-2026-112307 in `sqlparse` 0.6.0 was fixed on the release branch before the cut by moving the lock to 0.6.1 (`b0ac572a`). | [`validate` job](https://github.com/rn-forge/pykit/actions/runs/51383746411/job/158759984345) |
| Licence inventory | Fails on GPL, AGPL, SSPL or an unknown licence | Passed on `432331a0`: `python:lint:licenses` is part of the same `task lint`. | [`validate` job](https://github.com/rn-forge/pykit/actions/runs/51383746411/job/158759984345) |
| Source scan | Fails | Passed on `432331a0`: ruff with the `S` rules is part of the same `task lint`. | [`validate` job](https://github.com/rn-forge/pykit/actions/runs/51383746411/job/158759984345) |
| Secret scan | Fails | Passed on `432331a0`. | [`secret-scan` job](https://github.com/rn-forge/pykit/actions/runs/51383746411/job/158759983750) |
| Push protection | Blocks the push; not in CI | Enabled. | `gh api repos/rn-forge/pykit --jq .security_and_analysis` returns `secret_scanning_push_protection` `enabled` on 2026-12-23 |
| Dependency review | Fails on a vulnerable or disallowed new dependency | Skipped: the job runs on pull requests only, and this is a push to `main`. | [`dependency-review` job](https://github.com/rn-forge/pykit/actions/runs/51383746411/job/158760940072) |
| SBOM | Reports; the release fails if it cannot be generated | Generated for all six released packages and attached to each GitHub release as `<name>.cdx.json`. | [`release` job](https://github.com/rn-forge/pykit/actions/runs/51383746411/job/158764517986) |
| Attestation | The release fails if it cannot be produced | GitHub build provenance and PyPI PEP 740 attestations are both present. `gh attestation verify -R rn-forge/pykit` on the `rn-forge-commons` 0.10.10 wheel exits 0. PyPI's integrity API returns provenance (HTTP 200) for all six wheels. | [`release` job](https://github.com/rn-forge/pykit/actions/runs/51383746411/job/158764517986) (steps `Generate provenance` and `Attest PyPI publish`), and `https://pypi.org/integrity/<name>/<version>/<wheel>/provenance` |
| Sonar gate | Fails | Passed on `432331a0`. | [`sonar` job](https://github.com/rn-forge/pykit/actions/runs/51383746411/job/158763004783) |
| `SECURITY.md` | Reports | Present at the repository root. | [`SECURITY.md`](https://github.com/rn-forge/pykit/blob/main/SECURITY.md) |
| Scorecard | Reports; no threshold | Score 7.2 (Scorecard v5.6.0) on `57f95d8f`, the weekly run of 2026-12-21, the latest scheduled run. Scorecard runs on a schedule, so no run is at `432331a0`. | [Scorecard run](https://github.com/rn-forge/pykit/actions/runs/50794249453) |
