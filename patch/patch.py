#!/usr/bin/env python3
"""
patch.py — applique les modifications Twouich sur l'arbre apktool de S0undTV.

Source de vérité : ce script + patch/smali/. Il est idempotent (relancer ne
casse rien) et *échoue bruyamment* si un motif attendu a disparu, pour qu'un
changement en amont (nouvelle beta) ne passe jamais inaperçu.

Usage : build.sh est l'appelant normal, et il passe les valeurs du livrable.
Sans --version-code/--version-name/--apk-name, on reprend celles de l'arbre
(appel d'un contrôle d'idempotence, pas d'un livrable).
    python patch.py --decoded <arbre> --release-date <AAA.MM.JJ> [valeurs du livrable]
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import pathlib
import re
import shutil
import sys

# Console Windows (cp1252) : sans cela, les flèches/accents cassent le script.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

REPO = "Endymi0n74/Twouich"
UPSTREAM = "S0und/S0undTV"

# ── Étape 1 : greffon anti-pub ────────────────────────────────────────────

# Géométrie du lecteur empilé (téléphone). La vidéo 16:9 se calcule depuis la
# LARGEUR : au-delà de la hauteur disponible le chat recevait une hauteur
# négative (mesuré le 20/09 à 1920×899 : vidéo écrasée, chat à 0 px). Deux
# corrections ont eu lieu — plafonner la vidéo, puis refuser l'empilement quand
# la place restante ne vaut pas un tiers de la hauteur (paysage) — et les deux
# formes antérieures sont réparées au passage.
PHONE_GEO_OLD_TAIL = ("    const/16 v11, 0x70\n"
                      "    sub-int v7, v9, v10\n"
                      "    sub-int/2addr v7, v11\n")
PHONE_GEO_CLAMPED_TAIL_OLD = PHONE_GEO_OLD_TAIL.replace(
    "    const/16 v11, 0x70\n",
    "    const/16 v11, 0x70\n    sub-int v7, v9, v11\n"
    "    if-ge v10, v7, :twouich_phone_video_fits\n    move v10, v7\n"
    ":twouich_phone_video_fits\n",
)
PHONE_GEO_ROOM_BLOCK = ("    const/4 v3, 0x3\n"
                        "    div-int v3, v9, v3\n"
                        "    if-ge v7, v3, :twouich_phone_room\n"
                        "    goto :return_phone_layout\n"
                        ":twouich_phone_room\n")
PHONE_GEO_COMPOSER_HEIGHT = (
    "    invoke-virtual {v6}, Landroid/view/View;->getHeight()I\n"
    "    move-result v11\n"
    "    if-nez v11, :phone_composer_height_ready\n"
    "    iget v11, v7, Landroid/util/DisplayMetrics;->density:F\n"
    "    const/high16 v3, 0x42800000\n"  # repli 64dp avant la première mesure
    "    mul-float v11, v11, v3\n"
    "    float-to-int v11, v11\n"
    "    :phone_composer_height_ready\n"
)
PHONE_GEO_COMPOSER_HEIGHT_LANDSCAPE = PHONE_GEO_COMPOSER_HEIGHT.replace(
    ":phone_composer_height_ready", ":phone_landscape_composer_height_ready")
# Forme livree jusqu'a la v1.0.28 (aucun minimum de hauteur pour la video) :
# uniquement pour migrer un arbre deja patche.
PHONE_GEO_NO_HALF_CLAMPED_TAIL = (
    PHONE_GEO_COMPOSER_HEIGHT
    + "    sub-int v7, v9, v11\n"
    "    if-lt v10, v7, :twouich_phone_video_fits\n"
    "    move v10, v7\n"
    "    :twouich_phone_video_fits\n"
    "    sub-int v7, v9, v10\n"
    "    sub-int/2addr v7, v11\n"
)
PHONE_GEO_NO_HALF_TAIL = PHONE_GEO_NO_HALF_CLAMPED_TAIL + PHONE_GEO_ROOM_BLOCK
# La video garde le 16:9 calcule depuis la largeur (environ un quart de la
# hauteur sur un telephone 20:9) : aucun agrandissement, aucun recadrage.
# Mesure du 08/11 : imposer la moitie de l'ecran avec `resize_mode="zoom"`
# agrandissait l'image ~2x et rognait la moitie des cotes — rendu casse.
PHONE_GEO_CLAMPED_TAIL = PHONE_GEO_NO_HALF_CLAMPED_TAIL
PHONE_GEO_TAIL = PHONE_GEO_CLAMPED_TAIL + PHONE_GEO_ROOM_BLOCK
# Formes de travail des 07-08/11 (minimum de moitie d'ecran, en zoom), jamais
# publiees : uniquement pour reparer un arbre deja patche. Deux polarites et
# deux references (ecran physique, zone utile) ont ete essayees.
PHONE_GEO_HALF_CLAMPED_TAIL = (
    PHONE_GEO_COMPOSER_HEIGHT
    + "    iget v3, v7, Landroid/util/DisplayMetrics;->heightPixels:I\n"
    "    div-int/lit8 v3, v3, 0x2\n"
    "    if-ge v10, v3, :twouich_phone_video_half\n"
    "    move v10, v3\n"
    "    :twouich_phone_video_half\n"
    "    sub-int v7, v9, v11\n"
    "    if-lt v10, v7, :twouich_phone_video_fits\n"
    "    move v10, v7\n"
    "    :twouich_phone_video_fits\n"
    "    sub-int v7, v9, v10\n"
    "    sub-int/2addr v7, v11\n"
)
PHONE_GEO_HALF_TAIL = PHONE_GEO_HALF_CLAMPED_TAIL + PHONE_GEO_ROOM_BLOCK
PHONE_GEO_HALF_USABLE_CLAMPED_TAIL = PHONE_GEO_HALF_CLAMPED_TAIL.replace(
    "    iget v3, v7, Landroid/util/DisplayMetrics;->heightPixels:I\n"
    "    div-int/lit8 v3, v3, 0x2\n",
    "    const/4 v3, 0x2\n"
    "    div-int v3, v9, v3\n",
)
PHONE_GEO_HALF_USABLE_TAIL = PHONE_GEO_HALF_USABLE_CLAMPED_TAIL + PHONE_GEO_ROOM_BLOCK
PHONE_GEO_HALF_LT_CLAMPED_TAIL = PHONE_GEO_HALF_USABLE_CLAMPED_TAIL.replace(
    "if-ge v10, v3, :twouich_phone_video_half",
    "if-lt v10, v3, :twouich_phone_video_half",
)
PHONE_GEO_HALF_LT_TAIL = PHONE_GEO_HALF_LT_CLAMPED_TAIL + PHONE_GEO_ROOM_BLOCK
# Variante à hauteur de saisie fixe : uniquement pour migrer un arbre déjà patché.
PHONE_GEO_PREVIOUS_CLAMPED_TAIL = (
    "    const/16 v11, 0x70\n"
    "    sub-int v7, v9, v11\n"
    "    if-lt v10, v7, :twouich_phone_video_fits\n"
    "    move v10, v7\n"
    "    :twouich_phone_video_fits\n"
    "    sub-int v7, v9, v10\n"
    "    sub-int/2addr v7, v11\n"
)
PHONE_GEO_PREVIOUS_TAIL = PHONE_GEO_PREVIOUS_CLAMPED_TAIL + PHONE_GEO_ROOM_BLOCK

# --- Incrustation (picture-in-picture) ---------------------------------------
# Le 20/09, l'acceptation PiP sur le téléphone a montré la barre « Envoyer un
# message » tracée sur le bas de la FENÊTRE D'INCRUSTATION : l'entrée en PiP fait
# perdre le focus et change la configuration, et chacun de ces rappels
# réappliquait l'empilement APRÈS le masquage posé par le rappel PiP. La
# disposition téléphone refuse donc de s'appliquer tant que l'état d'incrustation
# — un champ d'instance écrit en tête du rappel — est vrai. Ces textes servent à
# la fois au bloc injecté et à la réparation d'un arbre déjà patché : une seule
# source, donc pas de dérive entre les deux chemins.
PHONE_PIP_STATE_WRITE = (
    "\n"
    "    # L'état est écrit AVANT tout le reste : les rappels de perte de focus et de\n"
    "    # changement de configuration qui accompagnent la transition lisent ce champ\n"
    "    # (garde en tête de twouichPhoneStackedLayout).\n"
    "    iput-boolean p1, p0, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichPipActive:Z\n"
)
# Needle exacte : « iput-boolean p1, p0, » tout court apparait déjà dans le code
# upstream (champ a2 de PlayerActivity), donc un test d'absence sur ce préfixe
# concluait « déjà écrit » et l'état n'était jamais posé — vu à la compilation du
# 20/09. Le nom du champ rend le test non ambigu.
PHONE_PIP_STATE_NEEDLE = ("iput-boolean p1, p0, Lcom/s0und/s0undtv/activities/"
                          "PlayerActivity;->twouichPipActive:Z")
# Polarity du garde de twouichPhoneView : « if-nez v0, :no_phone_view » sautait
# vers le retour nul dès que l'identifiant ETAIT trouve, donc la vue n'etait
# jamais rendue — le rappel PiP sortait aussitôt sur ses trois `if-eqz` et ne
# masquait rien (chat et saisie traces sur la video, mesures du 20/09).
PHONE_PIP_VIEW_OLD = "    if-nez v0, :no_phone_view"
PHONE_PIP_VIEW_NEW = "    if-eqz v0, :no_phone_view"
PHONE_PIP_SUPER = ("    invoke-super {p0, p1, p2}, Landroid/app/Activity;"
                   "->onPictureInPictureModeChanged(ZLandroid/content/res/Configuration;)V\n")
PHONE_PIP_GUARD = (
    "\n"
    "    # Pendant l'incrustation, la fenêtre fait déjà 16:9 et le rappel PiP a posé\n"
    "    # le masquage du chat et de la saisie. Toute réapplication de l'empilement\n"
    "    # ici — perte de focus du passage en PiP, changement de configuration —\n"
    "    # ferait réapparaître la barre de saisie PAR-DESSUS la vidéo : mesuré le\n"
    "    # 20/09 sur le téléphone (bande « Envoyer un message » tracée sur le bas de\n"
    "    # la fenêtre d'incrustation). Le champ twouichPipActive est écrit en tête de\n"
    "    # onPictureInPictureModeChanged, donc posé quel que soit l'ordre des rappels.\n"
    "    sget v11, Landroid/os/Build$VERSION;->SDK_INT:I\n"
    "\n"
    "    const/16 v10, 0x18\n"
    "\n"
    "    if-ge v11, v10, :twouich_phone_layout_ok\n"
    "\n"
    "    iget-boolean v11, p0, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichPipActive:Z\n"
    "\n"
    "    if-eqz v11, :twouich_phone_layout_ok\n"
    "\n"
    "    const-string v11, \"Twouich\"\n"
    "\n"
    "    const-string v10, \"picture-in-picture : empilement ignore (incrustation active)\"\n"
    "\n"
    "    invoke-static {v11, v10}, Landroid/util/Log;->i(Ljava/lang/String;Ljava/lang/String;)I\n"
    "\n"
    "    return-void\n"
    "\n"
    "    :twouich_phone_layout_ok\n"
)
PHONE_PIP_HIDE_TRACE = (
    "\n"
    "    const-string v3, \"Twouich\"\n"
    "\n"
    "    const-string v4, \"picture-in-picture : video plein cadre, chat et saisie masques\"\n"
    "\n"
    "    invoke-static {v3, v4}, Landroid/util/Log;->i(Ljava/lang/String;Ljava/lang/String;)I\n"
)
PHONE_PIP_RESTORE_TRACE = (
    "\n"
    "    const-string v3, \"Twouich\"\n"
    "\n"
    "    const-string v4, \"picture-in-picture : disposition empilee restauree\"\n"
    "\n"
    "    invoke-static {v3, v4}, Landroid/util/Log;->i(Ljava/lang/String;Ljava/lang/String;)I\n"
)

# Chat replié dans la disposition empilée : twouichPhoneStackedLayout est
# rappelée à chaque reprise d'activité (onWindowFocusChanged,
# onConfigurationChanged) et remettait le chat VISIBLE — le chat replié
# revenait tout seul alors que l'état (twouichChatHidden) disait toujours
# « replié » (mesuré le 21/09). Le garde est réapposé aux arbres déjà patchés
# par la même mécanique que PHONE_PIP_GUARD : une seule source de texte.
# Ecran eteint et retour au bureau : la lecture continue. onStop() demonte les
# deux instances ExoPlayer (`w2()`/`R1()`, `x2()`/`R1()`) puis `o3()` — et ce
# demontage coupait le direct des que l'ecran s'eteignait (« si je mets le
# telephone en veille je veux que le stream continue », 21/09) ou qu'on revenait
# au bureau. Mesure du 21/09 sur le telephone, service de premier plan
# `mediaPlayback` actif : `disconnectFromSurface` (decodeur video) et
# `setStreamEndDone` (AudioTrack) a la seconde meme de l'extinction — proteger le
# seul `o3()` ne suffisait pas. Le garde enveloppe donc tout le demontage, et
# `invoke-super` reste appele dans tous les cas.

def _smali_lines(*rows: str) -> str:
    """Assemble un bloc smali, une ligne par element.

    Les gabarits du fichier ecrivent leurs fins de ligne en echappement ; ici on
    les produit, pour n'avoir aucun caractere d'echappement a relire ni a casser
    en modifiant le bloc.
    """
    return "".join(row + chr(10) for row in rows)


PHONE_SCREEN_OFF_NL = chr(10)

# Premiere ligne du demontage d'onStop() : point d'insertion du garde.
PHONE_SCREEN_OFF_ANCHOR = _smali_lines(
    "    invoke-virtual {p0}, "
    "Lcom/s0und/s0undtv/activities/PlayerActivity;->w2()LG6/i;",
)
# Appel qui fermait la lecture : la forme precedente du garde le protegeait seul.
PHONE_SCREEN_OFF_O3 = _smali_lines(
    "    invoke-virtual {p0}, "
    "Lcom/s0und/s0undtv/activities/PlayerActivity;->o3()V",
)
PHONE_SCREEN_OFF_SUPER = "    invoke-super {p0}, Landroid/app/Activity;->onStop()V"
PHONE_SCREEN_OFF_DONE = "    :twouich_screen_off_done"
PHONE_SCREEN_OFF_GOTO = "    goto :twouich_screen_off_done"

# Forme ecrite par la v1.0.13/159 (garde devant `o3()` seul, polarite inversee).
# Elle doit disparaitre d'un arbre deja patche : deux gardes ne peuvent pas
# cohabiter, et un arbre reutilise tel quel ne changerait jamais de SHA.
PHONE_SCREEN_OFF_LEGACY = _smali_lines(
    "    # Ecran eteint : on NE libere PAS les lecteurs, le telephone sert de",
    "    # lecteur de poche. Registres v0/v1 : ceux de la methode (.locals 2),",
    "    # tous deux morts a cet endroit du corps.",
    "    const-string v1, \"power\"",
    "    invoke-virtual {p0, v1}, Landroid/content/Context;->getSystemService(",
    "Ljava/lang/String;)Ljava/lang/Object;",
    "    move-result-object v1",
    "    check-cast v1, Landroid/os/PowerManager;",
    "    invoke-virtual {v1}, Landroid/os/PowerManager;->isInteractive()Z",
    "    move-result v1",
    "    if-eqz v1, :twouich_screen_off_stop",
    "    const-string v0, \"Twouich\"",
    "    const-string v1, \"ecran eteint : lecture maintenue\"",
    "    invoke-static {v0, v1}, Landroid/util/Log;->i(",
    "Ljava/lang/String;Ljava/lang/String;)I",
    "    goto :twouich_screen_off_done",
    "    :twouich_screen_off_stop",
) + PHONE_SCREEN_OFF_O3 + _smali_lines(PHONE_SCREEN_OFF_DONE)

# Garde livre jusqu'a la v1.0.28 : il ne sautait le demontage que si l'ecran
# n'etait pas interactif. Conserve uniquement pour migrer un arbre deja patche
# (HOME laissait encore le demontage couper la lecture).
PHONE_SCREEN_OFF_PREVIOUS_GUARD = _smali_lines(
    "    # Ecran eteint : on NE demonte PAS les lecteurs, le telephone sert de",
    "    # lecteur de poche. Mesure du 21/09 : ce demontage coupe le decodeur",
    "    # (disconnectFromSurface) et l'AudioTrack (setStreamEndDone) a la",
    "    # seconde de l'extinction, service de premier plan actif ou non.",
    "    # Polarite : `if-eqz` sur isInteractive() saute quand l'ecran est",
    "    # eteint ; ecran allume, on demonte comme avant.",
    "    const-string v1, \"power\"",
    "    invoke-virtual {p0, v1}, Landroid/content/Context;->getSystemService(",
    "Ljava/lang/String;)Ljava/lang/Object;",
    "    move-result-object v1",
    "    check-cast v1, Landroid/os/PowerManager;",
    "    invoke-virtual {v1}, Landroid/os/PowerManager;->isInteractive()Z",
    "    move-result v1",
    "    if-eqz v1, :twouich_screen_off_kept",
)
PHONE_SCREEN_OFF_PREVIOUS_KEPT = _smali_lines(
    "    :twouich_screen_off_kept",
    "    const-string v0, \"Twouich\"",
    "    const-string v1, \"ecran eteint : lecture maintenue (demontage saute)\"",
    "    invoke-static {v0, v1}, Landroid/util/Log;->i(",
    "Ljava/lang/String;Ljava/lang/String;)I",
)

# Garde : on saute TOUT le demontage quand l'activite ne quitte pas vraiment
# (HOME, autre application, ecran eteint). On ne demonte que sur RETOUR/fin
# (`isFinishing`) ou quand l'activite va etre recreee pour une configuration.
# Registres v0/v1 : ceux de la methode (`.locals 2`), morts a cet endroit.
PHONE_SCREEN_OFF_GUARD = _smali_lines(
    "    # La lecture survit a l'ecran eteint ET au retour au bureau. onStop()",
    "    # demonte les deux lecteurs (w2/R1, x2/R1) puis o3(), ce qui coupe le",
    "    # decodeur (disconnectFromSurface) et l'AudioTrack (setStreamEndDone).",
    "    # On ne demonte que si l'activite quitte vraiment (RETOUR, fin) ou va",
    "    # etre recreee pour un changement de configuration ; sinon les lecteurs",
    "    # restent en vie et le service de premier plan maintient le direct.",
    "    invoke-virtual {p0}, Landroid/app/Activity;->isFinishing()Z",
    "    move-result v1",
    "    # Dalvik : `if-eqz` branche quand le booleen est FAUX.",
    "    # isFinishing()==false -> verifier la configuration ; true -> demontage.",
    "    if-eqz v1, :twouich_screen_off_not_finishing",
    "    goto :twouich_screen_off_stop",
    "    :twouich_screen_off_not_finishing",
    "    invoke-virtual {p0}, Landroid/app/Activity;->isChangingConfigurations()Z",
    "    move-result v1",
    "    # false (pas de recreation) -> garder la lecture ; true -> demontage.",
    "    if-eqz v1, :twouich_screen_off_kept",
    "    :twouich_screen_off_stop",
)
# Chemin « lecture maintenue » : on trace et on rejoint la sortie, sans demonter.
PHONE_SCREEN_OFF_KEPT = _smali_lines(
    "    :twouich_screen_off_kept",
    "    const-string v0, \"Twouich\"",
    "    const-string v1, \"lecture maintenue (ecran eteint ou bureau)\"",
    "    invoke-static {v0, v1}, Landroid/util/Log;->i(",
    "Ljava/lang/String;Ljava/lang/String;)I",
)
# Forme de travail du 07/11 (polarite inversee, jamais publiee) : uniquement
# pour migrer un arbre deja patche pendant la mise au point. Sans ce retrait,
# l'ancien garde et le nouveau cohabitent : labels en double, build refuse.
PHONE_SCREEN_OFF_INVERTED_GUARD = _smali_lines(
    "    # La lecture survit a l'ecran eteint ET au retour au bureau. onStop()",
    "    # demonte les deux lecteurs (w2/R1, x2/R1) puis o3(), ce qui coupe le",
    "    # decodeur (disconnectFromSurface) et l'AudioTrack (setStreamEndDone).",
    "    # On ne demonte que si l'activite quitte vraiment (RETOUR, fin) ou va",
    "    # etre recreee pour un changement de configuration ; sinon les lecteurs",
    "    # restent en vie et le service de premier plan maintient le direct.",
    "    invoke-virtual {p0}, Landroid/app/Activity;->isFinishing()Z",
    "    move-result v1",
    "    if-nez v1, :twouich_screen_off_not_finishing",
    "    goto :twouich_screen_off_stop",
    "    :twouich_screen_off_not_finishing",
    "    invoke-virtual {p0}, Landroid/app/Activity;->isChangingConfigurations()Z",
    "    move-result v1",
    "    if-nez v1, :twouich_screen_off_kept",
    "    :twouich_screen_off_stop",
)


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


# ── RETOUR sur telephone : la barre de saisie reste ─────────────────────────
# `onKeyDown` upstream traite KEYCODE_BACK (et KEYCODE_MENU) comme « masquer le
# champ de saisie » : sur TV, ou il n'apparait qu'a la demande, c'est le bon
# comportement. Sur l'empilement telephone la barre fait partie de la
# disposition ; la masquer laissait un chat visible qu'on ne pouvait plus
# alimenter jusqu'a quitter et rouvrir la chaine (mesure du 24/10 sur BlueStacks :
# `SendMessageWindow` V.E -> G.E apres un appui sur RETOUR, second appui = sortie).
PHONE_BACK_TV_OLD = _smali_lines(
    "    :cond_0",
    "    invoke-virtual {p0}, "
    "Lcom/s0und/s0undtv/activities/PlayerActivity;->Z2()Z",
)
PHONE_BACK_TV_NEW = _smali_lines(
    "    :cond_0",
    "    # Telephone : la barre de saisie fait partie de l'empilement, RETOUR ne la",
    "    # retire pas. TV : comportement d'origine, inchange.",
    "    invoke-direct {p0}, "
    "Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichTvInterface()Z",
    "",
    "    move-result v0",
    "",
    "    # if-eqz : on saute vers la branche telephone quand twouichTvInterface",
    "    # rend FAUX (0). Ecrit if-nez le 24/10, le telephone tombait dans la",
    "    # branche TV : RETOUR masquait la barre de saisie, touche consommee.",
    "    if-eqz v0, :twouich_back_phone",
    "",
    "    invoke-virtual {p0}, "
    "Lcom/s0und/s0undtv/activities/PlayerActivity;->Z2()Z",
)
PHONE_BACK_CHAIN = _smali_lines(
    "    :cond_1",
    "    invoke-virtual {p0}, "
    "Lcom/s0und/s0undtv/activities/PlayerActivity;->Y2()Z",
)
PHONE_BACK_PHONE = _smali_lines(
    "    # Telephone : on ne retire pas la barre. Si le champ a le focus (clavier",
    "    # ouvert), on rend le focus et on ferme le clavier ; le brouillon reste.",
    "    # Renvoie vrai quand l'appui est consomme, sinon la chaine d'origine",
    "    # reprend (fermeture des panneaux, sortie du lecteur).",
    "    :twouich_back_phone",
    "    invoke-direct {p0}, "
    "Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichPhoneBack()Z",
    "",
    "    move-result v0",
    "",
    "    # if-eqz : appui NON consomme (0) -> la chaine d'origine reprend. Ecrit",
    "    # if-nez le 24/10 : un appui non consomme sortait par `return v3`, donc",
    "    # avale sans rien faire, et le second RETOUR ne sortait pas du lecteur.",
    "    if-eqz v0, :cond_1",
    "",
    "    return v3",
    "",
)
PHONE_BACK_METHOD = _smali_lines(
    ".method private twouichPhoneBack()Z",
    "    .locals 3",
    "",
    "    # Appelee par onKeyDown quand la barre de saisie est visible sur un",
    "    # telephone (cf. PHONE_BACK_TV_NEW). Vrai = appui consomme : le champ avait",
    "    # le focus, on rend le focus et on ferme le clavier, sans toucher a la barre",
    "    # ni au brouillon. Faux = on laisse la chaine d'origine decider.",
    "    iget-object v0, p0, "
    "Lcom/s0und/s0undtv/activities/PlayerActivity;->U:Landroid/widget/EditText;",
    "",
    "    const/4 v1, 0x0",
    "",
    "    if-eqz v0, :twouich_back_free",
    "",
    "    invoke-virtual {v0}, Landroid/view/View;->hasFocus()Z",
    "",
    "    move-result v2",
    "",
    "    if-eqz v2, :twouich_back_free",
    "",
    "    invoke-virtual {v0}, Landroid/view/View;->clearFocus()V",
    "",
    "    const-string v2, \"input_method\"",
    "",
    "    invoke-virtual {p0, v2}, Landroid/content/Context;->getSystemService("
    "Ljava/lang/String;)Ljava/lang/Object;",
    "",
    "    move-result-object v2",
    "",
    "    check-cast v2, Landroid/view/inputmethod/InputMethodManager;",
    "",
    "    if-eqz v2, :twouich_back_consumed",
    "",
    "    invoke-virtual {v0}, Landroid/view/View;->getWindowToken()Landroid/os/IBinder;",
    "",
    "    move-result-object v0",
    "",
    "    invoke-virtual {v2, v0, v1}, "
    "Landroid/view/inputmethod/InputMethodManager;->hideSoftInputFromWindow("
    "Landroid/os/IBinder;I)Z",
    "",
    "    :twouich_back_consumed",
    "    const-string v0, \"Twouich\"",
    "",
    "    const-string v1, \"RETOUR : clavier ferme, barre de saisie conservee\"",
    "",
    "    invoke-static {v0, v1}, Landroid/util/Log;->i(Ljava/lang/String;Ljava/lang/String;)I",
    "",
    "    const/4 v0, 0x1",
    "",
    "    return v0",
    "",
    "    :twouich_back_free",
    "    const-string v0, \"Twouich\"",
    "",
    "    const-string v1, \"RETOUR : rendu a la chaine d'origine (touche non consommee)\"",
    "",
    "    invoke-static {v0, v1}, Landroid/util/Log;->i(Ljava/lang/String;Ljava/lang/String;)I",
    "",
    "    const/4 v0, 0x0",
    "",
    "    return v0",
    ".end method",
)


# Le masquage de la barre de saisie se fait aussi par k3(Z) (bascule TV du champ).
# Sur telephone la barre fait partie de l'empilement : on saute UNIQUEMENT le
# setVisibility(GONE), le reste de la branche (clavier) est conserve.
PHONE_K3_SIGNATURE = ".method k3(Z)V"
PHONE_K3_HEAD = ".method k3(Z)V\n    .locals 3\n"
PHONE_K3_TRACE = _smali_lines(
    "    const-string v0, \"Twouich\"",
    "",
    "    const-string v1, \"barre de saisie : bascule demandee (k3)\"",
    "",
    "    invoke-static {v0, v1}, Landroid/util/Log;->i(Ljava/lang/String;Ljava/lang/String;)I",
    "",
)
PHONE_K3_HIDE_ANCHOR = _smali_lines(
    "    :cond_2",
    "    iget-object p1, p0, "
    "Lcom/s0und/s0undtv/activities/PlayerActivity;->t:Landroid/widget/LinearLayout;",
)
PHONE_K3_GUARD = _smali_lines(
    "    # Telephone : la barre reste. TV : elle se retire comme avant.",
    "    invoke-direct {p0}, "
    "Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichTvInterface()Z",
    "",
    "    move-result v0",
    "",
    "    if-nez v0, :twouich_k3_phone_kept",
    "",
)
PHONE_K3_HIDE_NEW = (
    _smali_lines("    :cond_2")
    + PHONE_K3_GUARD
    + _smali_lines(
        "    iget-object p1, p0, "
        "Lcom/s0und/s0undtv/activities/PlayerActivity;->t:Landroid/widget/LinearLayout;",
    )
)
PHONE_K3_SET_GONE = "    invoke-virtual {p1, v2}, Landroid/view/View;->setVisibility(I)V"
PHONE_K3_KEPT = "    :twouich_k3_phone_kept"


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



# ── RETOUR sur le champ focalise : plus de plantage ─────────────────────────
# Le champ de saisie porte un OnKeyListener de l'amont : sur RETOUR (et ECHAP)
# en ACTION_DOWN, il vide le brouillon puis appelle `K1(false)`, qui lit
# `w2().e()` SANS garde. Quand le chat n'est pas connecte `e()` rend null et
# l'appui tue l'application — FATAL EXCEPTION mesuree le 25/10 sur BlueStacks :
# `NullPointerException: Attempt to invoke virtual method 'boolean A6.g.q()' on
# a null object reference`, K1 <- p0 <- y6/m.onKey <- View.dispatchKeyEvent.
# Sur TV le geste reste celui de l'amont ; sur telephone la touche n'est pas
# consommee : elle remonte a onKeyDown, donc a twouichPhoneBack (clavier ferme,
# brouillon et barre conserves).
PHONE_KEY_TV_OLD = _smali_lines(
    "    :cond_0",
    "    iget-object p1, p0, Lcom/s0und/s0undtv/activities/PlayerActivity;->U:"
    "Landroid/widget/EditText;",
)
PHONE_KEY_TV_NEW = _smali_lines(
    "    :cond_0",
    "    # Telephone : RETOUR ne vide pas le brouillon et ne passe pas par K1",
    "    # (NPE quand le chat n'est pas connecte). L'appui remonte a onKeyDown,",
    "    # qui ferme le clavier et garde la barre de saisie.",
    "    invoke-direct {p0}, Lcom/s0und/s0undtv/activities/PlayerActivity;"
    "->twouichTvInterface()Z",
    "",
    "    move-result v1",
    "",
    "    if-eqz v1, :twouich_key_phone",
    "",
    "    iget-object p1, p0, Lcom/s0und/s0undtv/activities/PlayerActivity;->U:"
    "Landroid/widget/EditText;",
)
PHONE_KEY_PHONE = _smali_lines(
    "",
    "    :twouich_key_phone",
    "    # Rien n'est efface ni envoye : le brouillon et la barre restent en place.",
    "    const/4 p2, 0x0",
    "",
    "    return p2",
)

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


# --- Interface TV : une seule source de verite --------------------------------
# Le mode TV ne se lit PAS dans les dp : un televiseur 1080p en 320 dpi declare
# 540 dp (mesure du 21/09 sur la Freebox), donc un seuil a 600 dp laissait la
# disposition telephone s'appliquer sur un vrai televiseur. Le test juste est le
# mode declare par le systeme : uiMode == UI_MODE_TYPE_TELEVISION, le seuil de
# dp restant comme filet pour les ecrans larges (tablettes, TV 4K).
TV_NL = chr(10)

# Le resultat du garde s'ecrit dans v2, JAMAIS dans v0 : dans
# twouichPhoneStackedLayout, v0 porte le `Resources` que la methode relit plus
# loin (getDisplayMetrics). Un `move-result v0` y ecrasait cette reference et le
# verificateur d'ART rejetait la CLASSE ENTIERE — lecteur plante a l'ouverture,
# reproduit sur le telephone le 21/09.
TV_INTERFACE_ROWS = (
    "    invoke-direct {p0}, Lcom/s0und/s0undtv/activities/PlayerActivity;"
    "->twouichTvInterface()Z",
    "    move-result v2",
)

TV_INTERFACE_METHOD = _smali_lines(
    "",
    ".method private twouichTvInterface()Z",
    "    .locals 5",
    "",
    "    invoke-virtual {p0}, Landroid/content/Context;->getResources()"
    "Landroid/content/res/Resources;",
    "    move-result-object v0",
    "    invoke-virtual {v0}, Landroid/content/res/Resources;->getConfiguration()"
    "Landroid/content/res/Configuration;",
    "    move-result-object v1",
    "    iget v2, v1, Landroid/content/res/Configuration;->uiMode:I",
    "    and-int/lit8 v2, v2, 0xf",
    "    const/4 v3, 0x4",
    # `if-eq` : le mode TV EST le type 4. Un `if-ne` ici envoyait tout appareil
    # NON television vers la branche TV — la Freebox ne s'en apercevait pas
    # (540 dp, seuil juste), un telephone, si.
    "    if-eq v2, v3, :twouich_tv_by_mode",
    "    iget v2, v1, Landroid/content/res/Configuration;->smallestScreenWidthDp:I",
    "    const/16 v3, 0x258",
    # ecran large : meme destination que le mode TV (TV 4K, tablettes).
    "    if-ge v2, v3, :twouich_tv_by_mode",
    # **Repli explicite** : sans ce `goto`, l'etiquette `:twouich_tv_by_mode`
    # collee sur la ligne suivante ALIGNAIT la sortie des deux tests, donc tout
    # appareil qui n'est ni une TV ni un ecran large tombait quand meme dans la
    # branche TV — la methode renvoyait TOUJOURS vrai. Mesure du 05/10/2026 sur
    # BlueStacks en portrait 720x1280 (480 dp) : trace `interface : TV`, donc
    # empilement refuse, video en `match_parent` sur tout l'ecran et chat GONE —
    # c'est-a-dire la video qui empiete sur le chat.
    "    goto :twouich_phone_interface",
    "    :twouich_tv_by_mode",
    "    const-string v3, \"Twouich\"",
    "    const-string v4, \"interface : TV (mode systeme ou ecran large)\"",
    "    invoke-static {v3, v4}, Landroid/util/Log;->i("
    "Ljava/lang/String;Ljava/lang/String;)I",
    "    const/4 v4, 0x1",
    "    return v4",
    "    :twouich_phone_interface",
    "    const-string v3, \"Twouich\"",
    "    const-string v4, \"interface : telephone (disposition empilee)\"",
    "    invoke-static {v3, v4}, Landroid/util/Log;->i("
    "Ljava/lang/String;Ljava/lang/String;)I",
    "    const/4 v4, 0x0",
    "    return v4",
    ".end method",
)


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


# Veille : le service de premier plan suit la vie du lecteur. `startIfPhone`
# sort tout seul quand l'interface est une TV (mode systeme) — c'est la meme
# source de verite que le reste de l'interface, implementee dans le service
# (il n'a pas acces a la methode privee du lecteur).
PHONE_SERVICE_START_ANCHOR = (
    "    invoke-direct {p0}, Lcom/s0und/s0undtv/activities/PlayerActivity;"
    "->twouichChatRestore()V\n"
)
PHONE_SERVICE_START_CALL = (
    PHONE_SERVICE_START_ANCHOR
    + "\n    invoke-static {p0}, Lcom/twouich/adblock/PlayerKeepAlive;"
      "->startIfPhone(Landroid/app/Activity;)V\n"
)
PHONE_SERVICE_STOP_ANCHOR = "    invoke-super {p0}, Landroid/app/Activity;->onDestroy()V\n"
PHONE_SERVICE_STOP_CALL = (
    PHONE_SERVICE_STOP_ANCHOR
    + "\n    invoke-static {p0}, Lcom/twouich/adblock/PlayerKeepAlive;"
      "->stop(Landroid/content/Context;)V\n"
)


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


# --- Capture precoce de la chaine (secours anti-pub) --------------------------
#
# PlayerActivity.x3(int, String, P6.d.o) recoit le login de la chaine sur TOUS
# les chemins d'ouverture (deeplink s0undtv://stream/<login>, extras d'intent).
# C'est le seul point ou la chaine est connue AVANT la premiere playlist :
# le pod de preroll arrive sur video-weaver.example/index-dyn.m3u8 avant
# l'ouverture usher, et sans ce renseignement VaftFallback ne pouvait pas
# armer son secours (mesure du 23/10/2026 : 623 o -> 328 o, ~1,7 s d'attente).
X3_SIGNATURE = ".method private x3(ILjava/lang/String;LP6/d$o;)V"
CHANNEL_CAPTURE_CALL = (
    "    # secours anti-pub : la chaine est connue AVANT la premiere playlist.\n"
    "    # Le pod de preroll arrive avant l'ouvertureusher ; sans cela le\n"
    "    # secours ne peut pas s'armer et le lecteur attend la playlist reelle.\n"
    "    invoke-static {p2}, Lcom/twouich/adblock/AdBlockDataSource;->"
    "twouichSetChannel(Ljava/lang/String;)V\n"
)

# Instruction smali sans commentaires : la partie invoke-only de CHANNEL_CAPTURE_CALL.
# Utilisee par install_early_channel_capture pour ancrer la capture de chaine
# independamment du fait que l'arbre smali decode ait des commentaires ou non.
CHANNEL_CAPTURE_CALL_INSN = (
    "    invoke-static {p2}, Lcom/twouich/adblock/AdBlockDataSource;->"
    "twouichSetChannel(Ljava/lang/String;)V\n"
)


# Deeplink s0undtv://stream/<login> : l'URI est lisible dans onCreate, donc
# avant la creation du lecteur et de sa premiere source.
ONCREATE_SUPER = (
    "    invoke-super {p0, p1}, Landroid/app/Activity;->onCreate(Landroid/os/Bundle;)V\n"
)
ONCREATE_CHANNEL_CAPTURE = (
    "\n"
    "    # secours anti-pub : deeplink s0undtv://stream/<login>. Pose AVANT le\n"
    "    # lecteur, donc le pod de preroll (video-weaver.example) trouve la chaine.\n"
    "    invoke-virtual {p0}, Landroid/app/Activity;->getIntent()Landroid/content/Intent;\n"
    "    move-result-object v0\n"
    "    if-eqz v0, :tw_ch_none\n"
    "    invoke-virtual {v0}, Landroid/content/Intent;->getData()Landroid/net/Uri;\n"
    "    move-result-object v0\n"
    "    if-eqz v0, :tw_ch_none\n"
    "    invoke-virtual {v0}, Landroid/net/Uri;->getHost()Ljava/lang/String;\n"
    "    move-result-object v1\n"
    "    const-string v2, \"stream\"\n"
    "    invoke-virtual {v2, v1}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z\n"
    "    move-result v1\n"
    "    if-eqz v1, :tw_ch_none\n"
    "    invoke-virtual {v0}, Landroid/net/Uri;->getLastPathSegment()Ljava/lang/String;\n"
    "    move-result-object v0\n"
    "    invoke-static {v0}, Lcom/twouich/adblock/AdBlockDataSource;->"
    "twouichSetChannel(Ljava/lang/String;)V\n"
    "    :tw_ch_none\n"
)


def install_early_channel_capture(text: str) -> str:
    """Renseigne la chaine avant la premiere playlist (onCreate + x3)."""
    if "secours anti-pub : deeplink" not in text:
        if text.count(ONCREATE_SUPER) != 1:
            fail("PlayerActivity.onCreate : invoke-super ambigu, capture precoce "
                 "impossible")
        text = text.replace(ONCREATE_SUPER, ONCREATE_SUPER + ONCREATE_CHANNEL_CAPTURE, 1)
    if CHANNEL_CAPTURE_CALL_INSN not in text:
        start = text.find(X3_SIGNATURE)
        if start < 0:
            fail("PlayerActivity.x3(int, String, P6.d.o) introuvable : la chaine "
                 "ne peut pas etre connue avant la premiere playlist")
        if text.find(X3_SIGNATURE, start + 1) >= 0:
            fail("PlayerActivity.x3 : signature ambiguë")
        locals_match = re.search(r"(?m)^    \.locals \d+\n", text[start:])
        if locals_match is None:
            fail("PlayerActivity.x3 : directive .locals absente")
        at = start + locals_match.end()
        text = text[:at] + "\n" + CHANNEL_CAPTURE_CALL_INSN + text[at:]
    return text


# --- Service de premier plan : declaration au manifeste -----------------------
PLAYBACK_SERVICE = "com.twouich.adblock.PlayerKeepAlive"
UPDATE_SERVICE = "com.s0und.s0undtv.service.AutoUpdateService"
NOTIFICATION_SERVICE = "com.s0und.s0undtv.notification.NotificationService"
WORK_FOREGROUND_SERVICE = "androidx.work.impl.foreground.SystemForegroundService"
SPECIAL_USE_SUBTYPE = "Twitch event notifications, polled continuously while enabled by the user"
FGS_PERMISSIONS = (
    "android.permission.FOREGROUND_SERVICE_MEDIA_PLAYBACK",
    "android.permission.FOREGROUND_SERVICE_DATA_SYNC",
    "android.permission.FOREGROUND_SERVICE_SPECIAL_USE",
)


def install_foreground_services(decoded: pathlib.Path) -> None:
    """Déclare les services foreground selon l'usage réellement exécuté."""
    print("[1j/5] Services foreground (mediaPlayback, dataSync, specialUse)")
    manifest = decoded / "AndroidManifest.xml"
    text = manifest.read_text(encoding="utf-8")
    original = text
    for permission in FGS_PERMISSIONS:
        if f'android:name="{permission}"' not in text:
            anchor = "    <uses-permission "
            if anchor not in text:
                fail("aucune ligne uses-permission dans AndroidManifest.xml")
            text = text.replace(anchor,
                f'    <uses-permission android:name="{permission}"/>' + chr(10) + anchor, 1)
    specs = ((PLAYBACK_SERVICE, "mediaPlayback", None),
             (UPDATE_SERVICE, "dataSync", None),
             (NOTIFICATION_SERVICE, "specialUse", SPECIAL_USE_SUBTYPE))
    # L'élément <service> est remplacé EN ENTIER (balise ouvrante, enfants et
    # </service> compris) : ne matcher que la balise ouvrante laissait les
    # enfants d'origine dans le texte → doublons de <property>/</service> à la
    # seconde exécution, manifeste invalide (ParseError, constaté le 04/10).
    # La reconstruction est déterministe : quel que soit l'état d'entrée
    # (auto-fermant, déjà patché, ancien doublon…), la sortie est identique.
    # L'alternative auto-fermante est testée EN PREMIER et reste contrainte
    # par [^>]* : sinon `>.*?</service>` l'emporte sur un tag `/>` et avale
    # les services suivants jusqu'au prochain </service> du manifeste.
    # Les attributs upstream inutiles à la correction (stopWithTask…) sont
    # conservés : on ne touche que exported et foregroundServiceType.
    element_re = re.compile(
        r'<service(?=[\s/>])[^>]*?/>'
        r'|<service(?=[\s/>])[^>]*?>.*?</service>', re.DOTALL)
    for name, fgs_type, subtype in specs:
        matches = [m for m in element_re.finditer(text)
                   if f'android:name="{name}"' in m.group(0).split(">", 1)[0]]
        if len(matches) > 1:
            fail(f"service dupliqué : {name}")
        if matches:
            old = matches[0].group(0)
            start, end = matches[0].span()
        else:
            # Création : PlayerKeepAlive est une classe Twouich, absente du
            # manifeste d'amont. Comme install_playback_service avant lui, la
            # déclaration est posée juste avant </application>.
            old = ""
            close = "</application>"
            if close not in text:
                fail("fin de <application> introuvable dans AndroidManifest.xml")
            start = end = text.index(close)
        opening = (old.split(">", 1)[0] if old
                   else f'        <service android:name="{name}"')
        opening = re.sub(r'\s*/\s*$', "", opening)
        opening = re.sub(r'\s+android:foregroundServiceType="[^"]*"', "", opening)
        opening = re.sub(r'\s+android:exported="[^"]*"', "", opening)
        opening += (f' android:exported="false"'
                    f' android:foregroundServiceType="{fgs_type}"')
        self_closing = not old or old.rstrip().endswith("/>")
        children = ("" if self_closing
                    else old[old.index(">") + 1:old.rfind("</service>")])
        children = re.sub(
            r'<property(?=[\s/>])(?=[^>]*android:name="android.app.PROPERTY_SPECIAL_USE_FGS_SUBTYPE")'
            r'[^>]*?/>|<property(?=[\s/>])(?=[^>]*android:name="android.app.PROPERTY_SPECIAL_USE_FGS_SUBTYPE")'
            r'[^>]*?>.*?</property>', "", children, flags=re.DOTALL)
        children = children.strip()
        if subtype:
            children = (children + chr(10) if children else "") + (
                "<property android:name=" + chr(34)
                + "android.app.PROPERTY_SPECIAL_USE_FGS_SUBTYPE" + chr(34)
                + " android:value=" + chr(34) + subtype + chr(34) + " />")
        if children:
            lines = ["        " + line.strip() + chr(10)
                     for line in children.split(chr(10)) if line.strip()]
            replacement = (opening + ">" + chr(10)
                           + "".join(lines) + "    </service>")
        else:
            replacement = opening + " />"
        if not matches:
            replacement += chr(10)
        text = text[:start] + replacement + text[end:]
    if WORK_FOREGROUND_SERVICE not in text:
        fail("SystemForegroundService WorkManager attendu mais absent du manifeste")
    if text != original:
        manifest.write_text(text, encoding="utf-8")
    result = manifest.read_text(encoding="utf-8")
    for permission in FGS_PERMISSIONS:
        if f'android:name="{permission}"' not in result:
            fail(f"permission foreground absente : {permission}")
    for name, fgs_type in ((PLAYBACK_SERVICE, "mediaPlayback"),
                           (UPDATE_SERVICE, "dataSync"),
                           (NOTIFICATION_SERVICE, "specialUse")):
        if not re.search(r'<service\b(?=[^>]*android:name="' + re.escape(name)
                         + r'")(?=[^>]*android:foregroundServiceType="' + fgs_type
                         + r'")[^>]*>', result):
            fail(f"déclaration foreground {name} ({fgs_type}) absente ou incorrecte")
    if ("android.app.PROPERTY_SPECIAL_USE_FGS_SUBTYPE" not in result
            or SPECIAL_USE_SUBTYPE not in result):
        fail("sous-type specialUse NotificationService absent")


