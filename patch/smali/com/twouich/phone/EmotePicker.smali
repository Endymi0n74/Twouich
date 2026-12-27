# EmotePicker — sélecteur d'émoticônes du chat, TÉLÉPHONE SEULEMENT.
#
# Twitch mobile propose, au-dessus de la rangée de saisie, un panneau
# « Souvent utilisées » (émoticônes récentes) et une grille de toutes les
# émoticônes disponibles. Twouich téléphone n'avait que le champ et le bouton
# Envoyer : ce greffon ajoute le bouton (layout include_send_chat_message_window_phone)
# et remplit le panneau `twouich_emote_panel` (layout twouich_emote_panel.xml,
# inclus dans le seul activity_player.xml téléphone) avec les émoticônes que le
# chat a déjà chargées : carte `g` de A6/c (BTTV/FFZ/7TV globales, FFZ/7TV et
# BTTV de chaîne) et carte statique `o` (BTTV globales), PLUS les émotes
# natives Twitch résolues par le tag IRC `emotes=` : le formateur A6/m.c appelle
# recordNative() pour chaque émote TWITCH rendue (code lu dans le message, URL
# via LA6/n.e()). Le registre `nativeEmotes` est fusionné dans la grille
# (« Toutes » et « Souvent utilisées »), sans écraser une émote tierce de même
# code, et persisté dans `twouich_emotes` (clé `native`, propres à la chaîne).
# Un clic insère le code de l'émoticône dans le champ de saisie (même voie que
# le bouton Envoyer, sans envoi) et mémorise l'ordre dans `twouich_emotes`.
#
# Aucune modification du flux d'envoi ni du chat TV : le panneau et le bouton
# n'existent que dans layout/ (téléphone), et les deux méthodes ajoutées à
# A6/c et A6/g se contentent de lire les cartes d'émoticônes existantes.
#
# Rappel des branchements smali : if-eqz saute si la valeur EST zéro (nulle),
# if-nez saute si elle NE l'est PAS ; if-eq/if-ne comparent deux registres.
.class public final Lcom/twouich/phone/EmotePicker;
.super Ljava/lang/Object;
.implements Landroid/view/View$OnClickListener;

.field private static activity:Landroid/app/Activity;
.field private static appContext:Landroid/content/Context;
.field private static emotes:Ljava/util/Map;
.field private static grid:Landroid/widget/LinearLayout;
.field private static idInput:I
.field private static idKeyboard:I
.field private static idTabAll:I
.field private static idTabRecent:I
.field private static input:Landroid/widget/EditText;
.field private static keyboardBtn:Landroid/widget/TextView;
.field private static listener:Lcom/twouich/phone/EmotePicker;
.field private static nativeEmotes:Ljava/util/HashMap;
.field private static nativeLoaded:Z
.field private static panel:Landroid/view/View;
.field private static showAll:Z
.field private static tabAll:Landroid/widget/TextView;
.field private static tabRecent:Landroid/widget/TextView;

.method public constructor <init>()V
    .locals 0

    invoke-direct {p0}, Ljava/lang/Object;-><init>()V

    return-void
.end method

# Appelé par PlayerActivity.twouichPhoneToggleEmotes (bouton du compositeur).
.method public static toggle(Landroid/app/Activity;)V
    .locals 1

    if-eqz p0, :tw_em_toggle_out

    invoke-static {p0}, Lcom/twouich/phone/EmotePicker;->ensure(Landroid/app/Activity;)V

    sget-object v0, Lcom/twouich/phone/EmotePicker;->panel:Landroid/view/View;

    if-eqz v0, :tw_em_toggle_out

    invoke-virtual {v0}, Landroid/view/View;->getVisibility()I

    move-result v0

    # 0 = VISIBLE : le panneau est ouvert, un second appui le referme.
    if-eqz v0, :tw_em_toggle_close

    invoke-static {}, Lcom/twouich/phone/EmotePicker;->openPanel()V

    return-void

    :tw_em_toggle_close
    invoke-static {}, Lcom/twouich/phone/EmotePicker;->closePanel()V

    :tw_em_toggle_out
    return-void
.end method

# Retrouve les vues du panneau à chaque appui (l'activité peut être recréée)
# et pose le listener unique sur les onglets, le clavier et le champ.
.method private static ensure(Landroid/app/Activity;)V
    .locals 7

    if-eqz p0, :tw_em_ensure_out

    sput-object p0, Lcom/twouich/phone/EmotePicker;->activity:Landroid/app/Activity;

    invoke-static {p0}, Lcom/twouich/phone/EmotePicker;->setContext(Landroid/content/Context;)V

    const/4 v0, 0x0

    sput-object v0, Lcom/twouich/phone/EmotePicker;->panel:Landroid/view/View;
    sput-object v0, Lcom/twouich/phone/EmotePicker;->grid:Landroid/widget/LinearLayout;
    sput-object v0, Lcom/twouich/phone/EmotePicker;->input:Landroid/widget/EditText;
    sput-object v0, Lcom/twouich/phone/EmotePicker;->tabRecent:Landroid/widget/TextView;
    sput-object v0, Lcom/twouich/phone/EmotePicker;->tabAll:Landroid/widget/TextView;
    sput-object v0, Lcom/twouich/phone/EmotePicker;->keyboardBtn:Landroid/widget/TextView;

    const-string v0, "twouich_emote_panel"
    invoke-static {p0, v0}, Lcom/twouich/phone/EmotePicker;->find(Landroid/app/Activity;Ljava/lang/String;)Landroid/view/View;
    move-result-object v1

    if-eqz v1, :tw_em_ensure_out

    const-string v0, "twouich_emote_grid"
    invoke-static {p0, v0}, Lcom/twouich/phone/EmotePicker;->find(Landroid/app/Activity;Ljava/lang/String;)Landroid/view/View;
    move-result-object v2

    if-eqz v2, :tw_em_ensure_out

    const-string v0, "ET_SendMessage"
    invoke-static {p0, v0}, Lcom/twouich/phone/EmotePicker;->find(Landroid/app/Activity;Ljava/lang/String;)Landroid/view/View;
    move-result-object v3

    if-eqz v3, :tw_em_ensure_out

    const-string v0, "twouich_emote_tab_recent"
    invoke-static {p0, v0}, Lcom/twouich/phone/EmotePicker;->find(Landroid/app/Activity;Ljava/lang/String;)Landroid/view/View;
    move-result-object v4

    if-eqz v4, :tw_em_ensure_out

    const-string v0, "twouich_emote_tab_all"
    invoke-static {p0, v0}, Lcom/twouich/phone/EmotePicker;->find(Landroid/app/Activity;Ljava/lang/String;)Landroid/view/View;
    move-result-object v5

    if-eqz v5, :tw_em_ensure_out

    const-string v0, "twouich_emote_keyboard"
    invoke-static {p0, v0}, Lcom/twouich/phone/EmotePicker;->find(Landroid/app/Activity;Ljava/lang/String;)Landroid/view/View;
    move-result-object v6

    if-eqz v6, :tw_em_ensure_out

    sput-object v1, Lcom/twouich/phone/EmotePicker;->panel:Landroid/view/View;

    check-cast v2, Landroid/widget/LinearLayout;
    sput-object v2, Lcom/twouich/phone/EmotePicker;->grid:Landroid/widget/LinearLayout;

    check-cast v3, Landroid/widget/EditText;
    sput-object v3, Lcom/twouich/phone/EmotePicker;->input:Landroid/widget/EditText;

    check-cast v4, Landroid/widget/TextView;
    sput-object v4, Lcom/twouich/phone/EmotePicker;->tabRecent:Landroid/widget/TextView;

    check-cast v5, Landroid/widget/TextView;
    sput-object v5, Lcom/twouich/phone/EmotePicker;->tabAll:Landroid/widget/TextView;

    check-cast v6, Landroid/widget/TextView;
    sput-object v6, Lcom/twouich/phone/EmotePicker;->keyboardBtn:Landroid/widget/TextView;

    invoke-virtual {v3}, Landroid/view/View;->getId()I
    move-result v0

    sput v0, Lcom/twouich/phone/EmotePicker;->idInput:I

    invoke-virtual {v4}, Landroid/view/View;->getId()I
    move-result v0

    sput v0, Lcom/twouich/phone/EmotePicker;->idTabRecent:I

    invoke-virtual {v5}, Landroid/view/View;->getId()I
    move-result v0

    sput v0, Lcom/twouich/phone/EmotePicker;->idTabAll:I

    invoke-virtual {v6}, Landroid/view/View;->getId()I
    move-result v0

    sput v0, Lcom/twouich/phone/EmotePicker;->idKeyboard:I

    # Un seul listener pour toute la durée du processus (les vues sont
    # retrouvées à chaque appui). if-nez saute quand il existe déjà.
    sget-object v0, Lcom/twouich/phone/EmotePicker;->listener:Lcom/twouich/phone/EmotePicker;

    if-nez v0, :tw_em_ensure_listener_ok

    new-instance v0, Lcom/twouich/phone/EmotePicker;

    invoke-direct {v0}, Lcom/twouich/phone/EmotePicker;-><init>()V

    sput-object v0, Lcom/twouich/phone/EmotePicker;->listener:Lcom/twouich/phone/EmotePicker;

    :tw_em_ensure_listener_ok
    invoke-virtual {v4, v0}, Landroid/view/View;->setOnClickListener(Landroid/view/View$OnClickListener;)V

    invoke-virtual {v5, v0}, Landroid/view/View;->setOnClickListener(Landroid/view/View$OnClickListener;)V

    invoke-virtual {v6, v0}, Landroid/view/View;->setOnClickListener(Landroid/view/View$OnClickListener;)V

    invoke-virtual {v3, v0}, Landroid/view/View;->setOnClickListener(Landroid/view/View$OnClickListener;)V

    :tw_em_ensure_out
    return-void
