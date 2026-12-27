# ChannelRewards — panneau « Récompenses » du chat téléphone, TÉLÉPHONE SEULEMENT.
#
# Twitch mobile ouvre, depuis le coffre de points placé à gauche du champ de
# saisie, la liste des récompenses de la chaîne, le solde de points et la série
# de visionnage. Twouich téléphone n'avait rien de tel ; ce greffon ajoute le
# bouton (include_send_chat_message_window_phone.xml) et une boîte de dialogue
# sombre construite à l'exécution.
#
# Sources réelles, sans faux solde :
#  - liste des récompenses personnalisées : requête GQL ChannelPointsContext
#    sur https://gql.twitch.tv/gql, Client-ID public du web Twitch. Elle répond
#    aussi sans compte (self.communityPoints vaut alors null) ;
#  - solde, bonus à réclamer et série de visionnage : mêmes requêtes GQL avec
#    le jeton OAuth que l'application détient déjà quand l'utilisateur s'est
#    connecté à Twitch pour le chat (SharedPreferences « User », clé « TOKEN »,
#    relu par P6/c.c(Context) dans P6/c.a). Si aucun jeton n'est présent, ou si
#    Twitch refuse la session, aucun chiffre n'est inventé : seule la mention
#    « Connectez-vous… » est affichée avec les récompenses publiques.
#
# Aucune modification du chat TV : le bouton n'existe que dans le compositeur
# téléphone, et cette classe n'est appelée que par le lecteur téléphone.
#
# Rappel : if-eqz saute si la valeur est nulle (zéro), if-nez si elle ne l'est
# pas. if-ge vA, vB saute si vA >= vB ; if-lez saute si v <= 0.
.class public final Lcom/twouich/phone/ChannelRewards;
.super Ljava/lang/Object;
.implements Landroid/view/View$OnClickListener;
.implements Ljava/lang/Runnable;

.field private static activity:Landroid/app/Activity;
.field private static channel:Ljava/lang/String;
.field private static dialog:Landroid/app/Dialog;
.field private static lastHttp:I
.field private static list:Landroid/widget/LinearLayout;
.field private static scroll:Landroid/widget/ScrollView;
.field private static statusView:Landroid/widget/TextView;
.field private static titleView:Landroid/widget/TextView;

.field private balance:Ljava/lang/String;
.field private channelName:Ljava/lang/String;
.field private error:Ljava/lang/String;
.field private hasClaim:Z
.field private message:Ljava/lang/String;
.field private phase:I
.field private rewards:Ljava/util/ArrayList;
.field private streak:Ljava/lang/String;

.method public constructor <init>()V
    .locals 0

    invoke-direct {p0}, Ljava/lang/Object;-><init>()V

    return-void
.end method