def verify_foreground_service_inventory(decoded: pathlib.Path) -> None:
    """Refuse l'oubli d'un nouveau appel startForeground dans le dex."""
    found: set[str] = set()
    for root in (decoded / "smali", decoded / "smali_classes2"):
        if not root.exists():
            continue
        for path in root.rglob("*.smali"):
            source = path.read_text(encoding="utf-8", errors="ignore")
            if "Landroid/app/Service;->startForeground(" in source:
                found.add(path.relative_to(decoded).as_posix())
    expected = {
        "smali_classes2/com/s0und/s0undtv/service/AutoUpdateService.smali",
        "smali_classes2/com/s0und/s0undtv/notification/NotificationService.smali",
        "smali_classes2/com/twouich/adblock/PlayerKeepAlive.smali",
        # Le composant WorkManager compte aussi ses deux ponts synthétiques
        # ($a/$b), qui appellent la variante 3 arguments de startForeground
        # pour le compte du même service. Chemins vérifiés dans l'arbre neuf
        # (04/10) : PlayerKeepAlive vit dans smali_classes2, WorkManager dans
        # smali.
        "smali/androidx/work/impl/foreground/SystemForegroundService.smali",
        "smali/androidx/work/impl/foreground/SystemForegroundService$a.smali",
        "smali/androidx/work/impl/foreground/SystemForegroundService$b.smali",
    }
    if found != expected:
        fail("inventaire startForeground inattendu : "
             + f"absents={sorted(expected - found)}, nouveaux={sorted(found - expected)}")
    # La bibliothèque WorkManager est présente, mais aucun Worker n'emploie
    # ForegroundInfo/setForeground : son service générique reste sans type.
    for root in (decoded / "smali", decoded / "smali_classes2"):
        if not root.exists():
            continue
        for path in root.rglob("*.smali"):
            source = path.read_text(encoding="utf-8", errors="ignore")
            if ("Landroidx/work/ForegroundInfo;" in source
                    or "Landroidx/work/ListenableWorker;->setForeground" in source
                    or "Landroidx/work/ListenableWorker;->setForegroundAsync" in source):
                fail(f"Worker foreground actif non audité : {path.relative_to(decoded)}")



