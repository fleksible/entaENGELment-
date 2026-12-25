# Report: Auskunft und Chronik

**Datum:** 2026-12-25
**Fokus:** Repo auskunftsfähig machen
**Stand:** Basis `1b785ad` (main), Zweig `claude/auskunft-chronik`

## Ziel

Das Repo auf ein neues Niveau heben. Gewählt wurde die Lücke, die beim Durchgehen am größten
war: Es dient als Inhaltsverzeichnis und Chronik, ließ sich so aber kaum benutzen.

## Befund

Ausgangspunkt war ein grüner Stand (`make verify`: 1433 Tests bestanden, 2 übersprungen). Kein
Dokument enthielt einen toten relativen Link. Es fehlten die Wege:

| Vom Eingang (README, WELCOME) aus anklickbar | vorher | nachher |
|---|---|---|
| Inhaltsdokumente unter `docs/` | 26 von 137 | 138 von 138 |
| Prüfberichte | 3 von 133 | 133 von 133 |
| alle Markdown-Dokumente ohne Nichtraum | 49 von 362 | 363 von 365 |

ADR-0006, die Rollenaufteilung zwischen Mensch und Agenten, war von dort nicht erreichbar. Die zwei
fehlenden Dateien sind die beiden neuen Skill-Texte; der nächste `make chronik` nimmt sie auf.

## Aktionen

- [x] `tools/auskunft.py`: sechs lesende Fragen an die Git-Geschichte, Antworten im Wortlaut
- [x] `tools/chronik_seite.py` und `docs/CHRONIK.md`: Inhaltsverzeichnis nach Entstehungszeit
- [x] `tools/auskunft_mcp.py`, `.mcp.json`: dieselben Fragen über MCP
- [x] Skill `repo-auskunft` unter `.agents/skills/` und `.claude/skills/`
- [x] Links in README, WELCOME und Masterindex; Vertrag `docs/annex/AUSKUNFT_v0_1.md`

## Gegenproben

| Behauptung | Gegenprobe | Ergebnis |
|---|---|---|
| PR-Nummern stimmen | alle erkannten gegen die GitHub-API | 342 erkannt, 0 falsch; 58 der 400 PRs ohne Nummer im Commit-Text bleiben leer |
| „Zuerst abgelegt“ stimmt | drei Stichproben zu je 150 Wörtern gegen `git log -S` | 439 gleich; 6 kamen in Merges, die die Gegenprobe auslässt; 5 stehen früher nur in Paketlisten, die nicht durchsucht werden |
| Entstehungsdatum stimmt | 362 Dokumente gegen `git log --follow` | 361 gleicher Tag oder nur hier auffindbar; 1 Datei ist eine Kopie und trägt das Datum der Kopie |
| Server spricht das Protokoll | offizieller Python-Client `mcp` 2.4.1 | beide Bauarten (2026-07-28 und 2025-11-25) verbunden und beantwortet |
| Tests merken Fehler | 28 absichtlich eingebaute Fehler | alle bemerkt |
| Seite ist lesbar | als HTML gerendert, Handybreite | 684 Einträge, 373 relative Links, keiner tot |

Die Gegenproben fanden fünf eigene Fehler, die behoben sind: PR-Nummern aus Zweigen, die nicht
direkt auf der Hauptlinie lagen; „zuerst“ bei anderer Schreibweise (Grueneisen vor Grüneisen);
Titel mit eckigen Klammern; ein Datumsformat, das als nummerierte Liste gelesen wurde; „Liebe“ traf auch „blieben“, dafür gibt es jetzt `--wort`.

## Nicht getan

- Kein Merge, kein Tag, kein Release, keine Änderung an GitHub-Einstellungen.
- GOLD, Receipts, `NICHTRAUM/` und `INBOX/` sind unverändert.
- Kein neuer Workflow und kein neues Gate. Die Chronik kann veralten; `stand` zählt dann, was fehlt.
- Keine neue Abhängigkeit, `uv.lock` ist unverändert.
- Keine Prioritäten für VOIDs vergeben (ADR-0006, D9).

## Risiken

- Das MCP-Protokoll wird weiterentwickelt. Die Hülle ist klein (unter 300 Zeilen) und kann durch
  das offizielle SDK ersetzt werden, ohne die Antworten zu ändern.
- Auffindbar heißt nicht verstanden. Die Zahl oben misst Klicks, keine Lesbarkeit.
- Claude Code, Codex und Claude Desktop wurden nicht selbst angeschlossen; geprüft ist der
  offizielle Client.

## Offene Punkte

- [x] Nach dem Merge einmal `make chronik` ausgeführt (2026-12-25), die neuen Dateien sind aufgeführt.
- [ ] ☐ Die überarbeiteten Release-Prüfungen vom 2026-12-23 sind noch nicht im Repo; dieser Zweig
  berührt `release.yml` nicht.

## Artefakte

- `tools/auskunft.py`, `tools/auskunft_mcp.py`, `tools/chronik_seite.py`
- `tests/unit/test_auskunft.py`
- `docs/CHRONIK.md`, `docs/annex/AUSKUNFT_v0_1.md`

## Nachtrag vom selben Tag

#507 wurde übernommen, bevor die automatische Codex-Prüfung fertig war. Sie nannte danach drei
Mängel, bei der Nachbesserung einen vierten. Alle ließen sich nachstellen und sind behoben:

- **Neu belegter Pfad:** Wurde ein Dokument archiviert und am alten Ort ein neues angelegt, erbte
  das neue dessen Datum. Im Repo betraf das `ci.yml` und `uv.lock`.
- **Getrennte Wege auf zwei Zweigen:** Dateien wurden nicht je Zweig verfolgt. Dadurch nannte die
  Chronik bei zwei Dokumenten PR #72 statt #71 (gleicher Tag, GitHub bestätigt #71). Berichtigt.
- **Großes Ü:** „Überraschung“ fand ein früheres „Ueberraschung“ nicht, „überraschung“ schon.
- **Laufender Server:** Nach `git fetch --unshallow` antwortete er bis zum Neustart weiter aus der
  unvollständigen Geschichte.

Gegenproben: Für alle Dateien endet der ermittelte Lebenslauf beim tatsächlichen heutigen Inhalt.
Die Entstehungstage aller Dokumente stimmen mit `git log --follow` überein, bis auf die oben
genannte Kopie und fünf Berichte, die dort fehlen, weil sie in Merges entstanden. 38 absichtlich
eingebaute Fehler wurden alle bemerkt.

Der Prüffehler lag darin, PR-Nummern nur je Commit mit GitHub zu vergleichen, nicht je Dokument.
Ablauf-Lehre: Nach „Ready for review“ erst die Codex-Prüfung abwarten, dann übernehmen; die
Pflichtchecks schließen sie nicht ein.