# Appelé par PlayerActivity.twouichPhoneToggleRewards (bouton du compositeur).
.method public static open(Landroid/app/Activity;)V
    .locals 14

    if-eqz p0, :tw_rw_open_out

    sput-object p0, Lcom/twouich/phone/ChannelRewards;->activity:Landroid/app/Activity;

    # Un seul panneau à la fois : le sélecteur d'émoticônes se referme.
    invoke-static {}, Lcom/twouich/phone/EmotePicker;->closeIfOpen()V

    invoke-static {}, Lcom/twouich/phone/ChannelRewards;->closeIfOpen()V

    sget-object v0, Lcom/twouich/adblock/AdBlockDataSource;->lastChannel:Ljava/lang/String;

    # if-nez : chaîne déjà connue (non nulle), on garde sa valeur.
    if-nez v0, :tw_rw_channel_ready

    const-string v0, ""

    :tw_rw_channel_ready
    sput-object v0, Lcom/twouich/phone/ChannelRewards;->channel:Ljava/lang/String;

    # Densité pour convertir les dp en pixels.
    invoke-virtual {p0}, Landroid/content/Context;->getResources()Landroid/content/res/Resources;
    move-result-object v0

    invoke-virtual {v0}, Landroid/content/res/Resources;->getDisplayMetrics()Landroid/util/DisplayMetrics;
    move-result-object v0

    iget v0, v0, Landroid/util/DisplayMetrics;->density:F

    new-instance v1, Landroid/app/Dialog;

    invoke-direct {v1, p0}, Landroid/app/Dialog;-><init>(Landroid/content/Context;)V

    sput-object v1, Lcom/twouich/phone/ChannelRewards;->dialog:Landroid/app/Dialog;

    const/4 v2, 0x1

    invoke-virtual {v1, v2}, Landroid/app/Dialog;->requestWindowFeature(I)Z

    move-result v2

    new-instance v2, Landroid/widget/LinearLayout;

    invoke-direct {v2, p0}, Landroid/widget/LinearLayout;-><init>(Landroid/content/Context;)V

    const/4 v3, 0x1

    invoke-virtual {v2, v3}, Landroid/widget/LinearLayout;->setOrientation(I)V

    const/high16 v3, 0x41800000    # 16.0f

    mul-float/2addr v3, v0

    float-to-int v3, v3

    invoke-virtual {v2, v3, v3, v3, v3}, Landroid/view/View;->setPadding(IIII)V

    const v4, -15198181            # #18181B

    invoke-virtual {v2, v4}, Landroid/view/View;->setBackgroundColor(I)V

    # En-tête : titre + bouton de fermeture.
    new-instance v4, Landroid/widget/LinearLayout;

    invoke-direct {v4, p0}, Landroid/widget/LinearLayout;-><init>(Landroid/content/Context;)V

    const/4 v5, 0x0

    invoke-virtual {v4, v5}, Landroid/widget/LinearLayout;->setOrientation(I)V

    const/16 v5, 0x10

    invoke-virtual {v4, v5}, Landroid/widget/LinearLayout;->setGravity(I)V

    new-instance v5, Landroid/widget/TextView;

    invoke-direct {v5, p0}, Landroid/widget/TextView;-><init>(Landroid/content/Context;)V

    new-instance v6, Ljava/lang/StringBuilder;

    invoke-direct {v6}, Ljava/lang/StringBuilder;-><init>()V

    const-string v7, "Récompenses de "

    invoke-virtual {v6, v7}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    sget-object v7, Lcom/twouich/phone/ChannelRewards;->channel:Ljava/lang/String;

    invoke-virtual {v6, v7}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    invoke-virtual {v6}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;
    move-result-object v6

    invoke-virtual {v5, v6}, Landroid/widget/TextView;->setText(Ljava/lang/CharSequence;)V

    const/high16 v6, 0x41900000    # 18.0f sp

    invoke-virtual {v5, v6}, Landroid/widget/TextView;->setTextSize(F)V

    const/4 v6, -0x1

    invoke-virtual {v5, v6}, Landroid/widget/TextView;->setTextColor(I)V

    const/4 v6, 0x1

    const/4 v7, 0x0

    invoke-virtual {v5, v7, v6}, Landroid/widget/TextView;->setTypeface(Landroid/graphics/Typeface;I)V

    new-instance v6, Landroid/widget/LinearLayout$LayoutParams;

    const/4 v9, -0x2

    const/high16 v8, 0x3f800000

    invoke-direct {v6, v7, v9, v8}, Landroid/widget/LinearLayout$LayoutParams;-><init>(IIF)V

    invoke-virtual {v5, v6}, Landroid/view/View;->setLayoutParams(Landroid/view/ViewGroup$LayoutParams;)V

    invoke-virtual {v4, v5}, Landroid/view/ViewGroup;->addView(Landroid/view/View;)V

    sput-object v5, Lcom/twouich/phone/ChannelRewards;->titleView:Landroid/widget/TextView;

    new-instance v5, Landroid/widget/TextView;

    invoke-direct {v5, p0}, Landroid/widget/TextView;-><init>(Landroid/content/Context;)V

    const-string v6, "✕"

    invoke-virtual {v5, v6}, Landroid/widget/TextView;->setText(Ljava/lang/CharSequence;)V

    const/high16 v6, 0x41a00000    # 20.0f sp

    invoke-virtual {v5, v6}, Landroid/widget/TextView;->setTextSize(F)V

    const/4 v6, -0x1

    invoke-virtual {v5, v6}, Landroid/widget/TextView;->setTextColor(I)V

    const/high16 v6, 0x41000000    # 8.0f

    mul-float/2addr v6, v0

    float-to-int v6, v6

    invoke-virtual {v5, v6, v6, v6, v6}, Landroid/view/View;->setPadding(IIII)V

    new-instance v7, Lcom/twouich/phone/ChannelRewards;

    invoke-direct {v7}, Lcom/twouich/phone/ChannelRewards;-><init>()V

    invoke-virtual {v5, v7}, Landroid/view/View;->setOnClickListener(Landroid/view/View$OnClickListener;)V

    invoke-virtual {v4, v5}, Landroid/view/ViewGroup;->addView(Landroid/view/View;)V

    invoke-virtual {v2, v4}, Landroid/view/ViewGroup;->addView(Landroid/view/View;)V

    # Ligne d'état : solde, série ou explication (jamais de chiffre inventé).
    new-instance v5, Landroid/widget/TextView;

    invoke-direct {v5, p0}, Landroid/widget/TextView;-><init>(Landroid/content/Context;)V

    const-string v6, "Chargement des récompenses…"

    invoke-virtual {v5, v6}, Landroid/widget/TextView;->setText(Ljava/lang/CharSequence;)V

    const/high16 v6, 0x41600000    # 14.0f sp

    invoke-virtual {v5, v6}, Landroid/widget/TextView;->setTextSize(F)V

    const v6, -5395016                # #ADADB8

    invoke-virtual {v5, v6}, Landroid/widget/TextView;->setTextColor(I)V

    const/high16 v6, 0x41000000    # 8.0f

    mul-float/2addr v6, v0

    float-to-int v6, v6

    const/4 v7, 0x0

    invoke-virtual {v5, v7, v6, v7, v6}, Landroid/view/View;->setPadding(IIII)V

    invoke-virtual {v2, v5}, Landroid/view/ViewGroup;->addView(Landroid/view/View;)V

    sput-object v5, Lcom/twouich/phone/ChannelRewards;->statusView:Landroid/widget/TextView;

    # Liste défilante des récompenses.
    new-instance v5, Landroid/widget/ScrollView;

    invoke-direct {v5, p0}, Landroid/widget/ScrollView;-><init>(Landroid/content/Context;)V

    new-instance v6, Landroid/widget/LinearLayout;

    invoke-direct {v6, p0}, Landroid/widget/LinearLayout;-><init>(Landroid/content/Context;)V

    const/4 v7, 0x1

    invoke-virtual {v6, v7}, Landroid/widget/LinearLayout;->setOrientation(I)V

    invoke-virtual {v5, v6}, Landroid/view/ViewGroup;->addView(Landroid/view/View;)V

    new-instance v7, Landroid/widget/LinearLayout$LayoutParams;

    const/4 v8, -0x1

    const/high16 v9, 0x43b40000    # 360.0f dp

    mul-float/2addr v9, v0

    float-to-int v9, v9

    invoke-direct {v7, v8, v9}, Landroid/widget/LinearLayout$LayoutParams;-><init>(II)V

    invoke-virtual {v5, v7}, Landroid/view/View;->setLayoutParams(Landroid/view/ViewGroup$LayoutParams;)V

    invoke-virtual {v2, v5}, Landroid/view/ViewGroup;->addView(Landroid/view/View;)V

    sput-object v5, Lcom/twouich/phone/ChannelRewards;->scroll:Landroid/widget/ScrollView;

    sput-object v6, Lcom/twouich/phone/ChannelRewards;->list:Landroid/widget/LinearLayout;

    invoke-virtual {v1, v2}, Landroid/app/Dialog;->setContentView(Landroid/view/View;)V

    const/4 v3, 0x1

    invoke-virtual {v1, v3}, Landroid/app/Dialog;->setCanceledOnTouchOutside(Z)V

    invoke-virtual {v1}, Landroid/app/Dialog;->show()V

    invoke-virtual {v1}, Landroid/app/Dialog;->getWindow()Landroid/view/Window;
    move-result-object v2

    if-eqz v2, :tw_rw_window_done

    const/4 v3, -0x1

    const/4 v4, -0x2

    invoke-virtual {v2, v3, v4}, Landroid/view/Window;->setLayout(II)V

    new-instance v3, Landroid/graphics/drawable/GradientDrawable;

    invoke-direct {v3}, Landroid/graphics/drawable/GradientDrawable;-><init>()V

    const v4, -15198181

    invoke-virtual {v3, v4}, Landroid/graphics/drawable/GradientDrawable;->setColor(I)V

    const/high16 v4, 0x41800000    # 16.0f

    mul-float/2addr v4, v0

    invoke-virtual {v3, v4}, Landroid/graphics/drawable/GradientDrawable;->setCornerRadius(F)V

    invoke-virtual {v2, v3}, Landroid/view/Window;->setBackgroundDrawable(Landroid/graphics/drawable/Drawable;)V

    :tw_rw_window_done
    # Récupération réseau hors du fil principal.
    new-instance v0, Lcom/twouich/phone/ChannelRewards;

    invoke-direct {v0}, Lcom/twouich/phone/ChannelRewards;-><init>()V

    new-instance v1, Ljava/lang/Thread;

    invoke-direct {v1, v0}, Ljava/lang/Thread;-><init>(Ljava/lang/Runnable;)V

    invoke-virtual {v1}, Ljava/lang/Thread;->start()V

    :tw_rw_open_out
    return-void
.end method

# Fermeture du bouton ✕ ou du voile extérieur.
.method public onClick(Landroid/view/View;)V
    .locals 0

    invoke-static {}, Lcom/twouich/phone/ChannelRewards;->closeIfOpen()V

    return-void
.end method

