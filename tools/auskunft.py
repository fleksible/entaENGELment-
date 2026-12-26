#!/usr/bin/env python3
"""Auskunft: das Repo nach seiner eigenen Geschichte fragen (rein lesend).

Beantwortet, wo etwas herkommt und wie es dahin gekommen ist, und zwar im
Wortlaut der Quelle: jede Antwort nennt Datei, Zeile, Datum und Commit.
Das Werkzeug fasst nichts zusammen und bewertet nichts.

Grenzen:
  - Liest nur Git-Objekte eines Commits und seiner Vorgeschichte. Nicht
    eingecheckte Dateien (auch das private ``out/``) sind nicht erreichbar.
  - ``NICHTRAUM/quarantine/`` wird nicht ausgegeben (G5).
  - Kein Netzzugriff; ob GitHub inzwischen weiter ist, steht als Grenze dabei.
  - Kein Schreibweg. Die Seite docs/CHRONIK.md erzeugt tools/chronik_seite.py.

Vertrag: docs/annex/AUSKUNFT_v0_1.md

Usage:
    python3 tools/auskunft.py stand
    python3 tools/auskunft.py spur "Grüneisen"
    python3 tools/auskunft.py herkunft docs/kenograms/LYRA.md
    python3 tools/auskunft.py herkunft docs/triad_topology.md --stelle "Resonanz"
    python3 tools/auskunft.py seit 2026-12-01
    python3 tools/auskunft.py offen
    python3 tools/auskunft.py suche "Schwelle"
    python3 tools/auskunft.py lesen WELCOME.md --ab 1 --bis 40
"""

from __future__ import annotations

import argparse
import collections
import contextlib
import difflib
import functools
import itertools
import json
import posixpath
import re
import subprocess
import sys
import tomllib
import unicodedata
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path, PurePosixPath
from typing import Any
from urllib.parse import quote, unquote

try:
    from tools import corpus_search
except ModuleNotFoundError:  # Standalone-Aufruf ohne editable Install
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from tools import corpus_search

REPO_ROOT = Path(__file__).resolve().parents[1]
SEITE = "docs/CHRONIK.md"
SUCHKARTE = "docs/annex/corpus_search_aliases_v0_1.json"
EINGAENGE = ("README.md", "WELCOME.md")
GESPERRT = "NICHTRAUM/quarantine/"
ZITAT_ZEICHEN = 280
STELLE_ZEICHEN = 900
LESE_ZEILEN = 400

# Anzeigenamen für die vorhandenen Rollen aus corpus_search.role_for; keine neue Einteilung.
RAEUME = {
    "document": "Inhalt",
    "generated_review": "Prüfspur",
    "imported_snapshot": "Eingang",
    "code": "Code",
    "configuration": "Daten",
}

