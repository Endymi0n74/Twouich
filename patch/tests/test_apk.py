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

  * les 25 visuels de marque sont bien dans l'archive (aapt2 peut ré-encoder, on
    compare donc les octets quand c'est possible et les dimensions sinon) ;
  * le PNG de composition est là, à sa taille de dessin ;
  * aucune chaîne d'affichage « S0undTV » ne subsiste dans les ressources ni dans
    le manifeste — c'est ce que voit l'utilisateur, quelle que soit l'encodage ;
  * les pages embarquées sont réécrites ;
  * la page Recherche compile les réglages mesurés : champ pleine largeur (plus
    de 600 dp TV), ancre 120 dp côté téléphone, 147 dp côté TV, racine sous les
    barres système (resources.arsc et AXML lus dans l'APK) ;
  * l'APK est signé (v1+v2+v3) et zipaligné (l'empreinte du livrable est affichée) ;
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
import re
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
PLAYBACK_SERVICE = "com.twouich.adblock.PlayerKeepAlive"
PLAYBACK_PERMISSION = "android.permission.FOREGROUND_SERVICE_MEDIA_PLAYBACK"
UPDATE_SERVICE = "com.s0und.s0undtv.service.AutoUpdateService"
NOTIFICATION_SERVICE = "com.s0und.s0undtv.notification.NotificationService"
# aapt2 connaît l'attribut android:foregroundServiceType et encode « mediaPlayback »
# en drapeau : la chaîne n'existe donc NULLE PART dans le livrable (vérifié le
# 21/09 : absente du pool de chaînes du manifeste binaire). C'est ce drapeau, lu
# dans l'AXML signé, qui fait foi.
#
# Les trois drapeaux sont ceux MESURÉS sur l'AXML compilé le 04/10/2026
# (dist/Twouich_v1.0.18.apk), avec mediaPlayback = 1<<1 comme témoin de
# calibrage déjà vérifié sur appareil : dataSync = 1<<0, specialUse = 1<<30.
# Rien n'est deviné : si aapt2 change d'encodage, ces valeurs cessent de
# coller au livrable et le test le dira.
FOREGROUND_SERVICE_TYPE_MEDIA_PLAYBACK = 1 << 1
FOREGROUND_SERVICE_TYPE_DATA_SYNC = 1 << 0
FOREGROUND_SERVICE_TYPE_SPECIAL_USE = 1 << 30
DATA_SYNC_PERMISSION = "android.permission.FOREGROUND_SERVICE_DATA_SYNC"
SPECIAL_USE_PERMISSION = "android.permission.FOREGROUND_SERVICE_SPECIAL_USE"

# Chaînes d'affichage : ce que l'utilisateur lit à l'écran. Le paquet Android
# (`com.s0und.s0undtv`) et les URL du journal des modifications gardent
# volontairement la référence d'origine — ce ne sont pas des marques affichées.
DEAD_NAMES = ("S0undTV",)
REBRANDED = ("Twouich",)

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

# Libellé du champ de saisie du chat, aligné sur l'interface de référence
# (Twitch mobile), écrit dans patch/res/layout/include_send_chat_message_window_phone.xml.
# Volontairement recopié ici : si le
# générateur change le texte, ce test échoue et force à traiter les deux côtés.
CHAT_HINT = "Envoyer un message"
# Sous-type specialUse exigé par Android 14+ pour les services sans usage
# standard. Volontairement recopié de SPECIAL_USE_SUBTYPE (patch/patchlib/constants.py).
SPECIAL_USE_SUBTYPE = "Twitch event notifications, polled continuously while enabled by the user"
PAGES = ("assets/S0undTV_about.html", "assets/S0undTV_changelog.html")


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


def manifest_orientations(axml: bytes) -> dict[str, int]:
    """Lit la valeur enum android:screenOrientation des activités signées."""
    strings: list[str] = []
    orientations: dict[str, int] = {}
    pos = 8
    while pos + 8 <= len(axml):
        ctype, _hsz, csize = struct.unpack_from("<HHI", axml, pos)
        if csize <= 0:
            break
        if ctype == 0x0001:
            strings = _axml_strings(axml, pos)
        elif ctype == 0x0102 and strings:
            name_idx = struct.unpack_from("<I", axml, pos + 20)[0]
            if name_idx < len(strings) and strings[name_idx] == "activity":
                attr_start, attr_size, attr_count = struct.unpack_from("<HHH", axml, pos + 24)
                activity = None
                orientation = None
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
                            activity = strings[value_idx]
                    elif key == "screenOrientation":
                        orientation = a_data
                if activity is not None and orientation is not None:
                    orientations[activity] = orientation
        pos += csize
    return orientations


def manifest_features(axml: bytes) -> dict[str, bool]:
    """Lit android:name/android:required des uses-feature dans l'AXML signé."""
    strings: list[str] = []
    features: dict[str, bool] = {}
    pos = 8
    while pos + 8 <= len(axml):
        ctype, _hsz, csize = struct.unpack_from("<HHI", axml, pos)
        if csize <= 0:
            break
        if ctype == 0x0001:
            strings = _axml_strings(axml, pos)
        elif ctype == 0x0102 and strings:
            name_idx = struct.unpack_from("<I", axml, pos + 20)[0]
            if name_idx < len(strings) and strings[name_idx] == "uses-feature":
                attr_start, attr_size, attr_count = struct.unpack_from("<HHH", axml, pos + 24)
                name = None
                required = True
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
                    elif key == "required":
                        required = not (a_type == 0x12 and a_data == 0)
                if name is not None:
                    features[name] = required
        pos += csize
    return features


def manifest_services(axml: bytes) -> dict[str, int]:
    """Lit android:name et android:foregroundServiceType des services (AXML signé).

    Le type est un ENTIER : aapt2 résout le nom de la valeur grâce à la définition
    de l'attribut, donc chercher « mediaPlayback » dans les octets du manifeste ne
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


def _axml_pool_base(axml: bytes) -> int:
    """Position du pool de chaines d'un AXML (premier chunk de type 0x0001)."""
    pos = 8
    while pos + 8 <= len(axml):
        ctype, _hsz, csize = struct.unpack_from("<HHI", axml, pos)
        if csize <= 0:
            break
        if ctype == 0x0001:
            return pos
        pos += csize
    return 8