.end method

# Parcours de la hiérarchie par nom d'entrée de ressource. Utilisé quand
# Resources.getIdentifier ne résout pas le nom (table de ressources
# recompilée) : la vue porte son identifiant, getResourceEntryName le nomme.
.method private static scan(Landroid/view/View;Ljava/lang/String;)Landroid/view/View;
    .locals 5

    const/4 v0, 0x0

    if-eqz p0, :tw_scan_out

    invoke-virtual {p0}, Landroid/view/View;->getId()I
    move-result v1

    if-eqz v1, :tw_scan_children

    :try_start_0
    invoke-virtual {p0}, Landroid/view/View;->getResources()Landroid/content/res/Resources;
    move-result-object v2

    invoke-virtual {v2, v1}, Landroid/content/res/Resources;->getResourceEntryName(I)Ljava/lang/String;
    move-result-object v2

    invoke-virtual {p1, v2}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v2

    if-eqz v2, :tw_scan_children
    :try_end_0
    .catch Ljava/lang/Exception; {:try_start_0 .. :try_end_0} :catch_0

    return-object p0

    :catch_0
    move-exception v2

    :tw_scan_children
    instance-of v2, p0, Landroid/view/ViewGroup;

    if-eqz v2, :tw_scan_out

    move-object v4, p0

    check-cast v4, Landroid/view/ViewGroup;

    const/4 v1, 0x0

    invoke-virtual {v4}, Landroid/view/ViewGroup;->getChildCount()I
    move-result v2

    :tw_scan_loop
    if-ge v1, v2, :tw_scan_out

    invoke-virtual {v4, v1}, Landroid/view/ViewGroup;->getChildAt(I)Landroid/view/View;
    move-result-object v3

    invoke-static {v3, p1}, Lcom/twouich/phone/EmotePicker;->scan(Landroid/view/View;Ljava/lang/String;)Landroid/view/View;
    move-result-object v3

    if-nez v3, :tw_scan_next

    return-object v3

    :tw_scan_next
    add-int/lit8 v1, v1, 0x1

    goto :tw_scan_loop

    :tw_scan_out
    return-object v0
.end method

# findViewById par nom : les identifiants sont résolus à l'exécution pour ne
# pas dépendre de la table R obfusquée de l'amont. Si getIdentifier échoue
# (ou si la vue n'est pas trouvée), parcours de la hiérarchie par nom.
.method private static find(Landroid/app/Activity;Ljava/lang/String;)Landroid/view/View;
    .locals 4

    const/4 v0, 0x0

    if-eqz p0, :tw_em_find_out

    :try_start_0
    invoke-virtual {p0}, Landroid/content/Context;->getPackageName()Ljava/lang/String;
    move-result-object v1

    invoke-virtual {p0}, Landroid/content/Context;->getResources()Landroid/content/res/Resources;
    move-result-object v2

    const-string v3, "id"

    invoke-virtual {v2, p1, v3, v1}, Landroid/content/res/Resources;->getIdentifier(Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;)I
    move-result v1

    if-eqz v1, :tw_em_find_after_lookup

    invoke-virtual {p0, v1}, Landroid/app/Activity;->findViewById(I)Landroid/view/View;
    move-result-object v0
    :try_end_0
    .catch Ljava/lang/Exception; {:try_start_0 .. :try_end_0} :catch_0

    :tw_em_find_after_lookup
    if-eqz v0, :tw_em_find_scan

    return-object v0

    :tw_em_find_scan
    invoke-virtual {p0}, Landroid/app/Activity;->getWindow()Landroid/view/Window;
    move-result-object v1

    if-eqz v1, :tw_em_find_out

    invoke-virtual {v1}, Landroid/view/Window;->getDecorView()Landroid/view/View;
    move-result-object v1

    invoke-static {v1, p1}, Lcom/twouich/phone/EmotePicker;->scan(Landroid/view/View;Ljava/lang/String;)Landroid/view/View;
    move-result-object v0

    :tw_em_find_out
    return-object v0

    :catch_0
    move-exception v1

    const/4 v0, 0x0

    goto :tw_em_find_scan
.end method

.method public onClick(Landroid/view/View;)V
    .locals 3

    if-eqz p1, :tw_em_click_out

    # Cellule de la grille : son tag est le code de l'émoticône.
    invoke-virtual {p1}, Landroid/view/View;->getTag()Ljava/lang/Object;
    move-result-object v0

    instance-of v1, v0, Ljava/lang/String;

    if-eqz v1, :tw_em_click_not_emote

    check-cast v0, Ljava/lang/String;

    invoke-static {v0}, Lcom/twouich/phone/EmotePicker;->insertEmote(Ljava/lang/String;)V

    return-void

    :tw_em_click_not_emote
    invoke-virtual {p1}, Landroid/view/View;->getId()I
    move-result v0

    sget v1, Lcom/twouich/phone/EmotePicker;->idInput:I

    if-ne v0, v1, :tw_em_click_not_input

    invoke-static {}, Lcom/twouich/phone/EmotePicker;->closePanel()V

    return-void

    :tw_em_click_not_input
    sget v1, Lcom/twouich/phone/EmotePicker;->idTabRecent:I

    if-ne v0, v1, :tw_em_click_not_recent

    const/4 v0, 0x0

    sput-boolean v0, Lcom/twouich/phone/EmotePicker;->showAll:Z

    invoke-static {}, Lcom/twouich/phone/EmotePicker;->populate()V

    return-void

    :tw_em_click_not_recent
    sget v1, Lcom/twouich/phone/EmotePicker;->idTabAll:I

    if-ne v0, v1, :tw_em_click_not_all

    const/4 v0, 0x1

    sput-boolean v0, Lcom/twouich/phone/EmotePicker;->showAll:Z

    invoke-static {}, Lcom/twouich/phone/EmotePicker;->populate()V

    return-void

    :tw_em_click_not_all
    sget v1, Lcom/twouich/phone/EmotePicker;->idKeyboard:I

    if-ne v0, v1, :tw_em_click_out

    invoke-static {}, Lcom/twouich/phone/EmotePicker;->closePanel()V

    invoke-static {}, Lcom/twouich/phone/EmotePicker;->showKeyboard()V

    :tw_em_click_out
    return-void
.end method

# Cartes d'émoticônes de la connexion chat principale (A6/g -> A6/c).
.method private static getEmotes()Ljava/util/Map;
    .locals 2

    const/4 v0, 0x0

    sget-object v1, Lcom/twouich/phone/EmotePicker;->activity:Landroid/app/Activity;

    # if-eqz : sans activité (TV ou avant le lecteur), on garde le seul registre
    # natif persisté.
    if-eqz v1, :tw_em_ge_merge

    :try_start_0
    check-cast v1, Lcom/s0und/s0undtv/activities/PlayerActivity;

    invoke-virtual {v1}, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichPhoneEmotes()Ljava/util/Map;

    move-result-object v0
    :try_end_0
    .catch Ljava/lang/Exception; {:try_start_0 .. :try_end_0} :catch_0

    goto :tw_em_ge_merge

    :catch_0
    move-exception v1

    const/4 v0, 0x0

    :tw_em_ge_merge
    # if-nez : une carte existe déjà (BTTV/FFZ/7TV du chat), on la complète.
    if-nez v0, :tw_em_ge_store

    new-instance v0, Ljava/util/HashMap;

    invoke-direct {v0}, Ljava/util/HashMap;-><init>()V

    :tw_em_ge_store
    invoke-static {v0}, Lcom/twouich/phone/EmotePicker;->mergeNative(Ljava/util/Map;)V

    return-object v0
.end method

# URL de l'image d'une émoticône (A6/n.e()), ou null si l'objet n'en a pas.
.method private static emoteUrl(Ljava/lang/Object;)Ljava/lang/String;
    .locals 2

    const/4 v0, 0x0

    if-eqz p0, :tw_em_url_out

    # Émote native : la valeur de la carte est directement l'URL (String).
    instance-of v1, p0, Ljava/lang/String;

    if-eqz v1, :tw_em_url_not_string

    move-object v0, p0

    check-cast v0, Ljava/lang/String;

    return-object v0

    :tw_em_url_not_string
    :try_start_0
    move-object v1, p0

    check-cast v1, LA6/n;

    invoke-virtual {v1}, LA6/n;->e()Ljava/lang/String;
    move-result-object v0
    :try_end_0
    .catch Ljava/lang/Exception; {:try_start_0 .. :try_end_0} :catch_0

    :tw_em_url_out
    return-object v0

    :catch_0
    move-exception v1

    const/4 v0, 0x0

    return-object v0
