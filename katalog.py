#!/usr/bin/env python3
"""Der Katalog der Auslieferung, `fassung` 2 — lesen, schreiben, prüfen, und wo jede Datei liegt.

# Was er ist

Die eine Datei, die sagt, welche Kacheln (`.rd5`), Kartenfelder
(`.pmtiles`) und Adressen (`.wto`) es gibt, wie sie im Lager liegen und
auf welchen Ablagen. Das Veröffentlichen am PC schreibt ihn, der Lauf
neben dieser Datei füllt danach Pages und Oracle, die App liest ihn.

**Nur Standardbibliothek, keine Importe:** Diese Datei liegt im
öffentlichen Kachel-Repo, neben dem Lauf, der die Ablagen füllt. Die
Namensregeln stehen hier und nur hier.

# Aufbau

Kopf: `fassung`, `erzeugt`, `ziel`, `gebiet`, `stand` (Tag des
OSM-Auszugs), `klassen`, `lizenz`, `katalog`, dann die Listen.

* `ziel`: `test` oder `welt`. Jedes hat eigene Pages-Projekte und einen
  eigenen Katalog; gemeinsam sind nur die Kacheln im Bucket, für zwei
  Sätze ist er zu klein. Dort hält `gehoert-welt.txt` jeden Testsatz auf.
* `katalog`: `{projekt, grund, oracle}`, das kleine Pages-Projekt, auf dem
  der Katalog selbst ausliegt, und sein Name im Bucket. Das Projekt trägt
  sonst nichts, denn Pages nimmt nur ganze Fassungen: Jede Karte darin
  wäre mit dem nächsten Katalog weg.

* `ablagen[]`: `{id, art, rang, grund}`. `art` ist `ganz` (große Dateien
  mit Range, Oracle), `stuecke` (höchstens 25 MiB, kein Range, Pages) oder
  `buendel` (Anhänge eines GitHub-Release). Rang 1 sind die Hauptspiegel,
  unter ihnen mischt die App; Rang 2 ist nur Rückfall.
* `buendel[]`: `{name, tag, bytes, sha256}`, ungepackte tar-Dateien.
* `kacheln[]`, `karten[]`, `suchen[]`: je Datei `name`, `block`, `bytes`
  und `sha256` der **ausgepackten** Form, `inhalt`, `osm_stand`,
  `gleich_mit`, `lager` (`{packung, bytes, sha256, stuecke}`), `wo` und
  der Platz im Release: Karten und Adressen `buendel: [Nummer, Versatz]`,
  Kacheln `anhang: {name, tag}`. Dazu die Felder, die jede Art allein hat
  (`minzoom`, `maxzoom`; `kopf`, `nachspann`, `bloecke`, `erzeugt_ms`, …).

`inhalt` ist die Summe, an der „liegt gleich“ hängt: bei der `.rd5` ohne
die 8 Byte Bauzeit, bei der Karte ohne den OSM-Stand in den Metadaten, bei den
Adressen die Datei selbst.

# Die Unterschiede (freiwillig)

Zwei weitere Kopffelder, stets beide oder keines; wer sie nicht kennt,
lädt jede geänderte Datei ganz.

* `unterschiede[]`: je Paket `block` (5°), `art` (`felder` oder
  `kacheln`), `von`, `bytes`, `sha256`, `buendel: [Nummer, Versatz]` und
  `wo`. Ein Paket ist ein ungepacktes tar. `von` nennt alte Kataloge mit
  ihrem `erzeugt`: Zu jeder Datei des Gebiets, die heute anders ist als in
  ihnen, liegt im Paket höchstens ein Unterschied (`.wtud`), der aus der
  alten Datei die heutige macht. Beide im ausgepackten Zustand, wie
  `sha256` sie nennt.
* `unterschied_buendel[]`: wie `buendel[]`; darin liegen die Pakete.

Welche Datei sie hat, sagt der App die SHA-256, und zu welchem Katalog sie
gehört, dessen `erzeugt`: Sie merkt sich je Datei den letzten, in dem die
Summe stand. Ein Paket lohnt, wenn es weniger wiegt als die Dateien, die es
bei ihr ersetzt. Fehlt ein Paket oder in ihm die Datei, passt die alte nicht oder
stimmen am Ende `bytes` und `sha256` nicht, lädt sie die Datei ganz.

Es sind Pakete und keine Einträge je Datei, weil der Katalog der Welt sonst
über die Grenze von Pages wüchse und ein Projekt über seine Dateizahl.

# Die feinen Höhen (freiwillig)

Nur wo Laserdaten belegt sind, rechnet die App fein. Ob eine Gradzelle fein
ist, passt in ein Bit; dafür gibt es zwei Felder:

* `laserbeleg` im Kopf: die SHA-256 der Zellenliste, nach der die feinen
  Zellen bestimmt sind. Fehlt sie, sagt der Katalog darüber nichts.
* `laser` an einer Kachel: ihre feinen Gradzellen, 25 Bit in 7 Hexziffern,
  klein. Bit 0 ist die Zelle unten links, Bit 4 die unten rechts, Bit 24 die
  oben rechts. Fehlt das Feld, ist die Kachel grob.

Am Telefon steht daraus `abdeckung.json` in kurzer Form: `{"laserbeleg":
"…", "kacheln": {"E10_N45.rd5": {"sha256": "…", "laser": "0000400"}}}`, nur
mit Kacheln, die eine feine Zelle haben (`laserliste`). Je Kachel trägt sie
die `sha256`, die dieser Katalog für die Datei nennt, so wie sie am Telefon
liegt. Passt sie dort nicht oder fehlt das Feld, sind die Höhen grob, und das
ist nie ein Fehler.

# Der OSM-Stand

Wegenetz, Karte und Adressen kommen aus demselben Auszug. Liegt eine Datei
unverändert weiter, trägt sie den Stand ihres Baus in `osm_stand` und in
`gleich_mit` den Stand, gegen den ihr Inhalt zuletzt als gleich geprüft
ist. Jeder Eintrag muss `osm_stand` = `stand` oder `gleich_mit` = `stand`
haben.

# Namen

| Ort | Name |
|---|---|
| Pages | `karte/E8_N50.<8>.pmtiles.xz`, `adressen/E8_N50.<8>.wto.xz`; über 25 MiB Stücke `….xz.1`, `.2` |
| Oracle | `kacheln/E5_N50.rd5`; `katalog.json` für die Welt, `katalog-test.json` für Testsätze |
| Release | `E5_N50-<8>.tar` (darin `karte/E8_N50.pmtiles.xz`), `E5_N50-<8>.rd5`, `katalog.json` |
| Unterschiede | auf Pages `unterschiede/E5_N50-felder.<8>.tar`, darin `karte/E8_N50.pmtiles.wtud`; im Release dieselben Pakete in `unterschiede-<8>.tar` |

`<8>` sind die ersten acht Zeichen der SHA-256 der Datei im Lager. Auf
Pages und im Release bekommt eine geänderte Datei so einen neuen Namen:
Wer mit einem alten Katalog fragt, bekommt 404 und nie falsche Bytes.

    python3 katalog.py pruefen <katalog.json>
    python3 katalog.py --selbsttest
"""

from __future__ import annotations

import copy
import hashlib
import json
import re
import sys
from pathlib import Path

FASSUNG = 2
#: So heißt er im Release, auf Pages und, für die Welt, im Bucket.
NAME = "katalog.json"
#: So heißt die Herkunftsliste neben den Kacheln; so liest sie die App.
HERKUNFT = "abdeckung.json"
#: Die Quelle, die eine Gradzelle in der App fein macht, und die, die eine ohne Beleg trägt.
FEIN, GROB = "sonny", "sonny_gemischt"
# So heißt eine Zelle. An einer feinen, die anders heißt, scheitert der Leser der Engine, und die ganze Liste gilt nicht.
ZELLNAME = re.compile(r"[NS][0-9]{1,9}[EW][0-9]{1,9}")
_ZELLTEILE = re.compile(r"([NS])([0-9]{1,9})([EW])([0-9]{1,9})")
#: Liegt sie im Bucket, gehören die Kacheln dort der Welt: Kein Testsatz schreibt mehr hinein.
WELTMARKE = "gehoert-welt.txt"

MIB = 1 << 20
#: Cloudflare Pages Free: 25 MiB je Datei, 20.000 Dateien je Projekt.
PAGES_HOECHSTENS = 25 * MIB
PAGES_DATEIEN = 20_000
#: Dateien, die der Spiegel-Lauf je Projekt dazulegt: seine Marke.
PAGES_DAZU = 1
#: So groß ist ein Stück; ein MiB Abstand zur Grenze.
STUECK = 24 * MIB
#: Der Kopf je Datei in einer tar-Datei; zugleich ihr Raster.
TAR_KOPF = 512

ARTEN_DER_ABLAGE = ("ganz", "stuecke", "buendel")
ENDUNG_DER_PACKUNG = {"xz": ".xz", "keine": ""}

