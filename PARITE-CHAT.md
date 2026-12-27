# Parité chat TV → téléphone

Inventaire fait source en main le 27/12/2026 sur l'amont S0undTV décompilé
(`patch/upstream/beta_144.apk`, arbre décodé `work/decoded/`) et comparé à
l'implémentation téléphone de Twouich (`patch/` + APK `v1.0.33`). Chaque ligne
cite la source amont (TV) et la source téléphone (Twouich) ; les numéros de
ligne bougent au décodage, les méthodes et les clés de préférence sont les
références stables.

Légende : **Porté** = ajouté au téléphone dans cette passe ; **Partagé** =
même code amont exécuté sur les deux appareils ; **Non applicable** = option
propre à la surimpression TV, sans objet dans la disposition empilée du
téléphone (elle reste visible dans les Réglages, qui sont ceux de l'amont) ;
**Bloqué** = raison externe documentée dans `EVOLUTIONS.md`.

## 1. Réglages de chat (`res/xml/settings.xml`, écran « Chat settings »)

Tous ces réglages sont lus par `PlayerActivity.e3()` et stockés dans les
`SharedPreferences` par défaut. Sur téléphone, `SettingsActivity` (fragment
Leanback `SettingsFragment`, `settings_fragment.xml`) ouvre le même écran
depuis l'onglet « Réglages » (coquille téléphone : `patch/patchlib/mobile_ui.py`,
`patch/patchlib/telephone.py`), donc les clés et les listes de valeurs sont
identiques à la TV.

