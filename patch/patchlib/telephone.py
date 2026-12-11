"""Etape telephone : lecteur empile 16:9, chat, retour et clavier, PiP,
cartes, navigation tactile et ecran de chaine. L'empreinte des greffes
vit ici : elle est ecrite par patch_smartphone_ux et lue par les controles."""

from __future__ import annotations

import hashlib
import pathlib
import re
import shutil

from patchlib.constants import *
from patchlib.common import *

from patchlib.greffon import install_early_channel_capture

# Etat mutable : ecrit par patch_smartphone_ux, lu par controles.verifier.
GREFFE_FINGERPRINT = ""

def _patch_screen_off_stop(text: str) -> tuple[str, bool]:
    """Maintient la lecture a l'ecran eteint et au retour au bureau.

    Le garde enveloppe TOUT le demontage d'onStop() (w2/R1/x2/R1/o3) : la mesure
    du 21/09 a montre que proteger le seul o3() laissait le demontage couper le
    decodeur video et l'AudioTrack a la seconde de l'extinction. Le demontage
    n'a lieu que sur RETOUR/fin ou recreation pour changement de configuration.
    `invoke-super` reste appele dans tous les cas.
    """
    match = re.search(r"(?ms)^[.]method protected onStop[(][)]V.*?^[.]end method", text)
    if match is None:
        fail("onStop() introuvable dans PlayerActivity.smali (veille)")
    body = match.group(0)
    # Arbre deja patche : on remet le corps d'origine avant de reposer le garde.
    if PHONE_SCREEN_OFF_LEGACY in body:
        body = body.replace(PHONE_SCREEN_OFF_LEGACY, PHONE_SCREEN_OFF_O3, 1)
    for injected in (PHONE_SCREEN_OFF_PREVIOUS_GUARD,
                     PHONE_SCREEN_OFF_INVERTED_GUARD,
                     PHONE_SCREEN_OFF_GUARD,
                     PHONE_SCREEN_OFF_PREVIOUS_KEPT,
                     PHONE_SCREEN_OFF_KEPT,
                     PHONE_SCREEN_OFF_GOTO):
        if injected in body:
            body = body.replace(injected, "", 1)
    label = PHONE_SCREEN_OFF_DONE + PHONE_SCREEN_OFF_NL
    if label in body:
        body = body.replace(label, "", 1)
    anchor = body.find(PHONE_SCREEN_OFF_ANCHOR)
    if anchor < 0:
        fail("demontage (w2/R1) introuvable dans onStop() (veille)")
    super_call = body.find(PHONE_SCREEN_OFF_SUPER)
    if super_call < 0 or super_call < anchor:
        fail("invoke-super onStop() introuvable apres le demontage (veille)")
    new_body = (body[:anchor]
                + PHONE_SCREEN_OFF_GUARD
                # Idempotence du garde : sans cette normalisation, chaque repassage
                # laissait UNE ligne vide de plus avant `goto` (mesure du 05/10 :
                # `work/decoded` != `work/decoded` reapplique, +1 octet par build,
                # et `new_body != body` meme sans changement reel — donc
                # `work/decoded` derivait a chaque build). Le smali ignore les
                # lignes vides ; on les supprime donc avant de reinserer, ce qui
                # rend le second passage un vrai no-op.
                + body[anchor:super_call].rstrip(PHONE_SCREEN_OFF_NL)
                + PHONE_SCREEN_OFF_NL
                + PHONE_SCREEN_OFF_GOTO + PHONE_SCREEN_OFF_NL
                + PHONE_SCREEN_OFF_KEPT
                + PHONE_SCREEN_OFF_DONE + PHONE_SCREEN_OFF_NL
                + body[super_call:])
    if new_body == body:
        return text, False
    return text[:match.start()] + new_body + text[match.end():], True

def _patch_phone_k3(text: str) -> tuple[str, bool]:
    """Sur telephone, k3(Z) ne masque plus la barre de saisie.

    Mesure du 25/10 sur BlueStacks : RETOUR n'appelle jamais `onKeyDown` (aucune
    de nos traces n'apparait), mais la barre passe quand meme a GONE — c'est
    cette bascule-ci qui la retire, depuis un chemin qu'il reste a nommer.
    """
    match = re.search(r"(?ms)^" + re.escape(PHONE_K3_SIGNATURE) + r".*?^[.]end method",
                      text)
    if match is None:
        fail("k3(Z) introuvable dans PlayerActivity.smali (barre de saisie)")
    body = match.group(0)
    if PHONE_K3_KEPT in body:
        return text, False
    if PHONE_K3_HIDE_ANCHOR not in body:
        fail("branche de masquage de k3(Z) introuvable")
    if body.count(PHONE_K3_SET_GONE) != 1:
        fail("setVisibility(GONE) de k3(Z) absent ou ambigu")
    new_body = body.replace(PHONE_K3_HIDE_ANCHOR, PHONE_K3_HIDE_NEW, 1)
    new_body = new_body.replace(PHONE_K3_SET_GONE,
                                PHONE_K3_SET_GONE + chr(10) + PHONE_K3_KEPT, 1)
    if PHONE_K3_TRACE not in new_body and PHONE_K3_HEAD in new_body:
        new_body = new_body.replace(PHONE_K3_HEAD, PHONE_K3_HEAD + PHONE_K3_TRACE, 1)
    if new_body == body:
        return text, False
    return text[:match.start()] + new_body + text[match.end():], True

def _patch_phone_back(text: str) -> tuple[str, bool]:
    """RETOUR telephone : la barre de saisie ne disparait plus (cf. PHONE_BACK_*).

    Sur TV, le corps d'origine est laisse strictement en place : le champ n'y
    apparait qu'a la demande, et RETOUR doit continuer a le refermer.
    """
    match = re.search(
        r"(?ms)^[.]method public onKeyDown[(]ILandroid/view/KeyEvent;[)]Z.*?^[.]end method",
        text,
    )
    if match is None:
        fail("onKeyDown() introuvable dans PlayerActivity.smali (RETOUR telephone)")
    body = match.group(0)
    if "twouichPhoneBack()Z" in body:
        return text, False
    if PHONE_BACK_TV_OLD not in body:
        fail("branche RETOUR de onKeyDown() introuvable (RETOUR telephone)")
    if PHONE_BACK_CHAIN not in body:
        fail("suite de onKeyDown() introuvable (RETOUR telephone)")
    new_body = body.replace(PHONE_BACK_TV_OLD, PHONE_BACK_TV_NEW, 1)
    new_body = new_body.replace(PHONE_BACK_CHAIN, PHONE_BACK_PHONE + PHONE_BACK_CHAIN, 1)
    if new_body == body:
        return text, False
    return text[:match.start()] + new_body + text[match.end():], True

def _patch_chat_key_listener(text: str) -> tuple[str, bool]:
    """RETOUR sur le champ focalise : rendu a onKeyDown sur telephone (cf. PHONE_KEY_*).

    Sur TV, le corps d'origine est laisse strictement en place : le champ n'y
    apparait qu'a la demande, et RETOUR doit continuer a le refermer.
    """
    match = re.search(
        r"(?ms)^[.]method public static synthetic p0[(]"
        r"Lcom/s0und/s0undtv/activities/PlayerActivity;Landroid/view/View;"
        r"ILandroid/view/KeyEvent;[)]Z.*?^[.]end method",
        text,
    )
    if match is None:
        fail("listener de saisie p0() introuvable (RETOUR sur le champ)")
    body = match.group(0)
    if ":twouich_key_phone" in body:
        return text, False
    if PHONE_KEY_TV_OLD not in body:
        fail("branche RETOUR du listener de saisie introuvable")
    new_body = body.replace(PHONE_KEY_TV_OLD, PHONE_KEY_TV_NEW, 1)
    # Le retour telephone se pose en fin de methode : aucun chemin n'y tombe,
    # seule la branche gardee le rejoint.
    tail = new_body.rindex(".end method")
    new_body = new_body[:tail] + PHONE_KEY_PHONE + new_body[tail:]
    if new_body == body:
        return text, False
    return text[:match.start()] + new_body + text[match.end():], True

def use_tv_interface_guard(text: str) -> tuple[str, int]:
    """Ramene les gardes d'interface au test de mode TV (twouichTvInterface).

    Quatre endroits lisaient le seuil de dp seul : l'empilement du lecteur, le
    repli du chat, l'incrustation et l'etat des en-tetes. Mesure du 21/09 sur la
    Freebox : un televiseur 1080p en 320 dpi declare 540 dp, donc la disposition
    telephone s'appliquait a la TV. Les quatre passent maintenant par la methode
    dediee — une seule source de verite, verifiee par l'invariant ci-dessous.
    """
    rows = text.split(TV_NL)
    out: list[str] = []
    changed = 0
    index = 0
    while index < len(rows):
        row = rows[index]
        if row.startswith("    iget ") and "smallestScreenWidthDp:I" in row:
            k = index + 1
            guard = [row]
            while (k < len(rows) and k - index <= 4
                   and (rows[k].strip() == "" or not rows[k].strip().startswith("if-"))):
                guard.append(rows[k])
                k += 1
            body = TV_NL.join(guard)
            if (k < len(rows) and rows[k].strip().startswith("if-ge ")
                    and "0x258" in body):
                label = rows[k].strip().split(",")[-1].strip()
                # Les deux labels internes de twouichTvInterface sont exclus :
                # sans cela, une seconde execution reecrirait le test de la
                # methode en un appel a elle-meme (recursion sans fin).
                if label not in (":twouich_tv_by_mode", ":twouich_phone_interface"):
                    out.extend(TV_INTERFACE_ROWS)
                    # Polarite : la garde d'origine sautait quand on etait sur un
                    # grand ecran (`if-ge dp, 600`) ; l'appel rend VRAI sur une
                    # TV, donc c'est `if-nez` qui saute au meme endroit. Un
                    # `if-eqz` y executait la disposition telephone SUR la TV
                    # (mesure du 21/09 sur la Freebox).
                    out.append("    if-nez v2, " + label)
                    changed += 1
                    index = k + 1
                    continue
        out.append(row)
        index += 1
    return TV_NL.join(out), changed

def _patch_playback_calls(text: str) -> tuple[str, int]:
    """Branche le service de premier plan sur la vie du lecteur (demarrage/arret).

    Sans appel, la classe est dans le dex mais rien ne la demarre : la veille
    garde son defaut mesure le 21/09 (sockets TCP detruits, flux mort en 10 s).
    """
    changed = 0
    if "PlayerKeepAlive;->startIfPhone" not in text:
        if PHONE_SERVICE_START_ANCHOR in text:
            text = text.replace(PHONE_SERVICE_START_ANCHOR, PHONE_SERVICE_START_CALL, 1)
            changed += 1
        else:
            fail("appel twouichChatRestore() introuvable dans onResume() (veille)")
    if "PlayerKeepAlive;->stop(" not in text:
        if PHONE_SERVICE_STOP_ANCHOR in text:
            text = text.replace(PHONE_SERVICE_STOP_ANCHOR, PHONE_SERVICE_STOP_CALL, 1)
            changed += 1
        else:
            fail("invoke-super onDestroy() introuvable dans PlayerActivity (veille)")
    return text, changed

def _normalize_phone_on_resume(text: str) -> tuple[str, bool]:
    """Canonicalise the Twouich calls inside PlayerActivity.onResume()."""
    pattern = re.compile(r"(?ms)^[.]method [^\n]*\bonResume\(\)V\n.*?^[.]end method$")
    methods = list(pattern.finditer(text))
    if len(methods) != 1:
        fail("onResume introuvable (ou ambigu) dans PlayerActivity — état du chat impossible à relire")
    match = methods[0]
    method = match.group(0)
    if method.count(PHONE_CHAT_RESUME_ANCHOR) != 1:
        fail("invoke-super onResume introuvable (ou ambigu) dans PlayerActivity")

    managed_calls = (
        "->twouichChatRestore()V",
        "->startIfPhone(Landroid/app/Activity;)V",
        "->twouichPhoneStackedLayout()V",
    )
    lines = method.splitlines(keepends=True)
    lines = [
        line for line in lines
        if not (line.lstrip().startswith("invoke-")
                and any(call in line for call in managed_calls))
    ]
    anchor_index = next(i for i, line in enumerate(lines)
                        if line == PHONE_CHAT_RESUME_ANCHOR)
    while anchor_index + 1 < len(lines) and not lines[anchor_index + 1].strip():
        del lines[anchor_index + 1]
    canonical = "".join(lines).replace(
        PHONE_CHAT_RESUME_ANCHOR, PHONE_CHAT_RESUME_CALL, 1
    )
    if any(canonical.count(call) != 1 for call in managed_calls):
        fail("onResume ne peut pas être ramené à une séquence phone unique")
    if not (canonical.index(managed_calls[0])
            < canonical.index(managed_calls[1])
            < canonical.index(managed_calls[2])):
        fail("ordre invalide dans la séquence téléphone de onResume")
    return text[:match.start()] + canonical + text[match.end():], canonical != method

def patch_smartphone_features(decoded: pathlib.Path) -> int:
    """Rend les capacités matérielles optionnelles pour les catalogues smartphone.

    Seul l'attribut android:required des lignes uses-feature est touché : les noms,
    permissions, activités et tous les autres attributs du manifeste restent
    inchangés. Une ligne sans attribut required reçoit explicitement false, car
    l'absence vaut true côté Android.
    """
    manifest = decoded / "AndroidManifest.xml"
    text = manifest.read_text(encoding="utf-8")
    lines = text.splitlines(keepends=True)
    feature_count = 0
    rewritten = []
    line_re = re.compile(r"^(?P<prefix>\s*<uses-feature\b)(?P<body>.*?)(?P<close>/?>)(?P<eol>\r?\n)?$")
    for line in lines:
        match = line_re.match(line)
        if match is None:
            rewritten.append(line)
            continue
        feature_count += 1
        body = match.group("body")
        if re.search(r'\bandroid:required="[^\"]*"', body):
            body = re.sub(r'android:required="[^\"]*"', 'android:required="false"', body, count=1)
        else:
            body = body + ' android:required="false"'
        rewritten.append(match.group("prefix") + body + match.group("close") + (match.group("eol") or ""))
    if feature_count == 0:
        fail("aucune ligne uses-feature dans AndroidManifest.xml — cible smartphone absente")
    new_text = "".join(rewritten)
    if new_text != text:
        manifest.write_text(new_text, encoding="utf-8")
        log(f"smartphone : {feature_count} uses-feature rendues optionnelles")
    else:
        log(f"déjà appliqué : {feature_count} uses-feature sont optionnelles")
    return feature_count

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

