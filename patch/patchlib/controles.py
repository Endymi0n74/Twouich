"""Etape controles : verification de l'arbre decode apres toutes les greffes.

Chaque controle vit dans une fonction `check_*` nommee (evolution n° 5,
EVOLUTIONS.md) : elle rend le nombre de verifications qu'elle ajoute et echoue
bruyamment (`fail`) a la premiere regression. `verify()` n'est que
l'enchainement ordonne de ces controles, puis l'empreinte des greffes : le
compte affiche et journalise par le build (303) ne bouge pas.

Bloc extrait de main() sans modification de logique.
"""

from __future__ import annotations

import ast
import inspect
import pathlib
import re
import textwrap

from patchlib.constants import *
from patchlib.common import *
from patchlib.mobile_ui import *
import patchlib.telephone as telephone
from patchlib.identite import app_info_targets, check_brand_assets, scan_dead_red

# Fichiers de l'arbre lus par plusieurs controles (lus une fois dans verify()).
_PLAYER_SMALI = "smali/com/s0und/s0undtv/activities/PlayerActivity.smali"
_PLAYER_LAYOUT = "res/layout/activity_player.xml"


def _read(decoded: pathlib.Path, rel: str) -> str:
    """Texte UTF-8 d'un fichier de l'arbre decode."""
    return (decoded / rel).read_text(encoding="utf-8")


def _method_body(src: str, signature: str) -> str:
    """Corps smali d'une methode (de sa declaration a `.end method`), ou ''."""
    head = src.find(signature)
    if head < 0:
        return ""
    return src[head:src.find(".end method", head)]


def _stacked_layout(player_src: str) -> str:
    """Corps compile de twouichPhoneStackedLayout(), ou echec s'il manque."""
    layout = _method_body(player_src, ".method private twouichPhoneStackedLayout()V")
    if not layout:
        fail("contrôle échoué : layout téléphone absent")
    return layout


