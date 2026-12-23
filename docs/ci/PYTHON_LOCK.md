# Reproducible Python environments

The sole resolution authority for the blocking CI gates and managed local
development environments is `uv.lock`,
generated with **uv 0.12.18** from `pyproject.toml`. Runtime dependencies remain
in `[project.dependencies]`; explicit dependency groups cover `test`, `dev`,
`fractalsense`, `audit`, `sbom` and `build`.

Since 2026-11-05 the project requires Python >=3.11, and so does every
dependency group. PEP 619 schedules Python 3.10's end of life for October 2026,
and key dependencies (Pillow, numpy, scipy) publish fixes only for >=3.11.
Runtime/test compatibility is validated on Linux with Python 3.11–3.14; the
separate FractalSense suite covers Python 3.11–3.12. See the
[runtime matrix](../../.github/workflows/ci-python-runtime.yml) and
[FractalSense matrix](../../.github/workflows/test.yml). Other interpreter/OS
combinations need their own tests before claiming support. The published legacy
`[dev]` extra remains available; it is not the repository's reproducible
installation entry point. The [2026-09-30 baseline](PYTHON_LOCK_BASELINE_2026-09-30.md)
records the earlier Python 3.9–3.12 scope and is retained as historical evidence.

## Install and verify

```sh
python -m pip install "uv==0.12.18"
python tools/python_lock.py check
python tools/python_lock.py sync --group test
.venv/bin/python -m pytest tests/
uv pip check --python .venv/bin/python
```

`sync` uses `--locked` and rejects source/export drift. It first installs the
locked build tools, then installs the project with build isolation disabled.
The first exact sync clears unrelated dependencies from this dedicated
environment; never point `UV_PROJECT_ENVIRONMENT` at a personal shared venv.
Set that variable to a new directory for a separate test context. Every sync
records the lock SHA-256, selected group, interpreter/platform and installed
name/version inventory in that environment's `lock-receipt.json`.

`requirements*.txt` and `Fractalsense/requirements-dev.txt` are generated,
hashed compatibility exports. They are not independent dependency inputs.
Editing them without re-exporting fails CI. Change the corresponding project
dependency or group in `pyproject.toml` instead.

## Vulnerability audit

```sh
python tools/python_lock.py sync --group audit
.venv/bin/python tools/python_lock.py audit
```

`audit` exports `uv.lock` as `pylock.toml` (all groups, every interpreter and
platform branch) and runs `pip-audit --locked` on it. It fails on any known
vulnerability, on any skipped package and on any locked version missing from
the report, so a partial audit cannot pass as clean. The only way to accept a
finding is an entry in `AUDIT_EXCEPTIONS` (`tools/python_lock.py`): bound to one
package, version and advisory, with a reason and an expiry date. It requires
that no fixed release exists and that the affected code is unreachable here, and
it fails the audit once a fix ships, it expires or it no longer matches. `security-audit.yml` (PRs,
`main`, weekly) and the `Security Scan` job in `ci.yml` run this command. Before
2026-11-05 both only audited `requirements.txt`, which missed versions used
only by other groups or older interpreters.

Not covered: native libraries compiled into wheels (for example the image codecs
inside Pillow or the BLAS library inside numpy). `pip-audit` sees a flaw there
only once the Python package itself publishes an advisory for an affected
version. JavaScript dependencies are audited separately by `pnpm audit` in
`security-audit.yml`.

## Deliberate refresh

```sh
# Keep existing versions whenever compatible with the edited source.
uv lock
python tools/python_lock.py export
python tools/python_lock.py check

# Upgrade a named package explicitly, then regenerate exports.
uv lock --upgrade-package PACKAGE
python tools/python_lock.py export
```

Review direct and transitive name/version changes, Python/platform forks,
hashes and newly introduced packages. Run fresh installs, `uv pip check`, the
supported interpreter matrix, quality gates and SBOM reconciliation. A broad
`uv lock --upgrade` is a separate reviewed dependency update. Never combine
an unreported package upgrade with a lock/governance change.

## Dependabot: lock update and export completion

Dependabot targets the **uv** ecosystem at the root, groups version/security
updates, uses the explicit public PyPI registry, and excludes historical
`NICHTRAUM/archive/**` manifests. It must not open independent pip PRs against
generated exports.