def patch_smartphone_ux(decoded: pathlib.Path, here: pathlib.Path) -> None:
    """Installe une variante tactile du lecteur sans dégrader l'interface TV.

    Android sélectionne `layout/` sur téléphone et `layout-sw600dp/` sur les
    grands écrans. On conserve donc l'original dans le qualifier TV, puis on
    rend le chat du layout téléphone large et ancré en bas : il devient visible
    sans le geste de balayage découvert lors de l'observation du 19/09.
    """

    # Les bulles upstream ont un fond noir semi-transparent. L'item déclaré

    # android:textColor=@color/black reçoit en réalité des spans colorés par le
    # formateur; cette valeur de base reste néanmoins illisible pour les parties
    # non stylées. Garde les trois qualifiers TV d'origine et force une base
    # blanche sur les seules deux variantes téléphone.
    for filename in ("chat_message_vertical.xml", "chat_message_horizontal.xml"):
        tv_source = here / "res-tv" / filename
        phone_target = decoded / "res" / "layout" / filename
        if not tv_source.is_file() or not phone_target.is_file():
            fail(f"layout de message chat absent : {tv_source} / {phone_target}")
        original = tv_source.read_text(encoding="utf-8").replace(chr(13) + chr(10), chr(10))
        if 'android:textColor="@color/black"' not in original:
            fail(f"couleur chat TV upstream absente : {tv_source}")
        for qualifier in ("layout-television", "layout-sw600dp", "layout-sw540dp"):
            tv_target = decoded / "res" / qualifier / filename
            tv_target.parent.mkdir(parents=True, exist_ok=True)
            if not tv_target.is_file() or tv_target.read_bytes() != tv_source.read_bytes():
                shutil.copy2(tv_source, tv_target)
                log(f"chat TV restauré : res/{qualifier}/{filename}")
            if tv_target.read_bytes() != tv_source.read_bytes():
                fail(f"couleur chat TV non conforme : {tv_target}")

        phone_text = phone_target.read_text(encoding="utf-8").replace(chr(13) + chr(10), chr(10))
        if 'android:textColor="@color/black"' in phone_text:
            phone_text = phone_text.replace(
                'android:textColor="@color/black"', 'android:textColor="@color/white"', 1
            )
            phone_target.write_text(phone_text, encoding="utf-8", newline=chr(10))
            log(f"smartphone : texte contrasté dans {filename}")
        elif 'android:textColor="@color/white"' not in phone_text:
            fail(f"couleur de texte chat introuvable : {phone_target}")


    print("[1d/5] UX smartphone (orientation multi-capteur + chat tactile visible)")
    manifest = decoded / "AndroidManifest.xml"
    text = manifest.read_text(encoding="utf-8")
    if "android:screenOrientation=\"sensorLandscape\"" in text:
        text = text.replace(
            'android:screenOrientation="sensorLandscape"',
            'android:screenOrientation="fullSensor"',
        )
        manifest.write_text(text, encoding="utf-8")
        log("smartphone : orientations sensorLandscape → fullSensor")
    elif "android:screenOrientation=\"fullSensor\"" in text:
        log("déjà appliqué : manifeste multi-orientation")
    else:
        fail("aucune orientation sensorLandscape/fullSensor dans AndroidManifest.xml")

    phone = decoded / "res/layout/activity_player.xml"
    if not phone.is_file():
        fail(f"layout lecteur absent : {phone}")
    install_tv_layout(decoded, here, "activity_player.xml")

    source = phone.read_text(encoding="utf-8")
    # Cadre vidéo : on garde le mode « fit » d'origine (letterbox, image
    # entière, aucun recadrage). Le minimum de moitié d'écran du 07/11 imposait
    # `resize_mode="zoom"`, qui agrandissait l'image ~2x et rognait la moitié
    # des côtés (mesure du 08/11) : on retire l'attribut d'un arbre déjà patché.
    zoom_removed = False
    if 'app:resize_mode="zoom"' in source:
        source = source.replace(' app:resize_mode="zoom"', "", 1)
        zoom_removed = True
        log("smartphone : vidéo revenue au mode fit (sans recadrage)")
    marker = 'android:id="@id/ChatRecycleView"'
    if marker not in source:
        fail("ChatRecycleView absent du layout lecteur")
    # Ne touche que le premier chat (le chat principal) ; le multiview conserve
    # ses dimensions upstream et reste disponible sur les grands écrans.
    match = re.search(r"<com\.s0und\.s0undtv\.chat\.ChatRecyclerView\b(?P<body>[^>]*)/>", source)
    if match is None:
        fail("élément ChatRecycleView introuvable dans activity_player.xml")
    body = match.group("body")
    body = re.sub(r'android:layout_width="[^"]*"',
                  'android:layout_width="match_parent"', body, count=1)
    body = re.sub(r'android:layout_height="[^"]*"',
                  'android:layout_height="@dimen/twouich_phone_chat_height"', body, count=1)
    if 'android:layout_alignParentBottom=' not in body:
        body += ' android:layout_alignParentBottom="true"'
    if 'android:layout_alignParentStart=' not in body:
        body += ' android:layout_alignParentStart="true"'
    rewritten = source[:match.start("body")] + body + source[match.end("body"):]
    send_new = ('<include android:id="@id/SendMessageWindow" android:visibility="visible"'
                ' android:layout_width="match_parent" android:layout_height="wrap_content"'
                ' android:layout_alignParentBottom="true"'
                ' android:layout_marginBottom="@dimen/twouich_phone_chat_height"'
                ' android:layout_alignParentStart="true"'
                ' layout="@layout/include_send_chat_message_window_phone" />')
    send_pattern = r'<include\s+[^>]*android:id="@id/SendMessageWindow"[^>]*/>'
    rewritten, send_count = re.subn(send_pattern, send_new, rewritten, count=1)
    if send_count != 1:
        fail("SendMessageWindow absent du layout lecteur smartphone")
    if rewritten != source:
        phone.write_text(rewritten, encoding="utf-8")
        log("smartphone : chat principal large, visible et ancré en bas")
        log("smartphone : champ de saisie affiché au-dessus du chat")
    elif zoom_removed:
        # Le chat était déjà au bon format : seule la sortie du zoom change.
        # Sans cette écriture, la suppression restait en mémoire (mesure du
        # 09/11 : le log annonçait le retour au fit, le fichier gardait zoom).
        phone.write_text(rewritten, encoding="utf-8")
    else:
        log("déjà appliqué : layout lecteur smartphone")

    phone_layout_source = here / "res" / "layout" / "include_send_chat_message_window_phone.xml"
    phone_layout = decoded / "res" / "layout" / "include_send_chat_message_window_phone.xml"
    if not phone_layout_source.is_file():
        fail(f"layout téléphone de saisie absent : {phone_layout_source}")
    phone_layout.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(phone_layout_source, phone_layout)
    send_drawable_source = here / "res" / "drawable" / "twouich_ic_send.xml"
    send_drawable = decoded / "res" / "drawable" / "twouich_ic_send.xml"
    if not send_drawable_source.is_file():
        fail(f"icône Envoyer absente : {send_drawable_source}")
    shutil.copy2(send_drawable_source, send_drawable)
    # Veille de disposition (rotation + clavier) : classe annexe copiée comme
    # PhoneLoginOnClick, référencée par l'épilogue de twouichPhoneStackedLayout.
    watch_source = (here / "smali" / "com" / "twouich" / "phone"
                    / "PhoneLayoutWatch.smali")
    if not watch_source.is_file():
        fail(f"veille de disposition absente : {watch_source}")
    watch = (decoded / "smali_classes2" / "com" / "twouich" / "phone"
             / "PhoneLayoutWatch.smali")
    watch.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(watch_source, watch)
    log("copié : PhoneLayoutWatch.smali")

    player_smali = decoded / "smali/com/s0und/s0undtv/activities/PlayerActivity.smali"
    if not player_smali.is_file():
        fail(f"activité lecteur absente : {player_smali}")
    player_source = player_smali.read_text(encoding="utf-8").replace("\r\n", "\n")
    send_method = """
.method public twouichPhoneSendChatMessage(Landroid/view/View;)V
    .locals 3
    iget-object v0, p0, Lcom/s0und/s0undtv/activities/PlayerActivity;->U:Landroid/widget/EditText;
    if-eqz v0, :twouich_chat_send_done
    invoke-virtual {v0}, Landroid/widget/EditText;->getText()Landroid/text/Editable;
    move-result-object v1
    invoke-virtual {v1}, Ljava/lang/Object;->toString()Ljava/lang/String;
    move-result-object v1
    invoke-virtual {v1}, Ljava/lang/String;->isEmpty()Z
    move-result v2
    if-nez v2, :twouich_chat_send_done
    # Même callback asynchrone que PlayerActivity.p0 (touche clavier actionSend).
    new-instance v2, Ly6/i0;
    invoke-direct {v2, p0, v1}, Ly6/i0;-><init>(Lcom/s0und/s0undtv/activities/PlayerActivity;Ljava/lang/String;)V
    invoke-static {v2}, Lx1/a;->a(Lx1/a$c;)V
    :twouich_chat_send_done
    return-void
.end method
"""
    if "prefs_chat_font_size" not in player_source:
        fail("réglage existant prefs_chat_font_size absent du lecteur")

    # Fins de ligne normalisées : apktool décode le smali dans les fins de ligne
    # de la machine, et un motif de réparation écrit en LF ne peut pas atteindre
    # un bloc injecté en CRLF (le cas de l'arbre déjà patché sur Windows).
    player_text = player_smali.read_text(encoding="utf-8").replace("\r\n", "\n")
    player_text, tv_guard_count = use_tv_interface_guard(player_text)
    if tv_guard_count:
        log(f"lecteur : {tv_guard_count} garde(s) d'interface ramenee(s) au mode TV")
    player_text, screen_off_patched = _patch_screen_off_stop(player_text)
    if screen_off_patched:
        log("veille : demontage d'onStop() saute a l'ecran eteint et au bureau")
    player_text, phone_back_patched = _patch_phone_back(player_text)
    if phone_back_patched:
        log("lecteur : RETOUR ne retire plus la barre de saisie sur telephone")
    player_text, phone_k3_patched = _patch_phone_k3(player_text)
    if phone_k3_patched:
        log("lecteur : k3(Z) ne masque plus la barre de saisie sur telephone")
    player_text, phone_key_patched = _patch_chat_key_listener(player_text)
    if phone_key_patched:
        log("lecteur : RETOUR sur le champ focalise ne plante plus (telephone)")
    # Le garde de onKeyDown appelle cette methode : elle doit exister meme sur un
    # arbre qui aurait deja recu le garde sans elle (reparation d'un arbre ancien).
    back_method_added = ".method private twouichPhoneBack()Z" not in player_text
    if back_method_added:
        player_text = player_text.rstrip() + "\n" + PHONE_BACK_METHOD.rstrip() + "\n"
    # La méthode du bouton Envoyer rejoint le flux d'écriture unique : c'est
    # write_player qui pose la plume (invariant « source unique TV » du 21/09),
    # jamais une écriture directe du smali du lecteur — le verrou de test en
    # compte exactement une.
    send_added = False
    if ".method public twouichPhoneSendChatMessage(Landroid/view/View;)V" not in player_text:
        player_text = player_text.rstrip() + "\n" + send_method.strip() + "\n"
        send_added = True

    def write_player(final: str) -> None:
        """Ecrit le smali du lecteur : point unique de la source TV.

        Les gardes de dp vivent dans les gabarits, donc c'est ici — et nulle
        part ailleurs — qu'elles sont ramenees a l'appel de twouichTvInterface.
        La methode dediee est posee si elle manque, et l'invariant est verifie
        sur le texte REELLEMENT ecrit : un seul seuil de dp dans tout le
        fichier, celui de la methode.
        """
        final, lowered = use_tv_interface_guard(final)
        signature = ".method private twouichTvInterface()Z"
        if signature not in final:
            final = final.rstrip() + "\n\n" + TV_INTERFACE_METHOD.rstrip() + "\n"
        # Une ancienne réparation de garde ajoutait des copies entières de la
        # méthode TV à chaque build. Canonise cette méthode dans le point unique
        # d'écriture, sans toucher aux autres callbacks ni à l'arbre généré.
        match = re.search(r"(?ms)^" + re.escape(signature) + r".*?^\.end method$", final)
        if match is None:
            fail("methode twouichTvInterface absente apres insertion")
        canonical = TV_INTERFACE_METHOD.strip()
        if match.group(0) != canonical:
            final = final[:match.start()] + canonical + final[match.end():]
        # Les helpers de commandes ont historiquement vécu avec les méthodes
        # PiP. Ils doivent toutefois aussi être posés lors d'une réparation d'un
        # lecteur qui possède déjà PiP : sans eux la nouvelle disposition aurait
        # un invoke non résolu. Extraire les méthodes exactes du bloc partagé.
        for helper_signature in (
            ".method private twouichPhoneView(Ljava/lang/String;)Landroid/view/View;",
            ".method private twouichPhoneWindow()V",
            ".method private twouichPhoneControlsAttach()V",
            ".method public twouichPhoneToggleControls(Landroid/view/View;)V",
            ".method public twouichPhoneRelayout()V",
        ):
            if helper_signature in final:
                continue
            helper_match = re.search(
                r"(?ms)^" + re.escape(helper_signature) + r".*?^\.end method$",
                player_methods + pip_methods,
            )
            if helper_match is None:
                fail(f"helper téléphone absent du gabarit : {helper_signature}")
            final = final.rstrip() + "\n\n" + helper_match.group(0) + "\n"
        if PHONE_WINDOW_CALL not in final:
            if final.count(PHONE_WINDOW_CALL_ANCHOR) != 1:
                fail("appel I2() du lecteur introuvable pour rétablir les barres téléphone")
            final = final.replace(PHONE_WINDOW_CALL_ANCHOR,
                                  PHONE_WINDOW_CALL_ANCHOR + PHONE_WINDOW_CALL, 1)
        if final.count("smallestScreenWidthDp:I") != 1:
            fail("le seuil de dp garde encore l'interface ailleurs que dans "
                 "twouichTvInterface : le mode TV ne serait plus fiable")
        # La chaine doit etre connue avant la premiere playlist, donc avant
        # tout acces reseau du lecteur : capture posee ici, dans le point
        # d'ecriture unique (elle survit aux rebuilds et reste idempotente).
        final = install_early_channel_capture(final)
        player_smali.write_text(final, encoding="utf-8", newline="\n")
        if lowered:
            log(f"lecteur : {lowered} garde(s) d'interface ramenee(s) au mode "
                "systeme (mode TV, plus de seuil de dp)")

    player_methods = r'''

.method private twouichPhoneId(Ljava/lang/String;)I
    .locals 3
    invoke-virtual {p0}, Landroid/content/Context;->getResources()Landroid/content/res/Resources;
    move-result-object v0
    const-string v1, "id"
    const-string v2, "com.s0und.s0undtv"
    invoke-virtual {v0, p1, v1, v2}, Landroid/content/res/Resources;->getIdentifier(Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;)I
    move-result v0
    return v0
.end method

.method private twouichPhoneWindow()V
    .locals 7
    invoke-direct {p0}, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichTvInterface()Z
    move-result v0
    if-nez v0, :phone_window_done
    invoke-virtual {p0}, Landroid/app/Activity;->getWindow()Landroid/view/Window;
    move-result-object v1
    const/16 v2, 0x400
    invoke-virtual {v1, v2}, Landroid/view/Window;->clearFlags(I)V
    invoke-virtual {v1}, Landroid/view/Window;->getDecorView()Landroid/view/View;
    move-result-object v2
    const/4 v0, 0x0
    invoke-virtual {v2, v0}, Landroid/view/View;->setSystemUiVisibility(I)V
    const/high16 v0, -0x1000000
    invoke-virtual {v1, v0}, Landroid/view/Window;->setStatusBarColor(I)V
    invoke-virtual {v1, v0}, Landroid/view/Window;->setNavigationBarColor(I)V
    # Window.setDecorFitsSystemWindows n'existe qu'à partir de l'API 30.
    # La cible minimale reste Android 6 : ne jamais résoudre cet appel en dessous.
    sget v0, Landroid/os/Build$VERSION;->SDK_INT:I
    const/16 v2, 0x1e
    if-lt v0, v2, :phone_window_done
    const/4 v0, 0x1
    invoke-virtual {v1, v0}, Landroid/view/Window;->setDecorFitsSystemWindows(Z)V
    # Cible 35 : Android 15+ reste edge-to-edge malgré le réglage ci-dessus.
    # Appliquer explicitement l'inset système au conteneur noir, sans le cumuler
    # lors des rappels répétés (on le remplace à chaque passage).
    invoke-virtual {v1}, Landroid/view/Window;->getDecorView()Landroid/view/View;
    move-result-object v3
    invoke-virtual {v3}, Landroid/view/View;->getRootWindowInsets()Landroid/view/WindowInsets;
    move-result-object v4
    if-eqz v4, :phone_window_done
    invoke-static {}, Landroid/view/WindowInsets$Type;->systemBars()I
    move-result v5
    invoke-static {}, Landroid/view/WindowInsets$Type;->displayCutout()I
    move-result v6
    or-int/2addr v5, v6
    invoke-virtual {v4, v5}, Landroid/view/WindowInsets;->getInsets(I)Landroid/graphics/Insets;
    move-result-object v4
    const-string v3, "container"
    invoke-direct {p0, v3}, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichPhoneView(Ljava/lang/String;)Landroid/view/View;
    move-result-object v3
    if-eqz v3, :phone_window_done
    # Avant Android 15, decorFitsSystemWindows decale deja le contenu sous les
    # barres. Sur 15+ (cible 35), edge-to-edge est impose : seul ce cas exige un
    # padding manuel, sinon le haut serait inset deux fois.
    sget v0, Landroid/os/Build$VERSION;->SDK_INT:I
    const/16 v2, 0x23
    if-lt v0, v2, :phone_window_done
    iget v5, v4, Landroid/graphics/Insets;->left:I
    iget v6, v4, Landroid/graphics/Insets;->top:I
    iget v0, v4, Landroid/graphics/Insets;->right:I
    iget v2, v4, Landroid/graphics/Insets;->bottom:I
    invoke-virtual {v3, v5, v6, v0, v2}, Landroid/view/View;->setPadding(IIII)V
    :phone_window_done
    return-void
.end method

.method private twouichPhoneStackedLayout()V
    .locals 12
''' + PHONE_PIP_GUARD + r'''
    invoke-virtual {p0}, Landroid/content/Context;->getResources()Landroid/content/res/Resources;
    move-result-object v0
    invoke-virtual {v0}, Landroid/content/res/Resources;->getConfiguration()Landroid/content/res/Configuration;
    move-result-object v1
    iget v1, v1, Landroid/content/res/Configuration;->smallestScreenWidthDp:I
    const/16 v2, 0x258
    if-ge v1, v2, :return_phone_layout

    const-string v1, "ExoPlayer"
    invoke-direct {p0, v1}, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichPhoneId(Ljava/lang/String;)I
    move-result v1
    const-string v2, "ChatRecycleView"
    invoke-direct {p0, v2}, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichPhoneId(Ljava/lang/String;)I
    move-result v2
    const-string v3, "SendMessageWindow"
    invoke-direct {p0, v3}, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichPhoneId(Ljava/lang/String;)I
    move-result v3
    invoke-virtual {p0, v1}, Landroid/app/Activity;->findViewById(I)Landroid/view/View;
    move-result-object v4
    invoke-virtual {p0, v2}, Landroid/app/Activity;->findViewById(I)Landroid/view/View;
    move-result-object v5
    invoke-virtual {p0, v3}, Landroid/app/Activity;->findViewById(I)Landroid/view/View;
    move-result-object v6
    if-eqz v4, :return_phone_layout
    if-eqz v5, :return_phone_layout
    if-eqz v6, :return_phone_layout

    # Masquer le BottomBar (info stream) en mode telephone. v10 et v11 sont
    # reecrits juste apres (16:9 puis hauteur de saisie) : les clobberer ici est
    # sans effet. v1 et v2 portent les ids des vues et sont donc INTERDITS : les
    # ecraser par une reference de vue casserait la verification Dalvik de toute
    # la methode (VerifyError attrape sur le telephone le 21/09).
    const-string v10, "BottomBar"
    invoke-direct {p0, v10}, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichPhoneId(Ljava/lang/String;)I
    move-result v10
    invoke-virtual {p0, v10}, Landroid/app/Activity;->findViewById(I)Landroid/view/View;
    move-result-object v11
    if-eqz v11, :skip_bottom_bar_hide
    const/16 v10, 0x8
    invoke-virtual {v11, v10}, Landroid/view/View;->setVisibility(I)V
    :skip_bottom_bar_hide

    invoke-direct {p0}, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichPhoneControlsAttach()V

    invoke-virtual {v0}, Landroid/content/res/Resources;->getDisplayMetrics()Landroid/util/DisplayMetrics;
    move-result-object v7
    iget v8, v7, Landroid/util/DisplayMetrics;->widthPixels:I
    iget v9, v7, Landroid/util/DisplayMetrics;->heightPixels:I
    # Le parent du contenu a deja les insets status/navigation systeme.
    # v1/v2 gardent les ids ExoPlayer/ChatRecycleView utilises plus bas ; v0
    # garde la vue parent et v10 sert de scratch entier avant son ratio 16:9.
    invoke-virtual {v6}, Landroid/view/View;->getParent()Landroid/view/ViewParent;
    move-result-object v0
    instance-of v3, v0, Landroid/view/View;
    if-eqz v3, :phone_metrics_ready
    check-cast v0, Landroid/view/View;
    invoke-virtual {v0}, Landroid/view/View;->getHeight()I
    move-result v10
    if-lez v10, :phone_metrics_ready
    invoke-virtual {v0}, Landroid/view/View;->getPaddingTop()I
    move-result v3
    sub-int/2addr v10, v3
    move v9, v10
    invoke-virtual {v0}, Landroid/view/View;->getPaddingBottom()I
    move-result v3
    move v10, v9
    sub-int/2addr v10, v3
    move v9, v10
    invoke-virtual {v0}, Landroid/view/View;->getWidth()I
    move-result v10
    if-lez v10, :phone_metrics_ready
    invoke-virtual {v0}, Landroid/view/View;->getPaddingLeft()I
    move-result v3
    sub-int/2addr v10, v3
    move v8, v10
    invoke-virtual {v0}, Landroid/view/View;->getPaddingRight()I
    move-result v3
    move v10, v8
    sub-int/2addr v10, v3
    move v8, v10
    :phone_metrics_ready

    mul-int/lit8 v10, v8, 0x9
    div-int/lit8 v10, v10, 0x10

    # Orientation : paysage (largeur > hauteur) -> disposition cote a cote
    if-le v8, v9, :portrait_layout

    # -- Paysage : video a gauche (toute la hauteur), chat et saisie a droite --
    # v11 = hauteur mesuree de la saisie, v0 = largeur video, v1 = largeur du
    # chat, v10 = hauteur du chat. La video vise la largeur 16:9 de la HAUTEUR
    # d'ecran : elle occupe alors tout le bord gauche jusqu'en bas, sans bande
    # noire (mesure du 21/09 : video 16:9 centree, bandes noires de chaque
    # cote). Plafond de surete a 85 % de la largeur seulement : sur un ecran
    # 19,5:9 la largeur 16:9 de la hauteur vaut 80 % et passe donc telle quelle
    # (aucune bande noire) ; le garde-fou ne mord que sur des ratios extremes,
    # ou mieux vaut une bande qu'un chat de quelques pixels.
''' + PHONE_GEO_COMPOSER_HEIGHT_LANDSCAPE + r'''    mul-int/lit8 v0, v9, 0x10
    div-int/lit8 v0, v0, 0x9
    mul-int/lit8 v10, v8, 0x55
    div-int/lit8 v10, v10, 0x64
    if-le v0, v10, :twouich_phone_landscape_video
    move v0, v10
    :twouich_phone_landscape_video
    sub-int v1, v8, v0
    sub-int v10, v9, v11

    # Video : largeur v0, hauteur plein cadre, collee au bord gauche
    new-instance v7, Landroid/widget/RelativeLayout$LayoutParams;
    const/4 v2, -0x1
    invoke-direct {v7, v0, v2}, Landroid/widget/RelativeLayout$LayoutParams;-><init>(II)V
    const/16 v2, 0x9
    invoke-virtual {v7, v2}, Landroid/widget/RelativeLayout$LayoutParams;->addRule(I)V
    invoke-virtual {v4, v7}, Landroid/view/View;->setLayoutParams(Landroid/view/ViewGroup$LayoutParams;)V

    # Chat : largeur v1, hauteur v10, colle au bord droit
    new-instance v7, Landroid/widget/RelativeLayout$LayoutParams;
    invoke-direct {v7, v1, v10}, Landroid/widget/RelativeLayout$LayoutParams;-><init>(II)V
    const/16 v2, 0xb
    invoke-virtual {v7, v2}, Landroid/widget/RelativeLayout$LayoutParams;->addRule(I)V
    const/16 v2, 0xa
    invoke-virtual {v7, v2}, Landroid/widget/RelativeLayout$LayoutParams;->addRule(I)V
    invoke-virtual {v5, v7}, Landroid/view/View;->setLayoutParams(Landroid/view/ViewGroup$LayoutParams;)V
    const/4 v2, 0x0
    invoke-virtual {v5, v2}, Landroid/view/View;->setVisibility(I)V

    # Saisie : largeur v1, hauteur v11, collee en bas a droite
    new-instance v7, Landroid/widget/RelativeLayout$LayoutParams;
    invoke-direct {v7, v1, v11}, Landroid/widget/RelativeLayout$LayoutParams;-><init>(II)V
    const/16 v2, 0xb
    invoke-virtual {v7, v2}, Landroid/widget/RelativeLayout$LayoutParams;->addRule(I)V
    const/16 v2, 0xc
    invoke-virtual {v7, v2}, Landroid/widget/RelativeLayout$LayoutParams;->addRule(I)V
    invoke-virtual {v6, v7}, Landroid/view/View;->setLayoutParams(Landroid/view/ViewGroup$LayoutParams;)V
    const/4 v2, 0x0
    invoke-virtual {v6, v2}, Landroid/view/View;->setVisibility(I)V
    goto :twouich_phone_epilogue

    :portrait_layout
    # Le 16:9 est calcule depuis la LARGEUR : sur un écran plus large que haut il
    # dépasse la hauteur et le chat reçoit une hauteur négative. On plafonne donc
    # la vidéo, puis on refuse l'empilement quand il ne reste pas un tiers de la
    # hauteur pour le chat : en paysage, le chat en surimpression du layout
    # d'origine (vidéo plein écran, chat ancré en bas) reste plus utile qu'un
    # chat de 0 px, et c'est aussi la disposition de l'interface de référence.
'''
    player_methods = (player_methods
                      + PHONE_GEO_TAIL
                      + r'''
    new-instance v0, Landroid/widget/RelativeLayout$LayoutParams;
    const/4 v9, -0x1
    invoke-direct {v0, v9, v10}, Landroid/widget/RelativeLayout$LayoutParams;-><init>(II)V
    const/16 v9, 0xa
    invoke-virtual {v0, v9}, Landroid/widget/RelativeLayout$LayoutParams;->addRule(I)V
    invoke-virtual {v4, v0}, Landroid/view/View;->setLayoutParams(Landroid/view/ViewGroup$LayoutParams;)V

    new-instance v0, Landroid/widget/RelativeLayout$LayoutParams;
    const/4 v9, -0x1
    invoke-direct {v0, v9, v7}, Landroid/widget/RelativeLayout$LayoutParams;-><init>(II)V
    const/4 v9, 0x3
    invoke-virtual {v0, v9, v1}, Landroid/widget/RelativeLayout$LayoutParams;->addRule(II)V
    const/16 v9, 0xc
    invoke-virtual {v0, v9}, Landroid/widget/RelativeLayout$LayoutParams;->addRule(I)V
    invoke-virtual {v5, v0}, Landroid/view/View;->setLayoutParams(Landroid/view/ViewGroup$LayoutParams;)V
    const/4 v9, 0x0
    invoke-virtual {v5, v9}, Landroid/view/View;->setVisibility(I)V

    new-instance v0, Landroid/widget/RelativeLayout$LayoutParams;
    const/4 v9, -0x1
    invoke-direct {v0, v9, v11}, Landroid/widget/RelativeLayout$LayoutParams;-><init>(II)V
    const/4 v9, 0x2
    invoke-virtual {v0, v9, v2}, Landroid/widget/RelativeLayout$LayoutParams;->addRule(II)V
    const/16 v9, 0xc
    invoke-virtual {v0, v9}, Landroid/widget/RelativeLayout$LayoutParams;->addRule(I)V
    invoke-virtual {v6, v0}, Landroid/view/View;->setLayoutParams(Landroid/view/ViewGroup$LayoutParams;)V
    const/4 v9, 0x0
    invoke-virtual {v6, v9}, Landroid/view/View;->setVisibility(I)V
    :twouich_phone_epilogue
    # Fond du chat : l'upstream le repeint en noir opaque a l'application du
    # theme (PlayerActivity$H, setBackgroundColor(-0x1000000)), donc le drawable
    # pose dans le layout ne survit pas. On repose la surface arrondie ici —
    # telephone seulement, ce code ne tourne pas sur TV (garde < 600 dp en
    # tete). Mesure du 23/10 : sans cela la zone sous la video restait
    # exactement (0,0,0), meme avec un drawable rouge dans le layout.
    # twouichPhoneId resout des ID (`R.id`) : pour un drawable il faut le type
    # « drawable », sinon l'identifiant rend 0 et rien ne se pose.
    invoke-virtual {p0}, Landroid/content/Context;->getResources()Landroid/content/res/Resources;
    move-result-object v0
    const-string v1, "twouich_phone_chat_bg"
    const-string v2, "drawable"
    const-string v3, "com.s0und.s0undtv"
    invoke-virtual {v0, v1, v2, v3}, Landroid/content/res/Resources;->getIdentifier(Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;)I
    move-result v1
    if-eqz v1, :twouich_phone_chat_bg_ready
    invoke-virtual {v0, v1}, Landroid/content/res/Resources;->getDrawable(I)Landroid/graphics/drawable/Drawable;
    move-result-object v1
    if-eqz v1, :twouich_phone_chat_bg_ready
    invoke-virtual {v5, v1}, Landroid/view/View;->setBackground(Landroid/graphics/drawable/Drawable;)V
    :twouich_phone_chat_bg_ready
    # Veille de disposition : la rotation arrive AVANT la re-mesure de l'arbre.
    # Mesure du 06/10 sur le Xiaomi : en passant de portrait en paysage en cours
    # de lecture, la branche portrait s'appliquait avec la largeur perimee —
    # video pleine largeur de 686 px (image lettree au MILIEU de l'ecran), chat
    # en lambeau de 144 px sous la video, saisie pleine largeur en bas. La
    # veille (PhoneLayoutWatch) note la boite de mise en page et reappelle cette
    # disposition quand elle change, une fois la mesure faite. Posee une seule
    # fois, gardee par un champ.
    iget-object v0, p0, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichLayoutWatch:Lcom/twouich/phone/PhoneLayoutWatch;
    if-nez v0, :twouich_phone_watch_ready
    new-instance v0, Lcom/twouich/phone/PhoneLayoutWatch;
    invoke-direct {v0, p0, v6}, Lcom/twouich/phone/PhoneLayoutWatch;-><init>(Lcom/s0und/s0undtv/activities/PlayerActivity;Landroid/view/View;)V
    iput-object v0, p0, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichLayoutWatch:Lcom/twouich/phone/PhoneLayoutWatch;
    :twouich_phone_watch_ready
    const-string v0, "Twouich"
    const-string v3, "clavier : disposition posee (epilogue)"
    invoke-static {v0, v3}, Landroid/util/Log;->i(Ljava/lang/String;Ljava/lang/String;)I
    # Clavier : fenetre edge-to-edge (cible 35), le gestionnaire de fenetres ne
    # redimensionne plus rien — la saisie restait SOUS le clavier (mesure du
    # 06/10 : saisie 0,2452-1220,2660 pour un IME frame=[0,1687][1220,2712], la
    # barre 913 px sous la premiere touche). La saisie remonte de marge = ecart
    # entre le bas du contenu et le bas de la zone VISIBLE (le clavier la
    # reduit), et le chat raccourcit d'autant : la video ne bouge pas, comme sur
    # l'interface de reference. La frame visible fait foi, pas les insets IME :
    # getRootWindowInsets() ET le rappel d'insets rendaient 0 clavier ouvert
    # (trace du 06/10 : « disposition posee » sans « saisie remontee »).
    # Sans clavier, la frame visible s'arrete au bas du contenu : marge nulle,
    # rien ne bouge. Avant l'API 35 la fenetre se redimensionne seule
    # (adjustResize) : meme resultat, marge nulle.
    const/4 v11, 0x0
    new-instance v0, Landroid/graphics/Rect;
    invoke-direct {v0}, Landroid/graphics/Rect;-><init>()V
    invoke-virtual {v6, v0}, Landroid/view/View;->getWindowVisibleDisplayFrame(Landroid/graphics/Rect;)V
    invoke-virtual {v6}, Landroid/view/View;->getParent()Landroid/view/ViewParent;
    move-result-object v3
    instance-of v7, v3, Landroid/view/View;
    if-eqz v7, :twouich_phone_ime_ready
    check-cast v3, Landroid/view/View;
    const/4 v7, 0x2
    new-array v7, v7, [I
    invoke-virtual {v3, v7}, Landroid/view/View;->getLocationOnScreen([I)V
    const/4 v8, 0x1
    aget v7, v7, v8
    invoke-virtual {v3}, Landroid/view/View;->getHeight()I
    move-result v8
    add-int/2addr v7, v8
    invoke-virtual {v3}, Landroid/view/View;->getPaddingBottom()I
    move-result v8
    sub-int/2addr v7, v8
    iget v8, v0, Landroid/graphics/Rect;->bottom:I
    sub-int/2addr v7, v8
    if-lez v7, :twouich_phone_ime_ready
    move v11, v7
    const-string v0, "Twouich"
    const-string v3, "clavier : saisie remontee au-dessus du clavier"
    invoke-static {v0, v3}, Landroid/util/Log;->i(Ljava/lang/String;Ljava/lang/String;)I
    # Saisie : marge basse = hauteur du clavier au-dessus du contenu.
    invoke-virtual {v6}, Landroid/view/View;->getLayoutParams()Landroid/view/ViewGroup$LayoutParams;
    move-result-object v0
    check-cast v0, Landroid/view/ViewGroup$MarginLayoutParams;
    iput v11, v0, Landroid/view/ViewGroup$MarginLayoutParams;->bottomMargin:I
    invoke-virtual {v6, v0}, Landroid/view/View;->setLayoutParams(Landroid/view/ViewGroup$LayoutParams;)V
    # Chat : il reste entre la video et la saisie. Sa marge basse porte deja la
    # hauteur de la saisie (geometrie) : on y ajoute la marge du clavier, et sa
    # hauteur raccourcit d'autant. Les deux concordent et couvrent les deux
    # comportements de RelativeLayout (l'ancre gagne sur l'appareil du 06/10 :
    # la hauteur seule ne raccourcissait pas le chat, mesure oblige). Le
    # plafond a zero evite une hauteur negative lue comme match/wrap.
    invoke-virtual {v5}, Landroid/view/View;->getLayoutParams()Landroid/view/ViewGroup$LayoutParams;
    move-result-object v0
    check-cast v0, Landroid/view/ViewGroup$MarginLayoutParams;
    iget v3, v0, Landroid/view/ViewGroup$MarginLayoutParams;->bottomMargin:I
    add-int/2addr v3, v11
    iput v3, v0, Landroid/view/ViewGroup$MarginLayoutParams;->bottomMargin:I
    iget v3, v0, Landroid/view/ViewGroup$LayoutParams;->height:I
    sub-int/2addr v3, v11
    if-ltz v3, :twouich_phone_ime_chat_ready
    const/4 v3, 0x0
    :twouich_phone_ime_chat_ready
    iput v3, v0, Landroid/view/ViewGroup$LayoutParams;->height:I
    invoke-virtual {v5, v0}, Landroid/view/View;->setLayoutParams(Landroid/view/ViewGroup$LayoutParams;)V
    :twouich_phone_ime_ready
:return_phone_layout
    return-void
.end method

.method public twouichPhoneRelayout()V
    .locals 0
    # Passerelle PUBLIQUE pour la veille de disposition (PhoneLayoutWatch est
    # une autre classe) : twouichPhoneStackedLayout reste privee, seule cette
    # entree la rend atteignable sans changer la visibilite de la disposition.
    invoke-direct {p0}, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichPhoneStackedLayout()V
    return-void
.end method

.method public onWindowFocusChanged(Z)V
    .locals 1
    invoke-super {p0, p1}, Landroid/app/Activity;->onWindowFocusChanged(Z)V
    invoke-direct {p0}, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichPhoneWindow()V
    if-eqz p1, :return_focus
    invoke-direct {p0}, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichPhoneStackedLayout()V
:return_focus
    return-void
.end method

'''
    )
    # Le garde du chat replié fait partie de la disposition empilée : posé dans
    # la source unique (player_methods), donc présent à l'identique sur un arbre
    # vierge et sur un arbre réparé.
    if PHONE_CHAT_GATE_ANCHOR not in player_methods:
        fail("garde du chat replié absent du gabarit de twouichPhoneStackedLayout")
    player_methods = player_methods.replace(PHONE_CHAT_GATE_ANCHOR, PHONE_CHAT_GATE, 1)
    if ":stacked_chat_shown" not in player_methods:
        fail("garde du chat replié non posé dans le gabarit")
    if player_methods.count(PHONE_CHAT_LAYOUT_ANCHOR) != 1:
        fail("ancre de visibilité alpha du chat absente/ambiguë dans le gabarit")
    player_methods = player_methods.replace(
        PHONE_CHAT_LAYOUT_ANCHOR,
        PHONE_CHAT_LAYOUT_ANCHOR + PHONE_CHAT_LAYOUT_VISIBLE,
        1,
    )
    # Le chat s'arrête au-dessus de la saisie, jamais au bas du parent : la
    # géométrie du gabarit est réécrite ici (même idiome que PHONE_GEO_TAIL).
    if PHONE_CHAT_BELOW_OLD not in player_methods:
        fail("géométrie du chat introuvable dans le gabarit de twouichPhoneStackedLayout")
    player_methods = player_methods.replace(PHONE_CHAT_BELOW_OLD, PHONE_CHAT_BELOW_NEW, 1)
    # Le rappel de focus relit la préférence avant l'empilement : c'est la
    # forme livrée par la v1.0.21, et le normaliseur onResume ne la touche pas.
    if PHONE_CHAT_FOCUS_BARE in player_methods:
        player_methods = player_methods.replace(PHONE_CHAT_FOCUS_BARE,
                                                PHONE_CHAT_FOCUS_RESTORED, 1)
    if PHONE_CHAT_FOCUS_RESTORED not in player_methods:
        fail("relecture absente du rappel de focus dans le gabarit")
    # Picture-in-picture (API 26) : bouton dans le lecteur téléphone, fenêtre
    # 16:9, et disparition du chat pendant que la vidéo est en incrustation.
    # Les trois overrides de callback du framework sont PUBLICS : Activity
    # implémente Window.Callback, un override plus faible fait rejeter la classe
    # entière par le lieur ART (voir onWindowFocusChanged, DEVICE-JOURNAL.md).
    pip_methods = r'''

.method private twouichPhoneView(Ljava/lang/String;)Landroid/view/View;
    .locals 2

    # On ne cherche la vue que si son identifiant a été résolu : findViewById(0)
    # n'est pas une erreur inoffensive, et l'appelant doit pouvoir s'abstenir.
    invoke-direct {p0, p1}, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichPhoneId(Ljava/lang/String;)I

    move-result v0

    if-eqz v0, :no_phone_view

    invoke-virtual {p0, v0}, Landroid/app/Activity;->findViewById(I)Landroid/view/View;

    move-result-object v1

    return-object v1

    :no_phone_view
    const/4 v1, 0x0

    return-object v1
.end method


.method private twouichPhoneControlsAttach()V
    .locals 6
    # On Window attend que RelativeLayout.LayoutParams pour l'ancrage au-dessus
    # de SendMessageWindow (constante ABOVE=2), dans la zone utilisable.
    # Si le parent réel diffère, ne pas retirer la grille par erreur.
    const-string v0, "container"
    invoke-direct {p0, v0}, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichPhoneView(Ljava/lang/String;)Landroid/view/View;
    move-result-object v0
    instance-of v0, v0, Landroid/widget/RelativeLayout;
    if-eqz v0, :phone_controls_done
    invoke-direct {p0}, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichTvInterface()Z
    move-result v0
    if-nez v0, :phone_controls_done
    const-string v0, "ButtonGrid"
    invoke-direct {p0, v0}, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichPhoneView(Ljava/lang/String;)Landroid/view/View;
    move-result-object v0
    if-eqz v0, :phone_controls_done
    const-string v1, "container"
    invoke-direct {p0, v1}, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichPhoneView(Ljava/lang/String;)Landroid/view/View;
    move-result-object v1
    if-eqz v1, :phone_controls_done
    check-cast v1, Landroid/widget/RelativeLayout;
    invoke-virtual {v0}, Landroid/view/View;->getParent()Landroid/view/ViewParent;
    move-result-object v2
    if-ne v2, v1, :phone_controls_attach
    return-void
    :phone_controls_attach
    # Copier les dimensions resolues de ConstraintLayout avant le detachement:
    # wrap_content sur GridLayout masque se mesure a 0 px (reproduit sur BlueStacks).
    invoke-virtual {v0}, Landroid/view/View;->getLayoutParams()Landroid/view/ViewGroup$LayoutParams;
    move-result-object v3
    if-eqz v3, :phone_controls_default_size
    iget v4, v3, Landroid/view/ViewGroup$LayoutParams;->width:I
    iget v5, v3, Landroid/view/ViewGroup$LayoutParams;->height:I
    goto :phone_controls_size_ready
    :phone_controls_default_size
    const/4 v4, -0x2
    const/4 v5, -0x2
    :phone_controls_size_ready
    if-eqz v2, :phone_controls_no_parent
    check-cast v2, Landroid/view/ViewGroup;
    invoke-virtual {v2, v0}, Landroid/view/ViewGroup;->removeView(Landroid/view/View;)V
    :phone_controls_no_parent
    new-instance v2, Landroid/widget/RelativeLayout$LayoutParams;
    invoke-direct {v2, v4, v5}, Landroid/widget/RelativeLayout$LayoutParams;-><init>(II)V
    const/16 v3, 0x15
    invoke-virtual {v2, v3}, Landroid/widget/RelativeLayout$LayoutParams;->addRule(I)V
    const-string v3, "SendMessageWindow"
    invoke-direct {p0, v3}, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichPhoneId(Ljava/lang/String;)I
    move-result v3
    const/4 v4, 0x2
    invoke-virtual {v2, v4, v3}, Landroid/widget/RelativeLayout$LayoutParams;->addRule(II)V
    invoke-virtual {v1, v0, v2}, Landroid/view/ViewGroup;->addView(Landroid/view/View;Landroid/view/ViewGroup$LayoutParams;)V
    const/16 v2, 0x8
    invoke-virtual {v0, v2}, Landroid/view/View;->setVisibility(I)V
    :phone_controls_done
    return-void
.end method


.method public twouichPhoneToggleControls(Landroid/view/View;)V
    .locals 3
    invoke-direct {p0}, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichTvInterface()Z
    move-result v0
    if-nez v0, :phone_toggle_controls_done
    const-string v0, "ButtonGrid"
    invoke-direct {p0, v0}, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichPhoneView(Ljava/lang/String;)Landroid/view/View;
    move-result-object v0
    if-eqz v0, :phone_toggle_controls_done
    invoke-virtual {v0}, Landroid/view/View;->getVisibility()I
    move-result v1
    if-eqz v1, :phone_controls_hide
    const/4 v1, 0x0
    goto :phone_controls_visibility
    :phone_controls_hide
    const/16 v1, 0x8
    :phone_controls_visibility
    invoke-virtual {v0, v1}, Landroid/view/View;->setVisibility(I)V
    # Le bouton d'incrustation suit la grille : masqué par défaut dans le
    # layout, il réapparaît avec les options du lecteur et se cache avec elles.
    const-string v0, "twouich_phone_pip"
    invoke-direct {p0, v0}, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichPhoneView(Ljava/lang/String;)Landroid/view/View;
    move-result-object v0
    if-eqz v0, :phone_toggle_controls_done
    invoke-virtual {v0, v1}, Landroid/view/View;->setVisibility(I)V
    :phone_toggle_controls_done
    return-void
.end method


.method public twouichPhonePip(Landroid/view/View;)V
    .locals 3

    # Sous API 26, PictureInPictureParams n'existe pas : on ne tente rien plutôt
    # que de laisser la résolution de la classe échouer à l'exécution.
    sget v0, Landroid/os/Build$VERSION;->SDK_INT:I

    const/16 v1, 0x1a

    if-lt v0, v1, :return_pip

    new-instance v0, Landroid/util/Rational;

    const/16 v1, 0x10

    const/16 v2, 0x9

    invoke-direct {v0, v1, v2}, Landroid/util/Rational;-><init>(II)V

    new-instance v1, Landroid/app/PictureInPictureParams$Builder;

    invoke-direct {v1}, Landroid/app/PictureInPictureParams$Builder;-><init>()V

    invoke-virtual {v1, v0}, Landroid/app/PictureInPictureParams$Builder;->setAspectRatio(Landroid/util/Rational;)Landroid/app/PictureInPictureParams$Builder;

    move-result-object v1

    invoke-virtual {v1}, Landroid/app/PictureInPictureParams$Builder;->build()Landroid/app/PictureInPictureParams;

    move-result-object v1

    invoke-virtual {p0, v1}, Landroid/app/Activity;->enterPictureInPictureMode(Landroid/app/PictureInPictureParams;)Z

    :return_pip
    return-void
.end method


.method public onConfigurationChanged(Landroid/content/res/Configuration;)V
    .locals 2

    invoke-super {p0, p1}, Landroid/app/Activity;->onConfigurationChanged(Landroid/content/res/Configuration;)V

    # L'activité déclare désormais screenSize/orientation : elle n'est plus
    # recréée à la rotation ni à l'entrée en PiP, donc c'est ici que la
    # disposition est réappliquée avec les nouvelles dimensions.
    sget v0, Landroid/os/Build$VERSION;->SDK_INT:I

    const/16 v1, 0x18

    if-lt v0, v1, :pip_check_on_config

    goto :apply_layout_on_config

    :pip_check_on_config
    invoke-virtual {p0}, Landroid/app/Activity;->isInPictureInPictureMode()Z

    move-result v0

    if-eqz v0, :return_config

    :apply_layout_on_config
    invoke-direct {p0}, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichPhoneStackedLayout()V

    :return_config
    return-void
.end method


.method public onPictureInPictureModeChanged(ZLandroid/content/res/Configuration;)V
    .locals 5

    invoke-super {p0, p1, p2}, Landroid/app/Activity;->onPictureInPictureModeChanged(ZLandroid/content/res/Configuration;)V
''' + PHONE_PIP_STATE_WRITE + r'''

    # Télévision : rien n'est empilé, et masquer le chat TV ici le laisserait
    # masqué à la sortie du PiP.
    invoke-virtual {p0}, Landroid/content/Context;->getResources()Landroid/content/res/Resources;

    move-result-object v0

    invoke-virtual {v0}, Landroid/content/res/Resources;->getConfiguration()Landroid/content/res/Configuration;

    move-result-object v0

    iget v0, v0, Landroid/content/res/Configuration;->smallestScreenWidthDp:I

    const/16 v1, 0x258

    if-ge v0, v1, :return_pip_mode

    const-string v0, "ExoPlayer"

    invoke-direct {p0, v0}, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichPhoneView(Ljava/lang/String;)Landroid/view/View;

    move-result-object v0

    const-string v1, "ChatRecycleView"

    invoke-direct {p0, v1}, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichPhoneView(Ljava/lang/String;)Landroid/view/View;

    move-result-object v1

    const-string v2, "SendMessageWindow"

    invoke-direct {p0, v2}, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichPhoneView(Ljava/lang/String;)Landroid/view/View;

    move-result-object v2

    if-eqz v0, :return_pip_mode

    if-eqz v1, :return_pip_mode

    if-eqz v2, :return_pip_mode

    # Sortie de l'incrustation : on réapplique l'empilement validé (vidéo 16:9,
    # chat, saisie) au lieu de deviner des visibilités intermédiaires.
    if-eqz p1, :restore_pip_layout

    # Entrée en incrustation : la fenêtre prend le rapport 16:9, donc la vidéo
    # remplit tout le cadre et le chat plus la saisie sont masqués.
    new-instance v3, Landroid/widget/RelativeLayout$LayoutParams;

    const/4 v4, -0x1

    invoke-direct {v3, v4, v4}, Landroid/widget/RelativeLayout$LayoutParams;-><init>(II)V

    invoke-virtual {v0, v3}, Landroid/view/View;->setLayoutParams(Landroid/view/ViewGroup$LayoutParams;)V

    const/16 v3, 0x8

    invoke-virtual {v1, v3}, Landroid/view/View;->setVisibility(I)V

    invoke-virtual {v2, v3}, Landroid/view/View;->setVisibility(I)V
''' + PHONE_PIP_HIDE_TRACE + r'''

    goto :return_pip_mode

    :restore_pip_layout
''' + PHONE_PIP_RESTORE_TRACE + r'''
    invoke-direct {p0}, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichPhoneStackedLayout()V

    :return_pip_mode
    return-void
.end method
'''
    # Répare d'abord les arbres historiques où PHONE_GEO_TAIL/ROOM_BLOCK
    # avait été ajouté trois fois en regardant les références de labels au lieu
    # des seules déclarations. Retirer les copies exactes avant toute nouvelle
    # correction garde l'arbre compilable; la disposition canonique est ensuite
    # réinjectée par le bloc lecteur unique ci-dessous.
    player_text = player_text.replace(
        PHONE_GEO_TAIL + PHONE_GEO_TAIL + PHONE_GEO_TAIL,
        PHONE_GEO_TAIL,
    ).replace(
        PHONE_GEO_ROOM_BLOCK + PHONE_GEO_ROOM_BLOCK + PHONE_GEO_ROOM_BLOCK,
        PHONE_GEO_ROOM_BLOCK,
    )
    player_fixed = player_text.replace(
        'invoke-direct {v0, -1, v10}, Landroid/widget/RelativeLayout$LayoutParams;-><init>(II)V',
        'const/4 v9, -0x1\n    invoke-direct {v0, v9, v10}, Landroid/widget/RelativeLayout$LayoutParams;-><init>(II)V',
    ).replace(
        'invoke-direct {v0, -1, v7}, Landroid/widget/RelativeLayout$LayoutParams;-><init>(II)V',
        'const/4 v9, -0x1\n    invoke-direct {v0, v9, v7}, Landroid/widget/RelativeLayout$LayoutParams;-><init>(II)V',
    ).replace(
        'invoke-direct {v0, -1, v11}, Landroid/widget/RelativeLayout$LayoutParams;-><init>(II)V',
        'const/4 v9, -0x1\n    invoke-direct {v0, v9, v11}, Landroid/widget/RelativeLayout$LayoutParams;-><init>(II)V',
    # Bug corrigé : setVisibility recevait un LayoutParams (objet) au lieu d'un int,
    # ce qui faisait échouer la vérification Dalvik à l'ouverture du lecteur.
    ).replace(
        # Bug corrigé : l'override était déclaré « protected ». Activity
        # implémente Window.Callback, dont onWindowFocusChanged(boolean) est
        # public : un override plus faible fait rejeter la CLASSE ENTIÈRE par le
        # lieur ART (« implementing interface method is not public » de
        # Window$Callback). PlayerActivity devenait alors introuvable
        # (ClassNotFoundException puis NoClassDefFoundError) et l'ouverture d'un
        # direct plantait l'application — reproduit le 20/09 sur BlueStacks
        # (API 25), invisible sur l'appareil précédent.
        ".method protected onWindowFocusChanged(Z)V",
        ".method public onWindowFocusChanged(Z)V",
    ).replace(
        'invoke-virtual {v5, v0}, Landroid/view/View;->setLayoutParams(Landroid/view/ViewGroup$LayoutParams;)V\n    const/4 v0, 0x0\n    invoke-virtual {v5, v0}, Landroid/view/View;->setVisibility(I)V',
        'invoke-virtual {v5, v0}, Landroid/view/View;->setLayoutParams(Landroid/view/ViewGroup$LayoutParams;)V\n    const/4 v9, 0x0\n    invoke-virtual {v5, v9}, Landroid/view/View;->setVisibility(I)V',
    ).replace(
        'invoke-virtual {v6, v0}, Landroid/view/View;->setLayoutParams(Landroid/view/ViewGroup$LayoutParams;)V\n    invoke-virtual {v6, v0}, Landroid/view/View;->setVisibility(I)V',
        'invoke-virtual {v6, v0}, Landroid/view/View;->setLayoutParams(Landroid/view/ViewGroup$LayoutParams;)V\n    const/4 v9, 0x0\n    invoke-virtual {v6, v9}, Landroid/view/View;->setVisibility(I)V',
    # Bugs corrigés dans la géométrie du lecteur empilé : vidéo 16:9 calculée
    # depuis la largeur sans plafond, puis empilement tenté en paysage faute de
    # place pour le chat.
    ).replace(
        PHONE_GEO_HALF_TAIL, PHONE_GEO_TAIL,
    ).replace(
        PHONE_GEO_HALF_CLAMPED_TAIL, PHONE_GEO_TAIL,
    ).replace(
        PHONE_GEO_NO_HALF_TAIL, PHONE_GEO_TAIL,
    ).replace(
        PHONE_GEO_NO_HALF_CLAMPED_TAIL, PHONE_GEO_TAIL,
    ).replace(
        PHONE_GEO_HALF_LT_TAIL, PHONE_GEO_TAIL,
    ).replace(
        PHONE_GEO_HALF_LT_CLAMPED_TAIL, PHONE_GEO_TAIL,
    ).replace(
        PHONE_GEO_HALF_USABLE_TAIL, PHONE_GEO_TAIL,
    ).replace(
        PHONE_GEO_HALF_USABLE_CLAMPED_TAIL, PHONE_GEO_TAIL,
    ).replace(
        PHONE_GEO_PREVIOUS_TAIL, PHONE_GEO_TAIL,
    ).replace(
        PHONE_GEO_PREVIOUS_CLAMPED_TAIL, PHONE_GEO_TAIL,
    ).replace(
        PHONE_GEO_CLAMPED_TAIL_OLD + PHONE_GEO_ROOM_BLOCK, PHONE_GEO_TAIL,
    ).replace(
        PHONE_GEO_CLAMPED_TAIL_OLD, PHONE_GEO_TAIL,
    ).replace(
        PHONE_GEO_OLD_TAIL, PHONE_GEO_TAIL,
    # Polarité des deux tests de place : ils ont déjà été écrits à l'envers une
    # fois (la vidéo qui tenait était plafonnée, et l'empilement se faisait
    # exactement quand il n'y avait pas la place). Même famille que §6.
    ).replace(
        "    if-ge v10, v7, :twouich_phone_video_fits",
        "    if-lt v10, v7, :twouich_phone_video_fits",
    ).replace(
        "    if-lt v7, v3, :twouich_phone_room",
        "    if-ge v7, v3, :twouich_phone_room",
    # `twouichTvInterface` : le repli explicite vers la branche téléphone manque
    # sur tout arbre écrit avant le 05/10 — sans lui la methode renvoie toujours
    # « TV », donc l'empilement du lecteur ne s'applique jamais sur un telephone.
    ).replace(
        "    if-ge v2, v3, :twouich_tv_by_mode\n    :twouich_tv_by_mode\n",
        "    if-ge v2, v3, :twouich_tv_by_mode\n"
        "    goto :twouich_phone_interface\n    :twouich_tv_by_mode\n",
    # Un arbre qui portait déjà le bloc de place voit la réparation ci-dessus en
    # insérer un second : on recolle les doublons, sinon apktool refuse le fichier
    # (« There is already a label with that name »).
    ).replace(
        PHONE_GEO_ROOM_BLOCK + PHONE_GEO_ROOM_BLOCK, PHONE_GEO_ROOM_BLOCK,
    )
    # Incrustation : un arbre déjà patché avant le 20/09 porte la disposition
    # empilée sans garde d'incrustation — c'est le cas de tout arbre de travail
    # mis à jour sur place. On repose le garde et ses traces ici (une seule
    # source de texte : les constantes PHONE_PIP_*).
    if (".method private twouichPhoneStackedLayout()V" in player_fixed
            and "twouich_phone_layout_ok" not in player_fixed):
        head = ".method private twouichPhoneStackedLayout()V\n    .locals 12\n"
        player_fixed = player_fixed.replace(head, head + PHONE_PIP_GUARD + "\n", 1)
    if (".method private twouichPhoneStackedLayout()V" in player_fixed
            and ":stacked_chat_shown" not in player_fixed):
        player_fixed = player_fixed.replace(PHONE_CHAT_GATE_ANCHOR, PHONE_CHAT_GATE, 1)
    # Garde à polarité inversée (if-nez) : l'arbre de travail écrit avant la
    # correction se repliait lui-même à chaque reprise d'activité. On le remet
    # dans le bon sens sur place — l'ancrage ci-dessus ne le verrait pas, le
    # label étant déjà présent.
    if "    if-nez v1, :stacked_chat_shown\n" in player_fixed:
        player_fixed = player_fixed.replace(
            "    if-nez v1, :stacked_chat_shown\n",
            "    if-eqz v1, :stacked_chat_shown\n", 1)
    # Chat étiré sous la barre de saisie (arbre de travail écrit avant le 21/09), et
    # l'état intermédiaire qui bornait le chat par la règle 2 — cycle de dépendances,
    # plantage à la mesure. Les deux sont ramenés à la marge basse.
    for chat_old in (PHONE_CHAT_BELOW_OLD, PHONE_CHAT_ABOVE_OLD):
        if chat_old in player_fixed:
            player_fixed = player_fixed.replace(chat_old, PHONE_CHAT_BELOW_NEW, 1)
    # Le rappel de focus conserve la relecture (forme publiée) : un arbre qui
    # l'aurait perdue est ramené à la forme servie, jamais l'inverse.
    phone_focus_patched = False
    if PHONE_CHAT_FOCUS_BARE in player_fixed:
        player_fixed = player_fixed.replace(PHONE_CHAT_FOCUS_BARE,
                                            PHONE_CHAT_FOCUS_RESTORED, 1)
        phone_focus_patched = True
    # Arbre deja patche avec la forme publiee (disposition seulement sur PERTE
    # de focus) : on la ramene a la forme courante, qui la reapplique aussi a la
    # prise de focus — c'est ce rappel qui remet la barre de saisie apres RETOUR.
    elif PHONE_CHAT_FOCUS_PUBLISHED in player_fixed:
        player_fixed = player_fixed.replace(PHONE_CHAT_FOCUS_PUBLISHED,
                                            PHONE_CHAT_FOCUS_RESTORED, 1)
        phone_focus_patched = True
    # Une réparation ancienne a pu laisser un démarrage du service collé à
    # invoke-super (avant la relecture). On élimine ce résidu : le patcher
    # générique place le démarrage juste après twouichChatRestore, et le
    # normaliseur ci-dessous reconstruit la séquence complète.
    stale_keepalive = (
        "    invoke-static {p0}, Lcom/twouich/adblock/PlayerKeepAlive;"
        "->startIfPhone(Landroid/app/Activity;)V\n"
    )
    while PHONE_CHAT_RESUME_ANCHOR + stale_keepalive in player_fixed:
        player_fixed = player_fixed.replace(
            PHONE_CHAT_RESUME_ANCHOR + stale_keepalive,
            PHONE_CHAT_RESUME_ANCHOR,
            1,
        )
    # Remettre onResume dans un ordre unique et stable, même sur un arbre que
    # d'anciennes versions avaient patché plusieurs fois ou sur un arbre vierge.
    player_fixed, resume_normalized = _normalize_phone_on_resume(player_fixed)
    # La restauration onResume est distincte du rappel de focus et précède
    # désormais le démarrage du service et l'unique disposition empilée.
    # Polarité du garde de relecture : l'arbre de travail du 21/09 porte
    # `if-eqz` (le corps sortait aussitôt) — ramené à `if-nez`.
    if PHONE_CHAT_RESTORE_GUARD_OLD in player_fixed:
        player_fixed = player_fixed.replace(
            PHONE_CHAT_RESTORE_GUARD_OLD, PHONE_CHAT_RESTORE_GUARD_NEW, 1)
    if PHONE_PIP_VIEW_OLD in player_fixed:
        player_fixed = player_fixed.replace(
            PHONE_PIP_VIEW_OLD, PHONE_PIP_VIEW_NEW, 1,
        )
    if (".method public onPictureInPictureModeChanged" in player_fixed
            and PHONE_PIP_STATE_NEEDLE not in player_fixed):
        player_fixed = player_fixed.replace(
            PHONE_PIP_SUPER, PHONE_PIP_SUPER + PHONE_PIP_STATE_WRITE + "\n", 1,
        )
    if (".method public onPictureInPictureModeChanged" in player_fixed
            and "picture-in-picture : video plein cadre" not in player_fixed):
        player_fixed = player_fixed.replace(
            "    invoke-virtual {v2, v3}, Landroid/view/View;->setVisibility(I)V\n",
            "    invoke-virtual {v2, v3}, Landroid/view/View;->setVisibility(I)V\n"
            + PHONE_PIP_HIDE_TRACE + "\n", 1,
        )
    if (".method public onPictureInPictureModeChanged" in player_fixed
            and "picture-in-picture : disposition empilee restauree" not in player_fixed):
        player_fixed = player_fixed.replace(
            "    :restore_pip_layout\n",
            "    :restore_pip_layout\n" + PHONE_PIP_RESTORE_TRACE + "\n", 1,
        )
    # Champ d'état d'incrustation : la disposition téléphone le lit pour ne pas
    # réappliquer l'empilement pendant que la vidéo est en incrustation.
    # Champs d'état (incrustation + toggle chat) : écrits dans TOUS les cas
    # où ils manquent — même quand les méthodes sont déjà présentes, sinon un
    # arbre déjà patché garde des méthodes qui lisent un champ inexistant.
    # (Bug corrigé le 21/09 : la version précédente n'écrivait le champ que
    # dans la branche « arbre vierge », et un arbre déjà patché par la version
    # sans toggle se retrouvait avec 2 méthodes et 0 champ.)
    fields_block = ("\n\n.field private twouichPipActive:Z"
                    "\n.field private twouichChatHidden:Z"
                    "\n.field private twouichChatRestored:Z"
                    "\n.field private twouichLayoutWatch:"
                    "Lcom/twouich/phone/PhoneLayoutWatch;")
    if ".field private twouichPipActive:Z" not in player_fixed:
        player_fixed = player_fixed.replace(
            ".super Landroid/app/Activity;",
            ".super Landroid/app/Activity;" + fields_block,
            1,
        )
    if ".field private twouichChatHidden:Z" not in player_fixed:
        player_fixed = player_fixed.replace(
            ".field private twouichPipActive:Z",
            ".field private twouichPipActive:Z\n.field private twouichChatHidden:Z\n.field private twouichChatRestored:Z",
            1,
        )
    # Arbre déjà patché par la version qui n'avait que le champ d'état : le champ
    # de la relecture lui manque, et les méthodes qui le lisent rejetteraient la
    # classe entière (mieux vaut le poser que le découvrir à l'exécution).
    if ".field private twouichChatRestored:Z" not in player_fixed:
        player_fixed = player_fixed.replace(
            ".field private twouichChatHidden:Z",
            ".field private twouichChatHidden:Z\n.field private twouichChatRestored:Z",
            1,
        )
    # Veille de disposition : un arbre déjà patché par la version sans veille
    # n'a pas le champ — la disposition qui le lit rejetterait la classe entière.
    if ".field private twouichLayoutWatch:Lcom/twouich/phone/PhoneLayoutWatch;" not in player_fixed:
        player_fixed = player_fixed.replace(
            ".field private twouichChatRestored:Z",
            ".field private twouichChatRestored:Z\n"
            ".field private twouichLayoutWatch:Lcom/twouich/phone/PhoneLayoutWatch;",
            1,
        )
    # Toggle du chat : un arbre déjà patché par la version précédente ne
    # connaît pas le champ d'état — on retire alors les méthodes chat (elles
    # lisent ce champ, elles rejetteraient la classe) pour les repose ensuite.
    # Les regex sont ANCRÉES À LA FIN DU FICHIER (dernière occurrence = la
    # méthode ajoutée par nous, jamais une autre) : un .*? non ancré traversait
    # les frontières de méthodes et avalait les blocs voisins (constaté le
    # 21/09 : stacked et PiP disparus après un second passage).
    # Marqueur de version du câblage chat : la méthode repliée n'existe que
    # dans la version courante. Le test porte sur le texte LU DU DISQUE, jamais
    # sur la copie de travail — les champs et les méthodes y sont ajoutés juste
    # avant, et un test sur la copie conclurait « déjà fait » (piège du 21/09).
    chat_current = CHAT_REPAIR_ANCHOR in player_text
    if not chat_current:
        for sig in (
            ".method private twouichChatRestore()V",
            ".method private twouichChatTraces()Ljava/lang/String;",
            ".method private twouichChatCollapse()V",
            ".method private twouichChatApply(Z)V",
            ".method public twouichPhoneChatToggle(Landroid/view/View;)V",
        ):
            k = player_fixed.rfind(sig)
            if k < 0:
                continue
            e = player_fixed.find(".end method", k)
            if e > k:
                player_fixed = player_fixed[:k].rstrip() + "\n" + player_fixed[e + len(".end method"):]
    repaired_chat = False
    if not chat_current:
        player_fixed = player_fixed.rstrip() + "\n" + CHAT_METHODS.replace("\r\n", "\n").rstrip() + "\n"
        repaired_chat = True
    # Puis les méthodes lecteur/PiP si elles manquent encore (le test lit
    # player_fixed, donc APRÈS l'ajout des méthodes chat) — un seul ordre
    # possible : chat d'abord, lecteur ensuite, sinon le bloc lecteur écrit
    # sans les méthodes chat et la réparation les rejoue après (doublon).
    # Le toggle est déjà dans player_methods (une seule source) : la seule
    # décision d'écriture est celle du bloc lecteur — le if ci-dessous —, et
    # repaired_chat ne déclenche jamais une écriture qui doublerait la méthode.
    # Tests de présence par SIGNATURE de méthode, jamais par nom nu : les
    # commentaires des méthodes injectées citent leurs voisines, et un nom nu
    # dans un commentaire fait passer une méthode pour présente (constaté le
    # 21/09 : CHAT_METHODS mentionne la disposition empilée, le bloc lecteur
    # n'était plus jamais écrit, onPictureInPictureModeChanged disparaissait).
    # Le fade upstream masque un RecyclerView déjà noir sur fond noir. Le téléphone
    # reprend la main sur cette animation; les variantes TV gardent V0() intact.
    # On répare aussi les arbres de travail déjà greffés avant cette correction.
    phone_chat_guard_patched = False
    if ".method private twouichPhoneChatOwnsFade()Z" not in player_fixed:
        player_fixed = player_fixed.rstrip() + "\n" + PHONE_CHAT_OWN_FADE_METHOD.rstrip() + "\n"
        phone_chat_guard_patched = True
    fade_anchor = PHONE_CHAT_FADE_ANCHOR
    fade_guard = PHONE_CHAT_FADE_GUARD
    if player_fixed.count(fade_anchor) != 1:
        fail("ancre du fade chat V0() absente/ambiguë")
    fade_start = player_fixed.index(fade_anchor)
    fade_end = player_fixed.index(".end method", fade_start)
    fade_method = player_fixed[fade_start:fade_end]
    if "twouichPhoneChatOwnsFade()Z" not in fade_method:
        player_fixed = player_fixed.replace(fade_anchor, fade_guard, 1)
        phone_chat_guard_patched = True
    phone_chat_layout_patched = False
    if ".method private twouichPhoneStackedLayout()V" in player_fixed:
        signature = ".method private twouichPhoneStackedLayout()V"
        pattern = re.compile(
            r"(?ms)^" + re.escape(signature) + r".*?^\.end method$"
        )
        current_layout = pattern.search(player_fixed)
        canonical_layout = pattern.search(player_methods)
        if current_layout is None or canonical_layout is None:
            fail("méthode de disposition téléphone impossible à extraire")
        if current_layout.group(0) != canonical_layout.group(0):
            player_fixed = (player_fixed[:current_layout.start()]
                            + canonical_layout.group(0)
                            + player_fixed[current_layout.end():])
            phone_chat_layout_patched = True
    # Veille : le service suit le lecteur. onResume est normalisé plus haut,
    # donc ce passage ne peut plus ajouter un second démarrage du service.
    player_fixed, service_calls = _patch_playback_calls(player_fixed)
    # Passerelle publique de la veille : un arbre déjà canonique mais qui ne
    # l'aurait pas recevrait un invoke non résolu (NoSuchMethodError) au
    # premier changement de boîte — forcer l'écriture quand elle manque.
    relayout_missing = ".method public twouichPhoneRelayout()V" not in player_fixed
    if ".method private twouichPhoneStackedLayout()V" not in player_fixed:
        write_player(player_fixed.rstrip() + "\n"
                     + player_methods.replace("\r\n", "\n").rstrip() + "\n"
                     + pip_methods.replace("\r\n", "\n").rstrip() + "\n")
        log("smartphone : lecteur empilé vidéo en haut, chat puis saisie en bas")
        log("smartphone : picture-in-picture branché sur le lecteur")
    # PiP absent du fichier : on l'ajoute, et rien d'autre — les méthodes chat
    # sont déjà dans player_fixed (nettoyage puis ajout ci-dessus), les
    # réécrire ici les dupliquerait et apktool refuserait le fichier.
    elif ".method public twouichPhonePip(Landroid/view/View;)V" not in player_fixed:
        write_player(player_fixed.rstrip() + "\n"
                     + pip_methods.replace("\r\n", "\n").rstrip() + "\n")
        log("smartphone : picture-in-picture branché sur le lecteur")
    elif repaired_chat:
        # Arbre écrit par la version précédente : méthodes chat retirées puis
        # reposées, garde du chat replié ajouté — on écrit l'état corrigé.
        write_player(player_fixed)
        log("smartphone : chat repliable rebranché sur le lecteur (réparation)")
    elif (player_fixed != player_text or tv_guard_count or screen_off_patched
          or phone_back_patched or back_method_added or phone_k3_patched
          or phone_focus_patched
          or service_calls or resume_normalized or send_added or phone_chat_guard_patched
          or phone_chat_layout_patched or relayout_missing):
        write_player(player_fixed)
        log("smartphone : correction des paramètres du lecteur empilé")
    else:
        log("déjà appliqué : lecteur empilé smartphone")

    # Empreinte des greffes écrites dans ce lecteur (cf. STAMP_SUFFIX) : le texte
    # des gabarits, jamais le fichier — réparer un arbre ancien ne la change pas,
    # modifier un gabarit si.
    global GREFFE_FINGERPRINT
    GREFFE_FINGERPRINT = hashlib.sha256(
        "\n".join((CHAT_METHODS, player_methods, pip_methods, TV_INTERFACE_METHOD,
                    PHONE_CHAT_OWN_FADE_METHOD, PHONE_CHAT_FADE_GUARD,
                    PHONE_CHAT_LAYOUT_VISIBLE, PHONE_SCREEN_OFF_GUARD,
                    PHONE_SCREEN_OFF_KEPT, PHONE_BACK_METHOD, PHONE_BACK_TV_NEW,
                    PHONE_BACK_PHONE, PHONE_K3_GUARD)).encode("utf-8")
    ).hexdigest()

    values = decoded / "res/values/dimens.xml"
    if not values.is_file():
        fail(f"ressources dimens absentes : {values}")
    dims = values.read_text(encoding="utf-8")
    dim = '<dimen name="twouich_phone_chat_height">280dp</dimen>'
    # Détection par NOM, pas par la ligne littérale : un arbre redécodé écrit
    # la valeur en `280.0dp` (aapt2), et une comparaison exacte y insérait une
    # SECONDE définition — `duplicate value for resource`, donc build impossible
    # depuis le repli `BASELINE_URL`.
    if 'name="twouich_phone_chat_height"' not in dims:
        insertion = "\n    " + dim
        anchor = "</resources>"
        if anchor not in dims:
            fail("fin de res/values/dimens.xml introuvable")
        values.write_text(dims.replace(anchor, insertion + "\n" + anchor, 1), encoding="utf-8")
        log("smartphone : hauteur de chat tactile 280dp")
    else:
        log("déjà appliqué : dimension du chat smartphone")

