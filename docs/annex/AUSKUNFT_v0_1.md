# Auskunft: dem Repo Fragen stellen (v0.1)

**Status:** Review-Kandidat
**Authority-Status:** ANNEX · DERIVED
**Promotion-Effect:** none

[ANNEX] Das Repo kann über seinen eigenen Weg Auskunft geben: was wann dazukam, womit und in
welchem Wortlaut. Die Antworten zitieren Originale mit Datei, Zeile, Datum und Commit. Das
Werkzeug fasst nichts zusammen, bewertet nichts und schreibt nichts.

## Ohne Technik

- **Blättern:** Die [Chronik](../CHRONIK.md) führt alle Dokumente nach Entstehungszeit auf,
  jedes mit einem Klick zum Original.
- **Fragen:** In einem Chat mit einer KI-Instanz, die Zugriff auf das Repo hat, genügt eine
  gewöhnliche Frage. Zum Beispiel: „Wie kam die Schwelle ins Repo?“, „Woher stammt dieses
  Dokument?“, „Was ist seit Oktober offen geblieben?“ Die Instanz findet die Anleitung im Repo.

## Die sechs Fragen

| Frage | Befehl | Antwort |
| --- | --- | --- |
| Wo stehen wir? | `stand` | Letzte Übernahmen, Entscheidungen, offene VOIDs; ob der Klon hinter GitHub liegt |
| Wie kam ein Wort hierher? | `spur "Grüneisen"` | Erste Ablage und jede weitere Datei, im damaligen Wortlaut |
| Woher kommt diese Datei? | `herkunft docs/kenograms/LYRA.md` | Entstehung, Umzüge, Änderungen, wer sie nennt |
| Was ist offen? | `offen` | Aktive VOIDs und nie abgehakte Punkte |
| Wo steht etwas? | `suche "Membran"` | Dateien im heutigen Stand mit erster Fundstelle |
| Was steht da genau? | `lesen WELCOME.md` | Originalzeilen, nummeriert |

```bash
python3 tools/auskunft.py spur "Grüneisen"
make chronik          # docs/CHRONIK.md neu erzeugen
make chronik-check    # entspricht die Seite dem Commit, den sie nennt?
```

[ANNEX] `spur` sucht Umschriften (ü/ue, ß/ss) und die Schreibweisen der
[Suchkarte](corpus_search_aliases_v0_1.json) mit, weil „zuerst abgelegt“ sonst falsch wäre,
sobald ein Wort anfangs anders geschrieben war. Verwandte Begriffe sucht es nicht mit; das wäre
eine Deutung. Gefunden werden auch Wortteile: „Liebe“ steckt in „blieben“. `--wort` beschränkt auf
ganze Wörter. Für Suchfamilien, Zählungen und das private Korpus bleibt
[corpus_search](CORPUS_SEARCH_v0_1.md) zuständig.

## Anschluss für KI-Instanzen

[ANNEX] `tools/auskunft_mcp.py` bietet dieselben sechs Fragen über das Model Context Protocol
an, für Programme ohne Kommandozeile. Er braucht nur Python ab 3.11 und Git. Für die
VOIDMAP in `stand` und `offen` kommt PyYAML dazu (`make install-dev`); fehlt es, steht das in der
Antwort, der Rest bleibt vollständig.

- **Claude Code** erkennt den Server über [`.mcp.json`](../../.mcp.json) im Repo und fragt vor der
  ersten Nutzung einmal um Erlaubnis.
- **Codex:** `codex mcp add entaengelment -- python3 /voller/pfad/tools/auskunft_mcp.py`
- **Claude Desktop** und andere: denselben Befehl mit vollem Pfad in der jeweiligen
  MCP-Konfiguration eintragen.

[ANNEX] Unterstützt sind Clients mit `initialize` (Protokollfassungen bis 2025-11-25) und die
zustandslose Fassung 2026-07-28.

## Grenze der Membran

- [ANNEX] Lesbar ist nur, was eingecheckt ist. Private Ordner wie `out/` und alles nicht
  Übernommene sind nicht erreichbar, auch nicht über Umwege im Pfad. Was die Auskunft aus `main`
  zeigt, steht damit bereits öffentlich auf GitHub.
- [ANNEX] `NICHTRAUM/quarantine/` wird nicht ausgegeben (G5). Text aus `INBOX/` und
  `docs/intake/raw/` ist als ungeprüfter Eingang markiert.
- [ANNEX] Es gibt kein Werkzeug zum Schreiben und keinen Netzzugriff.
- [RISK] Lokale, noch nicht veröffentlichte Commits sind lesbar. Wer den Server an einen
  Cloud-Dienst anschließt, gibt gefragte Stellen daraus an diesen Dienst weiter.

## Was eine Antwort nicht belegt

- **Erste Ablage ist nicht Ursprung.** Das Repo beginnt im September 2025. Was vorher in
  Gesprächen oder auf Papier war, sieht die Auskunft nicht.
- **Gleiches Wort ist nicht gleiche Bedeutung.** Ein Wort darf hier mehrere Register tragen.
- **Ein offenes Kästchen ist kein offener Punkt.** Es heißt nur: damals nicht abgehakt.
- **Kein Treffer heißt nicht: nie da gewesen.** Bilder, PDFs, Paketlisten (`uv.lock` u. ä.) und
  Dateien über 4 MiB werden nicht durchsucht.
- **PR-Nummern** stammen aus den Commit-Texten. Wurde ein PR ohne Nummer im Text übernommen,
  bleibt die Angabe leer.

## Welchen Fehler das verhindert, und woran man merkt, dass es versagt

- **prevents:** Eine Instanz gibt gespeicherte Notizen als aktuellen Repo-Stand aus. Jede Antwort
  nennt Commit, Datum und Alter und warnt, wenn das zuletzt abgerufene GitHub-`main` weiter ist.
- **escape_detector:** Der Link in der Antwort führt auf GitHub zur zitierten Zeile. Steht der
  Wortlaut dort nicht, ist die Auskunft falsch. Diese Gegenprobe kommt ohne das Werkzeug aus.

## Rückweg

[ANNEX] Kein anderer Teil des Repos hängt davon ab. Zum Zurücknehmen genügt ein Revert des
Merges; Chronik und Werkzeuge verschwinden dann gemeinsam, die Originale bleiben unberührt.
