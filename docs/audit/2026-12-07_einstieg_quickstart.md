# Report: Reproduzierbarer Einstieg

**Datum:** 2026-12-07
**Fokus:** Einstieg reproduzierbar machen

## Ziel
Der README-Quickstart soll im frischen Checkout ohne Zusatzschritt grün enden.
Die drei Einstiegsseiten sollen dieselbe Anleitung tragen.

## Befund
- Frischer Klon, `uv 0.12.18` auf dem `PATH`, kein globales `pytest`:
  `make install-dev` erfolgreich, `make verify` bricht ab mit
  `make: pytest: No such file or directory` (Makefile-Target `test`).
- Ursache: `make install-dev` füllt `.venv`, die Test- und Lint-Targets rufen
  `pytest`, `ruff`, `black` und `mypy` aber über den `PATH` auf. CI setzt
  `.venv/bin` vor den `PATH` (`deepjump-audit.reusable.yml`), lokal fehlte das.
- `CONTRIBUTING.md` nannte Jest-Schwellen (50/60), die `jest.config.js` nicht
  mehr verwendet.
- `docs/START_HERE.md` installierte mit `pip install -e ".[dev]"` an `uv.lock`
  vorbei.

## Aktionen
- [x] Makefile: `PYRUN` führt die Python-Werkzeuge über `.venv/bin/python -m` aus,
      wenn `.venv` existiert und keine andere Umgebung aktiviert ist. Sonst gilt
      unverändert der `PATH`.
- [x] README, CONTRIBUTING und START_HERE auf einen Quickstart gebracht; uv wird
      außerhalb der Projektumgebung installiert (z. B. `pipx`), weil
      `python -m pip install` auf Systemen mit PEP 668 scheitert.
- [x] Jest-Angabe in CONTRIBUTING auf `coverageThreshold` in `jest.config.js` verwiesen.
- [x] uv-Hinweis in CLAUDE.md angeglichen.

## Nachweis (lokal, ohne aktivierte Umgebung)
- `make install-dev`: Exit 0
- `make verify`: Exit 0, `1398 passed, 2 skipped, 200 subtests passed`
- `make lint`, `make verify-governance`: Exit 0
- Fallback: ohne `.venv` oder mit gesetztem `VIRTUAL_ENV` erzeugt `make -n test`
  wieder `pytest -v`.
- 58 interne Markdown-Links in README, CONTRIBUTING, START_HERE und CLAUDE.md:
  0 kaputt.

## Nicht getan
- `docs/ci/PYTHON_LOCK.md`, `docs/PHASE0_SKELETON.md`, `docs/bio_spiral_viewer.md`
  nicht angepasst (CI- bzw. Modul-Kontext, kein Einstieg).
- Kein Windows-Pfad (`.venv/Scripts`) im Makefile; der Quickstart gilt für Linux/macOS.

## Risiken
- Wer `.venv` absichtlich neben einer nicht aktivierten anderen Umgebung nutzt,
  bekommt jetzt `.venv`. Überschreibbar mit `make test PYRUN=`.

## Offene Punkte
- [ ] ☐ Fallback ohne uv (`requirements-dev.txt`) bei Bedarf separat dokumentieren.

## Artefakte
- `Makefile`
- `README.md`
- `CONTRIBUTING.md`
- `docs/START_HERE.md`
- `CLAUDE.md`
