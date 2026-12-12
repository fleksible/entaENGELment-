# Dependabot uv replay for #416, 2026-12-06

[FACT] The local generator consumed GitHub's PR and verified commit metadata
for [#480](https://github.com/fleksible/entaENGELment-/pull/480),
`9131144eb0d8a9bf520309f076234cb3433cdb50`, on
`58d39808997d909e4fe6fbef9763914e4c6be3bd`. The bot changed three exports
without updating the lock. Its original drift check failed.

With uv 0.12.18 and CPython 3.12.16 the targeted solve, export and check
completed locally. A byte comparison against the
[six-update correction](https://github.com/fleksible/entaENGELment-/commit/513a7bd1d984c8129d7ddeffe31d6ca3f255975b)
matched `uv.lock` and all four exports. Lock SHA-256 was
`018a66a562a3818e38cc59249c998555a37f8f269a9667de481cb36d66cfb017`.
The separate filelock change in [#481](https://github.com/fleksible/entaENGELment-/pull/481)
was deliberately absent. The six-update result still had the base audit findings.

Reproduce in a disposable checkout of the stated base with the proposed tools
and the locked test environment on PATH. Save the GitHub API responses from
`pulls/480` and `commits/9131144eb0d8a9bf520309f076234cb3433cdb50` as
`pr.json` and `commit.json` respectively while the proposal is current.
Later edits or closure can invalidate the live input.

```sh
python -m tools.dependabot_uv pr.json commit.json candidate \
  --repo fleksible/entaENGELment- --head 9131144eb0d8a9bf520309f076234cb3433cdb50
for path in uv.lock requirements.txt requirements-test.txt requirements-dev.txt Fractalsense/requirements-dev.txt
do
  git show "513a7bd1d984c8129d7ddeffe31d6ca3f255975b:$path" | cmp - "candidate/$path" || exit 1
done
```

The 30 local regression tests include simulated publication, source changes,
scope drift, duplicate drafts and retries. The local suite passed 1,428 tests
with two skips and 200 subtests. Governance and actionlint passed. A live
workflow trigger, token permissions and the CI of an automatically generated
draft remain unverified. Keep #416 open.

## Workflow review before enabling publication

The strict claim check at `f464ccb` flagged the GitHub API key
`verification.verified`. The signature check now reports a dedicated error.
The strict check and all 30 regression tests passed locally with that change.

The offline zizmor 1.32.0 scan used `--strict-collection --format=json-v1`
on the checkout at `f464ccb` and the base above. The workflow inputs are
unchanged by the signature diagnostic. Scope was all 17
`.github/workflows/*.yml` files, `.github/actions/python-locked/action.yml`
and `.github/dependabot.yml`. The base had the same paths except for
`.github/workflows/dependabot-uv.yml`. Both scans exited 14 with no parse
errors. Online checks were excluded. A minimal workflow_run control also
returned 14 and triggered the expected warning.

The base returned 19 advisories (15 local action references, three cooldown
suggestions and one GITHUB_PATH write). The proposed configuration returned
21. Both additional advisories concern `dependabot-uv.yml`.

- The low-severity local action syntax advisory concerns the shared locked
  installer. This repository's posture checker follows that local action.
- [RISK] The high-severity trigger warning concerns `workflow_run`, which
  can run with privileges unavailable to the upstream PR. Review this boundary
  before merging. Both checkouts pin the trusted default-branch SHA. No PR
  code, PR cache or upstream artifact is loaded. Proposal parsing and solving
  run read-only. The separate writer uses fixed paths from the current attempt
  and only creates new refs and draft PRs. The token's contents write scope
  itself is broader than those operations. No scanner warning was suppressed.