def _needle_targets(brand: dict[str, str]) -> list[tuple[str | None, str]]:
    """Paires (fichier de l'arbre, ou None pour la fabrique ; texte attendu)."""
    return [
        (None, "AdBlockDataSource"),  # fabrique : chemin variable (voir find_factory)
        ("smali_classes2/com/twouich/adblock/AdBlockDataSource.smali", "PROXY_HOST"),
        ("smali_classes2/com/twouich/adblock/PlaylistSanitizer.smali", "stitched-ad"),
        ("smali_classes2/com/twouich/adblock/SelfTest.smali", "SELFTEST"),
        ("smali_classes2/com/twouich/adblock/SelfTest$Fake.smali", "Lz3/l;"),
        (SELFTEST_PATH, "SelfTest;->run()V"),
        ("smali_classes2/com/s0und/s0undtv/helpers/UpdateHelper.smali", f"raw.githubusercontent.com/{REPO}"),
        ("smali_classes2/com/s0und/s0undtv/helpers/a.smali", f"github.com/{REPO}/releases/download/"),
        ("smali_classes2/com/s0und/s0undtv/helpers/a.smali", "PackageManager;->getPackageInfo"),
        (BETA_FLAG_PATH, BETA_FLAG_NEW),
        ("res/values/strings.xml", APP_NAME_NEW),
        ("AndroidManifest.xml", APP_LABEL_NEW),
        ("res/drawable/s0undtv_logo_with_text_2.xml", "@drawable/twouich_splash"),
        ("res/values/colors.xml", f'<color name="ic_launcher_background">{brand["brand"]}</color>'),
        ("res/values/colors.xml", f'<color name="theme_red">{brand["brand"]}</color>'),
        ("res/values/arrays.xml", "<item>Twouich</item>"),
        ("assets/S0undTV_about.html", "Twouich"),
        ("assets/S0undTV_changelog.html", "Twouich"),
        ("assets/twouich_legal.html", "Mentions légales"),
        ("assets/twouich_privacy.html", "Politique de confidentialité"),
        ("assets/S0undTV_about.html", "twouich_legal.html"),
        ("smali/com/s0und/s0undtv/activities/PrivacyPolicyActivity.smali",
         "twouich_privacy.html"),
        ("smali_classes2/P6/e.smali", "return-void"),
        ("smali_classes2/P6/b.smali", "return-void"),
        ("smali_classes2/P6/l.smali", "return-void"),
        ("res/layout/activity_player.xml", "twouich_phone_chat_height"),
        ("res/layout/activity_player.xml", "SendMessageWindow"),
        ("res/layout/include_send_chat_message_window_phone.xml", "ET_SendMessage"),
        ("res/layout/include_send_chat_message_window_phone.xml", "twouich_chat_send"),
        ("res/layout/include_send_chat_message_window_phone.xml", "twouich_chat_options"),
        ("res/layout/include_send_chat_message_window_phone.xml", "Options du lecteur"),
        ("res/layout/include_send_chat_message_window_phone.xml", "twouichPhoneToggleControls"),
        ("res/layout/include_send_chat_message_window_phone.xml", "twouich_chat_emote"),
        ("res/layout/include_send_chat_message_window_phone.xml", "twouichPhoneToggleEmotes"),
        ("res/layout/include_send_chat_message_window_phone.xml", "Émoticônes"),
        ("res/layout/activity_player.xml", "@layout/twouich_emote_panel"),
        ("res/layout/twouich_emote_panel.xml", "twouich_emote_grid"),
        ("res/layout/twouich_emote_panel.xml", "Souvent utilisées"),
        ("res/layout/twouich_emote_panel.xml", "twouich_emote_keyboard"),
        ("res/drawable/twouich_ic_emote.xml", "<vector"),
        ("smali/com/s0und/s0undtv/activities/PlayerActivity.smali",
         ".method public twouichPhoneToggleEmotes(Landroid/view/View;)V"),
        ("smali/com/s0und/s0undtv/activities/PlayerActivity.smali",
         ".method public twouichPhoneEmotes()Ljava/util/Map;"),
        ("smali/A6/c.smali", ".method public twouichEmotes()Ljava/util/Map;"),
        ("smali/A6/g.smali", ".method public twouichEmotes()Ljava/util/Map;"),
        ("smali_classes2/com/twouich/phone/EmotePicker.smali",
         ".implements Landroid/view/View$OnClickListener;"),
        # Émotes natives Twitch dans le sélecteur (26/12/2026) : hook du
        # formateur A6/m, registre + fusion + persistance.
        ("smali/A6/m.smali", "EmotePicker;->recordNative"),
        ("smali_classes2/com/twouich/phone/EmotePicker.smali", "recordNative(LA6/n;"),
        ("smali_classes2/com/twouich/phone/EmotePicker.smali", "mergeNative(Ljava/util/Map;)V"),
        ("smali_classes2/com/twouich/phone/EmotePicker.smali", "nativeEmotes:Ljava/util/HashMap;"),
        # Rotation panneau d'émoticônes ouvert (27/12/2026) : la disposition
        # réappliquée rappelle EmotePicker.reapply pour ne pas couvrir la saisie.
        ("smali_classes2/com/twouich/phone/EmotePicker.smali",
         ".method public static reapply(Landroid/app/Activity;)V"),
        ("smali/com/s0und/s0undtv/activities/PlayerActivity.smali",
         "EmotePicker;->reapply(Landroid/app/Activity;)V"),
        # Pause du chat (bouton ajouté à la grille des options, téléphone seul).
        ("smali/com/s0und/s0undtv/activities/PlayerActivity.smali",
         ".method private twouichPhoneAttachChatControl(Landroid/view/View;)V"),
        ("smali/com/s0und/s0undtv/activities/PlayerActivity.smali",
         ".method public twouichPhoneToggleChatPause()V"),
        ("smali_classes2/com/twouich/phone/ChatPauseClick.smali",
         "twouichPhoneToggleChatPause"),
        ("res/drawable/twouich_ic_pause_chat.xml", "<vector"),
        # Parité chat TV → téléphone (27/12/2026) : fond/opacité (Q0/R0),
        # bouton Montrer/Masquer (V0) et « Show chat on startup » (e2).
        ("smali/com/s0und/s0undtv/activities/PlayerActivity.smali",
         ".method public twouichPhoneChatTint()V"),
        ("smali/com/s0und/s0undtv/activities/PlayerActivity$H.smali",
         "twouichPhoneChatTint()V"),
        ("smali/com/s0und/s0undtv/activities/PlayerActivity$K.smali",
         "twouichPhoneChatTint()V"),
        ("smali/com/s0und/s0undtv/activities/PlayerActivity.smali",
         ".method private twouichPhoneChatToggleState()V"),
        ("smali/com/s0und/s0undtv/activities/PlayerActivity.smali",
         ".method public twouichPhoneCycleChatBackground()V"),
        ("smali/com/s0und/s0undtv/activities/PlayerActivity.smali",
         ".method public twouichPhoneCycleChatOpacity()V"),
        ("smali/com/s0und/s0undtv/activities/PlayerActivity.smali",
         "iget-boolean v0, p0, Lcom/s0und/s0undtv/activities/PlayerActivity;->e2:Z"),
        ("smali_classes2/com/twouich/phone/ChatOptionClick.smali",
         "twouichPhoneCycleChatOpacity"),
        ("res/drawable/twouich_ic_chat_bg.xml", "<vector"),
        ("res/drawable/twouich_ic_chat_opacity.xml", "<vector"),
        # Panneau Récompenses (points, récompenses publiques, série si session).
        ("res/layout/include_send_chat_message_window_phone.xml", "twouich_chat_rewards"),
        ("res/layout/include_send_chat_message_window_phone.xml", "twouichPhoneToggleRewards"),
        ("res/layout/include_send_chat_message_window_phone.xml", "Récompenses"),
        ("res/drawable/twouich_ic_points.xml", "<vector"),
        ("smali/com/s0und/s0undtv/activities/PlayerActivity.smali",
         ".method public twouichPhoneToggleRewards(Landroid/view/View;)V"),
        ("smali_classes2/com/twouich/phone/ChannelRewards.smali",
         "ChannelPointsContext"),
        ("smali_classes2/com/twouich/phone/ChannelRewards.smali", "BatchGetWatchStreaks"),
        ("smali_classes2/com/twouich/phone/ChannelRewards.smali", "LP6/c;->c(Landroid/content/Context;)V"),
        ("smali/com/s0und/s0undtv/activities/PlayerActivity.smali",
         ".method private twouichPhoneWindow()V"),
        ("smali/com/s0und/s0undtv/activities/PlayerActivity.smali",
         ".method public I2()V"),
        ("smali/com/s0und/s0undtv/activities/PlayerActivity.smali",
         ".method private twouichPhoneControlsAttach()V"),
        ("smali/com/s0und/s0undtv/activities/PlayerActivity.smali",
         ".method public twouichPhoneToggleControls(Landroid/view/View;)V"),
        ("res/drawable/twouich_ic_send.xml", "<vector"),
        ("smali/com/s0und/s0undtv/activities/PlayerActivity.smali", "twouichPhoneWindow"),
        ("smali/com/s0und/s0undtv/activities/PlayerActivity.smali", "twouichPhoneControlsAttach"),
        ("smali/com/s0und/s0undtv/activities/PlayerActivity.smali", "twouichPhoneToggleControls"),
        ("smali/com/s0und/s0undtv/activities/PlayerActivity.smali", "setDecorFitsSystemWindows(Z)V"),
        ("smali/com/s0und/s0undtv/activities/PlayerActivity.smali",
         ".method public twouichPhoneSendChatMessage(Landroid/view/View;)V"),
        ("smali/com/s0und/s0undtv/activities/PlayerActivity.smali",
         ".method public twouichPhoneToggleControls(Landroid/view/View;)V"),
        ("smali/com/s0und/s0undtv/activities/PlayerActivity.smali",
         ".method private twouichPhoneControlsAttach()V"),
        ("res/layout-sw600dp/activity_player.xml", "ChatRecycleView"),
        ("res/layout/activity_main.xml", "twouich_phone_nav_search"),
        ("res/layout-sw600dp/activity_main.xml", "main_browse_fragment"),
        ("smali/com/s0und/s0undtv/activities/MainActivity.smali", "twouichPhoneSearch"),
        ("smali/com/s0und/s0undtv/activities/PlayerActivity.smali", "twouichPhoneStackedLayout"),
        ("smali/com/s0und/s0undtv/activities/PlayerActivity.smali", "prefs_chat_font_size"),
        ("smali/com/s0und/s0undtv/activities/PlayerActivity.smali",
         ".method public twouichPhoneSendChatMessage(Landroid/view/View;)V"),
        ("smali/com/s0und/s0undtv/activities/PlayerActivity.smali",
         "Ly6/i0;-><init>(Lcom/s0und/s0undtv/activities/PlayerActivity;Ljava/lang/String;)V"),
        ("smali_classes2/com/s0und/s0undtv/fragments/MainFragment.smali",
         "invoke-direct {p0}, Lcom/s0und/s0undtv/fragments/MainFragment;->twouichPhoneHeadersState()I"),
        # Connexion au doigt : le bandeau d'en-tête devient le bouton, et la TV
        # reste exclue par le même garde que le panneau latéral.
        ("smali_classes2/com/s0und/s0undtv/fragments/MainFragment.smali",
         "invoke-direct {p0}, Lcom/s0und/s0undtv/fragments/MainFragment;->twouichPhoneLoginBind()V"),
        ("smali_classes2/com/s0und/s0undtv/fragments/MainFragment.smali",
         ".method public twouichPhoneLogin(Landroid/view/View;)V"),
        ("smali_classes2/com/s0und/s0undtv/fragments/MainFragment.smali",
         "invoke-direct {p0}, Lcom/s0und/s0undtv/fragments/MainFragment;->v4()V"),
        ("smali_classes2/com/twouich/phone/PhoneLoginOnClick.smali",
         ".implements Landroid/view/View$OnClickListener;"),
        # Rotation et clavier : la veille reappelle la disposition quand la
        # boîte de mise en page change (rotation en cours de lecture), et
        # l'épilogue remonte la saisie au-dessus de l'IME (edge-to-edge).
        ("smali_classes2/com/twouich/phone/PhoneLayoutWatch.smali",
         ".implements Landroid/view/ViewTreeObserver$OnGlobalLayoutListener;"),
        ("smali_classes2/com/twouich/phone/PhoneLayoutWatch.smali",
         "twouichPhoneRelayout"),
        ("smali/com/s0und/s0undtv/activities/PlayerActivity.smali",
         ".method public twouichPhoneRelayout()V"),
        ("smali/com/s0und/s0undtv/activities/PlayerActivity.smali",
         ".field private twouichLayoutWatch:Lcom/twouich/phone/PhoneLayoutWatch;"),
        ("smali_classes2/com/twouich/phone/PhoneLayoutWatch.smali",
         "getWindowVisibleDisplayFrame"),
        ("smali/com/s0und/s0undtv/activities/PlayerActivity.smali",
         "getWindowVisibleDisplayFrame"),
        ("smali/com/s0und/s0undtv/activities/PlayerActivity.smali",
         "Landroid/view/ViewGroup$MarginLayoutParams;->bottomMargin:I"),
        ("smali/com/s0und/s0undtv/activities/PlayerActivity.smali",
         "goto :twouich_phone_epilogue"),
        ("res/values/dimens.xml", "twouich_phone_chat_height"),
        ("smali_classes2/com/twouich/adblock/TapClick.smali",
         ".method public static touch(Landroid/view/View;Landroid/view/MotionEvent;)Z"),
        # Écran de chaîne : la surface et le bandeau passent par le garde
        # téléphone (aucun aplat de marque, bandeau recadré 16:9).
        ("smali_classes2/com/twouich/phone/ChannelSkin.smali",
         "banner(Landroid/content/Context;Landroid/graphics/Bitmap;)"),
        ("smali_classes2/com/s0und/s0undtv/fragments/ChannelDetailsFragment.smali",
         "Lcom/twouich/phone/ChannelSkin;->paint"),
        ("smali_classes2/com/s0und/s0undtv/fragments/ChannelDetailsFragment$c.smali",
         "Lcom/twouich/phone/ChannelSkin;->paint"),
        # Panneaux du lecteur : les cartes (qualité, volume, vitesse, chapitres,
        # aperçus de navigation) portent le rayon téléphone ET le clip. Deux
        # contrôles plutôt qu'une chaîne exacte : un AXML redécodé ne conserve
        # pas l'ordre d'écriture des attributs, et exiger la séquence complète
        # faisait échouer un arbre pourtant correct (repli `BASELINE_URL`).
        *[(f"res/layout/{name}", needle)
          for name in PLAYER_CARD_LAYOUTS
          for needle in ('app:cardCornerRadius="14.0dp"',
                         'android:clipToOutline="true"')],
        # UX smartphone : barre basse avec icônes, bouton d'incrustation, et
        # l'activité lecteur déclarée compatible picture-in-picture.
        ("res/drawable/twouich_ic_home.xml", "<vector"),
        ("res/drawable/twouich_ic_search.xml", "<vector"),
        ("res/drawable/twouich_ic_settings.xml", "<vector"),
        ("res/drawable/twouich_ic_pip.xml", "<vector"),
        ("res/values/colors.xml", "twouich_phone_nav_inactive"),
        # Coquille Twitch mobile (26/12/2026) : la racine rend au contenu la zone
        # utilisable (barres système Android 15+), la palette et les marges du
        # titre sont celles de Twitch mobile, la TV garde les valeurs d'amont.
        ("res/values/colors.xml", '<color name="twouich_phone_bg">#ff0e0e10</color>'),
        ("res/values/colors.xml", '<color name="twouich_phone_accent">#ffbf94ff</color>'),
        ("res/values/colors.xml", '<color name="twouich_phone_nav_inactive">#ffadadb8</color>'),
        ("res/values/colors.xml", '<color name="twouich_phone_divider">#ff2f2f35</color>'),
        ("res/layout/activity_main.xml", "twouich_phone_root"),
        ("res/layout/activity_main.xml", 'android:fitsSystemWindows="true"'),
        ("res/values/dimens.xml", '<dimen name="lb_browse_padding_top">8.0dp</dimen>'),
        ("res/values/dimens.xml", '<dimen name="lb_browse_padding_bottom">12.0dp</dimen>'),
        ("res/values/dimens.xml", '<dimen name="lb_browse_padding_start">16.0dp</dimen>'),
        ("res/values/dimens.xml", '<dimen name="lb_browse_padding_end">16.0dp</dimen>'),
        ("res/values/dimens.xml", '<dimen name="lb_browse_title_text_size">20.0sp</dimen>'),
        ("res/values-sw600dp/dimens.xml", '<dimen name="lb_browse_padding_top">27.0dp</dimen>'),
        ("res/values-sw600dp/dimens.xml", '<dimen name="lb_browse_title_text_size">30.0sp</dimen>'),
        ("res/values-sw540dp/dimens.xml", '<dimen name="lb_browse_padding_top">27.0dp</dimen>'),
        ("res/values-sw540dp/dimens.xml", '<dimen name="lb_browse_title_text_size">30.0sp</dimen>'),
        # Page Recherche téléphone (26/12/2026) : la barre est en pleine largeur
        # (le champ TV de 600 dp quitte le layout téléphone), l'ancre des
        # rangées vaut 120 dp côté téléphone et la TV garde 147 dp.
        ("res/layout/lb_search_fragment.xml", 'android:fitsSystemWindows="true"'),
        ("res/layout/lb_search_bar.xml",
         'android:layout_width="match_parent" android:layout_height="@dimen/lb_search_bar_items_height"'),
        ("res/values/dimens.xml",
         '<dimen name="lb_search_browse_rows_align_top">120.0dp</dimen>'),
        ("res/values-sw600dp/dimens.xml",
         '<dimen name="lb_search_browse_rows_align_top">147.0dp</dimen>'),
        ("res/values-sw540dp/dimens.xml",
         '<dimen name="lb_search_browse_rows_align_top">147.0dp</dimen>'),
        ("res/layout/activity_main.xml", "twouich_ic_home"),
        ("res/layout/activity_player.xml", "twouich_phone_pip"),
        ("AndroidManifest.xml", 'android:supportsPictureInPicture="true"'),
        ("AndroidManifest.xml", "smallestScreenSize"),
        ("AndroidManifest.xml", "android.permission.FOREGROUND_SERVICE_DATA_SYNC"),
        ("AndroidManifest.xml", "android.permission.FOREGROUND_SERVICE_SPECIAL_USE"),
        ("AndroidManifest.xml", SPECIAL_USE_SUBTYPE),
        ("AndroidManifest.xml", 'android:foregroundServiceType="dataSync"'),
        ("AndroidManifest.xml", 'android:foregroundServiceType="specialUse"'),
        ("smali/com/s0und/s0undtv/activities/PlayerActivity.smali", "twouichPhonePip"),
        ("smali/com/s0und/s0undtv/activities/PlayerActivity.smali", "twouichPhoneChatToggle"),
        ("smali/com/s0und/s0undtv/activities/PlayerActivity.smali", ".field private twouichChatHidden:Z"),
        ("smali/com/s0und/s0undtv/activities/PlayerActivity.smali",
         ".method private twouichChatCollapse()V"),
        ("smali/com/s0und/s0undtv/activities/PlayerActivity.smali",
         ":stacked_chat_shown"),
        ("smali/com/s0und/s0undtv/activities/PlayerActivity.smali",
         ".method private twouichChatRestore()V"),
        ("smali/com/s0und/s0undtv/activities/PlayerActivity.smali",
         ".field private twouichChatRestored:Z"),
        ("smali/com/s0und/s0undtv/activities/PlayerActivity.smali",
         "chat restaure masque"),
        ("smali/com/s0und/s0undtv/activities/PlayerActivity.smali",
         CHAT_RESTORE_CALL_LINE),
        ("smali/com/s0und/s0undtv/activities/PlayerActivity.smali",
         '"chat_hidden"'),
        ("smali/com/s0und/s0undtv/activities/PlayerActivity.smali",
         "SharedPreferences$Editor;->putBoolean"),
        ("smali/com/s0und/s0undtv/activities/PlayerActivity.smali",
         "if-eqz v1, :stacked_chat_shown"),
        ("smali/com/s0und/s0undtv/activities/PlayerActivity.smali", "onPictureInPictureModeChanged"),
        ("smali/com/s0und/s0undtv/activities/PlayerActivity.smali",
         ".field private twouichPipActive:Z"),
        ("smali/com/s0und/s0undtv/activities/PlayerActivity.smali",
         "if-eqz v11, :twouich_phone_layout_ok"),
        ("smali/com/s0und/s0undtv/activities/PlayerActivity.smali",
         PHONE_PIP_STATE_NEEDLE),
    ]


