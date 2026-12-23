# entaENGELment · Repo-Übersicht und Abgleich

Arbeitsentwurf · ANNEX / DERIVED · Erstsichtung am 11. Dezember 2026 · Basis [`cd5d67e`](https://github.com/fleksible/entaENGELment-/commit/cd5d67e5efb34028f8202e3154933ed925f144b6)

## Aktuell auf GitHub

- [Originalstand auf `main`](https://github.com/fleksible/entaENGELment-/tree/main)
- [Änderungen der Arbeitskopie](https://github.com/fleksible/entaENGELment-/pull/498/files), seit dem 23. Dezember 2026 über #498 in `main`
- [Seitdem hinzugekommene Änderungen auf `main`](https://github.com/fleksible/entaENGELment-/compare/f15aaf9f2c15deca265c2d41bbf602d5c199f062...main)
- [Offene Pull Requests](https://github.com/fleksible/entaENGELment-/pulls?q=is%3Apr+is%3Aopen), [offene Issues](https://github.com/fleksible/entaENGELment-/issues?q=is%3Aissue+is%3Aopen) und [CI-Läufe auf `main`](https://github.com/fleksible/entaENGELment-/actions?query=branch%3Amain)

Die Arbeitskopie war der Zweig `review/repo-abgleich`. GitHub hat ihn nach dem Merge gelöscht. Sein letzter Commit [`f15aaf9`](https://github.com/fleksible/entaENGELment-/commit/f15aaf9f2c15deca265c2d41bbf602d5c199f062) bleibt über die Historie von `main` erreichbar. Der zweite Link vergleicht ihn bei jedem Öffnen mit der aktuellen Spitze von `main`.

## Wohin für welche Frage?

| Frage | Einstieg |
| --- | --- |
| Was baut das Projekt? | [Willkommen](../../../WELCOME.md) und [Projektkonstellation](../../PROJECT_CONSTELLATION_MAP_v0_1.md) |
| Was lässt sich ausführen? | [Technischer Einstieg](../../START_HERE.md), [Python-Kern](../../../src/), [UI](../../../ui-app/) |
| Was wurde geprüft? | [Audit-Berichte](../../audit/), [Tests](../../../tests/), [CI-Übersicht](../../ci/WORKFLOW_MAP.md) |
| Was ist eine offene Forschungsfrage? | [VOIDMAP](../../../VOIDMAP.yml) und [Geltungsgrenzen](../../negations.md) |
| Wo liegen Entwürfe und längere Projektstränge? | [Intake](../README.md), [tesser3TAKT](../../tesser3takt/README.md), [GRIMM](../../narratives/grimm2/README.md) |
| Wo finde ich Regeln und Verträge? | [Index](../../../index/), [Policies](../../../policies/) und [Specs](../../../spec/) |

## Befunde der Erstsichtung

- **Navigation.** Gezählt wurden 864 versionierte Dateien am Ausgangscommit, davon 298 unter `docs/`. README und Welcome führten als Einstieg zur historischen Essenz-Analyse vom Januar. Die Arbeitskopie markiert deren Alter, verlinkt den aktuellen Einstieg und korrigiert die beiden Quellpfade zu den UI-Routen.
- **Zweige.** Auf GitHub waren 22 Zweige zusätzlich zu `main` sichtbar. Die Spitze von neun lag bereits in der Historie von `main`. 13 hatten Commits außerhalb dieser Historie. Die Commit-Abstammung allein sagt nichts über eine inhaltliche Übernahme per Squash oder den Zweck einer Referenz. Der Zweigbericht unten zeigt deshalb die Abstammung als Befund.
- **Skript.** Die Fassung von [`scripts/branch_cleanup.sh` am Ausgangscommit](https://github.com/fleksible/entaENGELment-/blob/cd5d67e5efb34028f8202e3154933ed925f144b6/scripts/branch_cleanup.sh) enthielt zwei aufeinanderfolgende Implementierungen. Der erste Block konnte bei einem Aufruf ohne Parameter lokale Zweige löschen. In der Arbeitskopie liefert der bisherige Einstieg einen Branch-Bericht. `--dry-run` bleibt gültig, `--execute` wird abgewiesen.

### Integrations- und Prüfstand am 11. Dezember

| Gegenstand | Beobachtung | Offene Abnahme |
| --- | --- | --- |
| Quickstart [#485](https://github.com/fleksible/entaENGELment-/pull/485) und Locks/Audits [#486](https://github.com/fleksible/entaENGELment-/pull/486) | Beide Merge-Commits liegen in der Historie der Basis. Python- und JS-Dependency-Audit waren im [Integrationslauf](https://github.com/fleksible/entaENGELment-/actions/runs/47896061551) erfolgreich. | Aus diesen Läufen folgt der integrierte Patchstand. Der automatische Update-Zyklus wird in #416 geprüft. |
| Dependabot [#416](https://github.com/fleksible/entaENGELment-/issues/416) / [#482](https://github.com/fleksible/entaENGELment-/pull/482) | #482 ist ein separater Entwurf für einen Reparaturpfad. Seine Beschreibung dokumentiert einen Versuch mit gespeicherten PR-Daten und simulierten GitHub-Antworten. | Ein frischer Naturlauf muss Lock und vier Exporte von Anfang an konsistent liefern. Ein unverändert grüner Begleit-PR aus einem echten Bot-Zyklus würde den separaten Reparaturpfad belegen. |
| Phasen-Replay [#418](https://github.com/fleksible/entaENGELment-/issues/418) / [#487](https://github.com/fleksible/entaENGELment-/pull/487) | Entwurf `6a3e334`: Export, erneute Prüfung des Exports und 18 gezielte Tests lokal bestanden. Geprüft wurde ein synthetischer Übergang der relativen Toy-Phase. [#423](https://github.com/fleksible/entaENGELment-/pull/423) liefert den früheren Modellkandidaten. | HUD HOLD, Kη-03 UNBOUND. Zu entscheiden sind die tatsächliche Referenzgröße und die Bindung an Samples, Frames und Boundaries. |

**Abgeleitete Einschätzung.** Die Orientierungslücke liegt vor allem zwischen Git-Stand, Review und Forschungsstatus. Der Entwurf setzt deshalb auf dieselben Quellen, die schon heute gepflegt werden. Eine einfache Gegenprobe ist, nach dem nächsten Merge vom Einstieg aus Originaländerung, offenen Entwurf und zugehörigen Prüfbeleg wiederzufinden.

## Abgleich im lokalen Klon

```sh
git clone https://github.com/fleksible/entaENGELment-.git
cd entaENGELment-
bash scripts/branch_cleanup.sh
```

Der Befehl aktualisiert die lokalen `origin/*`-Referenzen und zeigt, wie viele Commits jeweils nur auf `origin/main` oder nur im eigenen Checkout liegen. Darunter erscheinen Zweige nach Commit-Abstammung mit Hash und Datum. Der Bericht bildet versionierte Stände ab. Für laufende Änderungen im Arbeitsverzeichnis gibt es `git status`.

Was seit der Arbeitskopie auf `main` dazugekommen ist, zeigt dieser Vergleich.

```sh
git diff --stat f15aaf9 origin/main
```
