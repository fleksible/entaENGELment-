# Report: Aussagen im Zusammenhang wiederlesen

**Datum:** 2026-12-26
**Fokus:** Aussagen im Zusammenhang wiederlesen
**Stand:** Basis `700d360` (PR #510), Zweig `claude/aussagen-wiederlesen`

## Ziel

Prüfen, ob jemand, der zu einem vertrauten Gedanken zurückkehrt, erkennt, was sich inzwischen an
Wortlaut, Zusammenhang und Geltungsanspruch verändert hat. Bewährungsprobe ist die Essenz-Analyse
vom Januar 2026 und die spätere Korrektur der „Triadischen Resonanz“.

## 1. Bewährungsprobe: Triadische Resonanz

### Der Weg der Aussage

| Tag | Wo | Wortlaut |
|---|---|---|
| 2025-11-14, #3 | [triad_topology](../triad_topology.md) | „Das ist nicht Zufall. Das ist Resonanz.“ |
| 2026-01-03, #19 | [Essenz-Analyse](../../REPOSITORY_ESSENZ_ANALYSE.md) | „**spontan identische Strukturen** […] ohne direkte Kommunikation – ein empirisches Artefakt nicht-lokaler Kohärenz“ |
| 2026-01-04, #38 | Essenz-Analyse v2.0 | „Emergente strukturelle Kohärenz zwischen drei unabhängigen Entwicklungssträngen […] ohne zentrale Koordination“, dazu eine „messbare“ Korrelation |
| 2026-01-16, #52 | [negations](../negations.md) | „EntaENGELment ist KEIN Experiment zur Nicht-Lokalität“ |
| 2026-07-26, #331 | Essenz-Analyse | „Dokumentierte strukturelle Ähnlichkeiten […]. Unabhängigkeit, Baseline und Signifikanz sind nicht belegt; „Nicht-Lokalität“ ist nur eine Metapher.“ |

Die Analyse vom Januar hat die starke Deutung nicht erfunden: „identisch“, „messbar“ und „ohne direkte
Kommunikation“ standen schon im November da. Sie übernahm das ungeprüft und machte daraus ein
„empirisches Artefakt“. Zwischen dem 16. Januar und dem 26. Juli standen Behauptung und Verneinung
im selben Repo nebeneinander.

### Was heute davon getragen wird

- **Getragen:** Die Texte beschreiben ähnliche Strukturen, und das ist dokumentiert. „Resonanz“ ist
  der Projektname für diese Beobachtung. Die Frage, wie zwischen drei Polen ohne zentrale
  Koordination Struktur entsteht, steht seit dem 14. November 2025 offen und ist es weiterhin.
- **Nicht getragen:** unabhängig, identisch, messbar, nicht-lokal, empirischer Befund.
- **Aus dem Repo nicht prüfbar:** „7×9“ kommt hier zum ersten Mal in genau dem Dokument vor, das
  die Ähnlichkeit feststellt; die Gegenstücke „Horus-POVM“ und `phi_chain.jsonl` stehen nur dort. Die
  Gespräche, aus denen die Ähnlichkeit stammt, liegen nicht hier. Das heißt nicht, dass es sie
  nicht gab.
- **Unvollständig geblieben:** Das Protokoll, in dem alle drei Pole getrennt antworten sollten
  (Stufe 3), ist beschrieben; Vorlage und Vergleichsskript liegen seit November bereit. Die
  Ergebnisdatei `docs/kenogram_triad_coherence.md` gab es in keinem sichtbaren Stand.

### Hinzugekommene Einschränkungen

- ein Hinweis am Anfang beider Dokumente (Claim-Korrektur, Claim-Grenze)
- vier offene Alternativerklärungen: Zufall, gemeinsame Trainingsdaten, Überlappung von Prompt und
  Kontext, nachträgliche Auswahl
- ein Test, der vier alte Formulierungen in fünf öffentlichen Dateien sperrt

### Wo frühere Formulierungen weiter stehen

Der Hinweis am Anfang deckt sie ab; am Ort selbst stehen sie unverändert seit dem 4. Januar, die
letzte seit dem 14. November:

| Stelle | Wortlaut |
|---|---|
| Essenz-Analyse Z. 187 | „Emergente Kohärenz ohne zentrale Koordination“ |
| Essenz-Analyse Z. 415 | „Dokumentierte EPR-artige Korrelation in Begriffssystemen“ |
| Essenz-Analyse Z. 416 und 710 | „Non-Local Coherence“ als Titel einer möglichen Veröffentlichung |
| Essenz-Analyse Z. 679 | „emergente Kohärenz ohne zentrale Koordination“, im Fazit unter „Konzeptuelle Stärken“ |
| Essenz-Analyse Z. 130 | „Receipt-Chain (append-only, cryptographically linked)“, obwohl die Verkettung am 5. Januar als unzutreffend gestrichen wurde |
| triad_topology Z. 154 | „**Nicht-kausale Kohärenz** — Resonanzgleichzeitigkeit ohne zentrale Koordination“ |

Diese Stellen sind hier nur aufgeführt und nicht geändert. Ob sie als Zeugnis ihrer Zeit stehen
bleiben oder einen eigenen Vermerk bekommen, ist eine Frage der Bedeutung.

### Eine Wiederkehr unter anderen Bedingungen

„Receipt-Chain mit prev_hash-Verkettung“ stand am 4. Januar in der Analyse und wurde am 5. Januar
gestrichen, weil Receipts nicht verkettet sind (#41). Am 7. Januar kam mit #40 ein `prev_hash` in
`src/core/ledger.py` dazu: Dort sind Laufzeit-Ereignisse tatsächlich verkettet. Das Wort kehrte
zurück und meint etwas anderes. Ob beides zusammenhängt, geht aus der Geschichte nicht hervor.

## 2. Konnte man das mit der bisherigen Auskunft selbst nachvollziehen?

Nein, nur in Teilen.

| Frage | Antwort vorher |
|---|---|
| `spur "Triadische Resonanz"` | nur der Satz vom 3. Januar, kein Wort von der Korrektur |
| `spur "Das ist nicht Zufall"` | „in 1 weiteren stand es früher“, ohne Tag und Ersatz |
| `herkunft REPOSITORY_ESSENZ_ANALYSE.md` | sechs Schritte mit Commit-Titeln, kein Wortlaut |
| `lesen`, `suche` | der heutige Stand, richtig und ohne Vorgeschichte |

Wer `spur` fragte, bekam also gerade die zurückgenommene Fassung zitiert.

## 3. Gegenprobe: zwei Wege, ein Endzustand

Zwei künstliche Repos mit gleichen Tagen und gleichen Commit-Texten. In einem bleibt die Aussage
stehen, im anderen wird sie eingeschränkt, gestrichen und wortgleich zurückgeholt. Git bestätigt
denselben Endzustand (gleicher Baum-Hash). Unterscheiden sich die Antworten?

| Frage | vorher | nachher |
|---|---|---|
| `lesen`, `suche`, `stand`, `offen` | nein | nein, sie beschreiben das Heute |
| `spur` | **nein** | ja, Tage der Änderungen |
| `seit`, Rückkehr nach dem ganzen Umweg | **nein** | ja, „dazwischen anders, heute wieder wie damals“ |
| `seit`, Rückkehr mitten im Umweg | ja, „geändert“ | unverändert |
| `herkunft` | nur 1 gegen 4 Schritte | unverändert |
| `herkunft --stelle` | gab es nicht | ja, jeder Schritt im Wortlaut |

Der heutige Text allein reicht nicht; das entspricht dem Grundgedanken von
[LOG-ZN-ORBIT-001](../rzt/LOG_ZN_ORBIT_001.md): Der Endpunkt gleicht sich, die Umläufe stehen nur im
Weg. Die Gegenprobe belegt eine Eigenschaft von Texten in Git. Sie belegt nicht den Operator, und
`VOID-LOGZN-001` ist unverändert offen. Von den drei Bedingungen des Operators zeigt sie zwei:
sichtbare Wiederkehr und ein entwickelbares Gedächtnis davon. Die dritte, ob die neue Windung die
Lesbarkeit verändert, beantwortet nur, wer liest.

## Aktionen

- [x] `herkunft <pfad> --stelle "<Wortlaut>"`: heutige Stellen mit Überschriften und Tag, Hinweise am Anfang des
  Dokuments, jeder Schritt im Wortlaut
- [x] `spur` sagt mit „seither“, ob sich eine zitierte Stelle oder der Hinweis darüber geändert hat
- [x] `seit` nennt Dokumente, die dazwischen anders waren und heute wieder wie damals sind
- [x] Hinweis, wo zusammengelaufene Zweige den gezeigten Weg unvollständig machen, mit den
  ausgelassenen Schritten (nach dem Gespräch vom 2026-12-26 ergänzt)
- [x] dieselben Angaben über MCP; Skill, Vertrag und Changelog nachgeführt
- [x] Gegenprobe als dauerhafter Test

Keine neue Datei im Werkzeug, keine achte Frage, kein Speicher, keine Abhängigkeit.

## Gegenproben

| Behauptung | Gegenprobe | Ergebnis |
|---|---|---|
| Kein Schritt fehlt | 194 zufällige Geschichten ohne Zweige, Neuberechnung aus jedem Commit | 1197 von 1197 Schritten gleich, darunter 311 Rückkehren |
| Auch mit Zweigen | 328 zufällige Geschichten mit Zweigen | 2279 von 2349 Schritten gleich; 70 fehlen, weil zwei Zweige zum selben Text kamen |
| Fehlende Schritte werden angesagt | dieselben 328 Geschichten | bei allen 70 steht der Hinweis; von 288 vollständigen Geschichten tragen ihn 20 vorsorglich, von den 194 ohne Zweige keine |
| Gleiche Sätze behalten je ihr Alter | 300 Geschichten mit demselben Satz an mehreren Stellen | einzeln stehend 555 von 563 richtig; direkt nebeneinander nicht entscheidbar, oft vertauscht |
| „So seit“ stimmt hier | jeder nur einmal vorkommende Absatz aus 117 Dokumenten dieses Repos | 9593 von 9597 gleich; 4 Zeilen im Masterindex wurden am 4. Januar gestrichen und am selben Tag zurückgeholt, die Auskunft zählt ab der Rückkehr und zeigt die Pause |
| Tests merken Fehler | 78 neue und 80 frühere absichtliche Fehler | alle bemerkt; 7 der neuen erst nach zusätzlichen Tests |
| Frühere Antworten bleiben | `offen` vorher und nachher | gleich |

Im echten Repo ist bisher keine inhaltliche Aussage verschwunden und wortgleich zurückgekehrt. Fünf
Zeilen taten das am selben Tag, alle technisch. Auch das ist ein Ergebnis.

Codex fand in mehreren Runden dreizehn Lücken. Zwölf sind behoben:

- ein entfernter Vorbehalt am Dokumentanfang blieb unbemerkt
- ein Satz, den erst die Zusammenführung zweier Zweige fallen ließ, verschwand ohne Eintrag
- eine beim Zusammenführen hinzugesetzte gleiche Stelle ging verloren
- ein eingeschobener gleicher Satz übernahm das Alter des älteren
- rückten zwei gleiche Sätze unter eine Überschrift, fehlte der Wechsel
- änderte sich in einer Überschrift nur eine Zahl („Stufe 2“ zu „Stufe 3“), fehlte er ebenso
- änderte sich nur eine übergeordnete Überschrift oder der Titel, fehlte er auch, zuletzt noch dort,
  wo die gesuchte Aussage selbst eine Überschrift ist
- `offen` übersah, wenn ein genannter Pfad durch Umzug eines älteren Dokuments entstand
- `spur` zitierte ein später ersetztes Dokument ohne Warnung
- `spur` schwieg über eine spätere Fassung, die zu groß zum Lesen ist
- `seit` übersah ein geändertes, entferntes und wie damals neu angelegtes Dokument

Die letzte ist nicht aufgelöst, sondern wird gesagt: Kommt derselbe Satz auf zwei Zweigen an
verschiedenen Stellen dazu, können die Tage vertauscht sein. Eine weitere Meldung betraf eine ungenaue
Zusage im Vertrag und ist dort berichtigt. Beim Nachprüfen fiel außerdem auf, dass ein Datum am
Zeilenanfang („26. Juli“) einen Satz teilte; auch das ist behoben.

### Zusammenlaufende Zweige

Kommen zwei Zweige auf eigenen Wegen zum selben Text, folgt die Auskunft einem davon. Die Gegenprobe
baut genau das: ein Weg über eine engere Fassung, einer direkt, dann die Zusammenführung. Die Antwort
nennt jetzt jeden Schritt, entweder im Weg oder unter „nicht gezeigt“. Bei gleichem Endtext mit nur
einem Weg und bei einem gewöhnlich übernommenen Zweig steht kein Hinweis.

Im echten Repo betrifft das 49 von 885 Dateien, darunter die README; keines der Dokumente zur Triade.
Parallele Geschichten zu einer zusammenzusetzen, bleibt offen.

## Nicht getan

- Kein Merge. Keine Änderung an der Essenz-Analyse, an `triad_topology.md` oder `negations.md`.
- GOLD, Receipts, `NICHTRAUM/` und `INBOX/` sind unverändert.
- Keine Bewertung von Änderungen, keine Suche nach ähnlichen Gedanken, keine Vorschläge für
  Verbindungen. Die Auskunft legt Fassungen nebeneinander; Verbindungen findet, wer liest.
- Nicht geprüft: ob Menschen mit der neuen Antwort zurechtkommen. Das zeigt erst der Gebrauch.

## Risiken

- „Vorher/nachher“ beruht auf gemeinsamen Wörtern und kann danebenliegen. Es ist so gekennzeichnet.
- Verfolgt wird ein Dokument. Die Verneinung vom 16. Januar steht in einer anderen Datei und
  erscheint nur in `spur`, und auch dort nur, weil sie dasselbe Wort benutzt.

## Offene Punkte

- [ ] ☐ Sollen die sieben alten Formulierungen einen Vermerk am Ort bekommen oder als Zeugnis bleiben?
- [ ] ☐ Stufe 3 der Triade: Protokoll, Vorlage und Vergleichsskript liegen bereit, die drei Antworten fehlen.

## Rückweg

Ein Revert des Merges genügt. Die Originale werden nur gelesen.

## Artefakte

- `tools/auskunft.py`, `tools/auskunft_mcp.py`, `tests/unit/test_auskunft.py`
- `docs/annex/AUSKUNFT_v0_1.md`, `.agents/skills/repo-auskunft/SKILL.md`