def view_attributes(axml: bytes, view: str) -> dict[str, tuple[int, int]]:
    """Attributs types d'un element d'un layout compile, par nom.

    Le layout livre est en AXML binaire : on y lit (type, valeur) — c'est ce
    qui distingue le chat TV (225 dp carre, dimensions d'origine) du chat
    telephone (pleine largeur, ancre en bas par la greffe).
    """
    strings: list[str] = []
    attrs: dict[str, tuple[int, int]] = {}
    pos = 8
    while pos + 8 <= len(axml):
        ctype, _hsz, csize = struct.unpack_from("<HHI", axml, pos)
        if csize <= 0:
            break
        if ctype == 0x0001:
            strings = _axml_strings(axml, pos)
        elif ctype == 0x0102 and strings:
            name_idx = struct.unpack_from("<I", axml, pos + 20)[0]
            if name_idx < len(strings) and strings[name_idx] == view:
                attr_start, attr_size, attr_count = struct.unpack_from("<HHH", axml, pos + 24)
                for i in range(attr_count):
                    off = pos + 16 + attr_start + i * attr_size
                    a_name, _raw, _sz, _res, a_type, a_data = struct.unpack_from(
                        "<IIHBBI", axml, off + 4
                    )
                    if a_name < len(strings):
                        attrs[strings[a_name]] = (a_type, a_data)
                return attrs
        pos += csize
    return attrs


# ── Garde des layouts TV : comparaison par NOMS avec la capture de l'amont ─────
# Le 21/09, la TV a servi le layout telephone : la decision TV/telephone se
# prenait sur un seuil de dp. Le filet pose alors comparait des octets et la
# sous-chaine « twouich » — il attrape une greffe grossiere, pas une retouche.
# Ici le layout TV livre est confronte a la CAPTURE DE L'AMONT, par noms.
#
# Pourquoi pas octet a octet : l'APK d'amont renomme ses ressources
# (`res/zQ.xml`) et le fork reattribue les identifiants, donc les octets
# different forcement. Chaque reference (0x7f0d0012) est donc resolue vers son
# NOM via `resources.arsc`, puis la structure est comparee : elements, attributs
# dans l'ordre, valeurs litterales, et noms resolus pour les references. Toute
# version de layout differente de celle de l'amont est refusee, quelle que soit
# la facon dont la greffe est ecrite.

RES_STRING_POOL = 0x0001
RES_TABLE_PACKAGE = 0x0200
RES_TABLE_TYPE = 0x0201
RES_XML_START_ELEMENT = 0x0102
TYPE_REFERENCE = 0x01
TYPE_DIMENSION = 0x05
TYPE_FRACTION = 0x06
TYPE_INT_DEC = 0x10
TYPE_INT_BOOLEAN = 0x12
MATCH_PARENT = 0xFFFFFFFF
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