#: Je Liste: Ordner im Lager, Endung, Kantenlänge des Blocks in Grad und
#: auf welchen Arten von Ablagen sie liegt.
LISTEN = {
    "kacheln": {"ordner": "kacheln", "endung": ".rd5", "breite": 5, "arten": ("ganz", "buendel")},
    "karten": {"ordner": "karte", "endung": ".pmtiles", "breite": 1, "arten": ("stuecke", "buendel")},
    "suchen": {"ordner": "adressen", "endung": ".wto", "breite": 1, "arten": ("stuecke", "buendel")},
}

KOPFFELDER = ("fassung", "erzeugt", "ziel", "gebiet", "stand", "klassen", "lizenz", "katalog",
              "ablagen", "buendel", "kacheln", "karten", "suchen")
ZIELE = ("test", "welt")
#: Freiwillig, und nur zusammen.
ZUSATZFELDER = ("unterschiede", "unterschied_buendel")
#: Je Art eines Pakets die Listen, deren Unterschiede darin liegen.
PAKETARTEN = {"felder": ("karten", "suchen"), "kacheln": ("kacheln",)}

_FELD = re.compile(r"([EW])(\d{1,3})_([NS])(\d{1,2})")
_SUMME = re.compile(r"[0-9a-f]{64}")
#: 25 Bit in 7 Hexziffern; ohne ein Bit fehlt das Feld.
_LASER = re.compile(r"(?!0{7})[01][0-9a-f]{6}")
_TAG = re.compile(r"\d{4}-[01]\d-[0-3]\d")
_ZEIT = re.compile(r"\d{4}-[01]\d-[0-3]\dT[0-2]\d:[0-5]\d:[0-5]\dZ")
_PROJEKT = re.compile(r"[a-z0-9][a-z0-9-]*")
_BUCKETNAME = re.compile(r"katalog(-[a-z]+)?\.json")


class Katalogfehler(ValueError):
    """Der Katalog ist nicht zu brauchen; `maengel` nennt jeden Grund im Klartext."""

    def __init__(self, maengel):
        self.maengel = [maengel] if isinstance(maengel, str) else list(maengel)
        mehr = len(self.maengel) - 20
        super().__init__("\n".join(self.maengel[:20]) + (f"\n… und {mehr} weitere" if mehr > 0 else ""))


# ---------------------------------------------------------------------
#  Namen und Orte
# ---------------------------------------------------------------------


def feldname(lon: int, lat: int) -> str:
    return f"{'E' if lon >= 0 else 'W'}{abs(lon)}_{'N' if lat >= 0 else 'S'}{abs(lat)}"


def feldgrade(name: str, breite: int = 1) -> tuple[int, int]:
    """`E8_N50` -> (8, 50), die Südwestecke; nur die Schreibweise, die `feldname` erzeugt."""
    t = _FELD.fullmatch(name)
    if t:
        lon = int(t[2]) * (1 if t[1] == "E" else -1)
        lat = int(t[4]) * (1 if t[3] == "N" else -1)
        if (lon % breite == 0 and lat % breite == 0 and -180 <= lon <= 180 - breite
                and -90 <= lat <= 90 - breite and feldname(lon, lat) == name):
            return lon, lat
    raise Katalogfehler(f"{name}: kein Feld von {breite} Grad")