| Option TV | Source amont (TV) | État téléphone | Source / preuve téléphone | Notes |
|---|---|---|---|---|
| Join chat (`pref_join_chat`) | `settings.xml` ; `PlayerActivity.e3()` → `h2` ; connexion `A6/g` | Partagé | Même `SettingsActivity` + `e3()` + moteur `A6/g` exécutés sur téléphone | L'écran « Chat settings » téléphone affiche « Join chat » (v1.0.33, uiautomator). |
| Show chat on startup (`pref_show_chat`) | `settings.xml` ; `e3()` → `e2` ; `PlayerActivity$H.v()` masque le chat si `e2` est faux | **Porté** | `patch/patchlib/constants.py` : `CHAT_METHODS.twouichChatRestore()` lit `e2` avant la préférence mémorisée ; `twouichPhoneStackedLayout()` / `PHONE_CHAT_GATE` ; `PHONE_CHAT_GATE` attache la grille puis replie | Désactivé → le chat démarre masqué comme sur TV ; le bouton « Show/hide chat » le rouvre. Le choix `twouich/chat_hidden` reste respecté quand `pref_show_chat` est vrai. |
| Font size (`prefs_chat_font_size`) | `settings.xml` ; `e3()` → taille de police du chat ; `A6/b` / `A6/m` | Partagé | Même écran Réglages, même `e3()`, même adaptateur `A6/b` dans `ChatRecyclerView` (layout téléphone `res/layout/activity_player.xml` posé par `telephone.py`) | Le contrôle de build vérifie `prefs_chat_font_size` dans le lecteur. |
| Chat delay (`prefs_chat_delay`) | `settings.xml` ; `e3()` → `l2` ; `PlayerActivity.O1()` → moteur `A6/g` / `A6/b` | Partagé | Même `e3()` + `O1()` + moteur `A6/g` sur téléphone | Valeurs 0..5000 ms identiques (`arrays.xml`). |
| Default chat height (`pref_chat_size2`) | `settings.xml` ; `e3()` → `L1` ; `PlayerActivity$H` (édition de la surimpression TV) | Non applicable | La hauteur du chat téléphone est fixée par `twouichPhoneStackedLayout()` (`patch/patchlib/telephone.py`, `PHONE_GEO_*`) ; le réglage reste affiché dans « Chat settings » | La surimpression TV n'existe pas en mode empilé ; le réglage n'a pas de sens sur téléphone. |
| Default chat width (`pref_chat_width`) | `settings.xml` ; `e3()` → `M1` ; `PlayerActivity$H` | Non applicable | Idem largeur fixée par `twouichPhoneStackedLayout()` | Même raison. |
| Default chat position (`pref_chat_position`) | `settings.xml` ; `e3()` → `K1` ; `PlayerActivity$H` | Non applicable | Disposition empilée portrait / côte à côte paysage dans `twouichPhoneStackedLayout()` | Le bouton TV « Modify Chat » reste présent dans la grille mais son éditeur D-pad ne pilote pas cette disposition (voir § 2). |
| Default Emote size (`pref_chat_emote_size`) | `settings.xml` ; `e3()` → `N1` ; `PlayerActivity.O1()` / `A6/c` / `A6/m` | Partagé | Même `e3()` + `O1()` + moteur d'émotes `A6/c` / `A6/m` sur téléphone | Les émotes BTTV/FFZ/7TV sont rendues par ce moteur. |
| Chat background opacity (`pref_chat_background_opacity`) | `settings.xml` ; `e3()` → `K2` / `L2` (`LP6/d.b`) ; `PlayerActivity$H.w()` ; raccourci TV `R0()` | **Porté** | `patch/patchlib/telephone.py` : `twouichPhoneChatTint()` applique `L2[0]` quand l'opacité n'est pas celle par défaut ; bouton « Opacité du chat » (`twouich_chat_opacity`, `ChatOptionClick`, `twouichPhoneCycleChatOpacity()` → `R0()` puis `twouichPhoneChatTint()`), dans la grille des options | 60 % (défaut) garde la peau téléphone `twouich_phone_chat_bg` ; les 11 valeurs restent réglables dans « Chat settings ». |
| Chat background color (`prefs_chat_background`, Default/Grey) + raccourci TV « change chat background color » (`Q0()`, Grey/Black/Default) | `settings.xml` ; `e3()` → `u2` ; `PlayerActivity.H0()` ; `PlayerActivity$H.w()` (Black `#FF000000`, Grey drawable `k.d`, Default couleur `L2[0]`) ; `PlayerActivity.Q0()` | **Porté** | `twouichPhoneChatTint()` applique Black `#FF000000`, Grey (`Lcom/s0und/s0undtv/k;->d`), Default = peau `twouich_phone_chat_bg` si opacité par défaut sinon `L2[0]` ; bouton « Fond du chat » (`twouich_chat_bg`, `ChatOptionClick`, `twouichPhoneCycleChatBackground()` → `Q0()` + teinte) ; appelé par l'épilogue de `twouichPhoneStackedLayout()` à chaque rotation/reprise/clavier, par le bouton, par les crochets idempotents posés en fin de `PlayerActivity$H.w()` (branche `Default`), `PlayerActivity$K.h()` (`:cond_0`), `PlayerActivity.R0()` (bouton Opacité, `a1()`) et `PlayerActivity.H0()` (thème du démarrage, deux branches) après leur peinture amont (`# [Twouich] peau telephone du fond du chat — debut/fin`) ; `twouichPhoneChatTint()` est public et gardé TV (garde `twouichTvInterface()` en premier test de la méthode, sans lecture de configuration avant elle, contrôlée dans l'arbre compilé). `PlayerActivity.H0()` (thème `Default` → `L2[0]`, appelé en fin de `onCreate`) est aussi suivi par l'épilogue | Le réglage Default/Grey reste dans « Chat settings » ; le cycle Grey/Black/Default (raccourci TV sans réglage pour Black) est exposé par le bouton. Mesures et statut de vérification : `DEVICE-JOURNAL.md` § 8.31. |
| Chat input box vertical position (`pref_chat_input_box_position`) | `settings.xml` ; `e3()` ; `PlayerActivity.k3()` (position de la surimpression TV) | Non applicable | `SendMessageWindow` téléphone est ancré en bas par `twouichPhoneStackedLayout()` / `include_send_chat_message_window_phone.xml` ; `patch/patchlib/telephone.py` `PHONE_K3_GUARD` garde la barre visible | Le compositeur est fixe en bas, au-dessus du clavier via la marge IME de l'épilogue. |
| Show Animated GIFs (`pref_chat_usegifs`) | `settings.xml` ; `e3()` → `B2` ; `O1()` → moteur `A6/g` / `A6/m` | Partagé | Même `e3()` + `O1()` + moteur sur téléphone | Réglage visible dans « Chat settings » téléphone. |
| Show subscriptions messages (`pref_show_sub_messages`) | `settings.xml` ; `e3()` → `v2` ; `O1()` | Partagé | Même chemin sur téléphone | — |
| Show Prime icon/emotes (`pref_show_prime`) | `settings.xml` ; `e3()` → `A2` ; `O1()` ; badges `A6/m.d()` + `A6/h` | Partagé | Même `e3()` + `O1()` + `A6/h` / `A6/m` sur téléphone | — |
| Show gifted subs (`pref_show_giftedsubs`) | `settings.xml` ; `e3()` → `y2` ; `O1()` | Partagé | Même chemin sur téléphone | — |
| Show timestamp (`pref_show_timestamp`) | `settings.xml` ; `e3()` → `l1` ; `PlayerActivity.J0()` ; rendu `A6/m` | Partagé | Même `e3()` + `J0()` + `A6/m` sur téléphone | — |
| Open keyboard when opening chat (`pref_chat_open_keyboard`) | `settings.xml` ; `e3()` → `z2` ; `PlayerActivity.k3()` | Non applicable | Le compositeur téléphone est toujours visible ; le clavier s'ouvre au toucher du champ (`ET_SendMessage`, `include_send_chat_message_window_phone.xml`) et `_patch_phone_k3` empêche la barre de disparaître | Pas d'action « ouvrir le chat » distincte en disposition empilée. |
| Hide deleted messages (`pref_chat_hide_deleted_messages2`) | `settings.xml` ; `e3()` → `i2` (`LP6/d$i`) ; `PlayerActivity.F1()` ; `A6/b.O()` (« message removed ») | Partagé | Même `e3()` + `F1()` + `A6/b.O()` sur téléphone | — |
| Recent messages (`pref_chat_recent_messages`) | `settings.xml` ; `e3()` → `C2` ; `O1()` ; `A6/y` (`recent-messages.robotty.de`) | Partagé | Même `e3()` + `O1()` + `A6/y` sur téléphone | — |
| Filters → users (`pref_filter_users`) | `settings.xml` (sous-écran Filters) ; `e3()` → `s2` ; `PlayerActivity.Z0()` → `LA6/d` ; `A6/h` | Partagé | Même écran Réglages (sous-écran « Filters »), même `e3()` + `Z0()` + `A6/d` / `A6/h` exécutés sur téléphone | — |
| Filters → words (`pref_filter_words`) | `settings.xml` ; `e3()` → `r2` ; `Z0()` → `LA6/d` ; `A6/h` | Partagé | Même chemin sur téléphone | — |
| Filters → bots (`pref_filter_bots`) | `settings.xml` ; `e3()` → `w2` ; `Z0()` → `LA6/d` ; `A6/h` / `A6/l` | Partagé | Même chemin sur téléphone | — |
| Filters → predict bots (`pref_filter_predit_bots`) | `settings.xml` ; `e3()` → `x2` ; `Z0()` → `LA6/d` ; `A6/h` (regex `(?i)bot|b0t$`) | Partagé | Même chemin sur téléphone | — |

