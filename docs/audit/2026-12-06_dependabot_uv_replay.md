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
