#!/usr/bin/env python3
"""Der Spiegel-Lauf: ein veröffentlichtes Release auf Cloudflare Pages und Oracle bringen.

    python3 spiegel_lauf.py node    --ab FASSUNG
    python3 spiegel_lauf.py plan    --release TAG
    python3 spiegel_lauf.py pages   --release TAG --projekt NAME
    python3 spiegel_lauf.py oracle  --release TAG
    python3 spiegel_lauf.py katalog --release TAG [--wo oracle|pages]
    python3 spiegel_lauf.py alles   --release TAG

Die Quelle ist ein Release, dessen `katalog.json` jede Datei mit Länge und
SHA-256 nennt (`katalog.py`). Ein Release trägt nur, was neu ist; alles
andere liegt in älteren Releases, und der Katalog sagt, in welchem.

# Der Weg

1. `plan` liest den Katalog, prüft alle Grenzen und druckt als eine Zeile
   JSON, was zu tun ist: `{"pages": [Projekte], "oracle": ja/nein,
   "katalog": Projekt}`. Trägt das Release keinen Katalog, ist alles leer;
   wo einer erwartet wird, hält der Lauf stattdessen an.
2. `pages` baut den ganzen Ordner eines Projekts, denn Pages nimmt nur
   ganze Fassungen: was im Ordner fehlt, ist danach weg. Dann übergibt es
   ihn an `wrangler`, das nur Inhalte hochlädt, die Cloudflare nicht hat.
3. `oracle` überschreibt die Kacheln unter ihren festen Namen. Vorher holt
   es **alle**, die zu schreiben sind, und rechnet ihre Summen nach: Eine
   falsche hält den Lauf an, solange noch keine Datei angefasst ist.
4. `katalog` fragt bei jeder Ablage nach, ob sie liefert, was der neue
   Katalog verspricht, auch bei GitHub und auch in den alten Releases, und
   legt ihn erst dann aus. Bis dahin gilt überall der alte. Der Ablauf
   ruft es in zwei Aufträgen, erst mit `--wo oracle`, dann mit `--wo
   pages`: So läuft `wrangler` nie auf dem Rechner, der den Schreib-Link
   kennt. Schon der erste verlangt die Geheimnisse des zweiten; fehlen sie,
   bekommt auch Oracle den neuen Katalog nicht.

`alles` fährt die vier hintereinander, ohne `node`. Oracle kommt nach
Pages: Auf Pages behält jede Datei ihren Namen für sich, im Bucket
überschreibt die neue die alte. Scheitert ein Projekt, passt der Bucket
noch zum alten Katalog.

# Das Node für `wrangler`

`wrangler` verlangt ein neues Node, und welches der Rechner im Pfad hat,
wechselt mit seinem Abbild. `node` steht deshalb vor allem anderen: Reicht
das im Pfad, bleibt es; sonst kommt das neueste passende aus dem
Werkzeugspeicher des Rechners in den Pfad der folgenden Schritte. Gibt es
keins, hält schon `plan` an.

# Ein Testsatz ersetzt nie die Welt

Test und Welt haben eigene Pages-Projekte und eigene Kataloge. Gemeinsam
sind nur die Kacheln im Bucket: Er fasst keine zwei Sätze. Die Welt
überschreibt dort Deutschland; vor ihrer ersten Datei legt sie eine Marke
ab. Ein Testsatz fragt nach Marke und Weltkatalog zu Beginn und vor jedem
einzelnen Schreiben und hält an, sobald eines von beiden daliegt, auch wenn
ihn jemand von Hand startet und auch mitten im Lauf. Vor `wrangler` muss
der Name des Projekts zum Ziel passen.

# Ein 404 von Oracle

Es heißt „diese Datei gibt es nicht“ oder „dieser Link gilt nicht mehr“, und
nur der Rumpf sagt, welches. Für „nicht da“ gilt allein das erste: Sonst
sähe eine Welt hinter einem abgelaufenen Lese-Link aus wie ein leerer
Bucket. Bei allem anderen hält der Lauf an. Ebenso, wenn Lese- und
Schreib-Link nicht auf denselben Bucket zeigen.

# Abbruch und Fortsetzen

Es gibt keinen Zettel; der Stand liegt auf den Spiegeln. Jedes
Pages-Projekt trägt in `fassung.txt` die Summe über alle seine Namen und
Prüfsummen: Stimmt sie, ist nichts zu tun. Bei Oracle sagt ein `HEAD`, ob
die Datei schon dieselbe ist. Derselbe Aufruf setzt also fort.

# Was geheim ist

Token, Kontonummer und Schreib-Link kommen aus der Umgebung. Sie stehen in
keiner Ausgabe, auch nicht in der eines Programms, das dieser Lauf ruft:
Jede Zeile geht durch `Ausgabe`, und Meldungen nennen Dateien beim Namen,
nie ihre Adresse.

| Umgebung | wofür |
|---|---|
| `GITHUB_REPOSITORY`, `GITHUB_TOKEN` | das Repo mit den Releases; das Token hebt nur die Abrufgrenze |
| `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID` | für `pages` und `katalog`, je Konto eigene |
| `ORACLE_SCHREIBLINK` | für `oracle` und `katalog`, endet auf `/o/` |
| `WRANGLER` | der Aufruf von `wrangler`, sonst das im Pfad |
| `RUNNER_TOOL_CACHE`, `GITHUB_PATH` | für `node`: der Werkzeugspeicher, und wohin die Wahl geschrieben wird |
| `SPIEGEL_AUCH_AELTER` | `true`: auch ein älterer Katalog darf den neueren ersetzen |
| `SPIEGEL_KATALOG_ERWARTET` | `true`: ein Release ohne Katalog ist ein Fehler, nicht ein Lauf ohne Arbeit |
"""

from __future__ import annotations

import argparse
import base64
import datetime as dt
import email.utils
import hashlib
import http.client
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import traceback
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import katalog as kat  # noqa: E402

KENNUNG = "kachel-spiegel/1"
#: Nur eine Fassung auf diesem Zweig erscheint unter der Adresse des Projekts.
ZWEIG = "main"
#: Die Summe über Namen und Inhalte eines Projekts, als Datei im Projekt selbst.
MARKE = "fassung.txt"
GEHEIM = ("CLOUDFLARE_API_TOKEN", "CLOUDFLARE_ACCOUNT_ID", "ORACLE_SCHREIBLINK", "GITHUB_TOKEN")

_TAG = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
#: Nur sichtbares ASCII: An allem anderen, auch an einem Zeichen, das niemand sieht, scheitert erst `http.client`.
_LINK = re.compile(r"(https://|http://127\.0\.0\.1:)[!-~]+/p/[!-.0-~]+/n/[!-.0-~]+/b/[!-.0-~]+/o/")
#: Steht hinter jeder Absage auf den Lese-Link.
_LESERAT = " Gilt der Lese-Link im Katalog nicht mehr? Ab hier schreibt der Lauf nichts."
#: Was in einem Bündel liegen darf: Dateien der Listen, die in Bündeln liegen.
_IM_BUENDEL = re.compile("|".join(
    rf"{d['ordner']}/[EW]\d{{1,3}}_[NS]\d{{1,2}}{re.escape(d['endung'])}(\.xz)?"
    for d in kat.LISTEN.values() if "stuecke" in d["arten"]))