def gebiet_von(block: str) -> str:
    """Das 5°-Gebiet, in dem ein 1°-Feld liegt: `W1_N34` -> `W5_N30`."""
    lon, lat = feldgrade(block)
    return feldname(lon // 5 * 5, lat // 5 * 5)


def kurz(sha256: str) -> str:
    return sha256[:8]


def lagername(eintrag: dict) -> str:
    """`E8_N50.pmtiles.xz` — der Dateiname im Lager, ohne Prüfsumme."""
    return eintrag["name"] + ENDUNG_DER_PACKUNG[eintrag["lager"]["packung"]]


def pfad_im_buendel(liste: str, eintrag: dict) -> str:
    return f"{LISTEN[liste]['ordner']}/{lagername(eintrag)}"


def buendelname(gebiet: str, sha256: str, teil: int = 1) -> str:
    """`E5_N50-1a2b3c4d.tar`; ein zu großes Bündel hat mehrere Teile: `E5_N50-2-….tar`."""
    return f"{gebiet}{'' if teil == 1 else f'-{teil}'}-{kurz(sha256)}.tar"


def anhangname(eintrag: dict) -> str:
    """Der Name einer `.rd5` im Release: `E5_N50-1a2b3c4d.rd5`."""
    return f"{eintrag['block']}-{kurz(eintrag['lager']['sha256'])}.rd5"


def paketpfad(paket: dict) -> str:
    """Der Name eines Pakets auf Pages und in seinem Bündel."""
    return f"unterschiede/{paket['block']}-{paket['art']}.{kurz(paket['sha256'])}.tar"


def pfad_im_paket(liste: str, name: str) -> str:
    return f"{LISTEN[liste]['ordner']}/{name}.wtud"


def paket_fuer(k: dict, liste: str, eintrag: dict, von: str) -> dict | None:
    """Das Paket, in dem stehen kann, was aus der Datei des Katalogs `von` die heutige macht."""
    block = eintrag["block"] if liste == "kacheln" else gebiet_von(eintrag["block"])
    return next((u for u in k.get("unterschiede", ())
                 if u["block"] == block and von in u["von"] and liste in PAKETARTEN[u["art"]]), None)


def oraclename(eintrag: dict) -> str:
    """Fester Name ohne Prüfsumme: Ein Link kann nicht löschen, also überschreibt die neue Fassung die alte."""
    return f"kacheln/{eintrag['name']}"


def projekt_passt(ziel: str, projekt: str) -> bool:
    """Ein Pages-Projekt für Testsätze trägt `test` als Wort im Namen, eines der Welt nie."""
    return ("test" in projekt.split("-")) == (ziel == "test")


def linkkennung(link: str) -> str:
    """Die Kennung in einem Link auf den Bucket: Wer sie kennt, darf, was der Link darf."""
    t = re.search(r"/p/([^/]+)/", link)
    return t[1] if t else link


def eimer(link: str) -> tuple | None:
    """`(Namespace, Bucket)` einer Adresse bei Oracle; `None` für jede andere."""
    t = re.search(r"/p/[^/]+/n/([^/]+)/b/([^/]+)/o/", link)
    return t and t.groups()


def absage(rumpf: bytes) -> str:
    """Was Oracle mit einem 404 meint: leer, wenn das Objekt fehlt, sonst der Grund.

    Denselben 404 gibt es für einen Link, der nicht mehr gilt; auseinander
    hält beides nur der Rumpf. Ist er nicht zu lesen, ist nicht belegt, dass
    etwas fehlt.
    """
    try:
        grund = json.loads(rumpf.decode("utf-8")).get("code")
    except (ValueError, AttributeError):
        grund = None
    if grund == "ObjectNotFound":
        return ""
    return grund if isinstance(grund, str) and re.fullmatch(r"[A-Za-z]{1,60}", grund) else "ohne Grund"


def katalogorte(k: dict) -> list[tuple[str, str]]:
    """Wo der Katalog auf den Hauptspiegeln ausliegt: `(Name, Adresse)`, in der Folge, in der er geschrieben wird."""
    c = k["katalog"]
    return ([("Oracle", a["grund"] + c["oracle"]) for a in k["ablagen"] if a["art"] == "ganz"]
            + [(c["projekt"], c["grund"] + NAME)])


def stuecklaengen(laenge: int) -> list[int]:
    """Die Längen der Stücke auf Pages; leer, wenn die Datei am Stück passt."""
    if laenge <= PAGES_HOECHSTENS:
        return []
    ganze, rest = divmod(laenge, STUECK)
    return [STUECK] * ganze + ([rest] if rest else [])


def lagerangaben(pfad: Path, packung: str) -> dict:
    """`{packung, bytes, sha256, stuecke?}` einer Datei, wie sie im Lager liegt."""
    laengen = stuecklaengen(Path(pfad).stat().st_size)
    ganz, stuecke, gesamt = hashlib.sha256(), [], 0
    with open(pfad, "rb") as f:
        for laenge in laengen or [None]:
            stueck, offen = hashlib.sha256(), laenge
            while offen is None or offen:
                b = f.read(MIB if offen is None else min(MIB, offen))
                if not b:
                    break
                ganz.update(b)
                stueck.update(b)
                gesamt += len(b)
                offen = None if offen is None else offen - len(b)
            if laenge is not None:
                stuecke.append({"bytes": laenge, "sha256": stueck.hexdigest()})
    angaben = {"packung": packung, "bytes": gesamt, "sha256": ganz.hexdigest()}
    if stuecke:
        angaben["stuecke"] = stuecke
    return angaben


def pagesdateien(liste: str, eintrag: dict) -> list[dict]:
    """Was von einem Eintrag auf Pages liegt: `[{pfad, ab, bytes, sha256}]`, in Reihenfolge."""
    d, lager = LISTEN[liste], eintrag["lager"]
    pfad = (f"{d['ordner']}/{eintrag['block']}.{kurz(lager['sha256'])}{d['endung']}"
            f"{ENDUNG_DER_PACKUNG[lager['packung']]}")
    stuecke = lager.get("stuecke")
    if not stuecke:
        return [{"pfad": pfad, "ab": 0, "bytes": lager["bytes"], "sha256": lager["sha256"]}]
    aus, ab = [], 0
    for nr, s in enumerate(stuecke, 1):
        aus.append({"pfad": f"{pfad}.{nr}", "ab": ab, "bytes": s["bytes"], "sha256": s["sha256"]})
        ab += s["bytes"]
    return aus


def orte(k: dict, liste: str, eintrag: dict) -> list[dict]:
    """Jeder Ort eines Eintrags, nach Rang: `{ablage, rang, abrufe: [{url, ab, bytes, sha256}]}`.

    Die Abrufe hintereinandergehängt geben die Datei im Lager. `ab` ist der
    Versatz in der Datei hinter der Adresse: Steht er da, holt die App
    `bytes` Byte ab `ab` mit Range; `None` heißt, die Datei ist das Stück.
    """
    lager, aus = eintrag["lager"], []
    for a in k["ablagen"]:
        if a["id"] not in eintrag["wo"]:
            continue
        ganz = {"ab": None, "bytes": lager["bytes"], "sha256": lager["sha256"]}
        if a["art"] == "stuecke":
            abrufe = [{"url": a["grund"] + s["pfad"], "ab": None, "bytes": s["bytes"], "sha256": s["sha256"]}
                      for s in pagesdateien(liste, eintrag)]
        elif a["art"] == "ganz":
            abrufe = [{"url": a["grund"] + oraclename(eintrag), **ganz}]
        elif liste == "kacheln":
            abrufe = [{"url": f"{a['grund']}{eintrag['anhang']['tag']}/{eintrag['anhang']['name']}", **ganz}]
        else:
            nummer, versatz = eintrag["buendel"]
            b = k["buendel"][nummer]
            abrufe = [{"url": f"{a['grund']}{b['tag']}/{b['name']}", **ganz, "ab": versatz}]
        aus.append({"ablage": a["id"], "rang": a["rang"], "abrufe": abrufe})
    return sorted(aus, key=lambda o: o["rang"])


def paketorte(k: dict, paket: dict) -> list[dict]:
    """Jeder Ort eines Pakets, wie `orte`."""
    aus = []
    for a in k["ablagen"]:
        if a["id"] in paket["wo"]:
            abruf = {"url": a["grund"] + paketpfad(paket), "ab": None, "bytes": paket["bytes"],
                     "sha256": paket["sha256"]}
            if a["art"] == "buendel":
                nummer, versatz = paket["buendel"]
                b = k["unterschied_buendel"][nummer]
                abruf |= {"url": f"{a['grund']}{b['tag']}/{b['name']}", "ab": versatz}
            aus.append({"ablage": a["id"], "rang": a["rang"], "abrufe": [abruf]})
    return sorted(aus, key=lambda o: o["rang"])


def herkunft_hat_form(x) -> bool:
    """Ist das eine Herkunftsliste, wie sie am PC im Satz liegt?"""
    return (isinstance(x, dict) and isinstance(x.get("kacheln"), dict) and isinstance(x.get("nennungen"), list)
            and all(isinstance(e, dict) and isinstance(e.get("sha256"), str) and isinstance(e.get("zellen"), dict)
                    and all(isinstance(z, dict) and (z.get("quelle") != FEIN or bool(ZELLNAME.fullmatch(n)))
                            for n, z in e["zellen"].items()) for e in x["kacheln"].values()))


def laserbits(name: str, zellen: dict) -> str | None:
    """`laser` einer Kachel aus ihren Zellen in der Herkunftsliste; `None` ohne eine feine Zelle.

    Eine Zelle außerhalb der Kachel zählt nicht: Auch die Engine rechnet
    dort nie nach ihr. Steht eine Zelle in zwei Schreibweisen da und nicht
    jedes Mal gleich, ist sie grob, auch wie in der Engine.
    """
    west, sued = feldgrade(name.removesuffix(".rd5"), 5)
    bits = strittig = 0
    gesehen = {}
    for z, x in zellen.items():
        if t := _ZELLTEILE.fullmatch(z):
            lat, lon = int(t[2]) * (1 if t[1] == "N" else -1), int(t[4]) * (1 if t[3] == "E" else -1)
            if 0 <= lat - sued < 5 and 0 <= lon - west < 5:
                bit = 1 << 5 * (lat - sued) + lon - west
                if x.get("quelle") == FEIN:
                    bits |= bit
                if gesehen.setdefault(bit, x) != x:
                    strittig |= bit
    bits &= ~strittig
    return f"{bits:07x}" if bits else None


def laserliste(k: dict, alt, da: dict) -> dict | None:
    """Die kurze `abdeckung.json`, die am Telefon neben die Kacheln kommt; `None`: Es bleibt, was dort liegt.

    Es gilt der Katalog, auch für Kacheln, die noch nicht da sind. Nur wo
    eine Kachel am Telefon (`da`: Name → SHA-256) die Summe aus der alten
    Liste trägt und nicht die des Katalogs, bleibt ihr alter Eintrag; galten
    damals andere Belege, nur mit den Zellen, die auch der Katalog fein
    nennt. `alt` ist die Liste, die dort liegt, in kurzer oder langer Form.
    """
    if "laserbeleg" not in k:
        return None
    heute = {e["name"]: (e["sha256"], e.get("laser")) for e in k["kacheln"]}
    aus = {n: {"sha256": s, "laser": x} for n, (s, x) in heute.items() if x}
    for n, e in (alt["kacheln"].items() if _laserliste_hat_form(alt) else ()):
        s, neu = heute.get(n, (None, None))
        if not da.get(n) == e["sha256"] != s:
            continue
        x = laserbits(n, e["zellen"]) if "zellen" in e else e.get("laser")
        if x and alt.get("laserbeleg") != k["laserbeleg"]:
            gemeinsam = int(x, 16) & int(neu or "0", 16)
            x = f"{gemeinsam:07x}" if gemeinsam else None
        aus.pop(n, None)
        if x:
            aus[n] = {"sha256": e["sha256"], "laser": x}
    return {"laserbeleg": k["laserbeleg"], "kacheln": aus}


def _laserliste_hat_form(x) -> bool:
    """Eine Liste, kurz oder lang, deren Kacheln `laserliste` lesen kann."""
    if herkunft_hat_form(x):
        return all(_kachelname(n) and "laser" not in e for n, e in x["kacheln"].items())
    return (isinstance(x, dict) and isinstance(x.get("kacheln"), dict)
            and all(_kachelname(n) and isinstance(e, dict) and isinstance(e.get("sha256"), str) and "zellen" not in e
                    and ("laser" not in e or _laser(e["laser"])) for n, e in x["kacheln"].items()))


def _kachelname(name: str) -> bool:
    try:
        return name.endswith(".rd5") and bool(feldgrade(name.removesuffix(".rd5"), 5))
    except Katalogfehler:
        return False


def _laser(x) -> bool:
    return isinstance(x, str) and bool(_LASER.fullmatch(x))


def anhaenge(k: dict) -> dict:
    """Jeder Anhang, den der Katalog nennt: `{(tag, name): (bytes, sha256)}`."""
    aus = {(b["tag"], b["name"]): (b["bytes"], b["sha256"])
           for b in [*k["buendel"], *k.get("unterschied_buendel", ())]}
    for e in k["kacheln"]:
        aus[e["anhang"]["tag"], e["anhang"]["name"]] = (e["lager"]["bytes"], e["lager"]["sha256"])
    return aus


# ---------------------------------------------------------------------
#  Schreiben und lesen
# ---------------------------------------------------------------------


def schreiben(k: dict) -> bytes:
    """Byte-fest: feste Folge der Kopffelder, Listen nach Name, Schlüssel sortiert, je Eintrag eine Zeile.

    Derselbe Inhalt gibt dieselben Bytes, in welcher Folge er auch
    zusammenkam. `buendel` bleibt in seiner Folge, denn die Einträge nennen
    die Nummer. Nur ASCII, Umlaute als `\\u00fc`: Android hält einen Text
    nur dann mit einem Byte je Zeichen, sonst braucht er doppelt so viel
    Speicher.
    """
    def zeile(x) -> str:
        return json.dumps(x, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False)

    fremd = sorted(set(k) - set(KOPFFELDER))
    teile = []
    for feld in [f for f in KOPFFELDER if f in k] + fremd:
        wert = k[feld]
        if feld in LISTEN:
            wert = sorted(wert, key=lambda e: e["name"])
        elif feld == "unterschiede":
            wert = sorted(wert, key=lambda u: (u["block"], u["art"], u["von"]))
        if isinstance(wert, list) and wert:
            text = "[\n" + ",\n".join(zeile(e) for e in wert) + "\n]"
        else:
            text = zeile(wert)
        teile.append(f"{zeile(feld)}:{text}")
    return ("{\n" + ",\n".join(teile) + "\n}\n").encode("utf-8")


def _ohne_doppelte(paare):
    d = dict(paare)
    if len(d) != len(paare):
        namen = [n for n, _ in paare]
        raise Katalogfehler(f"ein Schlüssel steht doppelt: {sorted({n for n in namen if namen.count(n) > 1})}")
    return d


def lesen(roh: bytes) -> dict:
    """Liest und prüft; alles, was nicht ganz stimmt, ist ein `Katalogfehler`."""
    def unzahl(s):
        raise Katalogfehler(f"{s} ist keine Zahl eines Katalogs")
    try:
        k = json.loads(roh.decode("utf-8"), object_pairs_hook=_ohne_doppelte, parse_constant=unzahl)
    except (UnicodeDecodeError, json.JSONDecodeError) as f:
        raise Katalogfehler(f"kein lesbarer Katalog: {f}") from None
    pruefen(k)
    return k


# ---------------------------------------------------------------------
#  Prüfen
# ---------------------------------------------------------------------


def _ganz(x, mindestens: int = 0) -> bool:
    return isinstance(x, int) and not isinstance(x, bool) and x >= mindestens


def _summe(x) -> bool:
    return isinstance(x, str) and _SUMME.fullmatch(x) is not None


def _text(x) -> bool:
    return isinstance(x, str) and x.strip() != ""


def _tag(x) -> bool:
    return isinstance(x, str) and _TAG.fullmatch(x) is not None


def _grund(x) -> bool:
    """Eine Adresse, an die ein Pfad angehängt wird."""
    return isinstance(x, str) and x.startswith(("https://", "http://127.0.0.1:")) and x.endswith("/")


def _doppelte(namen) -> list:
    gesehen, doppelt = set(), set()
    for n in namen:
        (doppelt if n in gesehen else gesehen).add(n)
    return sorted(doppelt, key=str)


def _ablagen_pruefen(ablagen, m) -> dict:
    gut = {}
    for a in ablagen:
        wer = f"Ablage {a.get('id') if isinstance(a, dict) else a!r}"
        if not isinstance(a, dict) or not _text(a.get("id")):
            m.append(f"{wer}: ohne id")
            continue
        if a.get("art") not in ARTEN_DER_ABLAGE:
            m.append(f"{wer}: art {a.get('art')!r}, erlaubt sind {', '.join(ARTEN_DER_ABLAGE)}")
        if not _ganz(a.get("rang"), 1):
            m.append(f"{wer}: rang {a.get('rang')!r} ist keine Zahl ab 1")
        if not _grund(a.get("grund")):
            m.append(f"{wer}: grund muss mit https:// beginnen und mit / enden")
        if a["id"] in gut:
            m.append(f"{wer}: steht doppelt")
        gut[a["id"]] = a
    return gut


def _buendel_pruefen(buendel, m, vorn: str = r"[EW]\d+_[NS]\d+") -> None:
    for i, b in enumerate(buendel):
        if not isinstance(b, dict):
            m.append(f"Bündel {i}: kein Objekt")
            continue
        for feld, gut in (("name", _text), ("tag", _text), ("sha256", _summe), ("bytes", lambda x: _ganz(x, 1))):
            if not gut(b.get(feld)):
                m.append(f"Bündel {i} ({b.get('name')}): {feld} fehlt oder ist unbrauchbar: {b.get(feld)!r}")
        t = re.fullmatch(rf"{vorn}(?:-[2-9])?-([0-9a-f]{{8}})\.tar", str(b.get("name")))
        if not t or (_summe(b.get("sha256")) and t[1] != kurz(b["sha256"])):
            m.append(f"Bündel {i}: der Name {b.get('name')} trägt nicht Gebiet und Prüfsumme")
    for d in _doppelte((b.get("tag"), b.get("name")) for b in buendel if isinstance(b, dict)):
        m.append(f"Bündel {d[1]}: steht doppelt")


def _lager_pruefen(wer, liste, e, m) -> bool:
    lager = e.get("lager")
    if not isinstance(lager, dict):
        m.append(f"{wer}: lager fehlt")
        return False
    vorher = len(m)
    if lager.get("packung") not in ENDUNG_DER_PACKUNG:
        m.append(f"{wer}: Packung {lager.get('packung')!r} kennt der Katalog nicht")
    if not _ganz(lager.get("bytes"), 1):
        m.append(f"{wer}: lager.bytes {lager.get('bytes')!r}")
    if not _summe(lager.get("sha256")):
        m.append(f"{wer}: lager.sha256 ist keine SHA-256 (64 Hexziffern)")
    if len(m) > vorher:
        return False
    if lager["packung"] == "keine" and (lager["bytes"], lager["sha256"]) != (e.get("bytes"), e.get("sha256")):
        m.append(f"{wer}: ungepackt, aber Länge oder Summe im Lager weichen von der Datei ab")
    if "stuecke" in LISTEN[liste]["arten"]:
        stuecke = lager.get("stuecke") or []
        ist = [s.get("bytes") if isinstance(s, dict) else None for s in stuecke]
        if ist != stuecklaengen(lager["bytes"]):
            m.append(f"{wer}: die Stücke {ist} passen nicht zu {lager['bytes']} Byte")
        elif not all(_summe(s.get("sha256")) for s in stuecke):
            m.append(f"{wer}: ein Stück ohne SHA-256")
    return len(m) == vorher


def _kachel_pruefen(wer, e, m) -> None:
    """Kopf, Blöcke und Nachspann decken die `.rd5` lückenlos."""
    teile = [e.get("kopf")] + list(e.get("bloecke") or []) + [e.get("nachspann")]
    ab = 0
    for t in teile:
        if not (isinstance(t, dict) and _ganz(t.get("ab")) and _ganz(t.get("bytes")) and _summe(t.get("sha256"))):
            m.append(f"{wer}: Kopf, Nachspann oder ein Block ohne ab, bytes, sha256")
            return
        if t["ab"] != ab:
            m.append(f"{wer}: ein Teil beginnt bei {t['ab']}, der vorige endet bei {ab}")
            return
        ab += t["bytes"]
    if ab != e.get("bytes"):
        m.append(f"{wer}: Kopf, Blöcke und Nachspann geben {ab} Byte, die Datei hat {e.get('bytes')}")


def _plaetze_pruefen(buendel, belegt: dict, m) -> None:
    """`belegt`: Bündel → `[(von, bis, wer)]`. Nichts überdeckt sich, nichts ragt hinaus, keines ist leer."""
    for nummer, stellen in belegt.items():
        b, ende = buendel[nummer], 0
        for von, bis, wer in sorted(stellen):
            if von < ende + TAR_KOPF or von % TAR_KOPF:
                m.append(f"{wer}: Versatz {von} in {b.get('name')} trifft den Eintrag davor oder keinen Anfang")
            ende = bis
        if _ganz(b.get("bytes")) and ende > b["bytes"]:
            m.append(f"{stellen[-1][2]}: endet bei {ende}, das Bündel {b.get('name')} hat {b['bytes']} Byte")
    for i in set(range(len(buendel))) - set(belegt):
        m.append(f"Bündel {buendel[i].get('name') if isinstance(buendel[i], dict) else i}: "
                 "kein Eintrag liegt darin")


def _unterschiede_pruefen(k, ablagen, m) -> None:
    if not all(isinstance(k.get(f), list) for f in ZUSATZFELDER):
        m.append(f"{' und '.join(ZUSATZFELDER)} gehören zusammen, und beide sind Listen")
        return
    _buendel_pruefen(k["unterschied_buendel"], m, "unterschiede")
    belegt: dict[int, list] = {}
    wege = []
    for u in k["unterschiede"]:
        if not isinstance(u, dict):
            m.append(f"unterschiede: {u!r} ist kein Objekt")
            continue
        wer = f"Unterschiede {u.get('block')}, {u.get('art')}, von {u.get('von')}"
        try:
            feldgrade(str(u.get("block")), 5)
        except Katalogfehler as f:
            m.append(f"{wer}: block {f}")
        if u.get("art") not in PAKETARTEN:
            m.append(f"{wer}: die Art kennt der Katalog nicht")
        # Ein Paket führt von einem älteren Katalog zu diesem.
        von = u.get("von") if isinstance(u.get("von"), list) else []
        if not von or not all(isinstance(v, str) and _ZEIT.fullmatch(v) and v < str(k["erzeugt"]) for v in von):
            m.append(f"{wer}: von nennt keinen Zeitpunkt oder einen, der nicht vor {k['erzeugt']} liegt")
        wege += [(u.get("block"), u.get("art"), v) for v in von]
        if not (_ganz(u.get("bytes"), 1) and u["bytes"] <= PAGES_HOECHSTENS):
            m.append(f"{wer}: bytes {u.get('bytes')!r}, erlaubt sind 1 bis {PAGES_HOECHSTENS}")
        if not _summe(u.get("sha256")):
            m.append(f"{wer}: sha256 ist keine SHA-256 (64 Hexziffern)")
        wo = u.get("wo")
        if not isinstance(wo, list) or not wo or _doppelte(wo):
            m.append(f"{wer}: wo {wo!r} nennt keine Ablage oder eine doppelt")
        elif any(ablagen.get(i, {}).get("art") not in ("stuecke", "buendel") for i in wo):
            m.append(f"{wer}: wo {wo!r} nennt eine Ablage, die keine Pakete trägt")
        b = u.get("buendel")
        if not (isinstance(b, list) and len(b) == 2 and _ganz(b[0]) and _ganz(b[1])):
            m.append(f"{wer}: buendel {b!r} ist nicht [Nummer, Versatz]")
        elif b[0] >= len(k["unterschied_buendel"]):
            m.append(f"{wer}: Bündel {b[0]} gibt es nicht")
        elif _ganz(u.get("bytes"), 1):
            belegt.setdefault(b[0], []).append((b[1], b[1] + u["bytes"], wer))
    for d in _doppelte(wege):
        m.append(f"Unterschiede {d[0]}, {d[1]}, von {d[2]}: steht doppelt")
    _plaetze_pruefen(k["unterschied_buendel"], belegt, m)


def _laser_pruefen(k, m) -> None:
    """`laserbeleg` und `laser`: freiwillig, aber nur zusammen lesbar."""
    if "laserbeleg" in k and not _summe(k["laserbeleg"]):
        m.append("laserbeleg ist keine SHA-256 (64 Hexziffern)")
    for e in k["kacheln"]:
        if not isinstance(e, dict) or "laser" not in e:
            continue
        if not _laser(e["laser"]):
            m.append(f"{e.get('name')}: laser {e['laser']!r}, erlaubt sind 25 Bit in 7 kleinen Hexziffern, nicht alle null")
        elif "laserbeleg" not in k:
            m.append(f"{e.get('name')}: laser ohne laserbeleg im Kopf, die Engine hielte jede Zelle für grob")


def pruefen(k) -> None:
    """Alle Regeln; wirft `Katalogfehler` mit allen Mängeln auf einmal."""
    if not isinstance(k, dict):
        raise Katalogfehler("der Katalog ist kein Objekt")
    if k.get("fassung") != FASSUNG:
        raise Katalogfehler(f"fassung {k.get('fassung')!r}, gelesen wird {FASSUNG}")
    m = [f"das Kopffeld {f} fehlt" for f in KOPFFELDER if f not in k]
    m += [f"{f} ist keine Liste" for f in ("ablagen", "buendel", *LISTEN) if f in k and not isinstance(k[f], list)]
    if m:
        raise Katalogfehler(m)
    if not _tag(k["stand"]):
        m.append(f"stand {k['stand']!r} ist kein Tag (JJJJ-MM-TT)")
    if not _text(k["gebiet"]):
        m.append("gebiet ist leer")
    # Verglichen wird sie als Text: Nur in einer Schreibweise heißt größer auch später.
    if not (isinstance(k["erzeugt"], str) and _ZEIT.fullmatch(k["erzeugt"])):
        m.append(f"erzeugt {k['erzeugt']!r} ist kein Zeitpunkt (JJJJ-MM-TTThh:mm:ssZ)")
    m += [f"{f} ist kein Objekt" for f in ("klassen", "lizenz", "katalog") if not isinstance(k[f], dict)]
    if k["ziel"] not in ZIELE:
        m.append(f"ziel {k['ziel']!r}, erlaubt sind {' und '.join(ZIELE)}")
    ablagen = _ablagen_pruefen(k["ablagen"], m)
    if isinstance(k["katalog"], dict):
        projekt = k["katalog"].get("projekt")
        if not (isinstance(projekt, str) and _PROJEKT.fullmatch(projekt)) or not _grund(k["katalog"].get("grund")):
            m.append("katalog nennt kein Projekt oder keine Adresse, die mit https:// beginnt und mit / endet")
        elif projekt in ablagen:
            m.append(f"katalog: {projekt} trägt schon Dateien; der Katalog braucht ein eigenes Projekt")
        name = k["katalog"].get("oracle")
        if not (isinstance(name, str) and _BUCKETNAME.fullmatch(name)) or (name == NAME) != (k["ziel"] == "welt"):
            m.append(f"katalog: im Bucket heißt er {name!r}; {NAME} ist der Name der Welt, ein Testsatz braucht einen "
                     "anderen")
        for i in [projekt, *(i for i, a in ablagen.items() if a.get("art") == "stuecke")]:
            if isinstance(i, str) and not projekt_passt(k["ziel"], i):
                m.append(f"das Projekt {i} passt nicht zum Ziel {k['ziel']}: Nur die für Testsätze tragen das Wort "
                         "test im Namen")
    _buendel_pruefen(k["buendel"], m)

    belegt: dict[int, list] = {}
    for liste, d in LISTEN.items():
        for e in k[liste]:
            if not isinstance(e, dict) or not _text(e.get("name")):
                m.append(f"{liste}: ein Eintrag ohne name")
                continue
            wer = e["name"]
            try:
                feldgrade(str(e.get("block")), d["breite"])
                if wer != f"{e['block']}{d['endung']}":
                    m.append(f"{wer}: heißt nicht wie sein Block {e['block']}{d['endung']}")
            except Katalogfehler as f:
                m.append(f"{wer}: block {f}")
            if not _ganz(e.get("bytes"), 1):
                m.append(f"{wer}: bytes {e.get('bytes')!r}")
            for feld in ("sha256", "inhalt"):
                if not _summe(e.get(feld)):
                    m.append(f"{wer}: {feld} ist keine SHA-256 (64 Hexziffern)")
            # Aus diesem Auszug, oder gegen ihn als gleich geprüft.
            if not _tag(e.get("osm_stand")):
                m.append(f"{wer}: osm_stand {e.get('osm_stand')!r} ist kein Tag")
            elif k["stand"] not in (e["osm_stand"], e.get("gleich_mit")):
                m.append(f"{wer}: OSM-Stand {e['osm_stand']}, gleich_mit {e.get('gleich_mit') or 'fehlt'} — "
                         f"der Katalog hat {k['stand']}; alles in ihm gehört zu einem OSM-Auszug")
            lager_gut = _lager_pruefen(wer, liste, e, m)
            wo = e.get("wo")
            if not isinstance(wo, list) or not wo or _doppelte(wo):
                m.append(f"{wer}: wo {wo!r} nennt keine Ablage oder eine doppelt")
            else:
                for i in wo:
                    if i not in ablagen:
                        m.append(f"{wer}: wo nennt die Ablage {i}, die es nicht gibt")
                    elif ablagen[i].get("art") not in d["arten"]:
                        m.append(f"{wer}: liegt nach Regel nie auf einer Ablage der Art {ablagen[i].get('art')} ({i})")
            if liste == "kacheln":
                a = e.get("anhang")
                if not (isinstance(a, dict) and _text(a.get("tag")) and _text(a.get("name"))):
                    m.append(f"{wer}: anhang ohne tag oder name")
                elif lager_gut and a["name"] != anhangname(e):
                    m.append(f"{wer}: der Anhang heißt {a['name']}, nach Regel {anhangname(e)}")
                _kachel_pruefen(wer, e, m)
                continue
            b = e.get("buendel")
            if not (isinstance(b, list) and len(b) == 2 and _ganz(b[0]) and _ganz(b[1])):
                m.append(f"{wer}: buendel {b!r} ist nicht [Nummer, Versatz]")
            elif b[0] >= len(k["buendel"]):
                m.append(f"{wer}: Bündel {b[0]} gibt es nicht")
            elif lager_gut:
                belegt.setdefault(b[0], []).append((b[1], b[1] + e["lager"]["bytes"], wer))
        for n in _doppelte(e.get("name") for e in k[liste] if isinstance(e, dict)):
            m.append(f"{n}: steht doppelt in {liste}")

    _plaetze_pruefen(k["buendel"], belegt, m)
    if any(f in k for f in ZUSATZFELDER):
        _unterschiede_pruefen(k, ablagen, m)
    _laser_pruefen(k, m)
    if not m:
        for i, a in ablagen.items():
            if a["art"] == "stuecke":
                n = (sum(len(pagesdateien(s, e)) for s in LISTEN for e in k[s] if i in e["wo"])
                     + sum(i in u["wo"] for u in k.get("unterschiede", ())) + PAGES_DAZU)
                if n > PAGES_DATEIEN:
                    m.append(f"Ablage {i}: {n} Dateien mit der Marke, Pages nimmt {PAGES_DATEIEN} je Projekt")
    if m:
        raise Katalogfehler(m)


# ---------------------------------------------------------------------
#  Selbsttest
# ---------------------------------------------------------------------


def _s(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def probekatalog() -> dict:
    """Ein kleiner, vollständiger Katalog: eine Kachel, zwei Karten (eine in Stücken), eine Adressdatei."""
    s = _s("rd5")
    gross = 60 * MIB
    kachel = {
        "name": "E5_N50.rd5", "block": "E5_N50", "bytes": 1000, "sha256": s, "inhalt": _s("rd5-inhalt"),
        "osm_stand": "2026-12-20", "lager": {"packung": "keine", "bytes": 1000, "sha256": s},
        "wo": ["oracle", "github"], "anhang": {"name": f"E5_N50-{kurz(s)}.rd5", "tag": "t2"},
        "kopf": {"ab": 0, "bytes": 200, "sha256": _s("k")},
        "bloecke": [{"platz": 3, "ab": 200, "bytes": 687, "sha256": _s("b")}],
        "nachspann": {"ab": 887, "bytes": 113, "sha256": _s("n")},
    }
    karte = {
        "name": "E8_N50.pmtiles", "block": "E8_N50", "bytes": 9000, "sha256": _s("p"), "inhalt": _s("pi"),
        "osm_stand": "2026-12-20", "minzoom": 0, "maxzoom": 14, "wo": ["p-test", "github"], "buendel": [0, 512],
        "lager": {"packung": "xz", "bytes": 5000, "sha256": _s("px")},
    }
    stueckig = {
        **karte, "name": "E7_N51.pmtiles", "block": "E7_N51", "buendel": [1, 512],
        "lager": {"packung": "xz", "bytes": gross, "sha256": _s("g"),
                  "stuecke": [{"bytes": n, "sha256": _s(f"g{i}")} for i, n in enumerate(stuecklaengen(gross))]},
    }
    suche = {
        "name": "E8_N50.wto", "block": "E8_N50", "bytes": 700, "sha256": _s("w"), "inhalt": _s("w"),
        "osm_stand": "2026-12-13", "gleich_mit": "2026-12-20", "wo": ["p-test", "github"], "buendel": [0, 6144],
        "lager": {"packung": "xz", "bytes": 300, "sha256": _s("wx")},
    }
    return {
        "fassung": 2, "erzeugt": "2026-12-22T00:00:00Z", "ziel": "test", "gebiet": "de", "stand": "2026-12-20",
        "klassen": {"traegt": False, "text": "keine"}, "lizenz": {"daten": "ODbL 1.0"},
        "katalog": {"projekt": "k-test", "grund": "https://k.pages.dev/", "oracle": "katalog-test.json"},
        "ablagen": [
            {"id": "github", "art": "buendel", "rang": 2, "grund": "https://github.com/o/r/releases/download/"},
            {"id": "p-test", "art": "stuecke", "rang": 1, "grund": "https://p.pages.dev/"},
            {"id": "oracle", "art": "ganz", "rang": 1, "grund": "https://oracle.invalid/o/"},
        ],
        "buendel": [
            {"name": f"E5_N50-{kurz(_s('B0'))}.tar", "tag": "t1", "bytes": 10240, "sha256": _s("B0")},
            {"name": f"E5_N50-2-{kurz(_s('B1'))}.tar", "tag": "t2", "bytes": gross + 10240, "sha256": _s("B1")},
        ],
        "kacheln": [kachel], "karten": [stueckig, karte], "suchen": [suche],
    }


def mit_unterschieden(k: dict) -> dict:
    """Der Probekatalog mit zwei Paketen für `E5_N50` in einem Bündel."""
    paket = {"block": "E5_N50", "art": "felder", "von": ["2026-12-08T00:00:00Z", "2026-12-15T00:00:00Z"], "bytes": 3000, "sha256": _s("u"),
             "buendel": [0, 512], "wo": ["p-test", "github"]}
    return {**copy.deepcopy(k),
            "unterschiede": [paket, {**paket, "art": "kacheln", "bytes": 700, "sha256": _s("v"),
                                     "buendel": [0, 4096], "wo": ["p-test", "github"]}],
            "unterschied_buendel": [{"name": f"unterschiede-{kurz(_s('U'))}.tar", "tag": "t2", "bytes": 10240,
                                     "sha256": _s("U")}]}


def mit_laser(k: dict) -> dict:
    """Der Probekatalog mit einer feinen Zelle in seiner Kachel, N52E005."""
    mit = {**copy.deepcopy(k), "laserbeleg": _s("L")}
    mit["kacheln"][0]["laser"] = "0000400"
    return mit


#: Je Fall: was an den feinen Zellen kaputtgeht und ein Wort der Meldung.
_KAPUTTES_LASER = (
    ("laserbeleg ist keine Summe", lambda k: k.update(laserbeleg="L"), "laserbeleg ist keine SHA-256"),
    ("laserbeleg null", lambda k: k.update(laserbeleg=None), "laserbeleg ist keine SHA-256"),
    ("laser ohne laserbeleg", lambda k: k.pop("laserbeleg"), "laser ohne laserbeleg"),
    *((f"laser {x!r}", lambda k, x=x: k["kacheln"][0].update(laser=x), "erlaubt sind 25 Bit")
      for x in ("000400", "00000400", "000040G", "00004AB", "0000000", "2000000", 1024, None)),
)


#: Je Fall: was an den Unterschieden kaputtgeht und ein Wort der Meldung.
_KAPUTTE_PAKETE = (
    ("nur die Pakete", lambda k: k.pop("unterschied_buendel"), "gehören zusammen"),
    ("nur die Bündel", lambda k: k.pop("unterschiede"), "gehören zusammen"),
    ("Pakete keine Liste", lambda k: k.update(unterschiede={}), "gehören zusammen"),
    ("Paket kein Objekt", lambda k: k["unterschiede"].append("x"), "ist kein Objekt"),
    ("Paket für ein 1°-Feld", lambda k: k["unterschiede"][0].update(block="E8_N50"), "kein Feld von 5 Grad"),
    ("fremde Art", lambda k: k["unterschiede"][0].update(art="karten"), "die Art kennt"),
    ("von heute", lambda k: k["unterschiede"][0].update(von=[k["erzeugt"]]), "der nicht vor"),
    ("von ohne Uhrzeit", lambda k: k["unterschiede"][0].update(von=["2026-12-15"]), "der nicht vor"),
    ("von leer", lambda k: k["unterschiede"][0].update(von=[]), "nennt keinen Zeitpunkt"),
    ("von als Text", lambda k: k["unterschiede"][0].update(von="2026-12-15T00:00:00Z"), "nennt keinen Zeitpunkt"),
    ("Paket über der Grenze von Pages", lambda k: k["unterschiede"][1].update(bytes=PAGES_HOECHSTENS + 1),
     "erlaubt sind 1 bis"),
    ("Paket ohne Summe", lambda k: k["unterschiede"][0].pop("sha256"), "ist keine SHA-256"),
    ("Paket nirgends", lambda k: k["unterschiede"][0].update(wo=[]), "nennt keine Ablage"),
    ("Paket auf Oracle", lambda k: k["unterschiede"][0]["wo"].append("oracle"), "die keine Pakete trägt"),
    ("Paket auf einer fremden Ablage", lambda k: k["unterschiede"][0].update(wo=["mond"]), "die keine Pakete trägt"),
    ("Paket ohne Platz", lambda k: k["unterschiede"][0].update(buendel=[0]), "nicht [Nummer, Versatz]"),
    ("Paket in keinem Bündel", lambda k: k["unterschiede"][0].update(buendel=[1, 512]), "Bündel 1 gibt es nicht"),
    ("Pakete übereinander", lambda k: k["unterschiede"][1].update(buendel=[0, 1024]), "trifft den Eintrag davor"),
    ("Paket hinter dem Bündel", lambda k: k["unterschiede"][1].update(buendel=[0, 10240]), "endet bei"),
    ("Weg doppelt", lambda k: k["unterschiede"][1].update(art="felder"), "steht doppelt"),
    ("Bündel ohne Paket", lambda k: k["unterschiede"].clear(), "kein Eintrag liegt darin"),
    ("Bündel heißt nach einem Gebiet",
     lambda k: k["unterschied_buendel"][0].update(name=f"E5_N50-{kurz(_s('U'))}.tar"), "trägt nicht"),
)


#: Je Fall: was kaputtgeht und ein Wort der Meldung, die es nennen muss.
_KAPUTT = (
    ("fassung 1", lambda k: k.update(fassung=1), "fassung 1"),
    ("ein Kopffeld fehlt", lambda k: k.pop("lizenz"), "lizenz fehlt"),
    ("stand kein Tag", lambda k: k.update(stand="unbekannt"), "kein Tag"),
    ("Summe zu kurz", lambda k: k["karten"][0].update(sha256="ab"), "sha256 ist keine"),
    ("Summe groß geschrieben", lambda k: k["suchen"][0].update(inhalt=_s("w").upper()), "inhalt ist keine"),
    ("Lagersumme fehlt", lambda k: k["karten"][1]["lager"].pop("sha256"), "lager.sha256"),
    ("Name passt nicht zum Block", lambda k: k["karten"][1].update(name="E9_N50.pmtiles"), "heißt nicht wie"),
    ("Kachel außerhalb des 5°-Rasters",
     lambda k: k["kacheln"][0].update(name="E6_N50.rd5", block="E6_N50"), "kein Feld von 5 Grad"),
    ("Eintrag doppelt", lambda k: k["suchen"].append(copy.deepcopy(k["suchen"][0])), "steht doppelt in suchen"),
    ("OSM-Stand fremd, gleich_mit fehlt", lambda k: k["suchen"][0].pop("gleich_mit"), "zu einem OSM-Auszug"),
    ("OSM-Stand fremd, gleich_mit älter", lambda k: k["suchen"][0].update(gleich_mit="2026-12-13"),
     "zu einem OSM-Auszug"),
    ("Ziel fehlt", lambda k: k.pop("ziel"), "ziel fehlt"),
    ("Ziel fremd", lambda k: k.update(ziel="Welt"), "erlaubt sind test und welt"),
    ("Katalogprojekt mit Leerzeichen", lambda k: k["katalog"].update(projekt="k x"), "nennt kein Projekt"),
    ("Katalogprojekt ohne Adresse", lambda k: k["katalog"].pop("grund"), "nennt kein Projekt"),
    ("Katalog im Projekt der Karten", lambda k: k["katalog"].update(projekt="p-test"), "braucht ein eigenes Projekt"),
    ("erzeugt mit Zeitzone", lambda k: k.update(erzeugt="2026-12-22T01:00:00+01:00"), "kein Zeitpunkt"),
    ("Testsatz unter dem Namen der Welt", lambda k: k["katalog"].update(oracle=NAME), "ist der Name der Welt"),
    ("Welt unter dem Namen des Tests", lambda k: k.update(ziel="welt"), "im Bucket heißt er 'katalog-test.json'"),
    ("Welt in einem Testprojekt", lambda k: k.update(ziel="welt"), "das Projekt p-test passt nicht zum Ziel welt"),
    ("Testsatz in einem Projekt der Welt",
     lambda k: (k["ablagen"][1].update(id="p"), k["karten"][0].update(wo=["p"])), "das Projekt p passt nicht"),
    ("Testkatalog im Katalogprojekt der Welt", lambda k: k["katalog"].update(projekt="k"), "das Projekt k passt"),
    ("wo nennt eine fremde Ablage", lambda k: k["karten"][1]["wo"].append("mond"), "die es nicht gibt"),
    ("wo leer", lambda k: k["karten"][1].update(wo=[]), "nennt keine Ablage"),
    ("Karte auf Oracle", lambda k: k["karten"][1]["wo"].append("oracle"), "nie auf einer Ablage"),
    ("Versatz hinter dem Bündel", lambda k: k["suchen"][0].update(buendel=[0, 10240]), "endet bei"),
    ("zwei Einträge übereinander", lambda k: k["suchen"][0].update(buendel=[0, 1024]), "trifft den Eintrag davor"),
    ("Bündelnummer zu groß", lambda k: k["suchen"][0].update(buendel=[7, 512]), "Bündel 7 gibt es nicht"),
    ("Bündel ohne Eintrag", lambda k: k["karten"].pop(0), "kein Eintrag liegt darin"),
    ("Bündelname ohne seine Summe", lambda k: k["buendel"][0].update(name="E5_N50-00000000.tar"), "trägt nicht"),
    ("ein Stück fehlt", lambda k: k["karten"][0]["lager"]["stuecke"].pop(), "die Stücke"),
    ("Stücke bei kleiner Datei",
     lambda k: k["karten"][1]["lager"].update(stuecke=[{"bytes": 5000, "sha256": _s("x")}]), "die Stücke"),
    ("Anhang mit fremder Summe",
     lambda k: k["kacheln"][0]["anhang"].update(name="E5_N50-00000000.rd5"), "nach Regel"),
    ("Blöcke mit Loch", lambda k: k["kacheln"][0]["bloecke"][0].update(ab=201), "ein Teil beginnt"),
    ("Ungepacktes weicht ab", lambda k: k["kacheln"][0]["lager"].update(bytes=999), "ungepackt"),
    ("Grundadresse ohne Schrägstrich", lambda k: k["ablagen"][1].update(grund="https://p.pages.dev"), "grund"),
    ("Länge als Text", lambda k: k["karten"][1].update(bytes="9000"), "bytes"),
    ("Länge als Wahrheitswert", lambda k: k["karten"][1].update(bytes=True), "bytes"),
)


def _selbsttest() -> int:
    faelle, daneben = 0, []

    def fall(was: str, ist, soll) -> None:
        nonlocal faelle
        faelle += 1
        if ist != soll:
            daneben.append(f"DANEBEN  {was}: {ist!r}, erwartet {soll!r}")

    k = probekatalog()
    roh = schreiben(k)
    fall("lesen nach schreiben gibt dieselben Bytes", schreiben(lesen(roh)), roh)
    anders = {f: k[f] for f in reversed(list(k))}
    anders["karten"] = [dict(reversed(list(e.items()))) for e in reversed(k["karten"])]
    fall("die Folge der Schlüssel und Einträge ändert kein Byte", schreiben(anders), roh)
    fall("kein \\r, nur ASCII, und Umlaute kommen heil zurück",
         (b"\r" in roh, schreiben({**k, "gebiet": "ü ©"}).isascii(), lesen(schreiben({**k, "gebiet": "ü ©"}))["gebiet"]),
         (False, True, "ü ©"))

    fall("ein Kopffeld, das niemand kennt, stört nicht", lesen(schreiben({**k, "morgen": [1]}))["morgen"], [1])
    mit = mit_unterschieden(k)
    roh_mit = schreiben(mit)
    fall("mit Unterschieden: lesen nach schreiben gibt dieselben Bytes", schreiben(lesen(roh_mit)), roh_mit)
    fall("die Folge der Pakete ändert kein Byte",
         schreiben({**mit, "unterschiede": mit["unterschiede"][::-1]}), roh_mit)
    fall("ohne die zwei Felder ist es derselbe Katalog",
         schreiben({f: w for f, w in mit.items() if f not in ZUSATZFELDER}), roh)
    fall("ihr Bündel zählt zu den Anhängen", (len(anhaenge(mit)), ("t2", f"unterschiede-{kurz(_s('U'))}.tar") in
                                             anhaenge(mit)), (4, True))
    for was, liste, von, soll in (("Karte", "karten", "2026-12-15T00:00:00Z", 3000),
                                  ("Adressen", "suchen", "2026-12-15T00:00:00Z", 3000),
                                  ("Kachel", "kacheln", "2026-12-15T00:00:00Z", 700),
                                  ("Karte aus dem Katalog davor", "karten", "2026-12-08T00:00:00Z", 3000),
                                  ("Karte aus einem anderen Katalog", "karten", "2026-12-14T00:00:00Z", None)):
        u = paket_fuer(mit, liste, mit[liste][-1], von)
        fall(f"das Paket: {was}", u and u["bytes"], soll)
    fall("ohne Unterschiede kein Paket", paket_fuer(k, "karten", k["karten"][0], "2026-12-15T00:00:00Z"), None)
    fall("ein Paket: zuerst Pages, dann das Bündel auf GitHub",
         [(o["ablage"], a["url"], a["ab"], a["bytes"]) for o in paketorte(mit, mit["unterschiede"][1])
          for a in o["abrufe"]],
         [("p-test", f"https://p.pages.dev/unterschiede/E5_N50-kacheln.{kurz(_s('v'))}.tar", None, 700),
          ("github", f"https://github.com/o/r/releases/download/t2/unterschiede-{kurz(_s('U'))}.tar", 4096, 700)])
    fall("ein Unterschied im Paket", pfad_im_paket("suchen", "E8_N50.wto"), "adressen/E8_N50.wto.wtud")

    las = mit_laser(k)
    fall("mit feinen Zellen: lesen nach schreiben gibt dieselben Bytes", schreiben(lesen(schreiben(las))), schreiben(las))
    fein = {"quelle": FEIN}
    fall("die Zellen als Bit: von unten links nach oben rechts, daneben zählt nicht",
         [laserbits(n, {z: fein for z in zz.split()}) for n, zz in (
             ("E10_N45.rd5", "N45E010"), ("E10_N45.rd5", "N45E014"), ("E10_N45.rd5", "N47E010"), ("E10_N45.rd5", "N49E014"),
             ("W5_S5.rd5", "S05W005 S01W001"), ("E10_N45.rd5", "N44E010 N45E015 N50E010 N45E009"), ("E10_N45.rd5", ""))],
         ["0000001", "0000010", "0000400", "1000000", "1000001", None, None])
    fall("grob zählt nicht", laserbits("E10_N45.rd5", {"N45E010": {"quelle": GROB}, "N45E011": {}}), None)
    zweimal = {"N45E010": fein, "N45E0010": {"quelle": GROB}, "N45E011": fein, "N45E0011": fein,
               "N45E012": fein, "N45E0012": {**fein, "beginn": "2020"}}
    fall("zwei Schreibweisen, eine grob oder mit anderem Rest", laserbits("E10_N45.rd5", zweimal), "0000002")

    def kurze(beleg: str, **je) -> dict:
        return {"laserbeleg": beleg, "kacheln": {f"{n}_N45.rd5": {"sha256": s, **({"laser": x} if x else {})}
                                                 for n, (s, x) in je.items()}}

    def als_katalog(liste: dict) -> dict:
        return {"laserbeleg": liste["laserbeleg"], "kacheln": [{"name": n, **x} for n, x in liste["kacheln"].items()]}

    heute = als_katalog(kurze("L", E0=("2", "0000003"), E5=("2", "0000003"), E10=("2", None), E15=("1", "0000001")))
    frueher = kurze("L", E0=("1", "0000006"), E5=("1", "0000006"), E10=("1", "0000006"), E15=("1", "0000006"), E20=("1", "0000006"))
    am_telefon = {f"{n}_N45.rd5": s for n, s in (("E0", "1"), ("E5", "2"), ("E10", "1"), ("E15", "1"), ("E20", "1"))}
    fall("nur eine Kachel in der alten Fassung behält ihre alten Zellen", laserliste(heute, frueher, am_telefon),
         kurze("L", E5=("2", "0000003"), E15=("1", "0000001"), E0=("1", "0000006"), E10=("1", "0000006"), E20=("1", "0000006")))
    fall("unter anderen Belegen nur, was auch der Katalog fein nennt",
         laserliste(heute, {**frueher, "laserbeleg": "M"}, am_telefon),
         kurze("L", E5=("2", "0000003"), E15=("1", "0000001"), E0=("1", "0000002")))
    lang = {"laserbeleg": "L", "nennungen": [], "kacheln": {"E0_N45.rd5": {"sha256": "1", "zellen": {
        "N45E001": fein, "N45E002": fein, "N45E003": {"quelle": GROB}}}}}
    fall("die alte Liste darf die lange Form haben", laserliste(heute, lang, am_telefon)["kacheln"]["E0_N45.rd5"],
         {"sha256": "1", "laser": "0000006"})
    ohne_alte = kurze("L", E0=("2", "0000003"), E5=("2", "0000003"), E15=("1", "0000001"))
    beides = {"E0_N45.rd5": {**lang["kacheln"]["E0_N45.rd5"], "laser": "0000006"}}
    keine = (None, [], {}, {"kacheln": []}, {**lang, "kacheln": beides}, {"kacheln": beides}, kurze("L", E0=("1", "6")),
             {"kacheln": {"E1_N45.rd5": {"sha256": "1", "laser": "0000006"}}}, {"kacheln": {"E0_N45": {"sha256": "1"}}},
             {"kacheln": lang["kacheln"]}, {**lang, "kacheln": {"E0_N45.rd5": {"sha256": "1", "zellen": {"N45E001": "sonny"}}}},
             *({**lang, "kacheln": {"E0_N45.rd5": {"sha256": "1", "zellen": {"N45E001": fein, z: fein}}}}
               for z in ("Nxx", "N45", "N+45E001", "n45e001", "N45E001 ", "")))
    fall("ohne eine alte Liste gilt der Katalog, nur mit feinen Kacheln", [laserliste(heute, x, am_telefon) for x in keine],
         [ohne_alte] * len(keine))
    fall("sagt der Katalog nichts, bleibt liegen, was dort liegt", laserliste(k, frueher, am_telefon), None)

    faelle_kaputt = ([(k, *x) for x in _KAPUTT] + [(mit, *x) for x in _KAPUTTE_PAKETE]
                     + [(las, *x) for x in _KAPUTTES_LASER])
    for grund, was, kaputt, wort in faelle_kaputt:
        k2 = copy.deepcopy(grund)
        kaputt(k2)
        try:
            pruefen(k2)
            fall(was, "angenommen", wort)
        except Katalogfehler as f:
            fall(was, wort if wort in str(f) else str(f), wort)
    for was, text in (("ein Schlüssel doppelt", roh.replace(b'"gebiet":"de"', b'"gebiet":"de","gebiet":"at"')),
                      ("NaN", roh.replace(b'"gebiet":"de"', b'"gebiet":NaN')),
                      ("abgeschnitten", roh[:-5])):
        try:
            lesen(text)
            fall(was, "angenommen", "Katalogfehler")
        except Katalogfehler:
            fall(was, 0, 0)

    fall("bis 25 MiB am Stück", stuecklaengen(PAGES_HOECHSTENS), [])
    fall("ein Byte mehr: zwei Stücke", stuecklaengen(PAGES_HOECHSTENS + 1), [STUECK, MIB + 1])
    fall("48 MiB: zwei volle Stücke, kein leeres", stuecklaengen(2 * STUECK), [STUECK, STUECK])
    fall("5°-Gebiet westlich von null", [gebiet_von(b) for b in ("W1_N34", "E8_N53", "W5_S1", "W6_S6")],
         ["W5_N30", "E5_N50", "W5_S5", "W10_S10"])
    o = orte(k, "karten", k["karten"][0])
    fall("Karte: zuerst Pages, dann GitHub", [x["ablage"] for x in o], ["p-test", "github"])
    fall("Stücke auf Pages", [a["url"] for a in o[0]["abrufe"]],
         [f"https://p.pages.dev/karte/E7_N51.{kurz(_s('g'))}.pmtiles.xz.{i}" for i in (1, 2, 3)])
    fall("im Bündel am Stück mit Versatz", [(a["url"], a["ab"], a["bytes"]) for a in o[1]["abrufe"]],
         [(f"https://github.com/o/r/releases/download/t2/E5_N50-2-{kurz(_s('B1'))}.tar", 512, 60 * MIB)])
    o = orte(k, "kacheln", k["kacheln"][0])
    fall("Kachel: Oracle fest, GitHub mit Summe", [x["abrufe"][0]["url"] for x in o],
         ["https://oracle.invalid/o/kacheln/E5_N50.rd5",
          f"https://github.com/o/r/releases/download/t2/E5_N50-{kurz(_s('rd5'))}.rd5"])
    fall("genannte Anhänge", len(anhaenge(k)), 3)
    fall("der Katalog liegt im Bucket und auf seinem Projekt", katalogorte(k),
         [("Oracle", "https://oracle.invalid/o/katalog-test.json"), ("k-test", "https://k.pages.dev/katalog.json")])
    fall("Projekt und Ziel", [projekt_passt(z, p) for z in ZIELE for p in ("x-test-katalog", "x-katalog", "x-tester")],
         [True, False, False, False, True, True])
    fall("die Kennung eines Links", (linkkennung("https://o.invalid/p/ab_C-1/n/x/b/y/o/"), linkkennung("x")),
         ("ab_C-1", "x"))
    global PAGES_DATEIEN
    vorher = PAGES_DATEIEN
    try:
        # Fünf Dateien, und der Spiegel-Lauf legt seine Marke dazu.
        PAGES_DATEIEN = 6
        pruefen(k)
        # Mit den Paketen sind es sieben.
        PAGES_DATEIEN = 8
        pruefen(mit)
        PAGES_DATEIEN = 7
        try:
            pruefen(mit)
            fall("Projekt mit Paketen über seiner Dateizahl", "angenommen", "abgewiesen")
        except Katalogfehler as f:
            fall("Projekt mit Paketen über seiner Dateizahl", "8 Dateien" in str(f), True)
        PAGES_DATEIEN = 5
        pruefen(k)
        fall("Projekt über seiner Dateizahl", "angenommen", "abgewiesen")
    except Katalogfehler as f:
        fall("Projekt über seiner Dateizahl", (PAGES_DATEIEN, "6 Dateien" in str(f)), (5, True))
    finally:
        PAGES_DATEIEN = vorher
    link = "https://o.invalid/p/ab_C-1/n/ns/b/eimer/o/"
    fall("Namespace und Bucket eines Links", [eimer(x) for x in (
        link, link + "kacheln/E5_N50.rd5", link.replace("o.invalid", "ns.o.invalid"), "https://p.pages.dev/o/")],
        [("ns", "eimer")] * 3 + [None])
    fall("ein 404 meint das Objekt oder den Link", [absage(x) for x in (
        b'{"code":"ObjectNotFound","message":"x"}', b'{"code":"BucketNotFound"}', b'{"code":"<x>"}', b'{"code":7}',
        b"", b"<html>", b"[]", b"\xff", b'{"code":"NotAuthenticated"}', b'{"code":"NotAuthorizedOrNotFound"}')],
        ["", "BucketNotFound"] + ["ohne Grund"] * 6 + ["NotAuthenticated", "NotAuthorizedOrNotFound"])

    for z in daneben:
        print(z, file=sys.stderr)
    print(f"katalog.py Selbsttest: {faelle} Faelle, {len(daneben)} daneben.")
    return 1 if daneben else 0


def main(argv: list[str]) -> int:
    if argv == ["--selbsttest"]:
        return _selbsttest()
    if len(argv) != 2 or argv[0] != "pruefen":
        print("Aufruf: katalog.py pruefen <katalog.json> | --selbsttest", file=sys.stderr)
        return 2
    try:
        k = lesen(Path(argv[1]).read_bytes())
    except (OSError, Katalogfehler) as f:
        print(f"FEHL  {argv[1]}: {f}", file=sys.stderr)
        return 1
    print(f"{argv[1]}: Gebiet {k['gebiet']}, OSM-Stand {k['stand']}, {len(k['kacheln'])} Kacheln, "
          f"{len(k['karten'])} Karten, {len(k['suchen'])} Adressdateien in {len(k['buendel'])} Bündeln — stimmt.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