PHONE_CHAT_GATE_ANCHOR = ("    const/16 v2, 0x258\n"
                          "    if-ge v1, v2, :return_phone_layout\n")
PHONE_CHAT_GATE = (PHONE_CHAT_GATE_ANCHOR
                   + "\n"
                   + "    # Chat replié par le bouton : c'est la disposition repliée\n"
                   + "    # (vidéo plein écran) qui est réappliquée, jamais l'empilement.\n"
                   + "    iget-boolean v1, p0, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichChatHidden:Z\n"
                   # if-eqz : on GARDE l'empilement quand le drapeau est faux (chat
                   # affiché). Écrit if-nez le 21/09, le garde renvoyait dans la branche
                   # repliée à chaque appel sur un processus neuf — la disposition
                   # téléphone ne s'appliquait plus jamais, sans le moindre journal.
                   + "    if-eqz v1, :stacked_chat_shown\n"
                   + "    invoke-direct {p0}, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichChatCollapse()V\n"
                   + "    return-void\n"
                   + "    :stacked_chat_shown\n")

# Le chat doit s'arrêter AU-DESSUS de la barre de saisie. Ancré au bas du parent
# (règle 12), il s'étirait jusque SOUS la saisie : les derniers messages étaient
# cachés par la barre (mesuré le 21/09 : chat `[0,405][720,1280]`, saisie
# `[0,1168][720,1280]` — 112 px de chat perdus).
#
# On ne peut PAS le borner par la règle 2 (AU-DESSUS de la saisie) : la saisie
# porte déjà `addRule(2, chat)` (elle est au-dessus du chat), donc la règle
# inverse ferme le cycle et RelativeLayout refuse de mesurer —
# `IllegalStateException: Circular dependencies cannot exist in RelativeLayout`,
# attrapée par l'acceptation au premier passage de mesure (21/09). On réserve
# donc la hauteur de la saisie par une marge basse, prise dans le MÊME registre
# (v11 = 0x70 = 112 px) que la hauteur donnée à la saisie : les deux valeurs ne
# peuvent pas diverger.
#
# Les deux textes vivent ici (source unique) et servent au gabarit comme à la
# réparation d'un arbre déjà patché. Le nouveau texte contient le même préfixe
# que l'ancien PLUS une ligne : le test de réparation ne peut donc pas boucler
# (il porte sur le bloc entier, ligne `setLayoutParams` comprise).
PHONE_CHAT_BELOW_OLD = (
    "    const/4 v9, 0x3\n"
    "    invoke-virtual {v0, v9, v1}, Landroid/widget/RelativeLayout$LayoutParams;->addRule(II)V\n"
    "    const/16 v9, 0xc\n"
    "    invoke-virtual {v0, v9}, Landroid/widget/RelativeLayout$LayoutParams;->addRule(I)V\n"
    "    invoke-virtual {v5, v0}, Landroid/view/View;->setLayoutParams(Landroid/view/ViewGroup$LayoutParams;)V\n"
)
# Fenetre du lecteur : 8 dp entre la video et le panneau de chat. Collee a
# l'image, la surface arrondie se lisait comme un simple remplissage ; l'ecart
# la detache sur le fond noir. La hauteur du chat diminue d'autant pour que son
# bas ne passe pas sous la saisie. v7 (hauteur du chat) est libre apres le
# constructeur, v9 est du brouillon.
PHONE_CHAT_WINDOW_GAP = (
    "    # Fenetre : ecart video/chat (8 dp), hauteur de chat reduite d'autant.\n"
    "    invoke-virtual {p0}, Landroid/content/Context;->getResources()Landroid/content/res/Resources;\n"
    "    move-result-object v9\n"
    "    invoke-virtual {v9}, Landroid/content/res/Resources;->getDisplayMetrics()Landroid/util/DisplayMetrics;\n"
    "    move-result-object v9\n"
    "    iget v9, v9, Landroid/util/DisplayMetrics;->density:F\n"
    "    const/high16 v7, 0x41000000\n"
    "    mul-float/2addr v9, v7\n"
    "    float-to-int v9, v9\n"
    "    iput v9, v0, Landroid/view/ViewGroup$MarginLayoutParams;->topMargin:I\n"
    "    iget v7, v0, Landroid/view/ViewGroup$LayoutParams;->height:I\n"
    "    sub-int/2addr v7, v9\n"
    "    iput v7, v0, Landroid/view/ViewGroup$LayoutParams;->height:I\n"
)
PHONE_CHAT_BELOW_NEW = (
    "    const/4 v9, 0x3\n"
    "    invoke-virtual {v0, v9, v1}, Landroid/widget/RelativeLayout$LayoutParams;->addRule(II)V\n"
    "    const/16 v9, 0xc\n"
    "    invoke-virtual {v0, v9}, Landroid/widget/RelativeLayout$LayoutParams;->addRule(I)V\n"
    + PHONE_CHAT_WINDOW_GAP
    + "    iput v11, v0, Landroid/view/ViewGroup$MarginLayoutParams;->bottomMargin:I\n"
    "    invoke-virtual {v5, v0}, Landroid/view/View;->setLayoutParams(Landroid/view/ViewGroup$LayoutParams;)V\n"
)
# État intermédiaire du même jour : le chat borné par la règle 2 (AU-DESSUS de la
# saisie), qui ferme le cycle et fait planter la passe de mesure. Conservé pour
# qu'un arbre de travail ayant vu cette version soit réparé, jamais livré.
PHONE_CHAT_ABOVE_OLD = (
    "    const/4 v9, 0x3\n"
    "    invoke-virtual {v0, v9, v1}, Landroid/widget/RelativeLayout$LayoutParams;->addRule(II)V\n"
    "    const-string v3, \"SendMessageWindow\"\n"
    "    invoke-direct {p0, v3}, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichPhoneId(Ljava/lang/String;)I\n"
    "    move-result v3\n"
    "    const/4 v9, 0x2\n"
    "    invoke-virtual {v0, v9, v3}, Landroid/widget/RelativeLayout$LayoutParams;->addRule(II)V\n"
    "    invoke-virtual {v5, v0}, Landroid/view/View;->setLayoutParams(Landroid/view/ViewGroup$LayoutParams;)V\n"
)