def check_needles(decoded: pathlib.Path, brand: dict[str, str]) -> int:
    """Chaque fichier cite existe et porte le texte attendu (marque, smali, layouts)."""
    checks = 0
    for rel_or_marker, needle in _needle_targets(brand):
        if rel_or_marker is None:
            path = find_factory(decoded)
        else:
            path = decoded / rel_or_marker
        if rel_or_marker == "AndroidManifest.xml" and needle == "com.google.firebase":
            if not path.is_file() or needle in path.read_text(encoding="utf-8"):
                fail(f"contrôle échoué : télémétrie Firebase encore déclarée dans {path.relative_to(decoded)}")
        elif not path.is_file() or needle not in path.read_text(encoding="utf-8"):
            fail(f"contrôle échoué : {needle!r} absent de {path.relative_to(decoded)}")
        checks += 1
    return checks


def check_app_info(decoded: pathlib.Path, args) -> int:
    checks = 0
    # Métadonnées « Application info » : la page ne lit pas le manifeste, elle
    # lit des littéraux du smali. Le build doit en porter la version ACTUELLE
    # sur ses six surfaces, et plus aucune trace du build amont — mesure du
    # 06/10 : la v1.0.21 installée affichait beta_144 / 144 / STV-64-… sur le
    # Xiaomi (Android 16) comme sur BlueStacks. P6/c (lecture du comparateur de
    # mise à jour) doit porter la MÊME identité que MainFragment (écriture),
    # sinon la page « Nouveautés » ne s'ouvre plus après une mise à jour.
    for rel, _old, new, what in app_info_targets(args.version_code, args.version_name,
                                                 args.release_date):
        src = (decoded / rel).read_text(encoding="utf-8")
        if new not in src:
            fail(f"contrôle échoué : {what} absent de {rel} (attendu {new!r})")
        checks += 1
    for rel in APP_INFO_PATHS:
        src = (decoded / rel).read_text(encoding="utf-8")
        for literal in APP_INFO_UPSTREAM_LITERALS:
            if literal in src:
                fail(f"contrôle échoué : {rel} porte encore le build amont ({literal})")
            checks += 1
    return checks


