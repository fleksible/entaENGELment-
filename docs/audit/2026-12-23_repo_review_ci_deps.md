# Report: Gesamtprüfung Repo, Workflows und Abhängigkeiten

**Datum:** 2026-12-23
**Fokus:** Wartung und CI-Gates
**Stand:** geprüft auf `cd5d67e` (main), Änderungen auf `claude/nice-pascal-rg6sjc`

## Ziel

Das Repo ganz prüfen, die Wartung sicherstellen, Workflows kontrollieren und
Alternativen mit spürbarer Wirkung finden. Technisches wurde entschieden und
umgesetzt, Inhaltliches steht unter „Offene Punkte“.

## Ergebnis in einem Satz

Der Code war in Ordnung (alle Tests grün). Die Lücken lagen in der Umgebung: zwei
rote Sicherheitsprüfungen, die noch niemand gesehen hatte, ein Merge-Schutz, der
einen Teil der Tests nicht erfasste, und Dependabot-PRs, die nie grün werden konnten.

## Befunde und Maßnahmen

| Nr. | Befund | Beleg | Maßnahme |
|---|---|---|---|
| 1 | `pnpm audit` rot: 2 hoch, 9 mittel. Letzter Plan-Lauf (21.12.) noch grün | Lauf auf `cd5d67e` | Untergrenzen als overrides, danach 0 Meldungen |
| 2 | `pip-audit` rot: Pillow GHSA-rr9w-vmjp-9cg9, kein Fix verfügbar | Lauf auf `cd5d67e` | Ausnahme bis 2027-01-31, verfällt bei Fix oder Versionswechsel |
| 3 | Pflicht-Checks erfassten Python 3.12–3.14 und den JS-Workspace nicht | Branch-Schutz, abgefragt am 23.12. | `All Tests Pass` ruft beide auf |
| 4 | Dependabot-uv-PRs dauerhaft rot (#416) | Job-Log von Lauf 50719172611, lokal nachgestellt | `required-version` als Untergrenze, Exporte für den Bot ausgeblendet |
| 5 | AppImage enthielt den ganzen Arbeitsordner, auch git-ignorierte private Daten | lokaler Bau brach an `.venv` ab | Positivliste; `app.asar` geprüft |
| 6 | `receipt_lint` auf Ordnern übersprang JSON und meldete PASS | Code und Lauf | JSON wird geprüft, leerer Ordner schlägt fehl |
| 7 | VOID-Backlog- und UI-Drift liefen in keiner CI | Suche in `.github/` | im Pflicht-Job von DeepJump |
| 8 | Kernsuite lief mehrfach; `ci.yml` wiederholte sie je Python-Version | Workflow-Dateien, Laufzeiten | Doppelläufe entfernt |
| 9 | Nur ein Workflow hatte ein Zeitlimit (GitHub-Standard: 6 Stunden) | Workflow-Dateien | Limit überall, vom Posture-Check erzwungen |
| 10 | `make verify` war milder als die CI (`claim-lint` ohne `--strict`) | `Makefile` | angeglichen |

Zu 5: Es gab nie ein GitHub-Release, also wurde darüber kein Paket verteilt.

## Prüfungen auf dem geänderten Stand

| Prüfung | Ergebnis |
|---|---|
| pytest `tests/` (Python 3.13, frische Umgebung aus dem neuen Lock) | 1426 passed, 2 skipped |
| Coverage `src/` + `tools/` | 77 % (Untergrenze 70 %) |
| FractalSense-pytest | 184 passed |
| Jest | 74 passed |
| Turbo typecheck, lint, build, test | 5/5 |
| ruff, black, mypy, bandit | sauber |
| Ports, Pointer, Claims, Receipts, Governance | PASS |
| `pnpm audit` | 0 Meldungen |
| `python tools/python_lock.py audit` | PASS, 1 befristet akzeptierte Meldung |
| Linux-AppImage | gebaut; Inhalt nur Laufzeitdateien |

## Nicht getan

- Kein Merge, kein Schließen von PRs oder Issues, keine Branch-Löschung, keine
  Änderung an GitHub-Einstellungen.
- GOLD (`index/`, `policies/`, `spec/`, `seeds/`, `VOIDMAP.yml`), Receipts und
  `NICHTRAUM/` blieben unverändert.
- Der Start des gepackten AppImage und die Python-Versionen 3.11, 3.12 und 3.14
  wurden lokal nicht geprüft; das übernimmt die CI des PR.
- macOS- und Windows-Pakete wurden nicht gebaut. `plist` 5 ist dort nur über einen
  Rundlauftest der Bibliotheksfunktion geprüft.

## Risiken

- `plist` 5 und `parse5` 8 liegen über dem, was electron-builder und jsdom
  anfordern. Sie laden nur mit nativem `require(esm)`, das `engines` sicherstellt.
- Dass Dependabot jetzt vollständige Locks schreibt, folgt aus Doku und Quellcode,
  ist aber noch nicht beobachtet.
- Die Pillow-Ausnahme läuft am 2027-01-31 ab und macht den Audit dann wieder rot.

## Offene Punkte

- [ ] ☐ Öffentlich prüfbare Nachweise (GitHub Artifact Attestations/Sigstore) neben
  HMAC: `docs/annex/SIGNED_BYTES_DECISION_NOTE_v0_1.md` hält die Entscheidung offen.
- [ ] ☐ Exporte `requirements*.txt` aufgeben? Kein Code im Repo installiert daraus.
  Ohne sie entfiele der letzte Handgriff an Dependabot-uv-PRs.
- [ ] ☐ Nach dem ersten uv-PR des Bots das Ergebnis in #416 festhalten.
- [ ] ☐ Secret Scanning und Push Protection einschalten (derzeit aus, Repo öffentlich).
- [ ] ☐ Branch `review/repo-abgleich` hat keinen PR; `scripts/branch_cleanup.sh` auf
  main löscht ohne Argumente gemergte lokale Branches, der Branch behebt das.
- [ ] ☐ Alte Branches: Liste und Befehle in `OUT/branch_cleanup_2026-10-07.md`.

## Artefakte

- `tools/python_lock.py`, `tests/unit/test_python_lock_contract.py`
- `.github/workflows/`, `docs/ci/WORKFLOW_MAP.md`, `docs/ci/PYTHON_LOCK.md`
- `pnpm-workspace.yaml`, `package.json`, `__tests__/unit/electron-package-files.test.js`

## Nachtrag vom selben Tag

Nach dem Merge von #494 und der Freigabe durch den Maintainer:

- **#416 beobachtet:** Der erste Bot-PR nach dem Fix (#497) hebt 23 direkte und indirekte
  Pakete an und ändert nur `pyproject.toml` und `uv.lock`. Rot war er allein wegen der
  fehlenden Exporte; ohne sie besteht sein Lock `python tools/python_lock.py check`.
- **Exporte archiviert:** `requirements*.txt` liegen in `NICHTRAUM/archive/`, der letzte
  Handgriff an diesen PRs entfällt.
- **Codecov-Upload entfernt:** Er scheiterte ohne Token („Token required“), auch schon vor
  #494 (Lauf vom 2026-12-11), und der Job blieb grün.
- **#482** geschlossen (Branch erhalten); **#498** bringt `review/repo-abgleich` als PR.

Offen bleiben die öffentlich prüfbaren Nachweise, Secret Scanning und die alten Branches.

## Nachtrag vom 2026-12-30

- **#416** ist geschlossen: #517 war ohne Nacharbeit grün, die Belege stehen im Issue.
- **`review/repo-abgleich`** ist mit #498 in `main`; `scripts/branch_cleanup.sh` berichtet nur noch.
- **Alte Branches**, jetzt auch `ci/dependabot-uv-exports`: verzeichnet und zum Löschen
  freigegeben, siehe `docs/audit/2026-12-30_repo_pflege_branches.md`.
