"""Etape peau telephone : coquille, cartes, page Recherche, ecran de chaine, panneaux du lecteur.

Tout ce qui est ici ne s'applique qu'au telephone. La television garde ses
layouts et ses dimensions d'origine, restaures dans les qualifiers TV
(`values-sw600dp`, `values-sw540dp`, `layout-television`, ...). Le lecteur
(layout empile, chat, PiP, clavier, retour) reste dans telephone.py.
"""

from __future__ import annotations

import pathlib
import re
import shutil

from patchlib.constants import *
from patchlib.common import *


CARD_LAYOUTS = ("lb_image_card_view.xml", "custom_image_card_view.xml",
                "custom_image_card_view_texture_view.xml")

CHANNEL_LAYOUTS = ("lb_fullwidth_details_overview.xml",
                   "lb_fullwidth_details_overview_logo.xml", "lb_action_1_line.xml")

# Gabarits de l'écran de chaîne (téléphone) : la surface de marque devient la
# surface sombre de la marque, l'avatar devient un disque et le bouton d'action
# devient une pilule. L'ordre compte : chaque motif est cherché dans le texte
# courant, donc pas de chevauchement entre deux remplacements.
# Chaque règle porte un MARQUEUR qui n'existe qu'une fois la greffe posée.
# C'est lui qui rend le patch idempotent : ni `old in text` (le remplacement
# contient souvent son motif, une seconde passe empilerait les attributs —
# aapt2 a refusé le build du 23/10 sur un `duplicate attribute`), ni `new in
# text` (la surface sombre est la même pour deux sites distincts, le second
# serait sauté).
PHONE_CHANNEL_LAYOUTS = {
    "lb_fullwidth_details_overview.xml": (
        ('android:background="?defaultBrandColor"',
         'android:background="@drawable/twouich_phone_channel_card_bg"',
         '<FrameLayout android:id="@id/details_frame" '
         'android:background="@drawable/twouich_phone_channel_card_bg"'),
        ('android:background="?defaultBrandColorDark"',
         'android:background="@drawable/twouich_phone_channel_card_bg"',
         'android:id="@id/details_overview_actions_background" '
         'android:background="@drawable/twouich_phone_channel_card_bg"'),
    ),
    "lb_fullwidth_details_overview_logo.xml": (
        ('android:layout_width="wrap_content" android:layout_height="wrap_content" android:adjustViewBounds="true"',
         'android:layout_width="wrap_content" android:layout_height="wrap_content" android:adjustViewBounds="true" '
         'android:scaleType="centerCrop" android:background="@drawable/twouich_phone_avatar_bg" '
         'android:clipToOutline="true"',
         'android:background="@drawable/twouich_phone_avatar_bg"'),
    ),
    "lb_action_1_line.xml": (
        ('<Button android:id="@id/lb_action_button" android:layout_width="wrap_content" android:layout_height="@dimen/lb_action_1_line_height" android:lines="1" style="?detailsActionButtonStyle"',
         '<Button android:id="@id/lb_action_button" android:layout_width="wrap_content" android:layout_height="@dimen/lb_action_1_line_height" android:lines="1" '
         'android:background="@drawable/twouich_phone_pill_bg" android:textColor="#ffffffff" '
         'android:paddingStart="18dp" android:paddingEnd="18dp" android:minWidth="0dp" '
         'style="?detailsActionButtonStyle"',
         'android:background="@drawable/twouich_phone_pill_bg"'),
    ),
}

# Dimens de l'écran de chaîne : (valeur amont, valeur téléphone). La valeur
# amont est restaurée dans les qualifiers TV (values-sw600dp et values-sw540dp :
# la Freebox Pop mesure 540 dp), même découpage que pour les layouts.
PHONE_CHANNEL_DIMENS = {
    "lb_details_v2_blank_height": ("160.0dp", "270.0dp"),        # bandeau 16:9
    "lb_details_v2_left": ("270.0dp", "16.0dp"),                 # panneau calé à gauche
    "lb_details_v2_logo_margin_start": ("128.0dp", "16.0dp"),    # avatar à gauche
    "lb_details_v2_logo_max_width": ("150.0dp", "88.0dp"),
    "lb_details_v2_logo_max_height": ("210.0dp", "88.0dp"),
    "lb_details_v2_description_margin_start": ("24.0dp", "16.0dp"),
    "lb_details_v2_description_margin_end": ("54.0dp", "16.0dp"),
}

TV_DIMEN_QUALIFIERS = ("values-sw600dp", "values-sw540dp")

# Sites de peinture runtime de l'écran de chaîne, dans l'ordre où ils
# apparaissent dans le fragment : la carte (`details_frame`) et la bande
# d'actions sont repeintes avec la couleur de marque, ce qui annule la surface
# sombre du gabarit. Le bouton de la première action (`{v2, v1}`, plus haut dans
# le fichier) garde sa peinture : c'est l'accent de marque du bouton principal.
CHANNEL_PAINT_CALLS = (
    "invoke-virtual {v0, p1}, Landroid/view/View;->setBackgroundColor(I)V",
    "invoke-virtual {v6, v2}, Landroid/view/View;->setBackgroundColor(I)V",
    "invoke-virtual {v6, v7}, Landroid/view/View;->setBackgroundColor(I)V",
    "invoke-virtual {v10, v3}, Landroid/view/View;->setBackgroundColor(I)V",
    "invoke-virtual {v2, v1}, Landroid/view/View;->setBackgroundColor(I)V",
    "invoke-virtual {v3, v2}, Landroid/view/View;->setBackgroundColor(I)V",
)

CHANNEL_PAINT_CALL = "invoke-virtual {vX, vY}, Landroid/view/View;->setBackgroundColor(I)V"

CHANNEL_BANNER_CALL = ("invoke-virtual {%s, %s}, Landroidx/leanback/app/i;"
                       "->i(Landroid/graphics/Bitmap;)V")

CHANNEL_BANNER_CROP = ("invoke-static {%s, %s}, Lcom/twouich/phone/ChannelSkin;"
                       "->banner(Landroid/content/Context;Landroid/graphics/Bitmap;)"
                       "Landroid/graphics/Bitmap;")

# Contexte du fragment pour le bandeau : l'ACTIVITE (`v()` = getActivity), pas
# le champ `J1` (application context). Mesure du 23/10 : sur un ecran force en
# 720x1280 par `wm size`, le contexte applicatif annoncait encore 720 dp (TV)
# et le recadrage ne s'appliquait pas, alors que le contexte de vue, lui, voyait
# bien 480 dp (c'est ce qui a rendu la carte sombre).
CHANNEL_CONTEXT = ("invoke-virtual {p0}, Landroidx/fragment/app/f;->v()"
                   "Landroidx/fragment/app/g;\n\n    move-result-object v12")

