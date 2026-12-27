"""Coquille téléphone (Twitch mobile) : layout, palette, marges et garde TV.

Teste `patchlib/mobile_ui.py` sans apktool ni APK signé :
  - `PHONE_SHELL_LAYOUT` : XML valide, racine sous les barres système, barre
    basse plate à trois onglets, palette de Twitch mobile ;
  - `patch_phone_shell` sur un arbre factice : layout téléphone posé, layouts
    TV restaurés depuis `patch/res-tv/`, dimens téléphone dans `values/` et
    valeurs d'amont dans `values-sw600dp` et `values-sw540dp`, idempotence,
    réparation d'une surcouche TV erronée ;
  - `install_phone_assets` : palette ajoutée, ancienne teinte #ffd9d9d9
    remplacée sans doublon ;
  - `patch_phone_search` : page Recherche en portrait (racine
    `fitsSystemWindows`, orbe 16 dp, champ pleine largeur, ancre des
    rangées à 120 dp),
    gabarits TV restaurés, dimen TV à 147 dp, idempotence, réparation ;
  - `patch_smartphone_navigation` : trois callbacks, aucun raccourci, idempotent.
"""
from __future__ import annotations

import pathlib
import sys
import tempfile
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parents[2]
PATCH = ROOT / "patch"
sys.path.insert(0, str(PATCH))

from patchlib import mobile_ui  # noqa: E402

ANDROID = "{http://schemas.android.com/apk/res/android}"

problems: list[str] = []


def expect(condition: bool, message: str) -> None:
    print(f"{'OK  ' if condition else 'KO  '} {message}")
    if not condition:
        problems.append(message)


def attrs(node: ET.Element) -> dict[str, str]:
    return {key[len(ANDROID):]: value for key, value in node.attrib.items()
            if key.startswith(ANDROID)}


# ── 1. Constantes : palette Twitch mobile et marges ─────────────────────────
expect(mobile_ui.PHONE_COLORS == {
    "twouich_phone_bg": "#ff0e0e10",
    "twouich_phone_accent": "#ffbf94ff",
    "twouich_phone_nav_inactive": "#ffadadb8",
    "twouich_phone_divider": "#ff2f2f35",
}, "palette Twitch mobile : fond #0E0E10, accent #BF94FF, gris #ADADB8, séparateur #2F2F35")

expect(mobile_ui.PHONE_SHELL_DIMENS == {
    "lb_browse_padding_top": ("27.0dp", "8.0dp"),
    "lb_browse_padding_bottom": ("48.0dp", "12.0dp"),
    "lb_browse_padding_start": ("35.0dp", "16.0dp"),
    "lb_browse_padding_end": ("56.0dp", "16.0dp"),
    "lb_browse_title_text_size": ("30.0sp", "20.0sp"),
}, "marges du titre : 8/12/16/16 dp et texte 20 sp côté téléphone, amont 27/48/35/56 et 30 sp")

# ── 2. Layout de la coquille ────────────────────────────────────────────────
root = ET.fromstring(mobile_ui.PHONE_SHELL_LAYOUT)
expect(root.tag == "FrameLayout", "la coquille est une FrameLayout racine")
root_attrs = attrs(root)
expect(root_attrs.get("id") == "@+id/twouich_phone_root", "racine identifiée twouich_phone_root")
expect(root_attrs.get("background") == "@color/twouich_phone_bg", "fond opaque de la racine : #0E0E10")
expect(root_attrs.get("fitsSystemWindows") == "true",
       "racine fitsSystemWindows : le contenu démarre sous la barre d'état et au-dessus des gestes")

by_id = {attrs(node).get("id"): node for node in root.iter() if attrs(node).get("id")}
expect("@id/main_browse_fragment" in by_id, "fragment d'accueil présent")
expect(attrs(by_id["@id/main_browse_fragment"]).get("layout_marginBottom") == "62dp",
       "marge basse de 62 dp réservée à la barre d'onglets sous le fragment")