def check_chat_toggle_removed(phone_layout_text: str) -> int:
    checks = 0
    # Le bouton du chat est RETIRÉ depuis la v1.0.12 : le chat vit sous la
    # vidéo, donc replier ne changeait plus la taille de l'image. La preuve est
    # donc l'INVERSE — plus de bouton dans le layout téléphone — tandis que la
    # machinerie du repli reste dans le lecteur (contrôlée ci-dessus).
    for needle in ('twouich_phone_chat"',
                   'android:onClick="twouichPhoneChatToggle"'):
        if needle in phone_layout_text:
            fail(f"contrôle échoué : le bouton du chat est encore dans le lecteur "
                 f"({needle})")
        checks += 1
    return checks


def check_setvisibility_registers(player_src: str) -> int:
    checks = 0
    # Garde-fou : setVisibility(int) recevait un objet LayoutParams — erreur de
    # vérification Dalvik qui faisait planter le lecteur à l'ouverture.
    for reg in ("v5", "v6"):
        if f"invoke-virtual {{{reg}, v0}}, Landroid/view/View;->setVisibility(I)V" in player_src:
            fail(f"contrôle échoué : setVisibility({reg}) reçoit un LayoutParams au lieu d'un int")
        if f"invoke-virtual {{{reg}, v9}}, Landroid/view/View;->setVisibility(I)V" not in player_src:
            fail(f"contrôle échoué : setVisibility({reg}) attendu avec un registre entier")
    checks += 2
    return checks