# Cartes des panneaux du lecteur : listes (qualité, volume, vitesse, chapitres)
# et aperçus de navigation. Toutes sont des CardView à 2 dp — 3 px à 240 dpi,
# c'est-à-dire un coin droit à l'écran. Telephone : 14 dp.
PLAYER_CARD_LAYOUTS = (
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

PLAYER_CARD_RADIUS_OLD = 'app:cardCornerRadius="2.0dp"'

# `clipToOutline` rogne l'image et l'avatar des aperçus au bord arrondi. Il ne
# suffit pas à arrondir les deux bandeaux d'aperçu eux-mêmes : leur fond est
# repeint à l'exécution, voir la note en fin de `patch_phone_round_player_cards`.
PLAYER_CARD_RADIUS_NEW = ('app:cardCornerRadius="14.0dp" '
                          'android:clipToOutline="true"')

# ── Coquille téléphone : codes de Twitch mobile ──────────────────────────────
# Palette relevée sur l'app Twitch mobile actuelle : fond #0E0E10, surface
# #18181B, séparateur #2F2F35, texte secondaire #ADADB8, accent violet clair
# #BF94FF. Twouich garde sa marque ; la coquille téléphone parle le même langage
# visuel que l'app d'origine : barre basse plate, onglet actif violet clair,
# onglets inactifs gris, contenu sous la barre d'état.
PHONE_COLORS = {
    "twouich_phone_bg": "#ff0e0e10",
    "twouich_phone_accent": "#ffbf94ff",
    "twouich_phone_nav_inactive": "#ffadadb8",
    "twouich_phone_divider": "#ff2f2f35",
}

# Le titre Leanback garde ses marges TV (27 dp en haut, 35/56 dp sur les côtés) :
# sur téléphone elles mangeaient 114 dp en haut de l'écran. La coquille prend
# celles de Twitch mobile (16 dp sur les côtés, 8 dp autour du titre, texte
# 20 sp). Restaurées en TV dans values-sw600dp et values-sw540dp, comme les
# dimens de l'écran de chaîne.
PHONE_SHELL_DIMENS = {
    "lb_browse_padding_top": ("27.0dp", "8.0dp"),
    "lb_browse_padding_bottom": ("48.0dp", "12.0dp"),
    "lb_browse_padding_start": ("35.0dp", "16.0dp"),
    "lb_browse_padding_end": ("56.0dp", "16.0dp"),
    "lb_browse_title_text_size": ("30.0sp", "20.0sp"),
}

# Coquille téléphone, layout `layout/activity_main.xml` (la TV a ses copies
# dans layout-television, layout-sw600dp et layout-sw540dp).
#
# `fitsSystemWindows` sur la racine : cible 35, Android 15+ impose le tracé bord
# à bord et ignore le plein écran hérité de la TV. Mesuré le 26/12/2026 sur le
# téléphone (Android 16, 1220x2712, barre d'état 130 px, gestes 52 px) : sans
# lui, l'orbe de recherche commençait à y=101 sous la barre d'état et la barre
# d'onglets finissait à y=2712, sous la zone de gestes. La racine rend au
# contenu la zone utilisable ; son fond opaque remplit les marges.
PHONE_SHELL_LAYOUT = """<?xml version="1.0" encoding="utf-8"?>
<FrameLayout xmlns:android="http://schemas.android.com/apk/res/android"
    android:id="@+id/twouich_phone_root"
    android:layout_width="match_parent" android:layout_height="match_parent"
    android:background="@color/twouich_phone_bg"
    android:fitsSystemWindows="true">
    <fragment android:name="com.s0und.s0undtv.fragments.MainFragment"
        android:id="@id/main_browse_fragment" android:layout_width="match_parent"
        android:layout_height="match_parent" android:layout_marginBottom="62dp" />
    <LinearLayout android:id="@+id/twouich_phone_nav_bar"
        android:layout_width="match_parent" android:layout_height="56dp"
        android:layout_gravity="bottom" android:orientation="vertical"
        android:background="@color/twouich_phone_bg">
        <View android:layout_width="match_parent" android:layout_height="1dp"
            android:background="@color/twouich_phone_divider" />
        <LinearLayout android:layout_width="match_parent" android:layout_height="55dp"
            android:orientation="horizontal" android:baselineAligned="false">
            <TextView android:id="@+id/twouich_phone_nav_home"
                android:layout_width="0dp" android:layout_height="match_parent" android:layout_weight="1"
                android:gravity="center" android:text="Accueil" android:textSize="11sp"
                android:drawableTop="@drawable/twouich_ic_home" android:drawablePadding="4dp"
                android:drawableTint="@color/twouich_phone_accent"
                android:textColor="@color/twouich_phone_accent" android:ellipsize="end" android:maxLines="1"
                android:background="?android:attr/selectableItemBackground"
                android:clickable="true" android:focusable="true"
                android:contentDescription="Accueil" android:onClick="twouichPhoneHome" />
            <TextView android:id="@+id/twouich_phone_nav_search"
                android:layout_width="0dp" android:layout_height="match_parent" android:layout_weight="1"
                android:gravity="center" android:text="Parcourir" android:textSize="11sp"
                android:drawableTop="@drawable/twouich_ic_search" android:drawablePadding="4dp"
                android:drawableTint="@color/twouich_phone_nav_inactive"
                android:textColor="@color/twouich_phone_nav_inactive" android:ellipsize="end" android:maxLines="1"
                android:background="?android:attr/selectableItemBackground"
                android:clickable="true" android:focusable="true"
                android:contentDescription="Parcourir" android:onClick="twouichPhoneSearch" />
            <TextView android:id="@+id/twouich_phone_nav_settings"
                android:layout_width="0dp" android:layout_height="match_parent" android:layout_weight="1"
                android:gravity="center" android:text="Réglages" android:textSize="11sp"
                android:drawableTop="@drawable/twouich_ic_settings" android:drawablePadding="4dp"
                android:drawableTint="@color/twouich_phone_nav_inactive"
                android:textColor="@color/twouich_phone_nav_inactive" android:ellipsize="end" android:maxLines="1"
                android:background="?android:attr/selectableItemBackground"
                android:clickable="true" android:focusable="true"
                android:contentDescription="Réglages" android:onClick="twouichPhoneSettings" />
        </LinearLayout>
    </LinearLayout>
</FrameLayout>
"""


def install_tv_layout(decoded: pathlib.Path, here: pathlib.Path, name: str) -> None:
    """Pose la version TV d'origine d'un layout reecrit par le mode telephone.

    L'amont ne livre QU'UNE configuration de ces layouts : un televiseur qui ne
    declare pas sw600dp gonfle donc `layout/` — mesure sur la Freebox Pop
    (1920x1080 en 320 dpi = 540 dp), ou la barre de navigation telephone
    s'affichait sur le televiseur. Trois qualifiers portent la version d'origine :
    « television » (mode declare par le systeme), sw600dp (TV 4K, tablettes) et
    sw540dp (le cas Freebox, garde du premier correctif).

    La source est VERSIONNEE (patch/res-tv/) : une copie faite depuis le layout
    de base finirait par recopier la greffe telephone sur la TV, et un arbre de
    travail deja patche ne redeviendrait jamais vierge.
    """
    source = here / "res-tv" / name
    if not source.is_file():
        fail(f"layout TV de reference absent : {source}")
    text = source.read_text(encoding="utf-8").replace(chr(13) + chr(10), chr(10))
    if "twouich" in text:
        fail(f"le layout TV de reference {name} porte une greffe telephone")
    for qualifier in ("layout-television", "layout-sw600dp", "layout-sw540dp"):
        destination = decoded / "res" / qualifier / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        current = ""
        if destination.is_file():
            current = destination.read_text(encoding="utf-8").replace(
                chr(13) + chr(10), chr(10))
        if current != text:
            destination.write_text(text, encoding="utf-8", newline=chr(10))
            log(f"layout TV restaure : res/{qualifier}/{name}")


def patch_smartphone_chat_toggle(decoded: pathlib.Path) -> None:
    """Bouton masquer/afficher le chat du lecteur téléphone.

    Depuis le 20/09 le chat est visible en bas du lecteur portrait (empilement),
    mais rien ne permettait de le replier : il occupait la moitié basse de
    l'écran sans contrôle pour le retirer. Le bouton vit sur la vidéo et n'en
    bouge jamais — ancré au coin bas droit, il tombait dans le même rectangle
    que le bouton d'incrustation, donc dessous, donc intappable (repli mesuré
    sur BlueStacks le 21/09). Le repli donne l'écran entier à la vidéo ; l'état
    (twouichChatHidden) et l'application (twouichChatApply) vivent dans
    PlayerActivity, le layout ici.
    Retiré depuis la v1.0.12 : le chat vit SOUS la vidéo, donc le replier ne
    changeait plus la taille de l'image (« l'icône à côté du PiP ne sert à
    rien », 21/09). La machinerie du repli (twouichChatApply, twouichChatCollapse)
    reste dans le dex — sans prise : aucune vue ne l'appelle. Ce passage est donc
    une RÉPARATION : il retire le bouton d'un arbre déjà patché.
    """
    print("[1i/5] UX smartphone (bouton masquer/afficher le chat)")
    phone = decoded / "res/layout/activity_player.xml"
    if not phone.is_file():
        fail(f"layout lecteur absent : {phone}")
    source = phone.read_text(encoding="utf-8")
    # Un arbre écrit par la version précédente peut porter le bouton : on le
    # retire, quel que soit son emplacement.
    button = re.compile(r"\s*<ImageButton android:id=\"@\+id/twouich_phone_chat\".*?/>",
                        re.DOTALL)
    new, count = button.subn("", source, count=1)
    if count == 0:
        log("déjà appliqué : aucun bouton de chat dans le lecteur")
        return
    phone.write_text(new, encoding="utf-8", newline="\n")
    log("smartphone : bouton masquer/afficher le chat retiré du lecteur")


def install_phone_assets(decoded: pathlib.Path, here: pathlib.Path) -> None:
    """Pose les ressources propres au téléphone : icônes, palette, fonds du lecteur.

    Le thème upstream ne fournit pas d'icône d'onglet « Accueil » : les
    vectoriels `twouich_ic_*` et les fonds `twouich_phone_*` sont dédiés (ils ne
    remplacent aucune ressource existante). La palette de la coquille
    (`PHONE_COLORS`) est ajoutée ou mise à jour dans `values/colors.xml` sans
    doublon ; l'ancien drawable à coins arrondis `twouich_phone_nav_bg.xml`,
    plus référencé, est retiré d'un arbre déjà patché.
    """
    print("[1g/5] UX smartphone (icônes de la barre basse)")
    src = here / "res" / "drawable"
    dst = decoded / "res" / "drawable"
    if not src.is_dir():
        fail(f"icônes smartphone absentes : {src}")
    dst.mkdir(parents=True, exist_ok=True)
    copied = 0
    for f in sorted(src.glob("*.xml")):
        target = dst / f.name
        if not target.exists() or target.read_bytes() != f.read_bytes():
            shutil.copy2(f, target)
            copied += 1
    log(f"{copied} icône(s) smartphone posée(s) dans res/drawable")
    stale = dst / "twouich_phone_nav_bg.xml"
    if stale.is_file():
        # Ancien fond à coins arrondis de la barre basse : plus référencé par
        # la coquille plate, il ne doit pas survivre dans un arbre réutilisé.
        stale.unlink()
        log("smartphone : drawable mort twouich_phone_nav_bg.xml retiré")

    colors = decoded / "res" / "values" / "colors.xml"
    if not colors.is_file():
        fail(f"ressources de couleurs absentes : {colors}")
    text = colors.read_text(encoding="utf-8")
    original = text
    for name, value in PHONE_COLORS.items():
        line = f'<color name="{name}">{value}</color>'
        occurrences = text.count(f'<color name="{name}">')
        if occurrences > 1:
            fail(f"couleur {name} définie {occurrences} fois dans values/colors.xml")
        if line in text:
            continue
        if occurrences == 1:
            # Arbre d'une version antérieure (teinte d'onglet #ffd9d9d9) : la
            # valeur est remplacée, jamais dupliquée.
            text = re.sub(rf'<color name="{name}">[^<]*</color>', lambda _m: line, text, count=1)
            continue
        anchor = "</resources>"
        if anchor not in text:
            fail("fin de res/values/colors.xml introuvable")
        text = text.replace(anchor, "    " + line + "\n" + anchor, 1)
    if text != original:
        colors.write_text(text, encoding="utf-8")
        log("smartphone : palette Twitch mobile (fond, accent, onglets, séparateur)")
    else:
        log("déjà appliqué : palette de la coquille téléphone")


def remove_phone_quick_action_methods(source: str) -> str:
    """Retire les callbacks des quatre raccourcis téléphone, de façon idempotente."""
    pattern = re.compile(
        r"(?ms)^\.method public twouichPhone(?:About|Privacy|ChangeLog|Logout)"
        r"\(Landroid/view/View;\)V\n.*?^\.end method\n"
    )
    matches = list(pattern.finditer(source))
    if not matches:
        return source
    names = [re.search(r"twouichPhone(About|Privacy|ChangeLog|Logout)", m.group()).group(1)
             for m in matches]
    expected = {"About", "Privacy", "ChangeLog", "Logout"}
    if len(matches) != 4 or set(names) != expected:
        fail("callbacks des quatre raccourcis téléphone partiels ou dupliqués "
             f"dans MainActivity.smali : {names!r}")
    cleaned, count = pattern.subn("", source)
    if count != 4:
        fail(f"suppression des raccourcis téléphone : 4 méthodes attendues, {count} retirées")
    log("smartphone : quatre callbacks de raccourci retirés")
    return cleaned


def patch_phone_surfaces(decoded: pathlib.Path) -> None:
    """Arrondit les surfaces du lecteur telephone, sans toucher au shell TV.

    Mesure du 23/10 sur BlueStacks (720x1280) : la video 16:9 s'arrete a 405 px
    et le chat occupe le reste, mais son fond etait un voile noir a 45 % sur du
    noir — la zone sous la video se lisait comme un trou. Le panneau prend
    maintenant la surface du chat (#0e0e10) avec les coins superieurs arrondis,
    le champ de saisie devient une pastille et le bouton d'incrustation un
    cercle. Toutes ces vues n'existent que dans le layout telephone (la TV a
    son propre layout-television/activity_player.xml).
    """
    print("[1f/5] UX smartphone (surfaces arrondies du lecteur)")
    player = decoded / "res/layout/activity_player.xml"
    if not player.is_file():
        fail(f"layout lecteur absent : {player}")
    text = player.read_text(encoding="utf-8")
    original = text
    chat_old = ('android:id="@id/ChatRecycleView" android:background="@color/black_opacity_45p"')
    chat_new = ('android:id="@id/ChatRecycleView" android:background='
                '"@drawable/twouich_phone_chat_bg"')
    if chat_old in text:
        text = text.replace(chat_old, chat_new, 1)
    pip_old = 'android:background="#66000000" android:src="@drawable/twouich_ic_pip"'
    pip_new = ('android:background="@drawable/twouich_phone_pip_bg" '
               'android:src="@drawable/twouich_ic_pip"')
    if pip_old in text:
        text = text.replace(pip_old, pip_new, 1)
    if text != original:
        player.write_text(text, encoding="utf-8", newline="\n")
        log("smartphone : panneau de chat opaque et coins arrondis")
    else:
        log("déjà appliqué : surfaces du lecteur")
    if "@drawable/twouich_phone_chat_bg" not in text:
        fail("chat telephone : fond arrondi non applique")
    # Le bouton PiP est INSÉRÉ par `patch_smartphone_pip()`, qui doit donc avoir
    # tourné avant. Sans ce garde-fou, un arbre neuf gardait le `#66000000`
    # amont (un carré translucide) pendant qu'un arbre réutilisé, lui, avait
    # déjà le cercle : deux livrables différents pour le même patch.py, trouvé
    # le 24/10 en comparant un décodage propre au build précédent.
    if pip_old in text:
        fail("surfaces du lecteur appliquées AVANT l'insertion du bouton PiP — "
             "le fond circulaire manquerait du livrable")


def patch_phone_cards(decoded: pathlib.Path, here: pathlib.Path) -> None:
    """Arrondit les cartes de la grille téléphone, sans toucher aux cartes TV.

    Une carte Leanback est une ImageCardView qui gonfle `lb_image_card_view` :
    un `main_image` plein cadre et l'info_field. La bibliothèque n'expose aucun
    attribut d'arrondi, et la racine (ImageCardView) n'est pas dans un layout
    qu'on puisse éditer. On pose donc sur l'ImageView un outline arrondi
    transparent (`twouich_phone_card_bg`) + `android:clipToOutline` : la vue
    rogne son propre dessin sur la silhouette, sans rien peindre au centre.
    Les deux gabarits `custom_image_card_view*` (autres présentations de carte)
    reçoivent le même outline sur leur racine ConstraintLayout.

    Ces gabarits vivent dans `layout/`, partagé avec la TV : les versions
    d'origine sont reposées dans les qualifiers TV (res-tv/), comme pour
    activity_main/activity_player. Mesure du 23/10 : la TV doit garder ses
    cartes carrées.
    """
    print("[1g/5] UX smartphone (cartes arrondies)")
    card_attrs = ('android:background="@drawable/twouich_phone_card_bg" '
                  'android:clipToOutline="true" ')
    for name in CARD_LAYOUTS:
        install_tv_layout(decoded, here, name)
        path = decoded / "res" / "layout" / name
        if not path.is_file():
            fail(f"gabarit de carte absent : {path}")
        text = path.read_text(encoding="utf-8")
        if "@drawable/twouich_phone_card_bg" in text:
            log(f"déjà appliqué : carte arrondie ({name})")
            continue
        if name == "lb_image_card_view.xml":
            needle = '<ImageView android:id="@id/main_image" '
        else:
            needle = "<androidx.constraintlayout.widget.ConstraintLayout "
        if text.count(needle) != 1:
            fail(f"ancre de carte introuvable ou multiple dans {name}")
        text = text.replace(needle, needle + card_attrs, 1)
        path.write_text(text, encoding="utf-8", newline="\n")
        log(f"smartphone : carte arrondie ({name})")


def patch_phone_channel(decoded: pathlib.Path, here: pathlib.Path) -> None:
    """Refonte téléphone de l'écran de chaîne, shell Leanback (TV) intact.

    L'écran de chaîne est le gabarit Leanback « détails v2 » : une bande de
    `lb_details_v2_blank_height` (l'image de bannière de la chaîne), puis une
    carte de couleur de marque, l'avatar à `lb_details_v2_logo_margin_start` et
    les boutons/description décalés à `lb_details_v2_left` (mesure du 23/10 en
    720x1280 : bande 240 px, carte 441->861, avatar 225 px en x=192, boutons en
    x=417). Sur téléphone ça se lit comme un écran de téléviseur réduit.

    Ces positions viennent des DIMENS lues en code par la bibliothèque (et non
    des marges du layout) : elles sont donc retouchées ici, et la TV est
    protégée par des surcouches `values-sw600dp`/`values-sw540dp` portant les
    valeurs d'origine — même découpage que pour les layouts (`install_tv_layout`).
    """
    print("[1h/5] UX smartphone (écran de chaîne type référence)")
    for name in CHANNEL_LAYOUTS:
        install_tv_layout(decoded, here, name)
        path = decoded / "res" / "layout" / name
        if not path.is_file():
            fail(f"gabarit de l'écran de chaîne absent : {path}")
        text = path.read_text(encoding="utf-8")
        original = text
        for old, new, marker in PHONE_CHANNEL_LAYOUTS[name]:
            if marker in text:
                continue
            if old not in text:
                fail(f"{name} : motif introuvable pour la greffe téléphone — "
                     f"l'amont a changé, adapter le patch")
            text = text.replace(old, new, 1)
            if marker not in text:
                fail(f"{name} : greffe téléphone non posée ({marker[:40]}…)")
        if text != original:
            path.write_text(text, encoding="utf-8", newline="\n")
            log(f"smartphone : écran de chaîne refondu ({name})")
        elif "twouich_phone_" not in text:
            fail(f"{name} : aucune greffe téléphone posée")

    install_phone_dimens(decoded, PHONE_CHANNEL_DIMENS,
                         "smartphone : bandeau 16:9 et colonne de gauche sur l'écran de chaîne")

    install_channel_skin(decoded, here)


def install_channel_skin(decoded: pathlib.Path, here: pathlib.Path) -> None:
    """Achève la refonte téléphone de l'écran de chaîne côté code.

    Le gabarit ne suffit pas : à l'exécution, le fragment repeint la carte et la
    bande d'actions avec la couleur de marque, puis pose le bitmap de bandeau à
    largeur pleine en gardant son rapport — d'où l'aplat plein cadre et la bande
    vide sous l'image. Les appels sont donc redirigés vers `ChannelSkin.paint` et
    `ChannelSkin.banner`, qui s'effacent sur la TV (même garde que le lecteur).

    Repérage par curseur : les sites sont listés dans l'ordre du fichier. La
    paire `{v2, v1}` sert aussi au bouton de la première action, plus haut : le
    curseur garantit qu'on ne touche que l'occurrence de la carte.
    """
    print("[1h/5] UX smartphone (surface et bandeau de l'écran de chaîne)")
    src = here / "smali" / "com" / "twouich" / "phone" / "ChannelSkin.smali"
    dst = (decoded / "smali_classes2" / "com" / "twouich" / "phone"
           / "ChannelSkin.smali")
    if not src.is_file():
        fail(f"greffon de l'écran de chaîne absent : {src}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    if not dst.is_file() or dst.read_bytes() != src.read_bytes():
        shutil.copy2(src, dst)
        log("copié : ChannelSkin.smali")

    frag = (decoded / "smali_classes2" / "com" / "s0und" / "s0undtv"
            / "fragments" / "ChannelDetailsFragment.smali")
    if not frag.is_file():
        fail(f"fragment de l'écran de chaîne absent : {frag}")
    text = frag.read_text(encoding="utf-8")

    if "Lcom/twouich/phone/ChannelSkin;->paint" in text:
        log("déjà appliqué : peinture de la carte neutralisée sur téléphone")
    else:
        cursor = 0
        for call in CHANNEL_PAINT_CALLS:
            pos = text.find(call, cursor)
            if pos < 0:
                fail(f"site de peinture introuvable dans {frag.name} : {call}")
            registers = call[len("invoke-virtual {"):call.index("},")]
            text = (text[:pos]
                    + f"invoke-static {{{registers}}}, Lcom/twouich/phone/"
                      "ChannelSkin;->paint(Landroid/view/View;I)V"
                    + text[pos + len(call):])
            cursor = pos + 1
        frag.write_text(text, encoding="utf-8", newline="")
        log("smartphone : couleur de marque retirée de la carte de chaîne")

    # Bandeau : le bitmap est recadré en 16:9 avant d'être posé en fond. Les
    # deux sites du fragment réutilisent le registre du bitmap (il est mort
    # juste après) ; dans `$b`, `p1` sert aussi à l'avatar, d'où un registre neuf
    # (le `.locals` du pont est relevé d'autant).
    #
    # Le motif de remplacement CONTIENT l'appel d'origine : sans ce garde, un
    # second passage sur le même arbre empilerait les recadrages (mesure du
    # 23/10 : quatre copies après quatre `patch.py`).
    crop = CHANNEL_BANNER_CROP % ("v12", "v0")
    if crop in text:
        log("déjà appliqué : bandeau recadré en 16:9 (fragment)")
    else:
        # `d3` garde 12 registres locaux : le contexte du bandeau a besoin d'un
        # treizième (v12), les deux sites sont dans la même méthode.
        head = (".method public static synthetic d3(Lcom/s0und/s0undtv/fragments/"
                "ChannelDetailsFragment;Lw0/b;)V\n    .locals 12")
        if head not in text:
            fail(f"méthode d3 attendue avec .locals 12, forme changée dans {frag.name}")
        text = text.replace(head, head.replace(".locals 12", ".locals 13"), 1)
        context = CHANNEL_CONTEXT
        for old in (CHANNEL_BANNER_CALL % ("p1", "v0"),
                    CHANNEL_BANNER_CALL % ("v1", "v0")):
            if old not in text:
                fail(f"appel de bandeau introuvable dans {frag.name} : {old}")
            text = text.replace(
                old,
                context + "\n\n    " + crop
                + "\n\n    move-result-object v0\n\n    " + old,
                1)
        if text.count(crop) != 2:
            fail("bandeau de chaîne : recadrage 16:9 attendu 2 fois, "
                 f"trouvé {text.count(crop)}")
    frag.write_text(text, encoding="utf-8", newline="")

    # Le fragment `$c` (pont des actions asynchrones) repeint les mêmes deux
    # surfaces : les deux occurrences reçoivent le même garde.
    actions = frag.with_name(frag.stem + "$c.smali")
    if not actions.is_file():
        fail(f"pont du fragment de chaîne absent : {actions}")
    text = actions.read_text(encoding="utf-8")
    call = CHANNEL_PAINT_CALL.replace("vX, vY", "v1, v0")
    if "Lcom/twouich/phone/ChannelSkin;->paint" in text:
        log("déjà appliqué : peinture des actions neutralisée sur téléphone")
    elif text.count(call) != 2:
        fail(f"sites de peinture attendus 2 fois dans {actions.name}, "
             f"trouvés {text.count(call)}")
    else:
        text = text.replace(call, f"invoke-static {{v1, v0}}, Lcom/twouich/phone/"
                                  "ChannelSkin;->paint(Landroid/view/View;I)V")
        actions.write_text(text, encoding="utf-8", newline="")
        log("smartphone : couleur de marque retirée des actions de chaîne")

    # Pont Glide de la bannière (`ChannelDetailsFragment$b`) : `.locals 1` ne
    # laisse aucun registre libre, et `p1` doit rester intact pour l'avatar.
    bridge = frag.with_name(frag.stem + "$b.smali")
    if not bridge.is_file():
        fail(f"pont de chargement de la bannière absent : {bridge}")
    text = bridge.read_text(encoding="utf-8")
    call = CHANNEL_BANNER_CALL % ("v0", "p1")
    if "Lcom/twouich/phone/ChannelSkin;->banner" in text:
        log("déjà appliqué : bandeau recadré dans le pont de chargement")
    elif call not in text:
        fail(f"appel de bandeau introuvable dans {bridge.name}")
    else:
        # `.locals 1` ne laisse rien pour le contexte ni pour le bitmap recadré :
        # v1 = résultat du recadrage, v2 = contexte du fragment (jamais `p0`, qui
        # porte encore `$b` et sert au chargement de l'avatar juste après).
        method = (".method public static synthetic a(Lcom/s0und/s0undtv/fragments/"
                  "ChannelDetailsFragment$b;Landroid/graphics/Bitmap;)V\n"
                  "    .locals 1")
        if method not in text:
            fail(f"pont de bandeau attendu avec .locals 1, forme changée dans {bridge.name}")
        text = text.replace(method, method.replace(".locals 1", ".locals 3"), 1)
        context = ("iget-object v2, p0, Lcom/s0und/s0undtv/fragments/"
                   "ChannelDetailsFragment$b;->n:Lcom/s0und/s0undtv/fragments/"
                   "ChannelDetailsFragment;\n\n    "
                   "invoke-virtual {v2}, Landroidx/fragment/app/f;->v()"
                   "Landroidx/fragment/app/g;\n\n    move-result-object v2")
        text = text.replace(call,
                            context + "\n\n    " + CHANNEL_BANNER_CROP % ("v2", "p1")
                            + "\n\n    move-result-object v1\n\n"
                            + CHANNEL_BANNER_CALL % ("v0", "v1"), 1)
        bridge.write_text(text, encoding="utf-8", newline="")
        log("smartphone : bandeau recadré dans le pont de chargement")


def remove_phone_points(decoded: pathlib.Path) -> None:
    """Retire la pastille de points, abandonnée le 24/10.

    Le compteur n'a jamais été les points de chaîne de Twitch : sans API ni
    session, l'app n'a aucun moyen de les lire, et la pastille affichait donc un
    nombre inventé. La fonctionnalité est retirée entièrement — vue, classes
    greffées, méthodes du lecteur, champ d'état, appel de pause et rappel
    d'incrustation — pour qu'aucun arbre ne garde une fonctionnalité morte dont
    plus rien ne met à jour l'affichage.
    """
    print("[1h/5] UX smartphone (sans points de chaîne)")
    for name in ("WatchPoints", "PointsTicker", "PointsLongPress"):
        stale = (decoded / "smali_classes2" / "com" / "twouich" / "phone"
                 / f"{name}.smali")
        if stale.is_file():
            stale.unlink()
            log(f"retiré : {name}.smali")

    # Vue : elle vivait dans la rangée de saisie. Les layouts sont réécrits par
    # patch_phone_chat depuis patch/res/, mais un arbre réutilisé peut encore
    # porter l'incrustation d'origine (au-dessus de la vidéo).
    # `@+id` (source) comme `@id` (arbre redécodé) : c'est la même vue, et
    # l'ancienne forme laissait la pastille dans `activity_player.xml` d'un
    # arbre reparti d'une release — le contrôle du livrable la retrouvait dans
    # le layout compilé.
    view = re.compile(r'\s*<TextView [^>]*@\+?id/twouich_phone_points[^>]*/>',
                      re.S)
    for layout in [decoded / "res" / "layout" / "activity_player.xml"] + [
            decoded / "res" / q / "activity_player.xml"
            for q in ("layout-television", "layout-sw600dp", "layout-sw540dp")]:
        if not layout.is_file():
            continue
        text = layout.read_text(encoding="utf-8")
        stripped = view.sub("", text, count=1)
        if stripped != text:
            layout.write_text(stripped, encoding="utf-8")
            log(f"retiré : pastille dans {layout.parent.name}/activity_player.xml")
    row = decoded / "res" / "layout" / "include_send_chat_message_window_phone.xml"
    if row.is_file():
        text = row.read_text(encoding="utf-8")
        stripped = view.sub("", text, count=1)
        if stripped != text:
            row.write_text(stripped, encoding="utf-8")
            log("retiré : pastille de la rangée de saisie")

    # L'identifiant lui-même : une release précédente l'a déclaré, et il survit
    # au redécodage dans les deux tables de ressources. Le laisser ferait
    # échouer le contrôle « pastille retirée du livrable » sur un id mort.
    ids = decoded / "res" / "values" / "ids.xml"
    if ids.is_file():
        text = ids.read_text(encoding="utf-8")
        stripped = re.sub(r"\s*<id name=\"twouich_phone_points\"\s*/>", "", text)
        if stripped != text:
            ids.write_text(stripped, encoding="utf-8")
            log("retiré : identifiant de pastille dans ids.xml")
    public = decoded / "res" / "values" / "public.xml"
    if public.is_file():
        text = public.read_text(encoding="utf-8")
        stripped = re.sub(
            r"\s*<public type=\"id\" name=\"twouich_phone_points\" id=\"[^\"]*\"\s*/>",
            "", text,
        )
        if stripped != text:
            public.write_text(stripped, encoding="utf-8")
            log("retiré : identifiant de pastille dans public.xml")

    player = (decoded / "smali" / "com" / "s0und" / "s0undtv" / "activities"
              / "PlayerActivity.smali")
    if not player.is_file():
        fail(f"activité lecteur absente : {player}")
    text = player.read_text(encoding="utf-8")
    original = text
    # Les trois méthodes greffées, avec leurs instructions.
    for method in ("twouichPhonePoints", "twouichPhonePointsApply",
                   "twouichPhonePointsTick"):
        text = re.sub(
            r"(?ms)^\.method [^\n]*\b" + method + r"\(\)V\n.*?^\.end method\n?",
            "", text,
        )
    # L'appel de x3() : le bloc entier, label compris (un label orphelin ferait
    # refuser le fichier par apktool).
    text = re.sub(r"\n    # points de chaine :.*?\n    :tw_ch_points_ready\n",
                  "", text, flags=re.S)
    # L'appel de la passe de disposition.
    text = text.replace(
        "    invoke-virtual {p0}, Lcom/s0und/s0undtv/activities/PlayerActivity;"
        "->twouichPhonePoints()V\n\n", "")
    # La fin de session à la pause (cadence + compteur).
    text = re.sub(
        r"\n\n    invoke-static \{\}, Lcom/twouich/phone/PointsTicker;->stop\(\)V"
        r"\n\n    invoke-static \{p0\}, Lcom/twouich/phone/WatchPoints;"
        r"->leave\(Landroid/content/Context;\)V\n", "", text)
    # Le rappel d'incrustation.
    text = text.replace(
        "    # La pastille suit le chat : le proprietaire unique lit lui-meme\n"
        "    # l'etat d'incrustation, ce rappel ne decide de rien.\n"
        "    invoke-virtual {p0}, Lcom/s0und/s0undtv/activities/PlayerActivity;"
        "->twouichPhonePointsApply()V\n\n", "")
    # Le champ d'état de l'appui long.
    text = text.replace("\n.field private twouichPointsBound:Z", "")
    if "twouichPhonePoints" in text or "twouichPointsBound" in text:
        fail("greffe de points résiduelle dans le lecteur — nettoyage incomplet")
    if text != original:
        player.write_text(text, encoding="utf-8", newline="\n")
        log("retiré : greffe de points du lecteur")
    else:
        log("déjà appliqué : aucune greffe de points dans le lecteur")


def patch_phone_round_player_cards(decoded: pathlib.Path, here: pathlib.Path) -> None:
    """Arrondit les cartes des panneaux du lecteur, téléphone seulement.

    Mesure du 23/10 sur BlueStacks (720x1280/240) : les entrées de qualité, de
    volume, de vitesse et de chapitres sont des CardView à `2 dp` (3 px), donc
    des rectangles à coins droits par-dessus le chat ; même chose pour les
    aperçus de navigation en haut de la vidéo. Passe à 14 dp côté téléphone.

    La TV inclut les mêmes panneaux (`layout-television/activity_player.xml`
    reprend `include_video_quality`, ...), donc son original versionné dans
    `patch/res-tv/` est reposé dans les trois qualifiers — sans quoi le rayon
    téléphone atterrirait sur la Freebox.
    """
    print("[1j/5] UX smartphone (coins des panneaux du lecteur)")
    for name in PLAYER_CARD_LAYOUTS:
        path = decoded / "res" / "layout" / name
        if not path.is_file():
            fail(f"layout de panneau absent : {path}")
        text = path.read_text(encoding="utf-8")
        # Le même état peut s'écrire dans un autre ordre d'attributs : un arbre
        # redécodé depuis une release déjà greffée (repli `BASELINE_URL`) rend
        # `android:clipToOutline` AVANT `app:cardCornerRadius`. La détection doit
        # donc porter sur le couple, pas sur la chaîne exacte, sinon le repli
        # échoue sur un arbre pourtant déjà au bon rayon.
        if PLAYER_CARD_RADIUS_NEW in text or (
                'app:cardCornerRadius="14.0dp"' in text
                and "android:clipToOutline" in text):
            log(f"déjà appliqué : coins de {name}")
        elif "cardCornerRadius=\"14.0dp\"" in text and "clipToOutline" not in text:
            # Arbre greffé avant le clip : la carte rendait un rectangle.
            path.write_text(
                text.replace('app:cardCornerRadius="14.0dp"',
                             PLAYER_CARD_RADIUS_NEW, 1),
                encoding="utf-8", newline="\n",
            )
            log(f"smartphone : clip des cartes de {name} (réparation)")
        elif text.count(PLAYER_CARD_RADIUS_OLD) == 1:
            path.write_text(
                text.replace(PLAYER_CARD_RADIUS_OLD, PLAYER_CARD_RADIUS_NEW, 1),
                encoding="utf-8", newline="\n",
            )
            log(f"smartphone : cartes de {name} à 14 dp")
        else:
            fail(f"rayon 2 dp introuvable (ou multiple) dans {name} — cible changée")
        # La version d'origine part dans les qualifiers TV AVANT toute relecture.
        install_tv_layout(decoded, here, name)

    # Limite mesurée le 23/10 : les deux bandeaux d'aperçu (« Arcus », suivant)
    # repeignent leur gris à l'exécution — ni `cardBackgroundColor`, ni le fond
    # de l'enfant, ni `clipToOutline` ne changent leur rendu (sonde rouge dans
    # le drawable : le centre passe au rouge, les coins restent #171717). Leur
    # rayon est posé comme les autres cartes, mais il ne se verra pas tant que
    # ce fond ne sera pas reposé après coup, côté smali. Les quatre listes, elles,
    # sont peintes par `cardBackgroundColor` et prennent bien le rayon.
    stale_card_bg = ' app:cardBackgroundColor="@color/theme_darkgrey_dark"'
    for name in ("streamnavigation_preview.xml",
                 "streamnavigation_preview_multiview2.xml"):
        path = decoded / "res" / "layout" / name
        text = path.read_text(encoding="utf-8")
        original = text
        if stale_card_bg in text:
            text = text.replace(stale_card_bg, "", 1)
        if '@drawable/twouich_phone_peek_bg' in text:
            text = text.replace(
                'android:background="@drawable/twouich_phone_peek_bg" '
                'android:clipToOutline="true"',
                'android:background="@color/theme_darkgrey_dark"', 1)
        if text != original:
            path.write_text(text, encoding="utf-8", newline="\n")
            log(f"smartphone : aperçu {name} remis à son fond d'origine")

    for qualifier in ("layout-television", "layout-sw600dp", "layout-sw540dp"):
        for name in PLAYER_CARD_LAYOUTS:
            tv = decoded / "res" / qualifier / name
            if tv.is_file() and PLAYER_CARD_RADIUS_NEW in tv.read_text(encoding="utf-8"):
                fail(f"rayon téléphone dans {qualifier}/{name} — la TV doit rester à 2 dp")


def install_phone_dimens(decoded: pathlib.Path, table: dict[str, tuple[str, str]],
                         what: str) -> None:
    """Pose des dimensions téléphone dans values/ et restaure l'amont en TV.

    La TV lit les mêmes ressources : chaque valeur téléphone est donc doublée
    d'une surcouche TV (values-sw600dp, values-sw540dp) qui remet la valeur
    amont. Idempotent : une valeur déjà téléphone n'est pas retouchée, une
    surcouche TV déjà posée non plus ; une surcouche TV qui porterait une autre
    valeur est remise à l'amont (jamais à la valeur téléphone).
    """
    values = decoded / "res" / "values" / "dimens.xml"
    if not values.is_file():
        fail(f"ressources de dimensions absentes : {values}")
    dimens = values.read_text(encoding="utf-8")
    original = dimens
    for name, (upstream, phone) in table.items():
        up_line = f'<dimen name="{name}">{upstream}</dimen>'
        ph_line = f'<dimen name="{name}">{phone}</dimen>'
        occurrences = dimens.count(f'<dimen name="{name}">')
        if occurrences > 1:
            fail(f"dimen {name} définie {occurrences} fois dans values/dimens.xml")
        if ph_line in dimens:
            continue
        if up_line not in dimens:
            fail(f"dimen {name} absente ou modifiée dans values/dimens.xml — "
                 f"l'amont a changé, adapter le patch")
        dimens = dimens.replace(up_line, ph_line, 1)
    if dimens != original:
        # newline="" : le fichier est en CRLF, le traduire à nouveau produirait\r\n\r\n.
        values.write_text(dimens, encoding="utf-8", newline="")
        log(what)

    for qualifier in TV_DIMEN_QUALIFIERS:
        target = decoded / "res" / qualifier / "dimens.xml"
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.is_file():
            current = target.read_text(encoding="utf-8")
            changed = False
        else:
            current = '<?xml version="1.0" encoding="utf-8"?>\n<resources>\n</resources>\n'
            changed = True
        addition = ""
        for name, (upstream, _phone) in table.items():
            line = f'    <dimen name="{name}">{upstream}</dimen>'
            pattern = rf'(?m)^\s*<dimen name="{name}">[^<]*</dimen>[ \t]*$'
            if re.search(pattern, current):
                updated = re.sub(pattern, lambda _m, line=line: line, current, count=1)
                if updated != current:
                    current, changed = updated, True
                continue
            addition += line + "\n"
        if addition:
            closing = current.rfind("</resources>")
            if closing < 0:
                fail(f"balise </resources> absente de res/{qualifier}/dimens.xml")
            current = current[:closing] + addition + current[closing:]
            changed = True
        if changed:
            target.write_text(current, encoding="utf-8", newline="")
            log(f"dimens TV conservés : res/{qualifier}/dimens.xml")


def patch_phone_shell(decoded: pathlib.Path, here: pathlib.Path) -> None:
    """Pose la coquille téléphone : contenu sous les barres système, onglets Twitch.

    Android 15+ (cible 35) impose le tracé bord à bord : sans garde, la barre
    d'état recouvre le titre et la barre de navigation système passe sous les
    onglets. Mesuré le 26/12/2026 sur le téléphone (Android 16, 1220x2712,
    barre d'état 130 px, gestes 52 px) : l'orbe de recherche commençait à y=101
    (sous la barre d'état) et la barre d'onglets finissait à y=2712, sous la
    zone de gestes. `fitsSystemWindows` sur la racine rend au contenu la zone
    utilisable ; son fond opaque remplit les marges.

    Les layouts TV (layout-television, layout-sw540dp, layout-sw600dp) sont
    reposés depuis patch/res-tv/ : la TV ne porte jamais cette coquille. Les
    marges du titre Leanback passent aux valeurs de Twitch mobile côté
    téléphone, l'amont est restauré dans les qualifiers TV.
    """
    print("[1e/5] UX smartphone (coquille Twitch mobile : barres système et onglets)")
    phone = decoded / "res/layout/activity_main.xml"
    if not phone.is_file():
        fail(f"layout principal absent : {phone}")
    install_tv_layout(decoded, here, "activity_main.xml")
    # Le layout entier est reposé : une ancienne rangée de raccourcis
    # (`twouich_phone_act_bar`) disparaît avec lui, sans découpe à façon.
    if phone.read_text(encoding="utf-8") != PHONE_SHELL_LAYOUT:
        phone.write_text(PHONE_SHELL_LAYOUT, encoding="utf-8", newline="\n")
        log("smartphone : coquille Twitch mobile (onglets bas, contenu sous les barres système)")
    else:
        log("déjà appliqué : coquille téléphone")
    install_phone_dimens(decoded, PHONE_SHELL_DIMENS,
                         "smartphone : marges du titre et du contenu (Twitch mobile)")


def patch_smartphone_navigation(decoded: pathlib.Path) -> None:
    """Branche les onglets de la coquille sur les activités de l'app.

    Le layout et les dimens vivent dans `patch_phone_shell` ; ici on pose les
    trois callbacks (Accueil, Parcourir, Réglages) dans MainActivity et on retire
    les callbacks des anciens raccourcis d'un arbre déjà patché. La TV n'y mène
    jamais : elle garde son layout restauré depuis patch/res-tv/.
    """
    print("[1e/5] UX smartphone (callbacks des onglets)")
    main = decoded / "smali/com/s0und/s0undtv/activities/MainActivity.smali"
    if not main.is_file():
        fail(f"activité principale absente : {main}")
    source = main.read_text(encoding="utf-8")
    original_source = source
    methods = """
.method public twouichPhoneHome(Landroid/view/View;)V
    .locals 0
    return-void
.end method

.method public twouichPhoneSearch(Landroid/view/View;)V
    .locals 3
    new-instance v0, Landroid/content/Intent;
    invoke-direct {v0}, Landroid/content/Intent;-><init>()V
    const-string v1, "com.s0und.s0undtv"
    const-string v2, "com.s0und.s0undtv.activities.SearchActivity"
    invoke-virtual {v0, v1, v2}, Landroid/content/Intent;->setClassName(Ljava/lang/String;Ljava/lang/String;)Landroid/content/Intent;
    invoke-virtual {p0, v0}, Landroid/app/Activity;->startActivity(Landroid/content/Intent;)V
    return-void
.end method

.method public twouichPhoneSettings(Landroid/view/View;)V
    .locals 3
    new-instance v0, Landroid/content/Intent;
    invoke-direct {v0}, Landroid/content/Intent;-><init>()V
    const-string v1, "com.s0und.s0undtv"
    const-string v2, "com.s0und.s0undtv.activities.SettingsActivity"
    invoke-virtual {v0, v1, v2}, Landroid/content/Intent;->setClassName(Ljava/lang/String;Ljava/lang/String;)Landroid/content/Intent;
    invoke-virtual {p0, v0}, Landroid/app/Activity;->startActivity(Landroid/content/Intent;)V
    return-void
.end method
"""
    legacy = "invoke-virtual {v0, p0, v1, v2}, Landroid/content/Intent;->setClassName(Landroid/content/Context;Ljava/lang/String;Ljava/lang/String;)Landroid/content/Intent;"
    current = "invoke-virtual {v0, v1, v2}, Landroid/content/Intent;->setClassName(Ljava/lang/String;Ljava/lang/String;)Landroid/content/Intent;"
    source = source.replace(legacy, current)
    # Une ancienne greffe a un descripteur vide, impossible à assembler.
    # Normaliser aussi le gabarit ci-dessous avant toute insertion.
    methods = methods.replace(
        "startActivity(v0)V", "startActivity(Landroid/content/Intent;)V", 1
    )
    settings_template = re.search(
        r"(?ms)^\.method public twouichPhoneSettings\(Landroid/view/View;\)V.*?^\.end method",
        methods,
    )
    if settings_template is None or "startActivity(Landroid/content/Intent;)V" not in settings_template.group(0):
        fail("navigation Réglages : appel startActivity(Intent) invalide dans le gabarit")
    # Les callbacks ne font plus partie du gabarit; retirer aussi les anciennes
    # versions injectées dans les arbres déjà patchés.
    source = remove_phone_quick_action_methods(source)
    if "twouichPhoneSearch" not in source:
        source = source.rstrip() + methods + "\n"
        log("smartphone : actions Recherche/Réglages branchées")
    else:
        # Une ancienne greffe avait l'appel startActivity(Intent) avec un
        # descripteur de méthode vide : smali ne peut pas l'assembler.
        settings_method = re.search(
            r"(?ms)^\.method public twouichPhoneSettings\(Landroid/view/View;\)V.*?^\.end method",
            source,
        )
        if settings_method and "startActivity(v0)V" in settings_method.group(0):
            fixed = settings_method.group(0).replace(
                "startActivity(v0)V", "startActivity(Landroid/content/Intent;)V", 1
            )
            source = source[:settings_method.start()] + fixed + source[settings_method.end():]
    if source != original_source:
        main.write_text(source, encoding="utf-8", newline="\n")
        log("smartphone : navigation actualisée")
    else:
        log("déjà appliqué : actions de navigation smartphone")


# Page Recherche téléphone : le gabarit TV fixe le champ à 600 dp, précédé de
# 56 + 52 + 70 dp (orbe et marges) = 778 dp. Sur un téléphone portrait de
# 375 dp, le champ sortait de l'écran à partir de x = 197 dp et la barre passait
# sous la barre d'état (capture du 26/12/2026). Seul l'alignement des
# résultats est lu en code : `lb_search_browse_rows_align_top` place le bas
# de l'en-tête de la première rangée à cette distance du haut du cadre. Sur
# téléphone, le cadre commence à 40 dp du haut de l'écran et la barre de
# recherche finit à 127 dp (40 + marge 27 + barre 60) : 120 dp place le bas
# de l'en-tête à 160 dp du haut de l'écran, son haut à 136 dp, soit 8 dp
# sous la barre (mesuré sur le Xiaomi le 26/12 : 68 dp la faisait passer
# derrière la barre et sous l'orbe ; la TV garde 147 dp).
PHONE_SEARCH_DIMENS = {
    "lb_search_browse_rows_align_top": ("147.0dp", "120.0dp"),
}

def _set_attr(text: str, pattern: str, edits, missing: str) -> str:
    """Remplace des attributs dans la balise ouvrante trouvée par `pattern`.

    Chaque édition est `(ancien, nouveau)` ou `(ancien, nouveau, marque)` :
    quand `marque` (par défaut `nouveau`) est déjà dans la balise, l'édition est
    sautée (idempotence) ; si `ancien` manque aussi, l'amont a changé : `fail`.
    """
    found = re.search(pattern, text)
    if found is None:
        fail(missing)
    tag = found.group(0)
    for old, new, *rest in edits:
        if (rest[0] if rest else new) in tag:
            continue
        if old not in tag:
            fail(missing)
        tag = tag.replace(old, new, 1)
    return text[:found.start()] + tag + text[found.end():]


def patch_phone_search(decoded: pathlib.Path, here: pathlib.Path) -> None:
    """Rend la page Recherche utilisable en portrait sur téléphone.

    `SearchActivity` gonfle `lb_search_fragment.xml` et `SearchBar`
    `lb_search_bar.xml`, deux gabarits TV à largeurs fixes (champ de 600 dp
    précédé de 56 + 52 + 70 dp). Côté téléphone : racine
    `fitsSystemWindows="true"` (sous les barres système), orbe à 16 dp, champ
    pleine largeur (12 dp après l'orbe, 16 dp à droite), texte à 16 dp, et
    première rangée sous la barre : bas de l'en-tête ancré à 120 dp du haut
    du cadre (lui-même à 40 dp de l'écran), soit 160 dp du haut de l'écran ;
    l'en-tête commence à 136 dp, 8 dp sous la barre qui finit à 127 dp
    (68 dp la faisait passer derrière la barre : mesure du 26/12).

    La TV garde les originaux (`layout-television`, `layout-sw600dp`,
    `layout-sw540dp`) et l'ancre à 147 dp (`values-sw600dp`, `values-sw540dp`).
    """
    print("[1e/5] UX smartphone (page Recherche : barre sous la barre d'état, champ pleine largeur)")
    fragment_name, bar_name = "lb_search_fragment.xml", "lb_search_bar.xml"
    for name in (fragment_name, bar_name):
        install_tv_layout(decoded, here, name)
    fragment_path = decoded / "res" / "layout" / fragment_name
    bar_path = decoded / "res" / "layout" / bar_name
    for path in (fragment_path, bar_path):
        if not path.is_file():
            fail(f"gabarit de recherche absent : {path}")

    # ── Racine : contenu sous les barres système ─────────────────────────────
    text = fragment_path.read_text(encoding="utf-8")
    updated = _set_attr(
        text, r"<androidx\.leanback\.widget\.BrowseFrameLayout\b[^>]*>",
        [("<androidx.leanback.widget.BrowseFrameLayout",
          '<androidx.leanback.widget.BrowseFrameLayout android:fitsSystemWindows="true"',
          'android:fitsSystemWindows="true"')],
        f"racine de recherche introuvable dans {fragment_name} — l'amont a changé")
    if updated != text:
        fragment_path.write_text(updated, encoding="utf-8", newline="\n")
        log("smartphone : page Recherche sous la barre d'état")
    else:
        log("déjà appliqué : page Recherche sous la barre d'état")

    # ── Barre : orbe 16 dp, champ pleine largeur, texte 16 dp ───────────────
    text = bar_path.read_text(encoding="utf-8")
    updated = text
    bar_edits = (
        (r"<androidx\.leanback\.widget\.SpeechOrbView\b[^>]*>",
         [('android:layout_marginStart="@dimen/lb_search_bar_speech_orb_margin_start"',
           'android:layout_marginStart="16dp"')],
         "orbe de recherche"),
        (r'<RelativeLayout android:id="@\+?id/lb_search_bar_items"[^>]*>',
         [('android:layout_width="@dimen/lb_search_bar_items_width"',
           'android:layout_width="match_parent"'),
          ('android:layout_marginStart="@dimen/lb_search_bar_items_margin_start"',
           'android:layout_marginStart="12dp" android:layout_marginEnd="16dp"')],
         "champ de recherche"),
        (r"<androidx\.leanback\.widget\.SearchEditText\b[^>]*>",
         [('android:layout_marginStart="@dimen/lb_search_bar_edit_text_margin_start"',
           'android:layout_marginStart="16dp"')],
         "champ texte de recherche"),
    )
    for pattern, edits, what in bar_edits:
        updated = _set_attr(updated, pattern, edits,
                            f"{what} introuvable ou modifié dans {bar_name} — l'amont a changé")
    if updated != text:
        bar_path.write_text(updated, encoding="utf-8", newline="\n")
        log("smartphone : barre de recherche pleine largeur (orbe 16 dp, champ 12/16 dp)")
    else:
        log("déjà appliqué : barre de recherche téléphone")

    install_phone_dimens(decoded, PHONE_SEARCH_DIMENS,
                         "smartphone : résultats de recherche sous la barre (ancre 120 dp)")