# onResume est le point d'entrée fiable du démarrage (le callback focus
# n'était pas dispatché sur BlueStacks/API 33). Canoniser toute la séquence ici
# évite qu'une migration répétée empile les appels dans un arbre apktool réutilisé.
PHONE_CHAT_RESUME_ANCHOR = (
    "    invoke-super {p0}, Landroid/app/Activity;->onResume()V\n"
)
PHONE_CHAT_RESUME_CALL = (
    PHONE_CHAT_RESUME_ANCHOR
    + "\n    invoke-direct {p0}, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichChatRestore()V\n"
    + "\n    invoke-static {p0}, Lcom/twouich/adblock/PlayerKeepAlive;->startIfPhone(Landroid/app/Activity;)V\n"
    + "\n    invoke-direct {p0}, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichPhoneStackedLayout()V\n"
)
# Rappel de focus : la forme PUBLIÉE (v1.0.21) appelle la relecture AVANT
# l'empilement. Elle est sans effet après la première lecture (le champ
# twouichChatRestored la coupe), mais la retirer ferait diverger le rebuild
# local des octets servis — constaté le 06/10 : -8 octets dans classes.dex.
# On répare donc vers cette forme, jamais l'inverse.
PHONE_CHAT_FOCUS_BARE = (
    "    if-eqz p1, :return_focus\n"
    "    invoke-direct {p0}, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichPhoneStackedLayout()V\n"
)
# Forme remplacee le 25/10 : la disposition est aussi reappliquee quand la
# fenetre GAGNE le focus. Mesure sur BlueStacks : un RETOUR dans le lecteur
# n'appelle ni onKeyDown ni k3(Z) (aucune de nos traces), mais la fenetre
# regagne le focus juste apres ET la barre de saisie passe a GONE — c'est ce
# rappel qui la remet. Sortir puis revenir dans l'app la rétablissait deja
# (la disposition y est reappliquee), d'ou le meme traitement ici.
PHONE_CHAT_FOCUS_BRANCH = "    if-eqz p1, :return_focus\n"
PHONE_CHAT_FOCUS_RESTORED = (
    "    invoke-direct {p0}, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichChatRestore()V\n"
    "    invoke-direct {p0}, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichPhoneStackedLayout()V\n"
)
# Forme publiee jusqu'au 24/10 : la disposition n'etait reappliquee qu'en
# perdant le focus, ce qui laissait la barre masquee apres un RETOUR.
PHONE_CHAT_FOCUS_PUBLISHED = PHONE_CHAT_FOCUS_BRANCH + PHONE_CHAT_FOCUS_RESTORED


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


# L'appel lui-même, sans indentation imposée : sert aux contrôles du livrable.
CHAT_RESTORE_CALL_LINE = (
    "invoke-direct {p0}, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichChatRestore()V"
)
# Garde de la relecture : un arbre patché le 21/09 avant la correction porte la
# polarité inversée (if-eqz sur un champ faux = sortie immédiate, sans journal).
PHONE_CHAT_RESTORE_GUARD_OLD = "if-eqz v0, :restore_done"
PHONE_CHAT_RESTORE_GUARD_NEW = "if-nez v0, :restore_done"

# I2() masque les barres système sur tout appareil. Sur téléphone, on le
# détourne vers la méthode qui restaure status/navigation bar; le chemin TV
# continue d'exécuter le corps upstream à l'identique.
PHONE_WINDOW_CALL_ANCHOR = ".method public I2()V\n    .locals 2\n"
PHONE_WINDOW_CALL = (
    "    invoke-direct {p0}, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichTvInterface()Z\n"
    "    move-result v0\n"
    "    if-nez v0, :twouich_i2_tv\n"
    "    invoke-direct {p0}, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichPhoneWindow()V\n"
    "    return-void\n"
    "    :twouich_i2_tv\n"
)

# Le lecteur amont fait deux choses qui sont correctes sur TV/surimpression,
# mais rendent le chat téléphone intégralement noir : le RecyclerView démarre
# avec alpha=0, puis V0() anime sa disparition quand le chat est au repos. Le
# téléphone possède sa disposition; il annule ce fade et conserve la liste visible
# (sauf pendant PiP ou si l'utilisateur l'a repliée). La TV suit V0() upstream.
PHONE_CHAT_OWN_FADE_METHOD = _smali_lines(
    "",
    ".method private twouichPhoneChatOwnsFade()Z",
    "    .locals 2",
    "    invoke-direct {p0}, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichTvInterface()Z",
    "    move-result v0",
    "    if-nez v0, :phone_chat_fade_tv",
    "    iget-boolean v0, p0, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichPipActive:Z",
    "    if-nez v0, :phone_chat_fade_phone",
    "    iget-boolean v0, p0, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichChatHidden:Z",
    "    if-nez v0, :phone_chat_fade_phone",
    "    iget-object v0, p0, Lcom/s0und/s0undtv/activities/PlayerActivity;->E:Lcom/s0und/s0undtv/chat/ChatRecyclerView;",
    "    if-eqz v0, :phone_chat_fade_phone",
    "    invoke-virtual {v0}, Landroid/view/View;->animate()Landroid/view/ViewPropertyAnimator;",
    "    move-result-object v1",
    "    invoke-virtual {v1}, Landroid/view/ViewPropertyAnimator;->cancel()V",
    "    const/4 v1, 0x0",
    "    invoke-virtual {v0, v1}, Landroid/view/View;->setVisibility(I)V",
    "    const/high16 v1, 0x3f800000",
    "    invoke-virtual {v0, v1}, Landroid/view/View;->setAlpha(F)V",
    "    :phone_chat_fade_phone",
    "    const/4 v0, 0x1",
    "    return v0",
    "    :phone_chat_fade_tv",
    "    const/4 v0, 0x0",
    "    return v0",
    ".end method",
)
PHONE_CHAT_FADE_ANCHOR = _smali_lines(".method V0()V", "    .locals 9")
PHONE_CHAT_FADE_GUARD = PHONE_CHAT_FADE_ANCHOR + _smali_lines(
    "    invoke-direct {p0}, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichPhoneChatOwnsFade()Z",
    "    move-result v0",
    "    if-eqz v0, :twouich_upstream_chat_fade",
    "    return-void",
    "    :twouich_upstream_chat_fade",
)
PHONE_CHAT_LAYOUT_ANCHOR = _smali_lines("    if-eqz v6, :return_phone_layout")
PHONE_CHAT_LAYOUT_VISIBLE = _smali_lines(
    "    # Le layout téléphone n'est pas une surimpression : le RecyclerView",
    "    # upstream démarre à alpha=0. Ici il reste affiché tant qu'il n'est",
    "    # ni replié (garde plus haut), ni en PiP (garde en tête de méthode).",
    "    const/high16 v9, 0x3f800000",
    "    invoke-virtual {v5, v9}, Landroid/view/View;->setAlpha(F)V",
    "    const/4 v9, 0x0",
    "    invoke-virtual {v5, v9}, Landroid/view/View;->setVisibility(I)V",
)

# Empreinte des greffes du lecteur, écrite À CÔTÉ de l'arbre décodé (jamais
# dedans : apktool empaquette les fichiers inconnus dans l'APK).
#
# Pourquoi : `build.sh` RÉUTILISE l'arbre décodé d'un build à l'autre (seul un
# bump de version le fait redésassembler). Un gabarit modifié — méthode ajoutée,
# garde corrigée — ne s'applique donc PAS à un arbre déjà patché : le build
# repart de l'ancien texte et livre l'ancien comportement, sans le moindre
# message. Le 21/09, une sonde ajoutée à CHAT_METHODS n'est jamais arrivée dans
# le livrable pour cette raison (et l'absence de trace a été cherchée dans le
# mauvais code pendant une heure). Une empreinte qui ne correspond plus fait
# échouer le patch, à charge de désassembler à neuf.
STAMP_SUFFIX = ".twouich-greffes"
# Renseignée par patch_smartphone_ux (les gabarits du lecteur y sont assemblés),
# vérifiée par main : une empreinte vide = le pas de greffe n'a pas tourné.
GREFFE_FINGERPRINT = ""


CHAT_METHODS = r"""
.method private twouichChatTraces()Ljava/lang/String;
    .locals 2

    # Libellé d'état, d'après le champ twouichChatHidden : une seule source de
    # vérité, lue par le toggle comme par l'analyseur logcat.
    # IGET (champ d'instance sur p0) — un sget-boolean compile mais lève une
    # IncompatibleClassChangeError au tap (attrapé sur BlueStacks le 21/09).
    iget-boolean v0, p0, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichChatHidden:Z

    if-eqz v0, :chat_traces_shown

    const-string v0, "chat masque"

    goto :chat_traces_done

    :chat_traces_shown
    const-string v0, "chat affiche"

    :chat_traces_done
    return-object v0
.end method

.method private twouichChatCollapse()V
    .locals 3

    # Chat replié : le bloc chat et la saisie disparaissent et la vidéo prend
    # tout l'écran. Replier n'a d'intérêt que si l'image en profite : mesuré le
    # 21/09, le repli laissait la vidéo en 16:9 et deux tiers d'écran noirs.
    # Téléphone seulement : même garde que twouichPhoneStackedLayout, dont
    # cette méthode est le pendant replié.
    invoke-virtual {p0}, Landroid/content/Context;->getResources()Landroid/content/res/Resources;

    move-result-object v0

    invoke-virtual {v0}, Landroid/content/res/Resources;->getConfiguration()Landroid/content/res/Configuration;

    move-result-object v0

    iget v0, v0, Landroid/content/res/Configuration;->smallestScreenWidthDp:I

    const/16 v1, 0x258

    if-ge v0, v1, :return_chat_collapse

    # Vidéo plein écran : de NOUVEAUX paramètres, sans aucune règle — une
    # instance fraîche n'en porte pas, la vue remplit donc le parent.
    # L'empilement est rétabli au dépli par twouichPhoneStackedLayout : la
    # géométrie empilée n'existe qu'à un seul endroit.
    const-string v0, "ExoPlayer"

    invoke-direct {p0, v0}, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichPhoneView(Ljava/lang/String;)Landroid/view/View;

    move-result-object v0

    if-eqz v0, :return_chat_collapse

    const/4 v1, -0x1

    new-instance v2, Landroid/widget/RelativeLayout$LayoutParams;

    invoke-direct {v2, v1, v1}, Landroid/widget/RelativeLayout$LayoutParams;-><init>(II)V

    invoke-virtual {v0, v2}, Landroid/view/View;->setLayoutParams(Landroid/view/ViewGroup$LayoutParams;)V

    # Le chat et la saisie sont RETIRÉS (GONE), pas seulement transparents :
    # c'est tout l'intérêt du repli sur un écran de téléphone.
    const-string v0, "ChatRecycleView"

    invoke-direct {p0, v0}, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichPhoneView(Ljava/lang/String;)Landroid/view/View;

    move-result-object v0

    if-eqz v0, :chat_collapse_input

    const/16 v1, 0x8

    invoke-virtual {v0, v1}, Landroid/view/View;->setVisibility(I)V

    :chat_collapse_input
    const-string v0, "SendMessageWindow"

    invoke-direct {p0, v0}, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichPhoneView(Ljava/lang/String;)Landroid/view/View;

    move-result-object v0

    if-eqz v0, :return_chat_collapse

    const/16 v1, 0x8

    invoke-virtual {v0, v1}, Landroid/view/View;->setVisibility(I)V

    :return_chat_collapse
    return-void
.end method

.method private twouichChatApply(Z)V
    .locals 2

    # Une seule source de vérité : le champ est écrit ici, puis lu par
    # twouichChatTraces (trace logcat) et par twouichPhoneStackedLayout (qui
    # refuse de ressusciter un chat replié à chaque reprise d'activité).
    # IGET/IPUT (champ d'instance) : un sget compile mais lève une
    # IncompatibleClassChangeError au tap (attrapé sur BlueStacks le 21/09).
    iput-boolean p1, p0, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichChatHidden:Z

    invoke-direct {p0}, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichChatTraces()Ljava/lang/String;

    move-result-object v0

    const-string v1, "Twouich"

    invoke-static {v1, v0}, Landroid/util/Log;->i(Ljava/lang/String;Ljava/lang/String;)I

    # Persistance : le choix survit à la fermeture de l'application (relu par
    # twouichChatRestore au démarrage du lecteur). Le contrat, ce sont le
    # fichier et la clé — ils doivent rester les mêmes des deux côtés.
    const-string v0, "twouich"

    const/4 v1, 0x0

    invoke-virtual {p0, v0, v1}, Landroid/content/Context;->getSharedPreferences(Ljava/lang/String;I)Landroid/content/SharedPreferences;

    move-result-object v0

    invoke-interface {v0}, Landroid/content/SharedPreferences;->edit()Landroid/content/SharedPreferences$Editor;

    move-result-object v0

    const-string v1, "chat_hidden"

    invoke-interface {v0, v1, p1}, Landroid/content/SharedPreferences$Editor;->putBoolean(Ljava/lang/String;Z)Landroid/content/SharedPreferences$Editor;

    move-result-object v0

    invoke-interface {v0}, Landroid/content/SharedPreferences$Editor;->apply()V

    # Le champ est écrit AVANT de choisir la disposition : les deux chemins
    # lisent l'état pour se garder eux-mêmes.
    if-eqz p1, :chat_apply_stacked

    invoke-direct {p0}, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichChatCollapse()V

    return-void

    :chat_apply_stacked
    invoke-direct {p0}, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichPhoneStackedLayout()V

    return-void
.end method

.method private twouichChatRestore()V
    .locals 3

    # État du chat relu au démarrage du lecteur : le choix de l'utilisateur
    # survit à la fermeture de l'application. Une seule lecture par instance —
    # ensuite le champ est la seule source de vérité, écrit par
    # twouichChatApply (et la préférence n'est écrite qu'au même endroit).
    # IGET sur un champ d'instance (cf. twouichChatTraces pour la leçon).
    iget-boolean v0, p0, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichChatRestored:Z

    # if-nez : on saute quand la relecture a DÉJÀ eu lieu (v0 = 1). Écrit
    # if-eqz le 21/09, le garde sautait sur un processus neuf (v0 = 0) et la
    # méthode sortait aussitôt : la préférence n'était jamais lue, sans le
    # moindre journal — le chat replié se rouvrait à chaque lancement. Sonde
    # posée en tête de la méthode pour trancher ("restauration : entrée"
    # journalisée, trace d'état absente).
    if-nez v0, :restore_done

    const/4 v0, 0x1

    iput-boolean v0, p0, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichChatRestored:Z

    const-string v0, "twouich"

    const/4 v1, 0x0

    invoke-virtual {p0, v0, v1}, Landroid/content/Context;->getSharedPreferences(Ljava/lang/String;I)Landroid/content/SharedPreferences;

    move-result-object v0

    const-string v1, "chat_hidden"

    const/4 v2, 0x0

    invoke-interface {v0, v1, v2}, Landroid/content/SharedPreferences;->getBoolean(Ljava/lang/String;Z)Z

    move-result v1

    iput-boolean v1, p0, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichChatHidden:Z

    # Trace distincte de celle du toggle : « état relu » n'est pas « tap ».
    if-eqz v1, :restore_shown

    const-string v2, "chat restaure masque"

    goto :restore_log

    :restore_shown
    const-string v2, "chat restaure affiche"

    :restore_log
    const-string v0, "Twouich"

    invoke-static {v0, v2}, Landroid/util/Log;->i(Ljava/lang/String;Ljava/lang/String;)I

    # La disposition suit l'état relu, par le même chemin que le toggle.
    invoke-direct {p0, v1}, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichChatApply(Z)V

    :restore_done
    return-void
.end method

.method public twouichPhoneChatToggle(Landroid/view/View;)V
    .locals 2

    # Le tap ne fait que basculer l'état, puis délègue : twouichChatHidden reste
    # la seule source de vérité, et la disposition suit l'état (replié : vidéo
    # plein écran ; affiché : empilement). Le bouton ne bouge jamais de la
    # vidéo : ancré ailleurs, il finissait dans le même rectangle que le bouton
    # d'incrustation, donc sous lui, donc intappable (mesuré le 21/09).
    const/4 v0, 0x1

    iget-boolean v1, p0, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichChatHidden:Z

    if-eqz v1, :chat_toggle_hide

    const/4 v0, 0x0

    :chat_toggle_hide
    invoke-direct {p0, v0}, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichChatApply(Z)V

    return-void
.end method
"""

