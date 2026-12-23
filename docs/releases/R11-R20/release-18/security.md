# Release 18 — security evidence

The result of each [ADR-0015](../../../adr/ADR-0015.md) control for this
release. Passing the baseline is not a claim that the release is secure. The
rows record
[run 48917877723](https://github.com/rn-forge/pykit/actions/runs/48917877723)
(attempt 2) on `1131da0a`.

[Back to the release](index.md)

| Control | Effect | Result | Evidence |
| -- | -- | -- | -- |
| Dependency audit | Fails on a known vulnerability | Passed on `1131da0a`: the `validate` job, which runs `task lint` including `python:lint:audit`, succeeded. On the cut's merge `ed5164b8` it failed on seven CVEs in django 6.1.3, which [#66](https://github.com/rn-forge/pykit/pull/66) fixed by moving to 6.1.4. | [`validate` job](https://github.com/rn-forge/pykit/actions/runs/48917877723/job/150454148007); failed [run 48910486270](https://github.com/rn-forge/pykit/actions/runs/48910486270) |
| Licence inventory | Fails on GPL, AGPL, SSPL or an unknown licence | Passed on `1131da0a`: `python:lint:licenses` is part of the same `task lint`. | [`validate` job](https://github.com/rn-forge/pykit/actions/runs/48917877723/job/150454148007) |
| Source scan | Fails | Passed on `1131da0a`: ruff with the `S` rules is part of the same `task lint`. | [`validate` job](https://github.com/rn-forge/pykit/actions/runs/48917877723/job/150454148007) |
| Secret scan | Fails | Passed on `1131da0a`. | [`secret-scan` job](https://github.com/rn-forge/pykit/actions/runs/48917877723/job/150454145305) |
| Push protection | Blocks the push; not in CI | Enabled. | `gh api repos/rn-forge/pykit --jq .security_and_analysis` returns `secret_scanning_push_protection` `enabled` on 2026-12-12 |
| Dependency review | Fails on a vulnerable or disallowed new dependency | Skipped: the job runs on pull requests only, and this is a push to `main`. | [`dependency-review` job](https://github.com/rn-forge/pykit/actions/runs/48917877723/job/150454108978) |
| SBOM | Reports; the release fails if it cannot be generated | Generated for all seven released packages and attached to each GitHub release as `<name>.cdx.json`. | [`release` job](https://github.com/rn-forge/pykit/actions/runs/48917877723/job/150457241053) |
| Attestation | The release fails if it cannot be produced | GitHub build provenance and PyPI PEP 740 attestations are both present. `gh attestation verify -R rn-forge/pykit` on the `rn-forge-commons` 0.10.9 wheel exits 0. PyPI's integrity API returns provenance (HTTP 200) for all seven wheels. | [`release` job](https://github.com/rn-forge/pykit/actions/runs/48917877723/job/150457241053) (steps `Generate provenance` and `Attest PyPI publish`), and `https://pypi.org/integrity/<name>/<version>/<wheel>/provenance` |
| Sonar gate | Fails | Passed on `1131da0a`. | [`sonar` job](https://github.com/rn-forge/pykit/actions/runs/48917877723/job/150454463859) |
| `SECURITY.md` | Reports | Present at the repository root. | [`SECURITY.md`](https://github.com/rn-forge/pykit/blob/main/SECURITY.md) |
| Scorecard | Reports; no threshold | Score 7.2 (Scorecard v5.6.0) on `aec8476f`, the weekly run of 2026-12-07, the latest scheduled run. Scorecard runs on a schedule, so no run is at `1131da0a`. | [Scorecard run](https://github.com/rn-forge/pykit/actions/runs/47853521157) |
