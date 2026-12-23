# CI Workflow Map

[FACT] This map documents the repository's GitHub Actions workflows, their minimum token permissions, and their top-level concurrency guard.

## Guard contract

Each workflow should declare explicit `permissions` and a top-level `concurrency` block.

Default read-only template:

```yaml
permissions:
  contents: read

concurrency:
  group: ${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: true
```

Exception: `release.yml` keeps top-level `contents: read`; only its
`create-release` job receives `contents: write`, because that job creates a
GitHub Release from a version tag. Only its `attest-files` job can sign
(`id-token: write`, `attestations: write`); that job checks out no repository
and runs no repository code, because each attestation is public and permanent.

The checker reads the following exact exception contract. A filename mention
outside this block does not authorize a broader or different scope.

<!-- workflow-posture-permissions
release.yml:
  jobs:
    attest-files:
      attestations: write
      contents: read
      id-token: write
    create-release:
      contents: write
void-sync.yml:
  workflow:
    contents: read
    issues: write
-->

## Workflows

| Workflow file | Purpose | Permissions | Concurrency |
|---------------|---------|-------------|-------------|
| `.github/workflows/ci.yml` | Main only, after merge: gate CLI validation; everything else it used to repeat lives in the workflows below | `contents: read` | `${{ github.workflow }}-${{ github.ref }}`, cancel in progress |
| `.github/workflows/ci-evidence-bundle.yml` | Policy/spec source snapshot with commit provenance, SHA-256 checksums and a 14-day CI artifact; DERIVED, no validation assertion | `contents: read` | `${{ github.workflow }}-${{ github.ref }}`, cancel in progress |
| `.github/workflows/ci-js-workspace.yml` | JS/TS workspace membrane, called by `test.yml`: frozen pnpm install plus Turbo typecheck/lint/build/test on every PR and main | `contents: read` | literal `js-workspace-reusable-${{ github.ref }}`, cancel in progress |
| `.github/workflows/ci-desktop.yml` | Build and extract the Linux AppImage, then check its actual payload, preload, renderer sandbox and navigation guards | `contents: read` | `${{ github.workflow }}-${{ github.ref }}`, cancel in progress |
| `.github/workflows/ci-policy-lint.yml` | JSON syntax of every file in `policies/` and `spec/` | `contents: read` | `${{ github.workflow }}-${{ github.ref }}`, cancel in progress |
| `.github/workflows/ci-python-runtime.yml` | Core tests with a 70 % coverage floor on Python 3.11–3.14 plus fresh-install reproducibility, called by `test.yml` | `contents: read` | literal `python-runtime-reusable-${{ github.ref }}`, cancel in progress |
| `.github/workflows/ci-smoke.yml` | Quick Python feedback on `claude/**` pushes before a PR exists; not a PR gate | `contents: read` | `${{ github.workflow }}-${{ github.ref }}`, cancel in progress |
| `.github/workflows/deepjump-audit.reusable.yml` | Reusable DeepJump audit core; HMAC secret is step-scoped and missing keys fail trusted runs | `contents: read` | literal `deepjump-audit-reusable-${{ github.ref }}`, cancel in progress |
| `.github/workflows/deepjump-ci.yml` | DeepJump verify/lint, receipt lint and governance drift, plus separate reusable audit calls: PRs pass no secrets mapping; trusted events pass only `ENTA_HMAC_SECRET` | `contents: read` | `${{ github.workflow }}-${{ github.ref }}`, cancel in progress |
| `.github/workflows/metatron-guard.yml` | Blocking PR-body FOKUS/per-switch question guard; advisory commit-message check on branch pushes | `contents: read` | `${{ github.workflow }}-${{ github.ref }}`, cancel in progress |
| `.github/workflows/release.yml` | On version tags: release gate, source archive and SBOM, GitHub attestation of both, then a draft GitHub Release | top-level `contents: read`; `attest-files` job: `id-token: write`, `attestations: write`; `create-release` job: `contents: write` | `${{ github.workflow }}-${{ github.ref }}`, cancel in progress |
| `.github/workflows/sbom.yml` | Fail-closed Python environment SBOM generation and artifact upload | `contents: read` | `${{ github.workflow }}-${{ github.ref }}`, cancel in progress |
| `.github/workflows/ci-python-quality.yml` | Required check `Lint · Format · Types · SAST`: ruff, black, mypy and bandit | `contents: read` | `${{ github.workflow }}-${{ github.ref }}`, cancel in progress |
| `.github/workflows/security-audit.yml` | `pnpm audit` (blocking on high) and `pip-audit` over all of `uv.lock`: on lockfile changes, weekly and on demand | `contents: read` | `${{ github.workflow }}-${{ github.ref }}`, cancel in progress |
| `.github/workflows/test.yml` | Required aggregate `All Tests Pass`: Jest with coverage thresholds, FractalSense, the core Python matrix and the JS/TS workspace | `contents: read` | `${{ github.workflow }}-${{ github.ref }}`, cancel in progress |
| `.github/workflows/void-sync.yml` | Scheduled VOID deadline monitoring and issue creation | `contents: read`, `issues: write` | `${{ github.workflow }}-${{ github.ref }}`, cancel in progress |

