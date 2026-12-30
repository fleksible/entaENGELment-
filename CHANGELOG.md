# Changelog

All notable changes to EntaENGELment will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Auskunft (`tools/auskunft.py`): seven read-only questions answered from Git history with verbatim
  quotes, date, PR and commit, including what changed since a given day and which open items
  name something that has moved on since; the same over MCP (`tools/auskunft_mcp.py`, `.mcp.json`) and as the
  skill `repo-auskunft`. Contract: `docs/annex/AUSKUNFT_v0_1.md`.
- Auskunft follows a single statement: `herkunft <path> --stelle "<wording>"` shows where it stands
  today, since when, and every earlier version verbatim, including removal and word-for-word
  return. `spur` now says when a quoted passage, or the notice above it, changed later. Where merged
  branches reached the same text, the answer says the history may be incomplete and names the steps
  it leaves out.
- `docs/CHRONIK.md`, a generated table of contents by date of arrival (`make chronik`), linked from
  README, WELCOME and the master index.

### Fixed
- `tar` 8.1.9 closes 12 open JS advisories in the desktop build tooling. Our own override had held
  8.0.2 and blocked Dependabot's security update.

## [0.1.0-rc1]

First release candidate, dated by its tag. No earlier version was tagged or published. The entries
cover the changes since the baseline of 2026-02-15 below; routine dependency updates are left out.

### Known limits
- Research software, not for production use. 11 VOIDs are open or in progress (`VOIDMAP.yml`).
- Resonance metrics are model proxies on toy data (`SIMULATION_PROXY`), not empirical evidence.
- The DeepJump status signed in CI carries fixed example values for H, DMI and PHI. Only its
  `STATUS=PASS` reflects a run. HMAC receipts can be checked only by holders of the secret.
- A Hessian passed as a bare matrix, or with a false error bound, can still be misclassified
  (B9, `docs/annex/STABILITY_NUMERICS_v0_1.md`).
- One JS and one Python advisory without a fix are accepted with reasons (`pnpm-workspace.yaml`,
  `tools/python_lock.py`).
- Package metadata says `0.1.0`, the target version, not `0.1.0-rc1`. The desktop AppImage is
  built and started in CI but not published.