class Abbruch(Exception):
    """Der Lauf hält an; der Text sagt, was los ist und was zu tun ist."""


@dataclass
class Grenzen:
    """Die Grenzen des Laufs; die Proben setzen kleine ein."""

    #: Always Free gibt mehr, aber über 20 GB löscht Oracle alles; so bleibt Abstand.
    oracle: int = 10 << 30
    #: So viel bleibt auf der Platte frei.
    frei: int = 2_000_000_000
    #: Dateien je Ablage, die vor dem Katalog ganz geholt und nachgerechnet werden.
    stichprobe: int = 3
    #: Netzfehler je Anfrage, bis der Lauf aufgibt.
    versuche: int = 6
    #: So viele Sekunden wartet eine Anfrage höchstens auf eine Drossel. GitHubs Grenze gilt bis zu einer Stunde;
    #: der Rest ist für den Zuschlag und ein paar Versuche danach.
    geduld: int = 4200
    faeden: int = 8


class Uhr:
    """Zeit und Warten an einer Stelle; die Proben setzen eine ein, die nicht wartet."""

    def jetzt(self) -> dt.datetime:
        return dt.datetime.now(dt.timezone.utc)

    def warten(self, sekunden: float) -> None:
        time.sleep(sekunden)


class Ausgabe:
    """Jede Zeile des Laufs geht hier durch und verliert dabei alles, was geheim ist."""

    def __init__(self, schreiben=lambda text: print(text, file=sys.stderr, flush=True)) -> None:
        self._schreiben, self._geheim = schreiben, set()

    def verbergen(self, wert: str) -> None:
        """Den Wert, und bei einem Link auch die Kennung darin: Sie allein ist schon der Schlüssel."""
        kennung = re.search(r"/p/([^/]+)/", wert)
        self._geheim |= {w for w in (wert, wert.rstrip("/"), kennung[1] if kennung else "") if w}

    def rein(self, text: str) -> str:
        # Das Längste zuerst: Sonst bliebe von einem Link der Rest um die Kennung stehen.
        for wert in sorted(self._geheim, key=len, reverse=True):
            text = text.replace(wert, "***")
        return text

    def __call__(self, text: str) -> None:
        self._schreiben(self.rein(text))


def groesse(n: float) -> str:
    for einheit, teiler in (("GB", 1e9), ("MB", 1e6), ("kB", 1e3)):
        if n >= teiler:
            return f"{n / teiler:.2f} {einheit}".replace(".", ",")
    return f"{n:.0f} Byte"