## What blocks a merge

[FACT] Checked 2026-12-23: branch protection on `main` requires exactly these
five checks. A layer outside them can be red while the PR stays mergeable.

| Required check | Workflow | Covers |
|----------------|----------|--------|
| `All Tests Pass` | `test.yml` | Jest, FractalSense, core Python 3.11–3.14 with coverage floor, JS/TS workspace |
| `Lint · Format · Types · SAST` | `ci-python-quality.yml` | ruff, black, mypy, bandit |
| `Verify Pointers & Lint (blocking)` | `deepjump-ci.yml` | pointers, claims, ports, receipts, workflow posture, VOID drift |
| `deepjump-audit / deepjump-audit` | `deepjump-audit.reusable.yml` | DeepJump verify, tests, snapshot |
| `Check PR for FOKUS marker` | `metatron-guard.yml` | PR focus |

Deliberately not required: `Security Audit` (a new advisory would block unrelated
PRs), `SBOM Generation`, `Desktop AppImage` (path-filtered; a required check that
never starts would stay pending) and `Policy Lint`. Look at them before merging.
Add a new test layer to `needs` of `all-tests-pass`; a contract test rejects a job
that is missing there.

## Maintenance rule

[FACT] Blocking CI and managed local Python environments use the pinned
uv 0.12.18 manager and the sole
`uv.lock`. The local composite action `.github/actions/python-locked` rejects
a lock that does not match `pyproject.toml` before syncing an explicit dependency group. Only the lock
manager bootstrap is installed with pip; project/build/CI/SBOM dependencies
come from the lock. Release and VOID monitoring also use the locked installer;
their migration and bounded acceptance evidence are recorded in
`docs/ci/PYTHON_LOCK.md`, as is the Dependabot repair tracked in #416. A green PR does not execute tag releases or scheduled
issue creation.

[FACT] All 22 checkout steps explicitly disable credential persistence. Existing
release and issue creation use their scoped action/API credentials; none of the
reviewed workflow commands requires authenticated git writes after checkout.
PR CI can validate checkout consumers, but does not exercise every scheduled or
tag-triggered side effect. The offline scanner remains a local audit, not an
additional required check.

[FACT] New workflows must document any permission broader than `contents: read`
in the machine-readable exception contract above. The exact workflow/job scope
and permission mapping must match; a filename mention alone grants nothing.
Exceptions without a currently matching broad permission are rejected as stale.

[FACT] `make workflow-posture-check` (`tools/workflow_posture_check.py`) verifies
this contract locally. Every workflow must declare explicit `permissions` and
`concurrency` with `cancel-in-progress: true`, and every job that runs steps a
`timeout-minutes` of at most 60; broader top-level or job
permissions must be named here. External actions must use full commit SHAs.
Checked-in composite actions are followed recursively so they cannot hide a
mutable external reference. Executable shell bodies and the official
`actions/github-script` action may not interpolate Actions expressions directly
or hide failure with `|| true`, including before another shell separator or a
closing subshell. Reusable calls must pass named secrets, and secrets may not
live in a workflow-wide or job-wide environment. A reusable-call secret mapping
must reference one explicit `secrets.NAME`, never the whole context. Docker
actions plus job and service container images require an immutable `sha256`
digest; only reusable-job and step `uses` nodes are interpreted as actions.
The check is read-only and deterministic.