def patch_smartphone_headers(decoded: pathlib.Path) -> None:
    """Sur téléphone, replie le panneau latéral Leanback au profit des rangées.

    `MainFragment` force HEADERS_ENABLED : sur un téléphone, la colonne de navigation
    du BrowseSupportFragment occupe alors ~70 % de la largeur (mesuré : `[0,0][852,2504]`
    sur un écran de 1220 px), ne laissant aux cartes qu'une bande de 362 px — un tap y
    déplace la mise en page (repli du panneau) au lieu d'ouvrir la carte. HEADERS_HIDDEN
    laisse les rangées occuper toute la largeur : elles deviennent utilisables au doigt.

    **Ce que le repli fait perdre, mesuré le 05/10/2026 sur BlueStacks (API 33) :** le
    panneau n'est plus atteignable du tout. La touche retour ne le révèle PAS — elle Ferme l'activité (après
    `KEYCODE_BACK` on se retrouve sur le lanceur) — et `KEYCODE_MENU` n'ouvre rien. L'accueil au doigt n'expose alors que cinq éléments cliquables : `title_orb`,
    `title_text` et les trois entrées de notre barre basse. Les entrées du panneau
    (**Logout**, About, Changelog, Privacy policy, Preview audio) et celles du menu Leanback
    (**Refresh**, Login with Turbo, Test) sont donc inatteignables au doigt.

    Le seuil 600dp est celui d'Android : au-delà (TV, grande tablette) le comportement
    d'origine est conservé à l'identique.
    """
    path = decoded / "smali_classes2/com/s0und/s0undtv/fragments/MainFragment.smali"
    if not path.is_file():
        fail(f"fragment principal absent : {path}")
    text = path.read_text(encoding="utf-8")
    # Un Fragment n'est pas un Context : ses accesseurs sont obfusqués par R8 et un
    # appel littéral à getResources() sur la classe parente lève un NoSuchMethodError
    # au démarrage (crash observé sur appareil). On passe donc par B1(), qui est
    # requireContext() dans l'arbre décodé, puis par le Context obtenu.
    context_lookup = (
        "    invoke-virtual {p0}, Landroidx/fragment/app/f;->B1()Landroid/content/Context;\n"
        "    move-result-object v0\n"
        "    invoke-virtual {v0}, Landroid/content/Context;->getResources()"
        "Landroid/content/res/Resources;\n"
        "    move-result-object v0\n"
    )
    broken_lookup = (
        "    invoke-virtual {p0}, Landroidx/fragment/app/f;->getResources()"
        "Landroid/content/res/Resources;\n"
        "    move-result-object v0\n"
    )
    # États de setHeadersState dans le Leanback embarqué (mesurés le 19/09 dans la
    # table de branchement de BrowseSupportFragment.N2) : 1 (DISABLED) et 2
    # (ENABLED) laissent le panneau VISIBLE — 2 est l'état TV d'origine — et seul
    # 3 (HIDDEN) le met en GONE. Passer 1 sur téléphone laissait donc le panneau
    # déployé sur 852 px et écrasait les rangées dans une bande de 362 px.
    helper = (
        "\n\n.method private twouichPhoneHeadersState()I\n"
        "    .locals 3\n"
        + context_lookup +
        "    invoke-virtual {v0}, Landroid/content/res/Resources;->getConfiguration()"
        "Landroid/content/res/Configuration;\n"
        "    move-result-object v0\n"
        "    iget v1, v0, Landroid/content/res/Configuration;->uiMode:I\n"
        "    and-int/lit8 v1, v1, 0xf\n"
        "    const/4 v2, 0x4\n"
        # `if-eq` : le mode TV (type 4) deploie le panneau. Avec `if-ne`,
        # c'est un TELEPHONE qui le recevait deploye — la regression d'UX
        # corrigee le 19/09 — et une Freebox 540 dp qui perdait sa colonne.
        "    if-eq v1, v2, :cond_twouich_tv_headers\n"
        "    iget v1, v0, Landroid/content/res/Configuration;->smallestScreenWidthDp:I\n"
        "    const/16 v2, 0x258\n"
        "    if-ge v1, v2, :cond_twouich_tv_headers\n"
        "    const/4 v2, 0x3\n"
        "    return v2\n"
        ":cond_twouich_tv_headers\n"
        "    const/4 v2, 0x2\n"
        "    return v2\n"
        ".end method\n"
    )
    broken_state = (
        "    if-ge v0, v1, :cond_twouich_tv_headers\n"
        "    const/4 v2, 0x1\n"
    )
    fixed_state = (
        "    if-ge v0, v1, :cond_twouich_tv_headers\n"
        "    const/4 v2, 0x3\n"
    )
    call_old = "    invoke-virtual {p0, v3}, Landroidx/leanback/app/f;->N2(I)V"
    # Dalvik refuse invoke-virtual sur une méthode privée de la même classe : il
    # faut invoke-direct, sinon la classe entière est rejetée par le vérificateur
    # (VerifyError au démarrage). Le move-result doit rester collé à l'appel.
    call_direct = "    invoke-direct {p0}, Lcom/s0und/s0undtv/fragments/MainFragment;"
    call_new = (call_direct + "->twouichPhoneHeadersState()I\n\n    move-result v0\n\n"
                "    invoke-virtual {p0, v0}, Landroidx/leanback/app/f;->N2(I)V")
    # Réparation d'une version antérieure fautive (invoke-virtual + comparaison
    # inversée), pour que « relancer patch.py » suffise à assainir un arbre déjà patché.
    text = text.replace(
        "    invoke-virtual {p0}, Lcom/s0und/s0undtv/fragments/MainFragment;"
        "->twouichPhoneHeadersState()I",
        call_direct + "->twouichPhoneHeadersState()I",
    ).replace(
        "if-lt v0, v1, :cond_twouich_tv_headers",
        "if-ge v0, v1, :cond_twouich_tv_headers",
    )
    # Réparation du helper écrit dans une version antérieure, dont l'accès aux
    # ressources faisait planter l'application au démarrage, et dont l'état 1
    # (DISABLED) laissait le panneau TV déployé sur téléphone.
    if broken_lookup in text:
        text = text.replace(broken_lookup, context_lookup)
    # Arbre ecrit avant le 21/09 : le helper testait les seuls dp. Un
    # televiseur 1080p (540 dp) y passait pour un telephone et perdait sa
    # colonne de navigation. On remplace le test, garde par garde.
    dp_only_guard = (
        "    iget v0, v0, Landroid/content/res/Configuration;->smallestScreenWidthDp:I\n"
        "    const/16 v1, 0x258\n"
        "    const/4 v2, 0x2\n"
        "    if-ge v0, v1, :cond_twouich_tv_headers\n"
        "    const/4 v2, 0x3\n"
        ":cond_twouich_tv_headers\n"
        "    return v2\n"
    )
    tv_mode_guard = (
        "    iget v1, v0, Landroid/content/res/Configuration;->uiMode:I\n"
        "    and-int/lit8 v1, v1, 0xf\n"
        "    const/4 v2, 0x4\n"
        # `if-eq` : le mode TV (type 4) deploie le panneau. Avec `if-ne`,
        # c'est un TELEPHONE qui le recevait deploye — la regression d'UX
        # corrigee le 19/09 — et une Freebox 540 dp qui perdait sa colonne.
        "    if-eq v1, v2, :cond_twouich_tv_headers\n"
        "    iget v1, v0, Landroid/content/res/Configuration;->smallestScreenWidthDp:I\n"
        "    const/16 v2, 0x258\n"
        "    if-ge v1, v2, :cond_twouich_tv_headers\n"
        "    const/4 v2, 0x3\n"
        "    return v2\n"
        ":cond_twouich_tv_headers\n"
        "    const/4 v2, 0x2\n"
        "    return v2\n"
    )
    if dp_only_guard in text:
        text = text.replace(dp_only_guard, tv_mode_guard, 1)
        log("smartphone : panneau lateral — mode TV lu dans le mode systeme")
    if broken_state in text:
        text = text.replace(broken_state, fixed_state, 1)
    if "twouichPhoneHeadersState" in text:
        if call_old in text:
            text = text.replace(call_old, call_new, 1)
            path.write_text(text, encoding="utf-8", newline="\n")
            log("smartphone : appel du calcul d'état du panneau corrigé")
        elif text != path.read_text(encoding="utf-8"):
            path.write_text(text, encoding="utf-8", newline="\n")
            log("smartphone : panneau latéral assaini (invoke-direct)")
        else:
            log("déjà appliqué : état du panneau latéral selon la taille d'écran")
        return
    if call_old not in text:
        fail("appel setHeadersState introuvable dans MainFragment — cible changée")
    text = text.replace(call_old, call_new, 1)
    text = text.rstrip() + "\n" + helper + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")
    log("smartphone : panneau latéral replié au profit des rangées (HEADERS_HIDDEN)")