def verteilt(liste: list, anzahl: int) -> list:
    """`anzahl` Einträge, gleichmäßig über die Liste; immer dieselben, damit ein Lauf wiederholbar ist."""
    if len(liste) <= anzahl:
        return list(liste)
    return [liste[i * len(liste) // anzahl] for i in range(anzahl)]


# ---------------------------------------------------------------------
#  Das Netz
# ---------------------------------------------------------------------


class Anfrage(urllib.request.Request):
    """Jede Anfrage des Laufs. Sie nennt sich beim Namen: `Python-urllib` weist Cloudflare mancherorts ab."""

    def __init__(self, url: str, methode: str, kopf: dict, rumpf, token: str | None) -> None:
        super().__init__(url, data=rumpf, headers={"User-Agent": KENNUNG, **kopf}, method=methode)
        if token:
            # Geht bei einer Weiterleitung nicht an den fremden Rechner mit.
            self.add_unredirected_header("Authorization", f"Bearer {token}")


class Netz:
    """Anfragen mit Geduld: Drossel heißt warten, ein Netzfehler heißt noch einmal."""

    def __init__(self, uhr: Uhr, melde: Ausgabe, grenzen: Grenzen) -> None:
        self.uhr, self.melde, self.grenzen = uhr, melde, grenzen
        # Einer für alle Anfragen: Jeder neue läse die Zertifikate des Systems noch einmal.
        self.oeffner = urllib.request.build_opener()

    def _pause(self, kopf, bisher: int) -> float:
        """Was der Server verlangt, mindestens aber verdoppelnd ab 5 s; nennt er nichts, verdoppelnd ab 30 s.

        `Retry-After` kommt als Sekunden oder als Zeitpunkt, und auch als 0
        oder schon vorbei. Ohne die Untergrenze wartete der Lauf dann nie,
        und `geduld` zählt nur, was er wartet: Er fragte ohne Ende.
        """
        nach, ab = (kopf.get("Retry-After") or "").strip(), (kopf.get("X-RateLimit-Reset") or "").strip()
        try:
            if re.fullmatch(r"[0-9]+", nach):
                verlangt = float(nach)
            elif not nach and re.fullmatch(r"[0-9]+", ab):
                # GitHubs Grenze je Stunde nennt nur den Zeitpunkt, ab dem es weitergeht, nach der Uhr dort. Geht
                # sie nach, käme eine Anfrage auf die Sekunde genau zu früh.
                verlangt = int(ab) - self.uhr.jetzt().timestamp() + 30
            else:
                verlangt = (email.utils.parsedate_to_datetime(nach) - self.uhr.jetzt()).total_seconds()
        except (TypeError, ValueError):
            return min(30 * 2**bisher, 900)
        return max(verlangt, min(5 * 2**bisher, 900))

    @staticmethod
    def _rumpf(f: urllib.error.HTTPError) -> bytes:
        """Der Anfang einer Fehlerantwort; reißt sie ab, ist sie leer und damit ohne Grund."""
        with f:
            try:
                return f.read(4096)
            except (OSError, http.client.HTTPException):
                return b""

    def frag(self, was: str, url: str, lesen, methode: str = "GET", kopf: dict | None = None,
             datei: Path | None = None, token: str | None = None):
        """Stellt die Anfrage und gibt `lesen(antwort)` zurück, `None`, wenn es die Datei nicht gibt.

        `lesen` läuft bei einem Netzfehler von vorn. `was` ist der Name in
        den Meldungen; die Adresse steht nie darin.
        """
        netz = drossel = 0
        gewartet = 0.0
        beim_eimer = kat.eimer(url) is not None
        while True:
            rumpf = open(datei, "rb") if datei else None
            try:
                anfrage = Anfrage(url, methode, kopf or {}, rumpf, token)
                with self.oeffner.open(anfrage, timeout=60) as a:
                    return lesen(a)
            except urllib.error.HTTPError as f:
                rumpf404, leserat = self._rumpf(f), _LESERAT if beim_eimer and methode != "PUT" else ""
                if f.code == 404 and beim_eimer and methode == "HEAD":
                    # Auf HEAD kommt nie ein Rumpf, und erst er nennt den Grund.
                    methode = "GET"
                    continue
                if f.code == 404:
                    if beim_eimer and (grund := kat.absage(rumpf404)):
                        raise Abbruch(f"{was}: Oracle antwortet mit 404 und meint nicht die Datei ({grund}).{leserat}"
                                      ) from None
                    return None
                if f.code in (429, 503) or (f.code == 403 and (f.headers.get("Retry-After")
                                                               or f.headers.get("X-RateLimit-Remaining") == "0")):
                    pause = self._pause(f.headers, drossel)
                    drossel += 1
                    gewartet += pause
                    if gewartet > self.grenzen.geduld:
                        raise Abbruch(f"{was}: Der Server drosselt länger als {self.grenzen.geduld} s. "
                                      "Derselbe Lauf setzt später fort.") from None
                    self.melde(f"   {was}: gedrosselt ({f.code}), {pause:.0f} s warten.")
                    self.uhr.warten(pause)
                    continue
                if f.code < 500:
                    raise Abbruch(f"{was}: Der Server antwortet mit {f.code}.{leserat}") from None
                grund = f"Antwort {f.code}"
            except (OSError, http.client.HTTPException) as f:
                grund = type(f).__name__
            finally:
                if rumpf:
                    rumpf.close()
            netz += 1
            if netz >= self.grenzen.versuche:
                raise Abbruch(f"{was}: nach {netz} Versuchen keine ganze Antwort ({grund}). "
                              "Derselbe Lauf setzt später fort.")
            pause = 5 * 2 ** (netz - 1)
            self.melde(f"   {was}: {grund}, in {pause} s noch einmal.")
            self.uhr.warten(pause)

    def holen(self, was: str, url: str, token: str | None = None) -> bytes | None:
        """Eine kleine Datei ganz in den Speicher; `None` bei 404."""
        return self.frag(was, url, lambda a: a.read(), token=token)

    def pruefen(self, was: str, url: str, laenge: int, sha256: str, ziel: Path | None = None,
                ab: int | None = None) -> str:
        """Holt eine Datei, rechnet Länge und SHA-256 nach und gibt ihre MD5 zurück, wie Oracle sie schreibt.

        Ohne `ziel` bleibt nichts liegen. Mit `ab` holt es `laenge` Byte ab
        dort, wie die App aus einem Bündel.
        """
        def lesen(a) -> tuple:
            if ab is not None and a.status != 206:
                raise Abbruch(f"{was}: Der Server gibt keinen Ausschnitt (Antwort {a.status}).")
            sha, md5, n = hashlib.sha256(), hashlib.md5(usedforsecurity=False), 0
            with open(ziel or os.devnull, "wb") as f:
                while b := a.read(kat.MIB):
                    n += len(b)
                    for h in (sha, md5):
                        h.update(b)
                    f.write(b)
            # In Stücken gelesen meldet `http.client` eine abgerissene Antwort nicht; die Länge verrät sie.
            soll = a.headers.get("Content-Length")
            if soll is not None and n < int(soll):
                raise ConnectionError("abgerissen")
            return n, sha.hexdigest(), base64.b64encode(md5.digest()).decode()

        kopf = {} if ab is None else {"Range": f"bytes={ab}-{ab + laenge - 1}"}
        ist = self.frag(was, url, lesen, kopf=kopf)
        if ist is None:
            raise Abbruch(f"{was} liegt nicht da (404).")
        if ist[:2] != (laenge, sha256):
            raise Abbruch(f"{was}: falsche Prüfsumme — {ist[0]} Byte, SHA-256 {ist[1][:8]}…, der Katalog nennt "
                          f"{laenge} Byte, {sha256[:8]}….")
        return ist[2]

    def kopf(self, was: str, url: str) -> dict | None:
        """Länge und Prüfsummen, soweit der Server sie nennt; `None` bei 404."""
        def lesen(a) -> dict:
            laenge = a.headers.get("Content-Length")
            return {"bytes": int(laenge) if laenge else None, "md5": a.headers.get("Content-MD5"),
                    "sha256": a.headers.get("opc-meta-sha256")}
        return self.frag(was, url, lesen, methode="HEAD")


# ---------------------------------------------------------------------
#  Der Lauf
# ---------------------------------------------------------------------


class Lauf:
    """Ein Release, sein Katalog und die Wege zu den Ablagen."""

    def __init__(self, tag: str, umgebung, melde: Ausgabe, uhr: Uhr | None = None,
                 grenzen: Grenzen | None = None, arbeit: Path | None = None) -> None:
        self.tag, self.umgebung, self.melde = tag, umgebung, melde
        self.uhr, self.grenzen = uhr or Uhr(), grenzen or Grenzen()
        self.netz = Netz(self.uhr, melde, self.grenzen)
        self.arbeit = arbeit or Path(tempfile.gettempdir())
        for name in GEHEIM:
            melde.verbergen(umgebung.get(name, "").strip())
        self.nachgefragt = False
        self.roh = self._katalog_holen()
        if self.roh is None:
            return
        try:
            self.k = kat.lesen(self.roh)
        except kat.Katalogfehler as f:
            raise Abbruch(f"Der Katalog von {tag} ist nicht zu brauchen: {f}") from None
        self.katalogprojekt = self.k["katalog"]["projekt"]
        self.ablagen = {a["id"]: a for a in self.k["ablagen"]}
        for a in self.k["ablagen"]:
            if a["art"] == "ganz":
                melde.verbergen(a["grund"])
        self._links_pruefen()
        self._welt_bleibt()
        self.alte = self._ausliegende()
        self._nicht_zurueck()

    def frei(self) -> int:
        return shutil.disk_usage(self.arbeit).free

    def geheimnis(self, name: str, wofuer: str) -> str:
        wert = self.umgebung.get(name, "").strip()
        if not wert:
            raise Abbruch(f"{name} fehlt, das Geheimnis {wofuer}. In den Einstellungen des Repos eintragen, "
                          "dann den Lauf wiederholen.")
        return wert

    def _schreiblink(self) -> str:
        link = self.geheimnis("ORACLE_SCHREIBLINK", "für Oracle")
        if not _LINK.fullmatch(link):
            raise Abbruch("ORACLE_SCHREIBLINK ist kein Link auf einen Bucket: Er beginnt mit https:// "
                          "und endet auf /o/. Geschrieben ist nichts.")
        return link

    # --- Der Katalog ---------------------------------------------------

    def _anhaenge(self, tag: str) -> dict | None:
        """Name → Anhang, wie GitHub ihn nennt; `None`, wenn es kein veröffentlichtes Release `tag` gibt.

        Gleich nach dem Veröffentlichen kann es noch fehlen oder seine Liste
        leer sein; dann fragt der Lauf einmal nach, auch wenn mehrere fehlen.
        """
        repo = self.umgebung.get("GITHUB_REPOSITORY", "")
        if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo):
            raise Abbruch("GITHUB_REPOSITORY nennt kein Repo der Form name/repo.")
        api = f"{self.umgebung.get('GITHUB_API_URL') or 'https://api.github.com'}/repos/{repo}/releases"
        token = self.umgebung.get("GITHUB_TOKEN", "").strip() or None
        for pause in (None,) if self.nachgefragt else (20, None):
            aus, seite = None, 1
            kopf = self.netz.holen(f"Release {tag}", f"{api}/tags/{tag}", token)
            if kopf is not None:
                aus = {}
                while liste := json.loads(self.netz.holen(
                        f"Anhänge von {tag}", f"{api}/{json.loads(kopf)['id']}/assets?per_page=100&page={seite}", token)
                        or b"[]"):
                    aus.update((a["name"], a) for a in liste)
                    seite += 1
            if aus or pause is None:
                return aus
            self.nachgefragt = True
            self.uhr.warten(pause)
        raise AssertionError

    def _katalog_holen(self) -> bytes | None:
        """Der Katalog des Release, mit GitHubs eigener Prüfsumme verglichen; `None`, wenn es keinen trägt."""
        if not _TAG.fullmatch(self.tag):
            raise Abbruch(f"{self.tag!r} ist kein Name eines Release.")
        oben, repo = self._anhaenge(self.tag), self.umgebung["GITHUB_REPOSITORY"]
        if oben is None:
            raise Abbruch(f"Ein veröffentlichtes Release {self.tag} gibt es in {repo} nicht.")
        anhang = oben.get(kat.NAME)
        if anhang is None:
            if self.umgebung.get("SPIEGEL_KATALOG_ERWARTET") == "true":
                raise Abbruch(f"{self.tag} trägt keinen Katalog, also ist nichts gespiegelt. Von Hand gestartet: den "
                              f"Namen des Release nehmen, in dessen Dateiliste {kat.NAME} steht. Sonst den Lauf "
                              "wiederholen.")
            self.melde(f"{self.tag} trägt keinen Katalog — zu spiegeln ist nichts.")
            return None
        server = self.umgebung.get("GITHUB_SERVER_URL") or "https://github.com"
        roh = self.netz.holen(f"Katalog von {self.tag}",
                              f"{server}/{repo}/releases/download/{self.tag}/{kat.NAME}")
        if roh is None or anhang.get("digest") != f"sha256:{hashlib.sha256(roh).hexdigest()}":
            raise Abbruch(f"Der Katalog von {self.tag} kommt nicht so an, wie GitHub ihn nennt.")
        return roh

    def _oracle(self) -> dict | None:
        return next((a for a in self.k["ablagen"] if a["art"] == "ganz"), None)

    def _links_pruefen(self) -> None:
        """Der Link im Katalog ist öffentlich. Ist es der zum Schreiben, kann jeder den Bucket überschreiben.

        Und beide müssen denselben Bucket meinen: Der Lauf fragt mit dem
        einen, ob er mit dem anderen schreiben darf.
        """
        link, oracle = self.umgebung.get("ORACLE_SCHREIBLINK", "").strip(), self._oracle()
        if oracle and not _LINK.fullmatch(oracle["grund"]):
            raise Abbruch("Der Lese-Link im Katalog ist kein Link auf einen Bucket. Geschrieben ist nichts.")
        if link and oracle and kat.linkkennung(link) == kat.linkkennung(oracle["grund"]):
            raise Abbruch("Im öffentlichen Katalog steht derselbe Link wie im Geheimnis ORACLE_SCHREIBLINK. Jeder kann "
                          "damit schreiben: diesen Link sofort in Oracle löschen. Danach zwei neue anlegen, einen nur "
                          "zum Lesen und einen nur zum Schreiben, und mit dem zum Lesen neu veröffentlichen. "
                          "Geschrieben ist nichts.")
        if link and oracle and kat.eimer(self._schreiblink()) != kat.eimer(oracle["grund"]):
            raise Abbruch("Der Lese-Link im Katalog und ORACLE_SCHREIBLINK zeigen auf verschiedene Buckets. "
                          "Geschrieben ist nichts.")

    def _ausliegende(self) -> dict:
        """Der Katalog, der gerade gilt, je Ort als `(Bytes, gelesen)`; ein unlesbarer zählt wie keiner.

        Gelesen heißt hier: je Liste die Einträge nach Name, dazu `erzeugt`.
        """
        aus = {}
        for name, url in kat.katalogorte(self.k):
            roh = self.netz.holen(f"Katalog auf {name}", url)
            aus[name] = (roh, None)
            if roh is not None:
                try:
                    k = kat.lesen(roh)
                    aus[name] = (roh, {"erzeugt": k["erzeugt"],
                                       **{liste: {e["name"]: e for e in k[liste]} for liste in kat.LISTEN}})
                except kat.Katalogfehler:
                    self.melde(f"Der Katalog auf {name} ist unlesbar; alles gilt dort als neu.")
        return aus

    def _welt_bleibt(self) -> None:
        """Ein Testsatz hält an, sobald der Bucket der Welt gehört; einen Schalter dagegen gibt es nicht.

        Es zählt, dass Marke oder Weltkatalog daliegen, nicht, was darin
        steht. Gefragt wird vor jedem Schreiben neu: Der Lauf der Welt
        kommt aus einem anderen Repo und wartet auf diesen hier nicht.
        """
        oracle = self._oracle()
        for name in (kat.WELTMARKE, kat.NAME) if oracle and self.k["ziel"] != "welt" else ():
            if self.netz.kopf(f"Oracle, {name}", oracle["grund"] + name) is not None:
                raise Abbruch(f"Bei Oracle liegt {name}: Der Bucket gehört der Welt, und {self.tag} ist ein Testsatz "
                              f"({self.k['gebiet']}). Ein Testsatz ersetzt die Welt nie, auch nicht von Hand: Alle "
                              "Nutzer verlören ihre Kacheln. Ab hier ist nichts geschrieben.")

    def _welt_markieren(self) -> None:
        """Die Marke der Welt, vor ihrer ersten Datei: Ab da hält jeder Testlauf an, auch einer, der gerade schreibt."""
        lesen = self._oracle()["grund"]
        if self.k["ziel"] != "welt" or self.netz.kopf(f"Oracle, {kat.WELTMARKE}", lesen + kat.WELTMARKE) is not None:
            return
        text = "Die Kacheln in diesem Bucket gehören der Welt. Solange diese Datei daliegt, schreibt kein Testsatz.\n"
        self._text_hinauf(self._schreiblink(), kat.WELTMARKE, text.encode("utf-8"))

    def _nicht_zurueck(self) -> None:
        """Ein alter Lauf, noch einmal gestartet, soll keinen neueren Stand überschreiben."""
        for name, (roh, k) in self.alte.items():
            if k and roh != self.roh and k["erzeugt"] > self.k["erzeugt"]:
                if self.umgebung.get("SPIEGEL_AUCH_AELTER") == "true":
                    self.melde(f"Achtung: Auf {name} liegt ein neuerer Katalog ({k['erzeugt']}); er wird ersetzt.")
                else:
                    raise Abbruch(f"Auf {name} liegt schon ein neuerer Katalog ({k['erzeugt']}, dieser: "
                                  f"{self.k['erzeugt']}). Wer wirklich zurück will, startet einen neuen Lauf von Hand; "
                                  "den alten zu wiederholen genügt nicht.")

    # --- Der Plan ------------------------------------------------------

    def _projektdateien(self, projekt: str) -> list[tuple]:
        """Alles, was auf dem Projekt liegt: `(Liste, Eintrag, Pagesdatei)`, die Pakete mit Unterschieden zuletzt."""
        return ([(liste, e, d) for liste in kat.LISTEN for e in self.k[liste] if projekt in e["wo"]
                 for d in kat.pagesdateien(liste, e)]
                + [("unterschiede", u, {"pfad": kat.paketpfad(u), "bytes": u["bytes"], "sha256": u["sha256"]})
                   for u in self._pakete(projekt)])

    def _pakete(self, projekt: str) -> list[dict]:
        return [u for u in self.k.get("unterschiede", ()) if projekt in u["wo"]]

    def _marke(self, projekt: str) -> str:
        zeilen = sorted(f"{d['pfad']} {d['sha256']}\n" for _, _, d in self._projektdateien(projekt))
        return hashlib.sha256("".join(zeilen).encode()).hexdigest()

    def _marke_oben(self, projekt: str) -> bool:
        roh = self.netz.holen(f"{projekt}: {MARKE}", self.ablagen[projekt]["grund"] + MARKE)
        return roh is not None and roh.strip() == self._marke(projekt).encode()

    def _grenzen_pruefen(self) -> None:
        """Alles, was sich ohne ein Byte Nutzlast sagen lässt, bevor irgendwo geschrieben wird.

        Dass für Pages keine Datei zu groß ist und kein Projekt zu viele
        trägt, sagt schon der gelesene Katalog: Sonst gälte er nicht.
        """
        if len(self.roh) > kat.PAGES_HOECHSTENS:
            raise Abbruch(f"Der Katalog hat {groesse(len(self.roh))}; Pages nimmt höchstens "
                          f"{groesse(kat.PAGES_HOECHSTENS)} je Datei.")
        # Ein Link kann nicht löschen: Was der neue Katalog nicht mehr nennt, liegt weiter im Bucket.
        liegen = {n: e["lager"]["bytes"] for _, k in self.alte.values() if k for n, e in k["kacheln"].items()}
        liegen.update({e["name"]: e["lager"]["bytes"] for e in self.k["kacheln"]})
        summe = sum(liegen.values()) + len(self.roh)
        if summe > self.grenzen.oracle:
            raise Abbruch(f"Oracle: {len(liegen)} Kacheln und der Katalog brauchen {groesse(summe)}, erlaubt sind "
                          f"{groesse(self.grenzen.oracle)}. Geschrieben ist nichts.")

    def plan(self) -> dict:
        if self.roh is None:
            return {"pages": [], "oracle": False, "katalog": ""}
        self._grenzen_pruefen()
        # Schon hier: Fehlt einem alten Release etwas, soll noch kein Projekt auf diesem Stand sein.
        self._anhaenge_pruefen()
        projekte = sorted(i for i, a in self.ablagen.items() if a["art"] == "stuecke" and self._projektdateien(i))
        self.melde(f"{self.tag}: Gebiet {self.k['gebiet']}, OSM-Stand {self.k['stand']}, "
                   f"{len(self.k['kacheln'])} Kacheln, {len(self.k['karten'])} Karten, "
                   f"{len(self.k['suchen'])} Adressdateien; Pages: {', '.join(projekte) or 'nichts'}.")
        return {"pages": projekte, "oracle": bool(self._oracle() and self.k["kacheln"]),
                "katalog": self.katalogprojekt}

    # --- Pages ---------------------------------------------------------

    def pages(self, projekt: str) -> bool:
        """Füllt ein Projekt; `False`, wenn es schon genau so daliegt."""
        if self.ablagen.get(projekt, {}).get("art") != "stuecke" or not self._projektdateien(projekt):
            raise Abbruch(f"Ein Pages-Projekt {projekt} nennt der Katalog nicht.")
        self._grenzen_pruefen()
        if self._marke_oben(projekt):
            self.melde(f"{projekt}: liegt schon genau so da, nichts zu tun.")
            return False
        self._cloudflare_da(projekt)
        je_buendel: dict[int, list] = {}
        for liste in ("karten", "suchen"):
            for e in self.k[liste]:
                if projekt in e["wo"]:
                    je_buendel.setdefault(e["buendel"][0], []).append((liste, e))
        pakete: dict[int, list] = {}
        for u in self._pakete(projekt):
            pakete.setdefault(u["buendel"][0], []).append(u)
        with tempfile.TemporaryDirectory(prefix="spiegel-", dir=self.arbeit) as t:
            ordner, tar = Path(t) / "ordner", Path(t) / "buendel.tar"
            ordner.mkdir()
            nutzlast = sum(d["bytes"] for _, _, d in self._projektdateien(projekt))
            groesstes = max([self.k["buendel"][n]["bytes"] for n in je_buendel]
                            + [self.k["unterschied_buendel"][n]["bytes"] for n in pakete])
            self._platz(f"{projekt}: {len(je_buendel) + len(pakete)} Bündel", nutzlast + groesstes)
            for nr, (nummer, teile) in enumerate(sorted(je_buendel.items()), 1):
                b = self.k["buendel"][nummer]
                self._platz(b["name"], b["bytes"] + sum(e["lager"]["bytes"] for _, e in teile), still=True)
                self.netz.pruefen(b["name"], self._github() + f"{b['tag']}/{b['name']}", b["bytes"], b["sha256"], tar)
                auspacken(tar, b["name"], teile, ordner)
                tar.unlink()
                self.melde(f"   {nr}/{len(je_buendel)} {b['name']}: {len(teile)} Dateien geprüft")
            for nummer, teile in sorted(pakete.items()):
                b = self.k["unterschied_buendel"][nummer]
                self._platz(b["name"], b["bytes"] + sum(u["bytes"] for u in teile), still=True)
                self.netz.pruefen(b["name"], self._github() + f"{b['tag']}/{b['name']}", b["bytes"], b["sha256"], tar)
                pakete_ablegen(tar, teile, ordner)
                tar.unlink()
                self.melde(f"   {b['name']}: {len(teile)} Pakete mit Unterschieden geprüft")
            (ordner / MARKE).write_text(self._marke(projekt) + "\n", encoding="ascii")
            self._ausrollen(ordner, projekt, lambda: self._marke_oben(projekt))
        return True

    def _github(self) -> str:
        return next(a["grund"] for a in self.k["ablagen"] if a["art"] == "buendel")

    def _platz(self, was: str, gebraucht: int, still: bool = False) -> None:
        frei = self.frei()
        if not still:
            self.melde(f"{was}: gebraucht werden bis zu {groesse(gebraucht)}, frei sind {groesse(frei)}.")
        if frei - gebraucht < self.grenzen.frei:
            raise Abbruch(f"{was}: Die Platte reicht nicht — frei sind {groesse(frei)}, gebraucht werden "
                          f"{groesse(gebraucht)}, und {groesse(self.grenzen.frei)} sollen frei bleiben.")

    def _cloudflare_da(self, projekt: str) -> None:
        for name in ("CLOUDFLARE_API_TOKEN", "CLOUDFLARE_ACCOUNT_ID"):
            self.geheimnis(name, f"für das Projekt {projekt}")

    def _ausrollen(self, ordner: Path, projekt: str, liegt_da) -> None:
        """Übergibt den Ordner an `wrangler` und wartet, bis die Adresse des Projekts ihn ausliefert."""
        # Eine Fassung ersetzt das ganze Projekt: Das letzte Nachsehen steht unmittelbar davor.
        if not kat.projekt_passt(self.k["ziel"], projekt):
            raise Abbruch(f"Das Projekt {projekt} passt nicht zum Ziel {self.k['ziel']}: Nur die für Testsätze tragen "
                          "das Wort test im Namen. Ausgerollt ist nichts.")
        befehl = [*shlex.split(self.umgebung.get("WRANGLER") or "wrangler"),
                  "pages", "deploy", str(ordner), "--project-name", projekt, "--branch", ZWEIG]
        # `wrangler` bekommt nur, was es braucht.
        umgebung = {n: w for n, w in self.umgebung.items() if n not in ("ORACLE_SCHREIBLINK", "GITHUB_TOKEN")}
        for pause in (30, 60, None):
            try:
                p = subprocess.Popen(befehl, cwd=ordner.parent, env=umgebung, stdin=subprocess.DEVNULL,
                                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                     encoding="utf-8", errors="replace")
            except OSError as f:
                raise Abbruch(f"wrangler lässt sich nicht starten ({type(f).__name__}).") from None
            with p:
                for zeile in p.stdout:
                    if zeile.strip():
                        self.melde(f"   wrangler: {zeile.rstrip()}")
            if p.returncode == 0:
                break
            if pause is None:
                raise Abbruch(f"{projekt}: wrangler scheitert dreimal; der Grund steht in den Zeilen darüber. Stimmen "
                              "Token, Kontonummer und Projektname? Derselbe Lauf setzt fort.")
            self.melde(f"   {projekt}: wrangler endet mit {p.returncode}, in {pause} s noch einmal.")
            self.uhr.warten(pause)
        for pause in (5, 10, 20, 40, 80, None):
            if liegt_da():
                self.melde(f"{projekt}: die neue Fassung liegt da.")
                return
            if pause is not None:
                self.uhr.warten(pause)
        raise Abbruch(f"{projekt}: wrangler meldet Erfolg, aber die Adresse des Projekts liefert die neue Fassung "
                      f"nicht. Heißt der Zweig für die Auslieferung „{ZWEIG}“, und stimmt die Adresse?")

    # --- Oracle --------------------------------------------------------

    def oracle(self) -> int:
        """Schreibt jede Kachel, die bei Oracle anders ist; Rückgabe: wie viele."""
        self._grenzen_pruefen()
        self._welt_markieren()
        grund = self._oracle()["grund"]
        kacheln = self.k["kacheln"]

        def vergleich(e: dict) -> dict | None:
            """`None`: liegt schon so da. Sonst, was Oracle über die liegende Datei sagt."""
            k = self.netz.kopf(f"Oracle, {e['name']}", grund + kat.oraclename(e)) or {}
            gleich = k.get("bytes") == e["lager"]["bytes"]
            return None if gleich and k.get("sha256") == e["lager"]["sha256"] else {**k, "gleich_lang": gleich}

        with ThreadPoolExecutor(self.grenzen.faeden) as pool:
            offen = [(e, k) for e, k in zip(kacheln, pool.map(vergleich, kacheln)) if k is not None]
        self.melde(f"Oracle: {len(kacheln) - len(offen)} von {len(kacheln)} Kacheln liegen schon so da.")
        if not offen:
            return 0
        schreiben = self._schreiblink()
        with tempfile.TemporaryDirectory(prefix="spiegel-", dir=self.arbeit) as t:
            da, fehlt = self._kacheln_pruefen(offen, Path(t))
            # Die kleinste zuerst: Eine Absage auf einen großen Rumpf sieht aus wie eine abgerissene Leitung.
            for e, md5 in sorted(da, key=lambda x: x[0]["lager"]["bytes"]) + fehlt:
                pfad = Path(t) / e["name"]
                if not pfad.exists():
                    self._platz(e["name"], e["lager"]["bytes"], still=True)
                    self._kachel_holen(e, pfad)
                self._hinauf(schreiben, grund, kat.oraclename(e), pfad, md5, e["lager"]["sha256"])
                pfad.unlink()
        self.melde(f"Oracle: {len(da) + len(fehlt)} Kacheln geschrieben und bestätigt.")
        return len(da) + len(fehlt)

    def _kachel_holen(self, e: dict, ziel: Path | None) -> str:
        return self.netz.pruefen(e["anhang"]["name"], f"{self._github()}{e['anhang']['tag']}/{e['anhang']['name']}",
                                 e["lager"]["bytes"], e["lager"]["sha256"], ziel)

    def _kacheln_pruefen(self, offen: list, ordner: Path) -> tuple[list, list]:
        """Rechnet **jede** Kachel nach, bevor die erste geschrieben wird.

        Was auf die Platte passt, bleibt liegen; was nicht, wird nur
        gerechnet und zum Schreiben noch einmal geholt. Doppelt laden kostet
        Minuten, ein halb erneuerter Bucket mit einer falschen Datei darin
        die Kacheln aller Nutzer.
        """
        self._platz(f"Oracle: {len(offen)} Kacheln zu holen", max(e["lager"]["bytes"] for e, _ in offen))
        da, fehlt = [], []
        for e, k in offen:
            bleibt = self.frei() - e["lager"]["bytes"] >= self.grenzen.frei
            pfad = ordner / e["name"]
            md5 = self._kachel_holen(e, pfad if bleibt else None)
            if k["gleich_lang"] and k.get("md5") == md5:
                pfad.unlink(missing_ok=True)
                self.melde(f"   {e['name']}: liegt schon so da")
                continue
            (da if bleibt else fehlt).append((e, md5))
        return da, fehlt

    def _hinauf(self, schreiben: str, lesen: str, name: str, pfad: Path, md5: str, sha256: str) -> None:
        """Ein Objekt überschreiben und über den Lese-Link nachsehen, ob es das neue ist."""
        self._welt_bleibt()
        laenge = pfad.stat().st_size
        kopf = {"Content-Length": str(laenge), "Content-Type": "application/octet-stream", "Content-MD5": md5,
                "opc-meta-sha256": sha256}
        try:
            if self.netz.frag(f"Oracle, {name}", schreiben + name, lambda a: True, "PUT", kopf, pfad) is None:
                raise Abbruch(f"Oracle, {name}: Der Server antwortet mit 404.")
        except Abbruch as f:
            raise Abbruch(f"{f}\nIst der Schreib-Link abgelaufen, erlaubt er das Schreiben, und darf sein Ersteller "
                          "überschreiben?") from None
        k = self.netz.kopf(f"Oracle, {name}", lesen + name) or {}
        # Was Oracle nicht nennt, kann nicht falsch sein; die Länge nennt es immer.
        if k.get("bytes") != laenge or (k["md5"] or md5) != md5 or (k["sha256"] or sha256) != sha256:
            raise Abbruch(f"Oracle hat {name} angenommen, nennt danach aber eine andere Datei.")
        self.melde(f"   {name}: {groesse(laenge)} geschrieben")

    def _text_hinauf(self, schreiben: str, name: str, roh: bytes) -> None:
        """Eine kleine Datei aus dem Speicher in den Bucket."""
        with tempfile.TemporaryDirectory(prefix="spiegel-", dir=self.arbeit) as t:
            pfad = Path(t) / name
            pfad.write_bytes(roh)
            self._hinauf(schreiben, self._oracle()["grund"], name, pfad,
                         base64.b64encode(hashlib.md5(roh, usedforsecurity=False).digest()).decode(),
                         hashlib.sha256(roh).hexdigest())

    # --- Der Katalog zuletzt -------------------------------------------

    def katalog(self, wo: str | None = None) -> bool:
        """Legt den Katalog aus, wenn jede Ablage liefert, was er verspricht; mit `wo` nur bei Oracle oder auf Pages."""
        self._grenzen_pruefen()
        hinten = [name for name, (roh, _) in self.alte.items() if roh != self.roh]
        offen = [name for name in hinten if wo in (None, "oracle" if name == "Oracle" else "pages")]
        if not offen:
            self.melde(f"Der Katalog liegt schon {'dort' if wo else 'überall'}, nichts zu tun.")
            return False
        # Auch vor `--wo oracle`: Sonst gälte bei Oracle der neue Katalog, und auf Pages käme er nie an.
        if self.katalogprojekt in hinten:
            self._cloudflare_da(self.katalogprojekt)
        schreiben = self._schreiblink() if "Oracle" in offen else ""
        self._anhaenge_pruefen()
        self._ablagen_pruefen()
        with tempfile.TemporaryDirectory(prefix="spiegel-", dir=self.arbeit) as t:
            ordner = Path(t) / "ordner"
            ordner.mkdir()
            (ordner / kat.NAME).write_bytes(self.roh)
            for name, url in kat.katalogorte(self.k):
                if name not in offen:
                    continue
                if name == "Oracle":
                    self._text_hinauf(schreiben, self.k["katalog"]["oracle"], self.roh)
                else:
                    self._ausrollen(ordner, name, lambda url=url: self.netz.holen("Katalog", url) == self.roh)
        self.melde(f"Der neue Katalog gilt auf {' und '.join(offen)}: {self.tag}, OSM-Stand {self.k['stand']}.")
        return True

    def _geaendert(self, liste: str, e: dict) -> bool:
        """Anders als in einem der Kataloge, die gerade ausliegen; ohne Katalog ist alles neu.

        Ein Paket mit Unterschieden führt immer zu genau diesem Katalog.
        """
        if liste == "unterschiede":
            return True
        for _, k in self.alte.values():
            alt = k[liste].get(e["name"]) if k else None
            if alt is None or alt["lager"]["sha256"] != e["lager"]["sha256"] or alt["wo"] != e["wo"]:
                return True
        return False

    def _anhaenge_pruefen(self) -> None:
        """Jeder Anhang, den der Katalog nennt, auch der aus einem alten Release, nach GitHubs Listen.

        Eine Liste je Release statt einer Frage je Datei. Dorthin weicht die
        App aus, wenn ein Spiegel ausfällt oder gerade erneuert wird.
        """
        soll, ganze, einzelne, zahl = kat.anhaenge(self.k), [], [], 0
        for tag in sorted({t for t, _ in soll}):
            oben, fehlt = self._anhaenge(tag), []
            for (t, name), (laenge, sha256) in soll.items():
                a = (oben or {}).get(name, {})
                if t == tag and (a.get("size"), a.get("digest")) != (laenge, f"sha256:{sha256}"):
                    fehlt.append(f"{tag}/{name}")
            zahl += len(fehlt)
            if oben is None:
                ganze.append(f"das ganze Release {tag} ({len(fehlt)} Anhänge): gelöscht oder nur ein Entwurf")
            else:
                einzelne += fehlt
        if zahl:
            raise Abbruch(f"Auf GitHub fehlen {zahl} Anhänge, die der neue Katalog nennt, oder sie sind anders; der "
                          "alte bleibt. Am PC noch einmal veröffentlichen:\n" + "\n".join((ganze + einzelne)[:10]))
        self.melde(f"GitHub: alle {len(soll)} Anhänge des Katalogs liegen da.")

    def _ablagen_pruefen(self) -> None:
        """Jede geänderte Datei per `HEAD`, je Ablage einige ganz; ein Mangel, und der alte Katalog bleibt."""
        fragen, proben = [], []
        for i, a in self.ablagen.items():
            alle = [(liste, e, r) for liste in kat.LISTEN for e in self.k[liste] if i in e["wo"]
                    for o in kat.orte(self.k, liste, e) if o["ablage"] == i for r in o["abrufe"]]
            alle += [("unterschiede", {**u, "name": kat.paketpfad(u)}, r) for u in self._pakete(i)
                     for o in kat.paketorte(self.k, u) if o["ablage"] == i for r in o["abrufe"]]
            if a["art"] == "stuecke" and alle and not self._marke_oben(i):
                raise Abbruch(f"{i} liefert nicht die Fassung dieses Katalogs. Der alte Katalog bleibt.")
            # Was auf GitHub liegt, sagen dessen Listen; hier zählt, dass ein Ausschnitt ankommt.
            if a["art"] != "buendel":
                fragen += [(i, e, r) for liste, e, r in alle if self._geaendert(liste, e)]
            proben += [(i, e, r) for _, e, r in verteilt(alle, self.grenzen.stichprobe)]

        def frage(x) -> str | None:
            i, e, r = x
            k = self.netz.kopf(f"{i}, {e['name']}", r["url"])
            if k is None:
                return f"{i}: {e['name']} fehlt"
            if k["bytes"] not in (None, r["bytes"]) or k["sha256"] not in (None, r["sha256"]):
                return f"{i}: {e['name']} ist nicht die neue Datei"
            return None

        with ThreadPoolExecutor(self.grenzen.faeden) as pool:
            maengel = [m for m in pool.map(frage, fragen) if m]
        if maengel:
            raise Abbruch(f"{len(maengel)} Dateien liegen nicht da, wie der neue Katalog sie nennt; der alte bleibt:\n"
                          + "\n".join(maengel[:10]))
        for i, e, r in proben:
            self.netz.pruefen(f"{i}, {e['name']}", r["url"], r["bytes"], r["sha256"], ab=r["ab"])
        self.melde(f"Ablagen geprüft: {len(fragen)} geänderte Dateien gefragt, {len(proben)} ganz geholt.")


def auspacken(tar: Path, name: str, teile: list, ordner: Path) -> None:
    """Legt die Dateien eines Bündels unter ihren Pages-Namen ab, jede und jedes Stück nachgerechnet.

    Der Pfad auf der Platte kommt aus dem geprüften Katalog, nie aus dem
    Bündel. Was der Katalog nicht mehr nennt, ist überholt und bleibt
    liegen; was nach keiner Regel in ein Bündel gehört, hält den Lauf an.
    """
    offen = {kat.pfad_im_buendel(liste, e): (liste, e) for liste, e in teile}
    try:
        with tarfile.open(tar, "r:") as t:
            for m in t:
                if not m.isreg() or not _IM_BUENDEL.fullmatch(m.name):
                    raise Abbruch(f"{name}: Der Eintrag {m.name[:60]!r} gehört nicht in ein Bündel.")
                if m.name not in offen:
                    continue
                liste, e = offen.pop(m.name)
                # An dieser Stelle holt die App die Datei, wenn sie auf GitHub ausweicht.
                if (m.offset_data, m.size) != (e["buendel"][1], e["lager"]["bytes"]):
                    raise Abbruch(f"{name}: {m.name} liegt nicht da, wo der Katalog es nennt.")
                _ablegen(t.extractfile(m), liste, e, ordner)
    except tarfile.TarError as f:
        raise Abbruch(f"{name} ist kein lesbares Bündel ({type(f).__name__}).") from None
    if offen:
        raise Abbruch(f"{name}: {', '.join(sorted(offen)[:5])} fehlt darin.")


def pakete_ablegen(tar: Path, teile: list, ordner: Path) -> None:
    """Legt Pakete mit Unterschieden unter ihren Pages-Namen ab, jedes nachgerechnet.

    Gelesen wird an der Stelle, die der Katalog nennt: Dort holt sie die App,
    wenn sie auf GitHub ausweicht.
    """
    with tar.open("rb") as f:
        for u in teile:
            f.seek(u["buendel"][1])
            # Höchstens 25 MiB, das prüft der gelesene Katalog.
            roh, ziel = f.read(u["bytes"]), ordner / kat.paketpfad(u)
            if hashlib.sha256(roh).hexdigest() != u["sha256"]:
                raise Abbruch(f"{kat.paketpfad(u)}: falsche Prüfsumme.")
            ziel.parent.mkdir(exist_ok=True)
            ziel.write_bytes(roh)


def _ablegen(quelle, liste: str, e: dict, ordner: Path) -> None:
    ganz = hashlib.sha256()
    for d in kat.pagesdateien(liste, e):
        ziel, summe, offen = ordner / d["pfad"], hashlib.sha256(), d["bytes"]
        ziel.parent.mkdir(exist_ok=True)
        with open(ziel, "wb") as f:
            while offen and (b := quelle.read(min(kat.MIB, offen))):
                for h in (ganz, summe):
                    h.update(b)
                f.write(b)
                offen -= len(b)
        if offen or summe.hexdigest() != d["sha256"]:
            raise Abbruch(f"{d['pfad']}: falsche Prüfsumme.")
    if ganz.hexdigest() != e["lager"]["sha256"]:
        raise Abbruch(f"{e['name']}: falsche Prüfsumme.")


# ---------------------------------------------------------------------
#  Das Node des Rechners
# ---------------------------------------------------------------------


def fassung(text: str) -> tuple | None:
    """`v22.19.0` als drei Zahlen, denn als Text läge 22.9 hinter 22.19; `None` für alles andere."""
    t = re.fullmatch(r"v?([0-9]+)\.([0-9]+)\.([0-9]+)", text.strip())
    return t and tuple(int(z) for z in t.groups())


def node_waehlen(ab: str, umgebung, melde: Ausgabe) -> None:
    """Sorgt dafür, dass die folgenden Schritte ein Node ab der Fassung `ab` finden, oder hält an."""
    verlangt = fassung(ab)
    if verlangt is None:
        raise Abbruch(f"--ab {ab}: keine Fassung der Form 22.19.0.")
    try:
        da = subprocess.run(["node", "--version"], env=dict(umgebung), stdin=subprocess.DEVNULL, capture_output=True,
                            encoding="utf-8", errors="replace").stdout.strip()
    except OSError:
        da = ""
    if (fassung(da) or ()) >= verlangt:
        melde(f"Node {da} im Pfad reicht, verlangt ist {ab}.")
        return
    speicher = umgebung.get("RUNNER_TOOL_CACHE", "").strip()
    # Die Marke legt der Rechner erst neben den Ordner, wenn er ganz ausgepackt ist.
    liegen = sorted((f, o / "x64" / "bin", (o / "x64.complete").is_file())
                    for o in (Path(speicher, "node").glob("*") if speicher else ()) if (f := fassung(o.name)))
    gut = [(f, ordner) for f, ordner, ganz in liegen if ganz and f >= verlangt and (ordner / "node").is_file()]
    if not gut:
        liste = ", ".join(".".join(map(str, f)) + ("" if ganz else " (nicht ganz)") for f, _, ganz in liegen)
        raise Abbruch(f"Das Node ist zu alt: {da or 'keines im Pfad'}, wrangler verlangt mindestens {ab}. Im "
                      f"Werkzeugspeicher des Rechners: {liste or 'nichts'}. Dieser Auftrag hat nichts geschrieben.")
    f, ordner = gut[-1]
    with open(umgebung["GITHUB_PATH"], "a", encoding="utf-8") as datei:
        datei.write(f"{ordner}\n")
    melde(f"Node {da or 'keines'} im Pfad, verlangt ist {ab}: Ab dem nächsten Schritt gilt {'.'.join(map(str, f))} "
          "aus dem Werkzeugspeicher.")


# ---------------------------------------------------------------------
#  Befehlszeile
# ---------------------------------------------------------------------


def ausfuehren(befehl: str, lauf: Lauf, projekt: str | None = None, wo: str | None = None) -> dict | None:
    """Ein Befehl; Rückgabe: der Plan, bei den übrigen nichts."""
    if befehl == "plan":
        return lauf.plan()
    if lauf.roh is None:
        return None
    if befehl == "alles":
        plan = lauf.plan()
        for p in plan["pages"]:
            lauf.pages(p)
        if plan["oracle"]:
            lauf.oracle()
        lauf.katalog()
    elif befehl == "pages":
        lauf.pages(projekt)
    elif befehl == "oracle":
        lauf.oracle()
    else:
        lauf.katalog(wo)
    return None


def main(argv: list[str], umgebung=os.environ, melde: Ausgabe | None = None, **mehr) -> int:
    if argv[:1] == ["--selbsttest"]:
        try:
            import spiegel_lauf_proben
        except ImportError:
            print("Die Proben liegen nicht neben diesem Skript, nur an seiner Quelle.", file=sys.stderr)
            return 2
        return spiegel_lauf_proben.selbsttest(argv[1:])
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("befehl", choices=("node", "plan", "pages", "oracle", "katalog", "alles"))
    p.add_argument("--release", metavar="TAG", help="das Release, für alles außer `node`")
    p.add_argument("--ab", metavar="FASSUNG", help="das älteste Node, das reicht, nur für `node`")
    p.add_argument("--projekt", help="das Pages-Projekt, nur für `pages`")
    p.add_argument("--wo", choices=("oracle", "pages"), help="nur dort auslegen, nur für `katalog`; sonst überall")
    p.add_argument("--arbeit", type=Path, help="Ordner für Zwischenstände (sonst der des Systems)")
    a = p.parse_args(argv)
    if (a.befehl == "node") != (a.ab is not None) or (a.befehl == "node") == (a.release is not None):
        p.error("`node` braucht --ab, jeder andere Befehl --release")
    if (a.befehl == "pages") != (a.projekt is not None):
        p.error("--projekt gehört zu `pages`, und nur dorthin")
    if a.wo and a.befehl != "katalog":
        p.error("--wo gehört zu `katalog`")
    melde = melde or Ausgabe()
    if a.arbeit:
        a.arbeit.mkdir(parents=True, exist_ok=True)
    try:
        if a.befehl == "node":
            node_waehlen(a.ab, umgebung, melde)
            return 0
        lauf = Lauf(a.release, umgebung, melde, arbeit=a.arbeit, **mehr)
        plan = ausfuehren(a.befehl, lauf, a.projekt, a.wo)
        if plan is not None:
            print(json.dumps(plan, ensure_ascii=False))
        return 0
    except Abbruch as f:
        text = str(f)
    except KeyboardInterrupt:
        melde("Angehalten. Derselbe Lauf setzt fort.")
        return 130
    except Exception as f:  # noqa: BLE001
        # Auch ein Fehler im Skript selbst geht durch `melde`: Sein Text kann eine Adresse tragen.
        melde(traceback.format_exc())
        text = f"Fehler im Skript: {type(f).__name__}"
    melde(f"FEHLER: {text}")
    if umgebung.get("GITHUB_ACTIONS") == "true":
        # So steht der Grund oben auf der Seite des Laufs, nicht nur im Protokoll.
        melde("::error title=Spiegeln::" + text.replace("%", "%25").replace("\n", "%0A"))
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
