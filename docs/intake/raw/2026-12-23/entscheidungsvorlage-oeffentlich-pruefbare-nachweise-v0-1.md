# Entscheidungsvorlage: Öffentlich prüfbare Nachweise

**Status:** Option B am 2026-12-23 vom Maintainer zur Vorbereitung als PR beauftragt. Offen:
Merge, erster Tag, „Immutable releases“ und Frage 5. Angekreuzte Fragen sind im PR wie empfohlen
vorbereitet, bestätigt werden sie erst mit dem Merge. Der übrige Text ist der Stand davor.
**Claim-Status:** [SPEC-WIP] · **Authority-Status:** ANNEX / Intake
**Datum:** 2026-12-23 · **Stand:** `main` bei `fcda804`
**Baut auf:** `docs/annex/SIGNED_BYTES_DECISION_NOTE_v0_1.md` (Punkte E1 bis E4)

## Worum es geht

Heute kann niemand außerhalb des Projekts prüfen, ob ein Nachweis von entaENGELment echt
ist. Zu entscheiden ist, ob sich das ändern soll und wofür.

**Empfehlung:** Ja, aber nur für Releases (Option B). Jedes Release bekommt eine
GitHub-Attestation und wird nach der Veröffentlichung unveränderlich. HMAC bleibt für die
internen Receipts, wie es ist. Laufende CI-Ergebnisse werden nicht attestiert.

Das lohnt sich erst mit dem ersten Release. Bisher gibt es weder ein Release noch einen Tag.

## Ausgangslage

- **Nur Secret-Inhaber können prüfen.** Receipts sind mit HMAC-SHA256 signiert. Wer prüfen
  kann, kann mit demselben Secret auch signieren.
- **Die signierten Messwerte sind Beispielwerte.** Der DeepJump-Lauf auf `main` signiert
  immer `H=0.85`, `DMI=4.8`, `PHI=0.75`. Sie stehen fest in
  `.github/workflows/deepjump-audit.reusable.yml` und sind dort auch so kommentiert.
  Aussagekräftig ist nur `STATUS=PASS`, weil der Schritt erst nach bestandenen Prüfungen läuft.
- **CI-Nachweise laufen ab.** Das DeepJump-Paket und die SBOM verschwinden nach 90 Tagen, das
  Evidence Bundle nach 14.

## Was eine Attestation belegt

GitHub signiert ohne eigenen Schlüssel des Projekts: „Dieser Workflow hat in diesem Repo auf
diesem Commit genau diese Datei erzeugt.“ Prüfen lässt sich das mit der GitHub-CLI, ohne
Secret und ohne Zugriff auf das Projekt.

Sie belegt **nicht**, dass der Inhalt stimmt, dass Messwerte echt sind oder dass ein Mensch
zugestimmt hat. Man vertraut dabei GitHub und Sigstore. Wer das GitHub-Konto übernimmt, kann
gültige Attestations erzeugen.

## Optionen

| | Was | Dafür | Dagegen |
|---|---|---|---|
| **A** | Bei HMAC bleiben | Kein Aufwand, keine neuen Rechte. Ehrlich, solange es kein Release gibt. | Außenstehende können weiterhin nichts prüfen. |
| **B** (empfohlen) | Releases attestieren und unveränderlich machen | Prüfbar ist genau das, was Menschen herunterladen. Kein Schlüssel zu verwalten. Für öffentliche Repos kostenlos. | Ein CI-Job braucht neue Rechte. Jeder Eintrag bleibt dauerhaft öffentlich. |
| **C** | Jeden DeepJump-Lauf auf `main` attestieren (eine der beiden Varianten im Radar vom 18. Oktober, die andere war `release.yml`) | Lückenlose Reihe | GitHub rät bei reinen Testläufen ausdrücklich ab. Die Beispielwerte bekämen ein öffentliches Echtheitssiegel. Der nächtliche Lauf käme täglich dazu. |
| **D** | Persönlicher Schlüssel (z. B. Ed25519) | Kann eine menschliche Freigabe ausdrücken, wenn ein Freigabeprozess festgelegt ist. | Schlüssel müssen verwahrt, gewechselt und widerrufen werden. Löst eine andere Frage als B. |

## Warum B

1. **Der Nachweis sitzt an der richtigen Stelle.** GitHub empfiehlt Attestations für
   veröffentlichte Software und Manifeste, nicht für häufige Testläufe.
2. **Mensch und Maschine bleiben getrennt.** `release.yml` legt schon heute nur einen Entwurf
   an. Die CI bezeugt die Dateien, veröffentlichen musst du selbst. Danach sind Tag und
   Dateien gesperrt.
3. **E1 blockiert nicht.** Die Notiz vom Oktober wollte zuerst die JSON-Kanonisierung klären.
   Eine Attestation bindet den Hash der ausgelieferten Datei, neu serialisiert wird nichts.
   Für HMAC-Receipts oder Option D bleibt E1 offen.