## 2. Actions et raccourcis de chat (grille d'options, télécommande TV)

Source TV : `res/values/arrays.xml` (`display_remote_shortcut` /
`value_remote_shortcut`) et `PlayerActivity.a1(LP6/d$m;)` ; grille
`ButtonGrid` (`include_player_buttons.xml`).

| Action TV | Source amont (TV) | État téléphone | Source / preuve téléphone | Notes |
|---|---|---|---|---|
| Show/hide chat (bouton `ButtonChatOnOFF`, raccourci TV) | `PlayerActivity.V0()` ; `Q2()` ; `PlayerActivity$q` / `$r` | **Porté** | `patch/patchlib/constants.py` `PHONE_CHAT_FADE_GUARD` : sur téléphone `V0()` appelle `twouichPhoneChatToggleState()` → `twouichChatApply()` ; `twouichChatCollapse()` masque le chat, met la vidéo plein cadre et **garde le compositeur + Options visibles** ; `twouichPhoneStackedLayout()` rétablit l'empilement | Le bouton de la grille est actif sur téléphone ; l'état est mémorisé (`twouich/chat_hidden`). |
| Modify chat (bouton `ButtonChatPosition`, raccourci TV) | `PlayerActivity.U0()` ; `PlayerActivity$H` (édition D-pad : « Modify Chat », CENTER change hauteur/largeur, BACK termine) | Non applicable | Même bouton présent dans la grille téléphone ; l'overlay s'ouvre mais ne répond qu'au D-pad, sans effet sur `twouichPhoneStackedLayout()` | La géométrie téléphone est pilotée par la disposition empilée (portrait) ou côte à côte (paysage), pas par l'overlay TV. |
| Send chat message (bouton `ButtonSendMessage`, raccourci TV) | `PlayerActivity.k3()` / `e2()` ; ouverture/focus du champ | Partagé (adapté au compositeur toujours visible) | `include_send_chat_message_window_phone.xml` (champ `ET_SendMessage` + bouton Envoyer `twouichPhoneSendChatMessage` → `PlayerActivity.p0` via `Ly6/i0`) ; `_patch_phone_k3` / `PHONE_K3_GUARD` ; bouton `twouich_chat_send` | Sur téléphone le champ est toujours visible ; le toucher ouvre le clavier, « Envoyer » envoie le message par le même callback asynchrone que la TV. |
| Pause du chat (raccourci TV `pause_chat`) | `PlayerActivity.x1()` | **Porté** (v1.0.32) | Bouton « Pause du chat » ajouté à `ButtonGrid` (`twouichPhoneAttachChatControl`, `ChatPauseClick`, `twouichPhoneToggleChatPause()` → `x1()`) ; icône `twouich_ic_pause_chat.xml` | Même bascule pause/reprise + message chat que le raccourci TV. |
| Change chat background color (raccourci TV `change_chat_background`) | `PlayerActivity.Q0()` (cycle Default → Grey → Black → Default, `$H.w()`) | **Porté** | Bouton « Fond du chat » ajouté à `ButtonGrid` (`twouich_chat_bg`, `ChatOptionClick`, `twouichPhoneCycleChatBackground()` → `Q0()` + `twouichPhoneChatTint()`) ; icône `twouich_ic_chat_bg.xml` | Voir § 1 fond du chat. |
| Chat background opacity (raccourci TV) | `PlayerActivity.R0()` (cycle 0..100 %, `LA6/b.V` couleur de bulle) | **Porté** | Bouton « Opacité du chat » ajouté à `ButtonGrid` (`twouich_chat_opacity`, `ChatOptionClick`, `twouichPhoneCycleChatOpacity()` → `R0()` puis `twouichPhoneChatTint()`) ; icône `twouich_ic_chat_opacity.xml` | Le réglage « Chat background opacity » reste aussi dans « Chat settings » ; de retour à 60 % en Default, la peau est reposée (pas le voile TV). |
| Swap chat / multiview (`swap_chat`, `ButtonMultiViewSize`, `ButtonSideBySide`) | `PlayerActivity.o3()`, `a1()` (`LP6/d$m`) | Non applicable | Disposition téléphone portrait/landscape dans `twouichPhoneStackedLayout()` ; boutons TV présents dans la grille | Le multiview est une fonction TV (plusieurs flux) ; le téléphone n'a qu'un flux et un chat. |

