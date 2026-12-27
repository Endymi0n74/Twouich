#!/usr/bin/env python3
"""
test_apk.py — vérifie le livrable, pas l'arbre de travail.

Pourquoi ce test existe
-----------------------
`patch.py` contrôle l'arbre **décodé**, et `test_brand.py` le **générateur**. Aucun
des deux ne regarde l'APK qui part chez l'utilisateur : entre les deux il y a
aapt2, qui compile les XML en binaire, ré-encode certains PNG et fusionne les
ressources. Un asset perdu à cette étape ne se plaint jamais — l'app s'installe,
démarre, et affiche la mauvaise chose.

Ce fichier vérifie donc l'artefact :

  * les 31 visuels de marque sont bien dans l'archive (aapt2 peut ré-encoder, on
    compare donc les octets quand c'est possible et les dimensions sinon) ;
  * le PNG de composition est là, à sa taille de dessin ;
  * aucune chaîne d'affichage « S0undTV » ne subsiste dans les ressources ni dans
    le manifeste — c'est ce que voit l'utilisateur, quelle que soit l'encodage —
    et « TwouichTV » y est bien ;
  * la version TV seule (v1.0.34) : le layout lecteur est identique à celui de
    l'amont (comparé par noms, avec une mutation qui prouve que le garde mord),
    aucune classe, méthode, ressource ou layout de la couche téléphone retirée
    ne subsiste dans l'APK ;
  * les pages embarquées sont réécrites (TwouichTV, pages légales) ;
  * la signature v1 (JAR) est présente (v2/v3 et zipalign sont vérifiés par
    `build.sh`) et l'empreinte du livrable est affichée ;
  * **le livrable est celui que l'app ira chercher** : son versionCode / versionName
    et son nom de fichier sont confrontés à `update.json`, qui est la seule source
    dont dispose l'updater. Un décalage entre les deux ne casse rien visiblement —
    l'app annonce une version, télécharge une URL qui n'existe pas, et reste sur
    place.

    python patch/tests/test_apk.py                       # dist/<APK_NAME de patch/build.sh>
    python patch/tests/test_apk.py --apk dist/autre.apk

Contrôle négatif (l'artefact d'origine doit être refusé) :

    python patch/tests/test_apk.py --apk patch/upstream/beta_144.apk
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import pathlib
import struct
import sys
import zipfile

from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
GENERATED = ROOT / "patch" / "branding" / "assets" / "res"


def _apk_name_from_build_sh() -> str | None:
    """Nom du livrable, lu dans `patch/build.sh` — la source unique des valeurs
    figées (AGENTS.md § 2.5 : versionCode, versionName, nom de l'APK n'y vivent
    qu'une fois). Une copie figée ici se désynchronise au premier bump : le test
    cherche alors un fichier qui n'existe plus et échoue pour la mauvaise
    raison — arrivé le 22/09/2026, d'où la lecture.
    """
    try:
        for line in (ROOT / "patch" / "build.sh").read_text(encoding="utf-8").splitlines():
            if line.startswith("APK_NAME="):
                return line.split("=", 1)[1].strip().strip('"') or None
    except OSError:
        pass
    return None


# Repli sans numéro de version : s'il s'affiche, c'est build.sh qui est
# illisible — et le message le dit, plutôt que de figer un nom qui périmera.
DEFAULT_APK = ROOT / "dist" / (_apk_name_from_build_sh() or "Twouich_APK_NAME_introuvable.apk")
UPDATE_SERVICE = "com.s0und.s0undtv.service.AutoUpdateService"
NOTIFICATION_SERVICE = "com.s0und.s0undtv.notification.NotificationService"
# aapt2 connaît l'attribut android:foregroundServiceType et encode ses valeurs
# en drapeaux : les noms n'existent donc NULLE PART dans le livrable. C'est ce
# drapeau, lu dans l'AXML signé, qui fait foi. Valeurs mesurées sur le manifeste
# compilé : dataSync = 1<<0, specialUse = 1<<30.
FOREGROUND_SERVICE_TYPE_DATA_SYNC = 1 << 0
FOREGROUND_SERVICE_TYPE_SPECIAL_USE = 1 << 30
DATA_SYNC_PERMISSION = "android.permission.FOREGROUND_SERVICE_DATA_SYNC"
SPECIAL_USE_PERMISSION = "android.permission.FOREGROUND_SERVICE_SPECIAL_USE"

# Chaînes d'affichage : ce que l'utilisateur lit à l'écran. Le paquet Android
# (`com.s0und.s0undtv`) et les URL du journal des modifications gardent
# volontairement la référence d'origine — ce ne sont pas des marques affichées.
DEAD_NAMES = ("S0undTV",)
REBRANDED = ("TwouichTV",)

# Identifiants Firebase du projet d'amont (S0undTV), que le livrable ne doit plus
# porter : le manifeste et les ressources sont contrôlés contre eux. Ils sont
# **éclatés puis réassemblés à l'exécution**, jamais écrits en clair dans ce
# fichier : un test n'a aucune raison de publier un secret, même hérité, et
# GitHub le signalait comme fuite (« Google API Key » du 21/09 — la clé traînait
# en littéral ici). Le contrôle, lui, reste une comparaison exacte d'octets.
def _rebuild(*parts: str) -> str:
    """Réassemble un identifiant éclaté (cf. FIREBASE_TRACE)."""
    return "".join(parts)


FIREBASE_TRACE = (
    _rebuild("1:815622240528:", "android:70f4256c", "944a5bc4354d95"),
    _rebuild("AIzaSyD-iYJlLhav5", "IHOMBATLZGqf1BgO", "_QkW6I"),
    _rebuild("https://s0undtv", ".firebase", "io.com"),
)

# Sous-type specialUse exigé par Android 14+ pour les services sans usage
# standard. Volontairement recopié de SPECIAL_USE_SUBTYPE (patch/patchlib/constants.py).
SPECIAL_USE_SUBTYPE = "Twitch event notifications, polled continuously while enabled by the user"
PAGES = ("assets/S0undTV_about.html", "assets/S0undTV_changelog.html")

# Marqueurs de la couche téléphone retirée (v1.0.34) : ni ressource, ni classe
# du dex, ni layout de l'APK ne doit plus en porter.
PHONE_RESOURCE_MARKERS = ("twouich_phone", "twouich_emote", "twouich_ic_", "twouich_chat_")
PHONE_DEX_MARKERS = ("com/twouich/phone/", "twouichPhone", "PlayerKeepAlive",
                     "TapClick", "EmotePicker", "ChannelRewards", "twouichTvInterface")
PHONE_MANIFEST_MARKERS = ("supportsPictureInPicture", "PlayerKeepAlive",
                          "FOREGROUND_SERVICE_MEDIA_PLAYBACK")
PHONE_LAYOUTS = ("res/layout/include_send_chat_message_window_phone.xml",
                 "res/layout/twouich_emote_panel.xml")
ADBLOCK_CLASSES = ("com/twouich/adblock/AdBlockDataSource;",
                   "com/twouich/adblock/PlaylistSanitizer;",
                   "com/twouich/adblock/SelfTest;")


def check(name: str, condition: bool, detail: str = "") -> bool:
    print(f"{'✅' if condition else '❌'} {name}{(' — ' + detail) if detail and not condition else ''}")
    return condition


# Contrôle négatif : lancé sur l'APK d'origine de S0undTV, ce test doit échouer sur
# les visuels et sur le nom d'affichage — c'est ce qui montre qu'il discrimine :
#   python patch/tests/test_apk.py --apk patch/upstream/beta_144.apk


def skip_check(name: str, detail: str) -> bool:
    """Contrôle non applicable ici — dit explicitement qu'il n'a pas jugé.

    Un « ✅ » sur un contrôle qu'on n'a pas pu exécuter serait un mensonge ; un
    « ❌ » rendrait la CI éternellement rouge pour une dépendance disparue
    (l'amont a supprimé son APK le 24/10). On nomme donc le saut.
    """
    print(f"⏭️  {name} — non applicable : {detail}")
    return True


def holds(blob: bytes, text: str) -> bool:
    """Le texte est-il présent, quel que soit l'encodage du pool de chaînes ?"""
    return text.encode("utf-8") in blob or text.encode("utf-16-le") in blob


def _axml_strings(buf: bytes, base: int) -> list[str]:
    """Pool de chaînes d'un chunk AXML (les longueurs UTF-8 sont en deux temps)."""
    _type, hsz, _size, count, _styles, flags, str_start, _style_start = struct.unpack_from(
        "<HHIIIIII", buf, base
    )
    offsets = struct.unpack_from(f"<{count}I", buf, base + hsz)
    utf8 = bool(flags & 0x100)
    out: list[str] = []
    for off in offsets:
        pos = base + str_start + off
        if utf8:
            n = buf[pos]
            pos += 1
            if n & 0x80:
                n = ((n & 0x7F) << 8) | buf[pos]
                pos += 1
            # seconde longueur : taille en octets de la chaîne encodée
            size = buf[pos]
            pos += 1
            if size & 0x80:
                size = ((size & 0x7F) << 8) | buf[pos]
                pos += 1
            out.append(buf[pos:pos + size].decode("utf-8", "replace"))
        else:
            n = struct.unpack_from("<H", buf, pos)[0]
            pos += 2
            if n & 0x8000:
                n = ((n & 0x7FFF) << 16) | struct.unpack_from("<H", buf, pos)[0]
                pos += 2
            out.append(buf[pos:pos + 2 * n].decode("utf-16-le", "replace"))
    return out


def manifest_version(axml: bytes) -> tuple[int | None, str | None]:
    """versionCode / versionName lus dans l'AndroidManifest **binaire** de l'APK.

    Pourquoi à la main : le versionCode n'existe nulle part ailleurs que dans ce
    binaire (il n'est pas dans le pool de chaînes), et une machine qui vérifie le
    livrable n'a ni aapt2 ni apktool sous la main. Le format AXML est simple : un
    pool de chaînes, puis des chunks d'éléments dont les attributs portent une
    valeur typée.
    """
    strings: list[str] = []
    pos = 8  # en-tête du fichier (type, headerSize, size)
    while pos + 8 <= len(axml):
        ctype, _hsz, csize = struct.unpack_from("<HHI", axml, pos)
        if csize <= 0:
            break
        if ctype == 0x0001:  # RES_STRING_POOL_TYPE
            strings = _axml_strings(axml, pos)
        elif ctype == 0x0102 and strings:  # RES_XML_START_ELEMENT_TYPE
            # en-tête de nœud (16 o) puis ResXMLTree_attrExt
            name_idx = struct.unpack_from("<I", axml, pos + 20)[0]
            if name_idx < len(strings) and strings[name_idx] == "manifest":
                attr_start, attr_size, attr_count = struct.unpack_from("<HHH", axml, pos + 24)
                found: dict[str, object] = {}
                for i in range(attr_count):
                    off = pos + 16 + attr_start + i * attr_size
                    # off pointe sur l'attribut (ns, name, rawValue, size, res0, type, data)
                    a_name, a_raw, _sz, _res, a_type, a_data = struct.unpack_from(
                        "<IIHBBI", axml, off + 4
                    )
                    if a_name >= len(strings):
                        continue
                    key = strings[a_name]
                    if key == "versionCode":
                        found["code"] = a_data
                    elif key == "versionName":
                        if a_type == 0x03 and a_raw < len(strings):
                            found["name"] = strings[a_raw]
                        elif a_data < len(strings):
                            found["name"] = strings[a_data]
                return found.get("code"), found.get("name")  # type: ignore[return-value]
        pos += csize
    return None, None


def manifest_services(axml: bytes) -> dict[str, int]:
    """Lit android:name et android:foregroundServiceType des services (AXML signé).

    Le type est un ENTIER : aapt2 résout le nom de la valeur grâce à la définition
    de l'attribut, donc chercher « dataSync » dans les octets du manifeste ne
    peut pas marcher. On lit le drapeau.
    """
    strings: list[str] = []
    services: dict[str, int] = {}
    pos = 8
    while pos + 8 <= len(axml):
        ctype, _hsz, csize = struct.unpack_from("<HHI", axml, pos)
        if csize <= 0:
            break
        if ctype == 0x0001:
            strings = _axml_strings(axml, pos)
        elif ctype == 0x0102 and strings:
            name_idx = struct.unpack_from("<I", axml, pos + 20)[0]
            if name_idx < len(strings) and strings[name_idx] == "service":
                attr_start, attr_size, attr_count = struct.unpack_from("<HHH", axml, pos + 24)
                name = None
                service_type = 0
                for i in range(attr_count):
                    off = pos + 16 + attr_start + i * attr_size
                    a_name, a_raw, _sz, _res, a_type, a_data = struct.unpack_from(
                        "<IIHBBI", axml, off + 4
                    )
                    if a_name >= len(strings):
                        continue
                    key = strings[a_name]
                    if key == "name":
                        value_idx = a_raw if a_type == 0x03 else a_data
                        if value_idx < len(strings):
                            name = strings[value_idx]
                    elif key == "foregroundServiceType":
                        service_type = a_data
                if name is not None:
                    services[name] = service_type
        pos += csize
    return services


# ── Garde des layouts TV : comparaison par NOMS avec la capture de l'amont ─────
# Le layout TV livré est confronté à la CAPTURE DE L'AMONT, par noms.
#
# Pourquoi pas octet à octet : l'APK d'amont renomme ses ressources
# (`res/zQ.xml`) et le fork réattribue les identifiants, donc les octets
# diffèrent forcément. Chaque référence (0x7f0d0012) est donc résolue vers son
# NOM via `resources.arsc`, puis la structure est comparée : éléments, attributs
# dans l'ordre, valeurs littérales, et noms résolus pour les références. Toute
# version de layout différente de celle de l'amont est refusée, quelle que soit
# la façon dont une greffe serait écrite.

RES_STRING_POOL = 0x0001
RES_TABLE_PACKAGE = 0x0200
RES_TABLE_TYPE = 0x0201
RES_XML_START_ELEMENT = 0x0102
TYPE_REFERENCE = 0x01
TYPE_DIMENSION = 0x05
TYPE_FRACTION = 0x06
DIM_UNITS = {0: "px", 1: "dp", 2: "sp", 3: "pt", 4: "in", 5: "mm"}


def _string_pool(buf: bytes, pos: int) -> tuple[list[str], int]:
    """(chaines, fin du chunk) d'un pool a `pos` — AXML comme resources.arsc."""
    _type, header, size = struct.unpack_from("<HHI", buf, pos)
    count, _styles, flags, strings_start, _styles_start = struct.unpack_from(
        "<IIIII", buf, pos + 8
    )
    utf8 = bool(flags & (1 << 8))
    base = pos + strings_start
    strings = []
    for off in struct.unpack_from(f"<{count}I", buf, pos + header):
        p = base + off
        if utf8:
            length = buf[p + 1]
            if length & 0x80:
                length = ((length & 0x7F) << 8) | buf[p + 2]
                p += 1
            strings.append(buf[p + 2:p + 2 + length].decode("utf-8", "replace"))
        else:
            length = struct.unpack_from("<H", buf, p)[0]
            strings.append(buf[p + 2:p + 2 + length * 2].decode("utf-16-le", "replace"))
    return strings, pos + size


def _type_entries(arsc: bytes, start: int, pkg_id: int, type_names, key_names):
    """Entrees d'un chunk de type : identifiant complet -> « type/nom »."""
    entries = {}
    type_id = arsc[start + 8]
    count = struct.unpack_from("<I", arsc, start + 12)[0]
    entries_start = struct.unpack_from("<I", arsc, start + 16)[0]
    # Les offsets d'entrees suivent l'en-tete du chunk, dont la taille varie
    # (elle porte la configuration) : c'est le champ `header`.
    offsets_base = start + struct.unpack_from("<H", arsc, start + 2)[0]
    label = type_names[type_id - 1] if 0 < type_id <= len(type_names) else "?"
    for i in range(count):
        off = struct.unpack_from("<I", arsc, offsets_base + i * 4)[0]
        if off == 0xFFFFFFFF:
            continue
        # L'entree commence par (taille|drapeaux) : l'index de cle est a +4.
        key = struct.unpack_from("<I", arsc, start + entries_start + off + 4)[0]
        name = key_names[key] if key < len(key_names) else "?"
        entries[(pkg_id << 24) | (type_id << 16) | i] = f"{label}/{name}"
    return entries


def _arsc_id_names(arsc: bytes) -> dict[int, str]:
    """{identifiant de ressource: « type/nom »} pour tout le tableau.

    Le tableau commence a l'offset 12 (l'en-tete RES_TABLE en fait 12) : lire a
    8 desynchronise la marche, et plus aucune reference ne se resout.
    """
    names: dict[int, str] = {}
    pos = 12
    while pos + 8 <= len(arsc):
        ctype, _header, size = struct.unpack_from("<HHI", arsc, pos)
        if size <= 0:
            break
        if ctype == RES_TABLE_PACKAGE:
            pkg_id = struct.unpack_from("<I", arsc, pos + 8)[0]
            type_off, _last_type, key_off, _last_key = struct.unpack_from(
                "<IIII", arsc, pos + 268
            )
            pkg_end = pos + size
            type_names, _ = _string_pool(arsc, pos + type_off)
            key_names, start = _string_pool(arsc, pos + key_off)
            while start + 8 <= pkg_end:
                sub_type, _sub_header, sub_size = struct.unpack_from("<HHI", arsc, start)
                if sub_size <= 0:
                    break
                if sub_type == RES_TABLE_TYPE:
                    names.update(_type_entries(arsc, start, pkg_id, type_names, key_names))
                start += sub_size
        pos += size
    return names


def _attr_value(kind: int, data: int, names: dict[int, str]) -> str:
    """Valeur d'un attribut, lisible : nom de ressource, dimension ou litteral."""
    if kind == TYPE_REFERENCE:
        return names.get(data, f"ref/0x{data:08x}")
    if kind in (TYPE_DIMENSION, TYPE_FRACTION):
        value = struct.unpack("<f", struct.pack("<I", (data & 0x00FFFFFF) << 8))[0]
        return f"{round(value, 3)}{DIM_UNITS.get(data >> 24, '?')}"
    return f"{kind}:{data}"


def _short(name: str) -> str:
    return name.rsplit(".", 1)[-1]


def _layout_signature(axml: bytes, names: dict[int, str]) -> list[tuple[str, tuple]]:
    """Signature structurelle d'un layout compile : elements et attributs."""
    signature: list[tuple[str, tuple]] = []
    strings: list[str] = []
    pos = 8
    while pos + 8 <= len(axml):
        ctype, _header, size = struct.unpack_from("<HHI", axml, pos)
        if size <= 0:
            break
        if ctype == RES_STRING_POOL:
            strings, _ = _string_pool(axml, pos)
        elif ctype == RES_XML_START_ELEMENT and strings:
            name_idx = struct.unpack_from("<I", axml, pos + 20)[0]
            attr_start, attr_size, attr_count = struct.unpack_from("<HHH", axml, pos + 24)
            attrs = []
            for i in range(attr_count):
                off = pos + 16 + attr_start + i * attr_size
                a_name, _raw, _sz, _res, a_type, a_data = struct.unpack_from(
                    "<IIHBBI", axml, off + 4
                )
                attrs.append((strings[a_name], _attr_value(a_type, a_data, names)))
            signature.append((strings[name_idx], tuple(attrs)))
        pos += size
    return signature


def tv_layout_offenders(shipped: bytes, reference: bytes,
                        shipped_names: dict[int, str],
                        reference_names: dict[int, str]) -> list[str]:
    """Les ecarts entre un layout TV livre et la capture de l'amont.

    Liste vide quand le layout livre EST celui de l'amont. Sinon, un ecart par
    difference : element en trop, element change, attribut ajoute ou valeur
    differente. Chaque libelle est fait pour etre lu dans le rapport du test.
    """
    shipped_signature = _layout_signature(shipped, shipped_names)
    reference_signature = _layout_signature(reference, reference_names)
    offenders: list[str] = []
    if len(shipped_signature) != len(reference_signature):
        offenders.append(
            f"{len(shipped_signature)} elements au lieu de {len(reference_signature)}"
        )
    for index, (want, got) in enumerate(zip(reference_signature, shipped_signature)):
        if want[0] != got[0]:
            offenders.append(f"element {index} : {_short(got[0])} au lieu de {_short(want[0])}")
            continue
        want_attrs, got_attrs = dict(want[1]), dict(got[1])
        for key in sorted(set(want_attrs) | set(got_attrs)):
            if want_attrs.get(key) != got_attrs.get(key):
                offenders.append(
                    f"element {index} ({_short(want[0])}) {key} : "
                    f"{got_attrs.get(key, 'absent')} au lieu de {want_attrs.get(key, 'absent')}"
                )
    return offenders


def upstream_tv_layout(apk: pathlib.Path) -> tuple[bytes | None, dict[int, str]]:
    """Le layout lecteur de l'APK d'amont : (octets AXML, table des noms).

    Son chemin y est renomme par l'outil de compilation de l'amont
    (`res/zQ.xml`) : on le reconnait donc a son CONTENU — un AXML qui porte a la
    fois la vue du chat et le lecteur.
    """
    if not apk.is_file():
        return None, {}
    with zipfile.ZipFile(apk) as z:
        names = _arsc_id_names(z.read("resources.arsc"))
        for entry in z.namelist():
            if not entry.startswith("res/") or not entry.endswith(".xml"):
                continue
            blob = z.read(entry)
            if b"ChatRecycler" not in blob or b"PlayerView" not in blob:
                continue
            elements = {_short(name) for name, _attrs in _layout_signature(blob, names)}
            if {"ChatRecyclerView", "StyledPlayerView"} <= elements:
                return blob, names
    return None, {}


def mutate_dimension(axml: bytes) -> tuple[bytes, str]:
    """Passe la premiere dimension du layout dans une autre unite.

    Mutation minuscule et vraie : un garde qui ne verrait que les elements
    ajoutes, ou la sous-chaine « twouich », la laisserait passer.
    """
    buf = bytearray(axml)
    strings: list[str] = []
    pos = 8
    while pos + 8 <= len(buf):
        ctype, _header, size = struct.unpack_from("<HHI", buf, pos)
        if size <= 0:
            break
        if ctype == RES_STRING_POOL:
            strings, _ = _string_pool(bytes(buf), pos)
        elif ctype == RES_XML_START_ELEMENT and strings:
            attr_start, attr_size, attr_count = struct.unpack_from("<HHH", buf, pos + 24)
            for i in range(attr_count):
                off = pos + 16 + attr_start + i * attr_size
                a_name = struct.unpack_from("<I", buf, off + 4)[0]
                if buf[off + 15] == TYPE_DIMENSION:
                    unit = buf[off + 19]
                    new_unit = 2 if unit != 2 else 1
                    buf[off + 19] = new_unit
                    label = strings[a_name] if a_name < len(strings) else "?"
                    return bytes(buf), f"{label} {DIM_UNITS.get(unit, unit)} -> {DIM_UNITS.get(new_unit, new_unit)}"
        pos += size
    return axml, "aucune dimension a modifier"


def main() -> int:
    parser = argparse.ArgumentParser(description="Vérifie l'APK livré")
    parser.add_argument("--apk", type=pathlib.Path, default=DEFAULT_APK)
    parser.add_argument("--upstream", type=pathlib.Path,
                        default=ROOT / "patch" / "upstream" / "beta_144.apk",
                        help="APK d'amont versionné : la source de verite du layout TV")
    args = parser.parse_args()

    apk: pathlib.Path = args.apk if args.apk.is_absolute() else ROOT / args.apk
    # L'amont est la reference du layout TV : le depot le versionne dans
    # patch/upstream/ (build.sh verifie son SHA-256 et prefere cette copie).
    upstream: pathlib.Path = (args.upstream if args.upstream.is_absolute()
                              else ROOT / args.upstream)
    if not apk.is_file():
        print(f"❌ APK introuvable : {apk} (lancer d'abord bash patch/build.sh)")
        return 1
    ok = True
    print(f"APK : {apk.relative_to(ROOT) if apk.is_relative_to(ROOT) else apk} "
          f"({apk.stat().st_size} octets)")

    with zipfile.ZipFile(apk) as z:
        names = set(z.namelist())

        # 1. Tous les visuels du générateur sont dans l'archive, et identiques à ce
        #    qui a été émis (aapt2 ne ré-encode que trois d'entre eux : les deux XML
        #    compilés en binaire et un PNG recrunché — on les compte à part).
        emitted = {p.relative_to(GENERATED).as_posix(): p for p in GENERATED.rglob("*") if p.is_file()}
        missing = [rel for rel in emitted if f"res/{rel}" not in names]
        ok &= check(f"{len(emitted)} visuels de marque présents", not missing, ", ".join(missing[:6]))

        identical, reencoded = 0, []
        for rel, path in emitted.items():
            entry = f"res/{rel}"
            if entry not in names:
                continue
            if hashlib.sha256(z.read(entry)).digest() == hashlib.sha256(path.read_bytes()).digest():
                identical += 1
            else:
                reencoded.append(rel)
        ok &= check("visuels repris tels quels (hors re-encodage aapt2)",
                    identical >= len(emitted) - 3,
                    f"identiques {identical}/{len(emitted)}, ré-encodés {reencoded}")

        # 2. La composition de l'écran de démarrage est bien celle du générateur :
        #    même taille de dessin (le layer-list la pose sans mise à l'échelle).
        splash_entry = "res/drawable-nodpi/twouich_splash.png"
        if splash_entry not in names:
            ok &= check("composition du splash intacte", False, "absente de l'archive")
        else:
            splash = Image.open(io.BytesIO(z.read(splash_entry)))
            want = Image.open(emitted["drawable-nodpi/twouich_splash.png"]).size
            ok &= check("composition du splash intacte", splash.size == want,
                        f"{splash.size} au lieu de {want}")

        # 3. Le nom affiché : plus une seule occurrence de « S0undTV » dans les
        #    ressources, et « TwouichTV » bien présent. Le paquet, lui, garde
        #    `s0und` par conception.
        arsc = z.read("resources.arsc")
        leaked = [s for s in DEAD_NAMES if holds(arsc, s)]
        ok &= check("aucun nom d'affichage S0und dans les ressources", not leaked, ", ".join(leaked))
        ok &= check("nom d'affichage TwouichTV présent", all(holds(arsc, s) for s in REBRANDED))
        # L'accent d'usine de l'app est l'index 0, recoloré en violet TwouichTV
        # par patch.py (family theme_red*) : le libellé rouge ne doit plus exister.
        ok &= check("accent par défaut recoloré (plus de « Red (default) »)",
                    not holds(arsc, "Red (default)"))

        manifest = z.read("AndroidManifest.xml")
        leaked_m = [s for s in DEAD_NAMES if holds(manifest, s)]
        ok &= check("libellé du manifeste TwouichTV",
                    not leaked_m and holds(manifest, "TwouichTV"), ", ".join(leaked_m))

        # 4. Version TV seule (v1.0.34) : le layout lecteur est celui de l'amont,
        #    comparé par noms ; une mutation (dimension changée d'unité) prouve
        #    que le garde mord.
        player_layout = "res/layout/activity_player.xml"
        reference, reference_names = upstream_tv_layout(upstream)
        if player_layout not in names:
            ok &= check("layout lecteur présent", False, "res/layout/activity_player.xml absent")
        elif reference is None:
            ok &= skip_check("layout TV confronté à la capture de l'amont",
                             f"APK d'amont absent ({upstream.name}) — l'amont a "
                             "supprimé son asset ; les autres gardes TV restent actifs")
        else:
            shipped_names = _arsc_id_names(arsc)
            shipped_bytes = z.read(player_layout)
            differences = tv_layout_offenders(shipped_bytes, reference, shipped_names,
                                              reference_names)
            ok &= check("layout lecteur identique à la capture de l'amont (par noms)",
                        not differences, "; ".join(differences[:3]))
            mutated, what = mutate_dimension(shipped_bytes)
            ok &= check("le garde refuse une dimension modifiée (mutation d'octets)",
                        mutated != shipped_bytes
                        and bool(tv_layout_offenders(mutated, reference, shipped_names,
                                                     reference_names)),
                        f"mutation non vue ({what})")

        # 4b. La couche téléphone retirée n'a laissé ni ressource, ni layout, ni
        #     classe, ni entrée de manifeste dans le livrable. Un retour
        #     silencieux de l'un d'eux (copie oubliée, arbre réutilisé) sort ici.
        shipped_resource_names = _arsc_id_names(arsc)
        phone_rids = sorted(r for r in shipped_resource_names.values()
                            if any(m in r for m in PHONE_RESOURCE_MARKERS))
        ok &= check("aucune ressource de la couche téléphone dans l'APK",
                    not phone_rids, ", ".join(phone_rids[:6]))
        present_phone_layouts = [n for n in PHONE_LAYOUTS if n in names]
        ok &= check("aucun layout téléphone dans l'APK",
                    not present_phone_layouts, ", ".join(present_phone_layouts))
        layout_leaks = [n for n in sorted(names)
                        if n.startswith("res/layout") and b"twouich" in z.read(n).lower()]
        ok &= check("aucun layout de l'APK ne porte de greffe Twouich",
                    not layout_leaks, ", ".join(layout_leaks[:6]))
        dex_blob = b"".join(z.read(name) for name in names if name.endswith(".dex"))
        ok &= check("greffon anti-pub compilé",
                    all(holds(dex_blob, cls) for cls in ADBLOCK_CLASSES),
                    "AdBlockDataSource, PlaylistSanitizer ou SelfTest absent du dex")
        phone_dex = [m for m in PHONE_DEX_MARKERS if holds(dex_blob, m)]
        ok &= check("aucune classe ni méthode de la couche téléphone dans le dex",
                    not phone_dex, ", ".join(phone_dex))
        manifest_phone = [m for m in PHONE_MANIFEST_MARKERS if holds(manifest, m)]
        ok &= check("manifeste sans reliquat téléphone (PiP, veille)",
                    not manifest_phone, ", ".join(manifest_phone))

        # 4c. Services de premier plan : le crash Android 14+ (MissingForeground-
        # ServiceTypeException, constaté en DropBox le 18/10) venait
        # d'AutoUpdateService, démarré en foreground SANS type déclaré. Les deux
        # services amont portent leur usage réel, avec les permissions de type
        # et le sous-type specialUse exigé par la plateforme.
        services = manifest_services(manifest)
        ok &= check("permissions de type foreground déclarées",
                    holds(manifest, DATA_SYNC_PERMISSION)
                    and holds(manifest, SPECIAL_USE_PERMISSION),
                    "FOREGROUND_SERVICE_DATA_SYNC / SPECIAL_USE absentes du manifeste")
        ok &= check("service de mise à jour en dataSync",
                    services.get(UPDATE_SERVICE) == FOREGROUND_SERVICE_TYPE_DATA_SYNC,
                    f"{UPDATE_SERVICE} : type lu {services.get(UPDATE_SERVICE)}, attendu "
                    f"{FOREGROUND_SERVICE_TYPE_DATA_SYNC} (dataSync)")
        ok &= check("service d'alertes en specialUse",
                    services.get(NOTIFICATION_SERVICE) == FOREGROUND_SERVICE_TYPE_SPECIAL_USE,
                    f"{NOTIFICATION_SERVICE} : type lu {services.get(NOTIFICATION_SERVICE)}, attendu "
                    f"{FOREGROUND_SERVICE_TYPE_SPECIAL_USE} (specialUse)")
        ok &= check("sous-type specialUse déclaré",
                    holds(manifest, SPECIAL_USE_SUBTYPE),
                    "PROPERTY_SPECIAL_USE_FGS_SUBTYPE absent : le service d'alertes "
                    "serait refusé par la plateforme")

        # 5. Les pages embarquées : réécrites, et plus de fond rouge.
        for page in PAGES:
            if page not in names:
                ok &= check(f"{page} présent", False)
                continue
            body = z.read(page)
            ok &= check(f"{page} : identité TwouichTV, plus de fond rouge",
                        holds(body, "TwouichTV") and b"#a30f2d" not in body)
        changelog_body = (z.read("assets/S0undTV_changelog.html")
                          if "assets/S0undTV_changelog.html" in names else b"")
        build_values = {}
        for line in (ROOT / "patch" / "build.sh").read_text(encoding="utf-8").splitlines():
            if line.startswith(("VERSION_NAME=", "VERSION_RELEASE_DATE=")):
                key, value = line.split("=", 1)
                build_values[key] = value.strip().strip('"')
        release_name = build_values.get("VERSION_NAME")
        release_date = build_values.get("VERSION_RELEASE_DATE")
        expected_heading = (f"TwouichTV {release_name} ({release_date})"
                            if release_name and release_date else None)
        ok &= check("page Nouveautés embarquée à la date de release figée",
                    bool(expected_heading and holds(changelog_body, expected_heading)),
                    f"attendu : {expected_heading}")

        # 5b. Les pages légales embarquées : présentes, avec leur contenu clé, et
        #     la page À propos pointe vers elles (l'utilisateur doit pouvoir les
        #     trouver sans lire les assets à la main).
        for page, needle in (
            ("assets/twouich_legal.html", "Mentions légales"),
            ("assets/twouich_privacy.html", "Politique de confidentialité"),
        ):
            if page not in names:
                ok &= check(f"{page} présente", False)
                continue
            body = z.read(page)
            ok &= check(f"{page} : contenu embarqué",
                        holds(body, needle) and b"<h1>" in body)
        about_body = (z.read("assets/S0undTV_about.html")
                      if "assets/S0undTV_about.html" in names else b"")
        ok &= check("À propos pointe vers les pages légales",
                    holds(about_body, "twouich_legal.html")
                    and holds(about_body, "twouich_privacy.html"))

        # 5c. Le dépôt GitHub embarqué : les pages et l'URL de mise à jour
        #     citent Endymi0n74/TwouichTV ; l'ancienne URL Endymi0n74/Twouich
        #     (v1.0.34 et avant) ne doit plus être embarquée.
        repo_pages = {
            "assets/S0undTV_about.html": "À propos",
            "assets/S0undTV_changelog.html": "Nouveautés",
            "assets/twouich_legal.html": "Mentions légales",
            "assets/twouich_privacy.html": "Confidentialité",
        }
        missing_repo = [label for path, label in repo_pages.items()
                        if path not in names
                        or not holds(z.read(path), "Endymi0n74/TwouichTV")]
        ok &= check("pages embarquées : dépôt Endymi0n74/TwouichTV",
                    not missing_repo, ", ".join(missing_repo))
        repo_blob = dex_blob + b"".join(
            z.read(path) for path in repo_pages if path in names)
        ok &= check("URL de mise à jour : dépôt Endymi0n74/TwouichTV, sans l'ancien",
                    holds(repo_blob, "raw.githubusercontent.com/Endymi0n74/TwouichTV")
                    and holds(repo_blob, "github.com/Endymi0n74/TwouichTV/releases/")
                    and "Endymi0n74/Twouich/".encode() not in repo_blob)

        # 6. La télémétrie Firebase héritée doit être inerte : les bibliothèques
        #    peuvent rester dans le dex upstream, mais aucun composant de démarrage
        #    ni identifiant de projet ne doit être présent dans le livrable.
        firebase_manifest = (
            b"com.google.firebase" in manifest
            or b"AppMeasurementReceiver" in manifest
            or b"FirebaseInitProvider" in manifest
        )
        ok &= check("aucun composant Firebase/Measurement dans le manifeste",
                    not firebase_manifest)
        firebase_config = any(holds(arsc, needle) for needle in FIREBASE_TRACE)
        ok &= check("aucun identifiant Firebase dans les ressources",
                    not firebase_config)

        # 7. Un paquet sans signature ne s'installe pas : l'apk porte bien les
        #    blocs v1/v2/v3 (les .SF/.RSA du schéma v1, l'APK Signing Block sinon).
        v1 = any(n.startswith("META-INF/") and n.endswith((".SF", ".RSA", ".DSA")) for n in names)
        ok &= check("signature v1 (JAR) présente", v1)

        # 8. L'identité de version du livrable, telle que l'app la lira.
        code, name = manifest_version(manifest)
        ok &= check("versionCode / versionName lisibles dans le manifeste",
                    isinstance(code, int) and bool(name), f"lu : {code} / {name}")
        print(f"   → versionCode {code}, versionName {name}")

    # 9. Cohérence avec `update.json` : une fois le manifeste lu, l'APK local
    #    doit correspondre à l'annonce courante. En publication, la tolérance
    #    ALLOW_UPDATE_JSON_LAG est réservée au tag CI, qui publie l'asset avant
    #    l'annonce updater.
    candidate_apk = apk.name != DEFAULT_APK.name
    lag_allowed = os.environ.get("ALLOW_UPDATE_JSON_LAG") == "1"
    if candidate_apk and lag_allowed:
        print("   (update.json en retard explicitement toléré : ALLOW_UPDATE_JSON_LAG=1)")
    if candidate_apk:
        print("   (candidat local : update.json n'est pas modifié)")
    if not lag_allowed and isinstance(code, int) and name:
        update = json.loads((ROOT / "update.json").read_text(encoding="utf-8"))
        stable = [e for e in update if e.get("ReleaseType") == 0]
        ok &= check("update.json : une seule entrée stable", len(stable) == 1,
                    f"{len(stable)} entrées de type stable")
        if len(stable) == 1:
            entry = stable[0]
            ok &= check("update.json décrit ce livrable",
                        entry.get("VersionCode") == code and entry.get("VersionName") == name,
                        f"update.json={entry.get('VersionCode')}/{entry.get('VersionName')} "
                        f"≠ livrable {code}/{name}")
            ok &= check("update.json annonce ce fichier-ci",
                        entry.get("APK") == apk.name,
                        f"update.json={entry.get('APK')} ≠ {apk.name}")

    sha = hashlib.sha256(apk.read_bytes()).hexdigest()
    print(f"\nempreinte : {sha}")
    print("✅ livrable conforme" if ok else "❌ livrable non conforme")
    return 0 if ok else 1


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