## Folgen und Risiken von B

- **Nicht rückholbar:** Eine Attestation lässt sich bei GitHub löschen, der Eintrag im
  öffentlichen Sigstore-Log nicht. Darin stehen Repo-Name samt Kontoname, Commit, Workflow und
  Link zum Lauf. Ein Feld für E-Mail oder auslösende Person sieht das Zertifikat nicht vor.
- **Unveränderlich heißt unveränderlich:** Ein fehlerhaftes Release wird nicht korrigiert,
  sondern durch eine neue Version ersetzt. Der Tag-Name ist verbraucht.
- **Mehr Rechte:** Ein einzelner Job braucht `id-token: write` und `attestations: write`. Der
  Posture-Check verlangt dafür einen Eintrag in `docs/ci/WORKFLOW_MAP.md`.
- **Das Archiv enthält das ganze Repo,** also auch `INBOX/`, `NICHTRAUM/` und die Receipts.
  Alles davon ist schon öffentlich, wird so aber dauerhaft als Release gebündelt.
- **Nutzen nur bei Prüfung:** Ohne Anleitung im Release prüft es niemand.

## Was du entscheidest

- [x] **1. Sollen Außenstehende Releases prüfen können?** Empfehlung: ja, Option B.
- [ ] ☐ **2. Ist ein erstes Release (`v0.1.0-rc1`) absehbar?** Falls nein: Option A beibehalten
  und B erst mit dem Release umsetzen.
- [x] **3. Was gehört in das Release?** Empfehlung: das Quellarchiv und die Python-SBOM. Das
  AppImage erst, wenn du es wirklich anbieten willst.
- [x] **4. Sollen `INBOX/` und `NICHTRAUM/` im Archiv liegen?** Empfehlung: nein. Fremde und
  unentschiedene Inhalte gehören nicht in ein versiegeltes Paket.
- [ ] ☐ **5. Was sollen H, DMI und PHI in der CI messen?** Das ist inhaltlich und unabhängig
  von B. Bis dahin sollte der Status öffentlich nicht als Messung auftreten.

## Umsetzung bei einem Ja zu B

Vorbereitet in `release.yml`; der geltende Ablauf steht in `docs/governance/RELEASE_PROCESS.md`.

1. `release.yml`: neuer Job, der Archiv und SBOM baut und mit `actions/attest` v4.2.2 (auf den
   Commit gepinnt) attestiert. Die Dateien und das Attestation-Bundle hängen am
   Release-Entwurf.
2. `docs/ci/WORKFLOW_MAP.md`: Rechte-Ausnahme für genau diesen Job.
3. Du schaltest in den Repo-Einstellungen „Immutable releases“ ein (derzeit aus).
4. Prüfanleitung in die Release-Notizen:

   ```sh
   gh release verify v0.1.0-rc1 -R fleksible/entaENGELment-
   gh attestation verify DATEI -R fleksible/entaENGELment- \
     --signer-workflow fleksible/entaENGELment-/.github/workflows/release.yml
   ```

5. Erprobung mit `v0.1.0-rc1`. Schon dieser Test hinterlässt einen dauerhaften Log-Eintrag.

Rückbau: Job und Ausnahme entfernen. Bereits veröffentlichte Nachweise bleiben gültig.

## Geprüft und nicht geprüft

- **Geprüft:** Ein Entwurf des Jobs besteht den Posture-Check mit der Ausnahme und scheitert
  ohne sie. Quellen, Ablaufdaten der CI-Pakete, fehlende Tags und Releases sowie die
  Einstellung „Immutable releases“ sind am 2026-12-23 direkt abgerufen.
- **Nicht geprüft:** Ein echter Attestation-Lauf, weil er öffentlich und dauerhaft wäre. Auch
  offen ist, ob die Online-Prüfung ohne GitHub-Anmeldung klappt. GitHub dokumentiert eine
  Offline-Prüfung mit mitgeliefertem Bundle.

## Quellen

- GitHub Docs: [Artifact attestations](https://docs.github.com/en/actions/concepts/security/artifact-attestations),
  [Offline prüfen](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/verify-attestations-offline),
  [Attestations verwalten](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/manage-attestations),
  [Immutable releases](https://docs.github.com/en/code-security/concepts/supply-chain-security/immutable-releases)
- [`actions/attest`](https://github.com/actions/attest) (README und Tags),
  [`gh attestation verify`](https://cli.github.com/manual/gh_attestation_verify)
- Sigstore Fulcio: [Felder im Zertifikat](https://github.com/sigstore/fulcio/blob/main/docs/oid-info.md)
- Im Repo: `SECURITY.md`, `OUT/upstream_radar_2026-10-18.md` (Befund 5), `release.yml`,
  `deepjump-audit.reusable.yml`, `sbom.yml`, `ci-evidence-bundle.yml`