def check_chat_tint(player_src: str) -> int:
    checks = 0
    # ── Fond du chat : règle téléphone vérifiée dans l'arbre COMPILÉ ──────────
    # twouichPhoneChatTint() est écrit avec le seuil dp puis réécrit en
    # twouichTvInterface() par use_tv_interface_guard() dans write_player :
    # relire la forme source ne prouve pas que la réécriture a eu lieu. Ici on
    # relit le smali réellement livré à apktool b : garde TV présente, seuil dp
    # unique (celui de twouichTvInterface), polarités du helper, crochets
    # R0()/H0() et boutons Fond/Opacité du chat.
    tint_body = _method_body(player_src, ".method public twouichPhoneChatTint()V")
    if not tint_body:
        fail("contrôle échoué : twouichPhoneChatTint absent du lecteur compilé")
    compiled_guard = (
        "    invoke-direct {p0}, Lcom/s0und/s0undtv/activities/PlayerActivity;"
        "->twouichTvInterface()Z\n"
        "    move-result v2\n"
        "    if-nez v2, :tw_phone_tint_done\n")
    if compiled_guard not in tint_body:
        fail("contrôle échoué : garde TV de twouichPhoneChatTint absente de l'arbre "
             "compilé (twouichTvInterface() puis if-nez v2) — la peau téléphone "
             "s'appliquerait sur un téléviseur 540 dp")
    # La garde doit être le PREMIER test de la méthode (hors commentaires) :
    # aucune lecture de configuration morte (getResources/getConfiguration)
    # avant elle, ni sur TV ni sur téléphone.
    tint_code = [line for line in tint_body.splitlines()
                 if line.strip() and not line.strip().startswith("#")]
    if tint_code[:2] != [".method public twouichPhoneChatTint()V", "    .locals 6"] \
            or tint_code[2:5] != compiled_guard.rstrip("\n").split("\n"):
        fail("contrôle échoué : la garde twouichTvInterface() n'est pas la première "
             "instruction de twouichPhoneChatTint (arbre compilé) — une instruction "
             "morte (getResources/getConfiguration) subsiste avant elle")
    if "smallestScreenWidthDp:I" in tint_body:
        fail("contrôle échoué : seuil dp non réécrit dans twouichPhoneChatTint (arbre compilé)")
    if player_src.count("smallestScreenWidthDp:I") != 1:
        fail("contrôle échoué : le seuil de dp dépasse twouichTvInterface dans l'arbre compilé")
    tv_body = _method_body(player_src, ".method private twouichTvInterface()Z")
    if "smallestScreenWidthDp:I" not in tv_body:
        fail("contrôle échoué : twouichTvInterface absent ou sans seuil dp dans l'arbre compilé")
    checks += 1
    for expected, forbidden in (
        ("    if-eqz v0, :tw_phone_tint_done\n", "    if-nez v0, :tw_phone_tint_done\n"),
        ("    if-eqz v1, :tw_phone_tint_default\n", "    if-nez v1, :tw_phone_tint_default\n"),
    ):
        if expected not in tint_body or forbidden in tint_body:
            fail("contrôle échoué : polarité du helper du fond du chat inversée dans "
                 "l'arbre compilé (E nul et u2 nul doivent sauter en if-eqz)")
    checks += 1
    hook_tail = ("->twouichPhoneChatTint()V\n"
                 "    # [Twouich] peau telephone du fond du chat — fin\n"
                 "    return-void\n")
    for method_sig, expected_calls in ((".method private R0()V", 1),
                                       (".method private H0()V", 2)):
        m_body = _method_body(player_src, method_sig)
        if not m_body:
            fail(f"contrôle échoué : {method_sig} absent du lecteur compilé")
        found_calls = m_body.count(hook_tail)
        if found_calls != expected_calls:
            fail(f"contrôle échoué : {found_calls} crochet(s) twouichPhoneChatTint "
                 f"dans {method_sig} au lieu de {expected_calls} (arbre compilé) — "
                 "le fond du chat y resterait TV ou le crochet serait double")
    for method_sig in (".method public twouichPhoneCycleChatBackground()V",
                       ".method public twouichPhoneCycleChatOpacity()V"):
        b_body = _method_body(player_src, method_sig)
        if not b_body:
            fail(f"contrôle échoué : {method_sig} absent du lecteur compilé")
        if "->twouichPhoneChatTint()V" not in b_body:
            fail(f"contrôle échoué : {method_sig} ne rappelle pas twouichPhoneChatTint")
        if (method_sig.endswith("Opacity()V")
                and not b_body.index("->R0()V") < b_body.index("->twouichPhoneChatTint()V")):
            fail("contrôle échoué : le bouton Opacité doit appeler R0() puis la teinte téléphone")
    checks += 1
    return checks


def check_window_focus_callback(player_src: str) -> int:
    checks = 0
    # Garde-fou : un override d'un callback public de Window.Callback doit rester
    # public. En « protected », le lieur ART rejette la classe entière
    # (IllegalAccessError « implementing interface method is not public ») :
    # PlayerActivity devient introuvable et l'ouverture d'un direct plante
    # l'application (reproduit sur BlueStacks/API 25 le 20/09).
    if ".method protected onWindowFocusChanged(Z)V" in player_src:
        fail("contrôle échoué : onWindowFocusChanged est protected — ART rejetterait PlayerActivity")
    if ".method public onWindowFocusChanged(Z)V" not in player_src:
        fail("contrôle échoué : onWindowFocusChanged public absent de PlayerActivity")
    checks += 2
    return checks


def check_resume_chat_restore(player_src: str) -> int:
    checks = 0
    # L'état du chat est relu au DÉMARRAGE du lecteur : le point d'entrée est
    # onResume, pas le rappel de focus (jamais dispatché sur BlueStacks/API 33,
    # mesuré le 21/09). Le contrôle lit le CORPS de onResume, pas le fichier.
    resume_body = _method_body(player_src, ".method protected onResume()V")
    if not resume_body:
        fail("contrôle échoué : onResume absent de PlayerActivity — état du chat non relu")
    if CHAT_RESTORE_CALL_LINE not in resume_body:
        fail("contrôle échoué : onResume ne relit pas l'état du chat au démarrage")
    if "twouichPhoneStackedLayout()V" not in resume_body:
        fail("contrôle échoué : onResume ne réapplique pas la visibilité du chat phone")
    checks += 1
    return checks