.end method

# Aligne le panneau sur la largeur de la saisie : pleine largeur en portrait,
# colonne de droite en paysage (règle 11 = ALIGN_PARENT_RIGHT, retirée quand la
# largeur remplit le parent). Appelé à l'ouverture et à chaque disposition
# réappliquée (rotation), pour que le panneau ne déborde jamais de la saisie.
.method private static syncWidth(Landroid/app/Activity;)V
    .locals 5

    if-eqz p0, :tw_em_sw_out

    sget-object v0, Lcom/twouich/phone/EmotePicker;->panel:Landroid/view/View;

    if-eqz v0, :tw_em_sw_out

    const-string v1, "SendMessageWindow"

    invoke-static {p0, v1}, Lcom/twouich/phone/EmotePicker;->find(Landroid/app/Activity;Ljava/lang/String;)Landroid/view/View;
    move-result-object v1

    const/4 v2, -0x1

    if-eqz v1, :tw_em_sw_lp

    invoke-virtual {v1}, Landroid/view/View;->getLayoutParams()Landroid/view/ViewGroup$LayoutParams;
    move-result-object v1

    if-eqz v1, :tw_em_sw_lp

    iget v2, v1, Landroid/view/ViewGroup$LayoutParams;->width:I

    :tw_em_sw_lp
    invoke-virtual {v0}, Landroid/view/View;->getLayoutParams()Landroid/view/ViewGroup$LayoutParams;
    move-result-object v1

    if-eqz v1, :tw_em_sw_out

    iput v2, v1, Landroid/view/ViewGroup$LayoutParams;->width:I

    instance-of v3, v1, Landroid/widget/RelativeLayout$LayoutParams;

    if-eqz v3, :tw_em_sw_setlp

    check-cast v1, Landroid/widget/RelativeLayout$LayoutParams;

    # Toujours retirer la règle avant de la reposer : un paysage -> portrait
    # garderait sinon ALIGN_PARENT_RIGHT sur une largeur match_parent.
    # 11 = ALIGN_PARENT_RIGHT (règle concrète, comme la saisie en paysage) :
    # ALIGN_PARENT_END (19) posée à l'exécution n'est pas résolue par
    # RelativeLayout et laissait le panneau collé à gauche (mesuré sur le
    # Xiaomi le 27/12 : panneau [0,414][867,1168] pour une colonne droite
    # [1845,414][2712,1168]).
    const/16 v3, 0xb

    invoke-virtual {v1, v3}, Landroid/widget/RelativeLayout$LayoutParams;->removeRule(I)V

    const/4 v4, -0x1

    if-eq v2, v4, :tw_em_sw_setlp

    invoke-virtual {v1, v3}, Landroid/widget/RelativeLayout$LayoutParams;->addRule(I)V

    :tw_em_sw_setlp
    invoke-virtual {v0, v1}, Landroid/view/View;->setLayoutParams(Landroid/view/ViewGroup$LayoutParams;)V

    :tw_em_sw_out
    return-void
.end method

.method private static openPanel()V
    .locals 5

    # Un seul panneau à la fois : la boîte « Récompenses » se referme.
    invoke-static {}, Lcom/twouich/phone/ChannelRewards;->closeIfOpen()V

    sget-object v0, Lcom/twouich/phone/EmotePicker;->activity:Landroid/app/Activity;

    if-eqz v0, :tw_em_open_out

    sget-object v1, Lcom/twouich/phone/EmotePicker;->panel:Landroid/view/View;

    if-eqz v1, :tw_em_open_out

    invoke-static {}, Lcom/twouich/phone/EmotePicker;->getEmotes()Ljava/util/Map;
    move-result-object v0

    sput-object v0, Lcom/twouich/phone/EmotePicker;->emotes:Ljava/util/Map;

    const/4 v0, 0x0

    sput-boolean v0, Lcom/twouich/phone/EmotePicker;->showAll:Z

    invoke-static {}, Lcom/twouich/phone/EmotePicker;->populate()V

    # Largeur du panneau = celle du compositeur : en paysage la saisie occupe
    # la colonne de droite, le panneau doit s'y aligner (match_parent sinon).
    sget-object v0, Lcom/twouich/phone/EmotePicker;->activity:Landroid/app/Activity;

    invoke-static {v0}, Lcom/twouich/phone/EmotePicker;->syncWidth(Landroid/app/Activity;)V

    sget-object v0, Lcom/twouich/phone/EmotePicker;->panel:Landroid/view/View;

    const/4 v1, 0x0

    invoke-virtual {v0, v1}, Landroid/view/View;->setVisibility(I)V

    # Le panneau occupe le bas de l'écran (place du clavier, comme Twitch
    # mobile) : la saisie remonte au-dessus et le chat cesse de le recouvrir.
    invoke-virtual {v0}, Landroid/view/View;->getLayoutParams()Landroid/view/ViewGroup$LayoutParams;
    move-result-object v1

    if-eqz v1, :tw_em_open_no_raise

    iget v1, v1, Landroid/view/ViewGroup$LayoutParams;->height:I

    if-lez v1, :tw_em_open_no_raise

    invoke-static {v1}, Lcom/twouich/phone/EmotePicker;->adjustLayout(I)V

    :tw_em_open_no_raise
    # Le clavier laisse la place à la grille (comme Twitch mobile).
    sget-object v0, Lcom/twouich/phone/EmotePicker;->activity:Landroid/app/Activity;

    const-string v2, "input_method"

    invoke-virtual {v0, v2}, Landroid/content/Context;->getSystemService(Ljava/lang/String;)Ljava/lang/Object;
    move-result-object v0

    if-eqz v0, :tw_em_open_out

    check-cast v0, Landroid/view/inputmethod/InputMethodManager;

    sget-object v1, Lcom/twouich/phone/EmotePicker;->input:Landroid/widget/EditText;

    if-eqz v1, :tw_em_open_out

    invoke-virtual {v1}, Landroid/view/View;->getWindowToken()Landroid/os/IBinder;
    move-result-object v1

    const/4 v2, 0x0

    invoke-virtual {v0, v1, v2}, Landroid/view/inputmethod/InputMethodManager;->hideSoftInputFromWindow(Landroid/os/IBinder;I)Z

    :tw_em_open_out
    return-void
.end method

# Réapplique l'état du panneau après une nouvelle disposition (rotation, clavier,
# reprise, chat replié) : twouichPhoneStackedLayout a reposé la géométrie SANS
# lui. Tant que le panneau est visible, il reprend la largeur de la saisie et
# adjustLayout lui rend sa hauteur sous la saisie et le chat — sinon le panneau,
# resté ancré en bas, recouvrait la saisie (mesuré sur le Xiaomi le 27/12 :
# panneau [0,414][2712,1168] sur saisie [2041,995][2189,1132]).
# Le panneau est retrouvé depuis l'activité (jamais la référence statique seule :
# une activité recréée laisserait un panneau fantôme visible).
.method public static reapply(Landroid/app/Activity;)V
    .locals 2

    if-eqz p0, :tw_em_re_out

    sput-object p0, Lcom/twouich/phone/EmotePicker;->activity:Landroid/app/Activity;

    const-string v0, "twouich_emote_panel"

    invoke-static {p0, v0}, Lcom/twouich/phone/EmotePicker;->find(Landroid/app/Activity;Ljava/lang/String;)Landroid/view/View;
    move-result-object v0

    if-eqz v0, :tw_em_re_out

    sput-object v0, Lcom/twouich/phone/EmotePicker;->panel:Landroid/view/View;

    invoke-virtual {v0}, Landroid/view/View;->getVisibility()I
    move-result v1

    # if-nez : visibilité != 0 (panneau fermé), rien à repositionner.
    if-nez v1, :tw_em_re_out

    invoke-static {p0}, Lcom/twouich/phone/EmotePicker;->syncWidth(Landroid/app/Activity;)V

    invoke-virtual {v0}, Landroid/view/View;->getLayoutParams()Landroid/view/ViewGroup$LayoutParams;
    move-result-object v1

    if-eqz v1, :tw_em_re_out

    iget v1, v1, Landroid/view/ViewGroup$LayoutParams;->height:I

    # if-lez : hauteur <= 0 (inconnue), rien à réserver.
    if-lez v1, :tw_em_re_out

    invoke-static {v1}, Lcom/twouich/phone/EmotePicker;->adjustLayout(I)V

    :tw_em_re_out
    return-void
.end method

