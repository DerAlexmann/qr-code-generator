"""Sammelt die vollständigen Lizenztexte der mitgelieferten Komponenten.

`DRITTANBIETER-LIZENZEN.md` nennt die Komponenten und verlinkt sie. MIT, BSD,
die zlib-Lizenz und die FreeType-Lizenz verlangen aber mehr als einen Verweis:
Bei der Weitergabe eines Binärbündels muss der Lizenztext selbst beiliegen.

Die Texte werden beim Bauen aus den Paketen geholt, die tatsächlich installiert
sind. Das hat zwei Vorteile: Sie passen immer zu der Fassung, die in der EXE
steckt, und es gibt keine Kopie, die beim nächsten Versionssprung still veraltet.

Pillows Lizenzdatei ist dabei die wichtigste: Pillow bindet seine Bilddecoder
fest in die eigenen Erweiterungsmodule ein und sammelt deren Lizenztexte –
libjpeg-turbo, libpng, libtiff, libwebp, FreeType, HarfBuzz, Little CMS,
OpenJPEG, libavif, dav1d, brotli und zlib – in dieser einen Datei.

Zwei Bibliotheken fehlen dort, obwohl sie eingebunden sind: Raqm und aom. Ihre
Texte liegen deshalb im Ordner lizenzen/ dieses Repositorys. Damit diese Kopien
nicht unbemerkt überflüssig werden, wird vor dem Ablegen nachgesehen, ob die
Bibliothek noch in Pillow steckt.

Aufruf:  python lizenztexte_sammeln.py [Zielordner]
"""

from __future__ import annotations

import importlib.metadata as metadata
import importlib.util
import shutil
import sys
from pathlib import Path
from typing import NamedTuple

# Die Pakete, die im Bündel landen. colorama zieht pip als Abhängigkeit von
# qrcode mit, PyInstaller nimmt es aber nicht auf - geprüft an der fertigen
# EXE von 1.1.7, in der weder colorama noch pypng vorkommt.
PAKETE = ("qrcode", "Pillow", "pyinstaller")


class Eingebunden(NamedTuple):
    """Eine Bibliothek in Pillow, deren Text in Pillows Lizenzdatei fehlt."""

    name: str
    modul: str        # Erweiterungsmodul, in das sie einkompiliert ist
    kennung: bytes    # Zeichenkette, die nur mit ihr im Modul steht
    datei: str        # Lizenztext im Ordner lizenzen/


LIZENZORDNER = Path(__file__).resolve().parent / "lizenzen"

# Raqm nennt sich selbst nicht. Pillow bindet den Lader fuer FriBiDi aber nur
# zusammen mit Raqm ein, deshalb belegt dessen Symbolname auch Raqm. "raqm" selbst
# taugt nicht als Kennung: Pillows Fehlermeldungen enthalten es immer.
EINGEBUNDEN = (
    Eingebunden("Raqm", "PIL._imagingft", b"fribidi_get_bidi_types", "Raqm-MIT.txt"),
    Eingebunden("aom", "PIL._avif", b"AOMedia Project AV1", "aom-BSD-2-Clause.txt"),
)

# Dateinamen, unter denen Pakete ihre Lizenz ablegen. Die Schreibweise und der
# Ort sind nicht einheitlich: qrcode legt LICENSE direkt in die .dist-info,
# Pillow und PyInstaller in deren Unterordner licenses/.
LIZENZNAMEN = ("license", "licence", "copying", "notice")

UEBERSICHT = "00-UEBERSICHT.txt"

# Unter dieser Groesse ist eine Lizenzdatei kein Lizenztext, sondern ein
# Platzhalter. Der kuerzeste echte Text hier (qrcode, BSD 3-Clause) hat rund
# 2 KB; die MIT-Lizenz kommt auf etwa 1 KB.
MINDESTGROESSE = 500

KOPF = """Lizenztexte der Komponenten im QR-Code-Generator
================================================

Diese Sammlung entsteht beim Bauen der Windows-EXE. Die Texte mit einer
Versionsnummer im Namen stammen aus den Paketen, die dafür installiert wurden,
und passen deshalb genau zu der EXE, die daneben liegt. Die Texte ohne
Versionsnummer gehören zu Bibliotheken, die in Pillow stecken, in dessen
Lizenzdatei aber fehlen. Welche Komponente was tut und unter welcher Lizenz
steht, steht in DRITTANBIETER-LIZENZEN.md.

Enthalten:

"""

FUSS = """
Nicht als Text enthalten, sondern verlinkt
------------------------------------------

Der Windows-Build von Python bringt weitere Bestandteile mit, die nicht als
eigene Lizenzdatei in der Installation liegen - darunter Tcl/Tk (die
Oberfläche), OpenSSL, zlib und liblzma. Ihre Lizenztexte stehen vollständig
auf der Lizenzseite von Python, Abschnitt "Licenses and Acknowledgements for
Incorporated Software":

    https://docs.python.org/3/license.html

Die Lizenz von Tcl/Tk zusätzlich hier:

    https://www.tcl-lang.org/software/tcltk/license.html

Systembibliotheken von Windows (VCRUNTIME140.dll, api-ms-win-*) gehören zum
Betriebssystem und sind nicht aufgeführt.
"""