.method public static closeIfOpen()V
    .locals 2

    sget-object v0, Lcom/twouich/phone/ChannelRewards;->dialog:Landroid/app/Dialog;

    # if-nez : dialogue présent (v0 != null), on continue ; sinon on sort.
    if-nez v0, :tw_rw_close_have

    return-void

    :tw_rw_close_have
    invoke-virtual {v0}, Landroid/app/Dialog;->isShowing()Z
    move-result v1

    # isShowing == false (0) : rien à fermer, on nettoie seulement la référence.
    if-eqz v1, :tw_rw_close_clear

    invoke-virtual {v0}, Landroid/app/Dialog;->dismiss()V

    :tw_rw_close_clear
    const/4 v0, 0x0

    sput-object v0, Lcom/twouich/phone/ChannelRewards;->dialog:Landroid/app/Dialog;

    :tw_rw_close_out
    return-void
.end method

# Un Runnable pour deux temps : phase 0 = réseau (fil de fond), phase 1 =
# peinture (fil principal, posté par Handler).
.method public run()V
    .locals 2

    iget v0, p0, Lcom/twouich/phone/ChannelRewards;->phase:I

    # phase != 0 : on est revenu sur le fil principal, on peint.
    if-nez v0, :tw_rw_run_render

    invoke-direct {p0}, Lcom/twouich/phone/ChannelRewards;->fetchAndParse()V

    const/4 v0, 0x1

    iput v0, p0, Lcom/twouich/phone/ChannelRewards;->phase:I

    new-instance v0, Landroid/os/Handler;

    invoke-static {}, Landroid/os/Looper;->getMainLooper()Landroid/os/Looper;
    move-result-object v1

    invoke-direct {v0, v1}, Landroid/os/Handler;-><init>(Landroid/os/Looper;)V

    invoke-virtual {v0, p0}, Landroid/os/Handler;->post(Ljava/lang/Runnable;)Z

    move-result v0

    return-void

    :tw_rw_run_render
    invoke-direct {p0}, Lcom/twouich/phone/ChannelRewards;->render()V

    return-void
.end method