# Méthode exacte qui prouve la présence des greffons chat — jamais un nom nu,
# les commentaires des méthodes citent leurs voisines (piège du 21/09). C'est
# aussi le MARQUEUR DE VERSION du câblage : elle doit rester la plus récente des
# méthodes chat, pour qu'un arbre écrit par une version antérieure soit nettoyé
# puis reposé (l'état persisté ajouté le 21/09 a coûté ce changement).
CHAT_REPAIR_ANCHOR = ".method private twouichChatRestore()V"

GRAFT_DIR = "com/twouich/adblock"

# Méthode remplacée dans z3/u$b (Factory OkHttpDataSource d'ExoPlayer, Lz3/l$a).
# Chaque source de données HLS passe désormais par notre wrapper.
FACTORY_OLD = re.compile(
    r"\.method public bridge synthetic a\(\)Lz3/l;\r?\n.*?\r?\n\.end method",
    re.DOTALL,
)
FACTORY_NEW = """.method public bridge synthetic a()Lz3/l;
    .locals 2

    invoke-virtual {p0}, Lz3/u$b;->b()Lz3/u;

    move-result-object v0

    new-instance v1, Lcom/twouich/adblock/AdBlockDataSource;

    invoke-direct {v1, v0}, Lcom/twouich/adblock/AdBlockDataSource;-><init>(Lz3/l;)V

    return-object v1
.end method"""

# Self-test embarqué : exécuté une fois par démarrage, il rejoue des playlists
# publicitaires Twitch réelles dans le code compilé et publie son verdict sur
# logcat. C'est la seule preuve déterministe que le filtre agit vraiment : les
# quatre bugs qui ont cassé la lecture étaient invisibles pour les tests hors
# appareil et n'apparaissaient qu'à la lecture d'une vraie playlist.
SELFTEST_PATH = "smali/com/s0und/s0undtv/MainApp.smali"
APP_ONCREATE = re.compile(
    r"(?m)^([ \t]*invoke-super \{p0\}, Landroid/app/Application;->onCreate\(\)V\r?\n)"
)
SELFTEST_HOOK = (
    r"\1\n    invoke-static {}, Lcom/twouich/adblock/SelfTest;->run()V\n"
)

# Étape 3 : mise à jour automatique — tout doit pointer vers notre dépôt,
# plus jamais vers celui de S0und (sinon l'app tenterait de s'écraser elle-même).
URL_FILES = [
    "smali_classes2/com/s0und/s0undtv/helpers/UpdateHelper.smali",
    "smali_classes2/com/s0und/s0undtv/helpers/a.smali",
]
DEAD_UPDATE_URL = "https://share.s0und.cloudns.cl/app-release.apk"

# The upstream updater compared releases to a hard-coded 144, so it repeatedly
# offered the already-installed build. Read the installed package version instead.
UPDATE_VERSION_CALL = "    invoke-direct {p0}, Lcom/s0und/s0undtv/helpers/a;->i()I\n\n    move-result v1"
UPDATE_VERSION_METHOD = """.method private i()I
    .locals 3

    :try_start_0
    iget-object v0, p0, Lcom/s0und/s0undtv/helpers/UpdateHelper;->a:Ljava/lang/ref/WeakReference;
    invoke-virtual {v0}, Ljava/lang/ref/Reference;->get()Ljava/lang/Object;
    move-result-object v0
    check-cast v0, Landroid/content/Context;
    invoke-virtual {v0}, Landroid/content/Context;->getPackageManager()Landroid/content/pm/PackageManager;
    move-result-object v1
    invoke-virtual {v0}, Landroid/content/Context;->getPackageName()Ljava/lang/String;
    move-result-object v2
    const/4 v0, 0x0
    invoke-virtual {v1, v2, v0}, Landroid/content/pm/PackageManager;->getPackageInfo(Ljava/lang/String;I)Landroid/content/pm/PackageInfo;
    move-result-object v0
    iget v0, v0, Landroid/content/pm/PackageInfo;->versionCode:I
    return v0
    :try_end_0
    .catch Ljava/lang/Exception; {:try_start_0 .. :try_end_0} :catch_0

    :catch_0
    move-exception v0
    const/4 v0, -0x1
    return v0
.end method

"""

# Étape 3b : le socle upstream est un build beta — le flag gravé
# Lcom/s0und/s0undtv/b;->a:Z = true fait écrire pref_update_channel = "1"
# (Beta) au premier lancement de TOUTE installation neuve (MainApp.p()).
# Or, sur le canal Beta, l'updater n'accepte que des entrées ReleaseType: 1 :
# une update.json ne publiant qu'une entrée stable n'y produit AUCUN dialogue,
# sans erreur nulle part. Forcer le flag à false rend le canal stable par
# défaut : g() lit "0" quand la préférence est absente, ce qui est exactement
# ce que nous publions.
BETA_FLAG_PATH = "smali/com/s0und/s0undtv/b.smali"
BETA_FLAG_OLD = ".field public static final a:Z = true"
BETA_FLAG_NEW = ".field public static final a:Z = false"

# ── Étape 4b : métadonnées « Application info » ──────────────────────────────
# La page « Application info » (Réglages) — plus l'écran debug et le bandeau du
# lecteur — ne lisent PAS le manifeste : ce sont des littéraux en dur laissés
# par l'amont dans le smali (beta_144 / 144 / STV-64-custom-proxy-servers /
# la date du 28/12/2025 gravée dans Lcom/s0und/s0undtv/b;->b). bump_version()
# ne touche que le manifeste et apktool.yml : sans la réécriture ci-dessous,
# CHAQUE release réaffiche le build amont — mesuré le 06/10 sur la v1.0.21
# installée, sur le Xiaomi (Android 16) comme sur BlueStacks.
#
# Un correctif manuel avait bien été posé le 21/09 sur l'arbre (v1.0.12), mais
# jamais codifié : build.sh redésassemble dès que versionName change, il était
# donc perdu au bump suivant — deux bulletins de CHANGELOG non reproductibles.
#
# Les MÊMES littéraux servent aussi à la détection « mise à jour → page
# Nouveautés » : MainFragment.C4() les ÉCRIT dans les prefs, P6/c.b() les
# COMPARE. Les deux côtés sont réécrits ensemble, sinon la comparaison croise
# deux identités et la page « Nouveautés » ne s'ouvre plus après une mise à jour.
APP_INFO_BRANCH = "Twouich master (fork de S0undTV)"
APP_INFO_SETTINGS = "smali_classes2/com/s0und/s0undtv/fragments/SettingsFragment$a.smali"
APP_INFO_MAIN = "smali_classes2/com/s0und/s0undtv/fragments/MainFragment.smali"
APP_INFO_READ = "smali_classes2/P6/c.smali"  # P6/c.b() : la lecture du comparateur
APP_INFO_DEBUG = "smali/com/s0und/s0undtv/activities/DebugActivity.smali"
APP_INFO_PLAYER = "smali/com/s0und/s0undtv/activities/PlayerActivity.smali"
APP_INFO_BUILD = "smali/com/s0und/s0undtv/b.smali"  # flag beta + date de build
APP_INFO_PATHS = (
    APP_INFO_SETTINGS,
    APP_INFO_MAIN,
    APP_INFO_READ,
    APP_INFO_DEBUG,
    APP_INFO_PLAYER,
    APP_INFO_BUILD,
)
# Représentations en dur du build amont : leur présence dans l'un de ces
# fichiers après le patch est une rupture (le build mentirait sur son identité).
APP_INFO_UPSTREAM_LITERALS = (
    "beta_144",
    "STV-64-custom-proxy-servers (729e0f04)",
    "0x19b65dac213L",  # 2025-12-28 17:46:34 GMT+01:00
)


# ── Étape 2 : identité visuelle ───────────────────────────────────────────
# L'arbre `patch/branding/assets/res/` est produit par make_brand.py et recopié
# tel quel : une seule source de vérité pour l'écran de démarrage, les icônes et
# la bannière. Tout le reste (nom affiché, thème, palette) est réécrit ici.
BRAND_DIR = "branding/assets"
BRAND_RES = "branding/assets/res"
BRAND_JSON = "branding/assets/brand.json"
BRAND_EMIT = "python patch/branding/make_brand.py emit"

# Le rouge de S0und : il ne doit plus subsister sur aucune surface d'identité
# (écran de démarrage, bannière, icônes, pages embarquées). Seule la palette des
# thèmes garde sa teinte rouge — c'est un choix d'utilisateur, pas la marque.
DEAD_RED = "a30f2c"
PALETTE_FILES = {"values/colors.xml", "values/public.xml"}
TEXT_SUFFIXES = {".xml", ".html", ".htm", ".js", ".css", ".json", ".txt"}

APP_NAME_OLD = '<string name="app_name">S0undTV</string>'
APP_NAME_NEW = '<string name="app_name">Twouich</string>'
APP_LABEL_OLD = 'android:label="Sound TV"'
APP_LABEL_NEW = 'android:label="Twouich"'

# Les activités déclarent un thème rouge dans le manifeste ; le thème retenu à
# l'exécution est choisi par la préférence (sombre par défaut). On aligne la
# déclaration sur le violet Twitch : plus aucun aplat rouge au lancement.
MANIFEST_THEMES = [
    ("@style/AppTheme_Red", "@style/AppTheme_Purple"),
    ("@style/LeanbackPreferencesRed", "@style/LeanbackPreferencesPurple"),
]
SPLASH_THEME = "SplashScreenThemeVector"

# Pages légales Twouich : sources de vérité sous patch/branding/, injectées dans
# assets/ à l'étape 5 (mention légale + politique de confidentialité). La source
# fait foi : si le fichier source manque, le build échoue (pas de page muette).
LEGAL_PAGES = [
    ("branding/twouich_legal.html", "assets/twouich_legal.html",
     "Twouich — mentions légales"),
    ("branding/twouich_privacy.html", "assets/twouich_privacy.html",
     "Twouich — politique de confidentialité"),
]

ABOUT_OLD = """<body>
    <h1>Contact</h1>"""
ABOUT_NEW = """<body>
    <h1>Twouich</h1>
    <p class="spacing">
    <b>client: </b>an Android TV client for Twitch<br>
    <b>sources: </b><a href="https://github.com/Endymi0n74/Twouich">Twouich project</a><br>
    <b>based on: </b><a href="https://github.com/S0und/S0undTV">the original project</a><br>
    <b>credits: </b>thanks to the original authors and contributors. This build redistributes only patched binaries and the patches themselves.<br>
    </p>

    <hr>
    <h1>Contact</h1>"""

CHANGELOG_OLD = """    <hr>
    <h1>beta_144 (2025.12.28)</h1>"""
# Le titre porte la version réellement construite (passée par build.sh) : la page
# « Nouveautés » de l'app cite donc la release d'où vient le build, pas celle d'avant.
CHANGELOG_NEW = """    <hr>
    <h1>Twouich {version} ({date})</h1>
    <p class="spacing"><a href="https://github.com/Endymi0n74/Twouich">Twouich</a> — un client Android TV pour Twitch.</p>

    <h3>Ce qui change</h3>
    <ul>
        <li>Blocage des publicités SSAI dans les playlists Twitch avant lecture.</li>
        <li>Nouvelle identité Twouich : splash, icônes, bannière TV, thème violet et interface revue.</li>
        <li>Accent par défaut recoloré aux couleurs Twouich : plus de rouge d'origine dans l'interface.</li>
        <li>Mise à jour automatique depuis les releases Twouich.</li>
    </ul>

    <h3>Source et remerciements</h3>
    <ul>
        <li>Projet d'origine : <a href="https://github.com/S0und/S0undTV">S0undTV</a>.</li>
        <li>Merci à ses auteurs et contributeurs pour le travail initial.</li>
        <li>Ce projet redistribue uniquement des binaires patchés et les patchs associés.</li>
    </ul>

    <hr>

    <h1>beta_144 (2025.12.28)</h1>"""


# Cartes Leanback : la grille (BaseGridView, obfusquee en androidx/leanback/widget/e)
# est le premier point de passage de toute touche posee sur une rangee. On y
# branche TapClick, qui traduit un tap en clic (voir patch_smartphone_tap).
BASE_GRID_CLASS = ".class public abstract Landroidx/leanback/widget/e;"
TAP_HOOK_CALL = ("    invoke-static {p0, p1}, Lcom/twouich/adblock/TapClick;->"
                 "touch(Landroid/view/View;Landroid/view/MotionEvent;)Z")
TAP_HOOK_LABEL = ":twouich_tap_unhandled"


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


def install_graft(decoded: pathlib.Path, here: pathlib.Path) -> None:
    print("[1/5] Greffon anti-pub (AdBlockDataSource + PlaylistSanitizer + self-test)")
    src = here / "smali" / GRAFT_DIR
    dst = decoded / "smali_classes2" / GRAFT_DIR
    if not src.is_dir():
        fail(f"greffon absent : {src}")
    dst.mkdir(parents=True, exist_ok=True)
    for f in sorted(src.glob("*.smali")):
        shutil.copy2(f, dst / f.name)
        log(f"copié : {f.name}")

    factory = find_factory(decoded)
    text = factory.read_text(encoding="utf-8")
    if "AdBlockDataSource" in text:
        log("injection déjà présente dans z3/u$b.a()")
        return
    new_text, count = FACTORY_OLD.subn(FACTORY_NEW, text)
    if count != 1:
        fail(f"méthode z3/u$b.a() attendue 1 fois, trouvée {count} fois")
    factory.write_text(new_text, encoding="utf-8")
    log("injecté : z3/u$b.a() renvoie AdBlockDataSource")


