"""Constantes de patch.py : gabarits smali, noms de fichiers et valeurs figees.
Extraites de patch.py sans modification ; les etapes les importent en bloc."""

from __future__ import annotations

import pathlib
import re

def _smali_lines(*rows: str) -> str:
    """Assemble un bloc smali, une ligne par element.

    Les gabarits du fichier ecrivent leurs fins de ligne en echappement ; ici on
    les produit, pour n'avoir aucun caractere d'echappement a relire ni a casser
    en modifiant le bloc.
    """
    return "".join(row + chr(10) for row in rows)

REPO = "Endymi0n74/Twouich"

UPSTREAM = "S0und/S0undTV"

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

PATCH_DIR = pathlib.Path(__file__).resolve().parent
BRAND_EMIT = f"python {PATCH_DIR.name}/branding/make_brand.py emit"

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
