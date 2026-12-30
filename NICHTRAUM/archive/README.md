# NICHTRAUM/archive — Archived Artifacts

Per **G3 (Deletion-Verbot)**: nothing is deleted, only moved here with a reason.

## npm lockfiles (archived 2026-06-02)

- `root_package-lock.json` — was `/package-lock.json`
- `ui-app_package-lock.json` — was `/ui-app/package-lock.json`

**Reason:** The repository adopted **pnpm + Turborepo** as the JS/TS workspace
manager (see `SYNTHBIOSIS.md`). These historical npm lockfiles are no longer
active. The single active lockfile is the root **`pnpm-lock.yaml`**, which
Turborepo relies on for reproducible builds and dependency-graph inference.

They are retained here for provenance and reversibility only — do not restore
them while pnpm is the active package manager.

## uv.lock (archived 2026-07-06)

- `uv.lock.archived` — was `/uv.lock` (kept here as `uv.lock` until 2026-12-30)

**Reason:** The Python domain builds via **setuptools + pip** (`pyproject.toml`,
`requirements*.txt`); no CI/build step references `uv`. The committed `uv.lock`
(~390 KB) was a stale, unused second lockfile that could silently drift from the
active dependency set. Archived for provenance; restore only if the project
formally adopts `uv`.

**Update 2026-12-30:** GitHub read the file as an active manifest and raised four
Dependabot alerts for packages nobody installs from it (#86, #87, #210, #324 in the
alert list). The suffix `.archived` stops that. The project adopted `uv` in #373 with
its own `/uv.lock`; do not restore this old copy over it.

## Fractalsense build artifacts (archived 2026-07-06)

- `fractalsense/*.zip` (4 files) — were `Fractalsense/*.zip`
- `fractalsense/*.min.js` (5 files) — were `Fractalsense/*.min.js`

**Reason:** The `.zip` files are packaged build outputs and the `.min.js` files
are minified bundles with **zero inbound references** (`Fractalsense/index.html`
loads the non-minified `app.js`; Jest coverage explicitly excludes `*.min.js`).
Generated/minified artifacts do not belong in version control. The
human-readable sources (`*.js`) remain in `Fractalsense/`. Restore only if a
no-build deploy of the minified bundles is reintroduced.

## Branch-Archiv (archived 2026-10-07)

- `branches_2026-10-07/MANIFEST.md` — 16 veraltete Remote-Branches mit letztem Commit-SHA
- `branches_2026-10-07/repo_audit_2026-04-06.md` — war `OUT/repo_audit_2026-04-06.md` auf
  `claude/repo-audit-analysis-oiW6K` (nie in `main` gelandet)

**Reason:** Branch-Hygiene. Alle 16 Branches sind in `main` enthalten oder durch neuere
Implementierungen in `main` überholt. Vor dem Entfernen werden sie als Tags `archive/<branch>`
gesichert (siehe `OUT/branch_cleanup_2026-10-07.md`), damit sie jederzeit wiederherstellbar sind.

**Nachtrag 2026-12-30:** Dazu kam es nicht (fehlende Rechte). Ersetzt durch
`branches_2026-12-30/`, siehe unten.

## Python-Exporte (archived 2026-12-23)

- `requirements.txt.archived` — war `/requirements.txt`
- `requirements-test.txt.archived` — war `/requirements-test.txt`
- `requirements-dev.txt.archived` — war `/requirements-dev.txt`
- `fractalsense_requirements-dev.txt.archived` — war `/Fractalsense/requirements-dev.txt`

**Reason:** Aus `uv.lock` erzeugte Kopien, aus denen im Repo nichts installiert wurde.
Sie hielten Dependabots Python-PRs rot, bis sie jemand von Hand neu erzeugte (#416).
Einzige Quelle ist `uv.lock`. Die Endung `.archived` verhindert, dass GitHub sie als
aktive Manifeste liest. Bei Bedarf entsteht ein frischer Export mit
`uv export --locked --no-emit-project` (Gruppen über `--group`).

## Branch-Archiv (archived 2026-12-30)

- `branches_2026-12-30/MANIFEST.md` — 20 erledigte Remote-Branches mit letztem Commit-SHA,
  Grund und Weg zurück
- `branches_2026-12-30/claude_ui-lint-flat-config_47069a8.patch` — der einzige letzte Commit,
  den weder `main` noch ein PR festhält

**Reason:** Branch-Hygiene. Enthält die 16 Branches vom 2026-10-07 und vier neue. Tags sind
nicht nötig, weil GitHub den Kopf jedes PRs auch ohne Branch behält.