def neutralize_firebase(decoded: pathlib.Path) -> None:
    """Désactive les composants Firebase hérités avant tout démarrage Android.

    Les bibliothèques peuvent rester dans le dex (elles font partie du binaire
    upstream), mais aucun provider/service/receiver Firebase ou Measurement ne
    doit être déclaré et aucun identifiant du projet S0und ne doit rester dans
    les ressources. Sans point d'entrée manifeste ni configuration, ces
    bibliothèques sont inertes et ne peuvent pas ouvrir de connexion réseau.
    """
    print("[1b/5] Télémétrie Firebase/Measurement désactivée")
    manifest = decoded / "AndroidManifest.xml"
    text = manifest.read_text(encoding="utf-8")
    text = re.sub(r"(?ms)^        <receiver[^>]*AppMeasurementReceiver[^>]*/>\r?\n", "", text)
    text = re.sub(r"(?ms)^        <service[^>]*AppMeasurement(?:Service|JobService)[^>]*/>\r?\n", "", text)
    text = re.sub(r"(?ms)^        <service[^>]*ComponentDiscoveryService[^>]*>.*?</service>\r?\n", "", text)
    text = re.sub(r"(?ms)^        <provider[^>]*FirebaseInitProvider[^>]*/>\r?\n", "", text)
    manifest.write_text(text, encoding="utf-8")

    strings = decoded / "res" / "values" / "strings.xml"
    text = strings.read_text(encoding="utf-8")
    removed = []
    dropping = False
    for line in text.splitlines():
        if '<string name="' in line and any(
            key in line for key in (
                'google_app_id', 'google_api_key', 'google_crash_reporting_api_key',
                'firebase_database_url', 'com.google.firebase.crashlytics.'
            )
        ):
            dropping = not line.rstrip().endswith('</string>')
            removed.append('')
            continue
        if dropping:
            if '</string>' in line:
                dropping = False
            removed.append('')
            continue
        removed.append(line)
    text = "\n".join(line for line in removed if line != "") + "\n"
    text, _ = re.subn(
        r"(?ms)^    <string name=\"(?:google_app_id|google_crash_reporting_api_key|firebase_database_url|com\\.google\\.firebase\\.crashlytics\\.[^\"]+)\">.*?</string>\\n?",
        "",
        text,
    )
    strings.write_text(text, encoding="utf-8")

    for rel in ("res/raw/firebase_common_keep.xml", "res/raw/firebase_crashlytics_keep.xml"):
        path = decoded / rel
        if path.exists():
            path.unlink()
    public = decoded / "res/values/public.xml"
    if public.is_file():
        text = public.read_text(encoding="utf-8")
        text = "\n".join(line for line in text.splitlines()
                         if not any(name in line for name in (
                             'name="firebase_common_keep"',
                             'name="firebase_crashlytics_keep"',
                             'name="com.google.firebase.crashlytics.mapping_file_id"',
                             'name="com.google.firebase.crashlytics.version_control_info"',
                             'name="firebase_database_url"',
                             'name="google_api_key"',
                             'name="google_app_id"',
                             'name="google_crash_reporting_api_key"',
                         ))) + "\n"
        public.write_text(text, encoding="utf-8")


def disable_remote_config_calls(decoded: pathlib.Path) -> None:
    """Neutralise les appels applicatifs à Firebase Remote Config.

    Le provider manifeste retiré empêche l'initialisation automatique, mais le
    code upstream appelait encore RemoteConfig au démarrage et dans le lecteur.
    Ces appels doivent devenir des no-op : sinon l'app peut planter en cherchant
    un Default FirebaseApp, et aucun trafic ne serait réellement garanti.
    """
    targets = [
        (decoded / "smali/com/s0und/s0undtv/MainApp.smali", "q", "V"),
        (decoded / "smali/com/s0und/s0undtv/activities/PlayerActivity.smali", "J3", "V"),
    ]
    replacement = ".method private {name}()V\n    .locals 0\n    return-void\n.end method"
    for path, name, ret in targets:
        if not path.is_file():
            fail(f"cible Remote Config absente : {path}")
        text = path.read_text(encoding="utf-8")
        # Le test d'idempotence porte sur le CORPS déjà remplacé, pas sur le motif :
        # le motif (méthode … .end method) matche encore après remplacement, donc
        # re.subn renvoyait toujours 1 et l'arbre déjà patché était réécrit à chaque
        # passage — avec les fins de ligne de la plateforme (CRLF sous Windows), ce
        # qui faisait diverger les smali entre le premier et le second passage
        # (constaté le 21/09 en vérifiant l'idempotence du patch).
        noop = replacement.format(name=name)
        if noop in text:
            log(f"déjà appliqué : {path.name}.{name}() sans Remote Config")
            continue
        pattern = rf"(?ms)^\.method private {re.escape(name)}\(\){ret}.*?^\.end method"
        new, count = re.subn(pattern, noop, text, count=1)
        if count == 0:
            fail(f"méthode Remote Config introuvable : {path.name}.{name}()")
        path.write_text(new, encoding="utf-8", newline="\n")
        log(f"désactivé : {path.name}.{name}() (Remote Config)")


def disable_crashlytics_facade(decoded: pathlib.Path) -> None:
    """Rend muet le facade applicatif upstream qui envoyait les erreurs à Crashlytics.

    Retirer seulement le provider ne suffit pas : le code de l'application appelait
    encore P6/e, dont chaque méthode demandait le singleton Firebase et provoquait
    une exception quand l'initialisation était désactivée. Les signatures restent
    intactes pour ne pas modifier les appelants, mais les cinq opérations deviennent
    des no-op locaux.
    """
    path = decoded / "smali_classes2/P6/e.smali"
    if not path.is_file():
        fail(f"facade Crashlytics absent : {path}")
    text = path.read_text(encoding="utf-8")
    pattern = re.compile(r"(?ms)^(\.method public static [a-e]\([^\n]*\)V\r?\n).*?^\.end method")
    def noop(match: re.Match[str]) -> str:
        return match.group(1) + "    .locals 0\n    return-void\n.end method"
    new, count = pattern.subn(noop, text)
    if count != 5:
        fail(f"facade Crashlytics P6/e : 5 méthodes attendues, trouvées {count}")
    if new != text:
        path.write_text(new, encoding="utf-8")
        log("désactivé : P6/e (facade Crashlytics applicative, 5 no-op)")
    else:
        log("déjà appliqué : P6/e (facade Crashlytics muette)")

    # Analytics applicatif : même principe, les signatures restent disponibles
    # mais les événements ne sortent plus de l'application.
    for rel, method_re, label in (
        ("smali_classes2/P6/b.smali", r"public static a", "P6/b.a()"),
        ("smali_classes2/P6/l.smali", r"private static i", "P6/l.i()"),
    ):
        target = decoded / rel
        source = target.read_text(encoding="utf-8")
        method = re.compile(rf"(?ms)^(\.method [^\r\n]*{method_re}[^\r\n]*\r?\n).*?^\.end method")
        rewritten, found = method.subn(
            lambda m: m.group(1) + "    .locals 0\n    return-void\n.end method",
            source,
            count=1,
        )
        if found != 1:
            if "    .locals 0\n    return-void\n.end method" in source:
                log(f"déjà appliqué : {label} (no-op)")
                continue
            fail(f"méthode Analytics introuvable : {rel}")
        target.write_text(rewritten, encoding="utf-8")
        log(f"désactivé : {label} (Analytics no-op)")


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
    # entière par le lieur ART (voir onWindowFocusChanged, §6 de memory.md).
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


# Connexion Twitch au doigt. Leanback compose le titre d'en-tête comme un
# simple libellé : sans session, il affiche la chaîne amont `login_relogin`
# (« Login to use the app »). Les entrées réelles — « Login (Preferred) »,
# « Login (Web) », « Login with Turbo » — sont des actions d'un menu latéral que
# la télécommande ouvre et que le doigt n'atteint pas : mesuré le 05/10/2026 sur
# le Xiaomi 24095PCADG (Android 16 / HyperOS), le tap, l'appui long et la touche
# MENU ouvrent autre chose, et l'accueil n'a plus la moindre rangée sans session.
# Le téléphone était donc IMPOSSIBLE à connecter — ni chat, ni « Abonnées », ni
# VOD réservées au compte — alors que la TV y accède à la télécommande.
#
# Le correctif pose un `OnClickListener` sur ce libellé, et rien d'autre :
#   - le garde est `twouichPhoneHeadersState() == 3`, soit exactement la
#     décision déjà employée par le portage (mode TV du système, ou ≥ 600 dp) :
#     une TV sort de la méthode avant tout contact avec une vue, son titre reste
#     inerte comme aujourd'hui ;
#   - l'action appelle `v4()`, le chemin de connexion déjà livré par l'amont
#     (« Login (Web) » -> LoginActivity) : aucun flux d'authentification
#     n'est réimplémenté, les mêmes garde-fous s'appliquent.
#     Pourquoi `v4()` et non `s4()` (« Login (Preferred) » -> AltLoginV2Activity)
#     alors que le menu Leanback préfère `s4()` : le « préféré » de l'amont
#     interroge un serveur HTTP du réseau local, `http://<ip>:13378/login`, dont
#     l'adresse est celle du poste de l'auteur. Mesuré le 05/10/2026 : sur le
#     réseau du téléphone (Xiaomi en 192.168.1.22/24, Freebox en .24) ce port
#     refuse la connexion — l'écran s'ouvre sur une URL morte. `v4()` ouvre la
#     page OAuth officielle de Twitch dans un WebView, sans tiers ; l'endpoint de
#     l'amont a été vérifié vivant le même jour (HTTP 302 de
#     `id.twitch.tv/oauth2/authorize` vers `twitch.tv/login`).
#   - le listener n'est posé que dans la branche de `c5()` qui AFFICHE le bandeau
#     de connexion : un utilisateur connecté n'a donc aucun gestionnaire sur son
#     titre, et la TV n'a jamais de bannière.
LOGIN_LISTENER = "com/twouich/phone/PhoneLoginOnClick"
# Ancre volontairement étroite : la ligne unique qui pose le bandeau
# « Login to use the app » (la constante amont `login_relogin`). Un bloc
# d'instructions ne tiendrait pas — apktool intercale des directives `.line`
# entre elles, et l'ancre casserait à la première recompilation de l'amont.
LOGIN_TITLE_MARKER = "    sget p1, Lcom/s0und/s0undtv/n;->k:I\n"
LOGIN_BIND_CALL = (
    "\n    # Le bandeau de connexion devient le bouton de connexion au doigt.\n"
    "    invoke-direct {p0}, Lcom/s0und/s0undtv/fragments/MainFragment;"
    "->twouichPhoneLoginBind()V\n"
)
LOGIN_METHODS = (
    "\n\n.method private twouichPhoneLoginBind()V\n"
    "    .locals 4\n"
    # Même garde que le panneau latéral : 3 = téléphone, 2 = télévision. Une TV
    # repart ici avant d'avoir touché une seule vue.
    "    invoke-direct {p0}, Lcom/s0und/s0undtv/fragments/MainFragment;"
    "->twouichPhoneHeadersState()I\n"
    "    move-result v0\n"
    "    const/4 v1, 0x3\n"
    "    if-ne v0, v1, :twouich_login_bind_done\n"
    # Le titre est un TextView d'identifiant `title_text` : on le résout par nom
    # (même méthode que twouichPhoneId côté lecteur) plutôt que par un id figé,
    # qui changerait à la prochaine compilation de l'amont.
    "    invoke-virtual {p0}, Landroidx/fragment/app/f;->B1()Landroid/content/Context;\n"
    "    move-result-object v1\n"
    "    invoke-virtual {v1}, Landroid/content/Context;->getResources()"
    "Landroid/content/res/Resources;\n"
    "    move-result-object v1\n"
    "    const-string v2, \"title_text\"\n"
    "    const-string v3, \"id\"\n"
    "    const-string v0, \"com.s0und.s0undtv\"\n"
    "    invoke-virtual {v1, v2, v3, v0}, Landroid/content/res/Resources;"
    "->getIdentifier(Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;)I\n"
    "    move-result v1\n"
    "    if-lez v1, :twouich_login_bind_done\n"
    # L'en-tête Leanback vit dans la FENÊTRE de l'activité, pas dans la vue du
    # fragment, et `findViewById` est une méthode de `View` : l'appeler sur le
    # Context lève `NoSuchMethodError` au démarrage (mesuré le 05/10/2026 sur le
    # Xiaomi, crash à l'ouverture de l'accueil). On passe donc par l'activité,
    # avec un test de type : sans activité, on repart au lieu de lever.
    "    invoke-virtual {p0}, Landroidx/fragment/app/f;->B1()Landroid/content/Context;\n"
    "    move-result-object v2\n"
    "    instance-of v3, v2, Landroid/app/Activity;\n"
    "    if-eqz v3, :twouich_login_bind_done\n"
    "    check-cast v2, Landroid/app/Activity;\n"
    "    invoke-virtual {v2}, Landroid/app/Activity;->getWindow()Landroid/view/Window;\n"
    "    move-result-object v2\n"
    "    invoke-virtual {v2}, Landroid/view/Window;->getDecorView()Landroid/view/View;\n"
    "    move-result-object v2\n"
    "    invoke-virtual {v2, v1}, Landroid/view/View;"
    "->findViewById(I)Landroid/view/View;\n"
    "    move-result-object v1\n"
    # En-tête pas encore monté (appel très tôt au démarrage) : on repart sans
    # bruit, le prochain passage de c5() réessaiera.
    "    if-eqz v1, :twouich_login_bind_done\n"
    "    new-instance v2, L" + LOGIN_LISTENER + ";\n"
    "    invoke-direct {v2, p0}, L" + LOGIN_LISTENER
    + ";-><init>(Lcom/s0und/s0undtv/fragments/MainFragment;)V\n"
    "    invoke-virtual {v1, v2}, Landroid/view/View;"
    "->setOnClickListener(Landroid/view/View$OnClickListener;)V\n"
    "    :twouich_login_bind_done\n"
    "    return-void\n"
    ".end method\n"
    "\n"
    ".method public twouichPhoneLogin(Landroid/view/View;)V\n"
    "    .locals 2\n"
    # Garde de téléphone redondant avec celui du poser : le listener peut être
    # rappelé après un changement de configuration qui bascule en mode TV.
    "    invoke-direct {p0}, Lcom/s0und/s0undtv/fragments/MainFragment;"
    "->twouichPhoneHeadersState()I\n"
    "    move-result v0\n"
    "    const/4 v1, 0x3\n"
    "    if-ne v0, v1, :twouich_login_done\n"
    # Chemin de connexion de l'amont, non réimplémenté : « Login (Web) ».
    "    invoke-direct {p0}, Lcom/s0und/s0undtv/fragments/MainFragment;->v4()V\n"
    "    :twouich_login_done\n"
    "    return-void\n"
    ".end method\n"
)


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


CARD_LAYOUTS = ("lb_image_card_view.xml", "custom_image_card_view.xml",
                "custom_image_card_view_texture_view.xml")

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


def install_selftest(decoded: pathlib.Path) -> None:
    """Branche le self-test sur le démarrage de l'application (une fois par
    processus). Le point d'ancrage est MainApp.onCreate : il existe dans toutes
    les betas, s'exécute avant toute activité et n'exige aucun écran dédié."""
    path = decoded / SELFTEST_PATH
    if not path.is_file():
        fail(f"classe Application introuvable : {SELFTEST_PATH}")
    text = path.read_text(encoding="utf-8")
    if "Lcom/twouich/adblock/SelfTest;" in text:
        log("injection déjà présente dans MainApp.onCreate()")
        return
    new_text, count = APP_ONCREATE.subn(SELFTEST_HOOK, text)
    if count != 1:
        fail(
            "méthode MainApp.onCreate() attendue 1 fois, "
            f"trouvée {count} fois — la cible a changé, adapter patch.py"
        )
    path.write_text(new_text, encoding="utf-8")
    log("injecté : MainApp.onCreate() exécute SelfTest.run()")


def replace_in_style(path: pathlib.Path, style: str, old: str, new: str, what: str) -> bool:
    """Remplace un attribut *dans un seul bloc <style name="style">*.

    Le même couple clé/valeur existe dans une dizaine de thèmes : réécrire le
    fichier entier changerait aussi les thèmes que l'utilisateur peut choisir.
    """
    text = path.read_text(encoding="utf-8")
    match = re.search(
        rf'(<style name="{re.escape(style)}"[^>]*>)(.*?)(</style>)', text, re.DOTALL
    )
    if match is None:
        fail(f"style introuvable : {style} dans {path.name}")
    body = match.group(2)
    if new in body and old not in body:
        log(f"déjà appliqué : {what}")
        return False
    if old not in body:
        fail(f"motif introuvable ({what}) dans {path.name} → style {style}")
    path.write_text(text[: match.start(2)] + body.replace(old, new) + text[match.end(2) :],
                    encoding="utf-8")
    log(f"appliqué : {what}")
    return True