### Breaking
- Python 3.11 or newer is required (#458); CI tests 3.11 to 3.14.
- Several gates now block invalid input they used to accept; see "Fail-closed fixes" below.

### Release
- Release workflow (INF-4): seven gates, then a source archive and the Python SBOM, a GitHub
  attestation of both and a **draft** release. The first tag is also the first real run of the
  signing part. How to release and verify: `docs/governance/RELEASE_PROCESS.md`.
- `INBOX/` and `NICHTRAUM/` are left out of source archives (`.gitattributes`).
- RC checklist: `docs/release/RC_PRECHECK_v0.1.0-rc1.md`.

### Added
- Core libraries, used by tests and local drill tools but not enforced at runtime: Action-Gate
  interface (`action_gate.py`, non-executing, #321), Evidence Routing Kernel
  (`evidence_routing.py`, #314), claim bridge adapter (`evidence_bridge_adapter.py`, #325),
  read-only bridge view (`bridge_view.py`, #340), Lean crosswalk (`lean_crosswalk.py`, SPEC-WIP,
  #478).
- Metrics: `mi()` and `fd()` compute mutual information and Higuchi fractal dimension instead of
  returning stubs (#130; `fd()` corrected in #407); reproducible export on toy data (VOID-011).
- UI: tesser3TAKT Kenogram HUD v0.2, a projection only (#304), with a runtime check of its frame
  contract (#312).
- Tools: frame lint, workflow posture check, VOID backlog generator and UI drift check, calm intake
  layer, corpus search and private DataLad corpus, re-entry crate, event log check (SPEC-WIP),
  source requirement for spectra data (VOID-010).
- pnpm and Turborepo workspace for the UI and shared packages (#227).
- `AGENTS.md` with tool-neutral guards; `SECURITY.md` with private vulnerability reporting.
- Dependabot for automated dependency monitoring (INF-2)
- SBOM generation workflow (INF-3)
- NOTICE file for Apache-2.0 compliance (INF-3)
- VOID→Issue sync workflow (INF-7)
- Benchmark-replay target for reproducible validation (P2-A)
- Metatron pre-protocol amnesty documentation (P1-B)

### Changed
- CI (2026-12-23): the required check `All Tests Pass` now also covers the core Python matrix
  (3.11–3.14, 70 % coverage floor) and the JS/TS workspace; duplicate test runs removed; every
  job has a timeout, enforced by the workflow posture check.
- `make verify` runs `claim-lint` in strict mode and `receipt-lint`, as CI does. The governance
  drift checks now run in the required DeepJump job.
- uv: `required-version` is a lower bound so Dependabot can resolve (#416); CI and
  `make install-dev` still use exactly 0.12.18.
- `uv.lock` is the only Python dependency file: the generated `requirements*.txt` exports moved to
  `NICHTRAUM/archive/` and `python tools/python_lock.py export` is gone, so Dependabot PRs need no
  manual step. For a pip-readable list use `uv export` (see `docs/ci/PYTHON_LOCK.md`).
- Codecov upload removed: it failed on every checked run for lack of a token while the job stayed
  green. The 70 % coverage floor is enforced in the required test matrix.
- `make demo` reports "UNSIGNED … signature not verified" when no `ENTA_HMAC_SECRET`/`CI_SECRET`
  is set instead of claiming a verified receipt (B8, checkup 2026-10-28).
- Documentation: module claims in `src/README.md` separate implementation from empirical meaning
  (B6); the exact `uv 0.12.18` requirement of `make install-dev` is documented (B7);
  "non-repudiable" wording for HMAC receipts corrected in `.claude/rules/annex.md`.
- Concept notes (no implementation): `docs/annex/ACTION_SCOPE_TRANSITIONS_v0_1.md`,
  `AGENT_INJECTION_PATTERNS_MAPPING_v0_1.md`, `SIGNED_BYTES_DECISION_NOTE_v0_1.md`,
  `CONSENT_RECORD_MAPPING_v0_1.md`, `TRANSPARENCY_AND_REVOCATION_NOTE_v0_1.md`.
- Concept note (design only, no implementation, practice checks NOT_RUN):
  `docs/annex/WITNESS_WAECHTER_v0_2.md`, with report
  `docs/audit/2026-11-06_witness_waechter_v0_2_doku.md`.
- Security checks now blocking (no more continue-on-error) (INF-1)
- Coverage floor raised from 20 % to 70 % (P0-B and later).
- VOID-011, VOID-012 and VOID-013 closed with evidence; 012 and 013 had been reset to IN_PROGRESS
  first (P1-A).

### Fixed
- Desktop package contains only its runtime files. Before, electron-builder packed the whole
  working directory, including git-ignored private data under `out/`. No package was released.
- `receipt_lint` checks JSON receipts in directories and fails on a directory without receipts
  instead of passing unchecked.
- Open JS advisories (plist, parse5, minimatch, glob, semver) closed; Pillow GHSA-rr9w-vmjp-9cg9
  accepted until 2027-01-31 because no fix exists and no code here reaches it.
- Fail-closed fixes from `docs/audit/2026-10-28_repo_checkup.md` (behaviour changes):
  - B1: MZM gate blocks non-finite or non-real `phi`/`m_norm_l2` (`BLOCK_PHI_BELOW_MIN`,
    `BLOCK_M_NORM_INVALID`) and accepts only bool `True` for its boolean constraints; the
    decision no longer depends on logging the raw metrics, and non-finite values are not logged.
  - B5: `Ledger.metric`/`Ledger.gate` validate payloads (incl. nested tags) as strict JSON before
    any state change; rejected events leave `_prev_hash`, `_events` and the file untouched.
    The persisted-file verifier also rejects non-finite JSON constants and numbers that
    overflow its float decoder, even if the stored hash matches.
  - B2: negative curvature takes precedence over flat directions in `classify_stability`;
    degenerate saddles block with consent; invalid, non-symmetric or non-finite matrices block.
    Both stability guards accept only bool `True` as consent.
  - B4: `Ledger.verify_chain()` after reopening checks the appended section from the loaded
    anchor; the persisted history remains the job of `verify_chain_from_file`.
  - B3: `eci.permutation_test` now raises `NotImplementedError` (test design not specified);
    `bootstrap_ci` gains a `seed`, validates input and no longer returns `(0, 0)` for empty data.
    Resampling and percentile interpolation are scaled to keep finite extreme inputs finite.
  - B9 (partial fix): `compute_hessian_numerical` returns an `EstimatedHessian` (central
    differences, default step `ε^(1/4)·max(1, |x|)`). A classification based on an estimate
    needs a declared error bound (`fourth_derivative_bound`, `evaluation_error`). Otherwise
    the new status `UNRESOLVED` blocks, even with consent. MOD_18 maps `UNRESOLVED` to
    `UNDEFINED`/`BLOCK_UNDEFINED_STATE`. Matrix-only access and false declarations remain
    open (`docs/annex/STABILITY_NUMERICS_v0_1.md`).
  - B9 follow-up: the declared error bound is now computed exactly and rounded upward, so
    intermediate underflow such as `(h_i+h_j)⁴` can no longer erase it and cause a false
    STABLE. Nonzero non-normal denominators or a non-representable bound give `UNRESOLVED`
    for a finite primary estimate. A denominator rounded to zero or overflow during step
    selection raises a controlled `ValueError` instead of `ZeroDivisionError`/`OverflowError`;
    no estimate is returned in those cases. The eigenvalue uncertainty uses scaled norms.
    The exploratory Richardson value is `None` when the doubled stencil cannot be evaluated;
    previously that error discarded the primary estimate.
- Every active VOID has an owner (P1-D); the release gate checks this.
- VOID-002 closed: full verify/lint in CI pipeline (P2-B)
- HMAC secret now persistent (P0-C, manual)

## Baseline 2026-02-15 — planned as 0.1.0, never published

> Note: This entry documents planned/reported contents after the hardening sprint. The canonical
> remote has no tag and no release (checked 2026-12-23), so `0.1.0` is still free for the final
> release after the candidates. The guards in force today are G0–G6 (`AGENTS.md`).

### Foundation
- DR-KERNEL v1.5 governance framework
- DeepJump Protocol v1.2 (Verify → Status → Snapshot → Upload)
- Guard system G0–G8
- HMAC-signed receipt chain
- VOIDMAP-as-Code with ownership tracking
- 15-module architecture (MOD 0–15)
- Phasor/BETSE empirical bridge
- Claim-tagging system (FACT/INFERENZ/HYPOTHESE/METAPHER)
- Ethics test suite (consent expiry, boundary guards)
- Kenogramm Rubrik v0.5