def check_chat_restore_guard(player_src: str) -> int:
    checks = 0
    # Polarité du garde de relecture : la faute qui a coûté une session (le
    # corps ne s'exécutait jamais, sans le moindre journal — 21/09).
    # Le contrôle porte sur la FORME du garde dans la méthode, pas sur un nom
    # d'étiquette : un arbre redécodé depuis un APK déjà greffé (repli
    # `BASELINE_URL`) a perdu nos étiquettes — le compilateur les a remplacées
    # par des `:cond_0`, `:cond_1`, et une comparaison littérale échouait sur un
    # corps pourtant correct.
    restore_body = _method_body(player_src, ".method private twouichChatRestore()V")
    if not restore_body:
        fail("contrôle échoué : twouichChatRestore absent du lecteur")
    # Première INSTRUCTION après la lecture du champ, commentaires, blancs et
    # directives `.line` ignorés : c'est la seule chose qui compte, et elle
    # survit à la fois aux commentaires de notre greffe et à un redécodage.
    guard_at = restore_body.find("twouichChatRestored:Z")
    if guard_at < 0:
        fail("contrôle échoué : garde de la relecture du chat absent — l'état ne serait jamais relu")
    first_insn = ""
    for line in restore_body[guard_at:].splitlines()[1:]:
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or stripped.startswith(".line"):
            continue
        first_insn = stripped
        break
    if not re.match(r"if-(?:eqz|nez) v\d+,", first_insn):
        fail("contrôle échoué : garde de la relecture du chat absent — l'état ne serait jamais relu")
    if not first_insn.startswith("if-nez"):
        fail("contrôle échoué : garde de la relecture du chat à polarité inversée (if-eqz)")
    checks += 1
    return checks


def check_chat_pref_contract(player_src: str) -> int:
    checks = 0
    # Contrat de la persistance : le fichier et la clé sont écrits par
    # twouichChatApply et relus par twouichChatRestore — deux littéraux
    # divergents donneraient un état qui ne survit à rien, sans la moindre
    # erreur à l'exécution. Les deux littéraux doivent donc être présents
    # au moins deux fois (une écriture, une lecture).
    for literal in ('"chat_hidden"', '"twouich"'):
        if player_src.count(literal) < 2:
            fail(f"contrôle échoué : contrat de la préférence du chat incomplet ({literal})")
    checks += 1
    return checks


def check_phone_layout_geometry(player_src: str, phone_layout_text: str) -> int:
    checks = 0
    # Garde-fou : la vidéo 16:9 est calculée depuis la largeur ; sans plafond,
    # le chat reçoit une hauteur négative sur un écran plus large que haut
    # (mesuré le 20/09 : chat à 0 px, disposition inutilisable en paysage).
    layout_declaration = _stacked_layout(player_src)
    for marker in (":twouich_phone_video_fits", ":twouich_phone_room",
                   PHONE_GEO_TAIL):
        if marker not in layout_declaration:
            fail(f"contrôle échoué : géométrie du lecteur téléphone incomplète ({marker!r})")
        checks += 1
    # Rendu d'origine : la video reste en 16:9 pleine largeur, sans minimum de
    # moitie d'ecran ni agrandissement. Le zoom 2x recadrait la moitie des cotes
    # (mesure du 08/11) : on refuse tout retour de ce bloc.
    if ":twouich_phone_video_half" in layout_declaration:
        fail("contrôle échoué : le minimum de moitié d'écran est revenu (rendu cassé)")
    checks += 1
    if 'app:resize_mode="zoom"' in phone_layout_text:
        fail("contrôle échoué : le zoom vidéo est revenu (recadrage latéral)")
    checks += 1
    return checks


def check_phone_geometry_tails(player_src: str) -> int:
    checks = 0
    layout_declaration = _stacked_layout(player_src)
    # Les formes fautives (sans plafond, sans minimum, puis minimum a polarite
    # inversee) sont des prefixes de la forme corrigee : les chercher dans une
    # copie elaguee.
    pruned = layout_declaration.replace(PHONE_GEO_TAIL, "")
    for faulty in (PHONE_GEO_OLD_TAIL, PHONE_GEO_NO_HALF_CLAMPED_TAIL,
                   PHONE_GEO_HALF_CLAMPED_TAIL, PHONE_GEO_HALF_TAIL,
                   PHONE_GEO_HALF_USABLE_CLAMPED_TAIL,
                   PHONE_GEO_HALF_LT_CLAMPED_TAIL):
        if faulty in pruned:
            fail("contrôle échoué : une géométrie fautive du lecteur est revenue")
        checks += 1
    # Polarité des deux tests de place : c'est la faute qui a coûté le plus cher
    # à ce projet (JOURNAL.md, « Lecteur téléphone : rendu, PiP et veille »),
    # et elle se relit ici en une ligne.
    for expected, what in (
        ("    if-lt v10, v7, :twouich_phone_video_fits",
         "le plafond vidéo doit être sauté quand la vidéo tient"),
        ("    if-ge v7, v3, :twouich_phone_room",
         "l'empilement doit se faire quand le chat a un tiers de l'écran"),
    ):
        if expected not in layout_declaration:
            fail(f"contrôle échoué : {what}")
        checks += 1
    return checks


def check_phone_layout_labels(player_src: str) -> int:
    checks = 0
    layout_declaration = _stacked_layout(player_src)
    # Un label en double fait échouer apktool tard, sur un message qui ne dit pas
    # quelle méthode est en cause : on le refuse ici, à la source.
    # La forme de réparations anciennes peut rester plus d'une fois dans un arbre
    # déjà patché; ce qui doit être unique est la déclaration réellement livrée.
    # L'extraction s'arrête à .end method, à la fois source et invariant de l'APK.
    for label in (":twouich_phone_video_fits", ":twouich_phone_room"):
        declaration_count = sum(
            1 for line in layout_declaration.splitlines() if line.strip() == label
        )
        if declaration_count != 1:
            fail(f"contrôle échoué : déclaration du label {label} attendue 1 fois, "
                 f"trouvée {declaration_count}")
        checks += 1
    return checks