nav = by_id.get("@+id/twouich_phone_nav_bar")
expect(nav is not None, "barre basse présente")
if nav is not None:
    nav_attrs = attrs(nav)
    expect(nav_attrs.get("layout_height") == "56dp", "barre basse de 56 dp")
    expect(nav_attrs.get("layout_gravity") == "bottom", "barre basse ancrée en bas")
    expect(nav_attrs.get("background") == "@color/twouich_phone_bg",
           "barre basse sur le fond opaque, sans drawable à coins arrondis")
    expect("elevation" not in nav_attrs, "barre basse plate : aucune élévation")
    children = list(nav)
    expect(len(children) == 2 and children[0].tag == "View"
           and attrs(children[0]).get("layout_height") == "1dp"
           and attrs(children[0]).get("background") == "@color/twouich_phone_divider",
           "hairline de 1 dp #2F2F35 en tête de barre")
    tabs = [node for node in nav.iter("TextView")]
    expect(len(tabs) == 3, "trois onglets exactement (pas de raccourci surnuméraire)")
    labels = [attrs(tab).get("text") for tab in tabs]
    expect(labels == ["Accueil", "Parcourir", "Réglages"], f"libellés des onglets : {labels}")
    clicks = [attrs(tab).get("onClick") for tab in tabs]
    expect(clicks == ["twouichPhoneHome", "twouichPhoneSearch", "twouichPhoneSettings"],
           f"callbacks des onglets : {clicks}")
    if len(tabs) == 3:
        expect(attrs(tabs[0]).get("textColor") == "@color/twouich_phone_accent"
               and attrs(tabs[0]).get("drawableTint") == "@color/twouich_phone_accent",
               "onglet actif (Accueil) en violet clair #BF94FF")
        for tab in tabs[1:]:
            expect(attrs(tab).get("textColor") == "@color/twouich_phone_nav_inactive"
                   and attrs(tab).get("drawableTint") == "@color/twouich_phone_nav_inactive",
                   f"onglet inactif {attrs(tab).get('text')} en gris #ADADB8")
        expect(all(attrs(tab).get("drawableTop") for tab in tabs),
               "chaque onglet porte son icône")
        expect(all(attrs(tab).get("textSize") == "11sp" for tab in tabs),
               "libellés d'onglets à 11 sp")

for reference in ("theme_purple_bright", "twouich_phone_nav_bg", "twouich_phone_act_"):
    expect(reference not in mobile_ui.PHONE_SHELL_LAYOUT,
           f"la coquille ne référence plus {reference}")

expect(not (PATCH / "res" / "drawable" / "twouich_phone_nav_bg.xml").exists(),
       "drawable à coins arrondis twouich_phone_nav_bg.xml retiré (plus référencé)")

# ── 3. patch_phone_shell / install_phone_assets / navigation sur arbre factice
LEGACY_MAIN = """<?xml version="1.0" encoding="utf-8"?>
<FrameLayout xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent" android:layout_height="match_parent"
    android:background="@color/black">
    <LinearLayout android:id="@+id/twouich_phone_nav_bar">
        <View android:layout_height="1dp" />
        <LinearLayout android:id="@+id/twouich_phone_act_bar">
            <TextView android:id="@+id/twouich_phone_act_about" />
            <TextView android:id="@+id/twouich_phone_act_privacy" />
            <TextView android:id="@+id/twouich_phone_act_changelog" />
            <TextView android:id="@+id/twouich_phone_act_logout" />
        </LinearLayout>
        <View android:layout_width="match_parent" android:layout_height="1dp"
            android:background="#2a2a2e" />
        <LinearLayout android:id="@+id/twouich_phone_nav_home" />
    </LinearLayout>
</FrameLayout>
"""

MAIN_SMALI = """.class public Lcom/s0und/s0undtv/activities/MainActivity;
.super Landroid/app/Activity;

.method public onCreate(Landroid/os/Bundle;)V
    .locals 0
    return-void
.end method
"""


def snapshot(decoded: pathlib.Path) -> dict[str, str]:
    files = ["res/layout/activity_main.xml", "res/values/dimens.xml",
             "res/values-sw600dp/dimens.xml", "res/values-sw540dp/dimens.xml",
             "res/values/colors.xml",
             "smali/com/s0und/s0undtv/activities/MainActivity.smali"]
    return {name: (decoded / name).read_text(encoding="utf-8") for name in files}