def patch_phone_login(decoded: pathlib.Path, here: pathlib.Path) -> None:
    """Rend la connexion Twitch atteignable au doigt, téléphone seul (OAuth).

    Le bandeau d'en-tête « Login to use the app » devient un bouton qui appelle
    le chemin de connexion déjà présent dans l'app. Une TV n'est jamais touchée :
    le garde `twouichPhoneHeadersState()` la fait sortir avant tout accès à une
    vue, et le listener n'est posé que dans la branche qui affiche ce bandeau —
    donc jamais pour un utilisateur connecté, ni en mode télévision.
    """
    print("[1j2/5] Connexion Twitch au doigt (bandeau d'en-tête, téléphone seul)")
    listener_source = here / "smali" / "com" / "twouich" / "phone" / "PhoneLoginOnClick.smali"
    if not listener_source.is_file():
        fail(f"listener de connexion absent : {listener_source}")
    listener = (decoded / "smali_classes2" / "com" / "twouich" / "phone"
                / "PhoneLoginOnClick.smali")
    listener.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(listener_source, listener)

    path = decoded / "smali_classes2/com/s0und/s0undtv/fragments/MainFragment.smali"
    if not path.is_file():
        fail(f"fragment principal absent : {path}")
    text = path.read_text(encoding="utf-8")
    if "twouichPhoneLoginBind()V" in text and LOGIN_LISTENER in text:
        log("déjà appliqué : bandeau de connexion cliquable au doigt")
        return
    if text.count(LOGIN_TITLE_MARKER) != 1:
        fail(f"pose du bandeau de connexion introuvable dans MainFragment "
             f"({text.count(LOGIN_TITLE_MARKER)} fois) — cible changée")
    title = text.index(LOGIN_TITLE_MARKER)
    tail = text.find("    return-void\n", title)
    if tail < 0:
        fail("retour de la branche du bandeau de connexion introuvable — "
             "cible changée")
    text = text[:tail] + LOGIN_BIND_CALL + text[tail:]
    text = text.rstrip() + "\n" + LOGIN_METHODS + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")
    log("smartphone : bandeau « Login to use the app » cliquable (mode TV exclu)")
    log(f"copié : PhoneLoginOnClick.smali")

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

