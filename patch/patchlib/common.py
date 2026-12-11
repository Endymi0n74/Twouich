"""Utilitaires partages par les etapes : journal, echec bruyant, remplacement
unique et localisation des fichiers de l'arbre decode."""

from __future__ import annotations

import pathlib
import sys

from patchlib.constants import *

def log(msg: str) -> None:
    print(f"  {msg}")

def fail(msg: str) -> None:
    print(f"\n❌ {msg}", file=sys.stderr)
    sys.exit(1)

def replace_once(path: pathlib.Path, old: str, new: str, what: str) -> bool:
    """Remplace un motif unique, en respectant la convention de fin de ligne du
    fichier : l'arbre apktool est en CRLF (les pages HTML aussi) alors que les
    motifs de ce script sont écrits en LF."""
    text = path.read_text(encoding="utf-8")
    nl = "\r\n" if "\r\n" in text else "\n"
    if nl != "\n":
        old = old.replace("\n", nl)
        new = new.replace("\n", nl)
    if new in text and old not in text:
        log(f"déjà appliqué : {what}")
        return False
    if old not in text:
        fail(f"motif introuvable ({what}) dans {path} — la cible a changé, adapter patch.py")
    path.write_text(text.replace(old, new), encoding="utf-8")
    log(f"appliqué : {what}")
    return True

def find_factory(decoded: pathlib.Path) -> pathlib.Path:
    """Localise la fabrique de sources de données (Lz3/u$b) dans l'arbre décodé.

    apktool place les classes du dex secondaire sous `smali_classes2/`, et le
    nommage `z3.1`/`z3` varie selon la plateforme/le nombre de dex : le chemin
    n'est pas supposé, il est localisé — et l'absence reste une erreur bruyante
    (c'est la détection de rupture, pas une tolérance).
    """
    candidates = [
        decoded / "smali" / "z3.1" / "u$b.smali",  # décoder Windows
        decoded / "smali" / "z3" / "u$b.smali",    # décodages Linux/CI
        decoded / "smali_classes2" / "z3" / "u$b.smali",
    ]
    for c in candidates:
        if c.is_file():
            return c
    fail("factory ExoPlayer introuvable (z3/u$b.smali) — socle upstream changé ?")

def find_base_grid(decoded: pathlib.Path) -> pathlib.Path:
    """Retrouve le fichier smali de BaseGridView (nom obfusqué, numéroté par apktool).

    Le nom de fichier dépend des collisions de casse (e.smali / e.1.smali) : on
    identifie donc le fichier par sa déclaration de classe, jamais par son nom.
    """
    directory = decoded / "smali/androidx/leanback/widget"
    for candidate in sorted(directory.glob("*.smali")):
        if BASE_GRID_CLASS in candidate.read_text(encoding="utf-8")[:200]:
            return candidate
    fail(f"BaseGridView ({BASE_GRID_CLASS}) absent de {directory} — cible changée")
    raise AssertionError("inatteignable")
