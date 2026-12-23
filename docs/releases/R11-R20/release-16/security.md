# Release 16 — security evidence

The result of each [ADR-0015](../../../adr/ADR-0015.md) control for this
release. Passing the baseline is not a claim that the release is secure. The
rows record
[run 47895799134](https://github.com/rn-forge/pykit/actions/runs/47895799134)
(attempt 1) on `e0596ef9`.

[Back to the release](index.md)

| Control | Effect | Result | Evidence |
| -- | -- | -- | -- |
| Dependency audit | Fails on a known vulnerability | Passed on `e0596ef9`: the `validate` job, which runs `task lint` including `python:lint:audit`, succeeded. | [`validate` job](https://github.com/rn-forge/pykit/actions/runs/47895799134/job/146897889165) |
| Licence inventory | Fails on GPL, AGPL, SSPL or an unknown licence | Passed on `e0596ef9`: `python:lint:licenses` is part of the same `task lint`. | [`validate` job](https://github.com/rn-forge/pykit/actions/runs/47895799134/job/146897889165) |
| Source scan | Fails | Passed on `e0596ef9`: ruff with the `S` rules is part of the same `task lint`. | [`validate` job](https://github.com/rn-forge/pykit/actions/runs/47895799134/job/146897889165) |
| Secret scan | Fails | Passed on `e0596ef9`. | [`secret-scan` job](https://github.com/rn-forge/pykit/actions/runs/47895799134/job/146897888133) |
| Push protection | Blocks the push; not in CI | Enabled. | `gh api repos/rn-forge/pykit --jq .security_and_analysis` returns `secret_scanning_push_protection` `enabled` on 2026-12-07 |
| Dependency review | Fails on a vulnerable or disallowed new dependency | Skipped: the job runs on pull requests only, and this is a push to `main`. | [`dependency-review` job](https://github.com/rn-forge/pykit/actions/runs/47895799134/job/146898698403) |
| SBOM | Reports; the release fails if it cannot be generated | Generated for all seven released packages and attached to each GitHub release as `<name>.cdx.json`. | [`release` job](https://github.com/rn-forge/pykit/actions/runs/47895799134/job/146906073507) |
| Attestation | The release fails if it cannot be produced | GitHub build provenance and PyPI PEP 740 attestations are both present. `gh attestation verify -R rn-forge/pykit` on the `rn-forge-commons` 0.10.6 wheel exits 0. PyPI's integrity API returns provenance (HTTP 200) for all seven wheels. | [`release` job](https://github.com/rn-forge/pykit/actions/runs/47895799134/job/146906073507) (steps `Generate provenance` and `Attest PyPI publish`), and `https://pypi.org/integrity/<name>/<version>/<wheel>/provenance` |
| Sonar gate | Fails | Passed on `e0596ef9`. | [`sonar` job](https://github.com/rn-forge/pykit/actions/runs/47895799134/job/146901254281) |
| `SECURITY.md` | Reports | Present at the repository root. | [`SECURITY.md`](https://github.com/rn-forge/pykit/blob/main/SECURITY.md) |
| Scorecard | Reports; no threshold | Score 7.2 (Scorecard v5.6.0) on `aec8476f`, the weekly run of 2026-12-07, the latest scheduled run. Scorecard runs on a schedule, so no run is at `e0596ef9`. | [Scorecard run](https://github.com/rn-forge/pykit/actions/runs/47853521157) |