def patch_smartphone_tap(decoded: pathlib.Path) -> None:
    """Traduit un tap sur une carte Leanback en clic, sur téléphone seulement.

    Constat sur appareil (19/09, 1220×2712) : le premier appui sur une carte ne
    fait que déplacer la sélection — la carte n'est activée qu'au second appui,
    ce qui rend les rangées inutilisables au doigt. On branche donc TapClick à
    l'entrée de BaseGridView.dispatchTouchEvent : un tap déclenche le même clic
    que la touche OK du D-pad.

    Le D-pad n'émet aucun MotionEvent, et TapClick laisse tout passer au-delà de
    600 dp de plus petit côté : la télévision garde le comportement d'origine.
    """
    print("[1f/5] UX smartphone (tap → clic sur les cartes Leanback)")
    path = find_base_grid(decoded)
    text = path.read_text(encoding="utf-8")
    head_old = ".method public dispatchTouchEvent(Landroid/view/MotionEvent;)Z\n    .locals 1\n"
    head_new = (".method public dispatchTouchEvent(Landroid/view/MotionEvent;)Z\n"
                "    .locals 3\n"
                "\n"
                "    # Twouich : un tap vaut un clic (téléphone uniquement).\n"
                + TAP_HOOK_CALL + "\n"
                "\n"
                "    move-result v0\n"
                "\n"
                f"    if-eqz v0, {TAP_HOOK_LABEL}\n"
                "\n"
                "    const/4 v0, 0x1\n"
                "\n"
                "    return v0\n"
                "\n"
                f"{TAP_HOOK_LABEL}\n")
    if TAP_HOOK_CALL in text:
        log(f"déjà appliqué : tap → clic dans {path.name} (dispatchTouchEvent)")
        return
    if head_old not in text:
        fail(f"en-tête de dispatchTouchEvent introuvable dans {path.name} — cible changée")
    text = text.replace(head_old, head_new, 1)
    path.write_text(text, encoding="utf-8", newline="\n")
    log(f"injecté : tap → clic en tête de dispatchTouchEvent ({path.name})")

