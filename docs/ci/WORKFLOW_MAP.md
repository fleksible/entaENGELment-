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
GitHub Release from a version tag.

The checker reads the following exact exception contract. A filename mention
outside this block does not authorize a broader or different scope.

<!-- workflow-posture-permissions
dependabot-uv.yml:
  jobs:
    prepare:
      contents: read
      pull-requests: read
    publish:
      contents: write
      pull-requests: write
release.yml:
  jobs:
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
| `.github/workflows/ci.yml` | Legacy/advisory CI plus non-PR verify/build/security/gate-policy jobs | `contents: read` | `${{ github.workflow }}-${{ github.ref }}`, cancel in progress |
| `.github/workflows/ci-evidence-bundle.yml` | Policy/spec source snapshot with commit provenance, SHA-256 checksums and a 14-day CI artifact; DERIVED, no validation assertion | `contents: read` | `${{ github.workflow }}-${{ github.ref }}`, cancel in progress |
| `.github/workflows/ci-js-workspace.yml` | JS/TS workspace membrane: frozen pnpm install plus Turbo typecheck/lint/test/build for UI/package changes | `contents: read` | `${{ github.workflow }}-${{ github.ref }}`, cancel in progress |
| `.github/workflows/ci-desktop.yml` | Build and extract the Linux AppImage, then check its actual payload, preload, renderer sandbox and navigation guards | `contents: read` | `${{ github.workflow }}-${{ github.ref }}`, cancel in progress |
| `.github/workflows/ci-policy-lint.yml` | Policy JSON lint | `contents: read` | `${{ github.workflow }}-${{ github.ref }}`, cancel in progress |
| `.github/workflows/ci-python-runtime.yml` | Complete core tests and dependency consistency on Python 3.11–3.14 for PRs and main, without quality-tool interpreter constraints | `contents: read` | `${{ github.workflow }}-${{ github.ref }}`, cancel in progress |
| `.github/workflows/ci-smoke.yml` | Python smoke tests | `contents: read` | `${{ github.workflow }}-${{ github.ref }}`, cancel in progress |
| `.github/workflows/dependabot-uv.yml` | Rebuild verified uv pins after a failed bot matrix, then offer a separate draft | read-only preparation, only publication can create a branch and PR | workflow and source SHA or retry PR, cancel in progress |
| `.github/workflows/deepjump-audit.reusable.yml` | Reusable DeepJump audit core; HMAC secret is step-scoped and missing keys fail trusted runs | `contents: read` | literal `deepjump-audit-reusable-${{ github.ref }}`, cancel in progress |
| `.github/workflows/deepjump-ci.yml` | DeepJump verify/lint plus separate reusable audit calls: PRs pass no secrets mapping; trusted events pass only `ENTA_HMAC_SECRET` | `contents: read` | `${{ github.workflow }}-${{ github.ref }}`, cancel in progress |
| `.github/workflows/metatron-guard.yml` | Blocking PR-body FOKUS/per-switch question guard; advisory commit-message check on branch pushes | `contents: read` | `${{ github.workflow }}-${{ github.ref }}`, cancel in progress |
| `.github/workflows/release.yml` | Release gate and GitHub Release creation | top-level `contents: read`; `create-release` job: `contents: write` | `${{ github.workflow }}-${{ github.ref }}`, cancel in progress |
| `.github/workflows/sbom.yml` | Fail-closed Python environment SBOM generation and artifact upload | `contents: read` | `${{ github.workflow }}-${{ github.ref }}`, cancel in progress |
| `.github/workflows/test.yml` | JavaScript, Python, and UI build tests | `contents: read` | `${{ github.workflow }}-${{ github.ref }}`, cancel in progress |
| `.github/workflows/void-sync.yml` | Scheduled VOID deadline monitoring and issue creation | `contents: read`, `issues: write` | `${{ github.workflow }}-${{ github.ref }}`, cancel in progress |

## Maintenance rule

[FACT] Blocking CI and managed local Python environments use the pinned
uv 0.12.18 manager and the sole
`uv.lock`. The local composite action `.github/actions/python-locked` rejects
lock/export drift before syncing an explicit dependency group. Only the lock
manager bootstrap is installed with pip; project/build/CI/SBOM dependencies
come from the lock. Release and VOID monitoring also use the locked installer;
their migration and bounded acceptance evidence are recorded in
`docs/ci/PYTHON_LOCK.md`. The separate Dependabot lock/export completion gap
remains tracked in #416. A green PR does not execute tag releases or scheduled
issue creation.

[FACT] Checkout steps explicitly disable credential persistence. Release,
issue and uv draft creation use their scoped action/API credentials.
The uv publisher runs trusted main code on a separate runner. It consumes
only the five fixed data files generated in the same workflow attempt.
PR CI can validate checkout consumers, but does not exercise every scheduled or
tag-triggered side effect. The offline scanner remains a local audit, not an
additional required check.

[FACT] New workflows must document any permission broader than `contents: read`
in the machine-readable exception contract above. The exact workflow/job scope
and permission mapping must match; a filename mention alone grants nothing.
Exceptions without a currently matching broad permission are rejected as stale.

[FACT] `make workflow-posture-check` (`tools/workflow_posture_check.py`) verifies
this contract locally. Every workflow must declare explicit `permissions` and
`concurrency` with `cancel-in-progress: true`; broader top-level or job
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