def install_branding(decoded: pathlib.Path, here: pathlib.Path, version_name: str,
                     release_date: str) -> dict[str, str]:
    print("[2/5] Identité Twouich (écran de démarrage, icônes, bannière, nom)")
    res = here / BRAND_RES
    if not (here / BRAND_JSON).is_file() or not res.is_dir():
        fail(f"assets de marque absents ({here / BRAND_DIR}) — lancer : {BRAND_EMIT}")
    brand = json.loads((here / BRAND_JSON).read_text(encoding="utf-8"))

    # 1. L'arborescence res/ du générateur est recopiée telle quelle : splash,
    #    bannière et icônes de lancement (mêmes noms de fichiers que l'original,
    #    donc aucun renommage de ressource à propager ailleurs).
    copied = 0
    for src in sorted(res.rglob("*")):
        if src.is_file():
            dst = decoded / "res" / src.relative_to(res)
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            copied += 1
    log(f"{copied} assets copiés dans res/ — piste {brand['variant']} « {brand['label']} »")

    # 2. Nom affiché : launcher, réglages, notification.
    strings = decoded / "res" / "values" / "strings.xml"
    replace_once(strings, APP_NAME_OLD, APP_NAME_NEW, "nom de l'application (app_name)")
    replace_once(
        strings,
        "section -> S0undTV. Notifications should be turned ON.",
        "section -> Twouich. Notifications should be turned ON.",
        "nom dans le résumé de la notification de test",
    )
    manifest = decoded / "AndroidManifest.xml"
    replace_once(manifest, APP_LABEL_OLD, APP_LABEL_NEW, "libellé de l'application (manifeste)")

    # 3. Plus aucun thème rouge déclaré, et le splash n'emprunte plus le rouge
    #    au thème rouge : la couleur d'accent passe au violet Twitch.
    for old, new in MANIFEST_THEMES:
        replace_once(manifest, old, new, f"manifeste : {old} → {new}")
    replace_in_style(
        decoded / "res" / "values" / "styles.xml",
        SPLASH_THEME,
        "<item name=\"android:colorPrimary\">@color/theme_red</item>",
        "<item name=\"android:colorPrimary\">@color/theme_purple</item>",
        "splash : couleur d'accent rouge → violet Twitch",
    )

    # 4. Palette : l'icône adaptative prenait le rouge de S0und en fond, le thème
    #    « violet » de l'app était le violet Twitch d'avant (#6441a4).
    colors = decoded / "res" / "values" / "colors.xml"
    replace_once(
        colors,
        '<color name="ic_launcher_background">#a30f2c</color>',
        f'<color name="ic_launcher_background">{brand["brand"]}</color>',
        "fond de l'icône adaptative",
    )
    replace_once(colors, '<color name="theme_purple">#6441a4</color>',
                 f'<color name="theme_purple">{brand["brand"]}</color>',
                 "thème violet : teinte Twitch actuelle")
    replace_once(colors, '<color name="theme_purple_bright">#8658db</color>',
                 '<color name="theme_purple_bright">#a970ff</color>',
                 "thème violet : accent clair")

    # 4b. L'accent d'usine est l'index 0 (« Red (default) », prefs_accent_color =
    #     "0") : c'est lui que les installations — neuves comme existantes —
    #     affichent, et c'est le rouge visible sur les cartes focalisées. Plutôt
    #     que de déplacer l'index par défaut (fragile côté smali, et muet pour
    #     les installations existantes qui gardent la valeur sauvegardée), on
    #     recolore la famille theme_red* avec la palette de marque : l'accent
    #     « par défaut » est visuellement Twouich, et le rouge de S0und sort des
    #     couleurs sélectionnables.
    replace_once(
        colors,
        '<color name="theme_red">#a30f2c</color>',
        f'<color name="theme_red">{brand["brand"]}</color>',
        "accent par défaut : theme_red → couleur de marque",
    )
    replace_once(
        colors,
        '<color name="theme_red_bright">#db002c</color>',
        '<color name="theme_red_bright">#a970ff</color>',
        "accent par défaut : theme_red_bright → accent clair",
    )
    replace_once(
        colors,
        '<color name="theme_red_dark">#4d000f</color>',
        f'<color name="theme_red_dark">{brand["brand_dark"]}</color>',
        "accent par défaut : theme_red_dark → fond sombre de marque",
    )
    replace_once(
        colors,
        '<color name="theme_red_main_background">#1f0006</color>',
        '<color name="theme_red_main_background">#130c1f</color>',
        "accent par défaut : theme_red_main_background → fond principal de marque",
    )
    replace_once(
        decoded / "res" / "values" / "arrays.xml",
        "<item>Red (default)</item>",
        "<item>Twouich</item>",
        "réglages : libellé de l'accent par défaut",
    )

    # 5. Pages embarquées (À propos / Nouveautés) : fond rouge → fond sombre, et
    #    l'en-tête dit ce qu'est ce build. Fins de ligne canonisées en LF : ces
    #    fichiers sont stockés bruts dans l'APK, et la traduction CRLF (Windows)
    #    / LF (Linux) de Python briserait la reproductibilité inter-plateformes.
    #    Conformité HTML sans impact (CRLF n'est qu'une tolérance d'affichage).
    #    La date affichée est une constante de build (build.sh) — pas today() :
    #    sinon chaque journée de rebuild change les octets du livrable.
    about = decoded / "assets" / "S0undTV_about.html"
    replace_once(about, ABOUT_OLD, ABOUT_NEW, "page À propos : en-tête Twouich")
    replace_once(about, "background-color: #a30f2d00;", "background-color: #0e0e10;",
                 "page À propos : fond")
    # L'ancien contact block contenait le Discord et le test beta. Les crédits
    # ci-dessus remplacent cette section : ne laissez pas une page de compatibilité
    # technique devenir une surface de marque ou de support historique.
    about_text = about.read_text(encoding="utf-8")
    about_text = re.sub(r"(?m)^\s*<b>discord:.*?\n", "", about_text)
    about_text = re.sub(r"(?m)^\s*<b>beta:.*?\n", "", about_text)
    # Liens vers les pages légales embarquées (remplacent la ligne « Legal »
    # upstream, qui n'était qu'un disclaimer sans politique de confidentialité).
    LEGAL_BLOCK = (
        "    <a href=\"file:///android_asset/twouich_legal.html\">Mentions légales</a>"
        " &nbsp;·&nbsp; "
        "<a href=\"file:///android_asset/twouich_privacy.html\">"
        "Politique de confidentialité</a>"
    )
    if LEGAL_BLOCK not in about_text:
        about_text = about_text.replace(
            '    <div class="legal">',
            f"{LEGAL_BLOCK}\n    <div class=\"legal\">",
            1,
        )
        if LEGAL_BLOCK not in about_text:
            fail("page À propos : ancre du bloc légal introuvable")
        log("appliqué : page À propos : liens vers les pages légales")
    else:
        log("déjà appliqué : page À propos : liens vers les pages légales")
    about.write_text(about_text.replace("\r\n", "\n"), encoding="utf-8", newline="\n")

    # La « Politique de confidentialité » du menu latéral (MainFragment) ouvre
    # PrivacyPolicyActivity, qui charge une politique upstream en ligne
    # (Google Sites de S0undTV) : hors sujet pour ce fork. On la repointe vers
    # la page locale embarquée — même fenêtre, pas de réseau, contenu Twouich.
    privacy_act = decoded / "smali/com/s0und/s0undtv/activities/PrivacyPolicyActivity.smali"
    replace_once(
        privacy_act,
        'const-string v0, "https://sites.google.com/view/privacy-policy-for-s0undtv/home"',
        'const-string v0, "file:///android_asset/twouich_privacy.html"',
        "PrivacyPolicyActivity : politique Twouich locale au lieu de la page upstream",
    )

    # Injection des pages légales (source = patch/branding/, canonisation LF,
    # cf. plus haut : ces fichiers sont stockés bruts dans l'APK).
    for src_name, dest_rel, what in LEGAL_PAGES:
        src = here / src_name
        if not src.is_file():
            fail(f"source de page légale manquante : {src} — le build refuse d'embarquer une page muette")
        dest = decoded / dest_rel
        dest.write_text(src.read_text(encoding="utf-8").replace("\r\n", "\n"),
                        encoding="utf-8", newline="\n")
        log(f"appliqué : {what} (embarquée)")

    changelog = decoded / "assets" / "S0undTV_changelog.html"
    changelog_new = CHANGELOG_NEW.format(
        version=version_name, date=release_date
    )
    changelog_source = changelog.read_text(encoding="utf-8")
    heading_start = f"<h1>Twouich {version_name} ("
    date_start = changelog_source.find(heading_start)
    date_end = changelog_source.find(")</h1>", date_start)
    if date_start >= 0 and date_end >= 0:
        current_heading = changelog_source[date_start + len(heading_start):date_end]
        changelog_updated = (
            changelog_source[:date_start + len(heading_start)]
            + release_date + changelog_source[date_end:]
        )
        if changelog_updated != changelog_source:
            changelog.write_text(changelog_updated, encoding="utf-8", newline="\n")
            log(f"mis à jour : page Nouveautés : date {current_heading} → {release_date}")
        else:
            log("déjà appliqué : page Nouveautés : entrée Twouich")
    elif f"<h1>Twouich {version_name}" in changelog_source:
        fail(f"page Nouveautés : date de {version_name} introuvable pour mise à jour")
    else:
        # Un arbre déjà patché par une version ANTÉRIEURE ne contient plus le
        # bloc `beta_144` : c'est exactement le cas du repli `BASELINE_URL`, qui
        # part de notre dernière release publiée — sa page Nouveautés cite SA
        # version (`Twouich v1.0.25 (2026.10.24)`). Exiger le bloc d'origine y
        # échouait, donc tout clone neuf (et la CI) tombait ici au premier bump.
        # On réécrit alors le titre de l'entrée Twouich existante.
        previous = re.search(
            r"<h1>Twouich (v[0-9][^<(]*?) \(([^)]*)\)</h1>", changelog_source
        )
        if previous:
            changelog.write_text(
                changelog_source[:previous.start()]
                + f"<h1>Twouich {version_name} ({release_date})</h1>"
                + changelog_source[previous.end():],
                encoding="utf-8", newline="\n",
            )
            log(f"mis à jour : page Nouveautés : {previous.group(1)} → {version_name}")
        else:
            replace_once(
                changelog,
                CHANGELOG_OLD,
                changelog_new,
                "page Nouveautés : entrée Twouich",
            )
    replace_once(changelog, "background-color: #a30f2d;", "background-color: #0e0e10;",
                 "page Nouveautés : fond rouge → sombre")
    # Repartir de zéro signifie réellement supprimer l'historique HTML hérité :
    # le changelog ne garde que l'entrée Twouich courante et le lien de crédits
    # vers le projet source.
    changelog_text = changelog.read_text(encoding="utf-8")
    historical = re.search(r"\n\s*<h1>beta_144\b", changelog_text)
    if historical:
        changelog_text = changelog_text[:historical.start()] + "\n</body>\n</html>\n"
    # No inherited support channel or historical invitation survives in the new
    # page; credits point only to the source project above.
    changelog_text = re.sub(r"(?im)^.*(?:discord|discord channel|zmNjK2S).*$\n?", "", changelog_text)
    changelog.write_text(changelog_text.replace("\r\n", "\n"), encoding="utf-8", newline="\n")
    return brand


def patch_update_version_comparison(decoded: pathlib.Path) -> None:
    path = decoded / "smali_classes2/com/s0und/s0undtv/helpers/a.smali"
    text = path.read_text(encoding="utf-8")
    old = "    const/16 v1, 0x90"
    if UPDATE_VERSION_CALL in text:
        log("déjà appliqué : comparaison avec la version installée")
        return
    if old not in text:
        fail("comparaison de version figée introuvable dans helpers/a.smali")
    text = text.replace(old, UPDATE_VERSION_CALL, 1)
    marker = ".method b()V\n"
    if marker not in text:
        fail("point d'insertion de la méthode de version introuvable")
    text = text.replace(marker, UPDATE_VERSION_METHOD + marker, 1)
    path.write_text(text, encoding="utf-8")
    log("corrigé : l'updater compare désormais la version installée")


def force_stable_channel(decoded: pathlib.Path) -> None:
    """Étape 3b — Toute installation neuve démarre en canal Beta.

    Cause racine (mesurée sur appareil le 16/09) : le socle upstream est un
    build beta, flag gravé `b.a = true`, et MainApp.p() en déduit
    pref_update_channel = "1" au premier lancement. Or le canal Beta ne voit
    que des entrées ReleaseType: 1 — notre publication stable y est muette.
    Remettre le flag à false supprime l'impasse pour les nouveaux utilisateurs
    (les installations existantes gardent leur préférence, c'est voulu).
    """
    path = decoded / BETA_FLAG_PATH
    if not path.is_file():
        fail(f"fichier attendu absent : {BETA_FLAG_PATH}")
    text = path.read_text(encoding="utf-8")
    if BETA_FLAG_NEW in text:
        log("déjà appliqué : flag beta désactivé (canal stable par défaut)")
        return
    # `= false` est la valeur par défaut d'un booléen en Dalvik : apktool ne
    # l'écrit pas quand il redécode un dex déjà patché. Le champ nu (`a:Z`, sans
    # valeur) vaut donc déjà false — c'est l'état d'un arbre reparti de notre
    # dernière release (repli `BASELINE_URL`), et le refuser bloquait tout clone
    # neuf. On l'écrit explicitement : la forme canonique est celle que les
    # contrôles de fin de chaîne exigent.
    bare = re.search(r"(?m)^\.field public static final a:Z\s*$", text)
    if bare:
        path.write_text(
            text[:bare.start()] + BETA_FLAG_NEW + text[bare.end():],
            encoding="utf-8",
        )
        log("appliqué : flag beta désactivé (forme nue du dex redécodé)")
        return
    if BETA_FLAG_OLD not in text:
        fail(f"champ beta introuvable dans {BETA_FLAG_PATH} (attendu : {BETA_FLAG_OLD!r})")
    path.write_text(text.replace(BETA_FLAG_OLD, BETA_FLAG_NEW, 1), encoding="utf-8")
    log("corrigé : le flag beta gravé est désactivé (canal stable par défaut)")


def repoint_updater(decoded: pathlib.Path, apk_name: str) -> None:
    print("[3/5] Mise à jour automatique → dépôt Twouich")
    for rel in URL_FILES:
        path = decoded / rel
        if not path.is_file():
            fail(f"fichier attendu absent : {rel}")
        # Couvre github.com/<repo> ET raw.githubusercontent.com/<repo>
        replace_once(
            path,
            UPSTREAM,
            REPO,
            f"{path.name} : URLs de release",
        )

    patch_update_version_comparison(decoded)
    force_stable_channel(decoded)

    service = decoded / "smali_classes2/com/s0und/s0undtv/service/AutoUpdateService.smali"
    if service.is_file():
        desired = f"https://github.com/{REPO}/releases/latest/download/{apk_name}"
        text = service.read_text(encoding="utf-8")
        # Trois états possibles pour cette URL : celle d'amont (cloudns, morte),
        # celle d'une release de CE dépôt qui n'est pas la version construite —
        # c'est le cas du repli `BASELINE_URL`, qui part de la dernière release et
        # cite donc son nom d'APK —, et l'URL cible. Sans le cas intermédiaire,
        # tout clone neuf échouait ici au premier bump.
        published = re.search(
            r"https://github\.com/[^\"\s]+/releases/latest/download/[^\"\s]+\.apk", text
        )
        if desired in text:
            log("déjà appliqué : AutoUpdateService : endpoint cloudns mort")
        elif published:
            service.write_text(
                text[:published.start()] + desired + text[published.end():],
                encoding="utf-8",
            )
            log(f"mis à jour : AutoUpdateService : {published.group(0).rsplit('/', 1)[-1]} → {apk_name}")
        else:
            replace_once(
                service,
                DEAD_UPDATE_URL,
                desired,
                "AutoUpdateService : endpoint cloudns mort",
            )


def check_brand_assets(decoded: pathlib.Path, here: pathlib.Path) -> int:
    """Vérifie que chaque asset émis par le générateur est bien posé dans l'APK,
    octet pour octet. Un APK dont l'écran de démarrage n'a pas été remplacé est le
    pire des cas : il s'installe, démarre, et affiche encore la marque d'avant."""
    res = here / BRAND_RES
    checked = 0
    for src in sorted(res.rglob("*")):
        if not src.is_file():
            continue
        dst = decoded / "res" / src.relative_to(res)
        if not dst.is_file() or dst.stat().st_size != src.stat().st_size:
            fail(f"asset de marque absent ou différent : {dst.relative_to(decoded)}")
        checked += 1
    if checked == 0:
        fail("aucun asset de marque dans l'arbre décodé")
    return checked