with tempfile.TemporaryDirectory() as tmp:
    decoded = pathlib.Path(tmp) / "decoded"
    for folder in ("res/layout", "res/values", "res/drawable",
                   "smali/com/s0und/s0undtv/activities"):
        (decoded / folder).mkdir(parents=True)
    (decoded / "res/layout/activity_main.xml").write_text(LEGACY_MAIN, encoding="utf-8")
    dimens = ['<?xml version="1.0" encoding="utf-8"?>', "<resources>"]
    for name, (up, _phone) in mobile_ui.PHONE_SHELL_DIMENS.items():
        dimens.append(f'    <dimen name="{name}">{up}</dimen>')
    for name, (up, _phone) in mobile_ui.PHONE_CHANNEL_DIMENS.items():
        dimens.append(f'    <dimen name="{name}">{up}</dimen>')
    dimens.append("</resources>")
    (decoded / "res/values/dimens.xml").write_text(
        "\r\n".join(dimens) + "\r\n", encoding="utf-8", newline="")
    colors = ('<?xml version="1.0" encoding="utf-8"?>\r\n<resources>\r\n'
              '    <color name="twouich_phone_nav_inactive">#ffd9d9d9</color>\r\n'
              "</resources>\r\n")
    (decoded / "res/values/colors.xml").write_text(colors, encoding="utf-8", newline="")
    (decoded / "smali/com/s0und/s0undtv/activities/MainActivity.smali").write_text(
        MAIN_SMALI, encoding="utf-8")

    mobile_ui.install_phone_assets(decoded, PATCH)
    palette = (decoded / "res/values/colors.xml").read_text(encoding="utf-8")
    expect('<color name="twouich_phone_nav_inactive">#ffadadb8</color>' in palette
           and "#ffd9d9d9" not in palette,
           "ancienne teinte d'onglet #ffd9d9d9 remplacée par #ffadadb8")
    for name, value in mobile_ui.PHONE_COLORS.items():
        expect(palette.count(f'<color name="{name}">') == 1
               and f'<color name="{name}">{value}</color>' in palette,
               f"couleur {name} = {value}, définie une seule fois")

    mobile_ui.patch_phone_shell(decoded, PATCH)
    mobile_ui.patch_smartphone_navigation(decoded)

    expect((decoded / "res/layout/activity_main.xml").read_text(encoding="utf-8")
           == mobile_ui.PHONE_SHELL_LAYOUT,
           "layout téléphone remplacé par la coquille (ancienne rangée de raccourcis retirée)")
    tv_reference = (PATCH / "res-tv/activity_main.xml").read_text(encoding="utf-8")
    for qualifier in ("layout-television", "layout-sw600dp", "layout-sw540dp"):
        tv_layout = (decoded / "res" / qualifier / "activity_main.xml").read_text(encoding="utf-8")
        expect(tv_layout == tv_reference,
               f"layout TV d'origine dans res/{qualifier}/activity_main.xml")

    values = (decoded / "res/values/dimens.xml").read_text(encoding="utf-8")
    for name, (upstream, phone) in mobile_ui.PHONE_SHELL_DIMENS.items():
        expect(f'<dimen name="{name}">{phone}</dimen>' in values
               and f'<dimen name="{name}">{upstream}</dimen>' not in values,
               f"values/dimens.xml : {name} = {phone} (téléphone)")
        for qualifier in ("values-sw600dp", "values-sw540dp"):
            tv_dimens = (decoded / "res" / qualifier / "dimens.xml").read_text(encoding="utf-8")
            expect(f'<dimen name="{name}">{upstream}</dimen>' in tv_dimens,
                   f"{qualifier}/dimens.xml : {name} = {upstream} (TV restaurée)")

    main_smali = (decoded / "smali/com/s0und/s0undtv/activities/MainActivity.smali").read_text(
        encoding="utf-8")
    for callback in ("twouichPhoneHome", "twouichPhoneSearch", "twouichPhoneSettings"):
        expect(main_smali.count(f".method public {callback}(Landroid/view/View;)V") == 1,
               f"MainActivity : callback {callback} posé une fois")
    expect("startActivity(Landroid/content/Intent;)V" in main_smali
           and "startActivity(v0)V" not in main_smali,
           "appels startActivity(Intent) bien formés")

    state = snapshot(decoded)
    mobile_ui.install_phone_assets(decoded, PATCH)
    mobile_ui.patch_phone_shell(decoded, PATCH)
    mobile_ui.patch_smartphone_navigation(decoded)
    expect(snapshot(decoded) == state, "seconde passe sans aucun changement (idempotence)")

    # Une surcouche TV abîmée est remise à l'amont, jamais à la valeur téléphone.
    sw600 = decoded / "res/values-sw600dp/dimens.xml"
    sw600_text = sw600.read_text(encoding="utf-8")
    sw600.write_text(sw600_text.replace(
        '<dimen name="lb_browse_padding_top">27.0dp</dimen>',
        '<dimen name="lb_browse_padding_top">99.0dp</dimen>'), encoding="utf-8", newline="")
    mobile_ui.patch_phone_shell(decoded, PATCH)
    expect('<dimen name="lb_browse_padding_top">27.0dp</dimen>' in sw600.read_text(encoding="utf-8"),
           "surcouche TV erronée remise à la valeur d'amont (27 dp)")

    # La valeur téléphone ne se laisse pas écraser par une valeur amont remise.
    values_path = decoded / "res/values/dimens.xml"
    values_path.write_text(
        values_path.read_text(encoding="utf-8").replace(
            '<dimen name="lb_browse_title_text_size">20.0sp</dimen>',
            '<dimen name="lb_browse_title_text_size">30.0sp</dimen>'),
        encoding="utf-8", newline="")
    mobile_ui.patch_phone_shell(decoded, PATCH)
    expect('<dimen name="lb_browse_title_text_size">20.0sp</dimen>'
           in values_path.read_text(encoding="utf-8"),
           "value téléphone réappliquée si l'arbre portait encore la valeur amont")

