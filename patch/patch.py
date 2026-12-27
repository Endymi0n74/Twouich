#!/usr/bin/env python3
"""
patch.py — applique les modifications Twouich sur l'arbre apktool de S0undTV.

Source de vérité : ce script + patch/smali/. Le détail des étapes vit dans
patch/patchlib/ (greffon, identité, téléphone, contrôles). Il est idempotent (relancer ne
casse rien) et *échoue bruyamment* si un motif attendu a disparu, pour qu'un
changement en amont (nouvelle beta) ne passe jamais inaperçu.

Usage : build.sh est l'appelant normal, et il passe les valeurs du livrable.
Sans --version-code/--version-name/--apk-name, on reprend celles de l'arbre
(appel d'un contrôle d'idempotence, pas d'un livrable).
    python patch.py --decoded <arbre> --release-date <AAA.MM.JJ> [valeurs du livrable]
"""


import argparse
import pathlib
import re
import sys

# Console Windows (cp1252) : sans cela, les flèches/accents cassent le script.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from patchlib import controles
from patchlib.common import fail
from patchlib.greffon import *
from patchlib.identite import *
from patchlib.telephone import *
from patchlib.mobile_ui import *
from patchlib.telephone import _normalize_phone_on_resume


def main() -> int:
    here = pathlib.Path(__file__).resolve().parent
    parser = argparse.ArgumentParser()
    parser.add_argument("--decoded", required=True, type=pathlib.Path)
    # Les valeurs du livrable viennent de build.sh, jamais d'un défaut recopié
    # ici (un défaut en retard donnerait un APK dont l'updater vise un asset
    # absent). Absentes, on les lit dans l'arbre : c'est le cas de la reprise
    # sur une copie déjà patchée (contrôle d'idempotence, DEVICE-JOURNAL.md §8.17).
    parser.add_argument("--version-code", type=int)
    parser.add_argument("--version-name")
    parser.add_argument("--apk-name")
    # Aucun défaut non plus, et surtout pas today() : la date change alors les
    # octets du livrable à chaque build. build.sh passe VERSION_RELEASE_DATE.
    parser.add_argument("--release-date",
                        help="date affichée dans la page Nouveautés (AAA.MM.JJ) — "
                             "obligatoire pour produire un livrable")
    args = parser.parse_args()

    decoded: pathlib.Path = args.decoded.resolve()
    if not (decoded / "apktool.yml").is_file():
        fail(f"arbre apktool invalide : {decoded}")

    if None in (args.version_code, args.version_name):
        yml = (decoded / "apktool.yml").read_text(encoding="utf-8")
        for attr, pattern, cast in (
            ("version_name", r"(?m)^\s*versionName:\s*(\"?)([^\s\"]+)\1\s*$", str),
            ("version_code", r"(?m)^\s*versionCode:\s*(\"?)(\d+)\1\s*$", int),
        ):
            if getattr(args, attr) is None:
                found = re.search(pattern, yml)
                if not found:
                    fail(f"{attr} absent de apktool.yml — passer l'option à la main")
                setattr(args, attr, cast(found.group(2)))
    if args.apk_name is None:
        # Même convention que build.sh : c'est le nom d'asset de la release.
        args.apk_name = f"Twouich_{args.version_name}.apk"

    if not args.release_date:
        fail("--release-date manquant : build.sh doit passer VERSION_RELEASE_DATE "
             "(constante figée par version — un livrable ne doit pas dépendre "
             "du jour où on le compile)")

    install_graft(decoded, here)
    brand = install_branding(decoded, here, args.version_name, args.release_date)
    neutralize_firebase(decoded)
    disable_remote_config_calls(decoded)
    disable_crashlytics_facade(decoded)
    patch_smartphone_features(decoded)
    install_foreground_services(decoded)
    verify_foreground_service_inventory(decoded)
    install_phone_assets(decoded, here)
    patch_smartphone_ux(decoded, here)
    patch_smartphone_headers(decoded)
    patch_phone_login(decoded, here)
    patch_smartphone_tap(decoded)
    patch_phone_shell(decoded, here)
    patch_phone_search(decoded, here)
    patch_smartphone_navigation(decoded)
    patch_phone_cards(decoded, here)
    patch_phone_channel(decoded, here)
    # Le PiP AVANT les surfaces : sa vue doit exister pour recevoir le fond
    # circulaire (l'ordre inverse laissait un carré sur un arbre neuf).
    patch_smartphone_pip(decoded)
    patch_phone_surfaces(decoded)
    # Après le PiP : la pastille s'ancre sur son bouton dans le layout.
    remove_phone_points(decoded)
    patch_phone_round_player_cards(decoded, here)
    patch_smartphone_chat_toggle(decoded)
    install_selftest(decoded)
    repoint_updater(decoded, args.apk_name)
    # Identité de l'arbre AVANT le bump : un arbre reparti d'une release
    # publiée la porte encore, et c'est elle qui permet de reconnaître les
    # littéraux déjà greffés (voir patch_app_info).
    yml_text = (decoded / "apktool.yml").read_text(encoding="utf-8")
    previous_name = ""
    previous_code = 0
    m = re.search(r"(?m)^\s*versionName:\s*\S+", yml_text)
    if m:
        previous_name = m.group(0).split(":", 1)[1].strip()
    m = re.search(r"(?m)^\s*versionCode:\s*(\d+)", yml_text)
    if m:
        previous_code = int(m.group(1))
    bump_version(decoded, args.version_code, args.version_name)
    patch_app_info(decoded, args.version_code, args.version_name, args.release_date,
                   (previous_name, previous_code))

    checks = controles.verify(decoded, here, brand, args)
    print("\n✅ patch.py terminé")
    return 0


if __name__ == "__main__":
    sys.exit(main())
