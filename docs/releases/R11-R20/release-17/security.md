# Release 17 — security evidence

The result of each [ADR-0015](../../../adr/ADR-0015.md) control for this
release. Passing the baseline is not a claim that the release is secure. The
rows record
[run 48239445757](https://github.com/rn-forge/pykit/actions/runs/48239445757)
(attempt 1) on `bd64f09d`.

[Back to the release](index.md)

| Control | Effect | Result | Evidence |
| -- | -- | -- | -- |
| Dependency audit | Fails on a known vulnerability | Passed on `bd64f09d`: the `validate` job, which runs `task lint` including `python:lint:audit`, succeeded. | [`validate` job](https://github.com/rn-forge/pykit/actions/runs/48239445757/job/148082599264) |
| Licence inventory | Fails on GPL, AGPL, SSPL or an unknown licence | Passed on `bd64f09d`: `python:lint:licenses` is part of the same `task lint`. | [`validate` job](https://github.com/rn-forge/pykit/actions/runs/48239445757/job/148082599264) |
| Source scan | Fails | Passed on `bd64f09d`: ruff with the `S` rules is part of the same `task lint`. | [`validate` job](https://github.com/rn-forge/pykit/actions/runs/48239445757/job/148082599264) |
| Secret scan | Fails | Passed on `bd64f09d`. | [`secret-scan` job](https://github.com/rn-forge/pykit/actions/runs/48239445757/job/148082599071) |
| Push protection | Blocks the push; not in CI | Enabled. | `gh api repos/rn-forge/pykit --jq .security_and_analysis` returns `secret_scanning_push_protection` `enabled` on 2026-12-09 |
| Dependency review | Fails on a vulnerable or disallowed new dependency | Skipped: the job runs on pull requests only, and this is a push to `main`. | [`dependency-review` job](https://github.com/rn-forge/pykit/actions/runs/48239445757/job/148083087208) |
| SBOM | Reports; the release fails if it cannot be generated | Generated for all four released packages and attached to each GitHub release as `<name>.cdx.json`. | [`release` job](https://github.com/rn-forge/pykit/actions/runs/48239445757/job/148087726734) |
| Attestation | The release fails if it cannot be produced | GitHub build provenance and PyPI PEP 740 attestations are both present. `gh attestation verify -R rn-forge/pykit` on the `rn-forge-commons` 0.10.8 wheel exits 0. PyPI's integrity API returns provenance (HTTP 200) for all four wheels. | [`release` job](https://github.com/rn-forge/pykit/actions/runs/48239445757/job/148087726734) (steps `Generate provenance` and `Attest PyPI publish`), and `https://pypi.org/integrity/<name>/<version>/<wheel>/provenance` |
| Sonar gate | Fails | Passed on `bd64f09d`. | [`sonar` job](https://github.com/rn-forge/pykit/actions/runs/48239445757/job/148084617083) |
| `SECURITY.md` | Reports | Present at the repository root. | [`SECURITY.md`](https://github.com/rn-forge/pykit/blob/main/SECURITY.md) |
| Scorecard | Reports; no threshold | Score 7.2 (Scorecard v5.6.0) on `aec8476f`, the weekly run of 2026-12-07, the latest scheduled run. Scorecard runs on a schedule, so no run is at `bd64f09d`. | [Scorecard run](https://github.com/rn-forge/pykit/actions/runs/47853521157) |
