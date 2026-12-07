# PR #480 — manual lock and export correction, 2026-12-06

[Issue #416](https://github.com/fleksible/entaENGELment-/issues/416) remains open.
These local checks cover the proposed correction on Linux, CPython 3.12.16,
uv 0.12.18. GitHub's interpreter matrix and the next untouched bot proposal
are separate checks.

## Three distinct inputs

1. Base `58d39808997d909e4fe6fbef9763914e4c6be3bd`. The original
   [Dependabot head](https://github.com/fleksible/entaENGELment-/pull/480/commits/9131144eb0d8a9bf520309f076234cb3433cdb50)
   changed three exports and left the lock unchanged. The local
   `python tools/python_lock.py check` exited 1 with drift in
   `requirements-test.txt`, `requirements-dev.txt` and
   `Fractalsense/requirements-dev.txt`. See also the
   [original CI job](https://github.com/fleksible/entaENGELment-/actions/runs/46346013796/job/141608345978).
2. [Targeted correction](https://github.com/fleksible/entaENGELment-/commit/513a7bd1d984c8129d7ddeffe31d6ca3f255975b)
   retained the original commit as its parent. Only the six named lock records
   changed. Regeneration also removed 14 excess wheel hashes for librt from
   the proposed development export. The base and this correction both
   reported the same 30 audit findings for filelock 4.2.7.
3. A separate maintenance decision updates filelock to 4.3.0. It changes
   only that lock record and none of the four exports. It was absent from
   the bot request. Reverting this step restores the six-update result and
   its known audit findings. The runtime export is unchanged throughout.

## Reproduction

Run from the clean base. The first command reconstructs the six proposals
without using the exported requirements as solver inputs.

```sh
uv lock --no-build -P coverage==7.17.5 -P fonttools==4.69.1 -P librt==0.17.0 \
  -P packaging==26.4 -P platformdirs==4.14.8 -P stevedore==5.10.0
python tools/python_lock.py export
python tools/python_lock.py check
uv lock --no-build -P filelock==4.3.0
python tools/python_lock.py export
python tools/python_lock.py check
```

| State | SHA-256 of uv.lock |
| --- | --- |
| Six proposals | `018a66a562a3818e38cc59249c998555a37f8f269a9667de481cb36d66cfb017` |
| With separate filelock update | `7ea246f6d58f9f544901ae90ff6a9b7bc5d55433dfece1128a3cb07796249914` |

## Final local checks

- Lock and all four exports matched. Fresh runtime, test (twice), dev,
  Fractalsense, audit and SBOM syncs passed the installed-package check.
  Both test receipts were byte-identical.
- `make verify` passed with 1,398 tests, 2 skips, 200 subtests and four
  optional missing pointers. The Fractalsense suite passed 184 tests
  from its own directory with 235 warnings.
- The CycloneDX 1.6 SBOM matched the fresh runtime receipt.
  `python tools/python_lock.py audit` checked all 85 external locked
  package versions and reported zero known vulnerabilities at check time.

No gate, dependency policy or scheduled updater was changed here. Only a
fresh, untouched bot diff with consistent lock and exports and successful
checks on that head can demonstrate native updater recovery.
