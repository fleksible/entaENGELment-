#!/usr/bin/env python3
"""Erzeugt docs/CHRONIK.md: das Inhaltsverzeichnis des Repos nach Entstehungszeit.

Die Seite entsteht allein aus einem Commit und seiner Geschichte, sie nennt diesen
Commit, und derselbe Commit ergibt dieselbe Seite. Neuere Dokumente fehlen bis zum
nächsten Lauf; wie viele, sagt ``tools/auskunft.py stand``.

Usage:
    python3 tools/chronik_seite.py           # erzeugen (make chronik)
    python3 tools/chronik_seite.py --check   # vergleichen, nichts schreiben
"""

from __future__ import annotations

import argparse
import collections
import posixpath
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote

try:
    from tools import auskunft
except ModuleNotFoundError:  # Standalone-Aufruf ohne editable Install
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from tools import auskunft

from tools.auskunft import SEITE, AuskunftError, Commit, Repo

MONATE = "Januar Februar März April Mai Juni Juli August September Oktober November Dezember"
WARTUNG = "Wartung"


def md(text: str) -> str:
    """Fremden Titeltext so ausgeben, dass er keine Links oder Auszeichnung erzeugt."""
    return re.sub(r"([\\\[\]<>|*_])", r"\\\1", text)


def monatsname(jjjj_mm: str) -> str:
    jahr, monat = jjjj_mm.split("-")
    return f"{MONATE.split()[int(monat) - 1]} {jahr}"


def tag(jjjj_mm_tt: str) -> str:
    """ "13.01.", nicht "13.": Letzteres liest Markdown als nummerierte Liste."""
    return f"{jjjj_mm_tt[8:]}.{jjjj_mm_tt[5:7]}."


def klappe(name: str, zeilen: list[str]) -> list[str]:
    if not zeilen:
        return []
    kopf = f"<details><summary>{name} ({len(zeilen)})</summary>"
    return ["", kopf, "", *zeilen, "", "</details>"]


class Seite:
    def __init__(self, repo: Repo) -> None:
        if not repo.vollstaendig:
            raise AuskunftError(auskunft.geschichts_grenze(repo))
        if not repo.url:
            raise AuskunftError("pyproject.toml nennt keine Repository-Adresse für die Links.")
        self.repo = repo
        # Monat -> Fach -> Zeilen
        self.monate: dict[str, dict[str, list[str]]] = collections.defaultdict(
            lambda: collections.defaultdict(list)
        )
        self._dokumente()
        self._voids()
        self._pull_requests()

    def _dokumente(self) -> None:
        repo = self.repo
        akten = {
            p for p in repo.baum if p.startswith("docs/decisions/") and repo.text(p) is not None
        }
        for pfad in sorted({*repo.dokumente, *akten}, key=lambda p: (repo.geburt[p].datum, p)):
            commit = repo.geburt[pfad]
            fach = "Entscheidung" if pfad in akten else auskunft.raum(pfad)
            ziel = quote(posixpath.relpath(pfad, posixpath.dirname(SEITE)), safe="/.")
            zeile = f"- {tag(commit.datum)} · [{md(auskunft.titel(repo, pfad))}]({ziel})"
            if pr := repo.pr_von.get(commit.sha):
                zeile += f" · {self._pr_link(pr)}"
            self.monate[commit.datum[:7]][fach].append(zeile)

    def _voids(self) -> None:
        for void in auskunft.lade_voids(self.repo):
            for feld in ("created", "closed"):
                wann = str(void.get(feld) or "")
                if re.fullmatch(r"\d{4}-\d{2}-\d{2}", wann):
                    self.monate[wann[:7]][feld].append(
                        f"- {tag(wann)} · {void['id']} {md(str(void.get('title')))}"
                    )

    def _pull_requests(self) -> None:
        for commit, nummer in self.repo.uebernahmen:
            wort = auskunft.pr_titel(commit)
            fach = WARTUNG if auskunft.ist_wartung(wort) else "PR"
            verweis = (
                self._pr_link(nummer)
                if nummer
                else f"[{commit.sha[:7]}]({self.repo.url}/commit/{commit.sha})"
            )
            self.monate[commit.ankunft[:7]][fach].append(
                f"- {tag(commit.ankunft)} · {verweis} {md(wort)}"
            )

    def _pr_link(self, nummer: int) -> str:
        return f"[#{nummer}]({self.repo.url}/pull/{nummer})"

    def _kopf(self) -> list[str]:
        repo = self.repo
        stand: Commit = repo.nach_sha[repo.sha]
        nichtraum = sum(p.startswith("NICHTRAUM/") for p in repo.baum)
        return [
            "# Chronik",
            "",
            "Was wann ins Haus kam. Jeder Eintrag führt mit einem Klick zum Original.",
            "",
            f"Stand: `{repo.sha}` vom {stand.datum} · "
            f"[was seitdem auf `main` dazukam]({repo.url}/compare/{repo.sha}...main)",
            "",
            "- **Titel** sind die eigenen Überschriften der Dokumente, keine Zusammenfassungen.",
            "- **Datum** ist die erste Ablage in diesem Repo (es beginnt am "
            f"{min(c.datum for c in repo.commits)}). Der Gedanke kann viel älter sein.",
            "- **Ein Eintrag** sagt nichts darüber, ob etwas gilt, geprüft oder überholt ist. "
            "Das steht im Dokument selbst.",
            f"- **Nicht aufgeführt** sind Code, Daten und die {nichtraum} Dateien im "
            "geschützten [Nichtraum](../NICHTRAUM/).",
            "",
            "Diese Seite wird erzeugt (`make chronik`), nicht von Hand gepflegt. Wie man dem "
            "Repo Fragen stellt, steht unter [Auskunft](annex/AUSKUNFT_v0_1.md).",
        ]

    def _alle_monate(self) -> list[str]:
        """Lückenlos vom ersten bis zum letzten Monat, damit Pausen sichtbar bleiben."""
        jahr, monat = map(int, min(self.monate).split("-"))
        folge = []
        while (name := f"{jahr}-{monat:02}") <= max(self.monate):
            folge.append(name)
            jahr, monat = (jahr + 1, 1) if monat == 12 else (jahr, monat + 1)
        return folge

    def _uebersicht(self) -> list[str]:
        zeilen = ["", "## Monate", ""]
        for monat in self._alle_monate():
            if monat not in self.monate:
                zeilen.append(f"- {monatsname(monat)}: nichts Neues abgelegt")
                continue
            faecher = self.monate[monat]
            anzahl = [
                f"{len(faecher[fach])} {eins if len(faecher[fach]) == 1 else viele}"
                for fach, eins, viele in (
                    ("Inhalt", "Dokument", "Dokumente"),
                    ("Entscheidung", "Entscheidung", "Entscheidungen"),
                    ("Prüfspur", "Prüfbericht", "Prüfberichte"),
                )
                if faecher.get(fach)
            ]
            name = monatsname(monat)
            zeile = f"- [{name}](#{name.lower().replace(' ', '-')})"
            zeilen.append(zeile + (f": {', '.join(anzahl)}" if anzahl else ""))
        return zeilen

    def text(self) -> str:
        zeilen = self._kopf() + self._uebersicht()
        voidmap = "([VOIDMAP](../VOIDMAP.yml))"
        for monat, faecher in sorted(self.monate.items()):
            zeilen += ["", f"## {monatsname(monat)}"]
            for fach, ueberschrift in (
                ("Inhalt", "**Neue Dokumente**"),
                ("Entscheidung", "**Entscheidungen**"),
                ("created", f"**Offene Fragen aufgenommen** {voidmap}"),
                ("closed", f"**Offene Fragen geschlossen** {voidmap}"),
            ):
                if faecher.get(fach):
                    zeilen += ["", ueberschrift, "", *faecher[fach]]
            zeilen += klappe("Prüfberichte", faecher.get("Prüfspur", []))
            zeilen += klappe("Eingang, ungeprüft", faecher.get("Eingang", []))
            zeilen += klappe("Übernommene Änderungen", faecher.get("PR", []))
            if wartung := faecher.get(WARTUNG):
                zeilen += ["", f"Dazu Paket-Wartung: {len(wartung)}."]
        return "\n".join(zeilen) + "\n"