Until 2026-12-23 bot PRs changed the exports but hardly `uv.lock`
([#410](https://github.com/fleksible/entaENGELment-/pull/410),
[#493](https://github.com/fleksible/entaENGELment-/pull/493)), so
`Generated requirements drift` correctly blocked them. Two causes were found
([#416](https://github.com/fleksible/entaENGELment-/issues/416)):

- `required-version = "==0.12.18"` made Dependabot's own newer uv (0.13.7) stop
  with `tool_version_not_supported` for every direct dependency. The setting is
  now a lower bound. CI and `make install-dev` still use exactly the version in
  `tools/python_lock.py`, and a lock written by 0.13.7 passed `uv lock --check`
  with 0.12.18.
- Dependabot also read the generated exports and raised transitive packages
  only there. They are now in `exclude-paths`, and `allow: dependency-type: all`
  makes it take transitive packages from `uv.lock`.

The first cause was reproduced locally. That the bot now writes complete locks
is expected from its documentation and source, but **not yet observed**: check
the first uv PR after this change and record the result in #416.

A bot PR still lacks the regenerated exports and stays red until they are
added. To complete it:

1. Inspect the proposed versions and resolver conflicts.
2. On the PR branch, run `python tools/python_lock.py export`, then
   `python tools/python_lock.py check`, and commit the exports.
3. Review direct/transitive changes and require green CI at the completed head
   before merge.

If the bot's lock is incomplete, fall back to the owner decision of 2026-10-18:
resolve the selected updates with the pinned uv in a dedicated branch
(`uv lock -P PACKAGE==VERSION`), export, check, and link the bot proposal to its
replacement. Never treat the exports as independent inputs or disable their
drift check. `exclude-paths` applies to version updates only; security-update
PRs may still need this fallback.

## SBOM and reproducibility evidence

The SBOM workflow installs its target runtime from the lock. The CycloneDX
generator has a separate environment synced from the same lock's `sbom`
group, so generator dependencies are not reported as runtime dependencies.
The SBOM must exactly match the target's locked installation receipt,
including the deliberately installed build tools and the local project.
Stale lock digests, changed installations, omitted/additional versions and
duplicate components fail closed. Use:

```sh
UV_PROJECT_ENVIRONMENT=.sbom-tools python tools/python_lock.py sync --group sbom
.sbom-tools/bin/cyclonedx-py environment .venv/bin/python \
  --pyproject pyproject.toml --spec-version 1.6 --output-reproducible \
  --output-format JSON --output-file sbom-python.cdx.json
python tools/python_lock.py verify-sbom --sbom sbom-python.cdx.json
```

Two fresh environments of the same group, interpreter and platform must have
identical package inventories and lock digests. Local path names and receipt
timestamps are not dependency versions. CI and this receipt establish the
tested resolution; they do not make claims about conceptual framework status.
The PR runtime workflow checks this using two fresh Python 3.11 test-group
environments; the SBOM reconciliation also runs before merge.

## Automation installation coverage

The initial lock PR left the Release Gate and VOID Deadline Monitor untouched
after automated approval review rejected writes to workflows with existing
release/issue-writing permissions. Those rejected changes were recorded as
pending work, not as implemented coverage.

On 2026-10-02, the maintainer changed the Release Gate to create draft releases.
[PR #378](https://github.com/fleksible/entaENGELment-/pull/378), merged the same
day, replaced its unfrozen installation with the pinned uv manager and locked
`dev` group. All nine observed PR workflow runs succeeded on its final head.
The tag-triggered Release Gate itself was not executed by those PR runs; its
configuration and the shared lock installer were checked without creating a tag.

The VOID Deadline Monitor uses `./.github/actions/python-locked` with the
default `runtime` group, which includes PyYAML. Its schedule, permissions,
deadline logic and issue-writing steps retain their existing behavior. A PR
check does not execute the scheduled monitor or prove an issue was created.

Repository-managed Python installations now use the same lock contract.
The pinned `pip install "uv==0.12.18"` bootstrap installs the lock manager;
project and build dependencies are installed from `uv.lock`. See the baseline
above for the tested Python/platform range and reproducibility limitations.

The monitor installation change merged in
[PR #379](https://github.com/fleksible/entaENGELment-/pull/379) on 2026-10-02.
The later [runtime/reproducibility run](https://github.com/fleksible/entaENGELment-/actions/runs/39395067994)
and [SBOM reconciliation](https://github.com/fleksible/entaENGELment-/actions/runs/39395067869)
on the corrected #410 head passed on 2026-10-20. These are the bounded acceptance
evidence for the lock work in #333; updater work continues in #416. The
[2026-10-23 maintenance review](../audit/2026-10-23_maintenance_acceptance.md)
records the checked revision and remaining limits. A merge or green CI does not
authorize a public release or promote framework claims to Source of Truth.