# Requête GQL (POST JSON) ; renvoie le corps de réponse ou null.
.method private static gql(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;
    .locals 10

    const/4 v0, 0x0

    :try_start_0
    new-instance v1, Ljava/net/URL;

    const-string v2, "https://gql.twitch.tv/gql"

    invoke-direct {v1, v2}, Ljava/net/URL;-><init>(Ljava/lang/String;)V

    invoke-virtual {v1}, Ljava/net/URL;->openConnection()Ljava/net/URLConnection;
    move-result-object v1

    check-cast v1, Ljava/net/HttpURLConnection;

    const/16 v2, 0x1f40        # 8000 ms

    invoke-virtual {v1, v2}, Ljava/net/URLConnection;->setConnectTimeout(I)V

    invoke-virtual {v1, v2}, Ljava/net/URLConnection;->setReadTimeout(I)V

    const-string v2, "POST"

    invoke-virtual {v1, v2}, Ljava/net/HttpURLConnection;->setRequestMethod(Ljava/lang/String;)V

    const/4 v2, 0x1

    invoke-virtual {v1, v2}, Ljava/net/URLConnection;->setDoOutput(Z)V

    const-string v2, "Client-ID"

    const-string v3, "kimne78kx3ncx6brgo4mv6wki5h1ko"

    invoke-virtual {v1, v2, v3}, Ljava/net/URLConnection;->setRequestProperty(Ljava/lang/String;Ljava/lang/String;)V

    const-string v2, "Content-Type"

    const-string v3, "application/json"

    invoke-virtual {v1, v2, v3}, Ljava/net/URLConnection;->setRequestProperty(Ljava/lang/String;Ljava/lang/String;)V

    if-eqz p1, :tw_rw_gql_noauth

    invoke-virtual {p1}, Ljava/lang/String;->length()I
    move-result v2

    if-eqz v2, :tw_rw_gql_noauth

    new-instance v2, Ljava/lang/StringBuilder;

    invoke-direct {v2}, Ljava/lang/StringBuilder;-><init>()V

    const-string v3, "OAuth "

    invoke-virtual {v2, v3}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    invoke-virtual {v2, p1}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    invoke-virtual {v2}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;
    move-result-object v3

    const-string v2, "Authorization"

    invoke-virtual {v1, v2, v3}, Ljava/net/URLConnection;->setRequestProperty(Ljava/lang/String;Ljava/lang/String;)V

    :tw_rw_gql_noauth
    invoke-virtual {v1}, Ljava/net/URLConnection;->getOutputStream()Ljava/io/OutputStream;
    move-result-object v2

    const-string v3, "UTF-8"

    invoke-virtual {p0, v3}, Ljava/lang/String;->getBytes(Ljava/lang/String;)[B
    move-result-object v3

    invoke-virtual {v2, v3}, Ljava/io/OutputStream;->write([B)V

    invoke-virtual {v2}, Ljava/io/OutputStream;->flush()V

    invoke-virtual {v2}, Ljava/io/OutputStream;->close()V

    invoke-virtual {v1}, Ljava/net/HttpURLConnection;->getResponseCode()I
    move-result v2

    sput v2, Lcom/twouich/phone/ChannelRewards;->lastHttp:I

    const/16 v3, 0xc8

    # if-eq : code 200, on lit la réponse ; sinon (401, 5xx...) on abandonne.
    if-eq v2, v3, :tw_rw_gql_http_ok

    invoke-virtual {v1}, Ljava/net/HttpURLConnection;->disconnect()V

    const/4 v0, 0x0

    return-object v0

    :tw_rw_gql_http_ok
    invoke-virtual {v1}, Ljava/net/URLConnection;->getInputStream()Ljava/io/InputStream;
    move-result-object v2

    :tw_rw_gql_stream
    new-instance v3, Ljava/io/ByteArrayOutputStream;

    invoke-direct {v3}, Ljava/io/ByteArrayOutputStream;-><init>()V

    if-eqz v2, :tw_rw_gql_after_read

    const/16 v4, 0x1000

    new-array v4, v4, [B

    :tw_rw_gql_read_loop
    invoke-virtual {v2, v4}, Ljava/io/InputStream;->read([B)I
    move-result v5

    # read <= 0 : fin du flux.
    if-lez v5, :tw_rw_gql_read_end

    const/4 v6, 0x0

    invoke-virtual {v3, v4, v6, v5}, Ljava/io/ByteArrayOutputStream;->write([BII)V

    goto :tw_rw_gql_read_loop

    :tw_rw_gql_read_end
    invoke-virtual {v2}, Ljava/io/InputStream;->close()V

    :tw_rw_gql_after_read
    invoke-virtual {v1}, Ljava/net/HttpURLConnection;->disconnect()V

    invoke-virtual {v3}, Ljava/io/ByteArrayOutputStream;->size()I
    move-result v4

    # Corps vide : rien à analyser.
    if-lez v4, :tw_rw_gql_done

    new-instance v5, Ljava/lang/String;

    invoke-virtual {v3}, Ljava/io/ByteArrayOutputStream;->toByteArray()[B
    move-result-object v6

    const-string v7, "UTF-8"

    invoke-direct {v5, v6, v7}, Ljava/lang/String;-><init>([BLjava/lang/String;)V

    move-object v0, v5
    :try_end_0
    .catch Ljava/lang/Exception; {:try_start_0 .. :try_end_0} :catch_0
    goto :tw_rw_gql_done

    :catch_0
    move-exception v1

    const/4 v0, 0x0

    :tw_rw_gql_done
    return-object v0
.end method

# Réseau + analyse (fil de fond). Remplit les champs de l'instance.
.method private fetchAndParse()V
    .locals 15

    new-instance v0, Ljava/util/ArrayList;

    invoke-direct {v0}, Ljava/util/ArrayList;-><init>()V

    iput-object v0, p0, Lcom/twouich/phone/ChannelRewards;->rewards:Ljava/util/ArrayList;

    const/4 v0, 0x0

    iput-object v0, p0, Lcom/twouich/phone/ChannelRewards;->balance:Ljava/lang/String;
    iput-object v0, p0, Lcom/twouich/phone/ChannelRewards;->streak:Ljava/lang/String;
    iput-object v0, p0, Lcom/twouich/phone/ChannelRewards;->message:Ljava/lang/String;
    iput-object v0, p0, Lcom/twouich/phone/ChannelRewards;->error:Ljava/lang/String;

    const/4 v1, 0x0

    iput-boolean v1, p0, Lcom/twouich/phone/ChannelRewards;->hasClaim:Z

    # Jeton OAuth déjà détenu par l'application (session chat), relu des prefs.
    sget-object v1, Lcom/twouich/phone/ChannelRewards;->activity:Landroid/app/Activity;

    if-eqz v1, :tw_rw_no_token_reload

    invoke-static {v1}, LP6/c;->c(Landroid/content/Context;)V

    :tw_rw_no_token_reload
    sget-object v1, LP6/c;->a:Ljava/lang/String;

    # if-nez : jeton déjà non nul, on saute la valeur par défaut.
    if-nez v1, :tw_rw_token_ready

    const-string v1, ""

    :tw_rw_token_ready
    sget-object v2, Lcom/twouich/phone/ChannelRewards;->channel:Ljava/lang/String;

    invoke-virtual {v2}, Ljava/lang/String;->length()I
    move-result v3

    # if-nez : longueur du login non nulle, on continue ; sinon erreur.
    if-nez v3, :tw_rw_channel_ready

    const-string v0, "Chaîne inconnue : récompenses non chargées."

    iput-object v0, p0, Lcom/twouich/phone/ChannelRewards;->error:Ljava/lang/String;

    return-void

    :tw_rw_channel_ready
    :try_start_0
    # ── 1. Contexte des points : solde, bonus, récompenses ───────────────────
    new-instance v3, Ljava/lang/StringBuilder;

    invoke-direct {v3}, Ljava/lang/StringBuilder;-><init>()V

    const-string v4, "{\"operationName\":\"ChannelPointsContext\",\"variables\":{\"channelLogin\":\""

    invoke-virtual {v3, v4}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    invoke-virtual {v3, v2}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    const-string v4, "\"},\"query\":\"query ChannelPointsContext($channelLogin: String!) { user(login: $channelLogin) { id login displayName channel { id name self { communityPoints { balance availableClaim { id } } } communityPointsSettings { customRewards { id title prompt cost isEnabled isInStock backgroundColor image { url } } } } } }\"}"

    invoke-virtual {v3, v4}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    invoke-virtual {v3}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;
    move-result-object v3

    move-object v14, v3

    invoke-static {v3, v1}, Lcom/twouich/phone/ChannelRewards;->gql(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;
    move-result-object v3

    # Trace de diagnostic (jamais le jeton) : présence, code HTTP, taille.
    new-instance v4, Ljava/lang/StringBuilder;

    invoke-direct {v4}, Ljava/lang/StringBuilder;-><init>()V

    const-string v5, "recompenses : token="

    invoke-virtual {v4, v5}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    const-string v6, "non"

    invoke-virtual {v1}, Ljava/lang/String;->length()I
    move-result v5

    if-lez v5, :tw_rw_log_token_no

    const-string v6, "oui"

    :tw_rw_log_token_no
    invoke-virtual {v4, v6}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    const-string v5, " http="

    invoke-virtual {v4, v5}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    sget v5, Lcom/twouich/phone/ChannelRewards;->lastHttp:I

    invoke-virtual {v4, v5}, Ljava/lang/StringBuilder;->append(I)Ljava/lang/StringBuilder;

    const-string v5, " reponse="

    invoke-virtual {v4, v5}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    if-eqz v3, :tw_rw_log_null

    invoke-virtual {v3}, Ljava/lang/String;->length()I
    move-result v5

    invoke-virtual {v4, v5}, Ljava/lang/StringBuilder;->append(I)Ljava/lang/StringBuilder;

    goto :tw_rw_log_emit

    :tw_rw_log_null
    const-string v5, "null"

    invoke-virtual {v4, v5}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    :tw_rw_log_emit
    const-string v5, "Twouich"

    invoke-virtual {v4}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;
    move-result-object v4

    invoke-static {v5, v4}, Landroid/util/Log;->i(Ljava/lang/String;Ljava/lang/String;)I

    move-result v4

    # if-nez : réponse présente, on analyse.
    if-nez v3, :tw_rw_net_ok

    # Réponse refusée (HTTP 401/403) avec le jeton détenu : on retente sans
    # jeton pour afficher au moins la liste publique des récompenses.
    invoke-virtual {v1}, Ljava/lang/String;->length()I
    move-result v4

    # if-lez : pas de jeton (longueur <= 0), rien à réessayer.
    if-lez v4, :tw_rw_net_fail

    const-string v1, ""

    invoke-static {v14, v1}, Lcom/twouich/phone/ChannelRewards;->gql(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;
    move-result-object v3

    # Trace du repli anonyme (jamais de jeton ni de corps).
    new-instance v4, Ljava/lang/StringBuilder;

    invoke-direct {v4}, Ljava/lang/StringBuilder;-><init>()V

    const-string v5, "recompenses : repli anonyme http="

    invoke-virtual {v4, v5}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    sget v5, Lcom/twouich/phone/ChannelRewards;->lastHttp:I

    invoke-virtual {v4, v5}, Ljava/lang/StringBuilder;->append(I)Ljava/lang/StringBuilder;

    const-string v5, " ok="

    invoke-virtual {v4, v5}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    if-eqz v3, :tw_rw_retry_null

    const-string v6, "oui"

    goto :tw_rw_retry_append

    :tw_rw_retry_null
    const-string v6, "non"

    :tw_rw_retry_append
    invoke-virtual {v4, v6}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    const-string v5, "Twouich"

    invoke-virtual {v4}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;
    move-result-object v4

    invoke-static {v5, v4}, Landroid/util/Log;->i(Ljava/lang/String;Ljava/lang/String;)I

    move-result v4

    # if-nez : repli réussi, on analyse.
    if-nez v3, :tw_rw_net_ok

    :tw_rw_net_fail
    const-string v3, "Réseau indisponible : récompenses non chargées."

    iput-object v3, p0, Lcom/twouich/phone/ChannelRewards;->error:Ljava/lang/String;

    return-void

    :tw_rw_net_ok
    new-instance v4, Lorg/json/JSONObject;

    invoke-direct {v4, v3}, Lorg/json/JSONObject;-><init>(Ljava/lang/String;)V

    const-string v3, "data"

    invoke-virtual {v4, v3}, Lorg/json/JSONObject;->optJSONObject(Ljava/lang/String;)Lorg/json/JSONObject;
    move-result-object v4

    if-eqz v4, :tw_rw_parse_fail

    const-string v3, "user"

    invoke-virtual {v4, v3}, Lorg/json/JSONObject;->optJSONObject(Ljava/lang/String;)Lorg/json/JSONObject;
    move-result-object v4

    if-eqz v4, :tw_rw_parse_fail

    const-string v3, "displayName"

    const-string v5, ""

    invoke-virtual {v4, v3, v5}, Lorg/json/JSONObject;->optString(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;
    move-result-object v3

    iput-object v3, p0, Lcom/twouich/phone/ChannelRewards;->channelName:Ljava/lang/String;

    const-string v3, "channel"

    invoke-virtual {v4, v3}, Lorg/json/JSONObject;->optJSONObject(Ljava/lang/String;)Lorg/json/JSONObject;
    move-result-object v4

    if-eqz v4, :tw_rw_parse_fail

    # self.communityPoints : présent seulement avec une session reconnue.
    const-string v3, "self"

    invoke-virtual {v4, v3}, Lorg/json/JSONObject;->optJSONObject(Ljava/lang/String;)Lorg/json/JSONObject;
    move-result-object v3

    if-eqz v3, :tw_rw_no_self

    const-string v5, "communityPoints"

    invoke-virtual {v3, v5}, Lorg/json/JSONObject;->optJSONObject(Ljava/lang/String;)Lorg/json/JSONObject;
    move-result-object v3

    if-eqz v3, :tw_rw_no_self

    const-string v5, "balance"

    const-wide/16 v6, 0x0

    invoke-virtual {v3, v5, v6, v7}, Lorg/json/JSONObject;->optLong(Ljava/lang/String;J)J
    move-result-wide v6

    invoke-static {v6, v7}, Ljava/lang/String;->valueOf(J)Ljava/lang/String;
    move-result-object v5

    iput-object v5, p0, Lcom/twouich/phone/ChannelRewards;->balance:Ljava/lang/String;

    const-string v5, "availableClaim"

    invoke-virtual {v3, v5}, Lorg/json/JSONObject;->optJSONObject(Ljava/lang/String;)Lorg/json/JSONObject;
    move-result-object v3

    if-eqz v3, :tw_rw_no_self

    const/4 v5, 0x1

    iput-boolean v5, p0, Lcom/twouich/phone/ChannelRewards;->hasClaim:Z

    :tw_rw_no_self
    # Récompenses personnalisées (liste publique).
    const-string v3, "communityPointsSettings"

    invoke-virtual {v4, v3}, Lorg/json/JSONObject;->optJSONObject(Ljava/lang/String;)Lorg/json/JSONObject;
    move-result-object v3

    if-eqz v3, :tw_rw_after_rewards

    const-string v5, "customRewards"

    invoke-virtual {v3, v5}, Lorg/json/JSONObject;->optJSONArray(Ljava/lang/String;)Lorg/json/JSONArray;
    move-result-object v3

    if-eqz v3, :tw_rw_after_rewards

    invoke-virtual {v3}, Lorg/json/JSONArray;->length()I
    move-result v4

    const/4 v5, 0x0

    :tw_rw_reward_loop
    if-ge v5, v4, :tw_rw_after_rewards

    invoke-virtual {v3, v5}, Lorg/json/JSONArray;->optJSONObject(I)Lorg/json/JSONObject;
    move-result-object v6

    if-eqz v6, :tw_rw_reward_next

    const-string v7, "title"

    const-string v8, ""

    invoke-virtual {v6, v7, v8}, Lorg/json/JSONObject;->optString(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;
    move-result-object v7

    const-string v8, "cost"

    const-wide/16 v9, 0x0

    invoke-virtual {v6, v8, v9, v10}, Lorg/json/JSONObject;->optLong(Ljava/lang/String;J)J
    move-result-wide v9

    invoke-static {v9, v10}, Ljava/lang/String;->valueOf(J)Ljava/lang/String;
    move-result-object v8

    const-string v9, "backgroundColor"

    const-string v10, ""

    invoke-virtual {v6, v9, v10}, Lorg/json/JSONObject;->optString(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;
    move-result-object v9

    # Android renvoie la chaîne « null » pour un JSON null explicite.
    const-string v10, "null"

    invoke-virtual {v9, v10}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v10

    if-eqz v10, :tw_rw_bg_ok

    const-string v9, ""

    :tw_rw_bg_ok
    const-string v10, "prompt"

    const-string v11, ""

    invoke-virtual {v6, v10, v11}, Lorg/json/JSONObject;->optString(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;
    move-result-object v10

    const-string v11, "null"

    invoke-virtual {v10, v11}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v11

    if-eqz v11, :tw_rw_prompt_ok

    const-string v10, ""

    :tw_rw_prompt_ok
    const-string v11, "isEnabled"

    const/4 v12, 0x1

    invoke-virtual {v6, v11, v12}, Lorg/json/JSONObject;->optBoolean(Ljava/lang/String;Z)Z
    move-result v11

    const-string v12, ""

    # isEnabled == 0 : récompense désactivée (on l'affiche quand même).
    if-nez v11, :tw_rw_reward_enabled

    const-string v12, "Désactivée"

    goto :tw_rw_reward_state

    :tw_rw_reward_enabled
    const-string v11, "isInStock"

    const/4 v13, 0x1

    invoke-virtual {v6, v11, v13}, Lorg/json/JSONObject;->optBoolean(Ljava/lang/String;Z)Z
    move-result v11

    # isInStock != 0 : rien à signaler ; == 0 : épuisée.
    if-nez v11, :tw_rw_reward_state

    const-string v12, "Épuisée"

    :tw_rw_reward_state
    const/4 v11, 0x5

    new-array v11, v11, [Ljava/lang/String;

    const/4 v13, 0x0

    aput-object v7, v11, v13

    const/4 v13, 0x1

    aput-object v8, v11, v13

    const/4 v13, 0x2

    aput-object v9, v11, v13

    const/4 v13, 0x3

    aput-object v10, v11, v13

    const/4 v13, 0x4

    aput-object v12, v11, v13

    iget-object v13, p0, Lcom/twouich/phone/ChannelRewards;->rewards:Ljava/util/ArrayList;

    invoke-virtual {v13, v11}, Ljava/util/ArrayList;->add(Ljava/lang/Object;)Z

    move-result v13

    :tw_rw_reward_next
    add-int/lit8 v5, v5, 0x1

    goto :tw_rw_reward_loop

    :tw_rw_after_rewards
    # ── 2. Série de visionnage : réservée à une session connectée ────────────
    invoke-virtual {v1}, Ljava/lang/String;->length()I
    move-result v3

    # Longueur != 0 : jeton présent, on interroge la série.
    if-nez v3, :tw_rw_do_streak

    const-string v3, "Connectez-vous à Twitch (Réglages) pour voir votre solde et votre série de visionnage."

    iput-object v3, p0, Lcom/twouich/phone/ChannelRewards;->message:Ljava/lang/String;

    goto :tw_rw_parse_end

    :tw_rw_do_streak
    const-string v3, "{\"operationName\":\"BatchGetWatchStreaks\",\"variables\":{\"filter\":\"ALL\"},\"query\":\"query BatchGetWatchStreaks($filter: WatchStreakFilter) { currentUser { id } batchGetWatchStreaks(filter: $filter) { channel { id displayName owner { id login } } value achievedAt } }\"}"

    invoke-static {v3, v1}, Lcom/twouich/phone/ChannelRewards;->gql(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;
    move-result-object v3

    if-eqz v3, :tw_rw_no_streak

    new-instance v4, Lorg/json/JSONObject;

    invoke-direct {v4, v3}, Lorg/json/JSONObject;-><init>(Ljava/lang/String;)V

    const-string v3, "data"

    invoke-virtual {v4, v3}, Lorg/json/JSONObject;->optJSONObject(Ljava/lang/String;)Lorg/json/JSONObject;
    move-result-object v4

    if-eqz v4, :tw_rw_no_streak

    const-string v3, "batchGetWatchStreaks"

    invoke-virtual {v4, v3}, Lorg/json/JSONObject;->optJSONArray(Ljava/lang/String;)Lorg/json/JSONArray;
    move-result-object v4

    if-eqz v4, :tw_rw_no_streak

    invoke-virtual {v4}, Lorg/json/JSONArray;->length()I
    move-result v3

    const/4 v5, 0x0

    :tw_rw_streak_loop
    if-ge v5, v3, :tw_rw_no_streak

    invoke-virtual {v4, v5}, Lorg/json/JSONArray;->optJSONObject(I)Lorg/json/JSONObject;
    move-result-object v6

    if-eqz v6, :tw_rw_streak_next

    const-string v7, "channel"

    invoke-virtual {v6, v7}, Lorg/json/JSONObject;->optJSONObject(Ljava/lang/String;)Lorg/json/JSONObject;
    move-result-object v7

    if-eqz v7, :tw_rw_streak_next

    const-string v8, "owner"

    invoke-virtual {v7, v8}, Lorg/json/JSONObject;->optJSONObject(Ljava/lang/String;)Lorg/json/JSONObject;
    move-result-object v7

    if-eqz v7, :tw_rw_streak_next

    const-string v8, "login"

    const-string v9, ""

    invoke-virtual {v7, v8, v9}, Lorg/json/JSONObject;->optString(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;
    move-result-object v8

    invoke-virtual {v2, v8}, Ljava/lang/String;->equalsIgnoreCase(Ljava/lang/String;)Z
    move-result v8

    # equalsIgnoreCase == false : autre chaîne, on continue.
    if-eqz v8, :tw_rw_streak_next

    const-string v8, "value"

    const/4 v9, 0x0

    invoke-virtual {v6, v8, v9}, Lorg/json/JSONObject;->optInt(Ljava/lang/String;I)I
    move-result v8

    # value <= 0 : pas de série en cours.
    if-lez v8, :tw_rw_no_streak

    invoke-static {v8}, Ljava/lang/String;->valueOf(I)Ljava/lang/String;
    move-result-object v8

    iput-object v8, p0, Lcom/twouich/phone/ChannelRewards;->streak:Ljava/lang/String;

    goto :tw_rw_no_streak

    :tw_rw_streak_next
    add-int/lit8 v5, v5, 0x1

    goto :tw_rw_streak_loop

    :tw_rw_no_streak
    # Jeton présent mais aucun solde renvoyé : le dire, sans inventer de chiffre.
    iget-object v3, p0, Lcom/twouich/phone/ChannelRewards;->balance:Ljava/lang/String;

    if-nez v3, :tw_rw_parse_end

    const-string v3, "Solde de points indisponible avec la session Twitch actuelle."

    iput-object v3, p0, Lcom/twouich/phone/ChannelRewards;->message:Ljava/lang/String;

    :tw_rw_parse_end
    :try_end_0
    .catch Ljava/lang/Exception; {:try_start_0 .. :try_end_0} :catch_0
    goto :tw_rw_fetch_done

    :catch_0
    move-exception v0

    const-string v0, "Réponse Twitch illisible."

    iput-object v0, p0, Lcom/twouich/phone/ChannelRewards;->error:Ljava/lang/String;

    goto :tw_rw_fetch_done

    :tw_rw_parse_fail
    const-string v0, "Réponse Twitch invalide."

    iput-object v0, p0, Lcom/twouich/phone/ChannelRewards;->error:Ljava/lang/String;

    :tw_rw_fetch_done
    return-void
.end method

# Peinture sur le fil principal (phase 1).
.method private render()V
    .locals 9

    sget-object v0, Lcom/twouich/phone/ChannelRewards;->dialog:Landroid/app/Dialog;

    if-eqz v0, :tw_rw_render_out

    invoke-virtual {v0}, Landroid/app/Dialog;->isShowing()Z
    move-result v1

    # Dialogue déjà fermé (isShowing == 0) : ne rien peindre.
    if-eqz v1, :tw_rw_render_out

    sget-object v1, Lcom/twouich/phone/ChannelRewards;->titleView:Landroid/widget/TextView;

    if-eqz v1, :tw_rw_render_status

    iget-object v2, p0, Lcom/twouich/phone/ChannelRewards;->channelName:Ljava/lang/String;

    if-nez v2, :tw_rw_title_name_ready

    sget-object v2, Lcom/twouich/phone/ChannelRewards;->channel:Ljava/lang/String;

    :tw_rw_title_name_ready
    new-instance v3, Ljava/lang/StringBuilder;

    invoke-direct {v3}, Ljava/lang/StringBuilder;-><init>()V

    const-string v4, "Récompenses de "

    invoke-virtual {v3, v4}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    invoke-virtual {v3, v2}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    invoke-virtual {v3}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;
    move-result-object v3

    invoke-virtual {v1, v3}, Landroid/widget/TextView;->setText(Ljava/lang/CharSequence;)V

    :tw_rw_render_status
    sget-object v1, Lcom/twouich/phone/ChannelRewards;->statusView:Landroid/widget/TextView;

    if-eqz v1, :tw_rw_render_list

    new-instance v2, Ljava/lang/StringBuilder;

    invoke-direct {v2}, Ljava/lang/StringBuilder;-><init>()V

    iget-object v3, p0, Lcom/twouich/phone/ChannelRewards;->error:Ljava/lang/String;

    if-eqz v3, :tw_rw_status_no_error

    invoke-virtual {v2, v3}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    :tw_rw_status_no_error
    iget-object v3, p0, Lcom/twouich/phone/ChannelRewards;->balance:Ljava/lang/String;

    if-eqz v3, :tw_rw_status_no_balance

    const-string v4, "Votre solde : "

    invoke-virtual {v2, v4}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    invoke-static {v3}, Lcom/twouich/phone/ChannelRewards;->formatNumber(Ljava/lang/String;)Ljava/lang/String;
    move-result-object v3

    invoke-virtual {v2, v3}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    const-string v4, " points"

    invoke-virtual {v2, v4}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    iget-boolean v5, p0, Lcom/twouich/phone/ChannelRewards;->hasClaim:Z

    # hasClaim == 0 : pas de bonus à signaler.
    if-eqz v5, :tw_rw_status_no_claim

    const-string v4, "\nBonus de points disponible à réclamer sur Twitch"

    invoke-virtual {v2, v4}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    :tw_rw_status_no_claim
    :tw_rw_status_no_balance
    iget-object v3, p0, Lcom/twouich/phone/ChannelRewards;->streak:Ljava/lang/String;

    if-eqz v3, :tw_rw_status_no_streak

    invoke-virtual {v2}, Ljava/lang/StringBuilder;->length()I
    move-result v4

    # Longueur <= 0 : pas de séparateur en tête.
    if-lez v4, :tw_rw_status_streak_nl

    const-string v4, "\n"

    invoke-virtual {v2, v4}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    :tw_rw_status_streak_nl
    const-string v4, "Votre série de visionnage : "

    invoke-virtual {v2, v4}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    invoke-virtual {v2, v3}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    :tw_rw_status_no_streak
    iget-object v3, p0, Lcom/twouich/phone/ChannelRewards;->message:Ljava/lang/String;

    if-eqz v3, :tw_rw_status_no_message

    invoke-virtual {v2}, Ljava/lang/StringBuilder;->length()I
    move-result v4

    # Longueur <= 0 : pas de séparateur en tête.
    if-lez v4, :tw_rw_status_msg_nl

    const-string v4, "\n"

    invoke-virtual {v2, v4}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    :tw_rw_status_msg_nl
    invoke-virtual {v2, v3}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    :tw_rw_status_no_message
    invoke-virtual {v2}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;
    move-result-object v2

    invoke-virtual {v1, v2}, Landroid/widget/TextView;->setText(Ljava/lang/CharSequence;)V

    iget-object v2, p0, Lcom/twouich/phone/ChannelRewards;->balance:Ljava/lang/String;

    # Solde absent : texte gris (explication), sinon blanc.
    if-eqz v2, :tw_rw_status_gray

    const/4 v2, -0x1

    goto :tw_rw_status_color

    :tw_rw_status_gray
    const v2, -5395016

    :tw_rw_status_color
    invoke-virtual {v1, v2}, Landroid/widget/TextView;->setTextColor(I)V

    :tw_rw_render_list
    invoke-direct {p0}, Lcom/twouich/phone/ChannelRewards;->renderRewards()V

    :tw_rw_render_out
    return-void
.end method

# Construit les tuiles colorées des récompenses.
.method private renderRewards()V
    .locals 15

    sget-object v0, Lcom/twouich/phone/ChannelRewards;->list:Landroid/widget/LinearLayout;

    if-eqz v0, :tw_rw_rr_out

    invoke-virtual {v0}, Landroid/view/ViewGroup;->removeAllViews()V

    sget-object v1, Lcom/twouich/phone/ChannelRewards;->activity:Landroid/app/Activity;

    if-eqz v1, :tw_rw_rr_out

    invoke-virtual {v1}, Landroid/content/Context;->getResources()Landroid/content/res/Resources;
    move-result-object v2

    invoke-virtual {v2}, Landroid/content/res/Resources;->getDisplayMetrics()Landroid/util/DisplayMetrics;
    move-result-object v2

    iget v2, v2, Landroid/util/DisplayMetrics;->density:F

    const/4 v4, 0x0

    iget-object v3, p0, Lcom/twouich/phone/ChannelRewards;->rewards:Ljava/util/ArrayList;

    if-eqz v3, :tw_rw_rr_empty

    invoke-virtual {v3}, Ljava/util/ArrayList;->size()I
    move-result v4

    # size <= 0 : message vide ; sinon on passe à la construction.
    if-lez v4, :tw_rw_rr_empty

    goto :tw_rw_rr_build

    :tw_rw_rr_empty
    new-instance v5, Landroid/widget/TextView;

    invoke-direct {v5, v1}, Landroid/widget/TextView;-><init>(Landroid/content/Context;)V

    const-string v6, "Aucune récompense personnalisée active sur cette chaîne."

    invoke-virtual {v5, v6}, Landroid/widget/TextView;->setText(Ljava/lang/CharSequence;)V

    const/high16 v6, 0x41600000    # 14.0f sp

    invoke-virtual {v5, v6}, Landroid/widget/TextView;->setTextSize(F)V

    const v6, -5395016

    invoke-virtual {v5, v6}, Landroid/widget/TextView;->setTextColor(I)V

    const/high16 v6, 0x41200000    # 10.0f

    mul-float/2addr v6, v2

    float-to-int v6, v6

    invoke-virtual {v5, v6, v6, v6, v6}, Landroid/view/View;->setPadding(IIII)V

    invoke-virtual {v0, v5}, Landroid/view/ViewGroup;->addView(Landroid/view/View;)V

    return-void

    :tw_rw_rr_build
    const/4 v5, 0x0

    :tw_rw_rr_loop
    if-ge v5, v4, :tw_rw_rr_out

    invoke-virtual {v3, v5}, Ljava/util/ArrayList;->get(I)Ljava/lang/Object;
    move-result-object v6

    check-cast v6, [Ljava/lang/String;

    new-instance v7, Landroid/widget/LinearLayout;

    invoke-direct {v7, v1}, Landroid/widget/LinearLayout;-><init>(Landroid/content/Context;)V

    const/4 v8, 0x1

    invoke-virtual {v7, v8}, Landroid/widget/LinearLayout;->setOrientation(I)V

    const/high16 v8, 0x41400000    # 12.0f

    mul-float/2addr v8, v2

    float-to-int v8, v8

    const/high16 v9, 0x41200000    # 10.0f

    mul-float/2addr v9, v2

    float-to-int v9, v9

    invoke-virtual {v7, v8, v9, v8, v9}, Landroid/view/View;->setPadding(IIII)V

    # Couleur de fond de la tuile (#RRGGBB) ou gris neutre si illisible.
    const/4 v8, 0x2

    aget-object v8, v6, v8

    const v9, -13684939            # #2F2F35

    if-eqz v8, :tw_rw_rr_bg_ready

    :try_start_0
    invoke-static {v8}, Landroid/graphics/Color;->parseColor(Ljava/lang/String;)I
    move-result v9
    :try_end_0
    .catch Ljava/lang/IllegalArgumentException; {:try_start_0 .. :try_end_0} :catch_0
    goto :tw_rw_rr_bg_ready

    :catch_0
    move-exception v8

    :tw_rw_rr_bg_ready
    invoke-virtual {v7, v9}, Landroid/view/View;->setBackgroundColor(I)V

    # Titre de la récompense.
    new-instance v8, Landroid/widget/TextView;

    invoke-direct {v8, v1}, Landroid/widget/TextView;-><init>(Landroid/content/Context;)V

    const/4 v9, 0x0

    aget-object v9, v6, v9

    invoke-virtual {v8, v9}, Landroid/widget/TextView;->setText(Ljava/lang/CharSequence;)V

    const/high16 v9, 0x41700000    # 15.0f sp

    invoke-virtual {v8, v9}, Landroid/widget/TextView;->setTextSize(F)V

    const/4 v9, -0x1

    invoke-virtual {v8, v9}, Landroid/widget/TextView;->setTextColor(I)V

    const/4 v9, 0x1

    const/4 v10, 0x0

    invoke-virtual {v8, v10, v9}, Landroid/widget/TextView;->setTypeface(Landroid/graphics/Typeface;I)V

    invoke-virtual {v7, v8}, Landroid/view/ViewGroup;->addView(Landroid/view/View;)V

    # Coût + état (Épuisée / Désactivée).
    new-instance v8, Landroid/widget/TextView;

    invoke-direct {v8, v1}, Landroid/widget/TextView;-><init>(Landroid/content/Context;)V

    new-instance v9, Ljava/lang/StringBuilder;

    invoke-direct {v9}, Ljava/lang/StringBuilder;-><init>()V

    const/4 v10, 0x1

    aget-object v10, v6, v10

    invoke-static {v10}, Lcom/twouich/phone/ChannelRewards;->formatNumber(Ljava/lang/String;)Ljava/lang/String;
    move-result-object v10

    invoke-virtual {v9, v10}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    const-string v10, " points"

    invoke-virtual {v9, v10}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    const/4 v10, 0x4

    aget-object v10, v6, v10

    if-eqz v10, :tw_rw_rr_no_state

    invoke-virtual {v10}, Ljava/lang/String;->length()I
    move-result v11

    # État vide : rien à ajouter.
    if-lez v11, :tw_rw_rr_no_state

    const-string v11, " · "

    invoke-virtual {v9, v11}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    invoke-virtual {v9, v10}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    :tw_rw_rr_no_state
    invoke-virtual {v9}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;
    move-result-object v9

    invoke-virtual {v8, v9}, Landroid/widget/TextView;->setText(Ljava/lang/CharSequence;)V

    const/high16 v9, 0x41600000    # 14.0f sp

    invoke-virtual {v8, v9}, Landroid/widget/TextView;->setTextSize(F)V

    const/4 v9, -0x1

    invoke-virtual {v8, v9}, Landroid/widget/TextView;->setTextColor(I)V

    invoke-virtual {v7, v8}, Landroid/view/ViewGroup;->addView(Landroid/view/View;)V

    # Description (prompt) si présente.
    const/4 v10, 0x3

    aget-object v10, v6, v10

    if-eqz v10, :tw_rw_rr_no_prompt

    invoke-virtual {v10}, Ljava/lang/String;->length()I
    move-result v11

    # Prompt vide : rien à ajouter.
    if-lez v11, :tw_rw_rr_no_prompt

    new-instance v8, Landroid/widget/TextView;

    invoke-direct {v8, v1}, Landroid/widget/TextView;-><init>(Landroid/content/Context;)V

    invoke-virtual {v8, v10}, Landroid/widget/TextView;->setText(Ljava/lang/CharSequence;)V

    const/high16 v9, 0x41400000    # 12.0f sp

    invoke-virtual {v8, v9}, Landroid/widget/TextView;->setTextSize(F)V

    const/4 v9, -0x1

    invoke-virtual {v8, v9}, Landroid/widget/TextView;->setTextColor(I)V

    invoke-virtual {v7, v8}, Landroid/view/ViewGroup;->addView(Landroid/view/View;)V

    :tw_rw_rr_no_prompt
    new-instance v8, Landroid/widget/LinearLayout$LayoutParams;

    const/4 v9, -0x1

    const/4 v10, -0x2

    invoke-direct {v8, v9, v10}, Landroid/widget/LinearLayout$LayoutParams;-><init>(II)V

    const/high16 v9, 0x41000000    # 8.0f

    mul-float/2addr v9, v2

    float-to-int v9, v9

    iput v9, v8, Landroid/view/ViewGroup$MarginLayoutParams;->bottomMargin:I

    invoke-virtual {v0, v7, v8}, Landroid/view/ViewGroup;->addView(Landroid/view/View;Landroid/view/ViewGroup$LayoutParams;)V

    add-int/lit8 v5, v5, 0x1

    goto :tw_rw_rr_loop

    :tw_rw_rr_out
    return-void
.end method

# « 10000 » -> « 10 000 » (séparateur de milliers par espace, comme Twitch).
.method private static formatNumber(Ljava/lang/String;)Ljava/lang/String;
    .locals 6

    if-eqz p0, :tw_rw_fmt_null

    invoke-virtual {p0}, Ljava/lang/String;->length()I
    move-result v0

    new-instance v1, Ljava/lang/StringBuilder;

    invoke-direct {v1}, Ljava/lang/StringBuilder;-><init>()V

    const/4 v2, 0x0

    :tw_rw_fmt_loop
    if-ge v2, v0, :tw_rw_fmt_done

    # i <= 0 : pas de séparateur avant le premier chiffre.
    if-lez v2, :tw_rw_fmt_digit

    sub-int v3, v0, v2

    const/4 v4, 0x3

    rem-int v3, v3, v4

    # Reste != 0 : pas de frontière de milliers ici.
    if-nez v3, :tw_rw_fmt_digit

    const/16 v3, 0x20

    invoke-virtual {v1, v3}, Ljava/lang/StringBuilder;->append(C)Ljava/lang/StringBuilder;
    move-result-object v3

    :tw_rw_fmt_digit
    invoke-virtual {p0, v2}, Ljava/lang/String;->charAt(I)C
    move-result v3

    invoke-virtual {v1, v3}, Ljava/lang/StringBuilder;->append(C)Ljava/lang/StringBuilder;
    move-result-object v3

    add-int/lit8 v2, v2, 0x1

    goto :tw_rw_fmt_loop

    :tw_rw_fmt_done
    invoke-virtual {v1}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;
    move-result-object v0

    return-object v0

    :tw_rw_fmt_null
    const-string v0, ""

    return-object v0
.end method