def check_pip_overrides(player_src: str) -> int:
    checks = 0
    # Garde-fou : l'entrée/sortie d'incrustation doit avoir ses propres overrides
    # publics, et l'activité doit continuer d'appliquer sa disposition quand elle
    # est redimensionnée (rotation, incrustation) sans être recréée.
    for signature in (
        ".method public onPictureInPictureModeChanged(ZLandroid/content/res/Configuration;)V",
        ".method public onConfigurationChanged(Landroid/content/res/Configuration;)V",
        ".method public twouichPhonePip(Landroid/view/View;)V",
    ):
        if signature not in player_src:
            fail(f"contrôle échoué : {signature} absent de PlayerActivity")
        checks += 1
    for weak in (".method protected onPictureInPictureModeChanged",
                 ".method private onPictureInPictureModeChanged",
                 ".method protected onConfigurationChanged",
                 ".method private onConfigurationChanged"):
        if weak in player_src:
            fail(f"contrôle échoué : {weak} — ART rejetterait PlayerActivity")
        checks += 1
    return checks


def check_pip_guard(player_src: str) -> int:
    checks = 0
    # Garde-fou : pendant l'incrustation, la disposition téléphone ne doit PLUS
    # s'appliquer. Le rappel PiP masque chat et saisie ; une réapplication
    # tardive (perte de focus du passage en PiP, changement de configuration)
    # remet la barre « Envoyer un message » par-dessus la vidéo — défaut mesuré
    # le 20/09 sur le téléphone, dans la fenêtre d'incrustation elle-même.
    pip_field = ".field private twouichPipActive:Z"
    pip_read = ("iget-boolean v11, p0, Lcom/s0und/s0undtv/activities/"
                "PlayerActivity;->twouichPipActive:Z")
    pip_write = PHONE_PIP_STATE_NEEDLE
    if pip_field not in player_src:
        fail("contrôle échoué : champ d'état d'incrustation absent de PlayerActivity")
    if pip_read not in player_src or "if-eqz v11, :twouich_phone_layout_ok" not in player_src:
        fail("contrôle échoué : garde d'incrustation absent de twouichPhoneStackedLayout")
    if "if-nez v11, :twouich_phone_layout_ok" in player_src:
        fail("contrôle échoué : garde d'incrustation inversé (if-nez) — "
             "l'empilement s'appliquerait exactement pendant l'incrustation")
    if pip_write not in player_src:
        fail("contrôle échoué : l'état d'incrustation n'est pas écrit par le rappel")
    # Le garde de twouichPhoneView a été écrit à l'envers : il rendait null dès
    # que l'identifiant était trouvé, donc le rappel PiP sortait aussitôt.
    # Contrôle de forme (le nom d'étiquette ne survit pas à un redécodage).
    view_body = _method_body(player_src, ".method private twouichPhoneView(")
    if not view_body:
        fail("contrôle échoué : twouichPhoneView absent du lecteur")
    view_guard = re.search(
        r"twouichPhoneId\([^)]*\)I\s+move-result v(\d+)\s+(if-eqz|if-nez) v\1,",
        view_body,
    )
    if not view_guard:
        fail("contrôle échoué : garde d'identifiant absent de twouichPhoneView")
    if view_guard.group(2) != "if-eqz":
        fail("contrôle échoué : twouichPhoneView est inversé — le rappel PiP "
             "sortirait sans rien masquer")
    checks += 5
    return checks


def check_pip_order(player_src: str) -> int:
    checks = 0
    # Ordre : le garde précède la mise en place de l'empilement, et l'écriture de
    # l'état précède la restauration appelée à la sortie d'incrustation.
    pip_write = PHONE_PIP_STATE_NEEDLE
    stacked_at = player_src.find(".method private twouichPhoneStackedLayout()V")
    guard_at = player_src.find("if-eqz v11, :twouich_phone_layout_ok", stacked_at)
    exo_at = player_src.find('const-string v1, "ExoPlayer"', stacked_at)
    pip_at = player_src.find(".method public onPictureInPictureModeChanged")
    write_at = player_src.find(pip_write)
    # Ancre de la restauration : la TRACE qu'elle écrit, pas le nom d'étiquette
    # (un arbre redécodé a perdu nos `:restore_pip_layout` au profit de
    # `:cond_N` — le littéral de journal, lui, survit à tout redécodage).
    restore_at = player_src.find(
        "picture-in-picture : disposition empilee restauree", pip_at
    )
    if not (stacked_at != -1 and guard_at != -1 and exo_at != -1 and guard_at < exo_at):
        fail("contrôle échoué : le garde d'incrustation arrive après la mise en "
             "place de l'empilement")
    if not (pip_at != -1 and write_at != -1 and restore_at != -1 and pip_at < write_at < restore_at):
        fail("contrôle échoué : l'état d'incrustation est écrit trop tard — "
             "la sortie d'incrustation ne restaurerait pas l'empilement")
    checks += 2
    return checks


def check_state_fields_instance(player_src: str) -> int:
    checks = 0
    # Garde-fou : nos champs d'état sont des champs D'INSTANCE — tout accès
    # statique (sget-boolean/sput-boolean) compile puis lève une
    # IncompatibleClassChangeError au premier tap (crash mesuré sur
    # BlueStacks le 21/09 : twouichChatHidden lu par sget dans le toggle).
    for opcode in ("sget-boolean", "sput-boolean"):
        for field in ("twouichPipActive", "twouichChatHidden"):
            bad = re.compile(
                rf"{opcode}\s+\w+,\s*Lcom/s0und/s0undtv/activities/PlayerActivity;->{field}:Z")
            if bad.search(player_src):
                fail(f"contrôle échoué : {field} accédé en statique ({opcode}) — "
                     "c'est un champ d'instance, ART lèvera IncompatibleClassChangeError")
            checks += 1
    return checks


