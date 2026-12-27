# ChatPauseClick — écouteur du bouton « Pause du chat » ajouté à la grille des
# options du lecteur, TÉLÉPHONE SEULEMENT.
#
# La grille ButtonGrid appartient à l'amont (boutons TV) et n'est pas modifiée
# dans les ressources : le bouton est ajouté à l'exécution par
# PlayerActivity.twouichPhoneAttachChatControl, avec cet écouteur qui appelle la
# bascule de pause du lecteur (x1() d'origine, celle du raccourci TV).
.class public final Lcom/twouich/phone/ChatPauseClick;
.super Ljava/lang/Object;
.implements Landroid/view/View$OnClickListener;

.field private final activity:Lcom/s0und/s0undtv/activities/PlayerActivity;

.method public constructor <init>(Lcom/s0und/s0undtv/activities/PlayerActivity;)V
    .locals 0

    invoke-direct {p0}, Ljava/lang/Object;-><init>()V

    iput-object p1, p0, Lcom/twouich/phone/ChatPauseClick;->activity:Lcom/s0und/s0undtv/activities/PlayerActivity;

    return-void
.end method

.method public onClick(Landroid/view/View;)V
    .locals 1

    iget-object v0, p0, Lcom/twouich/phone/ChatPauseClick;->activity:Lcom/s0und/s0undtv/activities/PlayerActivity;

    if-eqz v0, :tw_pause_click_out

    invoke-virtual {v0}, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichPhoneToggleChatPause()V

    :tw_pause_click_out
    return-void
.end method