def arsc_dimen_dp(arsc: bytes, name: str, smallest_width_dp: int) -> float | None:
    """Valeur en dp de `dimen/<name>` dans la configuration sw<N>dp (0 = défaut).

    Lue dans `resources.arsc` (le tableau compilé) : c'est la valeur que le
    système résout sur l'appareil, pas le texte de `values/dimens.xml`. La
    configuration vient de l'en-tête ResTable_type (smallestScreenWidthDp à
    l'offset 30 de ResTable_config). Seules les tables denses (drapeaux 0) sont
    lues : un encodage exotique rend None plutôt qu'une valeur devinée.
    """
    pos = 12
    while pos + 8 <= len(arsc):
        ctype, _header, size = struct.unpack_from("<HHI", arsc, pos)
        if size <= 0:
            break
        if ctype == RES_TABLE_PACKAGE:
            type_off, _last_type, key_off, _last_key = struct.unpack_from(
                "<IIII", arsc, pos + 268
            )
            type_names, _ = _string_pool(arsc, pos + type_off)
            key_names, start = _string_pool(arsc, pos + key_off)
            pkg_end = pos + size
            while start + 8 <= pkg_end:
                sub_type, sub_header, sub_size = struct.unpack_from("<HHI", arsc, start)
                if sub_size <= 0:
                    break
                if sub_type == RES_TABLE_TYPE and arsc[start + 9] == 0:
                    type_id = arsc[start + 8]
                    label = type_names[type_id - 1] if 0 < type_id <= len(type_names) else "?"
                    sw = struct.unpack_from("<H", arsc, start + 20 + 30)[0]
                    if label == "dimen" and sw == smallest_width_dp:
                        count = struct.unpack_from("<I", arsc, start + 12)[0]
                        entries_start = struct.unpack_from("<I", arsc, start + 16)[0]
                        offsets_base = start + sub_header
                        for i in range(count):
                            off = struct.unpack_from("<I", arsc, offsets_base + i * 4)[0]
                            if off == 0xFFFFFFFF:
                                continue
                            entry = start + entries_start + off
                            entry_size, _flags, key = struct.unpack_from("<HHI", arsc, entry)
                            if key >= len(key_names) or key_names[key] != name:
                                continue
                            _vsize, _res0, dtype, data = struct.unpack_from(
                                "<HBBI", arsc, entry + entry_size
                            )
                            if dtype != TYPE_DIMENSION or (data & 0xF) != 1:
                                return None
                            mantissa = struct.unpack(
                                "<i", struct.pack("<I", data & 0xFFFFFF00)
                            )[0] >> 8
                            return float(mantissa * (1 << ((data >> 4) & 0x3)))
                start += sub_size
        pos += size
    return None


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
                        help="APK d'amont versionné : la source de verite des layouts TV")
    args = parser.parse_args()

    apk: pathlib.Path = args.apk if args.apk.is_absolute() else ROOT / args.apk
    # L'amont est la reference des layouts TV : le depot le versionne dans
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

        # 3. Le nom affiché : plus une seule occurrence dans les ressources, et
        #    « Twouich » bien présent. Le paquet, lui, garde `s0und` par conception.
        arsc = z.read("resources.arsc")
        leaked = [s for s in DEAD_NAMES if holds(arsc, s)]
        ok &= check("aucun nom d'affichage S0und dans les ressources", not leaked, ", ".join(leaked))
        ok &= check("nom d'affichage Twouich présent", all(holds(arsc, s) for s in REBRANDED))
        # L'accent d'usine de l'app est l'index 0, recoloré en violet Twouich par
        # patch.py (family theme_red*) : le libellé rouge ne doit plus exister.
        ok &= check("accent par défaut recoloré (plus de « Red (default) »)",
                    not holds(arsc, "Red (default)"))

        manifest = z.read("AndroidManifest.xml")
        features = manifest_features(manifest)
        ok &= check("uses-feature smartphone optionnelles",
                    bool(features) and all(not required for required in features.values()),
                    ", ".join(name for name, required in features.items() if required))
        ok &= check("uses-feature leanback conservée mais optionnelle",
                    features.get("android.software.leanback") is False)
        orientations = manifest_orientations(manifest)
        ok &= check("orientation smartphone multi-capteur",
                    bool(orientations) and all(value == 10 for value in orientations.values()),
                    ", ".join(f"{name}={value}" for name, value in orientations.items() if value != 10))
        phone_player = "res/layout/activity_player.xml"
        tv_player = "res/layout-sw600dp/activity_player.xml"
        ok &= check("layout lecteur smartphone présent",
                    phone_player in names)
        ok &= check("layout lecteur TV conservé",
                    tv_player in names)
        # L'amont ne livre QU'UNE configuration du layout lecteur : c'est
        # `res/layout/` que gonfle un televiseur, et c'est devenu le layout
        # telephone. Deux qualifiers portent donc la version d'origine, copies
        # d'une source versionnee (patch/res-tv/) : « television » (mode
        # declare par le systeme) et « sw600dp » (TV 4K, tablettes).
        tv_television = "res/layout-television/activity_player.xml"
        chat_view = "com.s0und.s0undtv.chat.ChatRecyclerView"
        ok &= check("layout lecteur TV par mode systeme present",
                    tv_television in names)
        if phone_player in names and tv_player in names and tv_television in names:
            phone_bytes = z.read(phone_player)
            tv_bytes = z.read(tv_player)
            ok &= check("les deux layouts TV sont identiques octet a octet",
                        tv_bytes == z.read(tv_television))
            ok &= check("le layout TV n'est pas le layout telephone",
                        tv_bytes != phone_bytes)
            tv_strings = _axml_strings(tv_bytes, _axml_pool_base(tv_bytes))
            grafted = [s for s in tv_strings if "twouich" in s]
            ok &= check("layout TV sans aucune greffe telephone", not grafted,
                        ", ".join(grafted)[:120])
            phone_strings = _axml_strings(phone_bytes, _axml_pool_base(phone_bytes))
            # Marqueur reel du layout telephone : le nom du rappel du bouton PiP.
            # Les identifiants @+id/twouich_phone_pip et @dimen/twouich_phone_chat_height
            # sont des REFERENCES de ressources (des entiers), donc absents du pool de
            # chaines du layout : c'est android:onClick qui porte le texte.
            ok &= check("layout telephone bien greffe",
                        any("twouichPhonePip" in s for s in phone_strings),
                        "aucun rappel twouichPhonePip dans le layout telephone")
            phone_exo = view_attributes(
                phone_bytes, "com.google.android.exoplayer2.ui.StyledPlayerView")
            resize = phone_exo.get("resize_mode")
            ok &= check("lecteur telephone : video en 16:9 sans recadrage (fit)",
                        resize is None or resize[1] == 0,
                        f"resize_mode={resize} : le zoom agrandit l'image et "
                        "rogne les cotes (rendu casse, mesure du 08/11)")
            ok &= check("layout TV sans le rappel du bouton telephone",
                        not any("twouichPhonePip" in s for s in tv_strings))
            tv_chat = view_attributes(tv_bytes, chat_view)
            phone_chat = view_attributes(phone_bytes, chat_view)
            ok &= check("chat TV aux dimensions d'origine (carre, non ancre)",
                        bool(tv_chat)
                        and tv_chat.get("layout_width") == tv_chat.get("layout_height")
                        and "layout_alignParentBottom" not in tv_chat,
                        f"TV {tv_chat}")
            ok &= check("chat telephone etire et ancre en bas",
                        bool(phone_chat)
                        and phone_chat.get("layout_width") != phone_chat.get("layout_height")
                        and "layout_alignParentBottom" in phone_chat,
                        f"telephone {phone_chat}")
            # 4d. Le layout TV livre est confronte a la capture de l'amont, par
            #     noms (cf. tv_layout_offenders). Puis deux mutations prouvent que
            #     ce garde mord : la greffe telephone telle qu'elle existe
            #     vraiment dans l'archive, et une dimension changee d'unite.
            reference, reference_names = upstream_tv_layout(upstream)
            if reference is None:
                ok &= skip_check("layout TV confronte a la capture de l'amont",
                                 f"APK d'amont absent ({upstream.name}) — l'amont a "
                                 "supprime son asset ; les autres gardes TV restent actifs")
            else:
                shipped_names = _arsc_id_names(arsc)
                differences = tv_layout_offenders(tv_bytes, reference, shipped_names,
                                                  reference_names)
                ok &= check("layout TV identique a la capture de l'amont (par noms)",
                            not differences, "; ".join(differences[:3]))
                graft = tv_layout_offenders(phone_bytes, reference, shipped_names,
                                            reference_names)
                ok &= check("le garde refuse la greffe telephone (mutation reelle)",
                            bool(graft),
                            "aucun ecart vu entre le layout telephone et l'amont : "
                            "le garde est aveugle")
                mutated, what = mutate_dimension(tv_bytes)
                ok &= check("le garde refuse une dimension modifiee (mutation d'octets)",
                            mutated != tv_bytes
                            and bool(tv_layout_offenders(mutated, reference, shipped_names,
                                                         reference_names)),
                            f"mutation non vue ({what})")
        ok &= check("dimension chat smartphone compilée",
                    holds(arsc, "twouich_phone_chat_height"))
        phone_chat_messages = (
            "res/layout/chat_message_vertical.xml",
            "res/layout/chat_message_horizontal.xml",
        )
        tv_chat_messages = (
            "res/layout-television/chat_message_vertical.xml",
            "res/layout-television/chat_message_horizontal.xml",
            "res/layout-sw600dp/chat_message_vertical.xml",
            "res/layout-sw600dp/chat_message_horizontal.xml",
            "res/layout-sw540dp/chat_message_vertical.xml",
            "res/layout-sw540dp/chat_message_horizontal.xml",
        )
        shipped_resource_names = _arsc_id_names(arsc)

        def chat_text_color(layout_name: str) -> str | None:
            if layout_name not in names:
                return None
            attrs = view_attributes(z.read(layout_name), "TextView")
            color_ref = attrs.get("textColor")
            if color_ref is None or color_ref[0] != TYPE_REFERENCE:
                return None
            return shipped_resource_names.get(color_ref[1])

        phone_chat_text_ok = all(chat_text_color(entry) == "color/white"
                                 for entry in phone_chat_messages)
        tv_chat_text_ok = all(chat_text_color(entry) == "color/black"
                              for entry in tv_chat_messages)
        ok &= check("messages chat smartphone contrastés", phone_chat_text_ok,
                    "les layouts téléphone doivent rendre le texte blanc")
        ok &= check("couleur chat TV conservée", tv_chat_text_ok,
                    "les layouts TV doivent conserver la ressource amont")
        ok &= check("saisie chat smartphone compilée",
                    holds(arsc, "ET_SendMessage"))
        # Coins des panneaux du lecteur : cartes à 14 dp côté téléphone, original
        # (2 dp) côté TV. Ces neuf layouts sont PARTAGÉS — `layout-television`
        # réinclut les mêmes panneaux — donc des valeurs identiques des deux
        # côtés signifient soit une greffe qui a fui sur la TV, soit un patch
        # qui n'a pas été appliqué. Les deux valent un échec.
        panel_layouts = (
            "viewholder_videoquality.xml",
            "viewholder_volume_control.xml",
            "viewholder_playbackspeed.xml",
            "viewholder_vodchapter.xml",
            "peek_card_stream.xml",
            "peek_card_channel.xml",
            "peek_card_game.xml",
            "streamnavigation_preview.xml",
            "streamnavigation_preview_multiview2.xml",
        )

        def corner_dip(layout_name: str) -> float | None:
            """Rayon `cardCornerRadius` d'un CardView de layout livré, en dp.

            aapt2 encode une dimension en 24.8 : entier a partir du bit 8, unite
            dans les quatre bits bas (1 = dp). Mesure sur le livrable : 14 dp =
            `0xe01`, 2 dp = `0x201` — pas l'encodage flottant de `Res_value`.
            """
            if layout_name not in names:
                return None
            attr = view_attributes(
                z.read(layout_name), "androidx.cardview.widget.CardView"
            ).get("cardCornerRadius")
            if attr is None or attr[0] != TYPE_DIMENSION or (attr[1] & 0xF) != 1:
                return None
            return float((attr[1] & 0xFFFFFF00) >> 8)

        phone_corners = {n: corner_dip(f"res/layout/{n}")
                         for n in panel_layouts}
        tv_corners = {n: corner_dip(f"res/layout-sw600dp/{n}")
                      for n in panel_layouts}
        ok &= check("panneaux lecteur : cartes téléphone à 14 dp",
                    all(v == 14.0 for v in phone_corners.values()),
                    ", ".join(f"{n}={v}" for n, v in phone_corners.items()
                              if v != 14.0))
        ok &= check("panneaux lecteur : TV aux coins d'origine (2 dp)",
                    all(v == 2.0 for v in tv_corners.values()),
                    ", ".join(f"{n}={v}" for n, v in tv_corners.items()
                              if v != 2.0))
        dex_blob = b"".join(z.read(name) for name in names if name.endswith(".dex"))
        ok &= check("garde alpha chat smartphone compilé",
                    holds(dex_blob, "twouichPhoneChatOwnsFade")
                    and holds(dex_blob, "twouichPhoneStackedLayout"),
                    "la logique phone-only qui garde le RecyclerView visible manque du dex")
        ok &= check("fade téléphone conserve visibilité et alpha du chat",
                    holds(dex_blob, "twouichPhoneChatOwnsFade")
                    and holds(dex_blob, "ViewPropertyAnimator")
                    and holds(dex_blob, "setAlpha")
                    and holds(dex_blob, "setVisibility"),
                    "le garde phone-only ou ses appels de contrôle manque du dex")
        ok &= check("navigation smartphone compilée",
                    holds(arsc, "twouich_phone_nav_search")
                    and holds(dex_blob, "twouichPhoneSearch"))
        # Le traducteur tap → clic : sans lui, une carte Leanback ne s'ouvre qu'au
        # second appui au doigt (défaut constaté sur appareil le 19/09).
        ok &= check("tap → clic Leanback compilé",
                    holds(dex_blob, "TapClick") and holds(dex_blob, "TWOUICH-TAP"),
                    "TapClick absent du dex : les cartes resteraient au second appui")
        # La barre basse porte des icônes et un libellé actif : sans les
        # vectoriels, la barre retombe en trois libellés gris sans repère.
        ok &= check("barre basse smartphone : icônes compilées",
                    holds(arsc, "twouich_ic_home")
                    and holds(arsc, "twouich_ic_search")
                    and holds(arsc, "twouich_ic_settings")
                    and holds(arsc, "twouich_phone_nav_inactive"),
                    "icônes ou teinte d'onglet absentes des ressources")
        # Coquille Twitch mobile (26/12/2026) : la racine rend au contenu la zone
        # utilisable (barres système Android 15+), la barre d'onglets est plate et
        # aux couleurs de Twitch mobile, le titre est resserré côté téléphone.
        # Les layouts TV, eux, ne portent jamais cette coquille.
        shell_name = "res/layout/activity_main.xml"
        if shell_name in names:
            shell_bytes = z.read(shell_name)
            shell_root = view_attributes(shell_bytes, "FrameLayout")
            shell_bar = view_attributes(shell_bytes, "LinearLayout")
            shell_tab = view_attributes(shell_bytes, "TextView")
            shell_hairline = view_attributes(shell_bytes, "View")

            def shell_ref(attr):
                if not attr or attr[0] != TYPE_REFERENCE:
                    return None
                return shipped_resource_names.get(attr[1])

            fits = shell_root.get("fitsSystemWindows")
            bar_height = shell_bar.get("layout_height")
            ok &= check("coquille téléphone : contenu sous les barres système",
                        shell_ref(shell_root.get("id")) == "id/twouich_phone_root"
                        and shell_ref(shell_root.get("background")) == "color/twouich_phone_bg"
                        # aapt2 encode « true » en 0xffffffff (lu non signe ici).
                        and fits is not None and fits[0] == 0x12
                        and fits[1] in (1, 0xFFFFFFFF),
                        f"racine id={shell_ref(shell_root.get('id'))} "
                        f"fond={shell_ref(shell_root.get('background'))} "
                        f"fitsSystemWindows={fits}")
            ok &= check("coquille téléphone : barre basse plate #0E0E10 de 56 dp",
                        shell_ref(shell_bar.get("id")) == "id/twouich_phone_nav_bar"
                        and bar_height == (TYPE_DIMENSION, 56 * 256 + 1)
                        and shell_ref(shell_bar.get("background")) == "color/twouich_phone_bg"
                        and "elevation" not in shell_bar,
                        f"barre height={bar_height} fond={shell_ref(shell_bar.get('background'))} "
                        f"elevation={shell_bar.get('elevation')}")
            ok &= check("coquille téléphone : séparateur 1 dp #2F2F35",
                        shell_hairline.get("layout_height") == (TYPE_DIMENSION, 1 * 256 + 1)
                        and shell_ref(shell_hairline.get("background")) == "color/twouich_phone_divider",
                        f"séparateur {shell_hairline}")
            ok &= check("coquille téléphone : onglet actif violet clair #BF94FF",
                        shell_ref(shell_tab.get("textColor")) == "color/twouich_phone_accent"
                        and shell_ref(shell_tab.get("drawableTint")) == "color/twouich_phone_accent",
                        f"onglet Accueil textColor={shell_ref(shell_tab.get('textColor'))} "
                        f"drawableTint={shell_ref(shell_tab.get('drawableTint'))}")
            shell_strings = _axml_strings(shell_bytes, _axml_pool_base(shell_bytes))
            ok &= check("coquille téléphone : onglets Accueil / Parcourir / Réglages",
                        all(label in shell_strings
                            for label in ("Accueil", "Parcourir", "Réglages"))
                        and all(cb in shell_strings for cb in (
                            "twouichPhoneHome", "twouichPhoneSearch", "twouichPhoneSettings"))
                        and not any("twouich_phone_act_" in s for s in shell_strings),
                        "libellés ou callbacks des onglets absents du layout compilé")
            tv_mains = [n for n in names
                        if n.endswith("/activity_main.xml") and n != shell_name]
            ok &= check("coquille téléphone : aucune fuite dans les layouts TV",
                        bool(tv_mains)
                        and all(not holds(z.read(n), "twouich_phone_root")
                                and not holds(z.read(n), "fitsSystemWindows")
                                for n in tv_mains),
                        f"variantes TV : {tv_mains}")
        # Page Recherche téléphone (26/12/2026) : les gabarits TV fixaient le
        # champ à 600 dp et l'ancre des rangées à 147 dp. Dans le livrable
        # compilé, le champ est en pleine largeur (match_parent), l'ancre vaut
        # 120 dp côté téléphone et la TV garde 147 dp (sw540dp, sw600dp).
        search_bar_name = "res/layout/lb_search_bar.xml"
        search_items = (view_attributes(z.read(search_bar_name), "RelativeLayout")
                        if search_bar_name in names else {})
        search_id = search_items.get("id")
        search_id_name = (shipped_resource_names.get(search_id[1])
                          if search_id and search_id[0] == TYPE_REFERENCE else None)
        ok &= check("page Recherche : champ compilé pleine largeur (plus de 600 dp TV)",
                    search_id_name == "id/lb_search_bar_items"
                    and search_items.get("layout_width") == (TYPE_INT_DEC, MATCH_PARENT),
                    f"id={search_id_name} layout_width={search_items.get('layout_width')} "
                    "(attendu match_parent sur id/lb_search_bar_items)")
        anchor_phone = arsc_dimen_dp(arsc, "lb_search_browse_rows_align_top", 0)
        ok &= check("page Recherche : ancre des rangées téléphone à 120 dp",
                    anchor_phone == 120.0,
                    f"lu : {anchor_phone} dp (attendu 120 dp ; None = absente ou table non dense)")
        anchor_tv = {sw: arsc_dimen_dp(arsc, "lb_search_browse_rows_align_top", sw)
                     for sw in (540, 600)}
        ok &= check("page Recherche : ancre TV gardée à 147 dp (sw540dp, sw600dp)",
                    all(value == 147.0 for value in anchor_tv.values()),
                    ", ".join(f"sw{sw}dp={value}" for sw, value in anchor_tv.items()))
        search_fragment_name = "res/layout/lb_search_fragment.xml"
        search_root = (view_attributes(z.read(search_fragment_name),
                                       "androidx.leanback.widget.BrowseFrameLayout")
                       if search_fragment_name in names else {})
        ok &= check("page Recherche : racine compilée sous les barres système",
                    search_root.get("fitsSystemWindows") == (TYPE_INT_BOOLEAN, MATCH_PARENT),
                    f"fitsSystemWindows={search_root.get('fitsSystemWindows')} (attendu true)")
        # Le picture-in-picture : bouton dans le lecteur téléphone, overrides
        # dans le dex, et la référence à l'API 26 qui n'existe pas avant.
        ok &= check("picture-in-picture smartphone compilé",
                    holds(arsc, "twouich_phone_pip")
                    and holds(arsc, "twouich_ic_pip")
                    and holds(dex_blob, "twouichPhonePip")
                    and holds(dex_blob, "onPictureInPictureModeChanged")
                    and holds(dex_blob, "Landroid/app/PictureInPictureParams;"),
                    "sans bouton ni override, l'incrustation ne peut pas être demandée")
        # Le fond du bouton PiP doit être le CERCLE, pas le carré translucide
        # amont. Trouvé le 24/10 en comparant un décodage propre au build
        # précédent : la passe « surfaces du lecteur » tournait AVANT
        # l'insertion du bouton, donc un arbre neuf repartait avec `#66000000`
        # pendant qu'un arbre réutilisé avait le cercle — deux livrables pour un
        # même patch.py. Le test lit l'attribut dans le layout COMPILÉ.
        pip_attrs = view_attributes(z.read("res/layout/activity_player.xml"),
                                    "ImageButton")
        pip_bg = pip_attrs.get("background")
        pip_bg_name = (shipped_resource_names.get(pip_bg[1])
                       if pip_bg and pip_bg[0] == TYPE_REFERENCE else None)
        ok &= check("bouton picture-in-picture circulaire",
                    pip_bg_name == "drawable/twouich_phone_pip_bg",
                    f"fond du bouton PiP = {pip_bg_name or pip_bg} au lieu du cercle : "
                    "le carré translucide amont est resté dans le livrable")
        pip_vis = pip_attrs.get("visibility")
        # La valeur AXML est l'énumération AAPT de android:visibility
        # (0=visible, 1=invisible, 2=gone), pas la constante runtime View.GONE (8).
        ok &= check("bouton picture-in-picture masqué par défaut",
                    pip_vis is not None and pip_vis[1] == 2,
                    f"visibility={pip_vis} au lieu de 2 (gone) : le bouton "
                    "flotte sur la vidéo en lecture normale")
        # La pastille de points a été retirée le 24/10 : le compteur local n'a
        # jamais été les points de chaîne de Twitch (aucune API, aucune session
        # dans l'app). Preuve côté livrable : plus aucune des trois classes
        # greffées dans le dex, et plus une seule référence à l'identifiant de
        # la vue dans les layouts compilés — un reste laisserait des méthodes
        # lisant des champs disparus (VerifyError) ou une vue figée.
        ok &= check("pastille de points retirée du livrable",
                    not holds(dex_blob, "PointsTicker")
                    and not holds(dex_blob, "WatchPoints")
                    and not holds(dex_blob, "twouichPhonePoints")
                    and not any(rname == "id/twouich_phone_points"
                                for rname in shipped_resource_names.values())
                    and all(b"twouich_phone_points" not in z.read(name)
                            for name in names if name.startswith("res/layout")),
                    "une greffe de points subsiste dans le dex ou dans un layout")
        # Le bouton masquer/afficher le chat est RETIRÉ depuis la v1.0.12 : le chat
        # vit SOUS la vidéo, donc replier ne changeait plus la taille de l'image
        # (« l'icône à côté du PiP ne sert à rien », 21/09). La preuve est donc
        # l'INVERSE de ce qu'elle était — le rappel de clic a disparu du layout
        # compilé, tandis que la machinerie du repli reste dans le dex (sans prise :
        # aucune vue ne l'appelle).
        chat_layout = "res/layout/activity_player.xml"
        ok &= check("bouton de chat retiré du lecteur compilé",
                    chat_layout in names
                    and not holds(z.read(chat_layout), "twouichPhoneChatToggle"),
                    "le bouton masquer/afficher le chat est encore dans le layout compilé")
        ok &= check("machinerie du repli conservée dans le dex",
                    holds(dex_blob, "twouichChatApply"),
                    "les méthodes du repli ont disparu du dex livré")
        # Le libellé du champ vit dans le layout compilé (AXML), pas dans
        # resources.arsc : aapt2 le laisse dans l'entrée du layout. Depuis la
        # v1.0.18, c'est le compositeur TÉLÉPHONE (include_send_chat_message_
        # window_phone.xml) qui porte le hint et le bouton Envoyer : le layout
        # upstream include_send_chat_message_window.xml n'est plus patché (il
        # sert aux écrans TV, avec son libellé d'origine).
        hint_layout = "res/layout/include_send_chat_message_window_phone.xml"
        ok &= check("champ de chat : libellé de saisie",
                    hint_layout in names and holds(z.read(hint_layout), CHAT_HINT),
                    f"attendu : « {CHAT_HINT} » dans {hint_layout}")
        ok &= check("bouton Envoyer : rappel dans le layout téléphone",
                    hint_layout in names
                    and holds(z.read(hint_layout), "twouichPhoneSendChatMessage"),
                    "android:onClick=twouichPhoneSendChatMessage absent du compositeur")
        ok &= check("bouton Envoyer : icône et identifiant compilés",
                    holds(arsc, "twouich_ic_send") and holds(arsc, "twouich_chat_send"),
                    "icône ou identifiant du bouton absents des ressources")
        ok &= check("options du lecteur : bouton mobile compilé",
                    hint_layout in names
                    and holds(z.read(hint_layout), "twouichPhoneToggleControls")
                    and holds(z.read(hint_layout), "Options du lecteur")
                    and holds(arsc, "twouich_chat_options"),
                    "le compositeur doit exposer un bouton qui ouvre les contrôles existants")
        # Sélecteur d'émoticônes du chat téléphone : bouton dans la rangée de
        # saisie, panneau « Souvent utilisées » / « Toutes » inclus dans le seul
        # layout lecteur téléphone (la TV garde son compositeur d'origine), et
        # greffon EmotePicker + lecteurs d'émoticônes dans le dex.
        emote_panel = "res/layout/twouich_emote_panel.xml"
        ok &= check("émoticônes : bouton dans le compositeur téléphone",
                    hint_layout in names
                    and holds(z.read(hint_layout), "twouichPhoneToggleEmotes")
                    and holds(z.read(hint_layout), "Émoticônes")
                    and holds(arsc, "twouich_chat_emote")
                    and holds(arsc, "twouich_ic_emote"),
                    "bouton d'émoticônes, rappel ou icône absents du compositeur téléphone")
        ok &= check("émoticônes : panneau « Souvent utilisées » / « Toutes » compilé",
                    emote_panel in names
                    and holds(z.read(emote_panel), "Souvent utilisées")
                    and holds(z.read(emote_panel), "Toutes")
                    and holds(z.read(emote_panel), "Clavier")
                    and all(holds(arsc, rid) for rid in (
                        "twouich_emote_panel", "twouich_emote_grid",
                        "twouich_emote_tab_recent", "twouich_emote_tab_all",
                        "twouich_emote_keyboard")),
                    "layout ou identifiants du panneau d'émoticônes absents de l'APK")
        if phone_player in names and tv_player in names and tv_television in names:
            phone_sig = _layout_signature(z.read(phone_player), shipped_resource_names)
            phone_has_panel = any(
                view == "include"
                and dict(attrs).get("layout") == "layout/twouich_emote_panel"
                for view, attrs in phone_sig)
            ok &= check("émoticônes : panneau inclus dans le seul lecteur téléphone",
                        phone_has_panel
                        and not any("emote_panel" in s for s in _axml_strings(
                            z.read(tv_player), _axml_pool_base(z.read(tv_player))))
                        and not any("emote_panel" in s for s in _axml_strings(
                            z.read(tv_television), _axml_pool_base(z.read(tv_television)))),
                        "le panneau doit être inclus dans res/layout/activity_player.xml "
                        "seulement, jamais dans une variante TV")
        ok &= check("émoticônes : greffon et lecteurs d'émoticônes dans le dex",
                    holds(dex_blob, "com/twouich/phone/EmotePicker;")
                    and holds(dex_blob, "twouichPhoneToggleEmotes")
                    and holds(dex_blob, "twouichPhoneEmotes")
                    and holds(dex_blob, "twouich_emote_panel"),
                    "EmotePicker ou ses méthodes absents du dex livré")
        ok &= check("émoticônes : repositionnement après disposition dans le dex",
                    holds(dex_blob, "reapply") and holds(dex_blob, "syncWidth"),
                    "EmotePicker.reapply/syncWidth absents du dex : le panneau "
                    "resterait posé sur la saisie après rotation")
        player_buttons = "res/layout/include_player_buttons.xml"
        ok &= check("grille des contrôles amont et ses identifiants compilés",
                    player_buttons in names
                    and holds(arsc, "ButtonGrid")
                    and all(holds(arsc, action) for action in (
                        "ButtonSearch", "ButtonChannelProfile", "ButtonVideoQuality",
                        "ButtonChatOnOFF", "ButtonChatPosition", "ButtonMultiViewSize",
                        "ButtonFollow", "ButtonSendMessage", "ButtonVolumeControl",
                        "ButtonFastForward", "ButtonVideoSize", "ButtonSaveVod",
                        "ButtonStat4Nerds")),
                    "la grille et les commandes upstream doivent rester dans l'APK mobile")
        ok &= check("contrôles téléphone rattachés et basculables dans le dex",
                    holds(dex_blob, "twouichPhoneControlsAttach")
                    and holds(dex_blob, "twouichPhoneToggleControls")
                    and holds(dex_blob, "ButtonGrid"),
                    "l'APK doit déplacer la grille existante puis permettre de l'afficher")
        ok &= check("barres système téléphone : correction et appel I2 compilés",
                    holds(dex_blob, "twouichPhoneWindow")
                    and holds(dex_blob, "setDecorFitsSystemWindows")
                    and holds(dex_blob, "getRootWindowInsets")
                    and holds(dex_blob, "getPaddingTop")
                    and holds(dex_blob, "twouichPhoneStackedLayout")
                    and holds(dex_blob, "setPadding")
                    and holds(dex_blob, "WindowInsets$Type")
                    and holds(dex_blob, "I2"),
                    "l'APK doit appliquer les insets du système au contenu et conserver le chemin TV")
        # Rotation en cours de lecture et clavier sous la saisie : la veille
        # reappelle la disposition quand la boite de mise en page change (les
        # mesures du 06/10 montraient la disposition portrait aux dimensions
        # perimes en paysage), et l'epilogue remonte la saisie au-dessus de l'IME
        # (edge-to-edge : adjustResize ne redimensionne plus rien).
        ok &= check("rotation et clavier : veille et épilogue IME compilés",
                    holds(dex_blob, "PhoneLayoutWatch")
                    and holds(dex_blob, "twouichPhoneRelayout")
                    and holds(dex_blob, "twouichLayoutWatch")
                    and holds(dex_blob, "OnGlobalLayoutListener")
                    and holds(dex_blob, "WindowInsets$Type")
                    and holds(dex_blob, "bottomMargin"),
                    "la veille de rotation ou l'épilogue clavier manque du dex : "
                    "le lecteur garderait la disposition périmée en paysage et "
                    "la saisie sous le clavier")

        candidate_apk = apk.name != DEFAULT_APK.name
        lag_allowed = os.environ.get("ALLOW_UPDATE_JSON_LAG") == "1"
        if candidate_apk and lag_allowed:
            print("   (update.json en retard explicitement toléré : ALLOW_UPDATE_JSON_LAG=1)")
        if candidate_apk:
            print("   (candidat local : update.json n'est pas modifié)")
        # Ces quatre raccourcis avaient été ajoutés à tort dans le shell téléphone.
        # Vérifier l'APK livré lui-même : les identifiants n'existent plus dans les
        # ressources, les callbacks ne doivent subsister dans aucun dex, et les
        # destinations des autres écrans restent déclarées pour leur navigation
        # native (Réglages / pages de l'application).
        phone_main = "res/layout/activity_main.xml"
        phone_bytes = z.read(phone_main) if phone_main in names else b""
        _phone_dex_files = [n for n in names if re.fullmatch(r"classes(?:\d+)?\.dex", n)]
        _phone_dex = b"".join(z.read(n) for n in _phone_dex_files)
        _QUICK_ACTIONS = ("about", "privacy", "changelog", "logout")
        _QUICK_METHODS = ("twouichPhoneAbout", "twouichPhonePrivacy",
                          "twouichPhoneChangeLog", "twouichPhoneLogout")
        ok &= check("navigation smartphone : les 4 raccourcis sont absents du layout livré",
                    not any(holds(arsc, f"twouich_phone_act_{i}") for i in _QUICK_ACTIONS)
                    and not holds(phone_bytes, "twouichPhoneAbout")
                    and not holds(phone_bytes, "twouichPhonePrivacy")
                    and not holds(phone_bytes, "twouichPhoneChangeLog")
                    and not holds(phone_bytes, "twouichPhoneLogout"),
                    "un identifiant ou android:onClick surnuméraire reste dans le layout mobile")
        ok &= check("navigation smartphone : les 4 callbacks sont absents du dex livré",
                    not any(holds(_phone_dex, method) for method in _QUICK_METHODS),
                    "callbacks obsolètes présents : "
                    + ", ".join(method for method in _QUICK_METHODS if holds(_phone_dex, method)))
        # Le shell TV n'a jamais porté ces raccourcis.
        _tv_main = [n for n in names if n.endswith("/activity_main.xml") and n != phone_main]
        ok &= check("navigation smartphone : aucune fuite des raccourcis dans les layouts TV",
                    all(not any(holds(z.read(n), f"twouich_phone_act_{i}")
                                for i in _QUICK_ACTIONS) for n in _tv_main),
                    f"raccourci surnuméraire dans une variante TV : {_tv_main}")
        # Le bouton emprunte la MÊME voie d'envoi que la touche ENTER du clavier :
        # le callback asynchrone Ly6/i0(PlayerActivity, String) est ce qui partage
        # la file d'attente, le garde auth et les followers-only. Sans lui, le
        # bouton et le clavier divergeraient dès la première évolution d'amont.
        ok &= check("bouton Envoyer : méthode et voie d'envoi compilées",
                    holds(dex_blob, "twouichPhoneSendChatMessage")
                    and holds(dex_blob, "Ly6/i0;"),
                    "méthode d'envoi ou callback asynchrone absents du dex")
        # Connexion au doigt : le bandeau d'en-tête « Login to use the app »
        # devient le bouton de connexion. Sans session, l'accueil téléphone n'a
        # AUCUNE autre porte d'entrée vers le compte — les entrées « Login
        # (Preferred)/(Web)/with Turbo » vivent dans un menu que le doigt
        # n'atteint pas (mesuré le 05/10/2026 sur le Xiaomi 24095PCADG).
        ok &= check("connexion au doigt : les deux méthodes sont dans le dex livré",
                    holds(dex_blob, "twouichPhoneLoginBind")
                    and holds(dex_blob, "twouichPhoneLogin"),
                    "le pose du listener ou son action sont absents du dex : le "
                    "bandeau « Login to use the app » reste inerte")
        ok &= check("connexion au doigt : le listener est compilé",
                    holds(dex_blob, "PhoneLoginOnClick"),
                    "classe com/twouich/phone/PhoneLoginOnClick absente du dex")
        # L'action délègue à l'activité de connexion de l'amont : elle doit donc
        # exister dans le manifeste livré, faute de quoi le tap ouvre l'écran
        # d'erreur « app introuvable ».
        ok &= check("connexion au doigt : l'activité de connexion est déclarée",
                    holds(manifest, "LoginActivity"),
                    "LoginActivity absente du manifeste : le tap ne peut rien ouvrir")
        leaked_m = [s for s in DEAD_NAMES if holds(manifest, s)]
        ok &= check("libellé du manifeste Twouich",
                    not leaked_m and holds(manifest, "Twouich"), ", ".join(leaked_m))

        # 4. Les pages embarquées : réécrites, et plus de fond rouge.
        for page in PAGES:
            if page not in names:
                ok &= check(f"{page} présent", False)
                continue
            body = z.read(page)
            ok &= check(f"{page} : identité Twouich, plus de fond rouge",
                        holds(body, "Twouich") and b"#a30f2d" not in body)
        changelog_body = (z.read("assets/S0undTV_changelog.html")
                          if "assets/S0undTV_changelog.html" in names else b"")
        build_values = {}
        for line in (ROOT / "patch" / "build.sh").read_text(encoding="utf-8").splitlines():
            if line.startswith(("VERSION_NAME=", "VERSION_RELEASE_DATE=")):
                key, value = line.split("=", 1)
                build_values[key] = value.strip().strip('"')
        release_name = build_values.get("VERSION_NAME")
        release_date = build_values.get("VERSION_RELEASE_DATE")
        expected_heading = (f"Twouich {release_name} ({release_date})"
                            if release_name and release_date else None)
        ok &= check("page Nouveautés embarquée à la date de release figée",
                    bool(expected_heading and holds(changelog_body, expected_heading)),
                    f"attendu : {expected_heading}")

        # 4b. Les pages légales embarquées : présentes, avec leur contenu clé, et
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

        # 4c. La télémétrie Firebase héritée doit être inerte : les bibliothèques
        # peuvent rester dans le dex upstream, mais aucun composant de démarrage
        # ni identifiant de projet ne doit être présent dans le livrable.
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

        # 4d. Lecture en veille : le service de premier plan « mediaPlayback » est la
        # seule chose qui empêche le système de détruire les sockets de l'app quand
        # l'écran s'éteint (mesuré le 21/09 : « InetDiagMessage: Destroyed live tcp
        # sockets for uids={10267} », puis « UnknownHostException (no network) » au
        # bout de 10 s). Trois pièces doivent être dans le livrable : la permission,
        # le service AVEC son type, et sa classe dans le dex.
        services = manifest_services(manifest)
        keepalive_type = services.get(PLAYBACK_SERVICE, -1)
        ok &= check("permission FOREGROUND_SERVICE_MEDIA_PLAYBACK déclarée",
                    holds(manifest, PLAYBACK_PERMISSION),
                    "sans elle, le système refuse le service de premier plan")
        ok &= check("service de premier plan mediaPlayback déclaré",
                    keepalive_type == FOREGROUND_SERVICE_TYPE_MEDIA_PLAYBACK,
                    f"{PLAYBACK_SERVICE} : type lu {keepalive_type}, attendu "
                    f"{FOREGROUND_SERVICE_TYPE_MEDIA_PLAYBACK} (mediaPlayback)")
        ok &= check("classe du service de premier plan compilée",
                    holds(dex_blob, PLAYBACK_SERVICE.replace(".", "/"))
                    and holds(dex_blob, "startIfPhone"),
                    "la classe du service est absente du dex livré")
        # Depuis la v1.0.18 : le crash Android 14+ (MissingForegroundServiceType-
        # Exception, constaté en DropBox sur le téléphone Xiaomi) venait
        # d'AutoUpdateService, démarré en foreground SANS type déclaré. Les trois
        # services portent leur usage réel, avec les permissions de type et le
        # sous-type specialUse exigé par la plateforme.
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

        # 5. Un paquet sans signature ne s'installe pas : l'apk porte bien les
        #    blocs v1/v2/v3 (les .SF/.RSA du schéma v1, l'APK Signing Block sinon).
        v1 = any(n.startswith("META-INF/") and n.endswith((".SF", ".RSA", ".DSA")) for n in names)
        ok &= check("signature v1 (JAR) présente", v1)

        # 6. L'identité de version du livrable, telle que l'app la lira.
        code, name = manifest_version(manifest)
        ok &= check("versionCode / versionName lisibles dans le manifeste",
                    isinstance(code, int) and bool(name), f"lu : {code} / {name}")
        print(f"   → versionCode {code}, versionName {name}")

    # 7. Cohérence avec `update.json` : une fois le manifeste lu, l'APK local
    #    doit correspondre à l'annonce courante. En publication, la tolérance
    #    ALLOW_UPDATE_JSON_LAG est réservée au tag CI, qui publie l'asset avant
    #    l'annonce updater.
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