# Remonte la saisie de `delta` pixels (marge basse) et raccourcit le chat
# d'autant ; delta négatif = retour à la géométrie d'origine (fermeture).
# TwouichPhoneStackedLayout donne au chat la place entre la vidéo et la
# saisie via bottomMargin + hauteur ; on reprend exactement ce mécanisme,
# celui du clavier (marge IME). La veille PhoneLayoutWatch ne réagit pas :
# sa signature (largeur, hauteur, bas visible) ne change pas.
.method private static adjustLayout(I)V
    .locals 4

    if-eqz p0, :tw_em_adj_out

    sget-object v0, Lcom/twouich/phone/EmotePicker;->activity:Landroid/app/Activity;

    if-eqz v0, :tw_em_adj_out

    const-string v1, "SendMessageWindow"

    invoke-static {v0, v1}, Lcom/twouich/phone/EmotePicker;->find(Landroid/app/Activity;Ljava/lang/String;)Landroid/view/View;
    move-result-object v1

    if-eqz v1, :tw_em_adj_chat

    invoke-virtual {v1}, Landroid/view/View;->getLayoutParams()Landroid/view/ViewGroup$LayoutParams;
    move-result-object v2

    if-eqz v2, :tw_em_adj_chat

    check-cast v2, Landroid/view/ViewGroup$MarginLayoutParams;

    iget v3, v2, Landroid/view/ViewGroup$MarginLayoutParams;->bottomMargin:I

    add-int/2addr v3, p0

    iput v3, v2, Landroid/view/ViewGroup$MarginLayoutParams;->bottomMargin:I

    invoke-virtual {v1, v2}, Landroid/view/View;->setLayoutParams(Landroid/view/ViewGroup$LayoutParams;)V

    :tw_em_adj_chat
    sget-object v0, Lcom/twouich/phone/EmotePicker;->activity:Landroid/app/Activity;

    const-string v1, "ChatRecycleView"

    invoke-static {v0, v1}, Lcom/twouich/phone/EmotePicker;->find(Landroid/app/Activity;Ljava/lang/String;)Landroid/view/View;
    move-result-object v1

    if-eqz v1, :tw_em_adj_out

    invoke-virtual {v1}, Landroid/view/View;->getLayoutParams()Landroid/view/ViewGroup$LayoutParams;
    move-result-object v2

    if-eqz v2, :tw_em_adj_out

    instance-of v3, v2, Landroid/view/ViewGroup$MarginLayoutParams;

    if-eqz v3, :tw_em_adj_out

    check-cast v2, Landroid/view/ViewGroup$MarginLayoutParams;

    iget v3, v2, Landroid/view/ViewGroup$MarginLayoutParams;->bottomMargin:I

    add-int/2addr v3, p0

    iput v3, v2, Landroid/view/ViewGroup$MarginLayoutParams;->bottomMargin:I

    iget v3, v2, Landroid/view/ViewGroup$LayoutParams;->height:I

    # Hauteur négative ou nulle (-1 match_parent, -2 wrap_content) : on n'y touche pas.
    if-lez v3, :tw_em_adj_no_height

    sub-int/2addr v3, p0

    # if-ltz saute quand la nouvelle hauteur est négative : plafond à zéro.
    if-ltz v3, :tw_em_adj_neg_height

    :tw_em_adj_store_height
    iput v3, v2, Landroid/view/ViewGroup$LayoutParams;->height:I

    goto :tw_em_adj_no_height

    :tw_em_adj_neg_height
    const/4 v3, 0x0

    goto :tw_em_adj_store_height

    :tw_em_adj_no_height
    invoke-virtual {v1, v2}, Landroid/view/View;->setLayoutParams(Landroid/view/ViewGroup$LayoutParams;)V

    :tw_em_adj_out
    return-void
.end method

.method private static closePanel()V
    .locals 3

    sget-object v0, Lcom/twouich/phone/EmotePicker;->panel:Landroid/view/View;

    if-eqz v0, :tw_em_close_out

    # Le panneau n'était visible que s'il l'est encore : rendre alors la place
    # à la saisie et au chat (delta négatif), puis le masquer.
    invoke-virtual {v0}, Landroid/view/View;->getVisibility()I
    move-result v1

    # Visibility != 0 (déjà masqué) : rien à rendre.
    if-nez v1, :tw_em_close_hide

    invoke-virtual {v0}, Landroid/view/View;->getLayoutParams()Landroid/view/ViewGroup$LayoutParams;
    move-result-object v1

    if-eqz v1, :tw_em_close_hide

    iget v1, v1, Landroid/view/ViewGroup$LayoutParams;->height:I

    if-lez v1, :tw_em_close_hide

    neg-int v1, v1

    invoke-static {v1}, Lcom/twouich/phone/EmotePicker;->adjustLayout(I)V

    :tw_em_close_hide
    sget-object v0, Lcom/twouich/phone/EmotePicker;->panel:Landroid/view/View;

    const/16 v1, 0x8

    invoke-virtual {v0, v1}, Landroid/view/View;->setVisibility(I)V

    :tw_em_close_out
    return-void
.end method

.method private static showKeyboard()V
    .locals 3

    sget-object v0, Lcom/twouich/phone/EmotePicker;->activity:Landroid/app/Activity;

    if-eqz v0, :tw_em_kb_out

    sget-object v1, Lcom/twouich/phone/EmotePicker;->input:Landroid/widget/EditText;

    if-eqz v1, :tw_em_kb_out

    const-string v2, "input_method"

    invoke-virtual {v0, v2}, Landroid/content/Context;->getSystemService(Ljava/lang/String;)Ljava/lang/Object;
    move-result-object v0

    if-eqz v0, :tw_em_kb_out

    check-cast v0, Landroid/view/inputmethod/InputMethodManager;

    invoke-virtual {v1}, Landroid/view/View;->requestFocus()Z

    const/4 v2, 0x1

    invoke-virtual {v0, v1, v2}, Landroid/view/inputmethod/InputMethodManager;->showSoftInput(Landroid/view/View;I)Z

    :tw_em_kb_out
    return-void
.end method

# Peinture des onglets : accent sur l'onglet actif (0xffffbf94ff), gris sur
# l'autre (0xffadadb8), mêmes teintes que PHONE_COLORS.
.method private static paintTabs()V
    .locals 3

    sget-object v0, Lcom/twouich/phone/EmotePicker;->tabRecent:Landroid/widget/TextView;

    if-eqz v0, :tw_em_pt_out

    sget-object v1, Lcom/twouich/phone/EmotePicker;->tabAll:Landroid/widget/TextView;

    if-eqz v1, :tw_em_pt_out

    sget-boolean v2, Lcom/twouich/phone/EmotePicker;->showAll:Z

    if-nez v2, :tw_em_pt_all

    const v2, -4221697

    invoke-virtual {v0, v2}, Landroid/widget/TextView;->setTextColor(I)V

    const v2, -5395016

    invoke-virtual {v1, v2}, Landroid/widget/TextView;->setTextColor(I)V

    return-void

    :tw_em_pt_all
    const v2, -5395016

    invoke-virtual {v0, v2}, Landroid/widget/TextView;->setTextColor(I)V

    const v2, -4221697

    invoke-virtual {v1, v2}, Landroid/widget/TextView;->setTextColor(I)V

    :tw_em_pt_out
    return-void
.end method