def scan_dead_red(decoded: pathlib.Path) -> list[str]:
    """Fichiers d'identité portant encore le rouge de S0und (#a30f2c).

    La palette (`values/colors.xml`, `values/public.xml`) est exclue : la famille
    `theme_red*` y est recolorée par ailleurs (elle porte l'accent par défaut),
    et les identifiants de ressources ne sont pas des chaînes affichées.
    """
    found: list[str] = []
    for root in (decoded / "res", decoded / "assets"):
        for path in sorted(root.rglob("*")):
            if not path.is_file() or path.suffix.lower() not in TEXT_SUFFIXES:
                continue
            rel = path.relative_to(decoded).as_posix()
            if rel.removeprefix("res/") in PALETTE_FILES:
                continue
            if DEAD_RED in path.read_text(encoding="utf-8", errors="ignore").lower():
                found.append(rel)
    return found


def set_manifest_version(decoded: pathlib.Path, code: int, name: str) -> None:
    """apktool 3 sort versionCode/versionName du manifest vers apktool.yml et ne
    les réinjecte pas au build : on les réécrit donc explicitement dans le manifest,
    sinon l'APK produit n'a plus aucune version (installation refusée)."""
    manifest = decoded / "AndroidManifest.xml"
    text = manifest.read_text(encoding="utf-8")
    attrs = f'android:versionCode="{code}" android:versionName="{name}"'
    if attrs in text:
        log("déjà appliqué (manifest)")
        return
    # manifeste déjà porteur d'attributs de version : on les remplace
    new = re.sub(
        r'(\s)android:versionCode="[^"]*"',
        rf'\g<1>android:versionCode="{code}"',
        text,
        count=1,
    )
    new = re.sub(
        r'(\s)android:versionName="[^"]*"',
        rf'\g<1>android:versionName="{name}"',
        new,
        count=1,
    )
    if "android:versionCode" not in new:
        m = re.search(r'(package="[^"]*")', new)
        if not m:
            fail("élément <manifest package=…> introuvable")
        new = new[: m.end()] + " " + attrs + new[m.end() :]
    manifest.write_text(new, encoding="utf-8")
    log(f"manifest : versionCode={code} versionName={name}")


def bump_version(decoded: pathlib.Path, code: int, name: str) -> None:
    print(f"[4/5] Version → {name} (versionCode {code})")
    set_manifest_version(decoded, code, name)
    yml = decoded / "apktool.yml"
    text = yml.read_text(encoding="utf-8")
    if f"versionCode: {code}" in text and f"versionName: {name}" in text:
        log("déjà appliqué")
        return
    new = re.sub(r"(?m)^(\s*versionCode: )[^\r\n]*", rf"\g<1>{code}", text, count=1)
    new = re.sub(r"(?m)^(\s*versionName: )[^\r\n]*", rf"\g<1>{name}", new, count=1)
    if new == text:
        fail("versionInfo introuvable dans apktool.yml")
    yml.write_text(new, encoding="utf-8")
    log(f"versionCode={code} versionName={name}")


def build_time_epoch_ms(release_date: str) -> int:
    """Horodatage « Build time » gravé dans Lcom/s0und/s0undtv/b;->b.

    Affiché par la page « Application info » ET par l'écran debug (Date.toString),
    donc identique des deux côtés. Dérivé de la date de release — constante de
    build (VERSION_RELEASE_DATE de build.sh), jamais today() : l'affichage ne
    doit pas dépendre du jour où l'on recompile, au même titre que les octets.
    """
    try:
        day = datetime.datetime.strptime(release_date, "%Y.%m.%d")
    except ValueError:
        fail(f"--release-date illisible ({release_date!r}) : format attendu AAAA.MM.JJ")
    return int(day.replace(hour=12, tzinfo=datetime.timezone.utc).timestamp()) * 1000


def app_info_targets(code: int, name: str,
                     release_date: str) -> list[tuple[str, str, str, str]]:
    """Les (fichier, motif amont, remplacement, libellé) du correctif.

    Chaque motif est unique dans son fichier (vérifié : un `beta_144` par
    fichier, `const/16 v2, 0x90` distinct du `const/16 v1, 0x90` sans rapport
    de la ligne 1058 de SettingsFragment) : replace_once échoue bruyamment si
    l'amont change, c'est voulu.
    """
    build_time = f"0x{build_time_epoch_ms(release_date):x}"
    version_hex = f"0x{code:x}"
    return [
        # Page « Application info » (Réglages) : nom, code, branche.
        (APP_INFO_SETTINGS, 'const-string v2, "beta_144"',
         f'const-string v2, "{name}"', "Application info : version name"),
        (APP_INFO_SETTINGS, "const/16 v2, 0x90",
         f"const/16 v2, {version_hex}", f"Application info : version code ({code})"),
        (APP_INFO_SETTINGS, f'const-string v2, "STV-64-custom-proxy-servers (729e0f04)"',
         f'const-string v2, "{APP_INFO_BRANCH}"', "Application info : branche"),
        # Date de build (partagée : Réglages + écran debug).
        (APP_INFO_BUILD, "const-wide v1, 0x19b65dac213L",
         f"const-wide v1, {build_time}L", f"Build time → {release_date}"),
        # Écran debug.
        (APP_INFO_DEBUG, 'const-string v1, "Version name: beta_144"',
         f'const-string v1, "Version name: {name}"', "écran debug : version name"),
        (APP_INFO_DEBUG, 'const-string v1, "Version code: 144"',
         f'const-string v1, "Version code: {code}"', f"écran debug : version code ({code})"),
        (APP_INFO_DEBUG, 'const-string v1, "Build branch: STV-64-custom-proxy-servers (729e0f04)"',
         f'const-string v1, "Build branch: {APP_INFO_BRANCH}"', "écran debug : branche"),
        # Bandeau du lecteur.
        (APP_INFO_PLAYER, 'const-string p1, "App version: beta_144 | 144"',
         f'const-string p1, "App version: {name} | {code}"', "lecteur : bandeau de version"),
        # Détection « mise à jour → page Nouveautés » : l'ÉCRITURE (C4) puis la
        # LECTURE (P6/c.b) de la même identité — les deux, ou aucune.
        (APP_INFO_MAIN, 'const-string v2, "beta_144"',
         f'const-string v2, "{name}"', "prefs : identité écrite après mise à jour"),
        (APP_INFO_MAIN, "const/16 v2, 0x90",
         f"const/16 v2, {version_hex}", f"prefs : code écrit après mise à jour ({code})"),
        (APP_INFO_READ, 'const-string v1, "beta_144"',
         f'const-string v1, "{name}"', "détection de mise à jour : identité comparée"),
        (APP_INFO_READ, "const/16 v0, 0x90",
         f"const/16 v0, {version_hex}", f"détection de mise à jour : code comparé ({code})"),
    ]


def patch_app_info(decoded: pathlib.Path, code: int, name: str,
                   release_date: str, previous: tuple[str, int] = ("", 0)) -> None:
    """Réécrit les métadonnées de build gravées en dur dans le smali.

    Les motifs d'amont (`beta_144`, `0x90`) n'existent plus dans un arbre déjà
    livré : le repli `BASELINE_URL` repart de notre dernière release, où ces
    littéraux portent SA version. On accepte donc aussi la forme « greffée par
    la release précédente », dont l'identité est lue dans `apktool.yml` avant le
    bump — et on refuse toujours un motif absent, c'est le signal d'un amont qui
    a changé.
    """
    previous_name, previous_code = previous
    for rel, old, new, what in app_info_targets(code, name, release_date):
        if rel == APP_INFO_BUILD:
            continue  # date de build : gérée ci-dessous
        path = decoded / rel
        text = path.read_text(encoding="utf-8")
        if new in text:
            log(f"déjà appliqué : {what}")
            continue
        # Le littéral d'amont apparaît nu (`"beta_144"`) comme à l'intérieur
        # d'une phrase (`"Version name: beta_144"`, `"… | 144"`) : on propage
        # donc le remplacement dans toute la chaîne, nom puis code.
        candidates = [old]
        if previous_name and previous_name != "beta_144":
            candidates += [c.replace("beta_144", previous_name) for c in candidates]
        if previous_code and previous_code != 144:
            candidates += [
                c.replace(" 0x90", f" 0x{previous_code:x}")
                 .replace(' 144"', f' {previous_code}"')
                for c in candidates
            ]
        for candidate in candidates:
            if text.count(candidate) == 1:
                path.write_text(text.replace(candidate, new, 1), encoding="utf-8")
                log(f"appliqué : {what}")
                break
        else:
            fail(f"motif introuvable ({what}) dans {path} — la cible a changé, adapter patch.py")
    # La date de build n'est pas gravée en clair : c'est un epoch. On la
    # reconstruit donc à partir de la seule constante lisible dans <clinit>, ce
    # qui rend le correctif tolérant à un VERSION_RELEASE_DATE changé sans bump
    # de version (l'arbre réutilisé garde l'ancienne date, et le motif amont
    # n'y est plus — replace_once échouerait à juste titre mais sans être
    # exact : le problème serait la date, pas « la cible a changé »).
    build_file = decoded / APP_INFO_BUILD
    text = build_file.read_text(encoding="utf-8")
    want = f"const-wide v1, 0x{build_time_epoch_ms(release_date):x}L"
    found = re.search(r"const-wide v1, 0x[0-9a-f]+L", text)
    if not found:
        fail(f"constante de date de build introuvable dans {APP_INFO_BUILD}")
    if found.group(0) == want:
        log(f"déjà appliqué : Build time → {release_date}")
        return
    build_file.write_text(text.replace(found.group(0), want, 1), encoding="utf-8")
    log(f"appliqué : Build time {found.group(0)} → {want}")


def main() -> int:
    here = pathlib.Path(__file__).resolve().parent
    parser = argparse.ArgumentParser()
    parser.add_argument("--decoded", required=True, type=pathlib.Path)
    # Les valeurs du livrable viennent de build.sh, jamais d'un défaut recopié
    # ici (un défaut en retard donnerait un APK dont l'updater vise un asset
    # absent). Absentes, on les lit dans l'arbre : c'est le cas de la reprise
    # sur une copie déjà patchée (contrôle d'idempotence, TEST-DEVICE.md §8.17).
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
    patch_smartphone_navigation(decoded, here)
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

    print("[5/5] Contrôles")
    checks = 0
    for rel_or_marker, needle in [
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
    ]:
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
    # Le bouton du chat est RETIRÉ depuis la v1.0.12 : le chat vit sous la
    # vidéo, donc replier ne changeait plus la taille de l'image. La preuve est
    # donc l'INVERSE — plus de bouton dans le layout téléphone — tandis que la
    # machinerie du repli reste dans le lecteur (contrôlée ci-dessus).
    phone_layout = decoded / "res/layout/activity_player.xml"
    phone_layout_text = phone_layout.read_text(encoding="utf-8")
    for needle in ('twouich_phone_chat"',
                   'android:onClick="twouichPhoneChatToggle"'):
        if needle in phone_layout_text:
            fail(f"contrôle échoué : le bouton du chat est encore dans le lecteur "
                 f"({needle})")
        checks += 1
    # Garde-fou : setVisibility(int) recevait un objet LayoutParams — erreur de
    # vérification Dalvik qui faisait planter le lecteur à l'ouverture.
    player_check = decoded / "smali/com/s0und/s0undtv/activities/PlayerActivity.smali"
    player_src = player_check.read_text(encoding="utf-8")
    for reg in ("v5", "v6"):
        if f"invoke-virtual {{{reg}, v0}}, Landroid/view/View;->setVisibility(I)V" in player_src:
            fail(f"contrôle échoué : setVisibility({reg}) reçoit un LayoutParams au lieu d'un int")
        if f"invoke-virtual {{{reg}, v9}}, Landroid/view/View;->setVisibility(I)V" not in player_src:
            fail(f"contrôle échoué : setVisibility({reg}) attendu avec un registre entier")
    checks += 2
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
    # L'état du chat est relu au DÉMARRAGE du lecteur : le point d'entrée est
    # onResume, pas le rappel de focus (jamais dispatché sur BlueStacks/API 33,
    # mesuré le 21/09). Le contrôle lit le CORPS de onResume, pas le fichier.
    resume_head = player_src.find(".method protected onResume()V")
    if resume_head < 0:
        fail("contrôle échoué : onResume absent de PlayerActivity — état du chat non relu")
    resume_body = player_src[resume_head:player_src.find(".end method", resume_head)]
    if CHAT_RESTORE_CALL_LINE not in resume_body:
        fail("contrôle échoué : onResume ne relit pas l'état du chat au démarrage")
    if "twouichPhoneStackedLayout()V" not in resume_body:
        fail("contrôle échoué : onResume ne réapplique pas la visibilité du chat phone")
    checks += 1
    # Polarité du garde de relecture : la faute qui a coûté une session (le
    # corps ne s'exécutait jamais, sans le moindre journal — 21/09).
    # Le contrôle porte sur la FORME du garde dans la méthode, pas sur un nom
    # d'étiquette : un arbre redécodé depuis un APK déjà greffé (repli
    # `BASELINE_URL`) a perdu nos étiquettes — le compilateur les a remplacées
    # par des `:cond_0`, `:cond_1`, et une comparaison littérale échouait sur un
    # corps pourtant correct.
    restore_head = player_src.find(".method private twouichChatRestore()V")
    if restore_head < 0:
        fail("contrôle échoué : twouichChatRestore absent du lecteur")
    restore_body = player_src[restore_head:player_src.find(".end method", restore_head)]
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
    # Contrat de la persistance : le fichier et la clé sont écrits par
    # twouichChatApply et relus par twouichChatRestore — deux littéraux
    # divergents donneraient un état qui ne survit à rien, sans la moindre
    # erreur à l'exécution. Les deux littéraux doivent donc être présents
    # au moins deux fois (une écriture, une lecture).
    for literal in ('"chat_hidden"', '"twouich"'):
        if player_src.count(literal) < 2:
            fail(f"contrôle échoué : contrat de la préférence du chat incomplet ({literal})")
    checks += 1
    # Garde-fou : la vidéo 16:9 est calculée depuis la largeur ; sans plafond,
    # le chat reçoit une hauteur négative sur un écran plus large que haut
    # (mesuré le 20/09 : chat à 0 px, disposition inutilisable en paysage).
    source_player_start = player_src.find(".method private twouichPhoneStackedLayout()V")
    if source_player_start < 0:
        fail("contrôle échoué : layout téléphone absent")
    source_player_end = player_src.find(".end method", source_player_start)
    layout_declaration = player_src[source_player_start:source_player_end]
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
    # à ce projet (§6 de memory.md), et elle se relit ici en une ligne.
    for expected, what in (
        ("    if-lt v10, v7, :twouich_phone_video_fits",
         "le plafond vidéo doit être sauté quand la vidéo tient"),
        ("    if-ge v7, v3, :twouich_phone_room",
         "l'empilement doit se faire quand le chat a un tiers de l'écran"),
    ):
        if expected not in layout_declaration:
            fail(f"contrôle échoué : {what}")
        checks += 1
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
    view_head = player_src.find(".method private twouichPhoneView(")
    if view_head < 0:
        fail("contrôle échoué : twouichPhoneView absent du lecteur")
    view_body = player_src[view_head:player_src.find(".end method", view_head)]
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
    # Ordre : le garde précède la mise en place de l'empilement, et l'écriture de
    # l'état précède la restauration appelée à la sortie d'incrustation.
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
    manifest_path = decoded / "AndroidManifest.xml"
    manifest_text = manifest_path.read_text(encoding="utf-8")
    if "android:screenOrientation=\"sensorLandscape\"" in manifest_text:
        fail("contrôle échoué : une activité reste forcée en sensorLandscape")
    if "android:screenOrientation=\"fullSensor\"" not in manifest_text:
        fail("contrôle échoué : aucune activité multi-orientation fullSensor")
    checks += 1
    manifest_features = manifest_path
    feature_lines = [line for line in manifest_features.read_text(encoding="utf-8").splitlines()
                     if "<uses-feature" in line]
    if not feature_lines or any('android:required="false"' not in line for line in feature_lines):
        fail("contrôle échoué : chaque uses-feature doit porter android:required=\"false\"")
    checks += len(feature_lines)
    assets = check_brand_assets(decoded, here)
    checks += assets
    logos = scan_dead_red(decoded)
    if logos:
        fail("le rouge de S0und subsiste sur : " + ", ".join(logos))
    checks += 1
    # ── Empreinte des greffes (cf. STAMP_SUFFIX) ──────────────────────────────
    # Écrite seulement après des contrôles verts : un arbre estampillé est un
    # arbre dont les greffes sont celles de ce patch.py.
    stamp_now = GREFFE_FINGERPRINT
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
    log(f"{checks} contrôles OK ({assets} assets de marque + 1 balayage du rouge)")
    print("\n✅ patch.py terminé")
    return 0


if __name__ == "__main__":
    sys.exit(main())