def install_phone_assets(decoded: pathlib.Path, here: pathlib.Path) -> None:
    """Pose les ressources propres au téléphone : icônes de la barre basse + teinte inactive.

    Le thème upstream ne fournit pas d'icône d'onglet « Accueil » : la barre
    basse reste donc plate et sans repère visuel. Les vectoriels sont dédiés
    (ils ne remplacent aucune ressource existante) et la teinte inactive est une
    couleur, pour qu'un changement de thème reste possible.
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

    colors = decoded / "res" / "values" / "colors.xml"
    if not colors.is_file():
        fail(f"ressources de couleurs absentes : {colors}")
    text = colors.read_text(encoding="utf-8")
    if "twouich_phone_nav_inactive" not in text:
        anchor = "</resources>"
        if anchor not in text:
            fail("fin de res/values/colors.xml introuvable")
        color = '<color name="twouich_phone_nav_inactive">#ffd9d9d9</color>'
        colors.write_text(text.replace(anchor, "    " + color + "\n" + anchor, 1),
                          encoding="utf-8")
        log("smartphone : teinte des onglets inactifs")
    else:
        log("déjà appliqué : teinte des onglets inactifs")

def patch_smartphone_pip(decoded: pathlib.Path) -> None:
    """Branche le picture-in-picture sur le lecteur téléphone.

    Trois choses, et rien de plus : l'activité se déclare compatible PiP, elle
    annonce qu'elle gère elle-même les changements de taille — sans quoi Android
    la recrée à chaque entrée en incrustation, donc le direct repart de zéro —,
    et le lecteur téléphone reçoit un bouton dédié. Le layout TV n'est pas
    touché : son lecteur garde ses contrôles d'origine.
    """
    print("[1h/5] UX smartphone (picture-in-picture)")
    manifest = decoded / "AndroidManifest.xml"
    text = manifest.read_text(encoding="utf-8")
    activity = re.search(r'<activity[^>]*PlayerActivity[^>]*>', text)
    if activity is None:
        fail("activité lecteur introuvable dans AndroidManifest.xml")
    element = activity.group(0)
    new_element = element
    if "android:supportsPictureInPicture" not in new_element:
        new_element = new_element.replace(
            'android:name="com.s0und.s0undtv.activities.PlayerActivity"',
            'android:name="com.s0und.s0undtv.activities.PlayerActivity"'
            ' android:supportsPictureInPicture="true"',
            1,
        )
    if "android:configChanges=" not in new_element:
        fail("PlayerActivity sans android:configChanges — cible changée")
    for change in ("screenSize", "smallestScreenSize", "screenLayout", "orientation"):
        new_element = re.sub(
            r'android:configChanges="([^"]*)"',
            lambda m: m.group(0) if change in m.group(1).split("|")
            else f'android:configChanges="{m.group(1)}|{change}"',
            new_element, count=1,
        )
    if new_element != element:
        manifest.write_text(text.replace(element, new_element, 1), encoding="utf-8")
        log("smartphone : lecteur déclaré compatible picture-in-picture")
    else:
        log("déjà appliqué : picture-in-picture déclaré")

    phone = decoded / "res/layout/activity_player.xml"
    if not phone.is_file():
        fail(f"layout lecteur absent : {phone}")
    source = phone.read_text(encoding="utf-8")
    # Le bouton PiP est MASQUÉ par défaut : il ne doit pas flotter sur la vidéo
    # en lecture normale. Le bouton Options du compositeur (twouichPhoneToggleControls)
    # le fait réapparaître avec la grille de contrôles upstream.
    if "twouich_phone_pip" in source:
        # Arbre déjà patché avant le masquage par défaut : réparer l'attribut
        # sans reposer la vue.
        tag = re.search(
            r'<ImageButton android:id="@\+id/twouich_phone_pip"[^>]*/>',
            source, re.DOTALL,
        )
        if tag is None:
            fail("bouton picture-in-picture présent mais introuvable dans le layout")
        if 'android:visibility="gone"' not in tag.group(0):
            fixed = tag.group(0)
            if "android:visibility=" in fixed:
                fixed = re.sub(r'android:visibility="[^"]*"',
                               'android:visibility="gone"', fixed, count=1)
            else:
                fixed = fixed.replace(
                    'android:id="@+id/twouich_phone_pip"',
                    'android:id="@+id/twouich_phone_pip"\n'
                    '        android:visibility="gone"', 1,
                )
            source = source[:tag.start()] + fixed + source[tag.end():]
            phone.write_text(source, encoding="utf-8")
            log("smartphone : bouton picture-in-picture masqué par défaut (réparation)")
        else:
            log("déjà appliqué : bouton picture-in-picture")
        return
    anchor = ('(<ImageView android:id="@id/BackgroundCardImage"[^>]*/>\s*'
              '</com\.google\.android\.exoplayer2\.ui\.StyledPlayerView>)')
    button = ('\n    <ImageButton android:id="@+id/twouich_phone_pip"\n'
              '        android:visibility="gone"\n'
              '        android:layout_width="48dp" android:layout_height="48dp"\n'
              '        android:layout_alignTop="@id/ExoPlayer" android:layout_alignEnd="@id/ExoPlayer"\n'
              '        android:layout_marginTop="8dp" android:layout_marginEnd="8dp"\n'
              '        android:padding="12dp" android:scaleType="fitCenter"\n'
              '        android:background="#66000000" android:src="@drawable/twouich_ic_pip"\n'
              '        android:contentDescription="Picture-in-picture"\n'
              '        android:onClick="twouichPhonePip" />')
    new, count = re.subn(anchor, lambda m: m.group(1) + button, source, count=1)
    if count != 1:
        fail("lecteur vidéo principal introuvable dans activity_player.xml — cible changée")
    phone.write_text(new, encoding="utf-8")
    log("smartphone : bouton picture-in-picture posé sur la vidéo")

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

def remove_phone_quick_action_layout(layout: str) -> str:
    """Retire la rangée A propos/Vie privée/Nouveautés/Déconnexion du shell mobile."""
    marker = '<LinearLayout android:id="@+id/twouich_phone_act_bar"'
    if marker not in layout:
        return layout
    expected_ids = tuple(f'twouich_phone_act_{name}'
                         for name in ("about", "privacy", "changelog", "logout"))
    if any(layout.count(item) != 1 for item in expected_ids):
        fail("rangée des quatre raccourcis téléphone partielle ou dupliquée dans le layout")
    start = layout.index(marker)
    row_end = layout.find("</LinearLayout>", start)
    divider_start = layout.find(
        '<View android:layout_width="match_parent" android:layout_height="1dp"', row_end
    )
    divider_end = layout.find("/>", divider_start)
    if min(row_end, divider_start, divider_end) < 0:
        fail("rangée des quatre raccourcis téléphone incomplète — adapter le patch")
    cleaned = layout[:start] + layout[divider_end + 2:]
    if any(item in cleaned for item in expected_ids):
        fail("suppression de la rangée des raccourcis téléphone incomplète — adapter le patch")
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

    values = decoded / "res" / "values" / "dimens.xml"
    dimens = values.read_text(encoding="utf-8")
    original = dimens
    for name, (upstream, phone) in PHONE_CHANNEL_DIMENS.items():
        up_line = f'<dimen name="{name}">{upstream}</dimen>'
        ph_line = f'<dimen name="{name}">{phone}</dimen>'
        if ph_line in dimens:
            continue
        if up_line not in dimens:
            fail(f"dimen {name} absente ou modifiée dans values/dimens.xml — "
                 f"l'amont a changé, adapter le patch")
        dimens = dimens.replace(up_line, ph_line, 1)
    if dimens != original:
        # newline="" : le fichier est en CRLF, le traduire à nouveau produirait\r\n\r\n.
        values.write_text(dimens, encoding="utf-8", newline="")
        log("smartphone : bandeau 16:9 et colonne de gauche sur l'écran de chaîne")

    for qualifier in TV_DIMEN_QUALIFIERS:
        target = decoded / "res" / qualifier / "dimens.xml"
        target.parent.mkdir(parents=True, exist_ok=True)
        current = (target.read_text(encoding="utf-8") if target.is_file()
                   else '<?xml version="1.0" encoding="utf-8"?>\n<resources>\n</resources>\n')
        addition = ""
        for name, (upstream, _phone) in PHONE_CHANNEL_DIMENS.items():
            line = f'    <dimen name="{name}">{upstream}</dimen>'
            if f'<dimen name="{name}">' in current:
                continue
            addition += line + "\n"
        if addition:
            closing = current.rfind("</resources>")
            if closing < 0:
                fail(f"balise </resources> absente de res/{qualifier}/dimens.xml")
            current = current[:closing] + addition + current[closing:]
            target.write_text(current, encoding="utf-8", newline="")
            log(f"dimens TV conservés : res/{qualifier}/dimens.xml")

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

def patch_smartphone_navigation(decoded: pathlib.Path, here: pathlib.Path) -> None:
    """Ajoute une navigation tactile au shell téléphone, sans modifier le shell TV."""
    print("[1e/5] UX smartphone (navigation tactile)")
    phone = decoded / "res/layout/activity_main.xml"
    if not phone.is_file():
        fail(f"layout principal absent : {phone}")
    install_tv_layout(decoded, here, "activity_main.xml")

    # Barre basse sobre : fond opaque de la marque, hairline de séparation et trois
    # libellés — plus aucune « bouton Android » grise par défaut, qui jurait avec le
    # thème sombre du lecteur et de l'accueil.
    layout = """<?xml version="1.0" encoding="utf-8"?>
