# RC-Vorprüfung — v0.1.0-rc1 — 2026-12-23

**Geprüfter Stand:** `main` bei `ce38f2e`, frischer Klon, Arbeitsbaum vorher und nachher sauber
**Umfang:** nur Vorbereitung. Kein Tag, kein Release, keine Einstellung geändert.
**Ersetzt nicht:** die Prüfung durch `release.yml` am Tag. Der Nachweis vom
[2026-05-18](RC_PREFLIGHT_v0.1.0-rc1_2026-05-18.md) bleibt als früherer Stand erhalten.

## Release-Gates

Die Schritte stammen wörtlich aus `release.yml`, ausgeführt mit Python 3.13.18. Der Workflow
nutzt Python 3.11; dafür steht der CI-Lauf auf demselben Commit.

| Gate | Ergebnis | Beobachtung |
|---|---|---|
| 1 Pointer | PASS, 1 Hinweis | Kern vollständig. 4 optionale `out/*`-Dateien fehlen; sie entstehen erst beim Lauf. |
| 2 Claims | PASS | keine ungetaggten Claims |
| 3 Ports | PASS | keine Fehler |
| 4 Receipts | PASS | alle Dateien in `receipts/` |
| 5 VOID-Zuständigkeit | PASS | jeder aktive VOID hat einen Owner |
| 6 Tests | PASS | 1433 bestanden, 2 übersprungen |
| 7 Stub-Metriken | PASS | keine Treffer |

Gate 7 besteht mit `bash -e`, der Standard-Shell von GitHub. Mit zusätzlichem `pipefail` bricht es
ab, weil `grep` ohne Treffer 1 zurückgibt. Wer den Schritt auf `shell: bash` umstellt, muss das
anpassen.

## CI auf GitHub

- `ce38f2e`: 7 von 7 Push-Workflows grün, darunter Python 3.11 bis 3.14 und DeepJump.
- `Security Audit` und `Desktop AppImage`: zuletzt grün auf `fcda804` am selben Tag. Die
  Lockfiles sind seitdem unverändert.

## Release-Dateien

- Quellarchiv und SBOM in einem frischen Klon gebaut, mit den Schritten aus `release.yml`. Das
  ausgepackte Archiv besteht Pointer- und Claim-Lint. `INBOX/` und `NICHTRAUM/` fehlen wie gewollt.
- Release-Notizen für den ersten Tag: rund 46 KB, GitHub erlaubt 125.000 Zeichen.
- Suche nach Geheimnissen im Archiv mit `detect-secrets` und festen Mustern für Schlüssel und
  Tokens: keine echten Geheimnisse. Die 8 Schlüsselwort-Treffer sind Testwerte, Kommentare und
  Prüfcode. Die 1128 Treffer für hohe Entropie sind nur nach Datei und Typ gesichtet: fast alle
  in `pnpm-lock.yaml`, der Rest Hashes in Manifesten, Receipts, Prüfberichten, Tests und
  `Index.html`. Keine privaten E-Mail-Adressen und keine lokalen
  Benutzerpfade gefunden.

## Nicht geprüft

- Attestation, Übergabe zwischen den Jobs und Anlegen des Entwurfs auf GitHub. Das zeigt erst der
  Tag, und jede Attestation ist dauerhaft öffentlich.
- Fachliche Aussagen in den Dokumenten und die Lizenzfrage.

## Einstellungen am 2026-12-23

| Einstellung | Stand |
|---|---|
| Tags, Releases | keine |
| Immutable releases | aus |
| Private vulnerability reporting | an |
| Secret Scanning, Push Protection | aus |