# Codes des émoticônes récentes, du plus récent au plus ancien (séparés par \n).
.method private static loadRecent()[Ljava/lang/String;
    .locals 4

    const/4 v0, 0x0

    sget-object v1, Lcom/twouich/phone/EmotePicker;->activity:Landroid/app/Activity;

    if-eqz v1, :tw_em_lr_out

    const-string v2, "twouich_emotes"

    const/4 v3, 0x0

    invoke-virtual {v1, v2, v3}, Landroid/content/Context;->getSharedPreferences(Ljava/lang/String;I)Landroid/content/SharedPreferences;
    move-result-object v1

    const-string v2, "recent"

    const-string v3, ""

    invoke-interface {v1, v2, v3}, Landroid/content/SharedPreferences;->getString(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;
    move-result-object v1

    if-eqz v1, :tw_em_lr_out

    invoke-virtual {v1}, Ljava/lang/String;->isEmpty()Z
    move-result v2

    # isEmpty == false (0) : la chaîne est non vide, on découpe.
    if-eqz v2, :tw_em_lr_split

    return-object v0

    :tw_em_lr_split
    const-string v2, "\n"

    invoke-virtual {v1, v2}, Ljava/lang/String;->split(Ljava/lang/String;)[Ljava/lang/String;
    move-result-object v0

    :tw_em_lr_out
    return-object v0
.end method

# Place le code en tête, sans doublon, plafonné à 32 entrées.
.method private static saveRecent(Ljava/lang/String;)V
    .locals 8

    if-eqz p0, :tw_em_sr_out

    invoke-static {}, Lcom/twouich/phone/EmotePicker;->loadRecent()[Ljava/lang/String;
    move-result-object v0

    new-instance v1, Ljava/lang/StringBuilder;

    invoke-direct {v1}, Ljava/lang/StringBuilder;-><init>()V

    invoke-virtual {v1, p0}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    const/4 v2, 0x1

    if-eqz v0, :tw_em_sr_store

    array-length v3, v0

    const/4 v4, 0x0

    :tw_em_sr_loop
    if-ge v4, v3, :tw_em_sr_store

    const/16 v5, 0x20

    if-ge v2, v5, :tw_em_sr_store

    aget-object v5, v0, v4

    if-eqz v5, :tw_em_sr_next

    invoke-virtual {p0, v5}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v6

    # equals == true (1) : doublon, on saute l'entrée.
    if-nez v6, :tw_em_sr_next

    const-string v6, "\n"

    invoke-virtual {v1, v6}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    invoke-virtual {v1, v5}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    add-int/lit8 v2, v2, 0x1

    :tw_em_sr_next
    add-int/lit8 v4, v4, 0x1
    goto :tw_em_sr_loop

    :tw_em_sr_store
    sget-object v3, Lcom/twouich/phone/EmotePicker;->activity:Landroid/app/Activity;

    if-eqz v3, :tw_em_sr_out

    const-string v4, "twouich_emotes"

    const/4 v5, 0x0

    invoke-virtual {v3, v4, v5}, Landroid/content/Context;->getSharedPreferences(Ljava/lang/String;I)Landroid/content/SharedPreferences;
    move-result-object v3

    invoke-interface {v3}, Landroid/content/SharedPreferences;->edit()Landroid/content/SharedPreferences$Editor;
    move-result-object v3

    const-string v4, "recent"

    invoke-virtual {v1}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;
    move-result-object v1

    invoke-interface {v3, v4, v1}, Landroid/content/SharedPreferences$Editor;->putString(Ljava/lang/String;Ljava/lang/String;)Landroid/content/SharedPreferences$Editor;
    move-result-object v3

    invoke-interface {v3}, Landroid/content/SharedPreferences$Editor;->apply()V

    :tw_em_sr_out
    return-void
.end method

# Insère « code » + espace au curseur du champ, puis mémorise le code.
.method private static insertEmote(Ljava/lang/String;)V
    .locals 5

    if-eqz p0, :tw_em_ins_out

    sget-object v0, Lcom/twouich/phone/EmotePicker;->input:Landroid/widget/EditText;

    if-eqz v0, :tw_em_ins_out

    invoke-virtual {v0}, Landroid/widget/EditText;->getText()Landroid/text/Editable;
    move-result-object v1

    if-eqz v1, :tw_em_ins_out

    invoke-interface {v1}, Ljava/lang/CharSequence;->length()I
    move-result v2

    invoke-virtual {v0}, Landroid/widget/EditText;->getSelectionStart()I
    move-result v3

    # if-ltz saute si le curseur est négatif (champ non focalisé) : on le met à 0.
    if-ltz v3, :tw_em_ins_clamp_zero

    goto :tw_em_ins_pos

    :tw_em_ins_clamp_zero
    const/4 v3, 0x0

    :tw_em_ins_pos
    # Au-delà de la fin du texte, on borne à la longueur (if-le saute si <=).
    if-le v3, v2, :tw_em_ins_at

    move v3, v2

    :tw_em_ins_at
    new-instance v2, Ljava/lang/StringBuilder;

    invoke-direct {v2}, Ljava/lang/StringBuilder;-><init>()V

    invoke-virtual {v2, p0}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    const-string v4, " "

    invoke-virtual {v2, v4}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    invoke-virtual {v2}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;
    move-result-object v2

    invoke-interface {v1, v3, v2}, Landroid/text/Editable;->insert(ILjava/lang/CharSequence;)Landroid/text/Editable;

    invoke-virtual {p0}, Ljava/lang/String;->length()I
    move-result v1

    add-int/2addr v1, v3

    add-int/lit8 v1, v1, 0x1

    invoke-virtual {v0, v1}, Landroid/widget/EditText;->setSelection(I)V

    invoke-static {p0}, Lcom/twouich/phone/EmotePicker;->saveRecent(Ljava/lang/String;)V

    :tw_em_ins_out
    return-void
.end method

# Remplit la grille : onglet « Toutes » (tri alphabétique) ou « Souvent
# utilisées » (historique, filtré sur les émoticônes encore chargées).
.method private static populate()V
    .locals 16

    sget-object v2, Lcom/twouich/phone/EmotePicker;->grid:Landroid/widget/LinearLayout;

    if-eqz v2, :tw_em_pop_out

    invoke-virtual {v2}, Landroid/view/ViewGroup;->removeAllViews()V

    invoke-static {}, Lcom/twouich/phone/EmotePicker;->paintTabs()V

    # v0 = liste de String[2] { code, url } à afficher.
    new-instance v0, Ljava/util/ArrayList;

    invoke-direct {v0}, Ljava/util/ArrayList;-><init>()V

    sget-object v1, Lcom/twouich/phone/EmotePicker;->emotes:Ljava/util/Map;

    sget-boolean v3, Lcom/twouich/phone/EmotePicker;->showAll:Z

    # showAll == false (recent) -> onglet « Souvent utilisées ».
    if-eqz v3, :tw_em_pop_recent_tab

    # --- Toutes les émoticônes chargées ---
    if-eqz v1, :tw_em_pop_build

    invoke-interface {v1}, Ljava/util/Map;->isEmpty()Z
    move-result v3

    if-nez v3, :tw_em_pop_build

    new-instance v3, Ljava/util/ArrayList;

    invoke-direct {v3}, Ljava/util/ArrayList;-><init>()V

    invoke-interface {v1}, Ljava/util/Map;->keySet()Ljava/util/Set;
    move-result-object v4

    invoke-virtual {v3, v4}, Ljava/util/ArrayList;->addAll(Ljava/util/Collection;)Z

    sget-object v4, Ljava/lang/String;->CASE_INSENSITIVE_ORDER:Ljava/util/Comparator;

    invoke-static {v3, v4}, Ljava/util/Collections;->sort(Ljava/util/List;Ljava/util/Comparator;)V

    invoke-virtual {v3}, Ljava/util/ArrayList;->iterator()Ljava/util/Iterator;
    move-result-object v3

    :tw_em_pop_all_loop
    invoke-interface {v3}, Ljava/util/Iterator;->hasNext()Z
    move-result v4

    # hasNext == false -> fin de la liste.
    if-eqz v4, :tw_em_pop_build

    invoke-interface {v3}, Ljava/util/Iterator;->next()Ljava/lang/Object;
    move-result-object v4

    check-cast v4, Ljava/lang/String;

    invoke-interface {v1, v4}, Ljava/util/Map;->get(Ljava/lang/Object;)Ljava/lang/Object;
    move-result-object v5

    invoke-static {v5}, Lcom/twouich/phone/EmotePicker;->emoteUrl(Ljava/lang/Object;)Ljava/lang/String;
    move-result-object v5

    const/4 v6, 0x2

    new-array v6, v6, [Ljava/lang/String;

    const/4 v7, 0x0

    aput-object v4, v6, v7

    const/4 v7, 0x1

    aput-object v5, v6, v7

    invoke-virtual {v0, v6}, Ljava/util/ArrayList;->add(Ljava/lang/Object;)Z

    goto :tw_em_pop_all_loop

    # --- Souvent utilisées (historique local) ---
    :tw_em_pop_recent_tab
    if-eqz v1, :tw_em_pop_build

    invoke-static {}, Lcom/twouich/phone/EmotePicker;->loadRecent()[Ljava/lang/String;
    move-result-object v3

    if-eqz v3, :tw_em_pop_build

    array-length v4, v3

    const/4 v5, 0x0

    :tw_em_pop_rec_loop
    if-ge v5, v4, :tw_em_pop_build

    aget-object v6, v3, v5

    if-eqz v6, :tw_em_pop_rec_next

    invoke-interface {v1, v6}, Ljava/util/Map;->containsKey(Ljava/lang/Object;)Z
    move-result v7

    # containsKey == false -> émoticône plus chargée, on saute.
    if-eqz v7, :tw_em_pop_rec_next

    invoke-interface {v1, v6}, Ljava/util/Map;->get(Ljava/lang/Object;)Ljava/lang/Object;
    move-result-object v7

    invoke-static {v7}, Lcom/twouich/phone/EmotePicker;->emoteUrl(Ljava/lang/Object;)Ljava/lang/String;
    move-result-object v7

    const/4 v8, 0x2

    new-array v8, v8, [Ljava/lang/String;

    const/4 v9, 0x0

    aput-object v6, v8, v9

    const/4 v9, 0x1

    aput-object v7, v8, v9

    invoke-virtual {v0, v8}, Ljava/util/ArrayList;->add(Ljava/lang/Object;)Z

    :tw_em_pop_rec_next
    add-int/lit8 v5, v5, 0x1
    goto :tw_em_pop_rec_loop

    # --- Construction de la grille ---
    :tw_em_pop_build
    invoke-virtual {v0}, Ljava/util/ArrayList;->isEmpty()Z
    move-result v3

    # isEmpty == false -> il y a des entrées, on construit.
    if-eqz v3, :tw_em_pop_has_entries

    new-instance v3, Landroid/widget/TextView;

    sget-object v4, Lcom/twouich/phone/EmotePicker;->activity:Landroid/app/Activity;

    invoke-direct {v3, v4}, Landroid/widget/TextView;-><init>(Landroid/content/Context;)V

    sget-boolean v4, Lcom/twouich/phone/EmotePicker;->showAll:Z

    # showAll == false (onglet Souvent utilisées) -> message de l'historique vide.
    if-eqz v4, :tw_em_pop_empty_recent

    const-string v4, "Aucune émoticône disponible pour l'instant."

    goto :tw_em_pop_empty_set

    :tw_em_pop_empty_recent
    const-string v4, "Aucune émoticône utilisée pour l'instant.\nTouchez Toutes pour en choisir."

    :tw_em_pop_empty_set
    invoke-virtual {v3, v4}, Landroid/widget/TextView;->setText(Ljava/lang/CharSequence;)V

    const/4 v4, 0x2

    const/high16 v5, 0x41600000

    invoke-virtual {v3, v4, v5}, Landroid/widget/TextView;->setTextSize(IF)V

    const v4, -5395016

    invoke-virtual {v3, v4}, Landroid/widget/TextView;->setTextColor(I)V

    const/16 v4, 0x11

    invoke-virtual {v3, v4}, Landroid/widget/TextView;->setGravity(I)V

    invoke-virtual {v2, v3}, Landroid/view/ViewGroup;->addView(Landroid/view/View;)V

    return-void

    :tw_em_pop_has_entries
    sget-object v3, Lcom/twouich/phone/EmotePicker;->activity:Landroid/app/Activity;

    if-eqz v3, :tw_em_pop_out

    invoke-virtual {v3}, Landroid/content/Context;->getResources()Landroid/content/res/Resources;
    move-result-object v3

    invoke-virtual {v3}, Landroid/content/res/Resources;->getDisplayMetrics()Landroid/util/DisplayMetrics;
    move-result-object v3

    iget v4, v3, Landroid/util/DisplayMetrics;->density:F

    const/high16 v3, 0x41000000

    mul-float v3, v4, v3
    float-to-int v3, v3

    # v3 = 8 dp en pixels ; v4 = rangée courante (nulle = à créer) ;
    # v5 = colonne (0..4) ; v6 = nombre d'entrées ; v7 = index.
    const/4 v4, 0x0

    const/4 v5, 0x0

    invoke-virtual {v0}, Ljava/util/ArrayList;->size()I
    move-result v6

    const/4 v7, 0x0

    :tw_em_pop_loop
    if-ge v7, v6, :tw_em_pop_pad_start

    # if-nez saute quand la rangée existe déjà.
    if-nez v4, :tw_em_pop_row_ok

    new-instance v4, Landroid/widget/LinearLayout;

    sget-object v8, Lcom/twouich/phone/EmotePicker;->activity:Landroid/app/Activity;

    invoke-direct {v4, v8}, Landroid/widget/LinearLayout;-><init>(Landroid/content/Context;)V

    const/4 v8, 0x0

    invoke-virtual {v4, v8}, Landroid/widget/LinearLayout;->setOrientation(I)V

    invoke-virtual {v2, v4}, Landroid/view/ViewGroup;->addView(Landroid/view/View;)V

    :tw_em_pop_row_ok
    invoke-virtual {v0, v7}, Ljava/util/ArrayList;->get(I)Ljava/lang/Object;
    move-result-object v8

    check-cast v8, [Ljava/lang/String;

    const/4 v9, 0x0

    aget-object v9, v8, v9

    const/4 v10, 0x1

    aget-object v10, v8, v10

    # Cellule : LinearLayout vertical cliquable, tag = code de l'émoticône.
    new-instance v11, Landroid/widget/LinearLayout;

    sget-object v8, Lcom/twouich/phone/EmotePicker;->activity:Landroid/app/Activity;

    invoke-direct {v11, v8}, Landroid/widget/LinearLayout;-><init>(Landroid/content/Context;)V

    const/4 v8, 0x1

    invoke-virtual {v11, v8}, Landroid/widget/LinearLayout;->setOrientation(I)V

    invoke-virtual {v11, v8}, Landroid/widget/LinearLayout;->setGravity(I)V

    invoke-virtual {v11, v3, v3, v3, v3}, Landroid/view/View;->setPadding(IIII)V

    invoke-virtual {v11, v9}, Landroid/view/View;->setTag(Ljava/lang/Object;)V

    invoke-virtual {v11, v9}, Landroid/view/View;->setContentDescription(Ljava/lang/CharSequence;)V

    sget-object v8, Lcom/twouich/phone/EmotePicker;->listener:Lcom/twouich/phone/EmotePicker;

    invoke-virtual {v11, v8}, Landroid/view/View;->setOnClickListener(Landroid/view/View$OnClickListener;)V

    # Image 40 dp chargée par Glide (URL de l'émoticône).
    new-instance v12, Landroid/widget/ImageView;

    sget-object v8, Lcom/twouich/phone/EmotePicker;->activity:Landroid/app/Activity;

    invoke-direct {v12, v8}, Landroid/widget/ImageView;-><init>(Landroid/content/Context;)V

    sget-object v8, Landroid/widget/ImageView$ScaleType;->FIT_CENTER:Landroid/widget/ImageView$ScaleType;

    invoke-virtual {v12, v8}, Landroid/widget/ImageView;->setScaleType(Landroid/widget/ImageView$ScaleType;)V

    mul-int/lit8 v8, v3, 0x5

    new-instance v13, Landroid/widget/LinearLayout$LayoutParams;

    invoke-direct {v13, v8, v8}, Landroid/widget/LinearLayout$LayoutParams;-><init>(II)V

    const/16 v14, 0x11

    iput v14, v13, Landroid/widget/LinearLayout$LayoutParams;->gravity:I

    invoke-virtual {v12, v13}, Landroid/view/View;->setLayoutParams(Landroid/view/ViewGroup$LayoutParams;)V

    # if-eqz saute si l'URL est nulle ; if-lez saute si elle est vide.
    if-eqz v10, :tw_em_pop_no_img

    invoke-virtual {v10}, Ljava/lang/String;->length()I
    move-result v8

    if-lez v8, :tw_em_pop_no_img

    sget-object v8, Lcom/twouich/phone/EmotePicker;->activity:Landroid/app/Activity;

    invoke-static {v8}, Lcom/bumptech/glide/c;->u(Landroid/content/Context;)Lcom/bumptech/glide/n;
    move-result-object v8

    invoke-virtual {v8, v10}, Lcom/bumptech/glide/n;->u(Ljava/lang/String;)Lcom/bumptech/glide/m;
    move-result-object v8

    invoke-virtual {v8, v12}, Lcom/bumptech/glide/m;->z0(Landroid/widget/ImageView;)LW1/k;

    :tw_em_pop_no_img
    invoke-virtual {v11, v12}, Landroid/view/ViewGroup;->addView(Landroid/view/View;)V

    # Code sous l'image (toujours lisible même si l'image ne charge pas).
    new-instance v12, Landroid/widget/TextView;

    sget-object v8, Lcom/twouich/phone/EmotePicker;->activity:Landroid/app/Activity;

    invoke-direct {v12, v8}, Landroid/widget/TextView;-><init>(Landroid/content/Context;)V

    invoke-virtual {v12, v9}, Landroid/widget/TextView;->setText(Ljava/lang/CharSequence;)V

    const/4 v8, 0x2

    const/high16 v13, 0x41200000

    invoke-virtual {v12, v8, v13}, Landroid/widget/TextView;->setTextSize(IF)V

    const v8, -5395016

    invoke-virtual {v12, v8}, Landroid/widget/TextView;->setTextColor(I)V

    const/16 v8, 0x11

    invoke-virtual {v12, v8}, Landroid/widget/TextView;->setGravity(I)V

    invoke-virtual {v12}, Landroid/widget/TextView;->setSingleLine()V

    invoke-virtual {v11, v12}, Landroid/view/ViewGroup;->addView(Landroid/view/View;)V

    # Cellule ajoutée à la rangée avec un poids égal (5 colonnes).
    new-instance v8, Landroid/widget/LinearLayout$LayoutParams;

    const/4 v13, 0x0

    const/4 v14, -0x2

    const/high16 v15, 0x3f800000

    invoke-direct {v8, v13, v14, v15}, Landroid/widget/LinearLayout$LayoutParams;-><init>(IIF)V

    invoke-virtual {v4, v11, v8}, Landroid/view/ViewGroup;->addView(Landroid/view/View;Landroid/view/ViewGroup$LayoutParams;)V

    add-int/lit8 v5, v5, 0x1

    const/4 v8, 0x5

    # if-ne saute si la rangée n'est pas pleine (colonne != 5).
    if-ne v5, v8, :tw_em_pop_next

    const/4 v4, 0x0

    const/4 v5, 0x0

    :tw_em_pop_next
    add-int/lit8 v7, v7, 0x1
    goto :tw_em_pop_loop

    # Complète la dernière rangée par des poussoirs vides (colonnes égales).
    :tw_em_pop_pad_start
    if-eqz v4, :tw_em_pop_out

    const/4 v8, 0x5

    :tw_em_pop_pad
    if-ge v5, v8, :tw_em_pop_out

    new-instance v9, Landroid/view/View;

    sget-object v10, Lcom/twouich/phone/EmotePicker;->activity:Landroid/app/Activity;

    invoke-direct {v9, v10}, Landroid/view/View;-><init>(Landroid/content/Context;)V

    new-instance v10, Landroid/widget/LinearLayout$LayoutParams;

    const/4 v11, 0x0

    const/4 v12, -0x2

    const/high16 v13, 0x3f800000

    invoke-direct {v10, v11, v12, v13}, Landroid/widget/LinearLayout$LayoutParams;-><init>(IIF)V

    invoke-virtual {v4, v9, v10}, Landroid/view/ViewGroup;->addView(Landroid/view/View;Landroid/view/ViewGroup$LayoutParams;)V

    add-int/lit8 v5, v5, 0x1
    goto :tw_em_pop_pad

    :tw_em_pop_out
    return-void
.end method

# Referme le panneau s'il est ouvert (appelé par ChannelRewards.open).
.method public static closeIfOpen()V
    .locals 2

    sget-object v0, Lcom/twouich/phone/EmotePicker;->panel:Landroid/view/View;

    if-eqz v0, :tw_em_closeif_out

    invoke-virtual {v0}, Landroid/view/View;->getVisibility()I
    move-result v1

    # Visibilité != 0 (déjà masqué) : rien à rendre.
    if-nez v1, :tw_em_closeif_out

    invoke-static {}, Lcom/twouich/phone/EmotePicker;->closePanel()V

    :tw_em_closeif_out
    return-void
.end method

# Contexte applicatif pour le registre natif (posé par le lecteur téléphone
# seulement ; sans contexte, recordNative ne fait rien et la TV reste intacte).
.method public static setContext(Landroid/content/Context;)V
    .locals 1

    if-eqz p0, :tw_em_ctx_out

    invoke-virtual {p0}, Landroid/content/Context;->getApplicationContext()Landroid/content/Context;
    move-result-object v0

    if-eqz v0, :tw_em_ctx_out

    sput-object v0, Lcom/twouich/phone/EmotePicker;->appContext:Landroid/content/Context;

    :tw_em_ctx_out
    return-void
.end method

# Appelé par A6/m.c pour chaque émote rendue : p2 = début, p3 = fin incluse
# (format IRC « debut-fin »). Seules les émotes TWITCH entrent dans la grille.
.method public static recordNative(LA6/n;Ljava/lang/CharSequence;II)V
    .locals 4

    if-eqz p0, :tw_rn_out

    if-eqz p1, :tw_rn_out

    add-int/lit8 v0, p3, 0x1

    # if-ltz saute si début < 0 ; if-gt saute si début > fin exclusive.
    if-ltz p2, :tw_rn_out

    if-gt p2, v0, :tw_rn_out

    invoke-interface {p1}, Ljava/lang/CharSequence;->length()I
    move-result v1

    if-gt v0, v1, :tw_rn_out

    invoke-virtual {p0}, LA6/n;->h()LA6/n$c;
    move-result-object v1

    sget-object v2, LA6/n$c;->p:LA6/n$c;

    # if-ne saute si le type n'est pas TWITCH.
    if-ne v1, v2, :tw_rn_out

    invoke-virtual {p0}, LA6/n;->e()Ljava/lang/String;
    move-result-object v1

    if-eqz v1, :tw_rn_out

    invoke-interface {p1, p2, v0}, Ljava/lang/CharSequence;->subSequence(II)Ljava/lang/CharSequence;
    move-result-object v2

    invoke-interface {v2}, Ljava/lang/CharSequence;->toString()Ljava/lang/String;
    move-result-object v2

    invoke-static {v2, v1}, Lcom/twouich/phone/EmotePicker;->recordNativeCode(Ljava/lang/String;Ljava/lang/String;)V

    :tw_rn_out
    return-void
.end method

.method private static recordNativeCode(Ljava/lang/String;Ljava/lang/String;)V
    .locals 4

    if-eqz p0, :tw_rnc_out

    if-eqz p1, :tw_rnc_out

    invoke-static {}, Lcom/twouich/phone/EmotePicker;->ensureNative()V

    sget-object v0, Lcom/twouich/phone/EmotePicker;->nativeEmotes:Ljava/util/HashMap;

    if-eqz v0, :tw_rnc_out

    invoke-virtual {p0}, Ljava/lang/String;->length()I
    move-result v1

    # Code vide (<= 0) ou démesuré (> 64) : ignoré.
    if-lez v1, :tw_rnc_out

    const/16 v2, 0x40

    if-gt v1, v2, :tw_rnc_out

    invoke-virtual {p1}, Ljava/lang/String;->length()I
    move-result v1

    if-eqz v1, :tw_rnc_out

    invoke-virtual {v0, p0}, Ljava/util/HashMap;->get(Ljava/lang/Object;)Ljava/lang/Object;
    move-result-object v1

    # if-eqz : code absent, on enregistre.
    if-eqz v1, :tw_rnc_store

    invoke-virtual {p1, v1}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v2

    # if-nez saute si l'URL est identique (rien à réécrire).
    if-nez v2, :tw_rnc_out

    :tw_rnc_store
    invoke-virtual {v0, p0, p1}, Ljava/util/HashMap;->put(Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;
    move-result-object v1

    # Trace courte : une ligne par émote native découverte (jamais d'URL).
    new-instance v1, Ljava/lang/StringBuilder;

    invoke-direct {v1}, Ljava/lang/StringBuilder;-><init>()V

    const-string v2, "emote native : "

    invoke-virtual {v1, v2}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    invoke-virtual {v1, p0}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    invoke-virtual {v1}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;
    move-result-object v1

    const-string v2, "Twouich"

    invoke-static {v2, v1}, Landroid/util/Log;->i(Ljava/lang/String;Ljava/lang/String;)I

    move-result v1

    invoke-static {}, Lcom/twouich/phone/EmotePicker;->saveNative()V

    :tw_rnc_out
    return-void
.end method

# Charge le registre natif persisté (format « code<TAB>url » par ligne).
.method private static ensureNative()V
    .locals 8

    sget-boolean v0, Lcom/twouich/phone/EmotePicker;->nativeLoaded:Z

    # if-nez : déjà chargé (v0 != 0), on saute quand la valeur n'est PAS nulle.
    if-nez v0, :tw_en_done

    const/4 v0, 0x1

    sput-boolean v0, Lcom/twouich/phone/EmotePicker;->nativeLoaded:Z

    new-instance v0, Ljava/util/HashMap;

    invoke-direct {v0}, Ljava/util/HashMap;-><init>()V

    sput-object v0, Lcom/twouich/phone/EmotePicker;->nativeEmotes:Ljava/util/HashMap;

    sget-object v1, Lcom/twouich/phone/EmotePicker;->appContext:Landroid/content/Context;

    # Pas encore de contexte (TV ou lecteur pas encore posé) : on réessaiera.
    if-nez v1, :tw_en_ctx_ok

    const/4 v0, 0x0

    sput-boolean v0, Lcom/twouich/phone/EmotePicker;->nativeLoaded:Z

    return-void

    :tw_en_ctx_ok
    const-string v2, "twouich_emotes"

    const/4 v3, 0x0

    invoke-virtual {v1, v2, v3}, Landroid/content/Context;->getSharedPreferences(Ljava/lang/String;I)Landroid/content/SharedPreferences;
    move-result-object v1

    sget-object v2, Lcom/twouich/adblock/AdBlockDataSource;->lastChannel:Ljava/lang/String;

    # if-nez : chaîne courante connue (non nulle), on garde sa valeur.
    if-nez v2, :tw_en_no_cur

    const-string v2, ""

    :tw_en_no_cur
    const-string v3, "native_channel"

    const-string v4, ""

    invoke-interface {v1, v3, v4}, Landroid/content/SharedPreferences;->getString(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;
    move-result-object v3

    invoke-virtual {v2}, Ljava/lang/String;->length()I
    move-result v4

    if-eqz v4, :tw_en_ch_same

    invoke-virtual {v3}, Ljava/lang/String;->length()I
    move-result v5

    if-eqz v5, :tw_en_ch_same

    invoke-virtual {v2, v3}, Ljava/lang/String;->equalsIgnoreCase(Ljava/lang/String;)Z
    move-result v5

    # if-nez : même chaîne, on garde le registre.
    if-nez v5, :tw_en_ch_same

    # Autre chaîne : on repart de zéro (les émotes natives sont propres à une chaîne).
    invoke-interface {v1}, Landroid/content/SharedPreferences;->edit()Landroid/content/SharedPreferences$Editor;
    move-result-object v5

    const-string v6, "native"

    const-string v7, ""

    invoke-interface {v5, v6, v7}, Landroid/content/SharedPreferences$Editor;->putString(Ljava/lang/String;Ljava/lang/String;)Landroid/content/SharedPreferences$Editor;
    move-result-object v5

    const-string v6, "native_channel"

    invoke-interface {v5, v6, v2}, Landroid/content/SharedPreferences$Editor;->putString(Ljava/lang/String;Ljava/lang/String;)Landroid/content/SharedPreferences$Editor;
    move-result-object v5

    invoke-interface {v5}, Landroid/content/SharedPreferences$Editor;->apply()V

    return-void

    :tw_en_ch_same
    invoke-virtual {v3}, Ljava/lang/String;->length()I
    move-result v5

    # Chaîne déjà mémorisée : if-nez saute l'écriture.
    if-nez v5, :tw_en_read

    invoke-interface {v1}, Landroid/content/SharedPreferences;->edit()Landroid/content/SharedPreferences$Editor;
    move-result-object v5

    const-string v6, "native_channel"

    invoke-interface {v5, v6, v2}, Landroid/content/SharedPreferences$Editor;->putString(Ljava/lang/String;Ljava/lang/String;)Landroid/content/SharedPreferences$Editor;
    move-result-object v5

    invoke-interface {v5}, Landroid/content/SharedPreferences$Editor;->apply()V

    :tw_en_read
    const-string v3, "native"

    const-string v4, ""

    invoke-interface {v1, v3, v4}, Landroid/content/SharedPreferences;->getString(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;
    move-result-object v1

    if-eqz v1, :tw_en_done

    invoke-virtual {v1}, Ljava/lang/String;->length()I
    move-result v3

    # if-lez saute si longueur <= 0 (registre vide).
    if-lez v3, :tw_en_done

    const-string v3, "\n"

    invoke-virtual {v1, v3}, Ljava/lang/String;->split(Ljava/lang/String;)[Ljava/lang/String;
    move-result-object v1

    array-length v3, v1

    const/4 v4, 0x0

    :tw_en_loop
    if-ge v4, v3, :tw_en_done

    aget-object v5, v1, v4

    if-eqz v5, :tw_en_next

    const/16 v6, 0x9

    invoke-virtual {v5, v6}, Ljava/lang/String;->indexOf(I)I
    move-result v6

    # if-ltz saute si la tabulation est trouvée (index >= 0).
    if-ltz v6, :tw_en_parse

    goto :tw_en_next

    :tw_en_parse
    const/4 v7, 0x0

    invoke-virtual {v5, v7, v6}, Ljava/lang/String;->substring(II)Ljava/lang/String;
    move-result-object v7

    add-int/lit8 v6, v6, 0x1

    invoke-virtual {v5, v6}, Ljava/lang/String;->substring(I)Ljava/lang/String;
    move-result-object v5

    invoke-virtual {v7}, Ljava/lang/String;->length()I
    move-result v6

    # if-lez saute si le code est vide.
    if-lez v6, :tw_en_next

    invoke-virtual {v5}, Ljava/lang/String;->length()I
    move-result v6

    if-lez v6, :tw_en_next

    invoke-virtual {v0, v7, v5}, Ljava/util/HashMap;->put(Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;
    move-result-object v5

    :tw_en_next
    add-int/lit8 v4, v4, 0x1
    goto :tw_en_loop

    :tw_en_done
    return-void
.end method

# Écrit le registre natif dans twouich_emotes (clés « native » et « native_channel »).
.method private static saveNative()V
    .locals 7

    sget-object v0, Lcom/twouich/phone/EmotePicker;->appContext:Landroid/content/Context;

    if-eqz v0, :tw_sn_out

    sget-object v1, Lcom/twouich/phone/EmotePicker;->nativeEmotes:Ljava/util/HashMap;

    if-eqz v1, :tw_sn_out

    new-instance v2, Ljava/lang/StringBuilder;

    invoke-direct {v2}, Ljava/lang/StringBuilder;-><init>()V

    new-instance v3, Ljava/util/ArrayList;

    invoke-direct {v3}, Ljava/util/ArrayList;-><init>()V

    invoke-virtual {v1}, Ljava/util/HashMap;->keySet()Ljava/util/Set;
    move-result-object v4

    invoke-virtual {v3, v4}, Ljava/util/ArrayList;->addAll(Ljava/util/Collection;)Z
    move-result v4

    sget-object v4, Ljava/lang/String;->CASE_INSENSITIVE_ORDER:Ljava/util/Comparator;

    invoke-static {v3, v4}, Ljava/util/Collections;->sort(Ljava/util/List;Ljava/util/Comparator;)V

    invoke-virtual {v3}, Ljava/util/ArrayList;->iterator()Ljava/util/Iterator;
    move-result-object v3

    :tw_sn_loop
    invoke-interface {v3}, Ljava/util/Iterator;->hasNext()Z
    move-result v4

    # if-eqz : plus d'entrée, on écrit.
    if-eqz v4, :tw_sn_store

    invoke-interface {v3}, Ljava/util/Iterator;->next()Ljava/lang/Object;
    move-result-object v4

    check-cast v4, Ljava/lang/String;

    invoke-virtual {v2}, Ljava/lang/StringBuilder;->length()I
    move-result v5

    if-lez v5, :tw_sn_no_nl

    const/16 v5, 0xa

    invoke-virtual {v2, v5}, Ljava/lang/StringBuilder;->append(C)Ljava/lang/StringBuilder;
    move-result-object v5

    :tw_sn_no_nl
    invoke-virtual {v2, v4}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;
    move-result-object v5

    const/16 v5, 0x9

    invoke-virtual {v2, v5}, Ljava/lang/StringBuilder;->append(C)Ljava/lang/StringBuilder;
    move-result-object v5

    invoke-virtual {v1, v4}, Ljava/util/HashMap;->get(Ljava/lang/Object;)Ljava/lang/Object;
    move-result-object v4

    check-cast v4, Ljava/lang/String;

    invoke-virtual {v2, v4}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;
    move-result-object v4

    goto :tw_sn_loop

    :tw_sn_store
    const-string v3, "twouich_emotes"

    const/4 v4, 0x0

    invoke-virtual {v0, v3, v4}, Landroid/content/Context;->getSharedPreferences(Ljava/lang/String;I)Landroid/content/SharedPreferences;
    move-result-object v0

    invoke-interface {v0}, Landroid/content/SharedPreferences;->edit()Landroid/content/SharedPreferences$Editor;
    move-result-object v0

    const-string v3, "native"

    invoke-virtual {v2}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;
    move-result-object v2

    invoke-interface {v0, v3, v2}, Landroid/content/SharedPreferences$Editor;->putString(Ljava/lang/String;Ljava/lang/String;)Landroid/content/SharedPreferences$Editor;
    move-result-object v0

    sget-object v2, Lcom/twouich/adblock/AdBlockDataSource;->lastChannel:Ljava/lang/String;

    # if-nez : chaîne courante connue (non nulle), on garde sa valeur.
    if-nez v2, :tw_sn_ch_ok

    const-string v2, ""

    :tw_sn_ch_ok
    const-string v3, "native_channel"

    invoke-interface {v0, v3, v2}, Landroid/content/SharedPreferences$Editor;->putString(Ljava/lang/String;Ljava/lang/String;)Landroid/content/SharedPreferences$Editor;
    move-result-object v0

    invoke-interface {v0}, Landroid/content/SharedPreferences$Editor;->apply()V

    :tw_sn_out
    return-void
.end method

# Fusionne le registre natif dans la carte du sélecteur (sans écraser une
# émote tierce portant le même code).
.method private static mergeNative(Ljava/util/Map;)V
    .locals 5

    if-eqz p0, :tw_mn_out

    invoke-static {}, Lcom/twouich/phone/EmotePicker;->ensureNative()V

    sget-object v0, Lcom/twouich/phone/EmotePicker;->nativeEmotes:Ljava/util/HashMap;

    if-eqz v0, :tw_mn_out

    invoke-virtual {v0}, Ljava/util/HashMap;->isEmpty()Z
    move-result v1

    # if-nez : registre vide (isEmpty != 0), rien à fusionner.
    if-nez v1, :tw_mn_out

    # Trace courte : nombre d'émotes natives Twitch fusionnées dans la grille.
    new-instance v1, Ljava/lang/StringBuilder;

    invoke-direct {v1}, Ljava/lang/StringBuilder;-><init>()V

    const-string v2, "emotes natives : "

    invoke-virtual {v1, v2}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    invoke-virtual {v0}, Ljava/util/HashMap;->size()I
    move-result v2

    invoke-virtual {v1, v2}, Ljava/lang/StringBuilder;->append(I)Ljava/lang/StringBuilder;

    invoke-virtual {v1}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;
    move-result-object v1

    const-string v2, "Twouich"

    invoke-static {v2, v1}, Landroid/util/Log;->i(Ljava/lang/String;Ljava/lang/String;)I

    move-result v1

    invoke-virtual {v0}, Ljava/util/HashMap;->entrySet()Ljava/util/Set;
    move-result-object v0

    invoke-interface {v0}, Ljava/util/Set;->iterator()Ljava/util/Iterator;
    move-result-object v0

    :tw_mn_loop
    invoke-interface {v0}, Ljava/util/Iterator;->hasNext()Z
    move-result v1

    if-eqz v1, :tw_mn_out

    invoke-interface {v0}, Ljava/util/Iterator;->next()Ljava/lang/Object;
    move-result-object v1

    check-cast v1, Ljava/util/Map$Entry;

    invoke-interface {v1}, Ljava/util/Map$Entry;->getKey()Ljava/lang/Object;
    move-result-object v2

    invoke-interface {p0, v2}, Ljava/util/Map;->containsKey(Ljava/lang/Object;)Z
    move-result v3

    # if-nez : code déjà fourni par BTTV/FFZ/7TV (containsKey != 0), on ne l'écrase pas.
    if-nez v3, :tw_mn_next

    invoke-interface {v1}, Ljava/util/Map$Entry;->getValue()Ljava/lang/Object;
    move-result-object v3

    invoke-interface {p0, v2, v3}, Ljava/util/Map;->put(Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;
    move-result-object v3

    :tw_mn_next
    goto :tw_mn_loop

    :tw_mn_out
    return-void
.end method