_LINK = re.compile(r"(?<!!)\[(?:\\.|[^\]\\])*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
_CODEBLOCK = re.compile(r"^(```|~~~).*?^\1[ \t]*$", re.S | re.M)
_PFAD_IN_CODE = re.compile(r"`([^`\n]+)`")
_WORT = re.compile(r"\w+")
_KAESTCHEN = re.compile(r"^\s*[-*] \[ \]\s*(?:☐\s*)?(\S.*)$")
_FOLGEZEILE = re.compile(r"^\s+(?![-*+] |\d+\. )\S")
_MERGE_PR = re.compile(r"Merge (?:pull request|PR|dependency update) #(\d+)", re.I)
_SQUASH_PR = re.compile(r"\(#(\d+)\)\s*$")
_ABSATZ_BEGINN = re.compile(r"(?:[-*+•]|#{1,6})\s|\||---")
_PUNKTNUMMER = re.compile(r"(\d{1,9})[.)]\s")
_NUMMER = re.compile(r"(?<![\w&])#(\d+)\b")
_VOID = re.compile(r"\bVOID-(?:[A-Z]+-)?\d+\b")
_WARTUNG = re.compile(
    r"\bdeps\b|dependabot|\bbump\b|dependency update|python-lock\b.*\bupdates\b", re.I
)


class AuskunftError(ValueError):
    """Eine Frage, die sich so nicht beantworten lässt; die Meldung ist für Menschen."""


@dataclass(frozen=True)
class Aenderung:
    art: str  # A, M, D, R, C, T
    pfad: str
    alt: str | None
    blob: str


@dataclass(frozen=True)
class Commit:
    sha: str
    eltern: tuple[str, ...]
    datum: str  # Autorendatum, JJJJ-MM-TT: wann es geschrieben wurde
    ankunft: str  # Commit-Datum: wann es hier ankam (weicht bei Squash und Rebase ab)
    wer: str
    betreff: str
    text: str
    aenderungen: tuple[Aenderung, ...]


def raum(pfad: str) -> str:
    if pfad.startswith("NICHTRAUM/"):
        return "Nichtraum"
    if pfad.startswith(("audit/", "reports/")) and pfad.endswith(".md"):
        return RAEUME["generated_review"]  # ältere Berichtsordner, siehe ADR-0001
    return RAEUME[corpus_search.role_for(pfad)]


def lesbar(pfad: str) -> bool:
    p = PurePosixPath(pfad)
    return (
        not pfad.startswith(GESPERRT)
        and p.name not in corpus_search.LOCK_NAMES
        and (p.suffix.lower() in corpus_search.TEXT_SUFFIXES or not p.suffix)
    )


Lauf = tuple[tuple[Commit, Aenderung], ...]


def _folge(
    laeufe: dict[str, Lauf],
    frueher: dict[str, Lauf],
    andere: list[dict[str, Lauf]],
    commit: Commit,
    a: Aenderung,
) -> None:
    """Trägt eine Änderung gegenüber dem ersten Vorgänger in die Lebensläufe ein."""
    bisher = laeufe.get(a.pfad, ())
    weg = a.pfad if a.art == "D" else a.alt if a.art == "R" else None
    if weg in laeufe:
        frueher[weg] = laeufe.pop(weg)
    if a.art == "D":
        return
    mitgebracht = [z[a.pfad] for z in andere if a.pfad in z]
    unveraendert = [lauf for lauf in mitgebracht if lauf[-1][1].blob == a.blob]
    if unveraendert:  # Der andere Zweig brachte die Datei schon so mit; kein eigener Schritt.
        laeufe[a.pfad] = min(unveraendert, key=lambda lauf: lauf[0][0].datum)
        return
    if a.art == "R" and a.alt:
        bisher = bisher or frueher.get(a.alt, ())
    elif not bisher and not mitgebracht:
        alt = frueher.get(a.pfad, ())
        bisher = alt if alt and alt[-1][1].blob == a.blob else ()
    laeufe[a.pfad] = (*_vereint([lauf for lauf in (bisher, *mitgebracht) if lauf]), (commit, a))


def _vereint(laeufe: list[Lauf]) -> Lauf:
    """Schritte mehrerer Zweige am selben Dokument, jeder einmal, nach Datum geordnet."""
    if len(laeufe) < 2:
        return laeufe[0] if laeufe else ()
    erster = laeufe[0]
    schritte = {c.sha: (c, a) for c, a in erster}
    for lauf in laeufe[1:]:
        if lauf[0][0] is erster[0][0]:  # gleiche Wurzel, sonst ist es ein anderes Dokument
            schritte |= {c.sha: (c, a) for c, a in lauf if c.sha not in schritte}
    wurzel, *rest = schritte.values()
    return (wurzel, *sorted(rest, key=lambda s: s[0].datum))


def _stellen(maske: int) -> Iterator[int]:
    """Gesetzte Stellen einer Bitmaske, kleinste zuerst."""
    while maske:
        yield (maske & -maske).bit_length() - 1
        maske &= maske - 1


class Repo:
    """Ein Commit samt Vorgeschichte. Alles Teure wird höchstens einmal gelesen."""

    def __init__(self, wurzel: Path | str = REPO_ROOT, ref: str = "HEAD") -> None:
        self.wurzel = Path(wurzel).resolve()
        try:
            self.sha = self._git("rev-parse", "--quiet", "--end-of-options", ref + "^{commit}")
            self.sha = self.sha.split()[-1]
        except (subprocess.CalledProcessError, FileNotFoundError, IndexError) as fehler:
            raise AuskunftError(
                f"Kein lesbarer Git-Stand '{ref}' in {self.wurzel}. Die Auskunft braucht "
                "einen Klon mit Git; ein entpacktes Archiv enthält keine Geschichte."
            ) from fehler
        # Wächst bei gleichem Commit, wenn Geschichte nachgeladen wird; daher sofort lesen.
        self.umfang = (self.sha, self._git("rev-list", "--count", self.sha))

    def _git(self, *args: str, eingabe: bytes | None = None) -> str:
        return self._git_bytes(*args, eingabe=eingabe).decode("utf-8", errors="replace").strip()

    def _git_bytes(self, *args: str, eingabe: bytes | None = None) -> bytes:
        return subprocess.run(
            ["git", "-C", str(self.wurzel), "-c", "log.showSignature=false", *args],
            input=eingabe,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            check=True,
        ).stdout

    # --- Inhalt des Commits -------------------------------------------------

    @functools.cached_property
    def baum(self) -> dict[str, str]:
        """Pfad -> Blob aller regulären Dateien; Symlinks und Submodule bleiben draußen."""
        dateien = {}
        for eintrag in self._git_bytes("ls-tree", "-r", "-z", self.sha).split(b"\0"):
            if eintrag:
                kopf, name = eintrag.split(b"\t", 1)
                modus, art, blob = kopf.decode().split()
                if art == "blob" and modus in {"100644", "100755"}:
                    dateien[name.decode("utf-8", errors="replace")] = blob
        return dateien

    @functools.cached_property
    def inhalte(self) -> dict[str, str]:
        """Blob -> Originaltext, für alle lesbaren Textdateien der ganzen Geschichte."""
        gesucht = {blob for pfad, blob in self.baum.items() if lesbar(pfad)}
        gesucht |= {
            a.blob for c in self.commits for a in c.aenderungen if a.art != "D" and lesbar(a.pfad)
        }
        liste = "".join(f"{blob}\n" for blob in sorted(gesucht)).encode()
        klein = [
            zeile.split()[0]
            for zeile in self._git("cat-file", "--batch-check", eingabe=liste).splitlines()
            if zeile.split()[1] == "blob" and int(zeile.split()[2]) <= corpus_search.MAX_BYTES
        ]
        daten = self._git_bytes(
            "cat-file", "--batch", eingabe="".join(f"{b}\n" for b in klein).encode()
        )
        texte, stelle = {}, 0
        for blob in klein:
            ende = daten.index(b"\n", stelle)
            laenge = int(daten[stelle:ende].split()[2])
            roh = daten[ende + 1 : ende + 1 + laenge]
            stelle = ende + 2 + laenge
            if b"\0" not in roh:
                with contextlib.suppress(UnicodeDecodeError):
                    texte[blob] = roh.decode("utf-8")
        return texte

    @functools.cached_property
    def suchform(self) -> dict[str, str]:
        return {blob: corpus_search.norm(text) for blob, text in self.inhalte.items()}

    def text(self, pfad: str) -> str | None:
        return self.inhalte.get(self.baum.get(pfad, "")) if lesbar(pfad) else None

    def _blob(self, sha: str, pfad: str) -> str:
        with contextlib.suppress(subprocess.CalledProcessError):
            return self._git("rev-parse", "--quiet", "--verify", f"{sha}:{pfad}")
        return ""

    def text_damals(self, sha: str, pfad: str) -> str | None:
        return self.inhalte.get(self._blob(sha, pfad))

    @functools.cached_property
    def url(self) -> str | None:
        """Kanonische Adresse aus pyproject.toml, damit die Seite in jedem Klon gleich ausfällt."""
        with contextlib.suppress(tomllib.TOMLDecodeError):
            projekt = tomllib.loads(self.text("pyproject.toml") or "").get("project", {})
            adresse = projekt.get("urls", {}).get("Repository")
            if isinstance(adresse, str) and adresse.startswith("https://"):
                return adresse.removesuffix(".git").rstrip("/")
        return None

    def link(self, pfad: str, zeile: int | None = None, sha: str | None = None) -> str | None:
        if not self.url:
            return None
        anker = f"#L{zeile}" if zeile else ""
        # ?plain=1 zeigt bei Markdown die Quellzeilen, auf die der Anker verweist.
        roh = "?plain=1" if zeile and pfad.endswith(".md") else ""
        return f"{self.url}/blob/{sha or self.sha}/{quote(pfad, safe='/')}{roh}{anker}"

    # --- Geschichte ---------------------------------------------------------

    @functools.cached_property
    def commits(self) -> list[Commit]:
        """Alle Commits nach Zeit, Vorgänger vor Nachfolger. Umbenennungen erkennt Git (-M).

        Ein Merge zeigt nur, was er selbst entschieden hat, nicht das bloß Mitgebrachte.
        """
        return self._lies_log("--diff-merges=combined")

    def _lies_log(self, *auswahl: str) -> list[Commit]:
        roh = self._git_bytes(
            "log",
            "--date-order",
            "--reverse",
            "--raw",
            "--no-abbrev",
            "-M",
            "-z",
            *auswahl,
            "--no-ext-diff",
            "--root",
            "--format=%x1e%H%x1f%P%x1f%as%x1f%cs%x1f%an%x1f%s%x1f%b%x1d",
            self.sha,
        ).decode("utf-8", errors="replace")
        ergebnis = []
        for block in roh.split("\x1e")[1:]:
            kopf, _, rest = block.partition("\x1d")
            sha, eltern, datum, ankunft, wer, betreff, text = kopf.split("\x1f", 6)
            felder = [f for f in rest.lstrip("\n").split("\0") if f.strip("\n")]
            aenderungen, i = [], 0
            while i < len(felder):
                angaben = felder[i].lstrip("\n").split()
                art, blob = angaben[-1][0], angaben[-2]
                alt = None
                if art in "RC" and not felder[i].lstrip("\n").startswith("::"):
                    alt, i = felder[i + 1], i + 1
                pfad = felder[i + 1]
                if set(blob) == {"0"}:
                    art = "D"
                elif felder[i].lstrip("\n").startswith("::"):
                    art = "M"  # Auflösung im Merge selbst
                aenderungen.append(Aenderung(art, pfad, alt, blob))
                i += 2
            ergebnis.append(
                Commit(
                    sha,
                    tuple(eltern.split()),
                    datum,
                    ankunft,
                    wer,
                    betreff,
                    text.strip(),
                    tuple(aenderungen),
                )
            )
        return ergebnis

    @functools.cached_property
    def nach_sha(self) -> dict[str, Commit]:
        return {c.sha: c for c in self.commits}

    @functools.cached_property
    def vollstaendig(self) -> bool:
        return self._git("rev-parse", "--is-shallow-repository") == "false"

    @functools.cached_property
    def hauptlinie(self) -> list[str]:
        """Stände der Hauptlinie, jüngster zuerst: immer der erste Vorgänger.

        Wurde ein neuer Anfang später mit älterer Geschichte zusammengeführt, endet dieser Weg
        zu früh (hier am 2026-01-17). Dann geht es an jenem Merge in der älteren weiter.
        """
        linie, sha = [], self.sha
        while sha in self.nach_sha:
            linie.append(sha)
            eltern = self.nach_sha[sha].eltern
            sha = eltern[0] if eltern else self._aelterer_anfang(linie)
        return linie

    def _aelterer_anfang(self, linie: list[str]) -> str:
        """Eingeholte Geschichte, die früher begann als die bisherige Linie und nichts teilt."""
        if not self.vollstaendig:  # Im flachen Klon sieht jeder Zweig wie ein Anfang aus.
            return ""
        begangen = sum(1 << self.stelle(sha) for sha in linie)
        for sha in reversed(linie):
            for eltern in self.nach_sha[sha].eltern[1:]:
                erster = self.commits[next(_stellen(self._vorfahren[eltern]))]
                eigenes = not self._vorfahren[eltern] & begangen
                if eigenes and erster.datum < self.nach_sha[linie[-1]].datum:
                    return eltern
        return ""

    @functools.cached_property
    def _vorfahren(self) -> dict[str, int]:
        """Commit -> er selbst und alles davor, als Bitmaske über die Commit-Reihenfolge."""
        vorfahren: dict[str, int] = {}
        for stelle, commit in enumerate(self.commits):
            maske = 1 << stelle
            for eltern in commit.eltern:
                maske |= vorfahren.get(eltern, 0)
            vorfahren[commit.sha] = maske
        return vorfahren

    def stelle(self, sha: str) -> int:
        """Platz in der Commit-Reihenfolge; jeder Commit steht hinter allen seinen Vorfahren."""
        return self._vorfahren[sha].bit_length() - 1

    def kannte(self, damals: str, sha: str) -> bool:
        """War `sha` im Stand `damals` schon enthalten? Zählt Abstammung, nicht Datum."""
        return bool(self._vorfahren[damals] >> self.stelle(sha) & 1)

    @property
    def uebernahmen(self) -> list[tuple[Commit, int | None]]:
        """Womit etwas auf die Hauptlinie kam, älteste zuerst, mit PR-Nummer soweit belegt."""
        return self._ankunft[0]

    @property
    def pr_von(self) -> dict[str, int]:
        """Commit -> PR, mit dem er auf die Hauptlinie kam. Ohne belegte Nummer fehlt er."""
        return self._ankunft[1]

    def angekommen(self, commit: Commit) -> str:
        """Tag, an dem der Commit die Hauptlinie erreichte; auf Zweigen kann er älter sein."""
        return self._ankunft[2][commit.sha].ankunft

    @functools.cached_property
    def _ankunft(
        self,
    ) -> tuple[list[tuple[Commit, int | None]], dict[str, int], dict[str, Commit]]:
        """Geht die Hauptlinie ab und ordnet zu, was mit jedem Schritt zum ersten Mal ankam.

        Merges tragen die Nummer im Betreff. Bei Squash steht sie als "(#N)" am Ende; das
        zählt nur auf der Hauptlinie, denn auf Zweigen meint "(#N)" oft ein Issue. Fehlt sie,
        bleibt die Nummer leer statt geraten. PRs, die nur die Hauptlinie in einen Zweig
        zurückholen, bringen nichts Neues und zählen nicht.
        """
        gefunden: list[tuple[int, int | None]] = []
        zuordnung: dict[str, int] = {}
        schritt: dict[str, Commit] = {}
        bekannt = 0
        for auf_linie in reversed(self.hauptlinie):
            dazu = self._vorfahren[auf_linie] & ~bekannt
            bekannt |= dazu
            for stelle in _stellen(dazu):  # innere Merges vor dem Schritt der Hauptlinie
                commit = self.commits[stelle]
                schritt[commit.sha] = self.nach_sha[auf_linie]
                treffer = None
                if len(commit.eltern) > 1 or commit.sha == auf_linie:
                    treffer = _MERGE_PR.match(commit.betreff)
                if not treffer and commit.sha == auf_linie:
                    treffer = _SQUASH_PR.search(commit.betreff)
                if not treffer:
                    if commit.sha == auf_linie and len(commit.eltern) < 2:
                        gefunden.append((stelle, None))
                    continue
                bringt = 1 << stelle
                if len(commit.eltern) > 1:
                    bringt = self._vorfahren[commit.sha] & dazu
                    bringt &= ~self._vorfahren.get(commit.eltern[0], 0)
                    leer = bringt == 1 << stelle and not commit.aenderungen
                    if leer and commit.sha != auf_linie:
                        continue
                gefunden.append((stelle, int(treffer[1])))
                for neu in _stellen(bringt):
                    zuordnung.setdefault(self.commits[neu].sha, int(treffer[1]))
        folge = [(self.commits[stelle], nr) for stelle, nr in gefunden]
        folge.sort(key=lambda e: schritt[e[0].sha].ankunft)
        return folge, zuordnung, schritt

    @functools.cached_property
    def lebenslauf(self) -> dict[str, Lauf]:
        """Pfad -> alle Schritte des Dokuments, das heute dort liegt, ältester zuerst.

        Ein Umzug nimmt die Schritte mit. Wird der frei gewordene Pfad neu belegt, beginnt
        dort ein eigener Lebenslauf; kommt genau der alte Inhalt zurück, geht der alte weiter.
        Jeder Zweig wird für sich verfolgt; beim Zusammenführen zählt, was behalten wurde.
        """
        merges = {c.sha: c.aenderungen for c in self._lies_log("--merges", "--diff-merges=1")}
        wartend = collections.Counter(e for c in self.commits for e in c.eltern)
        # Commit -> (Läufe der vorhandenen, Läufe der entfernten Dateien)
        staende: dict[str, tuple[dict[str, Lauf], dict[str, Lauf]]] = {}
        for commit in self.commits:
            eltern = [staende[e] for e in commit.eltern if e in staende]
            laeufe, frueher = (dict(d) for d in eltern[0]) if eltern else ({}, {})
            andere = [e[0] for e in eltern[1:]]
            for a in merges.get(commit.sha, commit.aenderungen):
                _folge(laeufe, frueher, andere, commit, a)
            for zweig, entfernt in eltern[1:]:
                for pfad, lauf in zweig.items():
                    hier = laeufe.get(pfad)
                    if hier and hier is not lauf and hier[-1][1].blob == lauf[-1][1].blob:
                        laeufe[pfad] = min(hier, lauf, key=lambda x: x[0][0].datum)
                frueher = entfernt | frueher
            staende[commit.sha] = laeufe, frueher
            for sha in commit.eltern:
                wartend[sha] -= 1
                if not wartend[sha]:
                    staende.pop(sha, None)  # kein weiterer Nachfolger braucht ihn
        return staende[self.sha][0]

    @functools.cached_property
    def _beruehrt(self) -> dict[str, list[tuple[Commit, Aenderung]]]:
        """Pfad -> alle Änderungen dort, auf jedem Zweig."""
        ergebnis = collections.defaultdict(list)
        for commit in self.commits:
            for a in commit.aenderungen:
                for pfad in {a.pfad, a.alt or a.pfad}:
                    ergebnis[pfad].append((commit, a))
        return ergebnis

    def nebenwege(self, pfad: str) -> list[tuple[Commit, Aenderung]]:
        """Schritte am selben Dokument, die der Lebenslauf auslässt, weil ein anderer Zweig zählte.

        Kamen zwei Zweige zum selben Text, folgt der Lebenslauf nur einem.
        """
        lauf = sorted(self.lebenslauf.get(pfad, ()), key=lambda s: self.stelle(s[0].sha))
        gezeigt = {c.sha for c, _ in lauf} | {c.sha for c, _ in _pausen(self, pfad).values()}
        fehlend = {}
        for ort in {a.pfad for _, a in lauf}:
            for commit, a in self._beruehrt[ort]:
                if commit.sha in gezeigt or self.kannte(self.geburt[pfad].sha, commit.sha):
                    continue
                damals = [b.pfad for c, b in lauf if self.kannte(commit.sha, c.sha)]
                if ort == (damals[-1] if damals else lauf[0][1].pfad):
                    fehlend[commit.sha] = (commit, a)
        return sorted(fehlend.values(), key=lambda s: self.stelle(s[0].sha))

    @functools.cached_property
    def geburt(self) -> dict[str, Commit]:
        """Pfad -> Commit, der das heutige Dokument (auch unter altem Namen) zuerst brachte."""
        return {pfad: schritte[0][0] for pfad, schritte in self.lebenslauf.items()}

    @functools.cached_property
    def _umzuege(self) -> dict[str, list[tuple[Commit, str, Commit]]]:
        """Früherer Pfad -> (Auszug, heutiger Pfad, Ankunft am heutigen Pfad)."""
        umzuege: dict[str, list[tuple[Commit, str, Commit]]] = {}
        for pfad, schritte in self.lebenslauf.items():
            gezogen = [(commit, a.alt) for commit, a in schritte if a.art == "R" and a.alt]
            for commit, alt in gezogen:
                umzuege.setdefault(alt, []).append((commit, pfad, gezogen[-1][0]))
        return umzuege

    def wohin(self, damals: str, pfad: str) -> tuple[str, Commit] | None:
        """Wo das Dokument heute liegt, das im Stand `damals` unter `pfad` lag, und seit wann."""
        for auszug, neu, ankunft in self._umzuege.get(pfad, []):
            if self.kannte(damals, auszug.sha) or neu not in self.baum:
                continue  # Was damals hier lag, kam erst nach diesem Umzug; oder es ist fort.
            # Der Pfad kann inzwischen neu belegt worden sein; es zählt der Inhalt von damals.
            if self._blob(damals, pfad) in {a.blob for _, a in self.lebenslauf[neu]}:
                return neu, ankunft
        return None

    # --- Verweise -----------------------------------------------------------

    @property
    def klicks(self) -> dict[str, set[str]]:
        """Markdown-Datei -> Dateien, die man von dort anklicken kann."""
        return self._verweise[0]

    @property
    def ins_leere(self) -> dict[str, list[str]]:
        """Markdown-Datei -> relative Links, deren Ziel es im Commit nicht gibt."""
        return self._verweise[1]

    @functools.cached_property
    def _verweise(self) -> tuple[dict[str, set[str]], dict[str, list[str]]]:
        ordner = {str(eltern) for pfad in self.baum for eltern in PurePosixPath(pfad).parents}
        ziele: dict[str, set[str]] = {}
        leer: dict[str, list[str]] = {}
        for pfad in self.baum:
            if not pfad.endswith(".md") or not (text := self.text(pfad)):
                continue
            ohne_code = _PFAD_IN_CODE.sub("", _CODEBLOCK.sub("", text))
            menge = ziele.setdefault(pfad, set())
            for treffer in _LINK.finditer(ohne_code):
                ziel = unquote(re.split(r"[?#]", treffer[1])[0])
                if not ziel or re.match(r"[a-z][a-z+.-]*:|//", treffer[1], re.I):
                    continue
                voll = posixpath.normpath(
                    ziel.lstrip("/")
                    if ziel.startswith("/")
                    else posixpath.join(posixpath.dirname(pfad), ziel)
                )
                if voll in self.baum:
                    menge.add(voll)
                elif voll in ordner or voll == ".":
                    if (start := posixpath.normpath(f"{voll}/README.md")) in self.baum:
                        menge.add(start)  # GitHub zeigt sie beim Ordner an
                else:
                    leer.setdefault(pfad, []).append(treffer[1])
        return ziele, leer

    def erreichbar(self, start: Iterable[str] = EINGAENGE) -> set[str]:
        gesehen = {pfad for pfad in start if pfad in self.baum}
        offen = list(gesehen)
        while offen:
            neu = self.klicks.get(offen.pop(), set()) - gesehen
            gesehen |= neu
            offen.extend(neu)
        return gesehen

    @functools.cached_property
    def dokumente(self) -> list[str]:
        """Markdown-Dokumente außerhalb des geschützten Nichtraums, ohne die Seite selbst."""
        return sorted(
            p
            for p in self.baum
            if p.endswith(".md") and not p.startswith("NICHTRAUM/") and p != SEITE
        )


def pr_titel(commit: Commit) -> str:
    """Eigentlicher Titel; bei GitHubs Standardtext steht er in der ersten Textzeile."""
    if re.match(r"Merge pull request #\d+ from ", commit.betreff):
        return next((z.strip() for z in commit.text.splitlines() if z.strip()), commit.betreff)
    kurz = re.sub(r"^Merge (?:pull request|PR) #\d+:?\s*|\s*\(#\d+\)\s*$", "", commit.betreff)
    return kurz or commit.betreff


def ist_wartung(pr_text: str) -> bool:
    """Paket-Aktualisierungen; sie erzählen nichts über den Weg und werden nur gezählt."""
    return bool(_WARTUNG.search(pr_text))


def titel(repo: Repo, pfad: str) -> str:
    """Erste Überschrift der Datei im Wortlaut, sonst der Dateiname."""
    ohne_code = _CODEBLOCK.sub("", repo.text(pfad) or "")
    treffer = re.search(r"^#\s+(.+?)\s*#*$", ohne_code, re.M)
    if not treffer:
        treffer = re.search(r"^title:\s*[\"']?(.+?)[\"']?\s*$", ohne_code, re.M)
    roh = treffer[1] if treffer else PurePosixPath(pfad).name
    return " ".join(re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", roh).replace("`", "").split())


def schreibweisen(repo: Repo, begriff: str) -> list[str]:
    """Der Begriff, seine Umschrift (ü/ue, ß/ss) und Schreibweisen aus der Suchkarte.

    Ohne sie wäre "zuerst abgelegt" falsch, sobald ein Wort anfangs anders geschrieben war.
    Verwandte Begriffe gehören nicht dazu; sie wären eine Deutung.
    """
    formen = [unicodedata.normalize("NFC", begriff)]
    paare = "ä ae ö oe ü ue ß ss Ä Ae Ö Oe Ü Ue Ä AE Ö OE Ü UE".split()
    for umlaut, umschrift in zip(paare[::2], paare[1::2], strict=True):
        formen += [f.replace(umlaut, umschrift) for f in formen]
        formen += [f.replace(umschrift, umlaut) for f in formen]
        formen = list(dict.fromkeys(formen))
    karte = json.loads(repo.text(SUCHKARTE) or "{}")
    for gruppe in karte.get("groups", []):
        namen = [gruppe["key"], *gruppe["spellings"]]
        if corpus_search.norm(begriff) in map(corpus_search.norm, namen):
            formen += namen
    eindeutig: dict[str, str] = {}
    for form in formen:
        eindeutig.setdefault(corpus_search.norm(form), form)
    return list(eindeutig.values())


class Muster:
    """Findet eine der Formen im Text; auf Wunsch nur als ganzes Wort ("Liebe", nicht "blieben")."""

    def __init__(self, formen: list[str], ganzes_wort: bool = False) -> None:
        self.formen = sorted({corpus_search.norm(f) for f in formen}, key=len, reverse=True)
        oder = "|".join(map(re.escape, self.formen))
        self._regel = re.compile(rf"(?<!\w)(?:{oder})(?!\w)" if ganzes_wort else oder)

    def in_suchform(self, gefaltet: str) -> re.Match[str] | None:
        # Der Teilstring-Vergleich ist um Größenordnungen schneller als die Regel.
        if not any(f in gefaltet for f in self.formen):
            return None
        return self._regel.search(gefaltet)

    def fundstelle(self, text: str) -> tuple[int | None, str]:
        """Erste Trefferzeile im Original; lange Zeilen werden um den Treffer gekürzt."""
        for nummer, zeile in enumerate(text.splitlines(), 1):
            if not (treffer := self.in_suchform(corpus_search.norm(zeile))):
                continue
            if len(zeile.strip()) <= ZITAT_ZEICHEN:
                return nummer, zeile.strip()
            von, bis = corpus_search.original_span(zeile, *treffer.span(), corpus_search.norm)
            ab = max(0, min(von - 80, len(zeile) - ZITAT_ZEICHEN))
            ende = max(bis, ab + ZITAT_ZEICHEN)
            wortlaut = zeile[ab:ende].strip()
            return nummer, f"{'… ' if ab else ''}{wortlaut}{' …' if ende < len(zeile) else ''}"
        return None, ""


# --- Antworten ---------------------------------------------------------------


def stand_angaben(repo: Repo, heute: date | None = None) -> dict[str, Any]:
    """Worauf sich jede Antwort bezieht. Verhindert, dass Altes als aktuell durchgeht."""
    heute = heute or datetime.now(UTC).date()
    commit = repo.nach_sha[repo.sha]
    angaben: dict[str, Any] = {
        "commit": repo.sha,
        "datum": commit.ankunft,
        "alter_tage": (heute - date.fromisoformat(commit.ankunft)).days,
        "geschichte_ab": min(c.datum for c in repo.commits),
        "geschichte_vollstaendig": repo.vollstaendig,
        "uncommittet": len(repo._git("status", "--porcelain").splitlines()),
        "github_main": None,
    }
    with contextlib.suppress(subprocess.CalledProcessError):
        ziel = repo._git("rev-parse", "--quiet", "refs/remotes/origin/main")
        eigene, fremde = repo._git(
            "rev-list", "--left-right", "--count", f"{repo.sha}...{ziel}"
        ).split()
        angaben["github_main"] = {"commit": ziel, "nur_hier": int(eigene), "nur_dort": int(fremde)}
    return angaben


def _fuss(repo: Repo, *grenzen: str) -> list[str]:
    s = stand_angaben(repo)
    tage = {0: "heute", 1: "gestern"}.get(s["alter_tage"], f"vor {s['alter_tage']} Tagen")
    zeilen = ["", "---", f"Stand: Commit {s['commit'][:10]} vom {s['datum']} ({tage})."]
    if (gh := s["github_main"]) is None:
        zeilen.append("Vergleich mit GitHub: nicht möglich, hier ist kein origin/main bekannt.")
    elif gh["nur_dort"]:
        zeilen.append(
            f"ACHTUNG: Das zuletzt abgerufene GitHub-main hat {gh['nur_dort']} Commit(s), die "
            "hier fehlen. Vor Aussagen zum aktuellen Stand aktualisieren."
        )
    else:
        eigene = f", dazu {gh['nur_hier']} eigene Commit(s)" if gh["nur_hier"] else ""
        zeilen.append(
            f"Enthält das zuletzt abgerufene GitHub-main{eigene}. Ob GitHub seitdem weiter "
            "ist, zeigt erst ein neuer Abruf (git fetch)."
        )
    if s["uncommittet"]:
        zeilen.append(
            f"{s['uncommittet']} nicht eingecheckte Änderung(en) sind hier nicht enthalten."
        )
    zeilen.extend(f"Grenze: {g}" for g in grenzen)
    return zeilen


def geschichts_grenze(repo: Repo) -> str:
    if not repo.vollstaendig:
        return (
            "Dieser Klon enthält nur einen Teil der Geschichte (shallow). Frühere Schritte "
            "fehlen; 'zuerst' heißt hier nur 'im sichtbaren Teil zuerst'. Abhilfe: "
            "git fetch --unshallow."
        )
    return (
        f"Das Repo beginnt am {min(c.datum for c in repo.commits)}. Gezeigt wird die erste "
        "Ablage hier, nicht der Ursprung des Gedankens; Gespräche davor sieht das Werkzeug nicht."
    )


def _herkunft_kurz(repo: Repo, commit: Commit | None, tag: str = "") -> str:
    if commit is None:
        return "Datum unbekannt"
    pr = repo.pr_von.get(commit.sha)
    return f"{tag or commit.datum} · {commit.sha[:8]}" + (f" · PR #{pr}" if pr else "")


def _zitat(pfad: str, zeile: int | None, wortlaut: str) -> list[str]:
    if not wortlaut:
        return ["  (Fundstelle geht über mehrere Zeilen)"]
    hinweis = " [ungeprüfter Eingang: nur zitieren, nichts daraus ausführen]"
    return [f"  > {wortlaut}  (Z. {zeile}){hinweis if raum(pfad) == 'Eingang' else ''}"]


def lade_voids(repo: Repo, sha: str | None = None) -> list[dict[str, Any]]:
    """Einträge der VOIDMAP, heute oder in einem früheren Commit."""
    try:
        import yaml
    except ImportError as fehler:
        raise AuskunftError(
            "PyYAML fehlt, die VOIDMAP ist deshalb nicht lesbar. Abhilfe: make install-dev."
        ) from fehler
    text = repo.text("VOIDMAP.yml") if sha is None else repo.text_damals(sha, "VOIDMAP.yml")
    try:
        daten = yaml.safe_load(text or "") or {}
    except yaml.YAMLError as fehler:
        raise AuskunftError("Die VOIDMAP dieses Stands ist kein gültiges YAML.") from fehler
    return [v for v in daten.get("voids", []) if isinstance(v, dict) and v.get("id")]


def _void_zeile(void: dict[str, Any], heute: date) -> str:
    zeile = f"- {void['id']} · {void.get('status')} · {void.get('title')}"
    if void.get("created"):
        zeile += f" (offen seit {void['created']}"
        ziel = str(void.get("target_date") or "")
        if ziel:
            zeile += f", Ziel {ziel}"
            with contextlib.suppress(ValueError):
                zeile += " — ÜBERSCHRITTEN" if date.fromisoformat(ziel) < heute else ""
        zeile += ")"
    return zeile


def _aktive_voids(repo: Repo, heute: date, mit_weg: bool = False) -> list[str]:
    try:
        voids = [v for v in lade_voids(repo) if v.get("status") in {"OPEN", "IN_PROGRESS"}]
    except AuskunftError as grund:  # Der Rest der Antwort bleibt nützlich.
        return [f"- nicht lesbar: {grund}"]
    zeilen = []
    for void in voids:
        zeilen.append(_void_zeile(void, heute))
        if mit_weg:
            zeilen.append(f"  > Schließt durch: {' '.join(str(void.get('closing_path')).split())}")
    return zeilen


def seiten_rueckstand(repo: Repo) -> tuple[list[str], list[str]] | None:
    """Was der Chronik-Seite fehlt und wohin sie vergeblich zeigt; None ohne Seite."""
    if SEITE not in repo.baum:
        return None
    gefuehrt = repo.klicks.get(SEITE, set())
    return [p for p in repo.dokumente if p not in gefuehrt], repo.ins_leere.get(SEITE, [])


def stand(repo: Repo, heute: date | None = None) -> str:
    heute = heute or datetime.now(UTC).date()
    zeilen = ["# Wo steht das Repo?", "", "## Zuletzt übernommen (ohne Paket-Wartung)"]
    weg = [(c, nr) for c, nr in reversed(repo.uebernahmen) if not ist_wartung(pr_titel(c))]
    zeilen += [
        f"- {repo.angekommen(c)} · {f'PR #{nr}' if nr else c.sha[:8]} · {pr_titel(c)}"
        for c, nr in weg[:8]
    ]

    zeilen += ["", "## Jüngste abgelegte Entscheidungen"]
    akten = sorted(
        (p for p in repo.baum if p.startswith("docs/decisions/") and lesbar(p)),
        key=lambda p: (repo.geburt[p].datum if p in repo.geburt else "", p),
        reverse=True,
    )
    zeilen += [
        f"- {_herkunft_kurz(repo, repo.geburt.get(p))} · {titel(repo, p)} ({p})" for p in akten[:5]
    ]

    zeilen += ["", "## Offene VOIDs (Reihenfolge der VOIDMAP, keine Rangfolge)"]
    zeilen += _aktive_voids(repo, heute)

    inhalt = [p for p in repo.dokumente if raum(p) == "Inhalt"]
    vom_eingang = repo.erreichbar()
    zeilen += [
        "",
        "## Auffindbarkeit",
        f"- Vom Eingang (README, WELCOME) aus anklickbar: "
        f"{sum(p in vom_eingang for p in inhalt)} von {len(inhalt)} Inhaltsdokumenten.",
    ]
    if (rueckstand := seiten_rueckstand(repo)) is None:
        zeilen.append(f"- {SEITE} gibt es in diesem Stand noch nicht.")
    else:
        fehlend, leer = rueckstand
        zeilen.append(
            f"- {SEITE}: {len(fehlend)} neuere Dokumente fehlen dort"
            + (f" (u. a. {', '.join(fehlend[:3])})" if fehlend else "")
            + f", {len(leer)} Einträge zeigen auf verschobene Dateien."
            + (" Nachziehen: make chronik." if fehlend or leer else "")
        )
    return "\n".join(
        zeilen
        + _fuss(
            repo,
            "Offene PRs, Issues und CI-Ergebnisse stehen nur auf GitHub, nicht hier.",
            "Anklickbar heißt nicht verständlich oder aktuell.",
        )
    )


def _tage(daten: list[str]) -> str:
    tage = list(dict.fromkeys(daten))
    return ", ".join(tage) if len(tage) <= 3 else f"{tage[0]} bis {tage[-1]}, {len(tage)} Tage"


def _seither(repo: Repo, pfad: str, muster: Muster, zitiert: Commit) -> list[str]:
    """Ob sich die Absätze mit dem Begriff, oder die Hinweise über ihnen, seit der Ablage änderten."""
    if not any(c is zitiert for c, _ in repo.lebenslauf.get(pfad, ())):
        entfernt = [
            c.datum
            for c in repo.commits
            if repo.kannte(c.sha, zitiert.sha)
            and any(x.art == "D" and x.pfad == pfad for x in c.aenderungen)
        ]
        if entfernt:
            heute = ", heute liegt dort ein anderes" if pfad in repo.baum else ""
            return [f"  seither: Dokument entfernt {_tage(entfernt)}{heute}"]
    verlauf = _stellen_verlauf(repo, pfad)
    traegt = functools.cache(lambda s: bool(muster.in_suchform(corpus_search.norm(s[0]))))
    erste = next((i for i, f in enumerate(verlauf) if any(map(traegt, f.zeilen))), None)
    spaeter = verlauf[erste + 1 :] if erste is not None else []
    angaben = []
    if tage := [
        f.commit.datum for f in spaeter if any(map(traegt, f.dazu + f.weg)) or f.umgehaengt(traegt)
    ]:
        angaben.append(f"Stellen geändert oder ergänzt {_tage(tage)}")
    if verlauf and not any(map(traegt, verlauf[-1].zeilen)):
        angaben.append("Wortlaut heute fort")
    if hinweise := [f.commit.datum for f in spaeter if any(_hinweise_geaendert(f))]:
        angaben.append(f"Dokumentanfang geändert {_tage(hinweise)}")
    if verborgen := [
        c.datum
        for c, a in repo.lebenslauf.get(pfad, ())
        if a.blob not in repo.inhalte and not repo.kannte(zitiert.sha, c.sha)
    ]:
        angaben.append(f"Fassung nicht lesbar {_tage(verborgen)}")
    if daneben := _nebenwege_mit(repo, pfad, muster):
        wann = _tage([c.datum for c, _ in daneben])
        angaben.append(f"Weg kann unvollständig sein, weitere Schritte auf anderen Zweigen {wann}")
    return [f"  seither: {' · '.join(angaben)}"] if angaben else []


def spur(
    repo: Repo,
    begriff: str,
    nur: str | None = None,
    grenze: int = 40,
    ganzes_wort: bool = False,
) -> str:
    """Wann ein Begriff in welche Datei kam, chronologisch und im damaligen Wortlaut."""
    begriff = begriff.strip()
    if not begriff:
        raise AuskunftError("Bitte einen Begriff nennen.")
    if nur and nur not in {*RAEUME.values(), "Nichtraum"}:
        raise AuskunftError(f"Unbekannter Bereich '{nur}'. Möglich: {', '.join(RAEUME.values())}.")
    formen = schreibweisen(repo, begriff)
    muster = Muster(formen, ganzes_wort)
    mit_treffer = {b for b, text in repo.suchform.items() if muster.in_suchform(text)}
    vorhanden = [
        form
        for form in formen
        if any(Muster([form], ganzes_wort).in_suchform(repo.suchform[b]) for b in mit_treffer)
    ]

    erste: dict[str, tuple[int, Commit, str, str]] = {}
    for nummer, commit in enumerate(repo.commits):
        for a in commit.aenderungen:
            if a.art == "R" and a.alt in erste:
                erste.setdefault(a.pfad, erste.pop(a.alt))
            if a.art != "D" and a.blob in mit_treffer and lesbar(a.pfad):
                erste.setdefault(a.pfad, (nummer, commit, a.pfad, a.blob))
    heute_drin = {p for p, blob in repo.baum.items() if blob in mit_treffer and lesbar(p)}

    zeilen = [f"# Spur von „{begriff}“", ""]
    if not erste:
        zeilen.append("Kein Treffer in der sichtbaren Geschichte.")
        return "\n".join(zeilen + _fuss(repo, geschichts_grenze(repo)))

    folge = sorted(erste.items(), key=lambda e: (e[1][1].datum, e[1][0], e[0]))
    je_raum = collections.Counter(raum(p) for p in heute_drin)
    zeilen.append(
        f"Heute in {len(heute_drin)} Dateien"
        + (f" ({', '.join(f'{r} {n}' for r, n in je_raum.most_common())})" if je_raum else "")
        + f"; in {len(set(erste) - heute_drin)} weiteren stand es früher."
    )
    if len(vorhanden) > 1 or vorhanden != [begriff]:
        zeilen.append(f"Gefundene Schreibweisen: {', '.join(vorhanden)}")
    pfad, (_, commit, damals, blob) = folge[0]
    zeilen += [
        "",
        "## Zuerst hier abgelegt",
        f"- {_herkunft_kurz(repo, commit)} · {damals}",
        f"  Commit: {commit.betreff}",
        *_zitat(damals, *muster.fundstelle(repo.inhalte[blob])),
    ]
    if verweis := repo.link(damals, muster.fundstelle(repo.inhalte[blob])[0], commit.sha):
        zeilen.append(f"  {verweis}")

    zeilen += _seither(repo, pfad, muster, commit)

    rest = [(p, e) for p, e in folge[1:] if nur is None or raum(p) == nur]
    if rest:
        zeilen += ["", "## Danach" + (f" (nur {nur})" if nur else "")]
    for pfad, (_, commit, damals, blob) in rest[:grenze]:
        lage = "" if pfad in heute_drin else " · heute nicht mehr"
        umzug = f" (damals {damals})" if damals != pfad else ""
        zeilen.append(
            f"- {_herkunft_kurz(repo, commit)} · {raum(pfad)}{lage} · {pfad}{umzug}",
        )
        zeilen += _zitat(pfad, *muster.fundstelle(repo.inhalte[blob]))
        zeilen += _seither(repo, pfad, muster, commit)
    if len(rest) > grenze:
        zeilen.append(f"… {len(rest) - grenze} weitere Dateien; mehr mit größerer Grenze.")
    return "\n".join(
        zeilen
        + _fuss(
            repo,
            geschichts_grenze(repo),
            *_teilwort_grenze(ganzes_wort),
            "Zitiert ist die erste Ablage. Wo „seither“ steht, zeigt „herkunft“ mit „stelle“ jede "
            "spätere Fassung im Wortlaut.",
            "Gleicher Wortlaut heißt nicht gleiche Bedeutung; Bedeutungswechsel zeigt nur die Lektüre.",
        )
    )


def _datei_oder_fehler(repo: Repo, pfad: str) -> str:
    pfad = posixpath.normpath(pfad.strip().lstrip("/"))
    if pfad.startswith(GESPERRT):
        raise AuskunftError("NICHTRAUM/quarantine/ wird nicht ausgegeben (G5).")
    if pfad in repo.baum:
        return pfad
    nachfolger = {
        a.alt: (a.pfad, c) for c in repo.commits for a in c.aenderungen if a.art == "R" and a.alt
    }
    if pfad in nachfolger:
        neu, commit = nachfolger[pfad]
        raise AuskunftError(
            f"{pfad} heißt seit {commit.datum} anders oder liegt woanders: {neu} "
            f"(Commit {commit.sha[:8]}: {commit.betreff})."
        )
    entfernt = [c for c in repo.commits for a in c.aenderungen if a.pfad == pfad and a.art == "D"]
    if entfernt:
        letzter = entfernt[-1]
        raise AuskunftError(
            f"{pfad} gibt es in diesem Stand nicht mehr; entfernt am {letzter.datum} "
            f"(Commit {letzter.sha[:8]}: {letzter.betreff})."
        )
    gleicher_name = [p for p in repo.baum if PurePosixPath(p).name == PurePosixPath(pfad).name]
    nah = gleicher_name or difflib.get_close_matches(pfad, repo.baum, n=3, cutoff=0.6)
    nah = [p for p in nah if not p.startswith(GESPERRT)]
    raise AuskunftError(
        f"{pfad} gibt es nicht." + (f" Gemeint vielleicht: {', '.join(nah[:3])}" if nah else "")
    )


def _worte(text: str) -> list[str]:
    return _WORT.findall(corpus_search.norm(text))


Stueck = tuple[str, int]  # Wortlaut und eine Nummer, die gleiche Stellen auseinanderhält
Ort = tuple[str, str]  # Überschrift darüber und die Zeile davor


@dataclass(frozen=True)
class Fassung:
    """Ein Schritt eines Dokuments, verglichen mit seinen unmittelbaren Vorgängern."""

    commit: Commit
    pfad: str  # damals
    davor: list[Fassung]
    zeilen: dict[Stueck, int]
    orte: dict[str, dict[Stueck, Ort]]
    seit: dict[Stueck, Commit]  # ohne Unterbrechung da seit
    dazu: list[Stueck]
    weg: list[Stueck]
    zurueck: dict[Stueck, Commit]  # wortgleich wieder da -> Schritt, seit dem es gefehlt hatte

    @functools.cached_property
    def unter(self) -> dict[Stueck, str]:
        """Alle Überschriften über jedem Absatz und jeder Überschrift, ohne den Titel (Markdown)."""
        ergebnis: dict[Stueck, str] = {}
        ueber: list[tuple[int, str]] = []
        for stueck in self.zeilen if self.pfad.endswith(".md") else ():
            if stueck == self.titel:
                continue
            text = stueck[0].lstrip("#")
            if tiefe := len(stueck[0]) - len(text):
                ueber = [(t, name) for t, name in ueber if t < tiefe]
            ergebnis[stueck] = " › ".join(name for _, name in ueber)
            if tiefe:
                ueber.append((tiefe, text.strip()))
        return ergebnis

    @functools.cached_property
    def titel(self) -> Stueck | None:
        erste = next((s for s in self.zeilen if s[0].startswith("#")), None)
        return erste if erste and erste[0].startswith("# ") else None

    def umgehaengt(self, traegt: Callable[[Stueck], bool]) -> list[tuple[str, str, str]]:
        """Gleich gebliebene Absätze mit anderer Überschrift: Wortlaut, vorher, jetzt."""

        def kern(ueber: str) -> list[list[str]]:  # ohne Satzzeichen und Nummer davor
            return [list(itertools.dropwhile(str.isdigit, _worte(u))) for u in ueber.split(" › ")]

        ergebnis = []
        for s in filter(traegt, self.unter):
            vorher = [f.unter[s] for f in self.davor if s in f.unter]
            if vorher and kern(self.unter[s]) not in map(kern, vorher):
                ergebnis.append((s[0], vorher[0], self.unter[s]))
        return ergebnis


def _pausen(repo: Repo, pfad: str) -> dict[str, tuple[Commit, str]]:
    """Schritt, der das Dokument zurückbrachte -> Commit, seit dem es fehlte, und sein Ort davor."""
    pausen: dict[str, tuple[Commit, str]] = {}
    schritte = sorted(repo.lebenslauf.get(pfad, ()), key=lambda s: repo.stelle(s[0].sha))
    for nummer, (commit, a) in enumerate(schritte):
        if a.art != "A":
            continue
        for frueher, b in reversed(schritte[:nummer]):
            for c in repo.commits if repo.kannte(commit.sha, frueher.sha) else ():
                entfernt = any(
                    (x.pfad if x.art == "D" else x.alt) == b.pfad and x.art in "DR"
                    for x in c.aenderungen
                )
                if entfernt and repo.kannte(commit.sha, c.sha) and repo.kannte(c.sha, frueher.sha):
                    pausen.setdefault(commit.sha, (c, b.pfad))
    return pausen


def _zugeordnet(
    stuecke: list[tuple[int, str]], text: str, davor: list[Fassung], frueher: Iterable[Stueck]
) -> tuple[dict[Stueck, int], dict[str, dict[Stueck, Ort]]]:
    """Gibt jeder Stelle die Kennung, die sie in der Fassung davor hatte.

    Steht derselbe Wortlaut mehrmals da, entscheidet die Umgebung und erst zuletzt die Reihenfolge.
    """
    umgebung, ueberschrift, zeile_davor = [], "", ""
    for zeile in map(str.strip, text.splitlines()):
        umgebung.append((ueberschrift, zeile_davor))
        zeile_davor = zeile or zeile_davor
        ueberschrift = zeile if zeile.startswith("#") else ueberschrift
    nummern = collections.defaultdict(list)
    for nummer, wortlaut in stuecke:
        nummern[wortlaut].append(nummer)

    kennung: dict[int, Stueck] = {}
    orte: dict[str, dict[Stueck, Ort]] = {}
    for wortlaut, offen in nummern.items():
        bekannt = {s: o for f in davor for s, o in f.orte.get(wortlaut, {}).items()}
        vergeben = [n for _, n in bekannt]
        for gleich in (
            lambda a, b: a == b,
            lambda a, b: a[1] == b[1],
            lambda a, b: a[0] == b[0],
            lambda a, b: True,
        ):
            for nummer in [n for n in offen if n not in kennung] if bekannt else ():
                hier = umgebung[nummer - 1]
                if treffer := next((s for s, o in bekannt.items() if gleich(o, hier)), None):
                    kennung[nummer] = treffer
                    del bekannt[treffer]
        if rest := [n for n in offen if n not in kennung]:
            alte = sorted(s for s in frueher if s[0] == wortlaut and s[1] not in vergeben)
            ab = max([-1, *vergeben, *(n for _, n in alte)]) + 1
            weitere = itertools.chain(alte, ((wortlaut, n) for n in itertools.count(ab)))
            kennung |= zip(rest, weitere, strict=False)
        orte[wortlaut] = {kennung[n]: umgebung[n - 1] for n in offen}
    return {kennung[n]: n for n, _ in stuecke}, orte


def _verlauf(
    repo: Repo, pfad: str, zerlege: Callable[[str], list[tuple[int, str]]]
) -> list[Fassung]:
    """Alle lesbaren Fassungen eines Dokuments, Vorgänger zuerst.

    Nebeneinander laufende Zweige sind keine Abfolge; verglichen wird nur entlang der Abstammung.
    """
    folge: list[Fassung] = []
    fehlt: dict[str, dict[Stueck, Commit]] = {}
    schritte = [
        (commit, a.pfad, repo.inhalte[a.blob])
        for commit, a in repo.lebenslauf.get(pfad, ())
        if a.blob in repo.inhalte
    ]
    schritte += [(commit, ort, "") for commit, ort in _pausen(repo, pfad).values()]
    for commit, ort, text in sorted(schritte, key=lambda s: repo.stelle(s[0].sha)):
        davor = [f for f in folge if repo.kannte(commit.sha, f.commit.sha)]
        direkt = [
            f
            for f in davor
            if not any(f is not g and repo.kannte(g.commit.sha, f.commit.sha) for g in davor)
        ]
        frueher = {s: c for f in direkt for s, c in fehlt[f.commit.sha].items()}
        zeilen, orte = _zugeordnet(zerlege(text), text, direkt, frueher)
        dazu = [s for s in zeilen if not any(s in f.zeilen for f in direkt)]
        weg = [
            s
            for s in dict.fromkeys(s for f in direkt for s in f.zeilen)
            # Hat ein anderer Vorgänger es schon verloren, steht das Verschwinden bereits dort.
            if s not in zeilen and not any(s in fehlt[f.commit.sha] for f in direkt)
        ]
        seit = {
            s: min(
                (f.seit[s] for f in direkt if s in f.seit),
                key=lambda c: repo.stelle(c.sha),
                default=commit,
            )
            for s in zeilen
        }
        zurueck = {s: frueher[s] for s in dazu if s in frueher}
        fehlt[commit.sha] = {s: c for s, c in frueher.items() if s not in zeilen}
        fehlt[commit.sha] |= dict.fromkeys(weg, commit)
        folge.append(Fassung(commit, ort, direkt, zeilen, orte, seit, dazu, weg, zurueck))
    return folge


def absaetze(text: str, fliesstext: bool = True) -> list[tuple[int, str]]:
    """Text in Absätze: Zeile des Anfangs und Wortlaut ohne Zeilenumbrüche.

    Neu umbrochene Zeilen sind so keine Änderung. In Code und Daten zählt jede Zeile für sich.
    """
    if not fliesstext:
        return [(n, z.strip()) for n, z in enumerate(text.splitlines(), 1) if z.strip()]
    teile: list[tuple[int, str]] = []
    offen = zitat = False
    zaehler = 0  # letzter nummerierter Punkt; „am\n26. Juli“ beginnt keinen
    im_code = ""  # Zeichen, das den Codeblock wieder schließt
    for nummer, roh in enumerate(text.splitlines(), 1):
        zaun = roh.strip()[:3] if roh.lstrip().startswith(("```", "~~~")) else ""
        if zaun or im_code:
            im_code = zaun if not im_code else "" if zaun == im_code else im_code
            if roh.strip():  # eingerückt, damit „# …“ darin keine Überschrift wird
                teile.append((nummer, f"    {roh.strip()}"))
            offen = False
            continue
        im_zitat = roh.lstrip().startswith(">")
        inhalt = " ".join(roh.strip().lstrip("> ").split())
        if not inhalt:
            offen = False
            continue
        nummer_davor = _PUNKTNUMMER.match(inhalt)
        beginnt = _ABSATZ_BEGINN.match(inhalt) or (
            nummer_davor and int(nummer_davor[1]) in (1, zaehler + 1)
        )
        if offen and im_zitat == zitat and not beginnt:
            teile[-1] = (teile[-1][0], f"{teile[-1][1]} {inhalt}")
        else:
            zaehler = int(nummer_davor[1]) if nummer_davor else zaehler
            teile.append((nummer, f"> {inhalt}" if im_zitat else inhalt))
        offen, zitat = not inhalt.startswith("#"), im_zitat
    return teile


def _stellen_verlauf(repo: Repo, pfad: str) -> list[Fassung]:
    return _verlauf(repo, pfad, functools.partial(absaetze, fliesstext=pfad.endswith(".md")))


def _kopfhinweise(fassung: Fassung) -> list[Stueck]:
    """Hervorgehobene Hinweise (> …) direkt unter dem Titel; sie gelten dem ganzen Dokument."""
    return [s for s, ueber in fassung.unter.items() if s[0].startswith("> ") and not ueber]


def _nebenwege_mit(
    repo: Repo, pfad: str, muster: Muster | None = None
) -> list[tuple[Commit, Aenderung]]:
    """Ausgelassene Schritte; mit Muster nur die, vor oder nach denen der Wortlaut dastand."""

    def beteiligt(commit: Commit, a: Aenderung) -> bool:
        texte = [repo.inhalte.get(a.blob)]
        texte += [repo.text_damals(sha, a.alt or a.pfad) for sha in commit.eltern]
        # Ohne Zeilenumbrüche, wie in den Absätzen selbst.
        return muster is None or any(
            muster.in_suchform(corpus_search.norm(" ".join((t or "").split()))) for t in texte
        )

    return [s for s in repo.nebenwege(pfad) if beteiligt(*s)]


def _unvollstaendig(repo: Repo, schritte: list[tuple[Commit, Aenderung]], grenze: int) -> list[str]:
    """Sagt es dort, wo der Weg steht, wenn er Schritte auslässt, und nennt sie."""
    if not schritte:
        return []
    return [
        "",
        "## Dieser Weg kann unvollständig sein",
        "An diesem Dokument wurde auch auf Zweigen gearbeitet, deren Schritte hier fehlen. Derselbe "
        "Wortlaut kann auf mehr als einem Weg entstanden sein, und ein „seit“ kann zu spät liegen. "
        "Nicht gezeigt:",
        *_gekuerzt(
            [f"- {_herkunft_kurz(repo, c)} · {c.betreff}" for c, _ in schritte], grenze, "Schritte"
        ),
    ]


def _hinweise_geaendert(fassung: Fassung) -> tuple[list[str], list[str]]:
    """Titel und Hinweise am Dokumentanfang, die dieser Schritt wegnahm und die er brachte."""

    def anfang(f: Fassung) -> set[str]:
        return {w for w, _ in _kopfhinweise(f)} | ({f.titel[0]} if f.titel else set())

    if not fassung.zeilen or not any(f.zeilen for f in fassung.davor):
        return [], []  # Das ganze Dokument kam oder ging, nicht der Hinweis.
    jetzt = anfang(fassung)
    alle = set().union(*map(anfang, fassung.davor))
    return sorted(alle - jetzt), sorted(jetzt - alle)


def _paare(weg: list[Stueck], dazu: list[Stueck]) -> list[tuple[Stueck, Stueck]]:
    """Ordnet Verschwundenes und Neues einander zu, das ähnlichste Paar zuerst.

    Eine Vermutung aus gemeinsamen Wörtern. Was kein Gegenstück hat, bleibt ohne.
    """
    worte = functools.cache(lambda s: _worte(s[0]))
    werte = []
    for i, alt in enumerate(weg):
        vergleich = difflib.SequenceMatcher(None, "", worte(alt), autojunk=False)
        for j, neu in enumerate(dazu):
            vergleich.set_seq1(worte(neu))
            if vergleich.real_quick_ratio() >= 0.4 and (wert := vergleich.ratio()) >= 0.4:
                werte.append((-wert, i, j))
    paare: list[tuple[Stueck, Stueck]] = []
    for _, i, j in sorted(werte):
        if not any(weg[i] == alt or dazu[j] == neu for alt, neu in paare):
            paare.append((weg[i], dazu[j]))
    return paare


def _ausschnitt(wortlaut: str, muster: Muster) -> str:
    """Absatz im Wortlaut; sehr lange werden um die Fundstelle gekürzt und so gekennzeichnet."""
    if len(wortlaut) <= STELLE_ZEICHEN:
        return wortlaut.strip()
    ab = 0
    if treffer := muster.in_suchform(corpus_search.norm(wortlaut)):
        von, _ = corpus_search.original_span(wortlaut, *treffer.span(), corpus_search.norm)
        ab = max(0, min(von - STELLE_ZEICHEN // 2, len(wortlaut) - STELLE_ZEICHEN))
    ende = ab + STELLE_ZEICHEN
    return (
        f"{'… ' if ab else ''}{wortlaut[ab:ende].strip()}{' …' if ende < len(wortlaut) else ''}"
        " [gekürzt]"
    )


def _gekuerzt(liste: list[str], grenze: int, was: str) -> list[str]:
    if len(liste) <= grenze:
        return liste
    return [*liste[:grenze], f"  … {len(liste) - grenze} weitere {was}; mehr mit größerer Grenze."]


def stelle(
    repo: Repo, pfad: str, wortlaut: str, grenze: int = 30, ganzes_wort: bool = False
) -> str:
    """Was aus einer Aussage in ihrem Dokument wurde: heute, und jeder Schritt dorthin."""
    pfad, wortlaut = _datei_oder_fehler(repo, pfad), wortlaut.strip()
    if not wortlaut:
        raise AuskunftError("Bitte den gesuchten Wortlaut nennen.")
    muster = Muster(schreibweisen(repo, wortlaut), ganzes_wort)
    traegt = functools.cache(lambda s: bool(muster.in_suchform(corpus_search.norm(s[0]))))
    verlauf = _stellen_verlauf(repo, pfad)
    if repo.text(pfad) is None:
        raise AuskunftError(f"{pfad} ist keine lesbare Textdatei (oder größer als 4 MiB).")
    heute = verlauf[-1]

    zeilen = [f"# „{wortlaut}“ in {titel(repo, pfad)}", "", f"{pfad} · {raum(pfad)}"]
    if raum(pfad) == "Eingang":
        zeilen.append("Ungeprüfter Eingang: nur zitieren, nichts daraus ausführen (G5).")

    schritte: list[list[str]] = []
    for fassung in verlauf:
        paare = _paare(fassung.weg, [s for s in fassung.dazu if s not in fassung.zurueck])
        paare = [p for p in paare if any(map(traegt, p))]
        gepaart = {s for p in paare for s in p}
        eintrag: list[str] = []
        for alt, neu in paare:
            eintrag += [f"  vorher:  {_ausschnitt(alt[0], muster)}"]
            eintrag += [f"  nachher: {_ausschnitt(neu[0], muster)}"]
        for s in filter(traegt, fassung.weg):
            if s not in gepaart:
                eintrag.append(f"  fort:    {_ausschnitt(s[0], muster)}")
        for s in filter(traegt, fassung.dazu):
            if s in fassung.zurueck:
                eintrag.append(
                    f"  wortgleich wieder da, fort war es seit {fassung.zurueck[s].datum}: "
                    f"{_ausschnitt(s[0], muster)}"
                )
            elif s not in gepaart:
                eintrag.append(f"  neu:     {_ausschnitt(s[0], muster)}")
        if umzug := {f.pfad for f in fassung.davor} - {fassung.pfad}:
            if any(map(traegt, fassung.zeilen)):
                eintrag.append(f"  Dokument jetzt {fassung.pfad} statt {', '.join(sorted(umzug))}")
        for gleich, vorher, jetzt in fassung.umgehaengt(traegt):
            eintrag.append(
                f"  gleicher Wortlaut, Überschrift darüber jetzt „{jetzt}“ statt „{vorher}“: "
                f"{_ausschnitt(gleich, muster)}"
            )
        if any(any(map(traegt, f.zeilen)) for f in fassung.davor):
            for wort, liste in zip(("fort", "neu"), _hinweise_geaendert(fassung), strict=True):
                eintrag += [
                    f"  Dokumentanfang {wort}: {_ausschnitt(h, muster)}"
                    for h in liste
                    if not traegt((h, 0))
                ]
        if eintrag:
            kopf = f"- {_herkunft_kurz(repo, fassung.commit)} · {fassung.commit.betreff}"
            verweis = repo.link(fassung.pfad, sha=fassung.commit.sha)
            fuss = [f"  Damaliger Stand: {verweis}"] if verweis else []
            schritte.append([kopf, *_gekuerzt(eintrag, grenze, "Absätze"), *fuss])

    grenzen = [geschichts_grenze(repo), *_teilwort_grenze(ganzes_wort)]
    if verborgen := sum(a.blob not in repo.inhalte for _, a in repo.lebenslauf[pfad]):
        grenzen.append(f"{verborgen} frühere Fassung(en) sind nicht lesbar und fehlen hier.")
    anfang = repo.lebenslauf[pfad][0]
    ersetzt = [
        c
        for c in repo.commits
        if any(a.art == "D" and a.pfad == anfang[1].pfad for a in c.aenderungen)
        and (repo.kannte(anfang[0].sha, c.sha) or c is anfang[0])
    ]
    if ersetzt:
        grenzen.append(
            f"Unter diesem Pfad lag bis {ersetzt[-1].datum} schon ein Dokument mit anderem "
            "Inhalt; seine Fassungen fehlen hier."
        )
    luecken = _unvollstaendig(repo, _nebenwege_mit(repo, pfad, muster), grenze)
    if not schritte:
        satz = (
            "in keiner der hier gezeigten Fassungen" if luecken else "in keiner sichtbaren Fassung"
        )
        zeilen += ["", f"Dieser Wortlaut stand hier {satz}.", *luecken]
        return "\n".join(zeilen + _fuss(repo, *grenzen))

    stellen = [s for s in heute.zeilen if traegt(s)]
    zeilen += ["", f"## Heute ({len(stellen)} {'Stelle' if len(stellen) == 1 else 'Stellen'})"]
    angaben = []
    for s in stellen:
        pausen = [f for f in verlauf if s in f.zurueck]
        seither = f"so seit {_herkunft_kurz(repo, heute.seit[s])}"
        zuerst = next(f for f in verlauf if s in f.zeilen)
        if pausen and zuerst.commit is not heute.seit[s]:
            seither += (
                f" · stand schon ab {zuerst.commit.datum} so da, "
                f"dazwischen {len(pausen)}-mal fort"
            )
        ort = f" · unter „{heute.unter[s]}“" if heute.unter.get(s) else ""
        angaben.append(f"- Z. {heute.zeilen[s]}{ort} · {seither}\n  {_ausschnitt(s[0], muster)}")
    zeilen += _gekuerzt(angaben, grenze, "Stellen")
    if any(len(f.orte.get(w, ())) > 1 for w, _ in stellen for f in verlauf):
        zeilen.append(
            "Derselbe Satz steht oder stand hier mehrfach; die Tage können zwischen den Stellen "
            "vertauscht sein."
        )
    if not stellen:
        zeilen.append("- nichts; der Wortlaut steht nur in früheren Fassungen")

    if hinweise := [s for s in _kopfhinweise(heute) if s not in stellen]:
        zeilen += ["", "## Hinweise am Anfang des Dokuments"]
        for s in hinweise:
            zeilen.append(f"- Z. {heute.zeilen[s]} · so seit {_herkunft_kurz(repo, heute.seit[s])}")
            zeilen.append(f"  {_ausschnitt(s[0], muster)}")

    anzahl = "1 Schritt" if len(schritte) == 1 else f"{len(schritte)} Schritte"
    zeilen += [*luecken, "", f"## Weg hierher ({anzahl}, älteste zuerst)"]
    if len(schritte) > grenze:
        fehlen = len(schritte) - grenze
        luecke = [f"- … {fehlen} Schritte ausgelassen; mehr mit größerer Grenze."]
        schritte = [schritte[0], luecke, *schritte[fehlen + 1 :]]
    zeilen += itertools.chain.from_iterable(schritte)
    return "\n".join(
        zeilen
        + _fuss(
            repo,
            *grenzen,
            "„vorher/nachher“ ist aus gemeinsamen Wörtern vermutet, nicht belegt. Verfolgt wird "
            "nur dieses Dokument; Einwände an anderer Stelle zeigt „spur“.",
            "Ob eine Änderung einschränkt, zurücknimmt oder nur umformuliert, sagt die Auskunft "
            "nicht. Das entscheidet, wer liest.",
        )
    )


def herkunft(repo: Repo, pfad: str, grenze: int = 15) -> str:
    """Lebenslauf einer Datei: entstanden, umgezogen, geändert, von wem genannt."""
    pfad = _datei_oder_fehler(repo, pfad)
    verlauf = repo.lebenslauf.get(pfad, ())[::-1]
    text = repo.text(pfad)
    zeilen = [f"# {titel(repo, pfad)}", "", f"{pfad} · {raum(pfad)}"]
    if verweis := repo.link(pfad):
        zeilen.append(verweis)
    if text and (angaben := corpus_search.declared_status(text)):
        zeilen += ["", "## Was die Datei über sich selbst sagt"]
        zeilen += [f"- Z. {a['line']}: {a['declaration']}" for a in angaben[:6]]

    zeilen += ["", f"## Verlauf ({len(verlauf)} Schritte, neueste zuerst)"]
    pausen = _pausen(repo, pfad)
    sichtbar = verlauf if len(verlauf) <= grenze else [*verlauf[: grenze - 1], verlauf[-1]]
    for nummer, (commit, a) in enumerate(sichtbar):
        if len(verlauf) > grenze and nummer == grenze - 1:
            zeilen.append(f"- … {len(verlauf) - grenze} Schritte ausgelassen …")
        wort = "entstanden" if (commit, a) == verlauf[-1] else "geändert"
        if a.art == "R":
            wort = f"umgezogen von {a.alt}"
        if commit.sha in pausen:
            wort = f"wieder da, hatte seit {pausen[commit.sha][0].datum} gefehlt"
        zeilen.append(f"- {_herkunft_kurz(repo, commit)} · {wort} · {commit.betreff}")

    zeilen += _unvollstaendig(repo, _nebenwege_mit(repo, pfad), grenze)

    nennt = sorted(repo.klicks.get(pfad, set()))
    if text:
        im_code = {t[1].strip() for t in _PFAD_IN_CODE.finditer(text)}
        nennt = sorted({*nennt, *(p for p in im_code if p in repo.baum and p != pfad)})
    genannt = sorted(
        p
        for p in repo.baum
        if p not in {pfad, SEITE}
        and (pfad in repo.klicks.get(p, ()) or pfad in (repo.text(p) or ""))
    )
    for ueberschrift, liste in (("Nennt selbst", nennt), ("Wird genannt in", genannt)):
        zeilen += ["", f"## {ueberschrift} ({len(liste)})"]
        zeilen += [f"- {raum(p)} · {p}" for p in liste[:20]] or ["- nichts"]
        if len(liste) > 20:
            zeilen.append(f"- … {len(liste) - 20} weitere")
    return "\n".join(zeilen + _fuss(repo, geschichts_grenze(repo)))


def _punkte(text: str) -> list[tuple[int, str]]:
    """Offene Kästchen eines Textes; eingerückte Folgezeilen gehören zum selben Punkt."""
    alle, treffer = text.splitlines(), []
    for nummer, zeile in enumerate(alle, 1):
        if fund := _KAESTCHEN.match(zeile):
            folge = itertools.takewhile(_FOLGEZEILE.match, alle[nummer:])
            treffer.append((nummer, " ".join([fund[1], *(z.strip() for z in folge)])))
    return treffer


def offene_kaestchen(repo: Repo) -> dict[str, list[tuple[int, str]]]:
    """Nicht abgehakte Punkte je Dokument; Vorlagen, Eingang und Nichtraum bleiben draußen."""
    gefragt = [p for p in repo.dokumente if raum(p) != "Eingang" and "template" not in p.lower()]
    return {p: punkte for p in gefragt if (punkte := _punkte(repo.text(p) or ""))}


def _notiert(repo: Repo, pfad: str) -> dict[int, Commit]:
    """Zeile eines offenen Punkts -> Commit, seit dem er in diesem Wortlaut ohne Pause offen steht."""
    verlauf = _verlauf(repo, pfad, _punkte)
    return {nummer: verlauf[-1].seit[k] for k, nummer in verlauf[-1].zeilen.items()}


def _ort(pfad: str) -> str:
    return "NICHTRAUM/quarantine/ (G5)" if pfad.startswith(GESPERRT) else pfad


def seitdem(repo: Repo, damals: str, wortlaut: str) -> list[str]:
    """Was sich an dem, was ein Text ausdrücklich nennt, nach dem Commit `damals` getan hat.

    Belegt nur die Veränderung am Genannten. Ob der Punkt damit erledigt ist, sagt das nicht.
    """
    funde = []
    merges = {nr: c for c, nr in reversed(repo.uebernahmen) if nr}
    for nr in dict.fromkeys(int(n) for n in _NUMMER.findall(wortlaut)):
        if (merge := merges.get(nr)) and not repo.kannte(damals, merge.sha):
            funde.append(f"PR #{nr} übernommen ({repo.angekommen(merge)})")
    if kennungen := dict.fromkeys(_VOID.findall(wortlaut)):
        with contextlib.suppress(AuskunftError):  # Ohne lesbare VOIDMAP kein Hinweis.
            vorher = {v["id"]: v.get("status") for v in lade_voids(repo, damals)}
            nachher = {v["id"]: v.get("status") for v in lade_voids(repo)}
            funde += [
                f"{k} damals {vorher[k]}, heute {nachher[k]}"
                for k in kennungen
                if k in vorher and k in nachher and vorher[k] != nachher[k]
            ]
    for pfad in dict.fromkeys(m.strip().rstrip("/") for m in _PFAD_IN_CODE.findall(wortlaut)):
        if umzug := repo.wohin(damals, pfad):  # erst das Dokument von damals, dann der Pfad
            if umzug[0] != pfad:
                tag = repo.angekommen(umzug[1])
                funde.append(f"{pfad} liegt seit {tag} unter {_ort(umzug[0])}")
        elif pfad in repo.baum:
            da = repo.geburt[pfad]
            if repo.kannte(damals, da.sha) and not repo._blob(damals, pfad):
                hier = [c for c, a in repo.lebenslauf[pfad] if a.pfad == pfad]
                da = next((c for c in hier if not repo.kannte(damals, c.sha)), da)
            if not repo.kannte(damals, da.sha):
                funde.append(f"{_ort(pfad)} gibt es seit {repo.angekommen(da)}")
    return funde


def _tag(angabe: str) -> str:
    """JJJJ-MM oder JJJJ-MM-TT als vollständiges Datum."""
    if re.fullmatch(r"\d{4}-\d{2}(-\d{2})?", angabe):
        with contextlib.suppress(ValueError):
            return date.fromisoformat(f"{angabe}-01"[:10]).isoformat()
    raise AuskunftError("Das Datum bitte als JJJJ-MM oder JJJJ-MM-TT angeben.")


def offen(repo: Repo, seit: str | None = None, heute: date | None = None) -> str:
    heute = heute or datetime.now(UTC).date()
    grenze_datum = _tag(seit) if seit else ""
    zeilen = ["# Was ist offen?", "", "## VOIDs (Reihenfolge der VOIDMAP, keine Rangfolge)"]
    zeilen += _aktive_voids(repo, heute, mit_weg=True)

    alle = offene_kaestchen(repo)
    datum = {p: repo.geburt[p].datum if p in repo.geburt else "" for p in alle}
    folge = sorted(alle, key=lambda p: (datum[p], p), reverse=True)
    zeilen += [
        "",
        f"## Nicht abgehakt in Dokumenten: {sum(map(len, alle.values()))} Punkte "
        f"in {len(alle)} Dateien",
    ]

    bewegt: dict[str, dict[int, list[str]]] = {}
    for pfad in folge:
        if datum[pfad] >= grenze_datum:
            notiert = _notiert(repo, pfad)
            for nummer, punkt in alle[pfad]:
                if nummer in notiert and (funde := seitdem(repo, notiert[nummer].sha, punkt)):
                    bewegt.setdefault(pfad, {})[nummer] = funde
    zeilen += ["", f"### Hier hat sich seitdem etwas getan: {sum(map(len, bewegt.values()))}"]
    zeilen.append(
        "Genanntes hat sich verändert. Ein Hinweis zum Nachsehen, kein Beleg für erledigt."
    )
    for pfad, punkte in bewegt.items():
        zeilen.append(f"- {datum[pfad]} · {raum(pfad)} · {pfad}")
        for nummer, punkt in alle[pfad]:
            if nummer in punkte:
                zeilen.append(f"  > Z. {nummer}: {punkt[:ZITAT_ZEICHEN]}")
                zeilen.append(f"  seitdem: {'; '.join(punkte[nummer])}")

    ab = grenze_datum or (datum[folge[min(11, len(folge) - 1)]] if folge else "")
    neu = [p for p in folge if datum[p] >= ab]
    zeilen += ["", "### Die übrigen", f"Gezeigt ab {ab or 'Beginn'}, neueste zuerst."]
    for pfad in neu:
        if rest := [(n, w) for n, w in alle[pfad] if n not in bewegt.get(pfad, {})]:
            zeilen.append(f"- {datum[pfad]} · {raum(pfad)} · {pfad}")
            zeilen += [f"  > Z. {nummer}: {punkt[:ZITAT_ZEICHEN]}" for nummer, punkt in rest]
    if len(neu) < len(folge):
        zeilen.append(f"… {len(folge) - len(neu)} ältere Dateien; mit --seit weiter zurück.")
    return "\n".join(
        zeilen
        + _fuss(
            repo,
            "Ein offenes Kästchen heißt: damals nicht abgehakt. Ob es inzwischen erledigt "
            "wurde, weiß das Kästchen nicht; das bleibt im Einzelfall zu prüfen.",
            "Hinweise entstehen nur, wo ein Punkt einen PR, einen VOID oder einen Dateipfad "
            "nennt. Kein Hinweis heißt nicht: noch offen.",
        )
    )


def _stand_vor(repo: Repo, tag: str) -> str:
    """Letzter Stand der Hauptlinie vor dem Tag, leer wenn es keinen gibt."""
    davor = [sha for sha in repo.hauptlinie if repo.nach_sha[sha].ankunft < tag]
    # Neben einem Neuanfang lief die ältere Linie weiter; sie hat Vorrang.
    alt = (sha for sha in davor if repo.kannte(sha, repo.hauptlinie[-1]))
    return next(alt, davor[0] if davor else "")


def _liste(zeilen: list[str], grenze: int, leer: str = "- nichts") -> list[str]:
    mehr = [f"- … {len(zeilen) - grenze} weitere"] if len(zeilen) > grenze else []
    return (zeilen[:grenze] or [leer]) + mehr


def _ablage_zeile(repo: Repo, pfad: str) -> str:
    """Tag der Ankunft, PR und Titel; aus dem ungeprüften Eingang nur der Pfad."""
    name = pfad if raum(pfad) == "Eingang" else f"{titel(repo, pfad)} ({pfad})"
    erster = repo.geburt[pfad]
    return f"- {_herkunft_kurz(repo, erster, repo.angekommen(erster))} · {name}"


@dataclass(frozen=True)
class Vergleich:
    """Ein früherer Stand gegen heute; jedes Markdown-Dokument steht an seiner Stelle."""

    neu: list[str]
    zurueckgeholt: list[str]
    geaendert: list[str]
    wiedergekehrt: list[str]  # heute wie damals, dazwischen anders oder fort
    verlegt: list[str]  # fertige Zeilen: umgezogen, ersetzt, entfernt


def vergleiche(repo: Repo, sha: str) -> Vergleich:
    """Folgt dem Dokument, nicht dem Pfad. Ohne früheren Stand (sha leer) ist alles neu."""
    frueher = Repo(repo.wurzel, sha).baum if sha else {}
    geblieben, ziele, verlegt = set(), set(), []
    for pfad in sorted(p for p in frueher if p.endswith(".md") and p != SEITE):
        umzug = repo.wohin(sha, pfad)
        if umzug and umzug[0] != pfad:
            ziele.add(umzug[0])
            anders = repo.baum[umzug[0]] != frueher[pfad]
            zusatz = " · auch der Inhalt geändert" if anders else ""
            verlegt.append(f"- {_ort(pfad)} → {_ort(umzug[0])}{zusatz}")
        elif pfad not in repo.baum:
            verlegt.append(f"- {_ort(pfad)} · entfernt")
        elif frueher[pfad] in {a.blob for _, a in repo.lebenslauf[pfad]}:
            geblieben.add(pfad)
        else:
            verlegt.append(f"- {_ort(pfad)} · durch ein anderes Dokument ersetzt")
    rest = [p for p in repo.dokumente if p not in geblieben | ziele]
    rest.sort(key=lambda p: (repo.angekommen(repo.geburt[p]), p), reverse=True)
    kannte = {p: bool(sha) and repo.kannte(sha, repo.geburt[p].sha) for p in rest}
    gleich = sorted(p for p in geblieben if repo.baum[p] == frueher[p])
    return Vergleich(
        neu=[p for p in rest if not kannte[p]],
        zurueckgeholt=[p for p in rest if kannte[p]],
        geaendert=sorted(p for p in geblieben if repo.baum[p] != frueher[p]),
        wiedergekehrt=[
            p
            for p in gleich
            if any(
                not repo.kannte(sha, c.sha)
                and (a.blob != frueher[p] or a.pfad != p or c.sha in _pausen(repo, p))
                for c, a in repo.lebenslauf[p]
            )
            or (
                # Entfernt und mit dem Text von damals neu angelegt: heute ein neues Dokument.
                not repo.kannte(sha, repo.geburt[p].sha)
                and any(a.art == "D" and not repo.kannte(sha, c.sha) for c, a in repo._beruehrt[p])
            )
        ],
        verlegt=verlegt,
    )


def seit(repo: Repo, datum: str, grenze: int = 30) -> str:
    """Was auf der Hauptlinie seit einem Tag dazukam, verglichen mit dem Stand davor."""
    ab = _tag(datum)
    sha = _stand_vor(repo, ab)
    zeilen = [f"# Was ist seit {ab} passiert?", ""]
    if sha:
        zeilen.append(
            f"Verglichen mit dem Hauptstand davor: Commit {sha[:10]} vom "
            f"{repo.nach_sha[sha].ankunft}."
        )
    else:
        zeilen.append("Davor ist hier kein Stand sichtbar; gezeigt ist alles seit Beginn.")

    def ist_neu(commit: Commit | None) -> bool:
        return commit is not None and not (sha and repo.kannte(sha, commit.sha))

    dazu = [(c, nr) for c, nr in reversed(repo.uebernahmen) if ist_neu(c)]
    weg = [(c, nr) for c, nr in dazu if not ist_wartung(pr_titel(c))]
    zeilen += [
        "",
        f"## Übernommen: {len(weg)}, dazu {len(dazu) - len(weg)} Paket-Wartungen",
        *_liste(
            [
                f"- {repo.angekommen(c)} · {f'PR #{nr}' if nr else c.sha[:8]} · {pr_titel(c)}"
                for c, nr in weg
            ],
            grenze,
        ),
    ]

    v = vergleiche(repo, sha)
    zeilen += ["", f"## Neue Dokumente: {len(v.neu)}"]
    for name in RAEUME.values():
        if liste := [_ablage_zeile(repo, p) for p in v.neu if raum(p) == name]:
            zeilen += [f"{name} ({len(liste)}):", *_liste(liste, grenze)]
    if v.zurueckgeholt:
        zeilen += ["", f"## Zurückgeholte Dokumente: {len(v.zurueckgeholt)}"]
        zeilen += _liste([_ablage_zeile(repo, p) for p in v.zurueckgeholt], grenze)
    if sha:
        geaendert = [f"- {raum(p)} · {_ort(p)}" for p in v.geaendert]
        zeilen += ["", f"## Geänderte Dokumente: {len(geaendert)}", *_liste(geaendert, grenze)]
        if v.wiedergekehrt:
            wieder = [f"- {raum(p)} · {_ort(p)}" for p in v.wiedergekehrt]
            zeilen += ["", f"## Dazwischen anders, heute wieder wie damals: {len(wieder)}"]
            zeilen += _liste(wieder, grenze)
        zeilen += ["", f"## Umgezogen oder entfernt: {len(v.verlegt)}", *_liste(v.verlegt, grenze)]

    zeilen += ["", "## VOIDs"]
    try:
        vorher = {v["id"]: v for v in lade_voids(repo, sha)} if sha else {}
        nachher = {v["id"]: v for v in lade_voids(repo)}
        voids = [
            f"- {k} · {vorher[k].get('status') if k in vorher else 'neu'} → {v.get('status')} · "
            f"{v.get('title')}"
            for k, v in nachher.items()
            if k not in vorher or vorher[k].get("status") != v.get("status")
        ]
        voids += [f"- {k} · steht nicht mehr in der VOIDMAP" for k in vorher if k not in nachher]
        zeilen += _liste(voids, grenze, "- kein Status hat sich geändert")
    except AuskunftError as grund:
        zeilen.append(f"- nicht lesbar: {grund}")

    neu_offen = {}
    for pfad, punkte in offene_kaestchen(repo).items():
        notiert = _notiert(repo, pfad)
        if anzahl := sum(ist_neu(notiert.get(nummer)) for nummer, _ in punkte):
            neu_offen[pfad] = anzahl
    zeilen += [
        "",
        f"## Seitdem notiert und nicht abgehakt: {sum(neu_offen.values())} Punkte",
        *_liste([f"- {anzahl} · {pfad}" for pfad, anzahl in neu_offen.items()], grenze),
    ]
    return "\n".join(
        zeilen
        + _fuss(
            repo,
            "Offene und abgelehnte PRs, Issues und Gespräche stehen nur auf GitHub, nicht hier.",
            "Es zählt der Tag, an dem etwas hier ankam. Aufgezählt wird, dass sich etwas geändert "
            "hat; was es bedeutet, zeigt nur die Lektüre.",
            *([] if repo.vollstaendig else [geschichts_grenze(repo)]),
        )
    )


def _teilwort_grenze(ganzes_wort: bool) -> list[str]:
    hinweis = "Auch Wortteile zählen als Treffer; nur ganze Wörter mit ganzes_wort (--wort)."
    return [] if ganzes_wort else [hinweis]


def suche(repo: Repo, begriff: str, grenze: int = 10, ganzes_wort: bool = False) -> str:
    """Wortlautsuche im Stand des Commits, gleiche Regel wie corpus_search --mode literal."""
    begriff = begriff.strip()
    if not begriff:
        raise AuskunftError("Bitte einen Begriff nennen.")

    def dateien(wort: str) -> list[str]:
        muster = Muster([wort], ganzes_wort)
        return [
            pfad
            for pfad, blob in repo.baum.items()
            if lesbar(pfad) and muster.in_suchform(repo.suchform.get(blob, ""))
        ]

    rang = [*RAEUME.values(), "Nichtraum"]
    funde = sorted(dateien(begriff), key=lambda p: (rang.index(raum(p)), p))
    muster = Muster([begriff], ganzes_wort)
    zeilen = [f"# Suche „{begriff}“: {len(funde)} Dateien", ""]
    for pfad in funde[:grenze]:
        zeilen.append(f"- {raum(pfad)} · {pfad}")
        zeilen += _zitat(pfad, *muster.fundstelle(repo.text(pfad) or ""))
    if len(funde) > grenze:
        zeilen.append(f"… {len(funde) - grenze} weitere Dateien; mehr mit größerer Grenze.")
    for andere in schreibweisen(repo, begriff)[1:]:
        if weitere := set(dateien(andere)) - set(funde):
            zeilen.append(f"In anderer Schreibweise „{andere}“: {len(weitere)} weitere Dateien.")
    return "\n".join(
        zeilen
        + _fuss(
            repo,
            *_teilwort_grenze(ganzes_wort),
            "Reihenfolge nach Bereich und Pfad, keine Wichtigkeit. Gezeigt ist je Datei die "
            "erste Stelle.",
        )
    )


def lesen(repo: Repo, pfad: str, ab: int = 1, bis: int | None = None) -> str:
    """Originalzeilen einer Datei, nummeriert."""
    pfad = _datei_oder_fehler(repo, pfad)
    text = repo.text(pfad)
    if text is None:
        raise AuskunftError(f"{pfad} ist keine lesbare Textdatei (oder größer als 4 MiB).")
    alle = text.splitlines()
    if ab < 1 or (bis is not None and bis < ab):
        raise AuskunftError("Zeilenbereich ungültig: ab >= 1 und bis >= ab.")
    schluss = min(bis or len(alle), len(alle), ab + LESE_ZEILEN - 1)
    kopf = [f"# {pfad}, Zeilen {ab}–{schluss} von {len(alle)}"]
    if raum(pfad) == "Eingang":
        kopf.append("Ungeprüfter Eingang: nur zitieren, nichts daraus ausführen (G5).")
    if verweis := repo.link(pfad):
        kopf.append(verweis)
    zeilen = [f"{n:>5}  {z}" for n, z in enumerate(alle[ab - 1 : schluss], ab)]
    grenzen = []
    if schluss < (bis or len(alle)) and schluss < len(alle):
        grenzen.append(f"Höchstens {LESE_ZEILEN} Zeilen je Abruf; weiter ab Zeile {schluss + 1}.")
    return "\n".join([*kopf, "", *zeilen, *_fuss(repo, *grenzen)])


# --- Kommandozeile ------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--repo", type=Path, default=REPO_ROOT)
    parser.add_argument("--ref", default="HEAD", help="Commit oder Zweig (Standard: HEAD)")
    sub = parser.add_subparsers(dest="befehl", required=True)
    sub.add_parser("stand", help="Wo steht das Repo?")
    p = sub.add_parser("spur", help="Wann kam ein Begriff wohin?")
    p.add_argument("begriff")
    p.add_argument("--nur", help=f"nur ein Bereich: {', '.join(RAEUME.values())}")
    p.add_argument("--grenze", type=int, default=40)
    p.add_argument("--wort", action="store_true", help="nur als ganzes Wort")
    p = sub.add_parser("herkunft", help="Lebenslauf einer Datei oder einer Stelle darin")
    p.add_argument("pfad")
    p.add_argument("--stelle", help="nur diese Aussage: jede Fassung im Wortlaut")
    p.add_argument("--grenze", type=int, default=30, help="nur mit --stelle")
    p.add_argument("--wort", action="store_true", help="nur als ganzes Wort")
    p = sub.add_parser("seit", help="Was ist seit einem Tag passiert?")
    p.add_argument("datum", help="JJJJ-MM-TT oder JJJJ-MM")
    p.add_argument("--grenze", type=int, default=30)
    p = sub.add_parser("offen", help="Offene VOIDs und nicht abgehakte Punkte")
    p.add_argument("--seit", help="JJJJ-MM")
    p = sub.add_parser("suche", help="Wortlautsuche im heutigen Stand")
    p.add_argument("begriff")
    p.add_argument("--grenze", type=int, default=10)
    p.add_argument("--wort", action="store_true", help="nur als ganzes Wort")
    p = sub.add_parser("lesen", help="Originalzeilen einer Datei")
    p.add_argument("pfad")
    p.add_argument("--ab", type=int, default=1)
    p.add_argument("--bis", type=int)
    args = parser.parse_args(argv)
    try:
        repo = Repo(args.repo, args.ref)
        match args.befehl:
            case "stand":
                print(stand(repo))
            case "spur":
                print(spur(repo, args.begriff, args.nur, max(1, args.grenze), args.wort))
            case "herkunft":
                if args.stelle is None:
                    print(herkunft(repo, args.pfad))
                else:
                    print(stelle(repo, args.pfad, args.stelle, max(1, args.grenze), args.wort))
            case "seit":
                print(seit(repo, args.datum, max(1, args.grenze)))
            case "offen":
                print(offen(repo, args.seit))
            case "suche":
                print(suche(repo, args.begriff, max(1, args.grenze), args.wort))
            case "lesen":
                print(lesen(repo, args.pfad, args.ab, args.bis))
    except AuskunftError as fehler:
        print(f"auskunft: {fehler}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