## 3. Rendu du chat (moteur partagé `A6/*`, exécuté à l'identique sur téléphone)

Sur téléphone, `ChatRecyclerView` (`E`) utilise le même adaptateur `A6/b` et
le même moteur `A6/g` / `A6/m` que la TV : ces fonctions ne sont pas
réimplémentées, elles sont déjà actives dans le build téléphone. Sources
téléphone : `patch/patchlib/telephone.py` (`twouichPhoneStackedLayout` pose
`E` visible et alimente le même RecyclerView), `patch/patchlib/constants.py`
(`PHONE_CHAT_LAYOUT_VISIBLE`).

| Fonction TV | Source amont (TV) | État téléphone | Source / preuve téléphone | Notes |
|---|---|---|---|---|
| Couleurs des pseudos | `A6/m.f()` (`userColor` ou palette de 15 couleurs), `A6/g` / `A6/p` (badges et couleur utilisateur) | Partagé | Même moteur `A6/m` / `A6/g` / `A6/p` sur téléphone | — |
| Mentions surlignées | `A6/m.d()` (`BackgroundColorSpan`, `@login` quand `P6/c.f` connecté via `P6/l`) | Partagé | Même `A6/m.d()` + `P6/c` sur téléphone | — |
| Mention par appui long | `PlayerActivity.D2()` ; `A6/b` (écouteur `OnLongClickListener` `LA6/b$b`) ; callback `PlayerActivity$h.1` | Partagé | Même adaptateur `A6/b` + `PlayerActivity.D2()` sur téléphone | Aucune autocomplétion n'existe en amont : seul l'appui long insère `@user `, déjà porté par le moteur commun. |
| Badges mod / partner / sub / prime / turbo | `A6/m.d()` ; drapeaux `A6/h` ; `pref_show_prime` (`e3` → `A2`) | Partagé | Même `A6/m` / `A6/h` sur téléphone | — |
| Émotes BTTV / FFZ / 7TV | `A6/c` (cartes d'émotes), `A6/g` (IRC), `A6/m` (rendu) | Partagé | Même moteur `A6/c` / `A6/g` / `A6/m` sur téléphone ; sélecteur Twouich `EmotePicker` (`twouich_chat_emote`, `twouichPhoneToggleEmotes`, `twouich_emote_panel.xml`) | Le sélecteur natif Twitch (v1.0.32) ajoute les émotes natives via le hook `A6/m.c → EmotePicker.recordNative` et le registre `twouich_emotes` ; il reste actif. |
| Délai du chat | `e3()` → `l2` ; `PlayerActivity.O1()` | Partagé | Même `e3()` + `O1()` + moteur | — |
| Filtres mots / pseudos / bots | `PlayerActivity.Z0()` → `LA6/d` ; `A6/h`, `A6/l`, `A6/d` | Partagé | Même `Z0()` + classes `A6/*` sur téléphone | Réglables dans « Filters » (§ 1). |
| Slow mode | `A6/g.m(String)` parse `slow=(\d+);` (ainsi que `emote-only`, `followers-only`, `subs-only`) sans stocker ni afficher le résultat | Rien à porter | Même `A6/g.m` sur téléphone | Aucune option ni UI amont : le parsing est sans suite, aucun faux comportement ajouté. |
| Messages de sub / prime / cadeaux, GIFs, timestamps, suppression de messages, recent messages | `A6/m`, `A6/b.O()`, `A6/y`, `O1()`, `J0()`, `F1()` | Partagé | Mêmes classes / méthodes sur téléphone | Voir les réglages correspondants au § 1. |

## 4. Écarts non portés et raisons

| Écart | Raison |
|---|---|
| Hauteur / largeur / position par défaut du chat (`pref_chat_size2`, `pref_chat_width`, `pref_chat_position`) et bouton « Modify Chat » | Surimpression TV pilotée par `PlayerActivity$H` (D-pad) sans équivalent dans la disposition empilée téléphone (`twouichPhoneStackedLayout`) : les valeurs restent visibles dans les Réglages mais ne pilotent pas la géométrie téléphone. |
| Position verticale du champ de saisie (`pref_chat_input_box_position`) et « Open keyboard when opening chat » (`pref_chat_open_keyboard`) | Le compositeur téléphone est toujours visible et ancré en bas (`SendMessageWindow`), clavier géré par la marge IME de l'épilogue. |
| Side-by-side TV (`pref_video_chat_sidebyside`, `pref_video_chat_sidebyside_scale_mode`), swap chat / multiview | Fonctions de la surimpression TV multi-flux ; le téléphone a sa propre disposition portrait/paysage à un seul flux. |
| Solde de points, bonus et série de visionnage | Bloqué par l'authentification Twitch : le jeton `User/TOKEN` est refusé HTTP 401 par GQL et `BatchGetWatchStreaks` exige une session valide ; aucun faux solde n'est affiché. Détail dans `EVOLUTIONS.md` n° 9. Les récompenses publiques et la pause du chat sont déjà livrées. |

## 5. Ajouts Twouich propres au téléphone (hors amont, sans effet TV)

- Sélecteur d'émotes Twitch natif (`EmotePicker.smali`, `twouich_emote_panel.xml`, `twouich_ic_emote.xml`) et bouton Émoticônes du compositeur.
- Panneau « Récompenses » (`ChannelRewards.smali`) et bouton Récompenses.
- Boutons « Pause du chat », « Fond du chat » et « Opacité du chat » dans `ButtonGrid`, ajoutés à l'exécution par `twouichPhoneAttachChatControl()` sur téléphone seulement ; la TV garde sa grille et ses ressources d'origine.
- Panneau d'émoticônes : `EmotePicker.reapply(Activity)` et `syncWidth(Activity)` rappelés par l'épilogue de `twouichPhoneStackedLayout()` et par `twouichChatCollapse()` — le panneau rouvert reste calé au-dessus de la saisie en paysage et au retour en portrait (voir `DEVICE-JOURNAL.md` § 8.31).
- Crochets idempotents « peau du chat » : `tint_hook()` et `strip_tint_hooks()` (helpers uniques) servent `_hook_chat_tint_after_paints()` (appelé par `write_player`, point d'écriture unique du lecteur, sur `PlayerActivity.R0()` et `PlayerActivity.H0()`) et les crochets `$H.w()`/`$K.h()` de `patch_smartphone_ux` ; `twouichPhoneCycleChatOpacity()` rappelle la teinte après `R0()`. Vérifié à l'écran sur le Xiaomi le 27/12 (build `8ad072eb…`) : démarrage à froid peau `(24,24,27)`, cycle Grey/Black/Default, cycle d'opacité jusqu'à 60 % en Default → peau `(24,24,27)`, rotation — `DEVICE-JOURNAL.md` § 8.31.
