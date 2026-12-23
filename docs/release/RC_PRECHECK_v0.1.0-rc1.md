# RC-Checkliste — v0.1.0-rc1

**Stand:** 2026-12-23, geprüft an `main` bei `ce38f2e`
**Nachweis:** [RC_PREFLIGHT_v0.1.0-rc1_2026-12-23](evidence/RC_PREFLIGHT_v0.1.0-rc1_2026-12-23.md)
**Ablauf und Prüfanleitung:** [RELEASE_PROCESS](../governance/RELEASE_PROCESS.md)

Technisch ist der Kandidat bereit. Offen sind Entscheidungen des Maintainers und der Tag selbst.
Diese Datei setzt keinen Tag und erteilt keine Freigabe.

**Umfang:** der gesamte Stand von `main` am Tag. Es ist die erste Veröffentlichung überhaupt.

## 1. Technisch erledigt

- [x] `CHANGELOG.md` hat einen Abschnitt `0.1.0-rc1` mit bekannten Grenzen.
- [x] `README.md` verweist auf Release-Ablauf und Checkliste.
- [x] Alle sieben Release-Gates bestehen in einem frischen Klon; CI auf `main` ist grün.
- [x] 4 fehlende optionale `out/*`-Pointer sind für den RC unkritisch: Die Dateien entstehen erst
  beim Lauf.
- [x] Quellarchiv und SBOM lassen sich bauen. Im Archiv wurden keine Geheimnisse gefunden.
- [x] `-rc` im Tag kennzeichnet das Release als Vorabversion.

## 2. Vor dem Tag: Entscheidungen des Maintainers

- [ ] ☐ **Lizenz:** Diese Version erscheint unter Apache-2.0. Wer sie erhält, behält diese Rechte,
  auch wenn das Projekt später wechselt. `LICENSE_REVIEW.md` hält einen Wechsel offen. Ist
  Apache-2.0 für diesen Stand in Ordnung?
- [ ] ☐ **Bekannte Grenzen:** Passt die Liste im Changelog, besonders zu den Beispielwerten für
  H, DMI und PHI?
- [ ] ☐ **„Immutable releases“** in den Repo-Einstellungen einschalten.
- [ ] ☐ **Empfohlen:** Secret Scanning und Push Protection einschalten.

## 3. Tag setzen

- [ ] ☐ CI auf dem gewählten Commit ist vollständig grün.
- [ ] ☐ Tag auf genau diesen Commit setzen:

```sh
git fetch origin main
git tag -a v0.1.0-rc1 <COMMIT> -m "EntaENGELment v0.1.0-rc1"
git push origin v0.1.0-rc1
```

Ab dem Job `Attest release files` gibt es einen dauerhaften öffentlichen Eintrag.

## 4. Entwurf prüfen und veröffentlichen

- [ ] ☐ Der Entwurf ist als Vorabversion markiert und enthält drei Dateien: Archiv, SBOM, Bundle.
- [ ] ☐ Archiv und SBOM bestehen `gh attestation verify` **vor** dem Veröffentlichen.
- [ ] ☐ Release-Notizen gelesen, dann von Hand veröffentlicht.
- [ ] ☐ `gh release verify v0.1.0-rc1` besteht.
- [ ] ☐ Ergebnis als neuer Nachweis unter `docs/release/evidence/` festgehalten.

## Wenn etwas schiefgeht

| Lage | Vorgehen |
|---|---|
| Fehler vor `Attest release files` | Tag löschen, beheben, denselben Tag neu setzen |
| Fehler danach, noch nicht veröffentlicht | Entwurf verwerfen, beheben, mit `v0.1.0-rc2` weiter |
| Fehler nach dem Veröffentlichen | Release stehen lassen, in den Notizen darauf hinweisen, `v0.1.0-rc2` |