<FrameLayout xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent" android:layout_height="match_parent"
    android:background="@color/black">
    <fragment android:name="com.s0und.s0undtv.fragments.MainFragment"
        android:id="@id/main_browse_fragment" android:layout_width="match_parent"
        android:layout_height="match_parent" android:layout_marginBottom="62dp" />
    <LinearLayout android:id="@+id/twouich_phone_nav_bar"
        android:layout_width="match_parent" android:layout_height="56dp"
        android:layout_gravity="bottom" android:orientation="vertical"
        android:background="@drawable/twouich_phone_nav_bg" android:elevation="16dp">
        <View android:layout_width="match_parent" android:layout_height="1dp"
            android:background="#2a2a2e" />
        <LinearLayout android:layout_width="match_parent" android:layout_height="55dp"
            android:orientation="horizontal" android:baselineAligned="false">
            <TextView android:id="@+id/twouich_phone_nav_home"
                android:layout_width="0dp" android:layout_height="match_parent" android:layout_weight="1"
                android:gravity="center" android:text="Accueil" android:textSize="11sp"
                android:drawableTop="@drawable/twouich_ic_home" android:drawablePadding="4dp"
                android:drawableTint="@color/theme_purple_bright"
                android:textColor="@color/theme_purple_bright" android:ellipsize="end" android:maxLines="1"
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
                android:gravity="center" android:text="Reglages" android:textSize="11sp"
                android:drawableTop="@drawable/twouich_ic_settings" android:drawablePadding="4dp"
                android:drawableTint="@color/twouich_phone_nav_inactive"
                android:textColor="@color/twouich_phone_nav_inactive" android:ellipsize="end" android:maxLines="1"
                android:background="?android:attr/selectableItemBackground"
                android:clickable="true" android:focusable="true"
                android:contentDescription="Reglages" android:onClick="twouichPhoneSettings" />
        </LinearLayout>
    </LinearLayout>
</FrameLayout>
"""
    legacy_layout = phone.read_text(encoding="utf-8")
    if "twouich_phone_act_bar" in legacy_layout:
        legacy_layout = remove_phone_quick_action_layout(legacy_layout)
        phone.write_text(legacy_layout, encoding="utf-8", newline="\n")
        log("smartphone : ancienne rangée de quatre raccourcis retirée")
    if phone.read_text(encoding="utf-8") != layout:
        phone.write_text(layout, encoding="utf-8", newline="\n")
        log("smartphone : shell tactile avec navigation basse épurée")
    else:
        log("déjà appliqué : shell tactile smartphone")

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
