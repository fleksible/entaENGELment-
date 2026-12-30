# Branch-Archiv 2026-12-30

Per **G3**: Die folgenden 20 Remote-Branches wurden zur Entfernung freigegeben (User-OK 2026-12-30).
Diese Liste hält den letzten Commit jedes Branches fest, damit jeder Branch reversibel bleibt.
Sie wurde vor dem Entfernen angelegt; das Ergebnis steht in
`docs/audit/2026-12-30_repo_pflege_branches.md`.

16 der 20 standen schon in `../branches_2026-10-07/MANIFEST.md`. Ihre Commits sind seither
unverändert; das Entfernen war damals an fehlenden Rechten gescheitert. Vier sind neu.

## Wiederherstellen

| Fall | Weg |
|---|---|
| Branch mit PR | Auf der PR-Seite „Restore branch“, oder `git fetch origin refs/pull/<Nr>/head && git push origin FETCH_HEAD:refs/heads/<branch>` |
| Branch ohne PR, Gruppe A | `git push origin <SHA>:refs/heads/<branch>`; der Commit liegt in `main` |
| `claude/ui-lint-flat-config` | `git switch -c <branch> 922915a10ada7c137cfe756fc50c8aa1436b8449`, dann `git am` mit der Patch-Datei: gleicher Inhalt, neue SHA |

GitHub behält den Kopf jedes PRs unter `refs/pull/<Nr>/head`, auch ohne Branch (nachgesehen an
#486, #498 und #511). Die im Oktober geplanten Tags `archive/<branch>` entfallen deshalb.

## Gruppe A: letzter Commit liegt in `main` (9)

| Branch | Letzter Commit (SHA) | Datum | PR |
|---|---|---|---|
| `claude/align-coverage-policy` | `fb471aa683775ad8bb5f8ef4c64230692d5529ca` | 2026-04-04 | ohne |
| `claude/analyze-repo-essence-LKgK4` | `dd28e79ef64deabddbafad69540f742b5050b992` | 2026-01-03 | #20 |
| `claude/refactor-codebase-011CV4t3cQACpBAxqgu1MX1D` | `9fbf1de83a49f49a84a7b76e2a6b2089223ca235` | 2026-01-03 | #18 |
| `claude/repo-maintenance-consolidation-LA2ek` | `315e8dc9646a69d87e761c2515d95f94d316175c` | 2026-01-04 | #23 |
| `codex/update-markdown-file-in-repository` | `68395d792e7d949f7da2904781e1f03b4c49865f` | 2025-12-29 | #14 |
| `codex/update-readme-for-deepjump-integration` | `723f8bc1b5ca860e803d153f09081dfbf194d771` | 2025-12-29 | #12 |
| `dependabot/github_actions/actions/setup-node-6.4.0` | `5a6f000245cb89e0ccbabe11383ad11adc69c782` | 2026-05-11 | #182 |
| `fix/pr480-python-lock` (neu) | `bf7dc97da7409bbaa5bf6315ee8c998940baadff` | 2026-12-06 | #481, Inhalt über #486 in `main` |
| `phase0/foundation-pack` | `b808c507c26a73ede7c78a6752ea1c100d62114b` | 2026-01-18 | #62 |

## Gruppe B: überholt (11)

Diese Branches haben eigene Commits, die nicht in `main` liegen. Alle zugehörigen PRs sind
geschlossen.

| Branch | Letzter Commit (SHA) | Datum | Commits nicht in main | PR | Warum überholt |
|---|---|---|---|---|---|
| `claude/sleepy-dirac-sgsjk0` | `0ed4ed79144b23aaebe33dc9ece5e106658cc8f1` | 2026-06-20 | 3 | #259 | in der Summe keine Änderung |
| `claude/repo-audit-analysis-oiW6K` | `0ac6599ea699e806e1375c5016f59814971e17ea` | 2026-04-06 | 4 | #157 | aufgeteilt in #169 bis #173; Bericht liegt in `../branches_2026-10-07/` |
| `claude/repo-maintenance-audit-mnZVm` | `5a9136425c3cc66a2a82875307d58b764019b2f9` | 2026-05-20 | 2 | #213, #251 | `voids_backlog_gen.py` ist in `main` neuer |
| `claude/ui-lint-flat-config` | `47069a86505009b9aa81f62d460e5a41ecc94288` | 2026-06-16 | 1 | #222 (älterer Stand) | Einstellungen stehen in `main`; Commit gesichert in `claude_ui-lint-flat-config_47069a8.patch` |
| `codex/beheben-von-fehlern-beim-mergen` | `e42aefb9b492693904efb189a812127c0a800b81` | 2026-05-31 | 3 | #214 | in `main` fehlt nur `ui-app/package-lock.json`, hinfällig seit pnpm |
| `codex/find-more-ways-to-enhance-pipeline-management` | `f5eeff860fe34f0ea0ebddc9ba2fba759cf84eb2` | 2026-05-30 | 2 | #215 | Pipeline-Prüfer ist in `main` neuer |
| `codex/review-open-prs-and-issues-for-merge` | `8a462301dfb5b5ffda6ce9452c63dc262fda4b03` | 2026-06-11 | 1 | #242 | alle 21 Dateien stehen in neuerer Form in `main` |
| `fix/ci-security-pip-audit-171` | `57ac842435311a1eb04480f4c0f9028cdf042e0c` | 2026-05-11 | 1 | #175 | gleichwertiger Commit in `main` |
| `dependabot/npm_and_yarn/eslint-10.17.0` (neu) | `153921d50e645c6676644b4043da54e953ab8c66` | 2026-12-23 | 1 | #502 | ersetzt durch #504 |
| `dependabot/npm_and_yarn/eslint-config-next-16.4.6` (neu) | `d9cc79944f0ab6a6d0dd990d3b7fd8a2078dc3ab` | 2026-11-17 | 3 | #475 | ersetzt durch #503 und #516; Prüfbericht liegt in `main` |
| `ci/dependabot-uv-exports` (neu) | `1698a017205f8e3c756bc05a6d44a6aafcdc3b5f` | 2026-12-12 | 5 | #482 | Zweck entfallen seit #494 und #499 |

## Nicht in `main` gelandet: `ci/dependabot-uv-exports`

Der Branch blieb am 23.12. noch bewusst stehen; die Freigabe vom 30.12. schließt ihn ausdrücklich ein.
Fünf Dateien gab es nie in `main`. Sie bleiben über #482 lesbar:

- `.github/workflows/dependabot-uv.yml`
- `docs/audit/2026-12-06_dependabot_uv_replay.md`
- `tests/unit/test_dependabot_uv.py`
- `tools/dependabot_uv.py`
- `tools/publish_uv_draft.py`

## Bewusst behalten

| Branch | Letzter Commit (SHA) | Offener PR |
|---|---|---|
| `codex/phase-replay-candidate-2026-10-24` | `af2d092dcff2136d675c10d80c6991d1a3bff714` | #423 |
| `codex/418-isolated-toy-replay` | `6a3e334ed2f27fa92283f393af1c43e2f45cbeea` | #487 (Entwurf) |

Beide warten auf die inhaltliche Entscheidung in #418.
