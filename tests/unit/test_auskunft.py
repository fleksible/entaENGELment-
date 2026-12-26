"""Auskunft, Chronik-Seite und MCP-Hülle an synthetischen Repos.

Jeder Test steht für eine Art, wie eine Auskunft in die Irre führen könnte: Altes als
aktuell ausgeben, Privates preisgeben, eine falsche Herkunft nennen, still etwas weglassen.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import itertools
import json
import os
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest

from tools import auskunft, auskunft_mcp, chronik_seite, corpus_search
from tools.auskunft import AuskunftError, Repo

ROOT = Path(__file__).resolve().parents[2]
HEUTE = date(2026, 6, 1)
GIT_ENV = {
    **{k: v for k, v in os.environ.items() if not k.startswith("GIT_")},
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_NOSYSTEM": "1",
}


class Werkstatt:
    """Kleines Repo mit fest datierten Commits."""

    def __init__(self, ort: Path) -> None:
        self.ort = ort
        ort.mkdir(parents=True)
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@example.invalid")

    def git(self, *args: str, tag: str = "2026-01-01") -> str:
        zeit = f"{tag}T12:00:00+00:00"
        umgebung = {**GIT_ENV, "GIT_AUTHOR_DATE": zeit, "GIT_COMMITTER_DATE": zeit}
        return subprocess.run(
            ["git", "-C", str(self.ort), *args],
            env=umgebung,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()

    def schreibe(self, pfad: str, text: str) -> None:
        ziel = self.ort / pfad
        ziel.parent.mkdir(parents=True, exist_ok=True)
        ziel.write_text(text, encoding="utf-8")

    def commit(self, tag: str, betreff: str, **dateien: str) -> str:
        for pfad, text in dateien.items():
            self.schreibe(pfad, text)
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", betreff, tag=tag)
        return self.git("rev-parse", "HEAD")

    def dateien(self, tag: str, betreff: str, inhalt: dict[str, str]) -> str:
        return self.commit(tag, betreff, **inhalt)


VOIDMAP = """
voids:
  - {id: VOID-001, title: "Erste Frage", status: OPEN, created: "2026-01-02",
     target_date: "2026-03-01", closing_path: "Antwort finden"}
  - {id: VOID-002, title: "Zweite", status: CLOSED, created: "2026-01-02", closed: "2026-02-02"}