# ── 4. Page Recherche téléphone : gabarits TV restaurés, champ pleine largeur
SEARCH_LAYOUTS = ("lb_search_fragment.xml", "lb_search_bar.xml")
expect(mobile_ui.PHONE_SEARCH_DIMENS == {"lb_search_browse_rows_align_top": ("147.0dp", "120.0dp")},
       "ancre mesurée à l'écran : 120 dp (téléphone), 147 dp (TV)")
with tempfile.TemporaryDirectory() as tmp:
    decoded = pathlib.Path(tmp) / "decoded"
    for folder in ("res/layout", "res/values"):
        (decoded / folder).mkdir(parents=True)
    for name in SEARCH_LAYOUTS:
        (decoded / "res/layout" / name).write_bytes((PATCH / "res-tv" / name).read_bytes())
    dimens = ['<?xml version="1.0" encoding="utf-8"?>', "<resources>"]
    for name, (up, _phone) in mobile_ui.PHONE_SEARCH_DIMENS.items():
        dimens.append(f'    <dimen name="{name}">{up}</dimen>')
    dimens.append("</resources>")
    (decoded / "res/values/dimens.xml").write_text(
        "\r\n".join(dimens) + "\r\n", encoding="utf-8", newline="")

    fragment_original = (PATCH / "res-tv/lb_search_fragment.xml").read_text(encoding="utf-8")
    bar_original = (PATCH / "res-tv/lb_search_bar.xml").read_text(encoding="utf-8")
    for name, original in (("lb_search_fragment.xml", fragment_original),
                           ("lb_search_bar.xml", bar_original)):
        expect("fitsSystemWindows" not in original and "twouich" not in original,
               f"res-tv/{name} : original TV sans greffe")
    expect("lb_search_bar_items_width" in bar_original
           and "lb_search_bar_speech_orb_margin_start" in bar_original,
           "res-tv/lb_search_bar.xml : champ TV à largeur fixe et orbe d'origine conservés")

    mobile_ui.patch_phone_search(decoded, PATCH)
    fragment = (decoded / "res/layout/lb_search_fragment.xml").read_text(encoding="utf-8")
    bar = (decoded / "res/layout/lb_search_bar.xml").read_text(encoding="utf-8")
    root = ET.fromstring(fragment)
    expect(root.tag == "androidx.leanback.widget.BrowseFrameLayout"
           and attrs(root).get("fitsSystemWindows") == "true",
           "page Recherche : racine fitsSystemWindows (contenu sous la barre d'état)")
    bar_root = ET.fromstring(bar)
    nodes = {attrs(n).get("id"): n for n in bar_root.iter() if attrs(n).get("id")}
    orb = nodes.get("@id/lb_search_bar_speech_orb")
    items = nodes.get("@id/lb_search_bar_items")
    editor = nodes.get("@id/lb_search_text_editor")
    expect(orb is not None and attrs(orb).get("layout_marginStart") == "16dp",
           "champ Recherche : orbe à 16 dp du bord gauche")
    expect(items is not None and attrs(items).get("layout_width") == "match_parent"
           and attrs(items).get("layout_marginStart") == "12dp"
           and attrs(items).get("layout_marginEnd") == "16dp",
           "champ Recherche : pleine largeur (12 dp après l'orbe, 16 dp à droite)")
    expect(editor is not None and attrs(editor).get("layout_marginStart") == "16dp",
           "champ Recherche : texte à 16 dp du bord du champ")
    expect("lb_search_bar_items_width" not in bar
           and "lb_search_bar_items_margin_start" not in bar,
           "gabarit téléphone : plus de largeur ni de marge TV fixes")
    expect("android:layout_height=\"@dimen/lb_search_bar_items_height\"" in bar
           and "lb_in_app_search_bg" in bar,
           "gabarit téléphone : hauteur du champ et fond d'origine conservés")

    for qualifier in ("layout-television", "layout-sw600dp", "layout-sw540dp"):
        for name, original in (("lb_search_fragment.xml", fragment_original),
                               ("lb_search_bar.xml", bar_original)):
            tv_layout = (decoded / "res" / qualifier / name).read_text(encoding="utf-8")
            expect(tv_layout == original,
                   f"page Recherche : TV d'origine dans res/{qualifier}/{name}")

    values = (decoded / "res/values/dimens.xml").read_text(encoding="utf-8")
    for name, (upstream, phone) in mobile_ui.PHONE_SEARCH_DIMENS.items():
        expect(f'<dimen name="{name}">{phone}</dimen>' in values
               and f'<dimen name="{name}">{upstream}</dimen>' not in values,
               f"values/dimens.xml : {name} = {phone} (téléphone)")
        for qualifier in ("values-sw600dp", "values-sw540dp"):
            tv_dimens = (decoded / "res" / qualifier / "dimens.xml").read_text(encoding="utf-8")
            expect(f'<dimen name="{name}">{upstream}</dimen>' in tv_dimens,
                   f"{qualifier}/dimens.xml : {name} = {upstream} (TV restaurée)")

    state = {name: (decoded / "res/layout" / name).read_bytes() for name in SEARCH_LAYOUTS}
    mobile_ui.patch_phone_search(decoded, PATCH)
    expect(all((decoded / "res/layout" / name).read_bytes() == data
               for name, data in state.items()),
           "page Recherche : seconde passe sans changement (idempotence)")

    # Surcouche TV abîmée remise à l'amont, jamais à la valeur téléphone.
    sw600 = decoded / "res/values-sw600dp/dimens.xml"
    sw600_text = sw600.read_text(encoding="utf-8")
    sw600.write_text(sw600_text.replace(
        '<dimen name="lb_search_browse_rows_align_top">147.0dp</dimen>',
        '<dimen name="lb_search_browse_rows_align_top">99.0dp</dimen>'),
        encoding="utf-8", newline="")
    mobile_ui.patch_phone_search(decoded, PATCH)
    expect('<dimen name="lb_search_browse_rows_align_top">147.0dp</dimen>'
           in sw600.read_text(encoding="utf-8"),
           "page Recherche : surcouche TV erronée remise à 147 dp")

print(f"{len(problems)} problème(s)" if problems else "OK — coquille téléphone conforme")
sys.exit(1 if problems else 0)
