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
  Dokument?“, „Was ist passiert, seit ich vor drei Wochen zuletzt da war?“, „Was wurde aus dem Satz
  über die Resonanz?“ Die Instanz findet die Anleitung im Repo.

## Die sieben Fragen

| Frage | Befehl | Antwort |
| --- | --- | --- |
| Wo stehen wir? | `stand` | Letzte Übernahmen, Entscheidungen, offene VOIDs; ob der Klon hinter GitHub liegt |
| Wie kam ein Wort hierher? | `spur "Grüneisen"` | Erste Ablage und jede weitere Datei, im damaligen Wortlaut |
| Woher kommt diese Datei? | `herkunft docs/kenograms/LYRA.md` | Entstehung, Umzüge, Änderungen, wer sie nennt |
| … und eine Aussage darin? | `herkunft docs/triad_topology.md --stelle "Resonanz"` | Wo sie heute steht, seit wann, und jede Fassung im Wortlaut |
| Was ist seither passiert? | `seit 2026-12-01` | Übernahmen, neue, geänderte und umgezogene Dokumente, VOID-Wechsel, neu notierte Punkte |
| Was ist offen? | `offen` | Aktive VOIDs und nie abgehakte Punkte; zuerst die, bei denen sich etwas getan hat |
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

[ANNEX] `offen` stellt Punkte voran, bei denen sich das ausdrücklich Genannte verändert hat,
nachdem der Punkt notiert wurde: Ein PR kam auf die Hauptlinie, ein VOID wechselte den Status, eine
Datei entstand oder zog um. Verglichen wird die Abstammung der Commits, nicht das Datum. Das ist
eine Feststellung über das Genannte. Ob der Punkt damit erledigt ist, entscheidet die Lektüre;
abgehakt wird nichts.

[ANNEX] `seit` vergleicht mit dem letzten Stand der Hauptlinie vor dem genannten Tag. Es zählt der
Kalendertag, an dem etwas ankam, nicht wann es geschrieben wurde. Die Hauptlinie reicht dabei über
den Neuanfang vom 17. Januar 2026 hinweg bis zum ersten Commit vom 13. September 2025. Ein Dokument,
das heute wieder so dasteht wie damals, aber dazwischen anders war, wird eigens genannt.

## Zu einer Aussage zurückkehren

[ANNEX] Derselbe Satz kann nie angefasst oder eingeschränkt, gestrichen und wortgleich
zurückgeholt worden sein. Dem heutigen Text sieht man das nicht an. `herkunft … --stelle` zeigt
deshalb beides: wo der Wortlaut heute steht und den Weg dorthin.

- **Heute:** jede Stelle für sich, mit den Überschriften darüber und dem Tag, seit dem sie ohne
  Unterbrechung so dasteht. Hat eine Korrektur eine zweite Stelle übersehen, stehen beide da.
- **Hinweise am Anfang des Dokuments:** hervorgehobene Zeilen (`> …`) unter dem Titel, mit Tag. Sie
  können den Anspruch eines Satzes ändern, ohne den Satz zu berühren.
- **Weg hierher:** vorher und nachher, neu, fort, „wortgleich wieder da, fort war es seit …“,
  andere Überschriften, Titel oder Hinweis am Anfang neu oder fort, Umzug des Dokuments.

[ANNEX] `spur` zitiert weiterhin die erste Ablage und sagt mit „seither“ dazu, ob sich die Stellen,
ihre Überschriften, der Titel oder die Hinweise am Anfang danach verändert haben. Fehlt „seither“,
blieb all das, wie es war. Einwände im Text daneben meldet es nicht.

[ANNEX] Kein Wort der Antwort bewertet. Ob eine Änderung einschränkt, zurücknimmt oder nur
umformuliert, und was die frühere Fassung heute bedeutet, entscheidet, wer liest. „Dieser Wortlaut
stand hier in keiner sichtbaren Fassung“ ist eine vollständige Antwort.

[MODEL] Vorbild ist [LOG-ZN-ORBIT-001](../rzt/LOG_ZN_ORBIT_001.md), „Wiederkehr ist nicht
Identität“: Der Endpunkt gleicht sich, die Zahl der Umläufe steht nur im Weg. „Stand schon ab …
so da, dazwischen 1-mal fort“ überträgt diesen Gedanken auf Text. Das ist eine Anlehnung und belegt
den Operator nicht; `VOID-LOGZN-001` bleibt offen.

## Anschluss für KI-Instanzen

[ANNEX] `tools/auskunft_mcp.py` bietet dieselben sieben Fragen über das Model Context Protocol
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
- **Ein Hinweis „seitdem“ heißt nicht erledigt, und kein Hinweis heißt nicht: noch offen.** Er
  entsteht nur, wo ein Punkt eine Nummer, einen VOID oder einen Pfad nennt. Stand ein
  Punkt auf `main` durchgehend offen, während ihn ein Zweig abhakte und wieder öffnete, zählt der
  frühere Tag. Endeten beide beim selben Text, kann es der Tag des Wiederöffnens sein; ein Hinweis
  kann dann fehlen.
- **Kein Treffer heißt nicht: nie da gewesen.** Bilder, PDFs, Paketlisten (`uv.lock` u. ä.) und
  Dateien über 4 MiB werden nicht durchsucht.
- **„Vorher/nachher“ ist eine Vermutung** aus gemeinsamen Wörtern. Ohne deutliches Gegenstück steht
  „fort“ und „neu“ getrennt da, auch wenn das eine das andere ersetzt hat.
- **Der Weg einer Stelle endet am Dokument.** Wandert ein Gedanke in eine andere Datei oder steht der
  Einwand anderswo, zeigt das nur `spur`. Ein Einwand in anderen Worten bleibt auch dort unsichtbar.
- **Steht derselbe Satz mehrmals im Dokument,** ordnet die Umgebung zu, welcher seit wann dasteht.
  Stehen beide direkt nebeneinander oder kamen sie auf getrennten Zweigen dazu, können die Tage
  vertauscht sein. `--stelle` sagt das unter den heutigen Stellen.
- **Kamen zwei Zweige zum selben Text,** zeigt die Auskunft den Weg des einen. Schritte des anderen
  fehlen, und ein Tag kann zu spät liegen. `herkunft` sagt dann „Dieser Weg kann unvollständig sein“
  und nennt die ausgelassenen Schritte; `spur` weist unter „seither“ darauf hin. Bei `--stelle` steht
  der Hinweis nur, wenn der Wortlaut dort vorkam. Zusammengesetzt werden die Wege nicht.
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