def lizenzdateien(paket: str) -> list[Path]:
    """Die Lizenzdateien eines installierten Pakets, aus dessen .dist-info."""
    verteilung = metadata.distribution(paket)
    gefunden = []
    for eintrag in verteilung.files or ():
        if ".dist-info" not in str(eintrag):
            continue
        if not Path(eintrag.name).stem.lower().startswith(LIZENZNAMEN):
            continue
        pfad = Path(verteilung.locate_file(eintrag))
        if pfad.is_file():
            gefunden.append(pfad)
    return gefunden


def python_lizenz() -> Path:
    """Die Lizenzdatei der Python-Installation, mit der gebaut wird."""
    pfad = Path(sys.base_prefix) / "LICENSE.txt"
    if not pfad.is_file():
        raise SystemExit(f"Die Python-Installation hat keine LICENSE.txt ({pfad}). "
                         "Ohne sie wäre die Sammlung unvollständig.")
    return pfad


def eingebundene_lizenz(teil: Eingebunden) -> Path:
    """Der Lizenztext einer eingebundenen Bibliothek, sofern sie noch da ist."""
    spec = importlib.util.find_spec(teil.modul)
    if spec is None or spec.origin is None:
        raise SystemExit(f"{teil.modul} ist nicht installiert - ob {teil.name} "
                         "eingebunden ist, lässt sich nicht feststellen.")
    if teil.kennung not in Path(spec.origin).read_bytes():
        raise SystemExit(f"{teil.name} ist in {teil.modul} nicht mehr zu finden. Bitte "
                         "EINGEBUNDEN und DRITTANBIETER-LIZENZEN.md nachziehen.")
    pfad = LIZENZORDNER / teil.datei
    if not pfad.is_file():
        raise SystemExit(f"Der Lizenztext von {teil.name} fehlt ({pfad}).")
    return pfad


def ablegen(quelle: Path, ziel: Path, name: str, schon_da: set[str]) -> str:
    """Einen Lizenztext ablegen - und dabei nichts stillschweigend verlieren."""
    if name in schon_da:
        # Zwei Dateien gleichen Namens aus verschiedenen Ordnern einer
        # .dist-info wuerden sich sonst gegenseitig ueberschreiben, und die
        # Uebersicht fuehrte den Namen zweimal auf.
        raise SystemExit(f"Zwei Lizenzdateien wollen als {name} abgelegt werden.")
    if quelle.stat().st_size < MINDESTGROESSE:
        raise SystemExit(f"{quelle} ist nur {quelle.stat().st_size} Bytes gross - "
                         "das ist kein Lizenztext.")
    shutil.copyfile(quelle, ziel / name)
    schon_da.add(name)
    return name


def main(ziel: Path) -> None:
    # Ein Ordner mit Resten eines frueheren Laufs waere tueckisch: Die
    # Dateinamen tragen die Versionsnummer, alte Texte blieben also liegen,
    # kaemen mit ins ZIP und stuenden nicht in der Uebersicht. Auf einem
    # frischen Runner ist der Ordner leer; lokal wird abgebrochen.
    if ziel.exists() and any(ziel.iterdir()):
        raise SystemExit(f"{ziel} ist nicht leer. Bitte den Ordner wegraeumen - "
                         "Reste eines frueheren Laufs kaemen sonst mit ins ZIP.")
    ziel.mkdir(parents=True, exist_ok=True)

    zeilen: list[str] = []
    abgelegt: set[str] = set()

    for paket in PAKETE:
        dateien = lizenzdateien(paket)
        if not dateien:
            # Lieber laut abbrechen: Eine stillschweigend fehlende Lizenz ist
            # genau der Mangel, den diese Sammlung verhindern soll.
            raise SystemExit(f"Im Paket {paket} war keine Lizenzdatei zu finden.")
        version = metadata.version(paket)
        for datei in dateien:
            name = f"{paket}-{version}-{datei.name}"
            if not name.lower().endswith(".txt"):
                name += ".txt"
            zeilen.append(f"  {ablegen(datei, ziel, name, abgelegt)}")

    for teil in EINGEBUNDEN:
        quelle = eingebundene_lizenz(teil)
        zeilen.append(f"  {ablegen(quelle, ziel, quelle.name, abgelegt)}")

    quelle = python_lizenz()
    name = f"Python-{'.'.join(map(str, sys.version_info[:3]))}-{quelle.name}"
    zeilen.append(f"  {ablegen(quelle, ziel, name, abgelegt)}")

    (ziel / UEBERSICHT).write_text(KOPF + "\n".join(zeilen) + "\n" + FUSS,
                                   encoding="utf-8", newline="\n")
    print(f"{len(zeilen)} Lizenztexte in {ziel}")
    for zeile in zeilen:
        print(zeile)


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "lizenztexte"))