def check_grid_tap_hook(decoded: pathlib.Path) -> int:
    checks = 0
    # Garde-fou : le tap → clic doit être branché AVANT la logique d'origine de
    # BaseGridView, sinon la grille consomme le premier appui et la carte reste
    # activable au seul second appui (le défaut constaté au doigt).
    grid_src = find_base_grid(decoded).read_text(encoding="utf-8")
    # Le nom d'étiquette ne survit pas à un redécodage : le contrôle porte donc
    # sur la position RÉELLE du crochet — première instruction de la méthode.
    grid_body_match = re.search(
        r"\.method public dispatchTouchEvent\(Landroid/view/MotionEvent;\)Z\s*"
        r"\.locals \d+\s*(.*?)\.end method",
        grid_src, re.S,
    )
    if not grid_body_match:
        fail("contrôle échoué : dispatchTouchEvent absent de BaseGridView")
    grid_body = grid_body_match.group(1)
    # `\s*` du motif a consommé l'indentation de tête : on compare instruction
    # nue à instruction nue, jamais l'indentation.
    hook_line = TAP_HOOK_CALL.strip()
    if hook_line not in grid_body:
        fail("contrôle échoué : tap → clic absent de BaseGridView.dispatchTouchEvent")
    grid_first = next(
        (line.strip() for line in grid_body.splitlines()
         if line.strip() and not line.strip().startswith("#")
         and not line.strip().startswith(".line")),
        "",
    )
    if grid_first != hook_line:
        fail("contrôle échoué : le tap → clic est branché après la logique d'origine "
             "— la grille consommerait le premier appui")
    if grid_src.index(TAP_HOOK_CALL) > grid_src.index("iget-object v0, p0, Landroidx/leanback/widget/e;->g1"):
        fail("contrôle échoué : tap → clic branché après la logique de la grille")
    checks += 2
    return checks


def check_manifest_orientation(decoded: pathlib.Path) -> int:
    """Aucune activite forcee en sensorLandscape ; multi-orientation fullSensor presente."""
    checks = 0
    manifest_path = decoded / "AndroidManifest.xml"
    manifest_text = manifest_path.read_text(encoding="utf-8")
    if "android:screenOrientation=\"sensorLandscape\"" in manifest_text:
        fail("contrôle échoué : une activité reste forcée en sensorLandscape")
    if "android:screenOrientation=\"fullSensor\"" not in manifest_text:
        fail("contrôle échoué : aucune activité multi-orientation fullSensor")
    checks += 1
    return checks


def check_manifest_features(decoded: pathlib.Path) -> int:
    """Chaque uses-feature porte android:required="false" (une vérification par ligne)."""
    checks = 0
    manifest_path = decoded / "AndroidManifest.xml"
    feature_lines = [line for line in manifest_path.read_text(encoding="utf-8").splitlines()
                     if "<uses-feature" in line]
    if not feature_lines or any('android:required="false"' not in line for line in feature_lines):
        fail("contrôle échoué : chaque uses-feature doit porter android:required=\"false\"")
    checks += len(feature_lines)
    return checks


def check_brand(decoded: pathlib.Path, here: pathlib.Path) -> int:
    """Assets de marque copies dans l'arbre (identite visuelle) ; rend leur nombre."""
    return check_brand_assets(decoded, here)


def check_dead_red(decoded: pathlib.Path) -> int:
    """Aucun visuel de l'arbre ne porte plus le rouge S0und (1 verification)."""
    checks = 0
    logos = scan_dead_red(decoded)
    if logos:
        fail("le rouge de S0und subsiste sur : " + ", ".join(logos))
    checks += 1
    return checks


def stamp_greffes(decoded: pathlib.Path) -> None:
    # ── Empreinte des greffes (cf. STAMP_SUFFIX) ──────────────────────────────
    # Écrite seulement après des contrôles verts : un arbre estampillé est un
    # arbre dont les greffes sont celles de ce patch.py.
    stamp_now = telephone.GREFFE_FINGERPRINT
    if not stamp_now:
        fail("empreinte des greffes absente : le lecteur n'a pas été greffé par ce patch")
    stamp_file = decoded.with_name(decoded.name + STAMP_SUFFIX)
    if stamp_file.is_file():
        stamp_seen = stamp_file.read_text(encoding="utf-8").strip()
        if stamp_seen and stamp_seen != stamp_now:
            fail("arbre décodé périmé : les greffes du lecteur ont changé depuis son "
                 "patchage, et un arbre réutilisé garde l'ancien texte "
                 "(désassembler à neuf : rm -rf " + str(decoded) + ")")
    stamp_file.write_text(stamp_now + "\n", encoding="utf-8")


def _check_registre() -> None:
    """Chaque controle `check_*` de ce module est appele par verify() (0 verification).

    Sans ce garde-fou, un controle ajoute mais oublie dans verify() ferait
    baisser le compte du build sans autre bruit qu'un nombre plus petit. Les
    appels sont lus dans l'AST de verify() : une mention en commentaire ou en
    docstring ne compte pas.
    """
    arbre = ast.parse(textwrap.dedent(inspect.getsource(verify)))
    appeles = {
        n.func.id for n in ast.walk(arbre)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
    }
    orphelins = sorted(
        nom for nom, obj in globals().items()
        if nom.startswith("check_") and inspect.isfunction(obj)
        and getattr(obj, "__module__", "") == __name__
        and nom not in appeles
    )
    if orphelins:
        fail("contrôle échoué : controle(s) defini(s) dans controles.py mais pas "
             "appele(s) par verify() : " + ", ".join(orphelins))


def verify(decoded: pathlib.Path, here: pathlib.Path,
           brand: dict[str, str], args) -> int:
    """Rejoue tous les controles de l'arbre et rend le nombre de verifications.

    Enchaine les controles nommes `check_*` ci-dessus : chacun rend le nombre
    de verifications qu'il ajoute et echoue (`fail`) a la premiere regression.
    L'ordre garde les messages d'echec dans l'ordre historique du build.
    """
    print("[5/5] Contrôles")
    _check_registre()
    player_src = _read(decoded, _PLAYER_SMALI)
    phone_layout_text = _read(decoded, _PLAYER_LAYOUT)
    checks = 0
    checks += check_needles(decoded, brand)
    checks += check_app_info(decoded, args)
    checks += check_chat_toggle_removed(phone_layout_text)
    checks += check_setvisibility_registers(player_src)
    checks += check_chat_tint(player_src)
    checks += check_window_focus_callback(player_src)
    checks += check_resume_chat_restore(player_src)
    checks += check_chat_restore_guard(player_src)
    checks += check_chat_pref_contract(player_src)
    checks += check_phone_layout_geometry(player_src, phone_layout_text)
    checks += check_phone_geometry_tails(player_src)
    checks += check_phone_layout_labels(player_src)
    checks += check_pip_overrides(player_src)
    checks += check_pip_guard(player_src)
    checks += check_pip_order(player_src)
    checks += check_state_fields_instance(player_src)
    checks += check_grid_tap_hook(decoded)
    checks += check_manifest_orientation(decoded)
    checks += check_manifest_features(decoded)
    assets = check_brand(decoded, here)
    checks += assets
    checks += check_dead_red(decoded)
    stamp_greffes(decoded)
    log(f"{checks} contrôles OK ({assets} assets de marque + 1 balayage du rouge)")
    return checks
