# ChatOptionClick — écouteur des boutons « Fond du chat » et « Opacité du chat »
# ajoutés à la grille des options du lecteur, TÉLÉPHONE SEULEMENT.
#
# La grille ButtonGrid appartient à l'amont (boutons TV) et n'est pas modifiée
# dans les ressources : les boutons sont ajoutés à l'exécution par
# PlayerActivity.twouichPhoneAttachChatControl, avec cet écouteur qui appelle
# les raccourcis TV d'origine : Q0() (couleur de fond) et R0() (opacité).
# mode 0 = couleur de fond, mode 1 = opacité.
.class public final Lcom/twouich/phone/ChatOptionClick;
.super Ljava/lang/Object;
.implements Landroid/view/View$OnClickListener;

.field private final activity:Lcom/s0und/s0undtv/activities/PlayerActivity;

.field private final mode:I

.method public constructor <init>(Lcom/s0und/s0undtv/activities/PlayerActivity;I)V
    .locals 0

    invoke-direct {p0}, Ljava/lang/Object;-><init>()V

    iput-object p1, p0, Lcom/twouich/phone/ChatOptionClick;->activity:Lcom/s0und/s0undtv/activities/PlayerActivity;

    iput p2, p0, Lcom/twouich/phone/ChatOptionClick;->mode:I

    return-void
.end method

.method public onClick(Landroid/view/View;)V
    .locals 2

    iget-object v0, p0, Lcom/twouich/phone/ChatOptionClick;->activity:Lcom/s0und/s0undtv/activities/PlayerActivity;

    if-eqz v0, :tw_option_click_out

    iget v1, p0, Lcom/twouich/phone/ChatOptionClick;->mode:I

    if-eqz v1, :tw_option_click_bg

    invoke-virtual {v0}, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichPhoneCycleChatOpacity()V

    return-void

    :tw_option_click_bg
    invoke-virtual {v0}, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichPhoneCycleChatBackground()V

    :tw_option_click_out
    return-void
.end method