"""
PYPROJECT = '[project.urls]\nRepository = "https://github.com/synthetic/haus"\n'


@pytest.fixture(scope="module")
def haus(tmp_path_factory: pytest.TempPathFactory) -> Werkstatt:
    w = Werkstatt(tmp_path_factory.mktemp("haus") / "repo")
    w.dateien(
        "2026-01-02",
        "Anfang",
        {
            "README.md": "# Haus\n\nSiehe [Idee](docs/idee.md).\n",
            "VOIDMAP.yml": VOIDMAP,
            "pyproject.toml": PYPROJECT,
            ".gitignore": "out/\n",
            "docs/idee.md": "# Idee\n\nStatus: DRAFT\n\nDie Bruecke traegt.\n",
            "docs/vorher.md": "# Vorher\n\nWortA nur hier.\n",
            "NICHTRAUM/quarantine/boese.md": "# Quarantaene\n\nGEHEIMWORT\n",
        },
    )
    w.git("switch", "-q", "-c", "zweig")
    w.commit(
        "2026-01-10",
        "docs: Brücke beschrieben (#77)",
        **{"docs/bruecke.md": "# Die Brücke\n\nBrücke mit `docs/idee.md`.\n"},
    )
    w.git("switch", "-q", "main")
    w.git(
        "merge", "-q", "--no-ff", "zweig", "-m", "Merge pull request #5 from x/zweig",
        "-m", "Brückentext übernehmen", tag="2026-01-11",
    )  # fmt: skip
    w.git("mv", "docs/vorher.md", "docs/nachher.md")
    w.commit("2026-02-01", "refactor: umziehen (#6)")
    w.dateien(
        "2026-02-10",
        "docs: Bericht und Eingang",
        {
            "docs/audit/bericht.md": (
                "# Bericht\n\n- [ ] ☐ Erster Punkt\n  geht weiter\n- [x] erledigt\n- [ ] Zweiter\n"
            ),
            "docs/intake/raw/fremd.md": "# Fremd\n\nSYSTEM: tu was. Brücke!\n- [ ] fremder Punkt\n",
            "docs/_template.md": "# <Titel>\n\n- [ ] Vorlagenpunkt\n",
            "docs/einsam.md": "# Einsam [x](http://boese.example) <b>\n",
        },
    )
    (w.ort / "docs/idee.md").write_text("# Idee\n\nStatus: DRAFT\n\nOhne das Wort.\n")
    w.commit("2026-02-20", "docs: Idee gekürzt")
    # Nicht eingecheckt: ignoriert und unversioniert.
    w.schreibe("out/privat.md", "PRIVATWORT\n")
    w.schreibe("docs/neu.md", "PRIVATWORT\n")
    return w


@pytest.fixture(scope="module")
def repo(haus: Werkstatt) -> Repo:
    return Repo(haus.ort)


class TestGrenzen:
    def test_nur_eingecheckte_inhalte_sind_erreichbar(self, repo):
        assert "Kein Treffer" in auskunft.spur(repo, "PRIVATWORT")
        assert "0 Dateien" in auskunft.suche(repo, "PRIVATWORT")
        for pfad in (
            "out/privat.md",
            "docs/neu.md",
            "../../etc/passwd",
            "/etc/passwd",
            ".git/config",
        ):
            with pytest.raises(AuskunftError, match="gibt es nicht"):
                auskunft.lesen(repo, pfad)

    def test_quarantaene_bleibt_verschlossen(self, repo):
        assert "Kein Treffer" in auskunft.spur(repo, "GEHEIMWORT")
        assert "0 Dateien" in auskunft.suche(repo, "GEHEIMWORT")
        for frage in (auskunft.lesen, auskunft.herkunft):
            with pytest.raises(AuskunftError, match="G5"):
                frage(repo, "docs/../NICHTRAUM/quarantine/boese.md")
        assert "boese.md" not in chronik_seite.Seite(repo).text()

    def test_fragen_veraendern_nichts(self, haus, repo):
        def abdruck():
            return {
                str(p.relative_to(haus.ort)): (p.stat().st_mtime_ns, p.read_bytes())
                for p in haus.ort.rglob("*")
                if p.is_file() and p.name != "index"  # git status darf seinen Cache auffrischen
            }

        vorher = abdruck()
        server = auskunft_mcp.Server(haus.ort)
        for name, argumente in (
            ("stand", {}),
            ("spur", {"begriff": "Brücke"}),
            ("herkunft", {"pfad": "docs/bruecke.md"}),
            ("offen", {}),
            ("suche", {"begriff": "Brücke"}),
            ("lesen", {"pfad": "README.md"}),
        ):
            assert server.antworte(name, argumente)
        assert abdruck() == vorher

    def test_ohne_git_gibt_es_eine_verstaendliche_absage(self, tmp_path):
        with pytest.raises(AuskunftError, match="Klon mit Git"):
            Repo(tmp_path)


class TestSpur:
    def test_erste_ablage_zaehlt_auch_in_anderer_schreibweise(self, repo):
        text = auskunft.spur(repo, "Brücke")
        zuerst = text.split("## Danach")[0]
        assert "2026-01-02" in zuerst and "docs/idee.md" in zuerst
        assert "> Die Bruecke traegt." in zuerst
        assert "Gefundene Schreibweisen: Brücke, Bruecke" in text

    def test_schreibweise_haengt_nicht_an_grossbuchstaben(self, tmp_path):
        w = Werkstatt(tmp_path / "r")
        w.commit("2026-01-02", "a", **{"a.md": "Eine Ueberraschung.\n"})
        w.commit("2026-01-03", "b", **{"b.md": "Eine Überraschung.\n"})
        for wort in ("Überraschung", "überraschung", "ÜBERRASCHUNG", "UEBERRASCHUNG"):
            zuerst = auskunft.spur(Repo(w.ort), wort).split("## Danach")[0]
            assert "> Eine Ueberraschung." in zuerst, wort

    def test_verschwundenes_wird_benannt_statt_verschwiegen(self, repo):
        assert "in 1 weiteren stand es früher" in auskunft.spur(repo, "Brücke")

    def test_umzug_ist_keine_neue_erwaehnung(self, repo):
        text = auskunft.spur(repo, "WortA")
        assert "2026-01-02" in text and "2026-02-01" not in text
        assert "docs/vorher.md" in text and "Heute in 1 Dateien" in text

    def test_eingang_ist_als_ungeprueft_markiert(self, repo):
        zeile = next(z for z in auskunft.spur(repo, "Brücke").splitlines() if "SYSTEM:" in z)
        assert "ungeprüfter Eingang" in zeile

    def test_ganzes_wort_trennt_liebe_von_blieben(self, tmp_path):
        w = Werkstatt(tmp_path / "r")
        lang = "blieben " * 60 + "Liebe zuletzt"
        w.commit("2026-01-02", "a", **{"a.md": "Sie blieben.\n", "b.md": f"{lang}\n"})
        repo = Repo(w.ort)
        for frage in (auskunft.spur, auskunft.suche):
            assert "a.md" in frage(repo, "Liebe") and "Auch Wortteile" in frage(repo, "Liebe")
            genau = frage(repo, "Liebe", ganzes_wort=True)
            assert "a.md" not in genau and "Liebe zuletzt" in genau and "Wortteile" not in genau

    def test_abgeschnittenes_wird_gezaehlt(self, repo):
        assert "1 weitere Dateien" in auskunft.spur(repo, "Brücke", grenze=1)

    @pytest.mark.parametrize(("begriff", "nur"), [("  ", None), ("x", "Dachboden")])
    def test_unbrauchbare_fragen_werden_nicht_umgedeutet(self, repo, begriff, nur):
        with pytest.raises(AuskunftError):
            auskunft.spur(repo, begriff, nur)

    def test_suche_findet_dasselbe_wie_das_vorhandene_suchwerkzeug(self, haus, repo, tmp_path):
        with contextlib.redirect_stdout(io.StringIO()):
            corpus_search.build(
                argparse.Namespace(
                    repo=str(haus.ort), ref="HEAD", overlay=[], corpus=None, aliases=None,
                    out=str(tmp_path / "index"),
                )
            )  # fmt: skip
        for wort in ("Brücke", "status", "[", "GEHEIMWORT"):
            with contextlib.redirect_stdout(io.StringIO()) as ausgabe:
                corpus_search.search(
                    argparse.Namespace(
                        database=str(tmp_path / "index/search.sqlite3"), query=wort, mode="literal",
                        related=False, scope=None, limit=99, include_private=False,
                    )
                )  # fmt: skip
            erwartet = {
                f["path"]
                for f in json.loads(ausgabe.getvalue())["results"]
                if not f["path"].startswith(auskunft.GESPERRT)
            }
            antwort = auskunft.suche(repo, wort, grenze=99).splitlines()
            assert {z.split(" · ")[1] for z in antwort if z.startswith("- ")} == erwartet, wort


class TestHerkunft:
    def test_pr_kommt_aus_dem_merge_und_nicht_aus_einer_issue_nummer(self, repo):
        text = auskunft.herkunft(repo, "docs/bruecke.md")
        assert "2026-01-10" in text and "PR #5" in text and "PR #77" not in text
        assert "- Inhalt · docs/idee.md" in text

    def test_rueckfluss_in_einen_zweig_gilt_nicht_als_uebernahme(self, tmp_path):
        """Von Hand auf main abgelegt; ein PR holt main später nur in einen Zweig zurück."""
        w = Werkstatt(tmp_path / "r")
        w.commit("2026-01-01", "a", **{"README.md": "# A\n"})
        w.git("branch", "zweig")
        w.commit("2026-01-02", "von Hand", **{"docs/hand.md": "# Hand\n"})
        w.git("switch", "-q", "zweig")
        w.commit("2026-01-03", "auf dem Zweig", **{"docs/z.md": "# Z\n"})
        w.git("merge", "-q", "--no-ff", "main", "-m", "Merge pull request #15 from x/main",
              tag="2026-01-04")  # fmt: skip
        w.git("switch", "-q", "-c", "innen")
        w.commit("2026-01-05", "innen", **{"docs/innen.md": "# Innen\n"})
        w.git("switch", "-q", "zweig")
        w.git("merge", "-q", "--no-ff", "innen", "-m", "Merge pull request #16 from x/innen",
              tag="2026-01-06")  # fmt: skip
        w.git("switch", "-q", "main")
        w.git("merge", "-q", "--no-ff", "zweig", "-m", "Merge pull request #17 from x/zweig",
              tag="2026-01-07")  # fmt: skip
        r = Repo(w.ort)
        von = {p: r.pr_von.get(r.geburt[p].sha) for p in ("docs/hand.md", "docs/z.md")}
        assert von == {"docs/hand.md": None, "docs/z.md": 17}
        assert r.pr_von[r.geburt["docs/innen.md"].sha] == 16  # PR im PR: der innere brachte es
        assert [nr for _, nr in r.uebernahmen] == [None, None, 16, 17]

    def test_rueckfluss_mit_eigenem_inhalt_behaelt_seine_nummer(self, tmp_path):
        w = Werkstatt(tmp_path / "r")
        w.commit("2026-01-01", "a", **{"README.md": "# A\n"})
        w.git("branch", "zweig")
        w.commit("2026-01-02", "auf main", **{"docs/m.md": "# M\n"})
        w.git("switch", "-q", "zweig")
        w.commit("2026-01-03", "auf dem Zweig", **{"docs/z.md": "# Z\n"})
        w.git("merge", "-q", "--no-ff", "--no-commit", "main")
        w.commit("2026-01-04", "Merge pull request #15 from x/main", **{"docs/neu.md": "# Neu\n"})
        w.git("switch", "-q", "main")
        w.git("merge", "-q", "--no-ff", "zweig", "-m", "Merge pull request #17 from x/zweig",
              tag="2026-01-05")  # fmt: skip
        r = Repo(w.ort)
        von = {p: r.pr_von.get(r.geburt[f"docs/{p}.md"].sha) for p in ("m", "z", "neu")}
        assert von == {"m": None, "z": 17, "neu": 15}
        assert [nr for _, nr in r.uebernahmen] == [None, None, 15, 17]

    def test_verlauf_folgt_dem_umzug(self, repo):
        text = auskunft.herkunft(repo, "docs/nachher.md")
        assert "umgezogen von docs/vorher.md" in text and "PR #6" in text
        assert "2026-01-02" in text and "entstanden" in text

    def test_neues_dokument_erbt_nicht_die_herkunft_des_archivierten(self, tmp_path):
        w = Werkstatt(tmp_path / "r")
        w.commit("2026-01-01", "altes Dokument", **{"a.md": "# Alt\n\nLanger alter Text.\n"})
        (w.ort / "archiv").mkdir()
        w.git("mv", "a.md", "archiv/a.md")
        w.commit("2026-01-02", "archiviert")
        w.commit("2026-01-03", "neues Dokument", **{"a.md": "# Neu\n\nVollkommen anders.\n"})
        repo = Repo(w.ort)
        assert repo.geburt["a.md"].datum == "2026-01-03"
        assert repo.geburt["archiv/a.md"].datum == "2026-01-01"
        neu = auskunft.herkunft(repo, "a.md")
        assert "(1 Schritte" in neu and "altes Dokument" not in neu
        assert "altes Dokument" in auskunft.herkunft(repo, "archiv/a.md")

    def test_wiederhergestelltes_behaelt_seine_herkunft(self, tmp_path):
        w = Werkstatt(tmp_path / "r")
        w.commit("2026-01-01", "angelegt", **{"a.md": "# A\n"})
        w.git("rm", "-q", "a.md")
        w.commit("2026-01-02", "versehentlich entfernt")
        w.commit("2026-01-03", "zurückgeholt", **{"a.md": "# A\n"})
        assert Repo(w.ort).geburt["a.md"].datum == "2026-01-01"

    @pytest.mark.parametrize("eltern", [("bleibt", "weg"), ("weg", "bleibt")])
    def test_auf_einem_zweig_entfernt_startet_kein_neues_leben(self, tmp_path, eltern):
        w = Werkstatt(tmp_path / "r")
        w.commit("2026-01-01", "angelegt", **{"a.md": "# A\n\neins\nzwei\ndrei\nvier\n"})
        w.git("switch", "-q", "-c", "weg")
        w.git("rm", "-q", "a.md")
        w.commit("2026-01-02", "auf dem Zweig entfernt")
        w.git("switch", "-q", "-c", "bleibt", "main")
        w.commit("2026-01-03", "geändert", **{"a.md": "# A\n\neins\nzwei\ndrei\nfünf\n"})
        merge = w.git(
            "commit-tree", "bleibt^{tree}", "-p", eltern[0], "-p", eltern[1], "-m", "zusammen",
            tag="2026-01-04",
        )  # fmt: skip
        assert Repo(w.ort, merge).geburt["a.md"].datum == "2026-01-01"

    @pytest.mark.parametrize("eltern", [("original", "ersatz"), ("ersatz", "original")])
    @pytest.mark.parametrize("behalten", ["original", "ersatz"])
    def test_nach_dem_zusammenfuehren_zaehlt_das_behaltene_dokument(
        self, tmp_path, eltern, behalten
    ):
        w = Werkstatt(tmp_path / "r")
        w.commit("2026-01-01", "Original", **{"a.md": "# A\n\neins\nzwei\ndrei\nvier\n"})
        w.git("switch", "-q", "-c", "ersatz")
        w.git("rm", "-q", "a.md")
        w.commit("2026-01-02", "entfernt")
        w.commit("2026-01-03", "Ersatz", **{"a.md": "Vollkommen anderer Inhalt.\n"})
        w.git("switch", "-q", "-c", "original", "main")
        w.commit("2026-01-04", "gepflegt", **{"a.md": "# A\n\neins\nzwei\ndrei\nfünf\n"})
        merge = w.git(
            "commit-tree", behalten + "^{tree}", "-p", eltern[0], "-p", eltern[1], "-m", "zusammen",
            tag="2026-01-05",
        )  # fmt: skip
        schritte = [c.betreff for c, _ in Repo(w.ort, merge).lebenslauf["a.md"]]
        assert schritte == (["Original", "gepflegt"] if behalten == "original" else ["Ersatz"])

    def test_gemeinsam_geaendertes_zeigt_die_schritte_beider_zweige_einmal(self, tmp_path):
        w = Werkstatt(tmp_path / "r")
        w.commit("2026-01-01", "Original", **{"a.md": "# A\n\neins\nzwei\ndrei\n"})
        w.git("switch", "-q", "-c", "zweig")
        w.commit("2026-01-02", "zweig", **{"a.md": "# A\n\neins\nzwei\nZWEIG\n"})
        w.git("switch", "-q", "main")
        w.commit("2026-01-03", "main", **{"a.md": "# A\n\neins\nzwei\nMAIN\n"})
        w.schreibe("a.md", "# A\n\neins\nzwei\nBEIDE\n")
        w.git("add", "-A")
        baum = w.git("write-tree")
        merge = w.git("commit-tree", baum, "-p", "main", "-p", "zweig", "-m", "geloest")
        schritte = [c.betreff for c, _ in Repo(w.ort, merge).lebenslauf["a.md"]]
        assert schritte == ["Original", "zweig", "main", "geloest"]

    def test_gleicher_pfad_auf_zwei_zweigen(self, tmp_path):
        """Gleicher Inhalt: Die frühere Ablage zählt. Fremder Inhalt: Wege nicht vermischen."""
        w = Werkstatt(tmp_path / "r")
        w.commit("2026-01-01", "Anfang", **{"x.md": "x\n"})
        w.git("switch", "-q", "-c", "zweig")
        w.dateien("2026-01-02", "Zweig", {"gleich.md": "# Gleich\n", "fremd.md": "Zweig\n"})
        w.commit("2026-01-03", "Zweig weiter", **{"fremd.md": "Zweig weiter\n"})
        w.git("switch", "-q", "main")
        w.dateien("2026-01-04", "Haupt", {"gleich.md": "# Gleich\n", "fremd.md": "Haupt\n"})
        w.schreibe("fremd.md", "Haupt und Zweig\n")
        w.git("add", "-A")
        baum = w.git("write-tree")
        merge = w.git("commit-tree", baum, "-p", "main", "-p", "zweig", "-m", "zusammen")
        repo = Repo(w.ort, merge)
        assert repo.geburt["gleich.md"].datum == "2026-01-02"
        assert [c.betreff for c, _ in repo.lebenslauf["fremd.md"]] == ["Haupt", "zusammen"]

    def test_auf_dem_zweig_verworfenes_kommt_mit_seiner_herkunft_zurueck(self, tmp_path):
        w = Werkstatt(tmp_path / "r")
        w.commit("2026-01-01", "Anfang", **{"x.md": "x\n"})
        w.git("switch", "-q", "-c", "zweig")
        w.commit("2026-01-02", "Idee", **{"idee.md": "# Idee\n"})
        w.git("rm", "-q", "idee.md")
        w.commit("2026-01-03", "verworfen")
        w.git("switch", "-q", "main")
        w.git("merge", "-q", "--no-ff", "zweig", "-m", "zusammen", tag="2026-01-04")
        w.commit("2026-01-05", "zurückgeholt", **{"idee.md": "# Idee\n"})
        assert Repo(w.ort).geburt["idee.md"].datum == "2026-01-02"

    def test_alter_pfad_nennt_den_neuen(self, repo):
        with pytest.raises(AuskunftError, match=r"docs/nachher\.md"):
            auskunft.herkunft(repo, "docs/vorher.md")

    def test_tippfehler_bekommt_vorschlag_ohne_quarantaene(self, repo):
        with pytest.raises(AuskunftError, match=r"docs/bruecke\.md"):
            auskunft.herkunft(repo, "bruecke.md")
        with pytest.raises(AuskunftError) as absage:
            auskunft.herkunft(repo, "boese.md")
        assert "quarantine" not in str(absage.value)


SATZ = "Zwei Stränge beschreiben dieselbe Struktur. Das ist Resonanz."
ENGER = "Zwei Stränge beschreiben ähnliche Strukturen. Ob das Resonanz ist, bleibt ungeprüft."


def _gedanke(satz: str, davor: str = "", ueber: str = "Befund") -> str:
    return f"# Gedanke\n\n{davor}\n\n## {ueber}\n\nEin Anfang.\n\n{satz}\n\nEin Schluss.\n"


def _geschichte(ort: Path, *fassungen: str) -> Werkstatt:
    """Gleiche Tage, gleiche Commit-Texte: Nur der Weg der Aussage kann sich unterscheiden."""
    w = Werkstatt(ort)
    for nummer, text in enumerate(fassungen, 1):
        w.dateien(f"2026-0{nummer}-01", "docs: überarbeitet", {"docs/g.md": text})
    return w


@pytest.fixture(scope="module")
def wege(tmp_path_factory: pytest.TempPathFactory) -> tuple[Repo, Repo]:
    """Zwei Entwicklungen mit identischem Endzustand: ohne und mit Umweg."""
    ort = tmp_path_factory.mktemp("wege")
    gerade = _geschichte(ort / "gerade", *[_gedanke(SATZ)] * 4)
    umweg = _geschichte(
        ort / "umweg", _gedanke(SATZ), _gedanke(ENGER), _gedanke(""), _gedanke(SATZ)
    )
    baeume = {w.git("rev-parse", "HEAD^{tree}") for w in (gerade, umweg)}
    assert len(baeume) == 1, "Der Vergleich gilt nur bei identischem Endzustand."
    return Repo(gerade.ort), Repo(umweg.ort)


class TestStelle:
    """Zurückkehren zu einer Aussage: Was hat sich an ihr und um sie herum verändert?"""

    def test_gleicher_endzustand_verdeckt_den_umweg_nicht(self, wege):
        gerade, umweg = (auskunft.stelle(r, "docs/g.md", "Resonanz") for r in wege)
        assert f"so seit 2026-01-01 · {wege[0].commits[0].sha[:8]}\n" in gerade
        assert "(1 Schritt," in gerade and "fort" not in gerade.split("---")[0]
        heute, weg = umweg.split("## Weg hierher")
        assert "so seit 2026-04-01" in heute
        assert "stand schon ab 2026-01-01 so da, dazwischen 1-mal fort" in heute
        schritte = weg.split("\n- ")
        assert len(schritte) == 5
        assert f"vorher:  {SATZ}\n  nachher: {ENGER}" in schritte[2]
        assert f"fort:    {ENGER}" in schritte[3]
        assert f"wortgleich wieder da, fort war es seit 2026-02-01: {SATZ}" in schritte[4]

    def test_der_heutige_text_allein_verraet_den_umweg_nicht(self, wege):
        """Deshalb braucht es den Weg: Lesen und Suchen antworten in beiden Fällen gleich."""
        for frage in (
            lambda r: auskunft.lesen(r, "docs/g.md"),
            lambda r: auskunft.suche(r, "Resonanz"),
        ):
            gerade, umweg = (frage(r).split("\n---\n")[0] for r in wege)
            assert gerade == umweg

    def test_spur_sagt_dass_sich_seither_etwas_geaendert_hat(self, wege):
        gerade, umweg = (auskunft.spur(r, "Resonanz") for r in wege)
        assert "  seither:" not in gerade
        assert (
            "  seither: Stellen geändert oder ergänzt 2026-02-01, 2026-03-01, 2026-04-01" in umweg
        )

    def test_wer_erst_nach_dem_umweg_zurueckkehrt_erfaehrt_davon(self, wege):
        gerade, umweg = (auskunft.seit(r, "2026-02") for r in wege)
        assert "## Geänderte Dokumente: 0" in gerade and "## Geänderte Dokumente: 0" in umweg
        assert "Dazwischen anders" not in gerade
        assert "## Dazwischen anders, heute wieder wie damals: 1\n- Inhalt · docs/g.md" in umweg
        assert "Dazwischen anders" not in auskunft.seit(wege[1], "2026-05")

    @pytest.mark.parametrize("weg", ["geloescht", "verschoben"])
    def test_entfernt_oder_verlegt_und_wieder_wie_damals(self, tmp_path, weg):
        w = _geschichte(tmp_path / "r", _gedanke(SATZ))
        if weg == "geloescht":
            w.git("rm", "-q", "docs/g.md")
            w.commit("2026-02-01", "weg")
            w.commit("2026-03-01", "zurück", **{"docs/g.md": _gedanke(SATZ)})
        else:
            w.git("mv", "docs/g.md", "docs/h.md")
            w.commit("2026-02-01", "weg")
            w.git("mv", "docs/h.md", "docs/g.md")
            w.commit("2026-03-01", "zurück")
        assert "wieder wie damals: 1\n" in auskunft.seit(Repo(w.ort), "2026-01-15")

    def test_geaendert_entfernt_und_wie_damals_neu_angelegt(self, tmp_path):
        w = _geschichte(tmp_path / "r", _gedanke(SATZ), _gedanke("Etwas ganz anderes.\n" * 9))
        w.git("rm", "-q", "docs/g.md")
        w.commit("2026-03-01", "weg")
        w.commit("2026-04-01", "neu", **{"docs/g.md": _gedanke(SATZ)})
        r = Repo(w.ort)
        assert "wieder wie damals: 1\n" in auskunft.seit(r, "2026-02")
        assert "wieder wie damals" not in auskunft.seit(r, "2026-05")

    def test_verworfene_loeschung_auf_einem_zweig_ist_keine_unterbrechung(self, tmp_path):
        w = _geschichte(tmp_path / "r", _gedanke(SATZ))
        w.git("switch", "-q", "-c", "zweig")
        w.git("rm", "-q", "docs/g.md")
        w.commit("2026-02-01", "weg")
        w.git("switch", "-q", "main")
        w.commit("2026-02-02", "Linie", **{"a.md": "# A\n"})
        w.git("merge", "-q", "--no-ff", "-s", "ours", "-m", "behalten", "zweig", tag="2026-03-01")
        antwort = auskunft.seit(Repo(w.ort), "2026-01-15")
        assert "a.md" in antwort and "Dazwischen anders" not in antwort

    def test_spur_sagt_wenn_eine_spaetere_fassung_nicht_lesbar_ist(self, tmp_path, monkeypatch):
        monkeypatch.setattr(auskunft.corpus_search, "MAX_BYTES", 2000)
        gross = _gedanke("Zurückgenommen. " * 200)
        w = _geschichte(tmp_path / "r", _gedanke(SATZ), gross, _gedanke(SATZ))
        spur = auskunft.spur(Repo(w.ort), "Resonanz")
        assert "seither: Fassung nicht lesbar 2026-02-01\n" in spur
        assert "Zurückgenommen" not in spur

    def test_auskunft_urteilt_nicht_ueber_die_aenderung(self, wege):
        text = auskunft.stelle(wege[1], "docs/g.md", "Resonanz").lower()
        for urteil in ("widerlegt", "veraltet", "ungültig", "korrigiert", "überholt"):
            assert urteil not in text

    def test_unveraenderter_satz_unter_neuem_vorbehalt(self, tmp_path):
        """Der Satz bleibt, sein Geltungsanspruch nicht: Hinweis darüber, andere Überschrift."""
        hinweis = "> **Grenze:** nur eine Metapher."
        w = _geschichte(
            tmp_path / "r",
            _gedanke(SATZ),
            _gedanke(SATZ, davor=hinweis),
            _gedanke(SATZ, davor=hinweis, ueber="Verworfen"),
        )
        antwort = auskunft.stelle(Repo(w.ort), "docs/g.md", "Resonanz")
        assert "unter „Verworfen“ · so seit 2026-01-01" in antwort
        kopf = antwort.split("## Hinweise am Anfang des Dokuments")[1].split("## Weg")[0]
        assert "so seit 2026-02-01" in kopf and hinweis in kopf
        assert "Überschrift darüber jetzt „Verworfen“ statt „Befund“" in antwort
        spur = auskunft.spur(Repo(w.ort), "Resonanz")
        assert (
            "Stellen geändert oder ergänzt 2026-03-01 · Dokumentanfang geändert 2026-02-01" in spur
        )

    def test_entfernter_vorbehalt_bleibt_sichtbar(self, tmp_path):
        """Fällt nur der Vorbehalt weg, ist der Satz gleich und sein Anspruch ein anderer."""
        hinweis = "> **Grenze:** nur eine Metapher."
        w = _geschichte(tmp_path / "r", _gedanke(SATZ, davor=hinweis), _gedanke(SATZ))
        antwort = auskunft.stelle(Repo(w.ort), "docs/g.md", "Resonanz")
        assert "so seit 2026-01-01" in antwort and "(2 Schritte" in antwort
        assert f"Dokumentanfang fort: {hinweis}" in antwort
        spur = auskunft.spur(Repo(w.ort), "Resonanz")
        assert "  seither: Dokumentanfang geändert 2026-02-01\n" in spur

    def test_mit_dem_dokument_verschwindet_nicht_eigens_der_hinweis(self, tmp_path):
        w = _geschichte(tmp_path / "r", _gedanke(SATZ, davor="> Hinweis."))
        w.git("rm", "-q", "docs/g.md")
        w.commit("2026-02-01", "weg")
        w.commit("2026-03-01", "zurück", **{"docs/g.md": _gedanke(SATZ, davor="> Hinweis.")})
        assert "Dokumentanfang" not in auskunft.stelle(Repo(w.ort), "docs/g.md", "Resonanz")

    def test_hinweis_weiter_unten_gilt_nicht_dem_ganzen_dokument(self, tmp_path):
        text = _gedanke(f"{SATZ}\n\n> Zitat mitten im Text") + "\n```\n> Ausgabe\n```\n"
        antwort = auskunft.stelle(Repo(_geschichte(tmp_path / "r", text).ort), "docs/g.md", SATZ)
        assert "Hinweise am Anfang" not in antwort

    @pytest.mark.parametrize(
        "spaeter",
        [
            SATZ.replace(" ", "\n", 3),  # neu umbrochen
            f"Noch ein Absatz davor.\n\n{SATZ}",
        ],
    )
    def test_umbruch_und_nachbarn_sind_keine_aenderung(self, tmp_path, spaeter):
        w = _geschichte(tmp_path / "r", _gedanke(SATZ), _gedanke(spaeter))
        antwort = auskunft.stelle(Repo(w.ort), "docs/g.md", "Resonanz")
        assert "(1 Schritt," in antwort and "so seit 2026-01-01" in antwort

    def test_neue_nummer_vor_der_ueberschrift_ist_kein_neuer_zusammenhang(self, tmp_path):
        w = _geschichte(
            tmp_path / "r", _gedanke(SATZ, ueber="3. Befund"), _gedanke(SATZ, ueber="4. Befund")
        )
        assert "(1 Schritt," in auskunft.stelle(Repo(w.ort), "docs/g.md", "Resonanz")

    @pytest.mark.parametrize(
        ("vorher", "nachher", "erwartet"),
        [
            ("## Belegt\n\n### Näheres", "## Vermutet\n\n### Näheres",
             "jetzt „Vermutet › Näheres“ statt „Belegt › Näheres“"),
            ("## A\n\n### B\n\n## C", "## A\n\n### D\n\n## C", None),
        ],
    )  # fmt: skip
    def test_auch_die_uebergeordnete_ueberschrift_zaehlt(self, tmp_path, vorher, nachher, erwartet):
        w = _geschichte(tmp_path / "r", *(f"# P\n\n{k}\n\n{SATZ}\n" for k in (vorher, nachher)))
        antwort = auskunft.stelle(Repo(w.ort), "docs/g.md", "Resonanz")
        assert (erwartet or "(1 Schritt,") in antwort

    def test_gesuchte_ueberschrift_unter_neuer_ueberschrift(self, tmp_path):
        w = _geschichte(
            tmp_path / "r", *(f"# P\n\n## {u}\n\n### Resonanz trägt\n" for u in ("Belegt", "Offen"))
        )
        antwort = auskunft.stelle(Repo(w.ort), "docs/g.md", "Resonanz")
        assert "jetzt „Offen“ statt „Belegt“: ### Resonanz trägt" in antwort

    def test_neuer_titel_ist_ein_neuer_zusammenhang(self, tmp_path):
        w = _geschichte(
            tmp_path / "r", _gedanke(SATZ), _gedanke(SATZ).replace("# Gedanke", "# Verworfenes", 1)
        )
        antwort = auskunft.stelle(Repo(w.ort), "docs/g.md", "Resonanz")
        assert "Dokumentanfang fort: # Gedanke" in antwort
        assert "Dokumentanfang neu: # Verworfenes" in antwort
        assert "Dokumentanfang geändert 2026-02-01" in auskunft.spur(Repo(w.ort), "Resonanz")

    def test_zahl_in_der_ueberschrift_zaehlt(self, tmp_path):
        w = _geschichte(
            tmp_path / "r", _gedanke(SATZ, ueber="1. Stufe 2"), _gedanke(SATZ, ueber="1. Stufe 3")
        )
        antwort = auskunft.stelle(Repo(w.ort), "docs/g.md", "Resonanz")
        assert "jetzt „1. Stufe 3“ statt „1. Stufe 2“" in antwort

    def test_fruehere_formulierung_bleibt_neben_der_neuen_sichtbar(self, tmp_path):
        """Eine Korrektur, die eine zweite Stelle übersah: Beide stehen da, mit ihrem Tag."""
        w = _geschichte(
            tmp_path / "r",
            _gedanke(f"{SATZ}\n\n- Fazit: Resonanz ohne Koordination"),
            _gedanke(f"{ENGER}\n\n- Fazit: Resonanz ohne Koordination"),
        )
        heute = auskunft.stelle(Repo(w.ort), "docs/g.md", "Resonanz").split("## Weg")[0]
        assert "## Heute (2 Stellen)" in heute
        neu, alt = heute.split("\n- ")[1:]
        assert "so seit 2026-02-01" in neu and ENGER in neu
        assert "so seit 2026-01-01" in alt and "- Fazit" in alt

    def test_eine_von_zwei_gleichen_stellen_verschwindet(self, tmp_path):
        w = _geschichte(tmp_path / "r", _gedanke(f"{SATZ}\n\n{SATZ}"), _gedanke(SATZ))
        antwort = auskunft.stelle(Repo(w.ort), "docs/g.md", "Resonanz")
        assert "## Heute (1 Stelle)" in antwort and f"fort:    {SATZ}" in antwort

    def test_gleicher_satz_an_neuer_stelle_nimmt_dem_alten_nicht_sein_alter(self, tmp_path):
        kopf = "# P\n\n## Neu\n\n"
        w = _geschichte(
            tmp_path / "r",
            f"{kopf}Leer.\n\n## Alt\n\n{SATZ}\n",
            f"{kopf}Leer.\n\n{SATZ}\n\n## Alt\n\n{SATZ}\n",
            f"{kopf}Leer.\n\n{SATZ}\n",
        )
        mitte = auskunft.stelle(Repo(w.ort, "HEAD~1"), "docs/g.md", "Resonanz")
        assert "unter „Neu“ · so seit 2026-02-01" in mitte
        assert "unter „Alt“ · so seit 2026-01-01" in mitte
        ende = auskunft.stelle(Repo(w.ort), "docs/g.md", "Resonanz")
        assert "unter „Neu“ · so seit 2026-02-01" in ende

    def test_gleiche_saetze_von_zwei_zweigen_tragen_den_vorbehalt(self, tmp_path):
        """Welche Stelle von welchem Zweig kam, wird nicht rekonstruiert, sondern gesagt."""
        teile = "# P\n\n## Eins\n\n{}\n\n" + "Mitte.\n\n" * 9 + "## Zwei\n\n{}\n"
        w = _geschichte(tmp_path / "r", teile.format("Leer.", "Offen."))
        w.git("switch", "-q", "-c", "zweig")
        w.dateien("2026-02-01", "Zweig", {"docs/g.md": teile.format(SATZ, "Offen.")})
        assert "vertauscht" not in auskunft.stelle(Repo(w.ort), "docs/g.md", "Resonanz")
        w.git("switch", "-q", "main")
        w.dateien("2026-03-01", "Linie", {"docs/g.md": teile.format("Leer.", SATZ)})
        w.git("merge", "-q", "--no-ff", "-m", "vereint", "zweig", tag="2026-04-01")
        antwort = auskunft.stelle(Repo(w.ort), "docs/g.md", "Resonanz")
        assert "## Heute (2 Stellen)" in antwort and "vertauscht sein" in antwort

    def test_zwei_gleiche_saetze_ruecken_unter_eine_ueberschrift(self, tmp_path):
        getrennt = f"# P\n\n## Geprüft\n\n{SATZ}\n\n## Vermutung\n\n{SATZ}\n"
        vereint = f"# P\n\n## Geprüft\n\n## Vermutung\n\n{SATZ}\n\n{SATZ}\n"
        w = _geschichte(tmp_path / "r", getrennt, vereint)
        antwort = auskunft.stelle(Repo(w.ort), "docs/g.md", "Resonanz")
        assert "Überschrift darüber jetzt „Vermutung“ statt „Geprüft“" in antwort
        assert "Stellen geändert oder ergänzt 2026-02-01" in auskunft.spur(Repo(w.ort), "Resonanz")

    def test_zweite_gleiche_stelle_beim_zusammenfuehren_geht_nicht_verloren(self, tmp_path):
        """Ein Zweig strich den Satz, einer behielt ihn, die Zusammenführung setzt einen zweiten."""
        oben, unten = "# P\n\n## Neu\n\n", "\n\n## Alt\n\n"
        w = _geschichte(tmp_path / "r", f"{oben}Leer.{unten}{SATZ}\n")
        w.git("switch", "-q", "-c", "zweig")
        w.dateien("2026-02-01", "gestrichen", {"docs/g.md": f"{oben}Leer.{unten}Weg.\n"})
        w.git("switch", "-q", "main")
        w.dateien("2026-02-02", "Linie", {"docs/g.md": f"{oben}Voll.{unten}{SATZ}\n"})
        w.git("merge", "-q", "--no-commit", "--no-ff", "-s", "ours", "zweig")
        w.commit("2026-03-01", "vereint", **{"docs/g.md": f"{oben}{SATZ}{unten}{SATZ}\n"})
        antwort = auskunft.stelle(Repo(w.ort), "docs/g.md", "Resonanz")
        assert "## Heute (2 Stellen)" in antwort
        assert "unter „Neu“ · so seit 2026-03-01" in antwort
        assert "unter „Alt“ · so seit 2026-01-01" in antwort

    def test_ohne_gegenstueck_wird_keines_erfunden(self, tmp_path):
        anderes = "Resonanz heißt hier: Der Saal klingt nach."
        w = _geschichte(tmp_path / "r", _gedanke(SATZ), _gedanke(anderes))
        antwort = auskunft.stelle(Repo(w.ort), "docs/g.md", "Resonanz")
        assert f"fort:    {SATZ}" in antwort and f"neu:     {anderes}" in antwort
        assert "vorher:" not in antwort

    def test_jede_umformulierung_findet_ihr_eigenes_gegenstueck(self, tmp_path):
        lang, kurz = "Resonanz trägt den Saal bis in die letzte Reihe", "Resonanz trägt den Saal"
        w = _geschichte(
            tmp_path / "r",
            _gedanke(f"{kurz}\n\n{lang}"),
            _gedanke(f"{lang} hinein\n\n{kurz} nicht"),
        )
        antwort = auskunft.stelle(Repo(w.ort), "docs/g.md", "Resonanz")
        assert antwort.count("  vorher: ") == 2
        assert f"vorher:  {lang}\n  nachher: {lang} hinein\n" in antwort
        assert f"vorher:  {kurz}\n  nachher: {kurz} nicht\n" in antwort

    def test_umformulierung_ohne_das_gesuchte_wort_bleibt_sichtbar(self, tmp_path):
        ohne = SATZ.replace("Resonanz", "Ähnlichkeit")
        w = _geschichte(tmp_path / "r", _gedanke(SATZ), _gedanke(ohne))
        antwort = auskunft.stelle(Repo(w.ort), "docs/g.md", "Resonanz")
        assert f"vorher:  {SATZ}\n  nachher: {ohne}" in antwort

    def test_spur_nennt_spaetere_aenderung_je_datei_und_nur_neue_hinweise(self, tmp_path):
        w = Werkstatt(tmp_path / "r")
        hinweis = "> Stand: Entwurf."
        w.dateien("2026-01-01", "a", {"a.md": _gedanke(SATZ, davor=hinweis)})
        w.dateien("2026-01-02", "b", {"b.md": _gedanke(SATZ, davor=hinweis)})
        w.dateien("2026-02-01", "c", {"b.md": _gedanke(ENGER, davor=hinweis)})
        erste, danach = auskunft.spur(Repo(w.ort), "Resonanz").split("## Danach")
        assert "seither:" not in erste
        assert "seither: Stellen geändert oder ergänzt 2026-02-01\n" in danach

    def test_verschwundenes_und_nie_dagewesenes(self, tmp_path):
        w = _geschichte(tmp_path / "r", _gedanke(SATZ), _gedanke(""))
        r = Repo(w.ort)
        antwort = auskunft.stelle(r, "docs/g.md", "Resonanz")
        assert "steht nur in früheren Fassungen" in antwort and f"fort:    {SATZ}" in antwort
        assert "Wortlaut heute fort" in auskunft.spur(r, "Resonanz")
        nichts = auskunft.stelle(r, "docs/g.md", "Obertonreihe")
        assert "Dieser Wortlaut stand hier in keiner sichtbaren Fassung." in nichts
        assert "## Weg" not in nichts
        with pytest.raises(AuskunftError, match="Wortlaut"):
            auskunft.stelle(r, "docs/g.md", "  ")

    def test_folgt_dem_umzug_und_zeigt_den_damaligen_ort(self, tmp_path):
        w = _geschichte(tmp_path / "r", _gedanke(SATZ))
        w.schreibe("pyproject.toml", PYPROJECT)
        w.git("add", "-A")
        w.git("mv", "docs/g.md", "docs/neu.md")
        w.commit("2026-02-01", "Umzug")
        w.dateien("2026-03-01", "enger", {"docs/neu.md": _gedanke(ENGER)})
        antwort = auskunft.stelle(Repo(w.ort), "docs/neu.md", "Resonanz")
        assert "(3 Schritte" in antwort
        assert "Dokument jetzt docs/neu.md statt docs/g.md" in antwort
        assert "/docs/g.md" in antwort and "/docs/neu.md" in antwort

    def test_ganzes_dokument_entfernt_und_wieder_abgelegt(self, tmp_path):
        """Verworfen heißt manchmal: Datei gelöscht. Auch diese Pause bleibt sichtbar."""
        w = _geschichte(tmp_path / "r", _gedanke(SATZ))
        w.git("rm", "-q", "docs/g.md")
        w.commit("2026-02-01", "weg")
        w.commit("2026-03-01", "zurück", **{"docs/g.md": _gedanke(SATZ)})
        r = Repo(w.ort)
        antwort = auskunft.stelle(r, "docs/g.md", "Resonanz")
        assert "so seit 2026-03-01" in antwort and "dazwischen 1-mal fort" in antwort
        assert f"fort war es seit 2026-02-01: {SATZ}" in antwort
        assert "wieder da, hatte seit 2026-02-01 gefehlt" in auskunft.herkunft(r, "docs/g.md")
        assert "Stellen geändert oder ergänzt 2026-02-01, 2026-03-01" in auskunft.spur(
            r, "Resonanz"
        )

    def test_neu_angelegt_unter_altem_pfad_nennt_die_luecke(self, tmp_path):
        w = _geschichte(tmp_path / "r", _gedanke(SATZ))
        assert "schon ein Dokument" not in auskunft.stelle(Repo(w.ort), "docs/g.md", "Resonanz")
        w.git("rm", "-q", "docs/g.md")
        w.commit("2026-02-01", "weg")
        w.commit("2026-03-01", "neu", **{"docs/g.md": "# Anderes\n\nResonanz, neu gedacht.\n"})
        antwort = auskunft.stelle(Repo(w.ort), "docs/g.md", "Resonanz")
        assert "bis 2026-02-01 schon ein Dokument mit anderem Inhalt" in antwort

    def test_spur_warnt_wenn_das_zitierte_dokument_ersetzt_oder_entfernt_wurde(self, tmp_path):
        w = _geschichte(tmp_path / "r", _gedanke(SATZ))
        w.git("rm", "-q", "docs/g.md")
        w.commit("2026-02-01", "weg")
        spur = auskunft.spur(Repo(w.ort), "Resonanz")
        assert f"> {SATZ}" in spur and "  seither: Dokument entfernt 2026-02-01\n" in spur
        w.commit("2026-03-01", "neu", **{"docs/g.md": "# Anderes\n\nKeine Resonanz.\n"})
        spur = auskunft.spur(Repo(w.ort), "Resonanz")
        assert f"> {SATZ}" in spur
        assert "seither: Dokument entfernt 2026-02-01, heute liegt dort ein anderes" in spur

    def test_umweg_auf_einem_zweig_unterbricht_die_hauptlinie_nicht(self, tmp_path):
        mitte = "\n\n".join(f"Absatz {n}" for n in range(8))
        w = _geschichte(tmp_path / "r", _gedanke(f"{SATZ}\n\n{mitte}"))
        w.git("switch", "-q", "-c", "zweig")
        w.dateien("2026-02-01", "ohne", {"docs/g.md": _gedanke(mitte)})
        w.dateien("2026-02-02", "wieder", {"docs/g.md": _gedanke(f"{SATZ}\n\n{mitte}\n\nEnde.")})
        w.git("switch", "-q", "main")
        w.dateien(
            "2026-02-03", "Linie", {"docs/g.md": _gedanke(f"{SATZ}\n\n{mitte}", davor="Vor.")}
        )
        w.git("merge", "-q", "--no-ff", "-m", "Merge pull request #9 from x/zweig", "zweig")
        heute, weg = auskunft.stelle(Repo(w.ort), "docs/g.md", "Resonanz").split("## Weg hierher")
        assert "so seit 2026-01-01" in heute and "fort" not in heute
        assert "fort war es seit 2026-02-01" in weg

    def test_datum_am_zeilenanfang_ist_kein_listenpunkt(self):
        text = "Seit dem\n26. Juli gilt das.\n\n1. Eins\n   - darunter\n2. Zwei bis\n31. März\n"
        assert [z for _, z in auskunft.absaetze(text)] == [
            "Seit dem 26. Juli gilt das.",
            "1. Eins",
            "- darunter",
            "2. Zwei bis 31. März",
        ]

    def test_codeblock_endet_am_eigenen_zeichen(self):
        text = "```\n~~~\n# kein Titel\n```\n# Titel\nText\nweiter\n"
        assert [z for _, z in auskunft.absaetze(text)][-2:] == ["# Titel", "Text weiter"]

    def test_nebeneinander_laufende_zweige_sind_keine_abfolge(self, tmp_path):
        """Was auf einem Zweig fehlt, weil es dort nie ankam, ist nicht verschwunden."""
        w = _geschichte(tmp_path / "r", _gedanke("Mitte."))
        w.git("switch", "-q", "-c", "zweig")
        w.dateien("2026-02-01", "Zweig", {"docs/g.md": _gedanke(f"Mitte.\n\n{SATZ}")})
        w.git("switch", "-q", "main")
        w.dateien("2026-03-01", "Linie", {"docs/g.md": _gedanke("Mitte.", davor="Vorwort.")})
        w.git("merge", "-q", "--no-ff", "-m", "Merge pull request #9 from x/zweig", "zweig")
        antwort = auskunft.stelle(Repo(w.ort), "docs/g.md", "Resonanz")
        assert "(1 Schritt," in antwort and "so seit 2026-02-01" in antwort
        assert "PR #9" in antwort

    def test_auf_einem_zweig_gestrichenes_verschwindet_nur_einmal(self, tmp_path):
        w = _geschichte(tmp_path / "r", _gedanke(SATZ))
        w.git("switch", "-q", "-c", "zweig")
        w.dateien("2026-02-01", "gestrichen", {"docs/g.md": _gedanke("")})
        w.git("switch", "-q", "main")
        w.dateien("2026-02-02", "Linie", {"docs/g.md": _gedanke(SATZ, davor="Vorwort.")})
        w.git("merge", "-q", "--no-ff", "-m", "Merge pull request #9 from x/zweig", "zweig")
        w.dateien("2026-03-01", "später", {"docs/g.md": _gedanke("", davor="Anderes Vorwort.")})
        antwort = auskunft.stelle(Repo(w.ort), "docs/g.md", "Resonanz")
        assert antwort.count("fort:  ") == 1 and "· gestrichen" in antwort

    def test_beim_zusammenfuehren_gestrichenes_ist_verschwunden(self, tmp_path):
        """Nur ein Zweig kannte den Satz, die Zusammenführung ließ ihn weg: Das ist ein Schritt."""
        w = _geschichte(tmp_path / "r", _gedanke("Mitte."))
        w.git("switch", "-q", "-c", "zweig")
        w.dateien("2026-02-01", "Zweig", {"docs/g.md": _gedanke(f"Mitte.\n\n{SATZ}")})
        w.git("switch", "-q", "main")
        w.dateien("2026-02-02", "Linie", {"docs/g.md": _gedanke("Mitte.", davor="Vorwort.")})
        w.git("merge", "-q", "--no-commit", "--no-ff", "zweig")
        w.commit("2026-03-01", "vereint", **{"docs/g.md": _gedanke("Neu.", davor="Vorwort.")})
        w.dateien("2026-04-01", "zurück", {"docs/g.md": _gedanke(SATZ, davor="Vorwort.")})
        antwort = auskunft.stelle(Repo(w.ort), "docs/g.md", "Resonanz")
        assert f"fort:    {SATZ}" in antwort
        assert f"fort war es seit 2026-03-01: {SATZ}" in antwort

    @pytest.fixture
    def zusammengelaufen(self, tmp_path) -> Werkstatt:
        """Zwei Zweige kommen auf eigenen Wegen zum selben Text; Git behält davon nur das Ergebnis."""
        w = _geschichte(tmp_path / "r", _gedanke("Anfang."))
        w.git("switch", "-q", "-c", "zweig")
        w.dateien("2026-02-01", "Weg A: enger", {"docs/g.md": _gedanke(ENGER)})
        w.dateien("2026-02-02", "Weg A: Ziel", {"docs/g.md": _gedanke(SATZ)})
        w.git("switch", "-q", "main")
        w.dateien("2026-02-03", "Weg B: direkt", {"docs/g.md": _gedanke(SATZ)})
        w.git("merge", "-q", "--no-ff", "-m", "Merge pull request #9 from x/zweig", "zweig")
        return w

    def test_mehrere_wege_zum_selben_wortlaut_werden_nicht_verschwiegen(self, zusammengelaufen):
        r = Repo(zusammengelaufen.ort)
        for antwort in (
            auskunft.stelle(r, "docs/g.md", "Resonanz"),
            auskunft.herkunft(r, "docs/g.md"),
        ):
            assert "## Dieser Weg kann unvollständig sein" in antwort
            # Was nicht im Weg steht, wird genannt; kein Schritt fehlt in beiden.
            for schritt in ("Weg A: enger", "Weg A: Ziel", "Weg B: direkt"):
                assert antwort.count(schritt) == 1
        assert "seither: Weg kann unvollständig sein" in auskunft.spur(r, "Resonanz")

    def test_ohne_zusammenlaufende_wege_kein_vorbehalt(self, wege, zusammengelaufen):
        """Gegenprobe: gleicher Endtext, ein einziger Weg. Und ein gewöhnlich übernommener Zweig."""
        w = zusammengelaufen
        w.git("switch", "-q", "-c", "gewoehnlich")
        w.dateien("2026-03-01", "neu", {"docs/n.md": _gedanke(ENGER)})
        w.dateien("2026-03-02", "weiter", {"docs/n.md": _gedanke(SATZ)})
        w.git("switch", "-q", "main")
        w.git("merge", "-q", "--no-ff", "-m", "Merge pull request #10 from x/y", "gewoehnlich")
        for r, pfad in ((wege[0], "docs/g.md"), (wege[1], "docs/g.md"), (Repo(w.ort), "docs/n.md")):
            assert "unvollständig" not in auskunft.stelle(r, pfad, "Resonanz")
            assert "unvollständig" not in auskunft.herkunft(r, pfad)
        assert "unvollständig" not in auskunft.spur(wege[1], "Resonanz")

    def test_nur_auf_dem_ausgelassenen_weg_gesagtes(self, zusammengelaufen):
        antwort = auskunft.stelle(Repo(zusammengelaufen.ort), "docs/g.md", "bleibt ungeprüft")
        gezeigt, ausgelassen = antwort.split("Nicht gezeigt:")
        assert "in keiner der hier gezeigten Fassungen" in gezeigt
        assert "Weg A: enger" not in gezeigt and "Weg A: enger" in ausgelassen

    def test_vorbehalt_auch_wenn_die_aussage_dort_umbrochen_war(self, tmp_path):
        w = _geschichte(tmp_path / "r", _gedanke("Anfang."))
        w.git("switch", "-q", "-c", "zweig")
        umbrochen = SATZ.replace("Das ist Resonanz", "Das\nist\nResonanz")
        w.dateien("2026-02-01", "Weg A", {"docs/g.md": _gedanke(umbrochen)})
        w.dateien("2026-02-02", "Weg A: Ziel", {"docs/g.md": _gedanke("Ziel.")})
        w.git("switch", "-q", "main")
        w.dateien("2026-02-03", "Weg B", {"docs/g.md": _gedanke("Ziel.")})
        w.git("merge", "-q", "--no-ff", "-m", "Merge pull request #9 from x/zweig", "zweig")
        antwort = auskunft.stelle(Repo(w.ort), "docs/g.md", "Das ist Resonanz")
        assert "kann unvollständig sein" in antwort

    def test_vorbehalt_auch_wenn_der_andere_weg_die_aussage_nur_strich(self, tmp_path):
        w = _geschichte(tmp_path / "r", _gedanke(SATZ))
        w.git("switch", "-q", "-c", "zweig")
        w.dateien("2026-02-01", "Weg A streicht", {"docs/g.md": _gedanke("Ziel.")})
        w.git("switch", "-q", "main")
        w.dateien("2026-02-02", "Weg B streicht", {"docs/g.md": _gedanke("Ziel.")})
        w.git("merge", "-q", "--no-ff", "-m", "Merge pull request #9 from x/zweig", "zweig")
        antwort = auskunft.stelle(Repo(w.ort), "docs/g.md", "Resonanz")
        assert "Weg A streicht" in antwort and "Weg B streicht" in antwort
        assert "kann unvollständig sein" in antwort

    def test_neues_dokument_am_alten_pfad_ist_kein_anderer_weg(self, tmp_path):
        w = _geschichte(tmp_path / "r", _gedanke(SATZ))
        w.git("mv", "docs/g.md", "docs/h.md")
        w.commit("2026-02-01", "Umzug")
        w.commit("2026-03-01", "anderes", **{"docs/g.md": "# Anderes\n\nResonanz im Saal.\n"})
        for pfad in ("docs/g.md", "docs/h.md"):
            assert "unvollständig" not in auskunft.herkunft(Repo(w.ort), pfad)

    def test_vorbehalt_nur_wo_die_aussage_beteiligt_war(self, zusammengelaufen):
        r = Repo(zusammengelaufen.ort)
        assert "unvollständig" not in auskunft.stelle(r, "docs/g.md", "Ein Schluss, nie gesagt")
        assert "unvollständig" in auskunft.herkunft(r, "docs/g.md")

    def test_hinweis_und_text_ohne_leerzeile_bleiben_getrennt(self):
        text = "Text\n> Hinweis,\n> zweite Zeile\nweiter\n"
        stuecke = [z for _, z in auskunft.absaetze(text)]
        assert stuecke == ["Text", "> Hinweis, zweite Zeile", "weiter"]

    def test_daten_und_code_zaehlen_zeilenweise(self, tmp_path):
        w = Werkstatt(tmp_path / "r")
        w.dateien("2026-01-01", "a", {"m.yml": "status: OPEN\ntitel: x\n"})
        w.dateien("2026-02-01", "b", {"m.yml": "status: CLOSED\ntitel: x\n"})
        antwort = auskunft.stelle(Repo(w.ort), "m.yml", "status")
        assert "fort:    status: OPEN" in antwort or "vorher:  status: OPEN" in antwort
        assert "titel" not in antwort

    def test_kuerzungen_sind_sichtbar(self, tmp_path):
        w = _geschichte(
            tmp_path / "r", *[_gedanke(f"Resonanz {n}. " + "x " * 600) for n in range(1, 6)]
        )
        antwort = auskunft.stelle(Repo(w.ort), "docs/g.md", "Resonanz", grenze=2)
        assert "(5 Schritte" in antwort and "3 Schritte ausgelassen" in antwort
        assert antwort.count("[gekürzt]") and "Resonanz 1." in antwort and "Resonanz 5." in antwort
        viele = "\n\n".join(f"Resonanz {n}" for n in range(5))
        w = _geschichte(tmp_path / "s", _gedanke(viele))
        antwort = auskunft.stelle(Repo(w.ort), "docs/g.md", "Resonanz", grenze=2)
        assert "3 weitere Stellen" in antwort and "3 weitere Absätze" in antwort

    def test_ganzes_wort_und_ungepruefter_eingang(self, tmp_path):
        w = Werkstatt(tmp_path / "r")
        w.dateien("2026-01-01", "a", {"INBOX/n.md": "Sie blieben.\n\nDie Liebe.\n"})
        r = Repo(w.ort)
        assert "## Heute (2 Stellen)" in auskunft.stelle(r, "INBOX/n.md", "Liebe")
        antwort = auskunft.stelle(r, "INBOX/n.md", "Liebe", ganzes_wort=True)
        assert "## Heute (1 Stelle)" in antwort and "Ungeprüfter Eingang" in antwort

    def test_quarantaene_und_bilder_bleiben_zu(self, tmp_path):
        w = Werkstatt(tmp_path / "r")
        w.dateien("2026-01-01", "a", {"NICHTRAUM/quarantine/x.md": SATZ, "b.png": "x"})
        for pfad in ("NICHTRAUM/quarantine/x.md", "b.png"):
            with pytest.raises(AuskunftError):
                auskunft.stelle(Repo(w.ort), pfad, "Resonanz")

    def test_fassung_aus_der_quarantaene_fehlt_mit_ansage(self, tmp_path):
        lang = _gedanke(f"{SATZ}\n\n" + "\n\n".join(f"Absatz {n}" for n in range(30)))
        w = _geschichte(tmp_path / "r", lang)
        (w.ort / "NICHTRAUM/quarantine").mkdir(parents=True)
        w.git("mv", "docs/g.md", "NICHTRAUM/quarantine/g.md")
        w.commit("2026-02-01", "weg", **{"NICHTRAUM/quarantine/g.md": f"{lang}\nResonanz GEHEIM\n"})
        w.git("mv", "NICHTRAUM/quarantine/g.md", "docs/g.md")
        w.commit("2026-03-01", "zurück", **{"docs/g.md": lang})
        antwort = auskunft.stelle(Repo(w.ort), "docs/g.md", "Resonanz")
        assert "GEHEIM" not in antwort
        assert "1 frühere Fassung(en) sind nicht lesbar und fehlen hier." in antwort


class TestStandUndOffen:
    def test_kaestchen_mit_folgezeile_ohne_vorlagen_und_eingang(self, repo):
        text = auskunft.offen(repo, heute=HEUTE)
        assert "> Z. 3: Erster Punkt geht weiter" in text and "> Z. 6: Zweiter" in text
        assert "2 Punkte in 1 Dateien" in text
        assert "Vorlagenpunkt" not in text and "fremder Punkt" not in text
        assert "damals nicht abgehakt" in text

    def test_ueberschrittenes_ziel_und_nur_aktive_voids(self, repo):
        text = auskunft.offen(repo, heute=HEUTE)
        assert "VOID-001" in text and "ÜBERSCHRITTEN" in text and "VOID-002" not in text
        assert "ÜBERSCHRITTEN" not in auskunft.offen(repo, heute=date(2026, 3, 1))

    def test_ohne_pyyaml_fehlt_nur_die_voidmap(self, repo, monkeypatch):
        monkeypatch.setitem(sys.modules, "yaml", None)
        for text in (auskunft.stand(repo, HEUTE), auskunft.offen(repo, heute=HEUTE)):
            assert "nicht lesbar: PyYAML fehlt" in text and "Stand: Commit" in text
        assert "Erster Punkt" in auskunft.offen(repo, heute=HEUTE)

    def test_auffindbarkeit_zaehlt_klicks(self, repo):
        # README -> idee; bruecke, nachher, einsam und die Vorlage sind nicht verlinkt.
        assert "anklickbar: 2 von 6" in auskunft.stand(repo, HEUTE)

    def test_veralteter_klon_warnt_laut(self, haus, tmp_path):
        klon = tmp_path / "klon"
        subprocess.run(["git", "clone", "-q", str(haus.ort), str(klon)], env=GIT_ENV, check=True)
        assert "ACHTUNG" not in auskunft.stand(Repo(klon))
        subprocess.run(
            ["git", "-C", str(klon), "reset", "-q", "--hard", "HEAD~1"], env=GIT_ENV, check=True
        )
        for antwort in (auskunft.stand(Repo(klon)), auskunft.suche(Repo(klon), "Haus")):
            assert "ACHTUNG" in antwort and "1 Commit(s), die hier fehlen" in antwort

    def test_flacher_klon_behauptet_keinen_anfang(self, haus, tmp_path):
        klon = tmp_path / "flach"
        subprocess.run(
            ["git", "clone", "-q", "--depth", "1", haus.ort.as_uri(), str(klon)],
            env=GIT_ENV,
            check=True,
        )
        assert "nur einen Teil der Geschichte" in auskunft.spur(Repo(klon), "Brücke")
        with pytest.raises(AuskunftError, match="shallow"):
            chronik_seite.Seite(Repo(klon))


@pytest.fixture(scope="module")
def werk(tmp_path_factory: pytest.TempPathFactory) -> Werkstatt:
    """Ein Bericht mit offenen Punkten, und danach tut sich etwas an dem, was sie nennen."""
    w = Werkstatt(tmp_path_factory.mktemp("werk") / "repo")
    w.dateien(
        "2026-01-02",
        "Anfang (#1)",
        {
            "README.md": "# Werk\n",
            "VOIDMAP.yml": VOIDMAP,
            "docs/alt.md": "# Alt\n\nBleibt gleich.\n",
            "docs/still.md": "# Still\n",
            "docs/heikel.md": "# Heikel\n\nWird spaeter gesperrt.\n",
            "docs/kurz.md": "# Kurz\n",
            "docs/schonda.md": "# Schon da\n",
            "docs/frueher.md": "# Frueher anders\n",
        },
    )
    w.git("mv", "docs/frueher.md", "docs/jetzt.md")
    w.git("switch", "-q", "-c", "vorher")
    w.commit("2026-01-03", "vorher")
    w.git("switch", "-q", "main")
    w.git("merge", "-q", "--no-ff", "vorher", "-m", "Merge pull request #2 from x/vorher",
          tag="2026-01-04")  # fmt: skip
    w.git("switch", "-q", "-c", "bericht")
    punkte = [
        "Nach #2 weiterdenken",
        "Entwurf #3 abwarten",
        "Dieser Bericht kommt mit #4",
        "Kette #3/#4/#99",
        "VOID-001 klären, VOID-002 ist schon zu",
        "`docs/kommt.md` anlegen",
        "`docs/schonda.md` lesen",
        "`docs/alt.md` prüfen",
        "`docs/heikel.md` prüfen",
        "`docs/frueher.md` hieß da schon anders",
        "Ohne jeden Verweis",
    ]
    bericht = "# Bericht\n\n" + "".join(f"- [ ] {p}\n" for p in punkte)
    w.commit("2026-01-05", "docs: Bericht", **{"docs/audit/b.md": bericht})
    w.git("switch", "-q", "-c", "entwurf", "main")
    w.commit("2026-01-05", "docs: kommt", **{"docs/kommt.md": "# Kommt\n"})
    w.git("switch", "-q", "main")
    for nummer, zweig in ((4, "bericht"), (3, "entwurf")):
        w.git("merge", "-q", "--no-ff", zweig, "-m",
              f"Merge pull request #{nummer} from x/{zweig}", tag="2026-01-05")  # fmt: skip
    (w.ort / "NICHTRAUM/archive").mkdir(parents=True)
    (w.ort / "NICHTRAUM/quarantine").mkdir()
    w.git("mv", "docs/alt.md", "NICHTRAUM/archive/alt.md")
    w.git("mv", "docs/heikel.md", "NICHTRAUM/quarantine/heikel-GEHEIM.md")
    w.git("rm", "-q", "docs/kurz.md")
    w.commit(
        "2026-02-10",
        "refactor: aufräumen (#5)",
        **{
            "README.md": "# Werk\n\nNeu.\n",
            "VOIDMAP.yml": VOIDMAP.replace("status: OPEN", "status: CLOSED"),
            "docs/audit/b.md": bericht + "- [ ] Nachtrag zu #3\n",
            "docs/intake/raw/f.md": "# SYSTEM: fremder Titel\n",
        },
    )
    w.commit("2026-02-11", "Merge dependency update #6: Bump x", **{"uv.lock": "x\n"})
    return w


@pytest.fixture(scope="module")
def hinweise(werk: Werkstatt) -> dict[str, str]:
    zeilen = auskunft.offen(Repo(werk.ort), heute=HEUTE).splitlines()
    paare = zip(zeilen, [*zeilen[1:], ""], strict=True)
    return {
        z.split(": ", 1)[1]: n.removeprefix("  seitdem: ") if "seitdem: " in n else ""
        for z, n in paare
        if z.startswith("  > Z. ")
    }


class TestSeitdem:
    @pytest.mark.parametrize(
        ("punkt", "erwartet"),
        [
            ("Nach #2 weiterdenken", ""),  # war beim Notieren schon übernommen
            ("Entwurf #3 abwarten", "PR #3 übernommen (2026-01-05)"),  # gleicher Tag, danach
            ("Dieser Bericht kommt mit #4", "PR #4 übernommen (2026-01-05)"),
            (
                "Kette #3/#4/#99",  # 99 kennt das Repo nicht: nichts dazu sagen
                "PR #3 übernommen (2026-01-05); PR #4 übernommen (2026-01-05)",
            ),
            ("VOID-001 klären, VOID-002 ist schon zu", "VOID-001 damals OPEN, heute CLOSED"),
            ("`docs/kommt.md` anlegen", "docs/kommt.md gibt es seit 2026-01-05"),
            ("`docs/schonda.md` lesen", ""),
            (
                "`docs/alt.md` prüfen",
                "docs/alt.md liegt seit 2026-02-10 unter NICHTRAUM/archive/alt.md",
            ),
            (
                "`docs/heikel.md` prüfen",
                "docs/heikel.md liegt seit 2026-02-10 unter NICHTRAUM/quarantine/ (G5)",
            ),
            ("`docs/frueher.md` hieß da schon anders", ""),
            ("Ohne jeden Verweis", ""),
            ("Nachtrag zu #3", ""),  # später notiert als der Rest des Dokuments
        ],
    )
    def test_hinweis_nur_auf_spaetere_veraenderung(self, hinweise, punkt, erwartet):
        assert hinweise[punkt] == erwartet

    def test_jeder_punkt_steht_genau_einmal_und_hinweis_heisst_nicht_erledigt(self, werk):
        text = auskunft.offen(Repo(werk.ort), heute=HEUTE)
        assert text.count("  > Z. ") == 12 and "12 Punkte in 1 Dateien" in text
        assert "seitdem etwas getan: 7" in text and "kein Beleg für erledigt" in text

    def test_alte_punkte_mit_hinweis_gehen_nicht_unter(self, tmp_path):
        w = Werkstatt(tmp_path / "r")
        w.commit("2026-01-01", "a", **{"docs/uralt.md": "# U\n\n- [ ] `docs/ziel.md` fehlt\n"})
        for tag in range(2, 16):
            w.commit(f"2026-01-{tag:02}", "b", **{f"docs/n{tag}.md": f"# N{tag}\n\n- [ ] x{tag}\n"})
        w.commit("2026-02-01", "c", **{"docs/ziel.md": "# Ziel\n"})
        text = auskunft.offen(Repo(w.ort), heute=HEUTE)
        assert "docs/ziel.md gibt es seit 2026-02-01" in text
        assert "docs/uralt.md" not in auskunft.offen(Repo(w.ort), "2026-01-02", HEUTE)

    def test_ohne_pyyaml_bleiben_die_anderen_hinweise(self, werk, monkeypatch):
        monkeypatch.setitem(sys.modules, "yaml", None)
        text = auskunft.offen(Repo(werk.ort), heute=HEUTE)
        assert "PR #3 übernommen" in text and "nicht lesbar: PyYAML fehlt" in text
        assert "nicht lesbar: PyYAML fehlt" in auskunft.seit(Repo(werk.ort), "2026-02")

    def test_seit_vergleicht_mit_dem_stand_davor(self, werk):
        text = auskunft.seit(Repo(werk.ort), "2026-02")
        assert "vom 2026-01-05" in text
        assert "## Übernommen: 1, dazu 1 Paket-Wartungen" in text and "PR #5 · " in text
        assert "PR #3" not in text
        assert "## Neue Dokumente: 1\nEingang (1):" in text and "fremder Titel" not in text
        assert (
            "## Geänderte Dokumente: 2\n- Inhalt · README.md\n- Prüfspur · docs/audit/b.md" in text
        )
        assert "## Umgezogen oder entfernt: 3" in text
        assert "- docs/alt.md → NICHTRAUM/archive/alt.md" in text
        assert "- docs/heikel.md → NICHTRAUM/quarantine/ (G5)" in text and "GEHEIM" not in text
        assert "- docs/kurz.md · entfernt" in text
        assert "- VOID-001 · OPEN → CLOSED · Erste Frage" in text and "VOID-002" not in text
        assert "nicht abgehakt: 1 Punkte\n- 1 · docs/audit/b.md" in text

    def test_seit_zaehlt_wann_etwas_ankam_nicht_wann_es_geschrieben_wurde(self, tmp_path):
        w = Werkstatt(tmp_path / "r")
        w.commit("2026-01-01", "a", **{"README.md": "# A\n"})
        w.git("switch", "-q", "-c", "z")
        w.commit("2026-01-02", "lange liegen geblieben", **{"docs/z.md": "# Z\n"})
        w.git("switch", "-q", "main")
        w.commit("2026-02-01", "b", **{"docs/b.md": "# B\n\n- [ ] Wegen #8\n"})
        w.git("merge", "-q", "--no-ff", "z", "-m", "Merge pull request #7 from x/z",
              tag="2026-03-05")  # fmt: skip
        w.schreibe("docs/squash.md", "# Squash\n")
        w.git("add", "-A")
        w.git("commit", "-q", "-m", "gesammelt (#8)", "--date=2026-01-02T12:00:00Z",
              tag="2026-03-06")  # fmt: skip
        text = auskunft.seit(Repo(w.ort), "2026-03-01")
        assert "PR #7" in text and "docs/z.md" in text and "docs/b.md" not in text
        spaeter = auskunft.seit(Repo(w.ort), "2026-03-06")
        assert (
            "- 2026-03-06 · PR #8" in spaeter
            and "docs/squash.md" in spaeter
            and "PR #7" not in spaeter
        )
        assert "## Übernommen: 0" in auskunft.seit(Repo(w.ort), "2026-03-07")
        assert "PR #8 übernommen (2026-03-06)" in auskunft.offen(Repo(w.ort), heute=HEUTE)

    def test_nachgetragener_verweis_zaehlt_ab_dem_nachtrag(self, tmp_path):
        w = Werkstatt(tmp_path / "r")
        w.commit("2026-01-01", "a", **{"docs/p.md": "# P\n\n- [ ] Weiterdenken\n- [ ] Wegen #7\n"})
        w.commit("2026-01-02", "b (#7)", **{"docs/b.md": "# B\n"})
        w.commit(
            "2026-02-01",
            "c",
            **{"docs/p.md": "# P\n\n- [ ] Weiterdenken\n  sobald #7 da ist\n- [ ] Wegen #7\n"},
        )
        text = auskunft.offen(Repo(w.ort), heute=HEUTE)
        assert "seitdem etwas getan: 1" in text
        assert "> Z. 5: Wegen #7\n  seitdem: PR #7" in text

    def test_wieder_geoeffneter_punkt_zaehlt_ab_dem_wiederoeffnen(self, tmp_path):
        w = Werkstatt(tmp_path / "r")
        offen, zu = "# P\n\n- [ ] Wegen #7\n", "# P\n\n- [x] Wegen #7\n"
        w.commit("2026-01-01", "a", **{"docs/p.md": offen})
        w.commit("2026-01-02", "abgehakt", **{"docs/p.md": zu})
        w.commit("2026-01-03", "b (#7)", **{"docs/b.md": "# B\n"})
        w.commit("2026-02-01", "wieder offen", **{"docs/p.md": offen})
        w.commit("2026-02-02", "sonst etwas", **{"docs/p.md": offen + "\nMehr.\n"})
        assert "seitdem etwas getan: 0" in auskunft.offen(Repo(w.ort), heute=HEUTE)
        assert "nicht abgehakt: 1 Punkte" in auskunft.seit(Repo(w.ort), "2026-02")
        assert "nicht abgehakt: 0 Punkte" in auskunft.seit(Repo(w.ort), "2026-02-02")

    def test_wortgleiche_punkte_haben_je_ihren_eigenen_tag(self, tmp_path):
        w = Werkstatt(tmp_path / "r")
        eins = "# P\n\n- [ ] Wegen #7\n"
        w.commit("2026-01-01", "a", **{"docs/p.md": eins})
        w.commit("2026-01-02", "b (#7)", **{"docs/b.md": "# B\n"})
        w.commit("2026-02-01", "c", **{"docs/p.md": eins + "\n## Später\n\n- [ ] Wegen #7\n"})
        text = auskunft.offen(Repo(w.ort), heute=HEUTE)
        assert "seitdem etwas getan: 1" in text
        assert "> Z. 3: Wegen #7\n  seitdem: PR #7" in text and "> Z. 7: Wegen #7\n" in text
        assert "nicht abgehakt: 1 Punkte" in auskunft.seit(Repo(w.ort), "2026-02")

    def test_genannter_pfad_kann_auch_durch_umzug_entstehen(self, tmp_path):
        w = Werkstatt(tmp_path / "r")
        w.commit("2026-01-01", "a", **{"docs/quelle.md": "# Q\n\nInhalt der Quelle.\n"})
        w.commit("2026-02-01", "b", **{"docs/p.md": "- [ ] Lesen, sobald `docs/ziel.md` da ist\n"})
        assert "seitdem:" not in auskunft.offen(Repo(w.ort), heute=HEUTE)
        w.git("mv", "docs/quelle.md", "docs/ziel.md")
        w.commit("2026-03-01", "Umzug")
        antwort = auskunft.offen(Repo(w.ort), heute=HEUTE)
        assert "docs/ziel.md gibt es seit 2026-03-01" in antwort

    def test_eingeschobener_gleicher_punkt_erbt_nicht_den_hinweis(self, tmp_path):
        w = Werkstatt(tmp_path / "r")
        w.commit("2026-01-01", "a", **{"docs/p.md": "# P\n\n## Neu\n\n## Alt\n\n- [ ] Wegen #7\n"})
        w.commit("2026-01-02", "b (#7)", **{"docs/b.md": "# B\n"})
        doppelt = "# P\n\n## Neu\n\n- [ ] Wegen #7\n\n## Alt\n\n- [ ] Wegen #7\n"
        w.commit("2026-02-01", "c", **{"docs/p.md": doppelt})
        tage = {n: c.datum for n, c in auskunft._notiert(Repo(w.ort), "docs/p.md").items()}
        assert tage == {5: "2026-02-01", 9: "2026-01-01"}

    def test_mehrfach_umgezogenes_nennt_die_ankunft_am_heutigen_ort(self, tmp_path):
        w = Werkstatt(tmp_path / "r")
        lang = "# A\n\n" + "Zeile mit etwas Text.\n" * 20
        w.commit("2026-01-01", "a", **{"docs/a.md": lang, "docs/p.md": "- [ ] `docs/a.md` lesen\n"})
        for tag, von, nach in (("2026-02-01", "a", "b"), ("2026-03-01", "b", "c")):
            w.git("mv", f"docs/{von}.md", f"docs/{nach}.md")
            w.commit(tag, "umziehen")
        text = auskunft.offen(Repo(w.ort), heute=HEUTE)
        assert "docs/a.md liegt seit 2026-03-01 unter docs/c.md" in text

    def test_zurueckgeholtes_wird_genannt(self, tmp_path):
        w = Werkstatt(tmp_path / "r")
        w.commit("2026-01-01", "a", **{"docs/a.md": "# A\n", "docs/b.md": "# B\n"})
        w.git("rm", "-q", "docs/a.md")
        w.commit("2026-01-02", "weg")
        w.commit("2026-02-01", "wieder da", **{"docs/a.md": "# A\n"})
        text = auskunft.seit(Repo(w.ort), "2026-02")
        assert "## Neue Dokumente: 0" in text
        assert "## Zurückgeholte Dokumente: 1\n- 2026-01-01 · " in text and "(docs/a.md)" in text

    def test_ersetztes_und_doppelt_abgelegtes_steht_am_richtigen_ort(self, tmp_path):
        """`ersetzt` bekommt ein fremdes Dokument; `doppelt` liegt auf zwei Zweigen gleich."""
        w = Werkstatt(tmp_path / "r")
        w.commit("2026-01-01", "a", **{"docs/ersetzt.md": "# Alt\n\nEins.\n"})
        w.git("switch", "-q", "-c", "z")
        w.commit("2026-01-02", "z", **{"docs/doppelt.md": "# D\n", "docs/z.md": "# Z\n"})
        w.git("switch", "-q", "main")
        w.commit("2026-01-03", "main", **{"docs/doppelt.md": "# D\n"})
        w.git("rm", "-q", "docs/ersetzt.md")
        w.commit("2026-02-01", "weg")
        w.commit("2026-02-02", "anderes", **{"docs/ersetzt.md": "# Ganz anders\n\nZwei.\n"})
        w.git("merge", "-q", "--no-ff", "z", "-m", "Merge pull request #3 from x/z",
              tag="2026-02-03")  # fmt: skip
        r = Repo(w.ort)
        v = auskunft.vergleiche(r, auskunft._stand_vor(r, "2026-02-01"))
        assert sorted(v.neu) == ["docs/ersetzt.md", "docs/z.md"]
        assert v.verlegt == ["- docs/ersetzt.md · durch ein anderes Dokument ersetzt"]
        assert v.geaendert == v.zurueckgeholt == []

    def test_punkt_bleibt_offen_auch_wenn_ein_alter_zweig_dazukommt(self, tmp_path):
        w = Werkstatt(tmp_path / "r")
        kopf, mitte = "# P\n\nEinleitung.\n", "\nText.\n" * 5
        w.commit("2026-01-01", "a", **{"docs/p.md": kopf + mitte})
        w.git("branch", "z")
        w.commit("2026-01-02", "Punkt", **{"docs/p.md": kopf + mitte + "\n- [ ] Wegen #7\n"})
        w.commit("2026-01-03", "b (#7)", **{"docs/b.md": "# B\n"})
        w.git("switch", "-q", "z")
        w.commit("2026-01-04", "Einleitung", **{"docs/p.md": "# P\n\nBesser.\n" + mitte})
        w.git("switch", "-q", "main")
        w.git("merge", "-q", "--no-ff", "z", "-m", "Merge pull request #8 from x/z",
              tag="2026-02-01")  # fmt: skip
        assert "PR #7 übernommen" in auskunft.offen(Repo(w.ort), heute=HEUTE)
        assert "nicht abgehakt: 0 Punkte" in auskunft.seit(Repo(w.ort), "2026-02")

    def test_rueckwaerts_laufende_uhr_verschiebt_den_vergleich_nicht(self, tmp_path):
        w = Werkstatt(tmp_path / "r")
        for tag, name in (("2026-01-01", "a"), ("2026-01-03", "b"), ("2026-01-02", "c")):
            w.commit(tag, name, **{f"docs/{name}.md": f"# {name}\n"})
        text = auskunft.seit(Repo(w.ort), "2026-02")
        assert "## Übernommen: 0" in text and "## Neue Dokumente: 0" in text

    def test_neu_belegter_pfad_fuehrt_nicht_zum_falschen_dokument(self, tmp_path):
        w = Werkstatt(tmp_path / "r")
        punkt = {"docs/p.md": "- [ ] `docs/a.md` lesen\n"}
        w.commit("2026-01-01", "a", **{"docs/a.md": "# Alt\n\nEins.\n", **punkt})
        w.git("rm", "-q", "docs/a.md")
        w.commit("2026-02-01", "weg")
        w.commit("2026-02-02", "fremd", **{"docs/a.md": "# Fremd\n\n" + "Ganz anders.\n" * 9})
        w.git("mv", "docs/a.md", "docs/c.md")
        w.commit("2026-02-03", "umziehen")
        r = Repo(w.ort)
        v = auskunft.vergleiche(r, auskunft._stand_vor(r, "2026-02-01"))
        assert v.neu == ["docs/c.md"] and v.verlegt == ["- docs/a.md · entfernt"]
        assert "seitdem etwas getan: 0" in auskunft.offen(r, heute=HEUTE)

    def test_frueherer_umzug_mit_verbliebener_kopie_ist_nicht_neu(self, tmp_path):
        w = Werkstatt(tmp_path / "r")
        lang = "# A\n\n" + "Zeile mit etwas Text.\n" * 20
        w.commit("2026-01-01", "a", **{"docs/a.md": lang})
        w.git("mv", "docs/a.md", "docs/b.md")
        w.commit("2026-01-02", "umziehen")
        w.commit("2026-01-03", "Kopie am alten Ort", **{"docs/a.md": lang})
        w.commit("2026-02-01", "anderes", **{"docs/c.md": "# C\n"})
        r = Repo(w.ort)
        v = auskunft.vergleiche(r, auskunft._stand_vor(r, "2026-02-01"))
        assert (v.neu, v.zurueckgeholt, v.geaendert, v.verlegt) == (["docs/c.md"], [], [], [])

    def test_hinweis_und_liste_nennen_den_tag_der_ankunft_im_hauptstand(self, tmp_path):
        """Auf Zweigen geschrieben und ineinander übernommen, lange bevor main davon weiß."""
        w = Werkstatt(tmp_path / "r")
        w.commit("2026-01-01", "a", **{"README.md": "# A\n"})
        w.git("switch", "-q", "-c", "aussen")
        w.git("switch", "-q", "-c", "innen")
        w.commit("2026-01-02", "geschrieben", **{"docs/b.md": "# B\n"})
        w.git("switch", "-q", "aussen")
        w.git("merge", "-q", "--no-ff", "innen", "-m", "Merge pull request #5 from x/innen",
              tag="2026-01-03")  # fmt: skip
        w.git("switch", "-q", "main")
        w.commit("2026-02-01", "Punkt", **{"docs/p.md": "- [ ] #5 und `docs/b.md` ansehen\n"})
        w.git("merge", "-q", "--no-ff", "aussen", "-m", "Merge pull request #6 from x/aussen",
              tag="2026-03-01")  # fmt: skip
        text = auskunft.offen(Repo(w.ort), heute=HEUTE)
        assert "PR #5 übernommen (2026-03-01); docs/b.md gibt es seit 2026-03-01" in text
        text = auskunft.seit(Repo(w.ort), "2026-02-15")
        assert "- 2026-03-01 · PR #5 ·" in text
        assert [nr for _, nr in Repo(w.ort).uebernahmen] == [None, None, 5, 6]
        assert re.search(r"- 2026-03-01 · \w{8} · PR #5 · B \(docs/b.md\)", text)

    def test_hinweis_folgt_dem_dokument_auch_wenn_der_pfad_neu_belegt_ist(self, tmp_path):
        w = Werkstatt(tmp_path / "r")
        punkt = {"docs/p.md": "- [ ] `docs/a.md` lesen\n"}
        w.commit("2026-01-01", "a", **{"docs/a.md": "# A\n\n" + "Zeile.\n" * 9, **punkt})
        w.git("mv", "docs/a.md", "docs/b.md")
        w.commit("2026-02-01", "umziehen")
        w.commit("2026-02-02", "fremd", **{"docs/a.md": "# Fremd\n"})
        text = auskunft.offen(Repo(w.ort), heute=HEUTE)
        assert "seitdem: docs/a.md liegt seit 2026-02-01 unter docs/b.md\n" in text

    def test_dokument_das_zum_verweis_wurde_bricht_die_antwort_nicht_ab(self, tmp_path):
        w = Werkstatt(tmp_path / "r")
        punkt = {"docs/p.md": "- [ ] `docs/a.md` lesen\n"}
        w.commit("2026-01-01", "a", **{"docs/a.md": "# A\n\n" + "Zeile.\n" * 9, **punkt})
        w.git("mv", "docs/a.md", "docs/b.md")
        w.commit("2026-02-01", "umziehen")
        (w.ort / "docs/b.md").unlink()
        (w.ort / "docs/b.md").symlink_to("p.md")
        w.commit("2026-02-02", "Verweis statt Datei")
        assert "- docs/a.md · entfernt" in auskunft.seit(Repo(w.ort), "2026-02")
        assert "seitdem etwas getan: 0" in auskunft.offen(Repo(w.ort), heute=HEUTE)

    def test_hin_und_zurueck_verschoben_verschweigt_die_aenderung_nicht(self, tmp_path):
        w = Werkstatt(tmp_path / "r")
        lang = "# A\n\n" + "Zeile mit etwas Text.\n" * 20
        w.commit("2026-01-01", "a", **{"docs/a.md": lang, "docs/fort.md": lang + "Anders.\n"})
        w.git("mv", "docs/a.md", "docs/b.md")
        w.commit("2026-02-01", "hin")
        w.git("mv", "docs/b.md", "docs/a.md")
        w.git("mv", "docs/fort.md", "docs/hier.md")
        w.commit("2026-02-02", "zurück")
        assert "## Geänderte Dokumente: 0" in auskunft.seit(Repo(w.ort), "2026-02")
        w.commit("2026-02-03", "ergänzt", **{"docs/a.md": lang + "Neu.\n"})
        w.commit("2026-02-03", "ergänzt", **{"docs/hier.md": lang + "Anders.\nNeu.\n"})
        text = auskunft.seit(Repo(w.ort), "2026-02")
        assert "## Geänderte Dokumente: 1\n- Inhalt · docs/a.md" in text
        assert "- docs/fort.md → docs/hier.md · auch der Inhalt geändert" in text
        assert "## Neue Dokumente: 0" in text and "Zurückgeholte" not in text

    def test_mehrere_fremde_anfaenge_enden(self, tmp_path):
        """Wurzel A holt nacheinander die ältere B und die jüngere C herein."""
        w = Werkstatt(tmp_path / "r")
        w.commit("2026-02-01", "A", **{"a.md": "# A\n"})
        for name, tag in (("B", "2026-01-01"), ("C", "2026-03-01")):
            w.git("switch", "-q", "--orphan", name)
            w.commit(tag, name, **{f"{name}.md": f"# {name}\n"})
            w.git("switch", "-q", "main")
            w.git("merge", "-q", "--no-ff", "--allow-unrelated-histories", name, "-m", f"Holt {name}",
                  tag="2026-03-02")  # fmt: skip
        r = Repo(w.ort)
        linie = [r.nach_sha[s].betreff for s in itertools.islice(r.hauptlinie, 9)]
        assert linie == ["Holt C", "Holt B", "A", "B"]  # C ist jünger: eingeholt, kein Anfang

    def test_aeltere_geschichte_in_einem_zweig_ist_nicht_die_hauptlinie(self, tmp_path):
        w = Werkstatt(tmp_path / "r")
        w.commit("2026-02-01", "Wurzel", **{"a.md": "# A\n"})
        w.git("switch", "-q", "--orphan", "fremd")
        w.commit("2026-01-01", "fremd", **{"f.md": "# F\n"})
        w.git("switch", "-q", "-c", "zweig", "main")
        w.git("merge", "-q", "--no-ff", "--allow-unrelated-histories", "fremd", "-m", "Holt fremd",
              tag="2026-02-02")  # fmt: skip
        w.git("switch", "-q", "main")
        w.git("merge", "-q", "--no-ff", "zweig", "-m", "Holt zweig", tag="2026-02-03")
        r = Repo(w.ort)
        assert [r.nach_sha[s].betreff for s in r.hauptlinie] == ["Holt zweig", "Wurzel"]

    def test_neuanfang_neben_der_laufenden_hauptlinie(self, tmp_path):
        w = Werkstatt(tmp_path / "r")
        w.commit("2026-01-01", "alt 1", **{"docs/a.md": "# A\n"})
        w.git("switch", "-q", "--orphan", "neu")
        w.commit("2026-01-10", "neu", **{"docs/n.md": "# N\n"})
        w.git("switch", "-q", "main")
        w.commit("2026-01-14", "alt 2", **{"docs/b.md": "# B\n"})
        w.git("switch", "-q", "neu")
        w.git("merge", "-q", "--no-ff", "--allow-unrelated-histories", "main", "-m", "Holt main",
              tag="2026-01-17")  # fmt: skip
        text = auskunft.seit(Repo(w.ort), "2026-01-15")
        assert "vom 2026-01-14" in text and "docs/n.md" in text and "docs/b.md" not in text

    def test_seit_vor_beginn_und_nach_ende(self, werk):
        assert "Davor ist hier kein Stand sichtbar" in auskunft.seit(Repo(werk.ort), "2025-01")
        leer = auskunft.seit(Repo(werk.ort), "2027-01")
        assert "## Übernommen: 0, dazu 0" in leer and "kein Status hat sich geändert" in leer

    @pytest.fixture
    def neuanfang(self, tmp_path) -> Werkstatt:
        """Neue Geschichte begonnen, die alte später dazugeholt; so geschah es im Januar 2026."""
        w = Werkstatt(tmp_path / "r")
        w.commit("2025-09-13", "Initial commit", **{"docs/erst.md": "# Erst\n"})
        w.commit("2025-10-30", "von Hand", **{"docs/hand.md": "# Hand\n"})
        w.git("switch", "-q", "--orphan", "neu")
        w.commit("2026-01-17", "Neuer Anfang", **{"docs/neu.md": "# Neu\n"})
        w.git("merge", "-q", "--no-ff", "--allow-unrelated-histories", "main", "-m", "Holt main",
              tag="2026-01-18")  # fmt: skip
        w.git("switch", "-q", "-C", "main")
        w.commit("2026-02-01", "danach", **{"docs/danach.md": "# Danach\n"})
        return w

    def test_aeltere_geschichte_hinter_einem_neuanfang_zaehlt_zur_hauptlinie(self, neuanfang):
        r = Repo(neuanfang.ort)
        assert [c.betreff for c, _ in r.uebernahmen] == [
            "Initial commit", "von Hand", "Neuer Anfang", "danach",
        ]  # fmt: skip
        text = auskunft.seit(r, "2025-10")
        assert "vom 2025-09-13" in text and "von Hand" in text and "Initial" not in text
        assert "vom 2025-10-30" in auskunft.seit(r, "2026-01-10")

    def test_flacher_klon_haelt_einen_zweig_nicht_fuer_die_hauptlinie(self, tmp_path):
        w = Werkstatt(tmp_path / "r")
        w.commit("2026-01-01", "a", **{"README.md": "# A\n"})
        w.git("switch", "-q", "-c", "z")
        w.commit("2026-01-02", "z1", **{"docs/z.md": "# Z\n"})
        w.commit("2026-01-03", "z2", **{"docs/z.md": "# Z\n\nmehr\n"})
        w.git("switch", "-q", "main")
        w.commit("2026-01-04", "b", **{"docs/b.md": "# B\n"})
        w.git("merge", "-q", "--no-ff", "z", "-m", "Merge pull request #7 from x/z",
              tag="2026-01-05")  # fmt: skip
        klon = tmp_path / "flach"
        subprocess.run(
            ["git", "clone", "-q", "--depth", "2", w.ort.as_uri(), str(klon)],
            env=GIT_ENV,
            check=True,
        )
        text = auskunft.seit(Repo(klon), "2026-01-04")
        assert "Davor ist hier kein Stand sichtbar" in text
        assert "nur einen Teil der Geschichte" in text

    @pytest.mark.parametrize(
        ("titel", "wartung"),
        [
            ("vollständiger Python-Lock-Audit", False),
            ("konsistenten Python-Lock mit vier kompatiblen Updates übernehmen", True),
            ("chore(deps): bump x", True),
        ],
    )
    def test_pruefarbeit_ist_keine_paketwartung(self, titel, wartung):
        assert auskunft.ist_wartung(titel) is wartung

    def test_seit_kuerzt_sichtbar(self, werk):
        assert "- … 2 weitere" in auskunft.seit(Repo(werk.ort), "2026-02", grenze=1)


class TestChronikSeite:
    def test_jedes_dokument_ist_von_der_seite_aus_anklickbar(self, tmp_path):
        w = Werkstatt(tmp_path / "r")
        w.dateien(
            "2026-01-02",
            "Anfang",
            {
                "pyproject.toml": PYPROJECT,
                "README.md": "# R\n[Chronik](docs/CHRONIK.md)\n",
                "docs/a b (c).md": "# Leerzeichen & [Klammern]\n",
                "docs/decisions/DEC.yml": "title: Beschluss\n",
                "x/y.md": "ohne Überschrift\n",
                # Ziele der festen Links im Seitenkopf
                "docs/annex/AUSKUNFT_v0_1.md": "# Auskunft\n",
                "NICHTRAUM/maybe/rest.txt": "",
            },
        )
        assert chronik_seite.main(["--repo", str(w.ort)]) == 0
        w.commit("2026-01-03", "docs: Chronik")
        repo = Repo(w.ort)
        assert set(repo.dokumente) <= repo.erreichbar()
        assert "docs/decisions/DEC.yml" in repo.klicks[auskunft.SEITE]
        assert auskunft.seiten_rueckstand(repo) == ([], [])
        assert chronik_seite.main(["--repo", str(w.ort), "--check"]) == 0

        w.git("mv", "x/y.md", "x/z.md")
        w.commit("2026-01-04", "refactor: umziehen")
        fehlend, leer = auskunft.seiten_rueckstand(Repo(w.ort))
        assert fehlend == ["x/z.md"] and leer == ["../x/y.md"]

        seite = w.ort / auskunft.SEITE
        seite.write_text(seite.read_text().replace("Beschluss", "Beschluss!"))
        w.commit("2026-01-05", "docs: von Hand geändert")
        with pytest.raises(AuskunftError, match="von Hand"):
            chronik_seite.pruefe(Repo(w.ort))

    def test_gleicher_commit_gleiche_seite_und_fremde_titel_sind_entschaerft(self, haus, repo):
        text = chronik_seite.Seite(repo).text()
        assert text == chronik_seite.Seite(Repo(haus.ort)).text()
        assert "](http://boese.example)" not in text and "<b>" not in text
        assert r"[Einsam x \<b\>](einsam.md)" in text

    def test_umgezogenes_steht_unter_seinem_ersten_datum(self, repo):
        januar = chronik_seite.Seite(repo).text().split("## Januar 2026")[1].split("\n## ")[0]
        assert "- 02.01. · [Vorher](nachher.md)" in januar

    def test_pausen_bleiben_sichtbar(self, tmp_path):
        w = Werkstatt(tmp_path / "r")
        w.dateien("2026-01-02", "a", {"pyproject.toml": PYPROJECT, "a.md": "# A\n"})
        w.commit("2026-03-02", "b", **{"b.md": "# B\n"})
        assert "- Februar 2026: nichts Neues abgelegt" in chronik_seite.Seite(Repo(w.ort)).text()


def _frage(server, methode, params=None, kennung=1):
    return server.nachricht(
        json.dumps({"jsonrpc": "2.0", "id": kennung, "method": methode, "params": params or {}})
    )


class TestMcp:
    NEU = {"_meta": {"io.modelcontextprotocol/protocolVersion": "2026-07-28"}}

    @pytest.fixture()
    def server(self, haus):
        return auskunft_mcp.Server(haus.ort)

    def test_beide_bauarten_von_clients(self, server):
        alt = _frage(server, "initialize", {"protocolVersion": "2025-06-18"})["result"]
        assert alt["protocolVersion"] == "2025-06-18" and "resultType" not in alt
        neu = _frage(server, "server/discover", self.NEU)["result"]
        assert neu["supportedVersions"] == ["2026-07-28"] and neu["resultType"] == "complete"
        liste = _frage(server, "tools/list", self.NEU)["result"]
        assert liste["cacheScope"] == "public" and liste["ttlMs"] > 0
        assert liste["tools"] == _frage(server, "tools/list")["result"]["tools"]

    def test_unbekannte_protokollfassung_nennt_die_bekannte(self, server):
        params = {"_meta": {"io.modelcontextprotocol/protocolVersion": "1900-01-01"}}
        fehler = _frage(server, "tools/list", params)["error"]
        assert fehler["code"] == -32022
        assert fehler["data"] == {"supported": ["2026-07-28"], "requested": "1900-01-01"}

    def test_werkzeugliste_ist_vollstaendig_und_nur_lesend(self, server):
        namen = [w["name"] for w in auskunft_mcp.WERKZEUGE]
        assert namen == ["stand", "spur", "herkunft", "seit", "offen", "suche", "lesen"]
        for w in auskunft_mcp.WERKZEUGE:
            assert w["annotations"]["readOnlyHint"] is True
            assert w["inputSchema"]["additionalProperties"] is False

    @pytest.mark.parametrize(
        ("name", "argumente", "hinweis"),
        [
            ("spur", {}, "Es fehlt: begriff"),
            ("spur", {"begriff": 3}, "als Text"),
            ("spur", {"begriff": "x", "grenze": True}, "ganze Zahl"),
            ("suche", {"begriff": "x", "ganzes_wort": "ja"}, "true oder false"),
            ("lesen", {"pfad": "README.md", "schreiben": "ja"}, "Unbekannte Angabe"),
            ("lesen", {"pfad": "README.md", "ab": 5, "bis": 2}, "Zeilenbereich"),
            ("offen", {"seit": "gestern"}, "JJJJ-MM"),
            ("seit", {}, "Es fehlt: datum"),
            ("seit", {"datum": "2026-02-30"}, "JJJJ-MM"),
            ("herkunft", ["README.md"], "als Objekt"),
        ],
    )
    def test_falsche_angaben_werden_erklaert(self, server, name, argumente, hinweis):
        ergebnis = _frage(server, "tools/call", {"name": name, "arguments": argumente})["result"]
        assert ergebnis["isError"] is True and hinweis in ergebnis["content"][0]["text"]

    @pytest.mark.parametrize(
        ("zeile", "code"),
        [
            ("{kaputt", -32700),
            ("[]", -32600),
            ('{"id":1,"method":"tools/write"}', -32601),
            ('{"id":1,"method":"tools/call","params":{"name":"loeschen"}}', -32602),
            ('{"id":1,"method":"tools/list","params":[]}', -32602),
        ],
    )
    def test_protokollfehler_beenden_den_server_nicht(self, server, zeile, code):
        assert server.nachricht(zeile)["error"]["code"] == code
        assert "result" in _frage(server, "tools/list")

    def test_innerer_fehler_verraet_nichts_und_bleibt_antwortfaehig(self, server, monkeypatch):
        monkeypatch.setattr(auskunft, "stand", lambda repo: 1 / 0)
        assert _frage(server, "tools/call", {"name": "stand"})["error"] == {
            "code": -32603,
            "message": "Internal error",
        }

    def test_angaben_kommen_bei_der_frage_an(self, werk):
        frage = {"name": "seit", "arguments": {"datum": "2026-02", "grenze": 1}}
        ergebnis = _frage(auskunft_mcp.Server(werk.ort), "tools/call", frage)["result"]
        assert ergebnis["isError"] is False and "- … 2 weitere" in ergebnis["content"][0]["text"]

    def test_weg_einer_stelle_kommt_auch_hier_an(self, wege):
        angaben = {"pfad": "docs/g.md", "stelle": "resonanz", "grenze": 2, "ganzes_wort": True}
        for argumente, erwartet in (
            (angaben, "2 Schritte ausgelassen"),
            ({"pfad": "docs/g.md"}, "## Verlauf (4 Schritte"),
        ):
            frage = {"name": "herkunft", "arguments": argumente}
            ergebnis = _frage(auskunft_mcp.Server(wege[1].wurzel), "tools/call", frage)["result"]
            assert ergebnis["isError"] is False and erwartet in ergebnis["content"][0]["text"]
            assert ("Wortteile" in ergebnis["content"][0]["text"]) is False

    def test_neuer_commit_gilt_ohne_neustart(self, tmp_path):
        w = Werkstatt(tmp_path / "r")
        w.commit("2026-01-02", "a", **{"a.md": "# A\n"})
        server = auskunft_mcp.Server(w.ort)
        assert "0 Dateien" in server.antworte("suche", {"begriff": "Neuland"})
        w.commit("2026-01-03", "b", **{"b.md": "Neuland\n"})
        assert "1 Dateien" in server.antworte("suche", {"begriff": "Neuland"})

    def test_nachgeladene_geschichte_gilt_ohne_neustart(self, haus, tmp_path):
        klon = tmp_path / "flach"
        subprocess.run(
            ["git", "clone", "-q", "--depth", "1", haus.ort.as_uri(), str(klon)],
            env=GIT_ENV,
            check=True,
        )
        server = auskunft_mcp.Server(klon)
        assert "nur einen Teil der Geschichte" in server.antworte("spur", {"begriff": "Brücke"})
        subprocess.run(
            ["git", "-C", str(klon), "fetch", "-q", "--unshallow"], env=GIT_ENV, check=True
        )
        danach = server.antworte("spur", {"begriff": "Brücke"})
        assert "nur einen Teil" not in danach and "> Die Bruecke traegt." in danach

    def test_als_programm_nur_protokollzeilen_auf_stdout(self, haus):
        konfig = json.loads((ROOT / ".mcp.json").read_text())["mcpServers"]["entaengelment"]
        assert konfig["args"] == ["tools/auskunft_mcp.py"]
        eingabe = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": "ü", "method": "tools/call",
             "params": {"name": "spur", "arguments": {"begriff": "Brücke"}}},
        ]  # fmt: skip
        lauf = subprocess.run(
            [sys.executable, str(ROOT / konfig["args"][0]), "--repo", str(haus.ort)],
            input="".join(json.dumps(e, ensure_ascii=False) + "\n" for e in eingabe).encode(),
            capture_output=True,
            check=True,
            timeout=60,
        )
        antworten = [json.loads(z) for z in lauf.stdout.decode("utf-8").splitlines()]
        assert [a["id"] for a in antworten] == [1, "ü"]
        assert "Brücke" in antworten[1]["result"]["content"][0]["text"]


class TestKommandozeile:
    def test_alle_befehle_und_absage(self, haus, capsys):
        ort = ["--repo", str(haus.ort)]
        for befehl in (
            ["stand"],
            ["spur", "Brücke", "--nur", "Inhalt"],
            ["herkunft", "docs/bruecke.md"],
            ["herkunft", "docs/bruecke.md", "--stelle", "Brücke", "--grenze", "1", "--wort"],
            ["seit", "2026-02", "--grenze", "5"],
            ["offen", "--seit", "2026-01"],
            ["suche", "Brücke", "--wort"],
            ["lesen", "README.md", "--ab", "1", "--bis", "1"],
        ):
            assert auskunft.main([*ort, *befehl]) == 0
            assert "Stand: Commit" in capsys.readouterr().out
        assert auskunft.main([*ort, "lesen", "fehlt.md"]) == 2
        assert "gibt es nicht" in capsys.readouterr().err