def gemeinsamer_stand(wurzel: Path) -> str:
    """Letzter gemeinsamer Commit mit GitHubs main, damit die Seite nie auf einen Commit
    verweist, den ein Squash später verschwinden lässt."""
    lauf = subprocess.run(
        ["git", "-C", str(wurzel), "merge-base", "HEAD", "refs/remotes/origin/main"],
        capture_output=True,
        text=True,
        check=False,
    )
    return lauf.stdout.strip() if lauf.returncode == 0 else "HEAD"


def pruefe(repo: Repo) -> str:
    """Vergleicht die eingecheckte Seite mit einer Neuerzeugung an dem Commit, den sie nennt."""
    text = repo.text(SEITE) or ""
    treffer = re.search(r"^Stand: `([0-9a-f]{40})`", text, re.M)
    if not treffer:
        raise AuskunftError(f"{SEITE} fehlt in diesem Stand oder nennt keinen Commit.")
    if Seite(Repo(repo.wurzel, treffer[1])).text() != text:
        raise AuskunftError(
            f"{SEITE} stimmt nicht mit der Erzeugung aus {treffer[1][:10]} überein: von Hand "
            "geändert oder mit anderer Werkzeugfassung erzeugt. Neu erzeugen: make chronik."
        )
    neu = len((auskunft.seiten_rueckstand(repo) or ([], []))[0])
    return f"{SEITE} entspricht {treffer[1][:10]}; seitdem neu und dort noch nicht geführt: {neu}."


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--repo", type=Path, default=auskunft.REPO_ROOT)
    parser.add_argument("--ref", help="Standard: letzter gemeinsamer Commit mit origin/main")
    parser.add_argument("--check", action="store_true", help="nur vergleichen, nichts schreiben")
    args = parser.parse_args(argv)
    try:
        if args.check:
            print(pruefe(Repo(args.repo, args.ref or "HEAD")))
        else:
            repo = Repo(args.repo, args.ref or gemeinsamer_stand(args.repo))
            (repo.wurzel / SEITE).write_text(Seite(repo).text(), encoding="utf-8")
            print(f"{SEITE} erzeugt aus {repo.sha[:10]}.")
    except AuskunftError as fehler:
        print(f"chronik: {fehler}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
