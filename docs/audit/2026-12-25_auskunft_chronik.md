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

## Zweiter Nachtrag vom selben Tag: „seit“ und Hinweise bei offenen Punkten

Auftrag Kevin/Fleks, 2026-12-25: #509 übernehmen (erledigt) und verwandte Verbesserungen, die bei
der Begutachtung auffielen, gleich mitbauen.

**Neu:**

- `seit <Tag>` beantwortet „Was ist passiert, seit ich zuletzt da war?“: Übernahmen, neue, geänderte
  und umgezogene Dokumente, VOID-Wechsel, neu notierte Punkte.
- `offen` stellt Punkte voran, bei denen sich das Genannte seit der Notiz verändert hat. Anlass: Von
  den Punkten, die am 25. Juni (154), 30. September (210) und 21. November (302) offen waren, findet
  sich später nur einer als erledigt wieder, umformuliert in der Release-Checkliste. Die Liste
  wächst also fast nur. Derzeit tragen 22 von 319 Punkten einen Hinweis.

**Dabei gefundene eigene Fehler, behoben:**

- Die Hauptlinie endete für das Werkzeug am 17. Januar 2026, weil dort ein neuer Anfang mit der
  älteren Geschichte zusammengeführt wurde. In der Chronik fehlten deshalb 33 direkte Ablagen vom
  ersten Commit (13. September 2025) bis zum 4. Januar 2026.
- PRs, die nur `main` in einen Zweig zurückholten (#6, #7, #15, #16, #17, #21), galten als
  Übernahmen. `REFACTOR_NOTES.md` trug dadurch die falsche Nummer #17; es kam ohne PR ins Haus.
- #459 („Python-Lock-Audit“) galt als Paket-Wartung und fehlte in der Chronik.
- Einträge standen im Januar 2026 nicht in zeitlicher Reihenfolge.
- Codex fand in acht Durchgängen 15 weitere Mängel, alle nachgestellt und behoben: Ein später
  nachgetragener Verweis zählte ab dem ersten Wort des Punkts; ein hin- und zurückverschobenes
  Dokument fehlte trotz geändertem Inhalt; ein abgehakter und wieder geöffneter Punkt zählte ab dem
  ersten Mal; zwei wortgleiche Punkte im selben Dokument galten als einer; bei mehreren
  hereingeholten fremden Anfängen endete die Suche nach der Hauptlinie nie; bei mehrfachem Umzug
  passte das Datum nicht zum genannten Ort; ein Rückfluss mit eigenem Inhalt verlor seine
  PR-Nummer; ein gelöschtes und wiederhergestelltes Dokument fehlte in `seit`; ein dazukommender
  alter Zweig ließ durchgehend offene Punkte neu aussehen; eine rückwärts laufende Uhr in der
  Geschichte verschob den Vergleichsstand; ein neu belegter Pfad führte zum falschen Dokument;
  gezeigt wurde das Schreibdatum statt des Tags, an dem etwas die Hauptlinie erreichte; ein Hinweis
  folgte dem Pfad statt dem Dokument; ein Dokument, das zum Verweis wurde, brach die Antwort ab.
  Im Repo selbst änderten sich dadurch nur einzelne Tage, etwa bei #74 vom 23. auf den 24. Januar.

**Gegenproben:**

| Frage | Verfahren | Ergebnis |
| --- | --- | --- |
| Stimmen die Hinweise? | alle offenen Punkte mit PR-Nummer gegen die Übernahmezeit bei GitHub | 22 PR-Nennungen bestätigt, 0 falsch, 0 übersehen |
| Stimmt `seit`? | 13 Stichtage: PRs gegen GitHub, Dokumente gegen `git diff` | Dokumentlisten gleich; PRs gleich bis auf den verschachtelten #74, der über einen anderen PR ankam |
| Trägt jedes Dokument den richtigen PR? | 366 Dokumente einzeln gegen GitHub | 315 gleich, 17 auch dort ohne, 34 hier leer, weil die Nummer im Commit-Text fehlt; 0 falsch |
| Hielt jede Zwischenfassung? | dieselben Zufalls-Repos nach jeder Änderung | nein: Eine Vereinfachung meldete alte Umzüge als neue. Sie lag nur auf dem Arbeitszweig, ist zurückgenommen und hat jetzt einen Test |
| Fällt in `seit` etwas durch? | 1540 zufällig erzeugte kleine Repos mit Zweigen, Umzügen, Löschungen und Rückholungen gegen den tatsächlichen Dateibestand, bei 700 davon auch nach Identität der Dokumente | keine Datei verschwiegen, keine PR-Liste falsch; in 5 Repos tauschten oder vereinten sich Inhalte, dort bleibt die Zuordnung Auslegung |
| Ist ein Punkt richtig datiert? | 1098 Punkte in 500 zufällig erzeugten Verläufen gegen eine stur ausgezählte Rechnung | 1093 gleich, 5 zu spät datiert: auf einem Zweig abgehakt und wieder geöffnet; steht als Grenze im Vertrag |
| Merken die Tests Fehler? | 80 absichtlich eingebaute Fehler | zwischendurch blieben einzelne unbemerkt; Tests ergänzt, am Ende alle bemerkt |

**Nicht getan:** kein Kästchen abgehakt, kein altes Dokument verändert. GOLD, Receipts, `NICHTRAUM/`
und Workflows sind unberührt. Ein Hinweis heißt nicht erledigt; das bleibt Lektüre.
