# Report: Repo-Pflege und Branches

**Datum:** 2026-12-30
**Fokus:** Branches und Wartung
**Stand:** geprüft auf `37fa950` (main), Änderungen auf `claude/amazing-hopper-as7iic`

## Ziel

Das Repo pflegen, alle Branches ordnen, Erledigtes schließen und alles festhalten.
Freigegeben am 30.12.: 20 Branches löschen, die `tar`-Lücke schließen, #416 mit Beleg
schließen, vier Fehlalarme abstellen, drei tote Workflow-Einträge abschalten.

## Ergebnis in einem Satz

Alles Freigegebene ist umgesetzt, bis auf das Löschen der 20 Branches: Das lässt die
Cloud-Umgebung nicht zu (HTTP 403). Der Weg dafür steht unter „Branches löschen“.

## Befunde und Maßnahmen

| Nr. | Befund | Beleg | Maßnahme |
|---|---|---|---|
| 1 | 22 Branches neben `main`: 9 ganz in `main`, 11 überholt, 2 mit offenem PR | Commits, Inhalte und PRs verglichen | 20 mit Grund und Rückweg verzeichnet; Löschen offen |
| 2 | 12 Meldungen in `tar` 8.0.2 (2 hoch, 7 mittel, 3 niedrig). Dependabot scheiterte an unserer eigenen Override-Regel | `pnpm audit`, Dependabot-Lauf 52645885524 | Untergrenze 8.1.9, danach 0 Meldungen |
| 3 | 4 Dependabot-Meldungen zum alten `uv.lock` im Archiv, aus dem niemand installiert | Meldungen 86, 87, 210, 324 | Umbenannt in `uv.lock.archived` |
| 4 | #416 erfüllt: Der Bot-PR #517 war ohne Nacharbeit grün | Checks an `eea58d2` | Mit Beleg geschlossen |
| 5 | 3 Workflow-Einträge „Temporary …“, deren Datei auf keinem Branch mehr liegt; letzter Lauf im Juli | Actions-API, alle Branches durchsucht | Abgeschaltet; unter „Actions“ wieder einschaltbar |

Zu 2: `tar` kommt nur als Bauwerkzeug über electron-builder herein, nicht als
Laufzeitabhängigkeit.

## Prüfungen auf dem geänderten Stand

| Prüfung | Ergebnis |
|---|---|
| `make verify` (Ports, Tests, Pointer, Claims, Receipts) | PASS; 1598 passed, 2 skipped |
| `make verify-governance` | PASS |
| `make verify-js` | 5/5 |
| Jest | 74 passed |
| `pnpm audit` | 0 Meldungen |
| Linux-AppImage mit neuem `tar` | gebaut, lokal nicht gestartet (das macht die CI des PR) |
| Patch-Datei für `claude/ui-lint-flat-config` | byte-gleich mit Git; angewendet entsteht derselbe Inhalt |

## Branches löschen

GitHub → „Branches“ → „All“, dort das Papierkorb-Symbol bei allen Branches **außer** diesen vier:

- `main`
- `codex/phase-replay-candidate-2026-10-24` (offener PR #423)
- `codex/418-isolated-toy-replay` (offener PR #487)
- `claude/amazing-hopper-as7iic` (dieser PR; GitHub löscht ihn beim Merge selbst)

Oder mit einem Befehl in einem lokalen Klon. An einer lokalen Kopie erprobt: Danach
waren genau diese vier übrig.

```bash
git push origin --delete \
  ci/dependabot-uv-exports \
  claude/align-coverage-policy \
  claude/analyze-repo-essence-LKgK4 \
  claude/refactor-codebase-011CV4t3cQACpBAxqgu1MX1D \
  claude/repo-audit-analysis-oiW6K \
  claude/repo-maintenance-audit-mnZVm \
  claude/repo-maintenance-consolidation-LA2ek \
  claude/sleepy-dirac-sgsjk0 \
  claude/ui-lint-flat-config \
  codex/beheben-von-fehlern-beim-mergen \
  codex/find-more-ways-to-enhance-pipeline-management \
  codex/review-open-prs-and-issues-for-merge \
  codex/update-markdown-file-in-repository \
  codex/update-readme-for-deepjump-integration \
  dependabot/github_actions/actions/setup-node-6.4.0 \
  dependabot/npm_and_yarn/eslint-10.17.0 \
  dependabot/npm_and_yarn/eslint-config-next-16.4.6 \
  fix/ci-security-pip-audit-171 \
  fix/pr480-python-lock \
  phase0/foundation-pack
```

Letzter Commit, Grund und Rückweg je Branch stehen in
`NICHTRAUM/archive/branches_2026-12-30/MANIFEST.md`.

## Nicht getan

- Kein Merge. #423 und #487 sind unverändert.
- Nach der Ablehnung kein anderer Weg zum Löschen versucht.
- Keine Tags `archive/<branch>`: GitHub behält den Kopf jedes PRs auch ohne Branch.
- GOLD (`index/`, `policies/`, `spec/`, `seeds/`, `VOIDMAP.yml`) und Receipts blieben unverändert.

## Risiken

- Die Meldungen zu 2 und 3 verschwinden auf GitHub erst nach dem Merge.
- Die Pillow-Ausnahme läuft am 2027-01-31 ab und macht den Audit dann rot. Eine Korrektur
  gibt es am 30.12. noch nicht.

## Offene Punkte

- [ ] ☐ Die 20 Branches löschen (siehe oben).
- [ ] ☐ #418 entscheiden: Gilt die synthetische Phase a−b mit der vorgeschlagenen Zuordnung
  als begrenzter Testkandidat? Davon hängen #423 und #487 ab.
- [ ] ☐ #332: Es fehlen der echte private Empfangstest und die erfasste CodeQL-Konfiguration.
- [ ] ☐ #305: Es fehlen Originalscanner, Rohlisten und Nullmodell.
- [ ] ☐ Secret Scanning und Push Protection einschalten (aus, Repo öffentlich).
- [ ] ☐ Ausnahme `GHSA-vfj7-8cjw-p6xm` (braces) aus `pnpm-workspace.yaml` nehmen: `pnpm audit`
  meldet sie auch ohne Ausnahme nicht mehr.
- [ ] ☐ Nach dem Merge die Chronik auffrischen (`make chronik`, eigener PR wie #508 und #512).

## Artefakte

- `NICHTRAUM/archive/branches_2026-12-30/MANIFEST.md` und Patch-Datei
- `NICHTRAUM/archive/uv.lock.archived`, `NICHTRAUM/archive/README.md`
- `pnpm-workspace.yaml`, `pnpm-lock.yaml`
- Nachträge in `OUT/branch_cleanup_2026-10-07.md`,
  `docs/audit/2026-12-23_repo_review_ci_deps.md`, `docs/ci/PYTHON_LOCK.md`,
  `TASKS/repo_followups_2026-10-27.md` und `CHANGELOG.md`
