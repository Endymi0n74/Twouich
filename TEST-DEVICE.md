# Procédure de test anti-pub sur un appareil réel

Objectif : prouver, avec les traces de l'appareil lui-même, que les plages publicitaires sont
retirées **pendant** une coupure réelle — et pas seulement que l'app « a l'air de marcher ».

Trois scripts font tout le travail :

| Script | Rôle |
|---|---|
| `patch/test-selftest.sh` | **verdict déterministe** : rejoue des playlists publicitaires Dans le code compilé, sur l'appareil, sans attendre une coupure (§ 0.1) |
| `patch/test-device.sh` | trouve `adb`, choisit l'appareil, installe l'APK, lance la capture `logcat` filtrée, puis analyse |
| `patch/test-live.sh` | **observation longue en direct** : enchaîne les étapes mécaniques de la recette du § 2 (capture détachée surveillée + verdict) ; la navigation et l'observation restent à la main |
| `patch/device-ui.sh` | **pilotage de l'interface** : mesure le canal d'entrée (tactile ou touches), lit le focus, navigue au D-pad et active un bouton (§ 8) |
| `patch/analyze_device_log.sh` | verdict d'une capture existante (utilisable seul) |
| `patch/check-release.sh` | la release publiée correspond-elle au livrable et à `update.json` (§ 0.2) |

---

## 0. État de validation

Vérifié sur un appareil réel (émulateur BlueStacks, `emulator-5554`, Android 7.1.1 / API 25), avec
un compte Twitch connecté — session de 4 minutes sur une chaîne en direct :

- installation réussie → `versionName=v1.0.0` lu sur l'appareil (versionCode 147) ;
- **la lecture fonctionne** : 131 nettoyages de playlist média (une toutes les 2 s, c'est le
  rafraîchissement HLS normal), des milliers de lectures de segments, **0 erreur de lecture**,
  aucun `Playback error`, aucun `FATAL EXCEPTION` ;
- le filtre est bien traversé par *toutes* les lectures HLS de l'app, sous le tag `Twouich` ;
- les 4 verdicts de `analyze_device_log.sh` sont testés (pubs retirées / rien retiré / erreurs de
  lecture / aucune playlist).

### Validation fraîche v1.0.0 (16/09/2026, même émulateur)

- désinstallation complète puis installation de `dist/Twouich_v1.0.0.apk` → `versionCode=147
  versionName=v1.0.0` ;
- `SELFTEST 18/18` dès le premier lancement (`bash patch/test-selftest.sh --in-app`) ;
- **updater sans boucle** : 4 lancements consécutifs — l'activité au premier plan reste
  `FireTVMainActivity` à chaque fois, `UpdateActivity` n'apparaît jamais et
  `S0undTV_AutoUpdateSrv` ne loggue rien (147 = version publiée, rien de plus récent à proposer) ;
  le seul « update » du logcat est la télémétrie Firebase (`update_required:false`, sans rapport).

### Anti-boucle revérifiée (19/09/2026, émulateur v1.0.6 = annonce v1.0.6)

Rejeu du même protocole des 4 lancements sur le cas limite où **l'annonce égale la version
installée** (émulateur en 153 / v1.0.6, `update.json` publié annonçant 153) :

- 4 cold starts consécutifs (force-stop → relance launcher, ~18 s chacun, capture `logcat`
  en continu) → à chaque fois `mCurrentFocus` reste
  `com.s0und.s0undtv/.activities.FireTVMainActivity`, `UpdateActivity` n'apparaît jamais,
  et `S0undTV_AutoUpdateSrv` ne loggue **aucune ligne** (son silence est le verdict :
  rien de plus récent à proposer) ;
- c'est le bras « publiée == installée » de la comparaison corrigée en v1.0.0 (la version
  installée est lue via `PackageManager.getPackageInfo`, plus le plancher figé 144
  d'upstream) ; le bras « publiée < installée » — l'« annonce en retard », fenêtre historique
  entre une release et le push de son annonce — donne le même silence par construction :
  verrouillé hors réseau par `patch/tests/test_update_check.py` (table de vérité + gardes
  sur l'arbre décodé, 26 vérifications — dont les deux préconditions du canal Beta, § 8.15) ;
- la preuve complémentaire en production est en § 0.2 : la Freebox en 152 a ouvert le
  dialogue au cold start suivant l'annonce 153, pendant que l'émulateur en 153 ne rouvrait
  rien — même logique, observée des deux côtés du seuil.

### Réglage d'accent vérifié en conditions réelles (16/09/2026, v1.0.1)

Pilotage `uiautomator` sur `emulator-5554` : Réglages → General settings → Accent color —

- le réglage affiche **« Twouich »** (l'ancien « Red (default) » n'existe plus, ni en libellé ni
  dans le dialogue de choix, où « Twouich » est passé en première position) ;
- choisir **« Blue »** est accepté et persiste (relançant l'app, comme annoncé par le dialogue) :
  les zones de focus passent au bleu `#004db3` (mesuré au pixel), plus aucun violet ni rouge ;
- revenir à **« Twouich »** fonctionne de même et persiste après redémarrage complet de l'app —
  l'appareil est laissé dans cet état.

**Ce que cette session a coûté — et pourquoi elle valait la peine.** Le premier passage sur
appareil a cassé la lecture : deux erreurs de branchement dans le smali (`if-eqz`/`if-nez` inversés
et la sémantique Dalvik de `if-gez`/`if-gtz`, qui se lit *à l'envers* de son nom : `if-gez` teste
`>= 0`). Le miroir Python de `test_sanitizer.py` ne pouvait pas les voir — seul l'appareil pouvait.
Elles sont corrigées et verrouillées par `patch/tests/test_smali_branches.py`.

Ce que cette session ne pouvait pas montrer — parce que la chaîne testée n'a servi aucune pub —
est **le retrait effectif de segments publicitaires**. Il est désormais prouvé autrement : par le
**self-test embarqué** (§ 0.1), qui fait passer des playlists publicitaires Twitch réelles dans le
code compilé, sur l'appareil, et vérifie le résultat. La capture live reste utile en complément
(elle prouve que ça tient pendant tout un direct), mais elle n'est plus la seule preuve possible.

---

### Neutralisation Firebase/Measurement (19/09/2026, candidat v1.0.9)

Le candidat `dist/Twouich_v1.0.9.apk` a été installé sur l'émulateur BlueStacks `127.0.0.1:5555`
(Android 7.1.1, UID applicatif 10069), puis lancé après `am force-stop` et remise à zéro de `logcat`.
Pendant 25 secondes de cold start :

- `SELFTEST 28/28` et nettoyage `623 → 328` sont apparus ; aucun `FATAL EXCEPTION`,
  `Default FirebaseApp`, `FirebaseCrashlytics` ou `RemoteConfig` n'est apparu pour le processus
  Twouich (PID observé 14794) ;
- aucune ligne d'initialisation Firebase/Measurement ne porte le processus Twouich : les lignes
  Firebase restantes proviennent exclusivement des processus BlueStacks (`com.bluestacks.home`,
  `com.bluestacks.gamecenter`) et sont séparées par PID/package ;
- le manifeste signé ne contient plus de provider/service/receiver Firebase ou Measurement, les
  identifiants Firebase sont absents de `resources.arsc`, et `test_apk.py` est vert ;
- `dumpsys netstats` ne présente aucune entrée Firebase pour l'UID Twouich. Cette observation est
  une preuve de non-départ sur l'appareil dans cette fenêtre ; elle est conservée avec la capture
  `/tmp/twouich-device-firebase-final2.log` et doit être rejouée à chaque release.

Le correctif couvre les trois chemins qui restaient actifs après le retrait du manifeste : Remote
Config (`MainApp.q()` / `PlayerActivity.J3()`), facade Crashlytics (`P6/e`) et événements Analytics
(`P6/b` / `P6/l.i()`), remplacés par des no-op à signatures inchangées. Les bibliothèques Google
peuvent encore être présentes dans le dex upstream, mais aucun point d'entrée applicatif ne les
initialise ni ne leur fournit de configuration.

---

### Crash de mise à jour Android 14+ — diagnostic et correction validés sur le Xiaomi (04–05/10/2026)

**Symptôme.** Trois entrées `data_app_crash` dans la DropBox du Xiaomi (`QOGQ694DEE5PLBGI`,
Android 16 / HyperOS V816) le 04/10 entre 10 h 22 et 10 h 23 :

```
java.lang.RuntimeException: Unable to create service com.s0und.s0undtv.service.AutoUpdateService:
  android.app.MissingForegroundServiceTypeException: Starting FGS without a type
  callerApp=ProcessRecord{… com.s0und.s0undtv/u0a267} targetSDK=35
    at com.s0und.s0undtv.service.AutoUpdateService.onCreate(…)
```

L'app est tuée au moment de créer son service de mise à jour : la mise à jour automatique ne peut
plus rien proposer, et l'application se ferme sur elle-même.

**Cause.** `AutoUpdateService.onCreate` appelle `startForeground(1, notification)` sans que le
manifeste déclare `android:foregroundServiceType` pour ce service. Depuis Android 14, une app visant
SDK 34+ qui démarre un service de premier plan sans type déclaré se voit refuser le démarrage.
L'inventaire du dex (6 fichiers) donne les types réels : `AutoUpdateService` → **dataSync**,
`NotificationService` (boucle d'alertes d'environ une minute) → **specialUse** avec le sous-type
`android.app.PROPERTY_SPECIAL_USE_FGS_SUBTYPE`, `PlayerKeepAlive` → mediaPlayback (veille lecture),
et `SystemForegroundService` de WorkManager — avec ses deux ponts synthétiques `$a`/`$b` — qui reste
**sans type**, aucun Worker concret n'ayant de `ForegroundInfo` à fournir.

**Comment le correctif a été prouvé sur l'appareil** (et pas seulement dans le manifeste). Un APK
jetable au `versionCode 150` construit depuis le même arbre patché a été installé, ce qui force
l'app à proposer la mise à jour (l'annonce publiee est en 164). Chemin mesuré :

| Heure | Événement (logcat de l'appareil) |
|---|---|
| 06:44:04.924 | `ActivityManager: Background started FGS: Allowed [… cmp=com.s0und.s0undtv/.service.AutoUpdateService (has extras)]` |
| 06:44:04.935 | `S0undTV_AutoUpdateSrv: onStartCommand: https://github.com/Endymi0n74/Twouich/releases/download/v1.0.17/Twouich_v1.0.17.apk` |
| 06:44:58 | `dumpsys package` → `lastUpdateTime=2026-10-05 06:44:58` : l'updater a installé v1.0.17 |
| 06:47:37.781 | démarrage de `AutoUpdateService` par **la 164** (non corrigée) |
| 06:47:37.798 | `FATAL EXCEPTION … MissingForegroundServiceTypeException` — **démonstration en négatif** |

Atteindre `onStartCommand` est la preuve : le crash du matin tuait dans `onCreate`, donc **avant**
cette ligne. Le build testé a passé `startForeground` sans mourir, téléchargé et installé la
version publiée ; c'est cette version-là, privée du correctif, qui reproduit le symptôme d'origine.

> **À lire correctement dans la DropBox.** L'appareil affiche désormais **quatre** entrées
> `data_app_crash` : trois du 04/10 (10 h 22, 10 h 23 — le défaut d'origine) et une du **05/10 à
> 06 h 47:37**, qui appartient à la **v1.0.17 installée par l'updater pendant le rejeu**, pas au
> build testé. Il n'y en a **aucune** après l'installation du 165 (06 h 50:18) : c'est le critère
> de tri, l'horodatage, pas le compte d'entrées.

**État final mesuré (165 / v1.0.18 installé)** : `SELFTEST 31/31 verifications, flux filtre : 328
octets` ; **zéro** `FATAL EXCEPTION` et **zéro** occurrence de `MissingForegroundServiceType` ;
**zéro** ligne `S0undTV_AutoUpdateSrv` — le silence attendu, l'annonce 164 étant antérieure à la
165 installée ; les trois permissions `FOREGROUND_SERVICE_MEDIA_PLAYBACK`, `_DATA_SYNC`,
`_SPECIAL_USE` sont `granted=true`, ce qui confirme que le manifeste est parsé par la plateforme.

**Ce qui n'a pas été exercé, volontairement** : l'envoi d'un message de chat par le nouveau bouton
« Envoyer » (aucun message ne doit être publié sur Twitch pendant un test) et le parcours
`165 → 166` (il faudrait une release, hors périmètre d'une candidate locale). La présence du bouton
et de sa méthode est verrouillée dans le livrable par `patch/tests/test_apk.py` (layout téléphone,
rappel `android:onClick`, icône, méthode dans le dex, callback asynchrone `Ly6/i0`).

**Coût de terrain, à ne pas répéter.** Le rejeu exigeait d'abaisser le `versionCode` sous celui de
l'annonce — ce qu'Android 16 refuse, `-d` compris (`INSTALL_FAILED_VERSION_DOWNGRADE`), le
`versionCode` étant une propriété **globale** du paquet : un utilisateur secondaire ne sert à rien.
Il a donc fallu désinstaller l'app, ce qui **efface la session Twitch** : à prévenir avant, et à
prévoir la reconnexion. Voir § 8.16 pour les autres refus de l'appareil.

---

## 0.3 Observation smartphone — candidat v1.0.9 (19/09/2026)

Le téléphone connecté apparaît comme `ONEPLUS_A3010` / Android 7.1.1, mais son profil d'émulation
reste **1280×720 paysage** : cette session valide donc le tactile et le lecteur hors-TV, pas encore
un vrai écran portrait 1080×2400.

Parcours observé sur un direct réel (`Niniste`, catégorie Just Chatting) :

- **Navigation** : le lancement arrive directement sur `FireTVMainActivity`, avec une UI très TV
  (panneau latéral large, rangées horizontales, grandes cartes et navigation D-pad implicite). Le
  tactile fonctionne pour ouvrir « Followed Channels », puis un direct ; les noms des chaînes
  suivies et les cartes live sont accessibles, mais l'espace vide et la hiérarchie sont mauvais pour
  un téléphone. L'application et toutes les activités restent forcées en `sensorLandscape`.
- **Lecteur** : `PlayerActivity` s'ouvre, affiche la chaîne, le titre, la qualité `720p60` et le
  compteur de spectateurs. Soixante secondes de lecture stable ont produit environ une requête de
  playlist toutes les deux secondes, sans `Playback error`, `FATAL EXCEPTION`, `ANR` ni erreur
  ExoPlayer. Le filtre a traversé le trafic réel ; les playlists observées étaient du contenu pur
  (`~16,7 Ko → ~16,7 Ko`, `segments pub retirés : 0`), aucune coupure publicitaire n'a eu lieu.
- **Chat** : il n'est pas visible à l'ouverture du lecteur. Un geste horizontal du bord droit vers
  le centre le révèle dans une colonne de **338 px** (`ChatRecycleView`, bornes `[942,360][1280,720]`)
  et les messages live défilent correctement. En revanche, le contrôle qui affiche/masque le chat,
  son redimensionnement et la saisie ne sont pas découvrables par le tactile ni exposés dans l'arbre
  d'accessibilité ; le clavier et l'envoi n'ont donc pas pu être validés comme parcours smartphone.

**Chantiers UX réels, par priorité** :

1. créer un vrai conteneur smartphone (portrait + paysage) et remplacer la navigation Leanback/rangées
   par une navigation tactile avec barre/bottom navigation et cartes adaptatives ;
2. rendre le lecteur responsive (vidéo au-dessus, chat dessous ou panneau redimensionnable) et exposer
   des contrôles tactiles explicites pour pause, qualité, chat et changement de disposition ;
3. ajouter un bouton chat visible à l'ouverture, une zone de saisie/clavier Android et des états
   d'accessibilité/content-description ;
4. tester les densités, rotations et tailles de texte sur un vrai profil portrait avant toute promesse
   de support smartphone.

### Première acceptation sur téléphone réel — Xiaomi 24095PCADG (19/09/2026)

Le téléphone USB `QOGQ694DEE5PLBGI` est un appareil réel Android 16, écran physique
`1220×2712` en densité 520. Installation de `v1.0.9` (versionCode 156) réussie après
acceptation de l'autorisation « Installer via USB », puis lancement sans crash :

- `FireTVMainActivity` reste le composant de premier plan, mais Android affiche bien l'UI dans
  le profil portrait réel ; l'arbre UI couvre `[0,0][1220,2712]` et le champ de recherche est
  tactile/focusable dans la zone supérieure ;
- `SELFTEST 28/28 verifications, flux filtre : 328 octets` est confirmé dans le logcat du
  téléphone ;
- la coque tactile smartphone est visible avec trois actions en bas : **Accueil**, **Recherche** et
  **Réglages** ; les deux dernières ont été activées par tap et ouvrent respectivement
  `SearchActivity` et `SettingsActivity`, sans crash ;
- le parcours vers un direct suivi a ensuite été rejoué sur `Niniste` : `PlayerActivity` s'ouvre
  en portrait, la vidéo occupe `[0,1013][1220,1699]` (format 16:9 centré) et le chat occupe
  `[0,1356][1220,2712]`, soit une vraie colonne basse de 1 356 px ; le message de bienvenue est
  présent dans l'arbre UI. Le direct et le chat sont donc bien rendus dans la variante téléphone ;
- en suivant l'UX de TwitchDroid, le patch suivant force maintenant une disposition verticale
  dédiée au téléphone : vidéo 16:9 en haut, chat immédiatement dessous, puis barre de saisie
  collée en bas ; la disposition TV reste inchangée. Le panneau d'envoi contient un `EditText`
  identifié `ET_SendMessage`, le hint « Écrire dans le chat » et `imeOptions=actionSend`. Le
  garde-fou APK vérifie cette ressource. **Bug corrigé le 19/09** : la première version de
  `twouichPhoneStackedLayout()` passait un `LayoutParams` (objet) à `View.setVisibility(int)` —
  erreur de vérification Dalvik qui faisait **planter l'app à l'ouverture d'une vignette/du
  lecteur**. Le registre entier est désormais utilisé, et `patch.py` refuse la régression
  (2 contrôles). Vérification sur le téléphone : `am start -a android.intent.action.VIEW -d
  s0undtv://stream` ouvre `PlayerActivity` sans `FATAL EXCEPTION` ni `VerifyError`, et la
  géométrie mesurée au dump confirme l'empilement — vidéo `[0,0][1220,686]` (1220×686 = 16:9)
  en haut, compositeur `[16,2616][1204,2696]` en bas. La barre basse est aussi passée de trois
  `Button` Android par défaut (grises, hors thème) à une barre sombre opaque avec hairline et
  trois libellés : Accueil / Recherche / Réglages, tous deux derniers vérifiés au tap
  (`SearchActivity`, `SettingsActivity`).

  **Acceptation réussie après
  déverrouillage** : le champ est focusable/tactile dans l'arbre UI (`[16,2105][1204,2208]`),
  le clavier s'ouvre et un message peut être écrit dans le chat réel. Le parcours smartphone
  vidéo → chat → saisie est donc validé ; il reste seulement à consigner un envoi publié si
  l'utilisateur souhaite éviter tout message de test.

### Diagnostic en cours — chat tactile qui « ne défile pas » (19/09)

Symptôme rapporté sur téléphone : le chat s'affiche mais ne répond pas au doigt.

Deux hypothèses ont été **écartées par lecture du code**, pas par supposition :

- le `GestureDetector` du lecteur (`PlayerActivity.e4`, construit sur `p0` + un
  `OnGestureListener`) n'intercepte pas le chat : aucune `setOnTouchListener` n'existe dans
  `PlayerActivity`, et la distribution Android donne la priorité aux enfants — un drag sur le
  `ChatRecyclerView` ne remonte donc jamais jusqu'à `onTouchEvent` de l'activité ;
- `ChatRecyclerView` n'intercepte rien lui-même : la classe n'ajoute que deux champs privés et
  délègue à `RecyclerView` (aucun `onTouchEvent`/`onInterceptTouchEvent` dans le smali).

Restent deux causes plausibles, **à trancher sur appareil déverrouillé** :

1. **auto-scroll sur nouveau message** — un chat très actif (ddg) repousse la liste en bas à
   chaque arrivée, ce qui annule visuellement le geste (le drag « revient » en place) ; c'est
   l'hypothèse la plus probable et elle demande d'ajouter un verrou « l'utilisateur a touché » ;
2. **rien à faire défiler** — hauteur insuffisante ou liste vide au moment du test, auquel cas
   le problème n'est pas le défilement du tout.

Le correctif ne doit pas être posé à l'aveugle : les deux causes appellent des changements
opposés (respectivement un garde sur le scroll programmatique, ou un ajustement de hauteur).

### Ouvrir le lecteur directement, sans naviguer (recette de test)

`PlayerActivity` n'est pas lançable par `am start -n …` sur tous les ROM, mais elle porte un
**deep link** : `s0undtv://stream` avec l'extra string **`user_login`** (clé = ressource
`R.string.user_login`, valeur `0x7f130236`). C'est la façon déterministe d'ouvrir le lecteur
— donc de tester la disposition téléphone, le chat et la saisie sans dépendre des rails Leanback :

```bash
"$ADB" -s "$S" shell am start -a android.intent.action.VIEW \
    -d "s0undtv://stream" --es user_login ddg
```

Résultat mesuré le 19/09 sur le téléphone (Xiaomi, Android 16) : `PlayerActivity` au premier plan,
`SELFTEST 28/28` dans le logcat de l'app, **aucun `FATAL EXCEPTION`**, et la géométrie empilée
(vidéo `[0,0][1220,686]`, compositeur `[16,2616][1204,2696]`).

### Variante UX smartphone livrée dans le patch

Le patch prépare désormais une variante réellement sélectionnée par Android :

- les `uses-feature` restent présentes mais sont toutes `android:required="false"`, et les activités
  passent de `sensorLandscape` à `fullSensor` : un téléphone peut rester en portrait, tandis qu'un
  téléviseur conserve son orientation capteur habituelle ;
- `res/layout/activity_player.xml` devient la variante téléphone ; le layout TV original est conservé
  dans `res/layout-sw600dp/activity_player.xml`, donc le parcours Leanback n'est pas écrasé ;
- sur téléphone, le chat principal occupe la largeur et est ancré en bas avec une hauteur dédiée de
  280dp : il est visible dès l'ouverture du lecteur, sans dépendre du swipe du bord droit observé
  sur le profil paysage ;
- le garde-fou `test_apk.py` lit le manifeste compilé, exige l'enum `fullSensor`, les deux variantes
  de layout et la ressource de dimension. Cette étape ne prétend pas encore valider une vraie saisie
  clavier ni une disposition portrait vidéo/chat idéale : elle constitue le socle UX à tester sur
  un téléphone 1080×2400.

### UX smartphone alignée sur l'interface de référence — barre basse, saisie, picture-in-picture (20/09/2026)

L'interface de référence (Twitch mobile / PurpleTV, captures du 20/09) a servi de cible : les écarts
qui restaient tenables dans ce pipeline (smali + qualifiers de ressources) ont été traités, **sans
toucher au visuel TV**.

| Élément de la référence | Ce qui est fait, côté téléphone seulement |
|---|---|
| Barre basse à icônes, onglet actif coloré | 58dp, fond `#0e0e10` + hairline, trois entrées **icône + libellé** (`Accueil` / `Parcourir` / `Réglages`), icônes vectorielles dédiées et teinte `theme_purple_bright` sur l'onglet actif |
| Champ « Envoyer un message » | libellé du `ET_SendMessage` remplacé (l'ancien « Écrire dans le chat » est réparé au passage), `imeOptions=actionSend` conservé |
| Fenêtre d'incrustation | **picture-in-picture** : bouton sur la vidéo, ratio 16:9, chat et saisie masqués pendant l'incrustation, empilement réappliqué à la sortie |

Le PiP demande trois choses que le manifeste n'avait pas : `android:supportsPictureInPicture="true"`
sur l'activité lecteur, et `screenSize|smallestScreenSize|screenLayout|orientation` dans ses
`configChanges` — sans eux Android **recrée** l'activité à l'entrée en incrustation, donc le direct
repart de zéro. Comme l'activité n'est désormais plus recréée, la disposition est réappliquée dans
`onConfigurationChanged`, et l'entrée/sortie d'incrustation est traitée dans
`onPictureInPictureModeChanged` (le préfixe de callback public est celui de `Activity`, comme pour
`onWindowFocusChanged` — l'erreur du même jour).

Recette sur un téléphone réel (Android ≥ 8, sinon le PiP n'existe pas) :

```bash
ADB="<chemin>/adb.exe"; S=<série>; A=com.s0und.s0undtv
"$ADB" -s "$S" shell am force-stop $A; "$ADB" -s "$S" logcat -c
"$ADB" -s "$S" shell am start -a android.intent.action.VIEW \
    -d "s0undtv://stream" --es user_login ddg
sleep 8
# bouton d'incrustation, en haut à droite de la vidéo (48dp)
"$ADB" -s "$S" shell input tap <droite> <haut>
sleep 3
"$ADB" -s "$S" shell dumpsys activity activities | grep -i picture
"$ADB" -s "$S" shell dumpsys activity top | grep -E 'ChatRecycleView|ExoPlayer'   # chat masqué, vidéo pleine
```

Vérifié le 20/09 sur l'émulateur (API 25, donc **sous** l'API 26 du PiP) : le bouton est bien posé sur
la vidéo (`[1836,12][1908,84]` en 1920×899 = 48dp), l'appui est **inerte sans planter** — le garde
`sget v0, Landroid/os/Build$VERSION;->SDK_INT:I` / `if-lt v0, 0x1a` fait sortir la méthode avant toute
référence à `PictureInPictureParams`, classe qui n'existe pas avant l'API 26. L'acceptation réelle du
PiP (fenêtre d'incrustation, retour au plein écran, chat restauré) demande un téléphone **API ≥ 26** :
l'acceptation réelle a été faite le **20/09** sur un téléphone API ≥ 26 — voir ci-dessous, elle a mis au jour deux défauts que l'émulateur ne pouvait pas montrer.

#### Acceptation de l'incrustation sur le téléphone (20/09/2026) — et les deux défauts qu'elle a mis au jour

Exercée sur un direct réel (`ddg`, qui servait du SSAI : jusqu'à **16 segments de pub retirés** par
cycle pendant la session), avec la commande ci-dessus et les deux mesures systématiques —
`dumpsys activity top` pour les rectangles **et** la trace logcat pour l'état.

| État | Vidéo | Chat | Compositeur | Trace `Twouich` |
|---|---|---|---|---|
| Plein écran (portrait 1220×2712, `sw392dp`) | `[0,0][1220,686]` (16:9 exact) | `[0,686][1220,2712]` | `[0,2600][1220,2712]` | — |
| Incrustation (`mode=pinned`, fenêtre `[492,130][1200,528]`) | `[0,0][708,398]` (16:9 exact) | **`G`** | **`G`** | `picture-in-picture : video plein cadre, chat et saisie masques` |
| Retour plein écran (`am start -n …/PlayerActivity`) | `[0,0][1220,686]` | `[0,686][1220,2712]` | `[0,2600][1220,2712]` | `picture-in-picture : disposition empilee restauree` |

`G` = `setVisibility(8)` ; `mode=pinned` retombe à 0 à la sortie (l'activité est `singleTask`, donc
`am start` ramène l'instance au premier plan au lieu d'en créer une seconde). La capture d'écran
recadrée sur la fenêtre (`screencap`, puis recadrage `[492,130][1200,528]`) confirme le reste à l'œil :
la vidéo remplit le cadre, **aucune barre de saisie**.

Ce que cette acceptation a révélé — deux causes distinctes, dont la première expliquait tout :

1. **`twouichPhoneView` rendait toujours `null`.** Son garde était écrit `if-nez v0, :no_phone_view`,
   c'est-à-dire « retourne null quand l'identifiant **est trouvé** » : la vue n'était jamais rendue, le
   rappel d'incrustation sortait aussitôt sur ses trois tests de nullité, et **rien n'était masqué** —
   `ChatRecycleView` restait visible et `SendMessageWindow` se dessinait à `[0,286][708,398]`,
   c'est-à-dire **par-dessus la vidéo de la fenêtre d'incrustation** (le défaut visible sur la capture).
   Sans la trace logcat ajoutée dans le même mouvement, la géométrie mesurée (vidéo `708×398`)
   restait compatible avec un empilement appliqué par un autre chemin : la sortie anticipée de la
   méthode était **silencieuse, comme tous les gardes de nullité**.
2. **L'empilement se réappliquait pendant l'incrustation.** Entrer en PiP fait perdre le focus et
   change la configuration ; chacun de ces rappels appelle `twouichPhoneStackedLayout`, qui **remet le
   compositeur visible** et ancré en bas — donc par-dessus la vidéo. Un champ d'instance
   (`twouichPipActive`, écrit en tête de `onPictureInPictureModeChanged`) est désormais lu par ce garde
   (`if-eqz v11, :twouich_phone_layout_ok`), avec la trace
   `picture-in-picture : empilement ignore (incrustation active)` qui rend le refus visible.

Les deux corrections sont verrouillées à la source : la polarité de `twouichPhoneView` et le garde
d'incrustation sont contrôlés par `patch.py` (126 contrôles) et `test_smali_branches.py` (27
vérifications, dont l'assertion « le garde n'est pas inversé »). Vérifié après correction : trace
émise, les deux vues en `G`, empilement restauré à la sortie, **0 `FATAL EXCEPTION`**.

### Disposition empilée : portrait empilé, paysage en repli (20/09/2026)

La vidéo 16:9 était calculée depuis la **largeur**, sans plafond : sur un écran plus large que haut,
elle dépasse la hauteur et le chat recevait une hauteur négative. Mesuré à 1920×899 avant correction :
vidéo écrasée par son parent, chat à **0 px**, disposition inutilisable. Deux règles désormais :

1. la vidéo est **plafonnée** à la place disponible au-dessus du compositeur ;
2. l'empilement n'est appliqué que s'il reste **au moins un tiers** de la hauteur pour le chat —
   sinon on garde le layout d'origine (vidéo plein écran, chat ancré en bas en surimpression), qui est
   aussi la disposition de l'interface de référence en paysage.

Mesures du 20/09 sur l'émulateur (densité 240) :

| Configuration | Vidéo | Chat | Verdict |
|---|---|---|---|
| 800×1600 portrait (`sw533dp`) | `[0,0][800,450]` = 16:9 exact | `[0,450][800,1440]` | empilé, compositeur ancré en bas |
| 1920×899 paysage (`sw599dp`) | `[0,0][1920,899]` plein écran | `[0,449][1920,899]` | repli : vidéo plein écran, chat en bas |

Les deux polarités de ces tests (`if-lt` pour sauter le plafond, `if-ge` pour empiler) sont verrouillées
par `test_smali_branches.py` : elles avaient été écrites à l'envers une fois — la dixième faute de
branchement de ce projet, et la plus coûteuse à diagnostiquer, puisque *les deux* cas d'écran donnaient
un résultat plausible.

### Cartes et rangées réellement tappables au doigt — tap → clic Leanback (19/09/2026)

Symptôme mesuré au doigt (Xiaomi 24095PCADG, Android 16, 1220×2712, densité 520) : **le premier
appui sur une carte ne fait que déplacer la sélection**, l'élément ne s'ouvre qu'au **second**
appui. Deux causes distinctes ont été tracées puis corrigées.

**1. Le panneau TV occupait 70 % de l'écran.** `setHeadersState` recevait l'état `1`, qui laisse le
panneau **visible** — la table de branchement de `BrowseSupportFragment.N2` XOR l'état avec `1`
avant d'appeler `HeadersFragment` : seuls les états `1`/`2` donnent `GONE = false`, l'état `3` met le
panneau en `GONE`. Mesuré auparavant : panneau `browse_headers` de 852×2504 à l'écran, rangées
écrasées dans une bande de 362 px — « les menus sont inutilisables ». Le patch passe donc l'état
**3** (`HEADERS_HIDDEN`) sous 600 dp et **2** (`HEADERS_ENABLED`) sur TV.

**2. Le geste était consommé par la grille.** Instrumentation à l'entrée de
`BaseGridView.dispatchTouchEvent` : l'appui est bien reçu, mais aucune vue enfant ne reçoit le
relâchement — ni le focus préalable de la carte, ni sa sélection ne prédisent le clic natif (les deux
ont été mesurés, puis invalidés). Le patch branche `TapClick` (greffon) à cette entrée : sur un tap
franc (appui + relâchement sans glissement au-delà du seuil `ViewConfiguration`), il clique la plus
profonde vue cliquable sous le doigt — parcours récursif des enfants, positions de mise en page,
translation et défilement retirés — annule d'abord le geste (la carte ne reste pas « appuyée »), puis
**consomme le relâchement** : le chemin natif ne peut donc pas s'ajouter, un tap = exactement un clic.

**Recette reproductible** (téléphone réel, APK du dépôt installé) :

```bash
ADB="<chemin>/adb.exe"; S=<série>; A=com.s0und.s0undtv
"$ADB" -s "$S" install -r dist/Twouich_v1.0.9.apk
"$ADB" -s "$S" shell am force-stop $A
"$ADB" -s "$S" logcat -c
"$ADB" -s "$S" shell am start -n $A/com.s0und.s0undtv.activities.FireTVMainActivity
sleep 9
"$ADB" -s "$S" shell input tap 264 613          # une carte de « Followed Channels »
"$ADB" -s "$S" shell dumpsys activity activities | grep topResumedActivity
"$ADB" -s "$S" logcat -d -s TWOUICH-TAP | tail -3
```

Verdicts obtenus (build final de `TapClick`, en une passe) :

| Geste | Attendu | Mesuré |
|---|---|---|
| Un tap sur une carte de chaîne | la fiche s'ouvre | `ChannelDetailsActivity`, trace `tap -> clic K6.d$b` |
| Un tap sur une carte de direct | le lecteur s'ouvre | `PlayerActivity`, trace `tap -> clic K6.d$a` |
| Retour arrière après l'ouverture | revenir à l'accueil | `FireTVMainActivity` (une seule fiche empilée) |
| Glissement horizontal sur une rangée | défiler, ne rien ouvrir | `relachement ignore : glissement`, accueil inchangé |
| D-pad (→ puis OK) | ouvrir comme avant | `ChannelDetailsActivity`, **aucune** trace (aucun `MotionEvent`) |
| Barre basse (Recherche) | ouvrir la recherche | `SearchActivity`, **aucune** trace (hors grille) |
| Zone sans vue cliquable | rien | `relachement ignore : rien de cliquable sous le doigt` |

La télévision est hors de portée par construction : l'état du panneau n'y change pas (≥ 600 dp) et le
D-pad n'émet aucun `MotionEvent` — la navigation TV reste exactement la même (avant-dernière ligne).

### La limite des 600 dp vérifiée à l'unité près, sur écran large (20/09/2026, BlueStacks/API 25)

Le garde du tap → clic repose sur `Configuration.smallestScreenWidthDp < 600`. Le vérifier « sur un
grand écran » ne suffit pas : il faut **franchir la limite** et montrer que le changement se produit
exactement là. Un émulateur le permet sans matériel supplémentaire — sa configuration se pilote par
`wm` :

```bash
ADB="<chemin>/HD-Adb.exe"; S=<série>; A=com.s0und.s0undtv
"$ADB" -s "$S" shell wm density 240          # densité d'origine, à connaître pour convertir
"$ADB" -s "$S" shell wm size 1920x900        # 900 px / 1,5 = smallestScreenWidthDp = 600
"$ADB" -s "$S" shell dumpsys activity | grep -m1 -oE 'sw[0-9]+dp'   # confirmer la configuration lue
"$ADB" -s "$S" shell am force-stop $A; "$ADB" -s "$S" logcat -c
"$ADB" -s "$S" shell am start -n $A/com.s0und.s0undtv.activities.FireTVMainActivity
sleep 9 && "$ADB" -s "$S" shell input tap <centre d'une carte>
"$ADB" -s "$S" logcat -d -s TWOUICH-TAP        # doit rester VIDE au-dessus de 600 dp
"$ADB" -s "$S" shell wm size reset              # rendre l'émulateur à sa configuration d'origine
```

Une seule APK, quatre configurations mesurées (densité 240, donc `px / 1,5 = dp`) :

| Configuration | `smallestScreenWidthDp` lu | Barre téléphone | Panneau `browse_headers` | Trace après un tap sur une carte |
|---|---|---|---|---|
| 1920×1080 | **720** | absente | `[0,0][393,1080]` **déployé** | **aucune** (écran inchangé) |
| 1920×900 | **600** (exactement la limite) | absente | `[0,0][393,900]` **déployé** | **aucune** (écran inchangé) |
| 1920×899 | **599** (un pixel sous la limite) | présente | absent (masqué) | `appui` puis `tap -> clic K6.d$a` → `PlayerActivity` |

Trois choses sont donc prouvées par ce tableau, et pas seulement le silence :

- **le silence au-dessus de 600 dp n'est pas une absence de branchement** — à 599 dp la même APK,
  sur le même appareil et le même geste, trace et clique : c'est bien le garde qui refuse, pas le
  hook qui manque ;
- **le panneau TV reste déployé comme avant** — `browse_headers` occupe 393 px de large (20 % de
  1920) et le panneau est `GONE` uniquement sous 600 dp ; la géométrie TV est intacte ;
- **le D-pad est intact** : → puis OK à 720 dp ouvre la fiche, avec **zéro** trace (aucun
  `MotionEvent` ne naît d'une touche) ; le lecteur TV garde sa disposition d'origine
  (`ExoPlayer` plein écran `0,0-1920,1080`, `SendMessageWindow` en `GONE`).

### Le crash que cette vérification a révélé — override `protected` (20/09/2026)

Ouvrir un direct sur l'émulateur (API 25) **plantait l'application**, alors que la même APK se
lançait sur le téléphone de référence :

```text
java.lang.NoClassDefFoundError: Failed resolution of: Lcom/s0und/s0undtv/activities/PlayerActivity;
  at com.s0und.s0undtv.fragments.MainFragment$e.c(...)      # clic sur une carte de direct
  at com.android.trace.androidx.leanback.widget.P$c$a.onClick(...)
Caused by: java.lang.ClassNotFoundException: com.s0und.s0undtv.activities.PlayerActivity
Caused by: java.lang.IllegalAccessError: Method 'void ...PlayerActivity.onWindowFocusChanged(boolean)'
            implementing interface method 'void android.view.Window$Callback.onWindowFocusChanged(boolean)'
            is not public
```

L'override injecté pour appliquer la disposition empilée était déclaré `.method protected`. `Activity`
implémente `Window.Callback`, dont `onWindowFocusChanged(boolean)` est **public** : un override plus
faible fait rejeter la **classe entière** par le lieur ART, donc `PlayerActivity` devient introuvable
et tout chemin qui la charge (clic sur une carte, deep link, `am start`) tue l'application. Corrigé en
`.method public`, avec deux garde-fous dans `patch.py` et un verrou dans `test_smali_branches.py`
(le test ne cherche que la **déclaration** — les règles de réparation de `patch.py` doivent pouvoir
nommer la forme fautive pour la corriger). Vérifié après correction : `K6.d$a` → `PlayerActivity`
ouverte, `FATAL EXCEPTION` = 0, et à 720 dp la même carte mène au lecteur TV inchangé.

---

## 0.1 Self-test embarqué — la preuve déterministe

Le greffon contient un self-test (`patch/smali/com/twouich/adblock/SelfTest.smali`) qui ne dépend
d'aucun direct, d'aucun compte et d'aucune coupure : il rejoue quatre playlists aux formats Twitch
réels (plage SSAI `stitched-ad`, bloc `#EXT-X-CUE-OUT`/`CUE-IN`, segment titré `Amazon`, daterange
non publicitaire) dans le **vrai code compilé**, plus un passage complet par `AdBlockDataSource`
(ouverture puis lecture par tranches de 64 octets, avec une source en mémoire).

```bash
cd /d/Codex/Twouich
bash patch/test-selftest.sh             # dex frais, exécuté via app_process, RIEN n'est installé
bash patch/test-selftest.sh --in-app    # ou : redémarre l'app installée et lit son verdict
bash patch/test-selftest.sh --serial emulator-5554
```

Le script rend un verdict et un code de sortie (0 = vert). Deux lignes attendues :

```
I/Twouich: playlist nettoyee 623 -> 328 octets, segments pub retires : 3
I/Twouich: SELFTEST 31/31 verifications, flux filtre : 328 octets
```

| Ligne | Signification |
|---|---|
| `SELFTEST 31/31 …` | les 31 vérifications passent : le filtre agit, sur l'appareil, dans le bytecode réel |
| `SELFTEST KO : <vérification>` | une vérification précise a échoué — c'est la ligne à recopier pour corriger |
| `SELFTEST ECHEC n/31 …` | verdict global en échec (sortie Log.e, donc bien visible dans les captures) |
| `VerifyError` | le smali assemble mais ne passe pas le vérificateur Dalvik : à corriger avant tout test live |

**Validé le 15/09/2026** (`emulator-5554`, BlueStacks, API 25) : `SELFTEST 18/18`, flux filtré de
328 octets — et, dans l'app, `playlist nettoyee 623 -> 328 octets, segments pub retires : 3`. Le
retrait d'une plage publicitaire n'est donc plus une hypothèse à attendre : il est reproduit à
volonté.

Le self-test s'exécute aussi **une fois par démarrage** de l'app (injecté dans `MainApp.onCreate`) :
une seule ligne si tout va bien, le détail des échecs sinon. Il ne dépend d'aucun réseau.

---

## 0.2 Mise à jour automatique — le parcours réel

Un updater ne se prouve qu'avec quelque chose de plus récent à installer : il faut **publier une
version N+1** et regarder une app installée en N se mettre à jour elle-même. C'est la seule preuve
possible : ni les tests locaux, ni la lecture du smali ne l'apportent. La recette complète est au
§ 8 d'`AGENTS.md` ; voici ce qui a été observé, et à quoi ça doit ressembler.

**Validé le 15/09/2026** (`emulator-5554`, API 25). App installée en **145**
(`v1.5.10x-twouich1`), release intermédiaire **`v1.5.10x-twouich2`** (146) publiée + `update.json`
poussé après elle.

| Ce qu'on regarde | Trace attendue |
|---|---|
| l'app ouvre **seule** son écran de mise à jour | `dumpsys activity activities` → `mResumedActivity: …/.activities.UpdateActivity` ; à l'écran « New update available! » + `Version: … / Version code: …` |
| elle télécharge la bonne URL | `adb logcat -s S0undTV_AutoUpdateSrv` → `onStartCommand: https://github.com/<repo>/releases/download/<VersionName>/<APK>` |
| elle passe son APK au système | ActivityManager → `START … dat=content://com.s0und.s0undtv.provider/cache_files/update.apk typ=application/vnd.android.package-archive … cmp=com.android.packageinstaller/.PackageInstallerActivity from uid <uid de l'app>` |
| l'installation aboutit | écran système « Voulez-vous installer une mise à jour pour cette application ? Vos données ne seront pas perdues. » puis « Application installée. » |
| la version installée a changé | `dumpsys package com.s0und.s0undtv` → `versionCode=146 versionName=v1.5.10x-twouich2` |
| **ce sont nos octets** | `pm path` + `pull` de `base.apk` → SHA-256 égal à `dist/` **et** à celui servi par la release |
| l'app fonctionne encore | `bash patch/test-selftest.sh --in-app` → `SELFTEST 18/18` |

Le seul geste humain est le « INSTALLER » du système — Android l'impose, l'app ne peut pas
l'éviter. Choisir l'URL, télécharger, et lancer l'installeur : tout est fait par l'app.

### Revalidé le 16/09/2026 sur la chaîne v1.0.0 → v1.0.1 (147 → 148)

Même protocole, conditions plus dures cette fois : **installation neuve** de la v1.0.0 (octets de
la release GitHub, pas un `install -r` qui aurait conservé la session), puis self-update vers la
v1.0.1 publiée.

- **Sans session Twitch, pas de vérification de mise à jour.** Le helper n'est construit qu'une
  fois l'utilisateur connecté (callbacks d'auth/RESUME) ; sur une installation fraîche, la
  connexion du compte fait partie du test. Diagnostic posé par observation `/proc/net/tcp` :
  aucune connexion vers `raw.githubusercontent.com` tant que la session est absente.
- **Le canal Beta a de nouveau muetté l'updater — cause racine trouvée.** L'appareil neuvement
  installé est reparti en Beta (voir piège 1 ci-dessous) : le fetch part bien (connexion TCP
  observée), le JSON est servi correctement (200 sur `master/update.json`, entrée 148 stable), et
  pourtant aucun dialogue — l'entrée stable est filtrée avant la comparaison. Bascule **Stable**
  via Réglages → Updates, comme au 15/09.
- **Parcours complet observé en 147** : cold start → `UpdateActivity` ouverte seule (« New update
  available! — Version: v1.0.1 (148) ») → « Install update » → téléchargement depuis la release →
  installeur système → « Application installée » → `versionCode=148 versionName=v1.0.1`,
  **session Twitch conservée** (22 chaînes suivies), self-test 18/18.
- **La comparaison corrigée est prouvée** (piège 2) : en 147, l'app propose exactement 148 — ni
  147 en boucle, ni rien ; une fois en 148, plus aucune proposition.
- **État final propre** : le build instrumenté utilisé pour le diagnostic a été remplacé par la
  v1.0.1 publiée (`install -r`) ; SHA-256 du `base.apk` installé = `469db927…` = release = `dist/`.

### Validé sur le vrai téléviseur du foyer (Freebox Pop, Android 10) : 153 → 154 (v1.0.7), le 19/09/2026 — self-update **spontané**, le cas « mises à jour rapprochées »

Le self-update s'est déclenché **tout seul au foyer** (aucun pilotage ADB de l'installeur) — la
meilleure condition d'observation possible, et précisément le scénario Horizon 1 : 153 installée
la veille (11:48), annonce 154 levée le jour même (12:37), mise à jour à 15:10.

- **parcours complet dans le tampon logcat de l'appareil** : `UpdateActivity` ouverte par l'app
  (15:09:47) → « Install update » pressé à la télécommande (15:09:52) → **première tentative
  rebondie** (voir leçon) → second `InstallStart` (15:10:03) → `InstallStaging` →
  `PackageInstallerActivity` → `InstallInstalling` → `InstallSuccess` (15:10:19) →
  `lastUpdateTime=2026-09-19 15:10:12`, app relancée directement en lecture
  (`PlayerActivity` au focus, filtre actif dès 15:10:32 — playlists nettoyées en production) ;
- **octets installés identifiés sur l'appareil** : `sha256sum` du `base.apk` installé
  (`/data/app/com.s0und.s0undtv-…/base.apk`) = `6b54d7c0…` = livrable local Windows = octets
  servis CI/GitHub — troisième self-update consécutif dont les octets installés sont prouvés
  identiques à toute la chaîne ;
- **self-test 28/28 sur les octets installés** : la ligne du démarrage auto a été perdue dans la
  rotation du tampon main (borne basse 15:10:22 — le flux de lecture fait tourner le journal),
  remplacée par la sonde `app_process` **directement sur le `base.apk` installé**
  (`CLASSPATH=/data/app/…/base.apk app_process … SelfTest`) → `SELFTEST 28/28 verifications,
  flux filtre : 328 octets` à 15:18 — preuve équivalente et plus forte : ce qui tourne au
  quotidien embarque le self-test complet vert ;
- **anti-boucle vérifiée** : aucune réouverture d'`UpdateActivity` après l'installation
  (154 = dernière annoncée) ;
- **leçon du jour — le « silence » de l'installeur a deux formes** : (a) la **bénigne**, observée
  ici : le premier appui est routé vers `DeleteStagedFileOnResult` (nettoyage du fichier staged
  précédent), qui rend la main à l'`UpdateActivity` sans rien installer — l'utilisateur voit
  « rien ne se passe » et doit **re-presser** (~9 s plus tard ici) ; le second appui passe quand
  le processus installeur est **frais** (né au boot de 11:39, première session à 15:09) ;
  (b) la **pathologique** (la veille, 152→153) : un processus installeur **stalé** (en cache
  depuis la session de la veille au soir) avale **toutes** les tentatives — seul un reboot
  assainit. Diagnostic discriminant : l'âge du processus (`ps -A -o PID,STIME,NAME | grep
  packageinstaller`) face au moment du boot.

### Acceptation des pages légales embarquées (v1.0.8 → v1.0.9, émulateur, le 19/09/2026)

Procédure d'acceptation d'une page embarquée (À propos / politique), utile à toute future page :

1. **Ouvrir la page À propos** : `AboutActivity` n'est **pas exportée** (`am start` direct →
   SecurityException) — passer par l'UI : tap sur « Settings » du dock latéral (ou D-pad),
   puis grille du panneau → « About » (se fier à l'attribut `selected` du dump
   `uiautomator`, pas aux bounds : la grille ne défile pas toujours) → `DPAD_CENTER`/tap ;
2. **La WebView d'À propos** : le contenu se défile au `input swipe` ; les liens ne sont
   **pas focusables au D-pad** (limite upstream du WebView TV) — la navigation utile est
   **TAB + ENTER** (`input keyevent 61` puis `66`) : le focus traverse le DOM, ENTER active ;
3. **Marqueurs de vérification** dans le dump : page À propos (en-tête Twouich, liens
   « Mentions légales » / « Politique de confidentialité » rendus), page légale (« Éditeur »,
   « Nature du logiciel », « Garantie »), politique (« En bref », « La vérité sur
   l'héritage », « Caméra et microphone »). ATTENTION en v1.0.8 : l'entrée « Privacy policy »
   du menu ouvrait encore la page upstream — corrigé en v1.0.9 (repointage
   `PrivacyPolicyActivity` vers l'asset local, cf. journal).

### Probe SelfTest 28/28 sur le vrai téléviseur (Freebox Pop, app installée 153/v1.0.6), le 19/09/2026

Le self-test à **28 vérifications** (table de vérité de l'updater en bytecode Dalvik, bloc 8 de
`SelfTest.smali`) est validé sur le vrai téléviseur **sans toucher à l'app installée** — sonde
`app_process` sur un push ADB, aucun `install`, aucune session d'installation :

- **candidat** : `dist/Twouich_v1.0.7.apk` (SHA-256 `6b54d7c0…` — les octets exacts servis en
  release v1.0.7), poussé sur `/data/local/tmp/twouich-selftest.apk` ;
- **sonde** : `CLASSPATH=/data/local/tmp/twouich-selftest.apk app_process /system/bin
  com.twouich.adblock.SelfTest` — exit 0, stdout muet (protocole connu : la sonde log en
  logcat, tag `Twouich`) ; capture par `logcat -v time -T "<date locale de l'appareil>"
  > /data/local/tmp/probe-154.log` lancée sur l'appareil pendant la sonde, puis filtrage ;
- **verdict** : `SELFTEST 28/28 verifications, flux filtre : 328 octets` +
  `playlist nettoyee 623 -> 328 octets, segments pub retires : 3` (le flux e2e est inclus dans
  les 28) — les 10 vérifications updater (dont « annonce en retard » → silence et fail-loud
  `i()`) passent en bytecode réel sur Android 10/Freebox, comme sur l'émulateur au 12:07 ;
- **état d'après** : app intacte en `versionCode=153 versionName=v1.0.6`, 0 processus
  `app_process` résiduel, 0 session d'installation, trace de sonde supprimée — la sonde ne
  déclenche pas le self-update 154 en attente (celui-ci n'arrive qu'à l'exécution de l'app).

### Validé sur le vrai téléviseur du foyer (Freebox Pop, Android 10) : 152 → 153 (v1.0.6), le 19/09/2026

Premier self-update à installer des octets **reproductibles inter-plateformes** (recette canonisée v1.0.6) — et une leçon d'exploitation sur l'installeur :

- **l'appareil était déjà en 152** (installée la veille au soir) — le franchissement du verrou
  153 est donc observé depuis 152, mêmes mécaniques que depuis 151 ;
- parcours complet observé : `UpdateActivity` (« New update available! — Version: v1.0.6 /
  Version code: 153 ») → « Install update » → `S0undTV_AutoUpdateSrv` :
  `releases/download/v1.0.6/Twouich_v1.0.6.apk` (téléchargement en ~1,4 s) →
  `PackageInstallerActivity` (« Voulez-vous mettre à jour cette application ? Vos données
  actuelles ne seront pas perdues. ») → installation → `versionCode=153 versionName=v1.0.6`,
  app relancée directement sur `FireTVMainActivity` ;
- **octets installés = octets servis = livrable local, à l'octet près** : `sha256sum` calculé
  **sur l'appareil** sur le `base.apk` installé + `pull` ADB relu localement → SHA-256
  `dadbe5ae…` identique au build local Windows, donc aux octets servis par la CI et par GitHub
  Releases — première fois que le SHA identifie à la fois le fichier publié, la recette et ce
  qui est réellement installé sur le téléviseur du foyer ;
- self-test embarqué **6/6** via `app_process` sur les octets installés — attention, la sonde
  log en logcat (tag `Twouich`), son stdout est vide : lire le journal (cf. § 0.1) ;
- **session Twitch conservée**, vérifiée par navigation ADB le jour même : rails authentifiés
  peuplés (« Followed (5) », « Followed Channels (22) » — compte identique aux validations
  précédentes), grille des chaînes suivies rendue avec noms/titres live/catégories réels et
  navigable au D-pad (le scroll révèle des chaînes hors écran), retour accueil propre ;
- **piège du jour — l'installeur peut se figer en silence** : un processus
  `com.google.android.packageinstaller` resté en cache depuis la veille (la session 151→152 de
  21:20) **avale toute nouvelle session sans écran, sans erreur, sans crash** — l'activité
  naît et meurt en < 100 ms (« no activity for token »), aucun `INSTALL_FAILED`, l'app reprend
  le focus comme si l'utilisateur avait annulé. **Un reboot de la Freebox assainit** (l'écran
  système apparaît alors normalement). Diagnostics : `ps -A | grep packageinstaller` (processus
  ancien ≠ frais, `starttime`), fenêtre logcat autour du `START` de l'installeur. Seconde
  leçon : le **focus D-pad** de l'écran système n'est pas garanti (un OK peut ne rien faire) —
  le tap ADB sur INSTALLER (coordonnées lues dans le dump `uiautomator`) est le filet de secours.

### Validé sur le vrai téléviseur du foyer (Freebox Pop, Android 10) : 150 → 151 (v1.0.4, APK signé par la CI), le 16/09/2026

Même protocole, et cette fois l'APK proposé n'a jamais été construit localement : c'est le
**build signé par la CI** au push du tag `v1.0.4` (SHA-256 `dcaa1efd…`) — premier self-update
à installer les octets produits par la chaîne tag → build signé → publication automatique :

- parcours complet : `UpdateActivity` ouverte seule (« New update available! — Version: v1.0.4 /
  Version code: 151 ») → « Install update » → `AutoUpdateSrv` : `releases/download/v1.0.4/`
  → `PackageInstallerActivity` (« Voulez-vous mettre à jour cette application ? » — l'écran
  « INSTALLER » système a été piloté par ADB) → `versionCode=151 versionName=v1.0.4` ;
- **octets installés = octets servis** (`pm path` + `pull` → SHA-256 `dcaa1efd…` = livrable CI) ;
- **session Twitch conservée** (« Followed Channels (22) »), self-test **18/18**, relance sans
  dialogue. Transport ADB instable pendant la session (TV passée hors réseau un temps) : les
  étapes courtes avec reconnexion ont suffi.

### Validé sur le vrai téléviseur du foyer (Freebox Pop, Android 10) : 149 → 150, le 16/09/2026

Même protocole sur matériel réel cette fois, et double preuve au passage :

- **la Freebox était en 149 (v1.0.2), installation fraîche de la veille** — donc démarrée en canal
  **Stable** grâce au correctif `b.a = false` : c'est ce canal qui lui a fait voir l'entrée stable
  de `update.json`. Le correctif v1.0.2 est donc prouvé **en production** : aucune bascule manuelle
  de canal n'a eu lieu, et le dialogue est arrivé au cold start suivant la publication ;
- parcours complet observé : `UpdateActivity` ouverte seule (« New update available! — Version:
  v1.0.3 / Version code: 150 ») → « Install update » → `S0undTV_AutoUpdateSrv` :
  `releases/download/v1.0.3/Twouich_v1.0.3.apk` (URL exacte du tag) → `PackageInstallerActivity`
  → « Application installée » → `versionCode=150 versionName=v1.0.3` ;
- **octets installés = livrable** (`pm path` + `pull` → SHA-256 `147562df…` = `dist/` = octets
  servis, cf. `check-release.sh`) ;
- **session Twitch conservée** (22 chaînes suivies affichées à l'accueil), self-test **18/18**,
  relance sans dialogue (`FireTVMainActivity` reste au premier plan).

### Deux pièges qui font échouer ce test sans rien casser

1. **Le canal de mise à jour.** `helpers/a.b()` filtre par canal *avant* de regarder la version
   (`pref_update_channel`). Sur le canal **Beta**, seule une entrée `ReleaseType: 1` est acceptée :
   une `update.json` qui ne publie qu'une entrée **stable** n'y produit **aucun dialogue**, sans
   aucune erreur. L'appareil du test était en Beta (cas normal d'une installation héritée de
   S0undTV : même paquet, donc même préférences) — deux lancements muets, puis dialogue immédiat
   après passage en Stable (Réglages → General settings → *Update channel*). **Avant de suspecter la
   publication, lire ce canal.**

   **Cause racine (16/09).** Le socle upstream est un build **beta** : le flag `MainApp.b.a = true`
   est gravé dans le smali d'origine, et `MainApp.p()` écrit `pref_update_channel = "1"` au premier
   lancement quand la préférence est absente. **Toute installation neuve de Twouich démarre donc en
   canal Beta** — ce n'est pas un réglage hérité, c'est l'état d'usine du paquet. **Corrigé depuis la
   v1.0.2 (149)** : `patch.py` (étape 3b) force `b.a = false`, `p()` n'écrit plus rien et le défaut
   de lecture de `g()` (« 0 » = Stable) s'applique. Vérifié sur les octets installés : le `base.apk`
   relu de l'appareil décode `a:Z` sans initialisateur (false) là où l'upstream `beta_144` décode
   `a:Z = true` (contrôle négatif) ; garde-fou ajouté à `test_smali_branches.py`. Les installations
   existantes gardent leur canal sauvegardé — pour elles, publier aussi une entrée `ReleaseType: 1`
   ou basculer le canal à la main reste la solution.
2. **La comparaison de version est fausse en amont.** `b()` compare la version publiée à un plancher
   figé (144), jamais à la version installée : l'app propose d'installer… la version qu'elle exécute
   déjà. Une fois en 146, elle redemande 146 au démarrage suivant. C'est un défaut d'origine ; il
   n'empêche pas le parcours ci-dessus, mais il rend le résultat bruyant. (**Corrigé depuis la
   v1.0.0** : la comparaison lit la version installée via `PackageManager.getPackageInfo()`.)

### Le piège d'ordre, à ne pas inverser

`update.json` doit être poussé **après** la création de la release : l'URL est construite avec le
`VersionName` publié, donc un `update.json` en avance annonce une mise à jour pour un asset qui
n'existe pas (404 silencieux côté app). `bash patch/check-release.sh` vérifie l'ensemble après coup,
y compris les **octets réellement servis** comparés au livrable local.

---

## 1. Brancher la machine

**Android TV / Fire TV** — activer le débogage : *Paramètres → À propos → Réseau* (ou taper 7 fois sur
*Build*), puis :

```bash
adb connect <ip-de-la-tv>:5555     # l'IP est dans Paramètres → Réseau
adb devices                        # doit afficher une ligne « ... device »
```

**BlueStacks** — *Paramètres → Avancé → Android Debug Bridge* (activer), le port est indiqué juste à
côté :

```bash
adb connect 127.0.0.1:5555
```

### ⚠️ Un seul binaire `adb`, et le bon transport

BlueStacks expose **deux** transports pour la même machine : `emulator-5554` et `127.0.0.1:5555`.
Le second accepte `push`/`install` mais ne rend **aucun verdict** `app_process` — le script
concluait « aucun verdict SELFTEST » alors que rien n'avait été testé. `patch/test-selftest.sh`
choisit maintenant `emulator-*` par défaut (et affiche les transports quand il y en a plusieurs).
En cas de doute : `--serial emulator-5554`.

### ⚠️ Un seul binaire `adb` à la fois

C'est le piège n°1, rencontré en vrai : BlueStacks embarque `HD-Adb.exe` (**1.0.36**) et les
platform-tools / scrcpy embarquent un **1.0.41**. Si les deux sont utilisés, chaque appel tue le
serveur de l'autre → le serveur redémarre **au milieu** d'une commande et `adb` répond
`error: closed`. L'installation reste alors à moitié faite.

Le script choisit un binaire et s'y tient. Pour le forcer explicitement :

```bash
ADB="/c/Users/<vous>/AppData/Local/ScrcpyGUI/scrcpy-bin/adb.exe" \
  bash patch/test-device.sh --install-only
adb kill-server          # une seule fois, puis on ne mélange plus les deux clients
```

`bash patch/test-device.sh --list` affiche l'appareil retenu, l'état brut, et le `adb` utilisé.

---

## 2. Lancer le test

```bash
cd /d/Codex/Twouich

bash patch/test-device.sh --list                        # qui est branché ?
bash patch/test-device.sh --install-only                # installe sans capturer
bash patch/test-device.sh --fresh                       # désinstalle d'abord (signature différente)
bash patch/test-device.sh --serial emulator-5554        # plusieurs appareils : choisir
bash patch/test-device.sh --connect 192.168.1.42:5555   # Android TV distante
bash patch/test-device.sh --no-install --duration 420   # capture seule, 7 min, sans Ctrl+C
```

| Option | Effet |
|---|---|
| `--fresh` | désinstalle avant (obligatoire la 1ʳᵉ fois : notre clé de signature ≠ celle de S0und) |
| `--install-only` | installe, vérifie la version, s'arrête |
| `--no-install` | capture seulement |
| `--serial <serial>` | appareil visé (nécessaire si plusieurs) |
| `--connect <host:port>` | connexion réseau (TV ou émulateur) |
| `--duration <s>` | capture minutée au lieu d'un `Ctrl+C` |
| `--analyze <fichier>` | analyse une capture déjà faite |
| `--apk <chemin>` | tester un autre APK |

Le script : installe `dist/Twouich_v1.0.0.apk`, vérifie que la version installée est bien
`v1.0.0` (et **avertit si ce n'est pas notre build**), vide le tampon `logcat`, puis
capture avec le filtre :

```
Twouich:V ExoPlayerImpl:W ExoPlayerImplInternal:W HlsMediaSource:W Loader:W MediaCodec:W MediaDrm:W AndroidRuntime:E *:S
```

Ensuite : **lancer un stream sur la TV**, laisser passer **au moins une coupure publicitaire
complète**, noter l'heure de la coupure, puis `Ctrl+C`.

Si `adb install` échoue en flux direct, le script bascule tout seul sur `push` + `pm install`
(même résultat, transport différent — c'est ce repli qui a fait passer l'installation sur BlueStacks).

### Observation en direct longue — capture détachée, navigation D-pad, sentinelle comprise

`test-device.sh` capture en **synchrone** (`Ctrl+C` ou `--duration`) : la session tient le terminal
et suppose que quelqu'un lance le direct à la main. Pour une **observation longue sans terminal
occupé** — typiquement prouver sur un même trafic réel que le filtre retire les pods *et* que la
sentinelle « marqueur pub inconnu » reste muette —, la séquence suivante fait tout en commandes
indépendantes. Recette éprouvée le 18/09/2026 (~13 min de direct : 459 nettoyages, 2539 segments
retirés, 0 alerte sentinelle — consigné en `AUDIT.md` § 4.4). Pour maximiser les chances de voir
un pod, choisir une chaîne à forte charge publicitaire (méthode radar de `AUDIT.md` § 4.4 —
désormais une commande : `python patch/radar_ads.py`, avec rejeu anti-fuite intégré).

> **Automatisation** : `bash patch/test-live.sh --duration 600` exécute les étapes 1, 2, 4 et 5
> (état, capture détachée surveillée avec relance en append, arrêt + verdict) — il ne reste à la main
> que l'étape 3 (la navigation) et l'observation. Les pièges ci-dessous expliquent *pourquoi* le
> script fait chaque chose. Options : `--serial`, `--connect`, `--list`, `--no-launch`, `--no-quit`,
> `--analyze <fichier>` (verdict seul).
>
> **Pièges mesurés le 11/12/2026** : le self-test compté comme pub et le verrou sécurisé qui bloque
> `PlayerActivity` sont détaillés après le tableau de la sentinelle, plus bas.
>
> **Ordre des étapes à l'usage** (leçon du 19/09, Freebox) : lancer le script **après** la
> navigation, pas avant — la fenêtre de 10 min s'est écoulée pendant que le focus D-pad de la
> grille « Followed Channels » était géré (dumps `uiautomator` en retard d'un cran sur le focus
> réel : naviguer cran par cran **avec dump isolé entre chaque**, viser l'étiquette, puis ouvrir).
> `--no-launch` est fait pour ça : capture fraîche pendant l'ouverture du direct, observation
> complète ensuite. Sur la Freebox, les boutons de la fiche chaîne se pressent au **D-pad**
> (UP → focus sur LIVE → OK) — l'injection tactile (`input tap`) y est sans effet.

**1. État** — un seul binaire `adb` pour toute la session (piège § 1 : BlueStacks → `HD-Adb.exe`),
transport `emulator-*` (le TCP ne rend pas les verdicts `app_process`), et la version installée :

```bash
export MSYS_NO_PATHCONV=1
ADB="/c/Program Files/BlueStacks_nxt/HD-Adb.exe"
"$ADB" connect 127.0.0.1:5555 && "$ADB" devices
"$ADB" -s emulator-5554 shell dumpsys package com.s0und.s0undtv | grep -E 'versionCode|versionName'
```

**2. Capture détachée** — même filtre que `test-device.sh`, plus `-v time` pour les horodatages.
Le `nohup … &` se lance **dans sa propre commande** : un `&` en fin de commande synchrone en bloque
la clôture, et il n'y a pas de mode arrière-plan d'agent. Rediriger stderr **dans le fichier** :
une ligne `adb: error: closed` explique une capture morte, au lieu de la laisser deviner.

```bash
L=work/device-test/logcat-live-$(date +%d-%m).txt
nohup "$ADB" -s emulator-5554 logcat -v time \
    Twouich:V ExoPlayerImpl:W ExoPlayerImplInternal:W HlsMediaSource:W Loader:W \
    MediaCodec:W MediaDrm:W AndroidRuntime:E *:S >> "$L" 2>&1 &
sleep 3 && wc -l "$L"        # la capture vit-elle ?
```

⚠️ **Une capture logcat peut mourir sans prévenir** (le 18/09 : morte à 15:37, la moitié de la
session perdue avant le constat). Vérifier à chaque fenêtre d'observation que `$L` grossit ; s'il
est figé, **relancer la même commande en append (`>>`)** — jamais un fichier neuf : le verdict doit
couvrir d'un seul tenant les deux fenêtres.

**3. Ouvrir un direct à la télécommande** — l'UI TV se pilote au **D-pad** : les libellés ne
répondent pas à `input tap`, seul compte l'élément **focusé**. Boucle : dumper, repérer le focus et
la cible, naviguer, re-dumper, valider. (Les deep-links `twitch://` n'existent pas dans l'app.)

```bash
"$ADB" -s emulator-5554 shell monkey -p com.s0und.s0undtv -c android.intent.category.LAUNCHER 1
sleep 6
"$ADB" -s emulator-5554 shell uiautomator dump /sdcard/ui.xml
"$ADB" -s emulator-5554 pull /sdcard/ui.xml work/device-test/ui-live.xml
grep -o '<node[^>]*focused="true"[^>]*>' work/device-test/ui-live.xml
grep -c 'Live Stream History' work/device-test/ui-live.xml
"$ADB" -s emulator-5554 shell input keyevent 23     # DPAD_CENTER sur l'entrée focusée
```

Naviguer (19 haut, 20 bas, 21 gauche, 22 droite, 23 valider) jusqu'à la carte de la chaîne, en
vérifiant **à chaque dump** que la carte est bien dans le conteneur focusé avant d'appuyer sur 23.

> Cette boucle est outillée (§ 8) : `bash patch/device-ui.sh nav "<texte de la carte>"` relit le focus
> après **chaque** déplacement (donc sans le retard d'un cran du dump) puis `bash patch/device-ui.sh
> press` active l'élément focalisé. Sur la Freebox **et** sur le téléphone, c'est le seul canal qui
> passe — vérifier au `probe` plutôt que de le supposer (§ 8.1).
Le direct est lancé quand :

```bash
"$ADB" -s emulator-5554 shell dumpsys activity activities | grep mResumedActivity   # → PlayerActivity
sleep 10 && grep -c 'playlist nettoyee' "$L"        # les nettoyages affluent
```

**4. Observer** — des fenêtres de quelques minutes (`sleep 240`), en re-vérifiant que `$L` grossit
(piège du point 2). La checklist de § 4 s'applique sur l'écran pendant ce temps.

**5. Arrêter et rendre le verdict** — tuer **le client logcat, pas le serveur adb** (tuer le
serveur casse tout adb pour la suite, piège § 1), sortir du direct, puis analyser :

```bash
powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { \$_.CommandLine -like '*logcat*' } | ForEach-Object { Stop-Process -Id \$_.ProcessId -Force }"
"$ADB" -s emulator-5554 shell input keyevent 4      # BACK : retour à l'accueil
bash patch/analyze_device_log.sh "$L"
```

Les compteurs de § 3 et le verdict de § 5 s'appliquent tels quels, plus deux lignes propres à la
sentinelle :

| Ligne du verdict | Lecture |
|---|---|
| `marqueurs pub inconnus : 0` | **la sentinelle est muette sur le vrai trafic** — l'objectif du test est atteint |
| `marqueurs pub inconnus : n > 0` | le verdict 🚨 s'affiche **en tête** avec la ligne HLS brute : ajouter la règle + un cas figé au miroir (`test_sanitizer.py`), cf. `AUDIT.md` § 4.2 |
| `Source error` ×n | attendu **en fin de pod uniquement**, chaque occurrence suivie de `Caused by: m3.l$d` = `PlaylistResetException` (resync de 2–4 s, `AUDIT.md` § 4.4) — toute autre cause passe en § 7 |
| `replis proxy → direct` | 0 attendu (proxy désactivé par défaut) |

### Pièges mesurés le 11/12/2026 — self-test compté comme pub, verrou sécurisé

Run de référence : `QOGQ694DEE5PLBGI` (Xiaomi 24095PCADG, Android 16), APK `v1.0.29`
(versionCode 176), `test-live.sh` sur **180 s**. La capture
`work/device-test/logcat-live-11-12.txt` fait **11 lignes** ; le script est sorti **0** et a rendu
son verdict lui-même.

**1. Le self-test n'est pas une pub.** Au lancement, l'app écrit ce bloc (ici PID 17330) :

```
12-11 00:25:01.494 I/Twouich (17330): self-test : rejeu des fixtures (pas un direct)
12-11 00:25:01.495 I/Twouich (17330): playlist nettoyee 623 -> 328 octets, segments pub retires : 3
12-11 00:25:01.495 I/Twouich (17330): SELFTEST 31/31 verifications, flux filtre : 328 octets
```

La fixture `623 -> 328 … 3` n'est **pas** une pub retirée sur un direct. Elle arrive ici **1 ms
après** le marqueur : un filtre qui exige le même horodatage la rate. **Avant le correctif**,
l'analyseur comptait toutes les lignes `playlist nettoyee` : la capture de 180 s (une fixture)
donnait `1 playlist / 3 segments` et `ANTI-PUB FONCTIONNEL`, et la capture de 23:59 (deux
self-tests) `2 / 6`. `test-live.sh` affichait alors un faux `🛑 retrait` à t+30 s.

Le filtre corrigé (dans `analyze_device_log.sh` et `test-live.sh`) exclut :

- la ligne `playlist nettoyee` qui partage l'horodatage **et** le PID du marqueur
  `self-test : rejeu des fixtures` (le PID est lu par expression : `( 9064)` ou `(13627)`) ;
- la fixture connue `playlist nettoyee 623 -> 328 octets, segments pub retires : 3`, même si le
  marqueur est absent ou décalé.

Résultat du run : `0 nettoyages, 0 retraits` à chaque contrôle de t+30 s à t+180 s, aucun
`🛑 retrait`, verdict final `0 playlist / 0 retrait / 0 erreur` → `❓ AUCUNE playlist nettoyée`.
`test-device.sh --analyze` sur la même capture donne les mêmes chiffres. `test_analyzer.sh` couvre
les cas (self-test seul, PID à 5 chiffres, fixture orpheline, décalage de 1 ms) : **20/20**.

Rejeu :

```bash
bash patch/test-live.sh --serial QOGQ694DEE5PLBGI --duration 180
bash patch/test-device.sh --analyze work/device-test/logcat-live-11-12.txt
```

Le fichier `logcat-live-<jj-mm>.txt` est complété en append si un run du même jour existe ; pour un
verdict propre, partir d'un fichier vide ou d'un autre jour.

Ne pas rejouer le diagnostic si une ligne `623 -> 328 … 3` apparaît : c'est la fixture du
self-test, pas une pub.

**2. Le verrou sécurisé bloque PlayerActivity.** Le run de 180 s n'a pas fait de deep link : le
script a lancé l'app (`SELFTEST 31/31`, PID 17330), puis l'étape 3/5 s'est arrêtée là. Lors des
essais deep link de la session précédente (capture `logcat-live-10-12.txt`, PIDs 9064/13417/13627),
avec `secure=true`, `deviceLocked=1` et `mCurrentFocus=NotificationShade`, un lien
`s0undtv://stream` ouvrait bien `PlayerActivity`, mais il restait `mVisibleRequested=false
mVisible=false` et recevait `onStop()` ; l'app loguait `lecture maintenue (ecran eteint ou bureau)`,
sans aucune ligne `playlist nettoyee`. `uiautomator` affichait `élément focusé : (aucun)` et
`« Live Stream History » non visible`.

L'étape 3/5 va jusqu'au lancement de l'app, mais la **navigation manuelle vers un direct** est
bloquée, l'écran de verrouillage couvrant l'app. Le script ne plante pas : il observe 0 playlist,
puis rend `❓ AUCUNE playlist nettoyée` et sort 0. Ce n'est ni un filtre cassé ni un mauvais APK.

Ne pas essayer de forcer : `wm dismiss-keyguard`, le swipe, MENU et `FLAG_SHOW_WHEN_LOCKED` ne
déverrouillent pas un verrou sécurisé (mesuré). Seul le déverrouillage par l'utilisateur (PIN,
schéma, empreinte ou mot de passe) le fait ; ne pas désactiver le verrou. Pour une preuve anti-pub
réelle : déverrouiller, ouvrir un direct, puis :

```bash
bash patch/test-live.sh --serial QOGQ694DEE5PLBGI --no-launch --duration 600
```

600 s (10 min) ; 900 s si la chaîne sert peu de coupures. Sans `--no-launch`, le script lance
l'app et laisse la fenêtre pour naviguer.

Les lignes `MediaCodec` de la capture (ici PID 24639) ne sont pas du trafic Twouich : l'analyseur
ne les compte ni comme playlists ni comme erreurs de lecture.

---

## 3. Ce que la capture doit montrer

L'app trace elle-même chaque playlist nettoyée :

```
09-15 09:40:12.345 I/Twouich ( 3120): playlist nettoyee 8412 -> 7103 octets, segments pub retires : 3
```

| Signal | Signification |
|---|---|
| `playlist nettoyee …` | le filtre est bien dans le chemin du lecteur (toutes les playlists passent par lui) |
| `segments pub retires : 0` | playlist de contenu normal — **c'est le cas attendu la plupart du temps** |
| `segments pub retires : n > 0` | **coupure publicitaire détectée et retirée** au moment de la coupure |
| `proxy indisponible : repli sur la requete directe` | le mode proxy (si activé) a échoué et le repli a fonctionné |

> Une ligne `playlist nettoyee 623 -> 328 … 3` au démarrage est la fixture du self-test :
> voir les pièges mesurés du 11/12/2026 (§ 2).

---

## 4. Checklist pendant la coupure publicitaire

À cocher au moment exact où la coupure devrait survenir :

- [ ] **Aucune pub n'apparaît** (ni vidéo publicitaire, ni bandeau « Publicité »).
- [ ] **Aucun écran noir prolongé** (< 2 s), pas de gel d'image.
- [ ] **Aucun compteur** « l'annonce se termine dans … ».
- [ ] le **son reste synchronisé** avec l'image juste après la coupure.
- [ ] la lecture **reprend le direct** (pas de retour en arrière, pas de saut dans la VOD).
- [ ] dans la capture : une ligne `segments pub retires : n` avec `n > 0` à l'heure de la coupure.
- [ ] dans la capture : aucune erreur `Discontinuity`, `BehindLiveWindow`, `ParserException`.

---

## 5. Lire le verdict

```bash
bash patch/analyze_device_log.sh work/device-test/logcat-<date>.txt
```

Le script affiche le nombre de playlists nettoyées, le total de segments publicitaires retirés, les
horodatages des retraits, les replis proxy et les erreurs de lecture, puis conclut :

| Conclusion | Suite à donner |
|---|---|
| ✅ **ANTI-PUB FONCTIONNEL** | rien à faire ; archiver la capture |
| ✅ **CONTENU TRAVERSÉ SANS POD** (0 retrait, 0 erreur, sentinelle muette) | cas bénin : le contenu passe par le filtre et aucune pub n'a été servie pendant la capture — pour voir des retraits, cibler une chaîne à forte charge (radar multi-chaînes, `AUDIT.md` § 4.4) |
| ⚠️ **FILTRE ACTIF, RIEN RETIRÉ + erreurs de lecture** | cas suspect : commencer par les erreurs (§ 7) ; si elles révèlent un format non reconnu, suivre `AUDIT.md` § 4.2 (constante `stitched-ad` de `PlaylistSanitizer`) — la sentinelle (🚨) reste le premier signal d'un format renommé |
| ⚠️ **pubs retirées mais erreurs de lecture** | garder la capture : les erreurs indiquent quel tag doit être conservé/ajouté |
| ❓ **aucune playlist nettoyée** | l'APK installé n'est pas le nôtre, la capture a démarré avant le lancement du stream, ou le téléphone est verrouillé : `PlayerActivity` n'est jamais visible (voir § 2, pièges du 11/12/2026) |

---

## 6. Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| `error: closed` sur presque toutes les commandes | deux `adb` en conflit, ou `adbd` bloqué après un transfert interrompu | `ADB=<un seul binaire>` ; `adb kill-server` ; **ne jamais** tuer `adb install` par un `timeout` court (le script n'en met aucun) |
| `device` listé mais `offline` / `unauthorized` | invite non acceptée, ou transport fantôme | accepter le message sur l'écran de la TV ; sinon `adb disconnect` puis `adb connect` |
| appareil listé **deux fois** | transport TCP + transport console | `--serial` pour en choisir un, `adb disconnect` l'autre |
| `INSTALL_FAILED_UPDATE_INCOMPATIBLE` | l'app officielle S0undTV est installée | `--fresh` (les deux signatures ne cohabitent pas) |
| `INSTALL_FAILED_VERSION_DOWNGRADE` | version installée plus récente | `--fresh` |
| capture vide ou seulement le self-test, 0 playlist | app pas encore lancée, mauvaise build, ou téléphone verrouillé (`PlayerActivity` invisible) | `adb logcat -c` puis relancer la lecture ; vérifier `versionName` ; déverrouiller (voir § 2, pièges du 11/12/2026) |
| `push`/`pm install` introuvable alors que l'APK existe | Git Bash réécrit `/data/local/tmp/…` en chemin Windows | le script force déjà `MSYS_NO_PATHCONV=1` ; à la main : `MSYS_NO_PATHCONV=1 adb push … /data/local/tmp/…` |
| émulateur figé après un échec | `adbd` de BlueStacks bloqué | *Paramètres → Avancé → ADB* hors/marche, ou redémarrer l'instance |

---

## 7. Ce qu'il faut me renvoyer pour que je corrige

1. la sortie complète de `analyze_device_log.sh` ;
2. la capture brute (`work/device-test/logcat-*.txt`) ou au moins :
   ```bash
   grep -E 'Twouich|Discontinuity|Exception|BehindLiveWindow' work/device-test/logcat-*.txt | head -40
   ```
3. l'heure approximative de la coupure, pour recouper avec les horodatages.

Avec ces trois éléments, un ajustement des règles se fait sans appareil : le miroir Python des règles
(`patch/tests/test_sanitizer.py`) permet de rejouer une playlist fautive en local avant de reconstruire
l'APK.

---

## 8. Piloter l'interface à la main — focus et D-pad (`patch/device-ui.sh`)

*Comment ouvrir un direct, se déplacer dans l'interface et vérifier qu'une action a réellement agi,
quand l'injection tactile ne passe pas. Mesuré le 21/09/2026 sur trois appareils.*

L'étape 3 du § 2 se fait aujourd'hui à la main, par une boucle `dump → repérer le focus → naviguer →
re-dumper`, dont le principal défaut est connu : `uiautomator` a **un cran de retard** sur le focus
réel. `patch/device-ui.sh` exécute cette boucle, mais en relisant le focus **après chaque
déplacement** — ce qui supprime le piège au lieu de le documenter.

### 8.0 En une minute

```bash
export ADB="/d/android-sdk/platform-tools/adb.exe"     # un seul binaire adb (règle du § 1)
bash patch/device-ui.sh --list                         # appareils utilisables
bash patch/device-ui.sh probe                          # quel canal agit sur CET appareil ?
bash patch/device-ui.sh launch                         # lance l'app et relève le focus
bash patch/device-ui.sh nav "<texte du bouton>" && bash patch/device-ui.sh press
bash patch/device-ui.sh step "<écran avant>" "nav:<cible>+press" "<écran après>"   # § 8.7
```

Si `probe` conclut `tactile=oui` (le cas de l'émulateur), `bash patch/device-ui.sh tap <x> <y>` suffit
et le D-pad ne sert plus que pour les éléments hors champ. S'il conclut `tactile=non touches=oui`
(le cas de la Freebox et du téléphone), **tout passe par `nav` + `press`**.

### 8.1 Le fait à connaître : le canal dépend de l'appareil, pas d'Android

Un même `adb shell input tap` **agit** sur un appareil et **ne fait rien** sur un autre :

| Appareil | `input tap` | `input keyevent` |
|---|---|---|
| Freebox Pop (Android 10) — boutons de la fiche chaîne (19/09) | **absorbé** | agit |
| Téléphone HyperOS / MIUI | **absorbé** | agit |
| Émulateur BlueStacks (21/09) | **agit** | agit |

Sur les appareils où il est absorbé, l'événement est pourtant bien injecté côté système :

```
D InputManager: injectMotionEvent: … {action=ACTION_DOWN, x[0]=318.0, y[0]=2530.0, …}
W MIUIInput: Input motion event injection from package: null action ACTION_DOWN
```

…mais l'application n'y réagit **jamais** : ni sur un bouton, ni au milieu de l'écran, ni même sur
`BACK`. Les touches, elles, arrivent au `ViewRootImpl` de l'application :

```
I MIUIInput: [KeyEvent] ViewRootImpl windowName '…LoginActivity',
             KeyEvent { action=ACTION_DOWN, keyCode=KEYCODE_DPAD_DOWN, … }
```

**Règle qui en découle** : ne jamais supposer le canal. Le mesurer — c'est le rôle de `probe`, et
c'est ce qui évite de conclure à tort « l'app est figée » ou « l'écran est inatteignable » (le piège
qui a coûté une session entière sur le projet voisin, cf. § 8.6).

### 8.2 La méthode : le focus, puis le D-pad

`uiautomator dump` produit l'arbre d'accessibilité — la même vision qu'un outil d'assistance. Il dit
qui a le focus, qui est cliquable, et où (`bounds`). C'est la source de vérité de toute la méthode :

```bash
bash patch/device-ui.sh focus          # élément focalisé + classe + bornes
bash patch/device-ui.sh texts          # tous les textes de l'écran
export UI_KEY=20                       # 20 bas, 19 haut, 21 gauche, 22 droite (défaut : 20)
bash patch/device-ui.sh nav "Suivre"   # déplace le focus jusqu'à cet élément
bash patch/device-ui.sh press          # DPAD_CENTER (23) — l'équivalent du clic
```

| Touche | Code | Usage |
|---|---|---|
| DPAD_UP / DOWN / LEFT / RIGHT | 19 / 20 / 21 / 22 | déplacer le focus |
| DPAD_CENTER | 23 | activer (équivalent du clic) |
| ENTER | 66 | activer, variante clavier |
| BACK / HOME | 4 / 3 | navigation système (`bash patch/device-ui.sh key 4`) |

Quand la grille se déplace dans un autre sens que le D-pad par défaut, `UI_KEY=22` (droite) est
souvent le bon axe : c'est un paramètre, pas une reconstruction à faire dans le terminal.

### 8.3 Vérifier qu'une action a réellement agi

Aucune des deux méthodes ci-dessous n'est fiable seule ; ensemble, elles le sont.

- **Signature d'écran textuelle (préférée)** : relever l'ensemble des textes de l'arbre, agir,
  relever de nouveau, comparer. C'est ce que fait `tap`, et ce que fait `probe` pour trancher entre
  les deux canaux. Objectif, portable, indépendant du rendu.
- **Capture d'écran (secondaire)** : utile à l'œil humain, à **ne pas** utiliser comme signal de test.
  Sur BlueStacks, `screencap` a écrit un fichier **vide sur l'appareil lui-même** (0 octet — ce n'est
  pas la copie qui échoue) ; un hash vide (`d41d8cd98f…` est le md5 de la chaîne vide) ressemble alors
  exactement à « l'écran n'a pas changé ».

C'est ce qui distingue « l'action n'a pas été prise en compte » de « l'action a été prise en compte
mais a échoué » — deux diagnostics opposés qu'un même silence recouvre.

### 8.4 Les pièges, chacun vérifié à ses dépens

| Piège | Symptôme | Correctif |
|---|---|---|
| **MSYS réécrit les chemins** | `uiautomator dump` réussit mais l'arbre est **vide** : `/sdcard/…` devient `C:/Program Files/Git/sdcard/…` | `MSYS_NO_PATHCONV=1` (déjà forcé par le script, comme `test-device.sh`) |
| **MSYS ne convertit pas les variables d'environnement** | un chemin MSYS passé à un outil natif Windows n'est pas résolu (rencontré en écrivant le test hors appareil) | le convertir explicitement (`cygpath -w`), ou `cd` puis passer un nom simple |
| **Bornes séparées par des virgules** | coordonnées absurdes, sans message d'erreur : `[174,60][237,120]` donnait `(60,120)` | lire `^\[x1,y1\]\[x2,y2\]$` — et non `cut -dx`, qui vaut pour `wm size` (`1220x2712`) |
| **Une seule cible testée** | faux négatif : `tactile=non` alors que le tap marche, parce que le premier élément cliquable était inerte | essayer 2-3 cibles distinctes avant de conclure (`probe` le fait) |
| **Taper le centre de l'écran** | « aucun effet » sur tout écran dont le milieu est vide | viser le centre d'un élément **cliquable** de l'arbre |
| **Conclure « l'app est figée »** | `BACK` sans effet + aucun tap pris en compte | c'est le tactile qui est absorbé : les touches passent |
| **Croire qu'un `focused="true"` suffit** | l'activation par `23` peut être ignorée si l'élément est recouvert | vérifier le changement d'écran (§ 8.3) après chaque activation |
| **Un dump par anticipation** | on navigue « un cran de trop » : l'arbre est en retard sur le focus réel | relire le focus **après** chaque déplacement (ce que fait `nav`) |

### 8.5 Transposer à un nouvel appareil

1. `bash patch/device-ui.sh probe` sur un écran contenant au moins un bouton.
2. `tactile=oui touches=oui` → tap direct, D-pad en secours.
3. `tactile=non touches=oui` → **D-pad uniquement** : `nav` puis `press`.
4. `tactile=non touches=non` → l'appareil n'accepte aucune injection : lire l'état par `texts`, et
   confier l'action à un humain.
5. `?` → écran sans élément cliquable **ou** sans élément focusable : refaire le probe sur un écran
   plus riche avant de conclure. C'est le cas fréquent après un `tap` qui a ouvert une WebView
   (l'écran de connexion, par exemple) : `probe` n'y a plus de focus à déplacer.

### 8.6 Provenance, et ce que la méthode a coûté

La recette vient du projet voisin (`TwitchDroid`), où une session avait conclu que l'écran de
connexion Google était **inatteignable** — parce qu'elle essayait de cliquer, sur un appareil qui
absorbait le tactile. Le bouton était vivant ; il a suffi de `nav` + `press` pour l'activer et pour
faire apparaître la vraie réponse du service, qui n'avait rien à voir avec le bouton.

**Le piège à retenir** : confondre « je n'ai pas pu cliquer » et « le bouton ne fait rien » mène à de
fausses conclusions sur le code — ici, à accuser le filtre anti-pub ou l'updater d'un défaut qui
n'existait pas. C'est pour cette raison que l'outil *mesure* le canal au lieu de le supposer.

**Acceptation du 21/09/2026 (BlueStacks, `127.0.0.1:5555`)** : `probe` → `tactile=oui`, `launch`,
`focus`, `texts`, `nav` et `find` ont rendu l'état réel de l'écran. L'app Twouich n'était pas
installée sur cette instance ; l'acceptation a été faite sur l'écran d'une autre application patchée,
ce qui suffit pour juger le canal et la navigation (c'est l'appareil qui décide, pas l'app).

**Vérification hors appareil** — `bash patch/tests/test_device_ui.sh` (61 vérifications) : un double
d'`adb` rejoue l'accueil TV puis le lecteur, et contrôle les *décisions* de l'outil — que `probe`
distingue bien les deux canaux, que `nav` échoue proprement sur une cible inatteignable, que les
bornes sont lues à la virgule près, et qu'une capture vide est attribuée à l'appareil et non à la
copie. Les deux causes d'échec ci-dessus (§ 8.4, lignes 1 et 2) ont été trouvées par ce test, pas par
une lecture attentive — et il a aussi attrapé une **faute d'implémentation** que la lecture ne voyait
pas : un `local IFS=+` posé pour découper les actions restait actif dans `cmd_nav`, où il transformait
le `for i in $(seq 1 $UI_MAX)` en une seule itération (la nouvelle ligne n'étant plus un séparateur),
donc en un `nav` qui échouait après un unique déplacement.

### 8.7 Scripter une recette : `step`, une vérification par ligne

`step` réunit les trois éléments d'une vérification — **l'écran attendu, l'action, l'écran obtenu** —
dans une seule commande, et sort en 1 si l'un des trois ne colle pas. C'est ce qui permet de scripter
une recette de bout en bout dans un bête fichier bash.

```bash
bash patch/device-ui.sh step "<texte présent au départ>" "<actions>" "<texte attendu après>"
```

Les actions sont des verbes séparés par `+`, chacun `verbe[:argument]` :

| Action | Effet |
|---|---|
| `nav:<texte>` | amener le focus sur cet élément (relu après chaque déplacement) |
| `press` | activer l'élément focalisé (DPAD_CENTER) |
| `key:<code>` | touche brute — `4` = BACK, `61` = TAB, `66` = ENTER |
| `tap:<x>,<y>` | tap par coordonnées (repli D-pad signalé s'il est absorbé) |
| `launch` | lancer l'app |
| `wait:<s>` | attendre avant la suite (décimales acceptées) |

Exemple **réellement joué** le 21/09/2026 sur l'émulateur (Clips → accueil, au BACK) :

```
$ bash patch/device-ui.sh step "Les commentaires sont ici" "key:4" "Accueil"
▶ « Les commentaires sont ici » → [key:4] → « Accueil »
  avant  : ✓ « Les commentaires sont ici » présent
  action : key:4 → ✓ touche 4 envoyée
  delta  : +[Accueil, Activité, Bytell2, CabriDIY] −[Ajouter un commentaire, Les commentaires sont ici !, …]
  après  : ✓ « Accueil » présent
✓ ÉTAPE CONFORME (10 s)
```

La ligne `delta` n'est pas décorative : elle donne la **preuve** du changement (les textes gagnés et
perdus), là où deux captures se contenteraient de dire « ça a l'air différent ». C'est la même
exigence que la signature d'écran du § 8.3, appliquée à l'étape entière.

Une recette, dès lors, s'écrit ainsi — chaque étape repart de l'état où la précédente a laissé
l'appareil, et `set -e` interrompt au premier écart :

```bash
#!/bin/bash
set -e
export ADB=/chemin/vers/adb
D="bash patch/device-ui.sh"
$D launch
$D step "Accueil"            "nav:<carte d'une chaîne>+press" "<texte du lecteur>"
$D step "<texte du lecteur>" "nav:<menu>+press+wait:3"        "À propos"
$D step "À propos"           "key:61+key:66"                 "En bref"     # TAB puis ENTER : les liens d'une WebView ne sont pas focusables au D-pad
$D step "En bref"            "key:4"                         "À propos"
```

Trois précautions, chacune payée :

- **Le libellé attendu doit être absent au départ.** Sinon l'étape passerait sans rien prouver ;
  `step` le signale (`⚠ la sortie attendue est DÉJÀ présente avant l'action`) et le dit au lieu de
  rendre un succès trompeur. Mesuré : la pastille du compteur anti-pub reste dans l'arbre sur
  plusieurs écrans, elle ne peut donc pas servir à prouver « on a ouvert le lecteur ».
- **`nav` ne cible qu'un texte.** Un élément sans `text` — le conteneur de rangée d'une grille
  Leanback, un `FrameLayout` de barre d'onglets — est **injoignable par nom** : le cible par
  `clickables` + `tap`, ou par une touche. Sur l'accueil d'une vraie app, le seul nœud focalisable
  était un `FrameLayout` sans texte.
- **Aucun élément focalisé au départ → mauvais axe, ou écran qui ne focalise rien.** `nav` le
  diagnostique au bout de **trois** crans ; sans cela il brûlait 30 crans de D-pad pendant 87 s sur un
  direct en cours avant de rendre le même verdict, sans la cause. Essayer `UI_KEY=19|21|22` : une
  grille se parcourt dans l'axe de ses rangées, pas toujours verticalement.

### 8.8 Lire l'arbre des vues réellement appliqué — `dumpsys activity top`

`uiautomator dump` ne dit pas tout : il **omet les vues `GONE`** et il arrive qu'il
escamote une vue entièrement recouverte par une voisine. Deux conséquences vécues le
21/09/2026 : un chat masqué et un chat **absent** se ressemblaient trait pour trait, et
un bouton déclaré mort (introuvable dans le dump) était en fait présent, simplement
sous le bouton d'incrustation. L'arbre du framework, lui, ne cache rien :

```bash
ADB=/chemin/vers/adb ; S=127.0.0.1:5555
"$ADB" -s $S shell "dumpsys activity top" > etat.txt
grep -E "app:id/(ExoPlayer|ChatRecycleView|SendMessageWindow|twouich_phone_chat|twouich_phone_pip)\}" etat.txt
```

Lecture d'une ligne :

```
com.s0und.s0undtv.chat.ChatRecyclerView{b99dd8 VFED..... ........ 0,405-720,1280 #7f0b0023 app:id/ChatRecycleView}
                                          └─ drapeaux                    └─ bornes        └─ identifiant résolu
```

- **drapeaux** : `V` visible, `I` invisible, `G` *gone* (`GFED.....` = `GONE`) ;
- **bornes** : `x1,y1-x2,y2` — c'est la géométrie **après** disposition, donc la preuve
  qu'une disposition a réellement été appliquée (et pas seulement appelée) ;
- **identifiant** : `#7f0b0023 app:id/ChatRecycleView` — le nom résolu, celui que
  `Resources.getIdentifier` doit trouver (un nom nu qui n'apparaît pas ici n'existera pas
  au moment de l'exécution).

**Ce que l'outil a tranché, et qu'aucun `uiautomator dump` ne pouvait dire** : un repli du
chat qui donnait l'écran entier à la vidéo (`[0,0][720,1280]`) au lieu de garder le 16:9,
un chat `GONE` là où la disposition empilée le voulait visible — donc une disposition
téléphone qui ne s'appliquait plus du tout. La cause était un garde à polarité inversée
(`if-nez` au lieu de `if-eqz`), silencieux par construction.

### 8.9 Recette d'acceptation du chat repliable (téléphone ou émulateur < 600 dp)

Six vérifications, chacune avec sa preuve dans l'arbre des vues (§ 8.8) : l'état empilé,
le repli, le dépli, la reprise d'activité, la **mémoire du repli** à la fermeture de
l'application (5) et celle de l'état affiché (6) — plus l'incrustation, qui demande un
appareil API ≥ 26.

**En une commande** — `patch/test-chat-toggle.sh` enchaîne les six points seul :
installation optionnelle, départ à froid, taps relevés dans l'arbre (jamais de coordonnées en
dur, la recette marche donc sur n'importe quel appareil), assertion sur les bornes, et sortie
en **1 au premier écart** avec les valeurs mesurées.

```bash
ADB=/chemin/adb SERIAL=192.168.1.51:5555 bash patch/test-chat-toggle.sh
ADB=… SERIAL=… bash patch/test-chat-toggle.sh --apk dist/Twouich_v1.0.9.apk --channel ddg
```

Il se rejoue **hors appareil** sur les arbres capturés le 21/09/2026
(`patch/tests/fixtures/chat-toggle/`, un fichier par état) : la logique d'assertion est ainsi
vérifiable sans téléphone.

```bash
TREE_DIR=patch/tests/fixtures/chat-toggle bash patch/test-chat-toggle.sh   # → exit 0
```

Les points 5 et 6 sont ceux de la **mémoire de l'état** (21/09/2026) : le chat est replié (5)
puis déplié (6), l'application est **tuée** (`am force-stop`) entre les deux, et l'état doit
revenir au lancement suivant — avec un **pid neuf** (sinon c'est la reprise d'activité qui est
mesurée, pas la préférence) et la trace `chat restaure masque` / `chat restaure affiche`. Le
script rend aussi l'état de départ déterministe : si la préférence restitue un chat replié au
départ à froid, il le déplie avant de mesurer le point 1.

Et la preuve qu'il mord vraiment : un arbre faux **doit** faire sortir en 1. Rejoué le
21/09/2026 avec l'arbre d'avant le correctif de géométrie (`work/etat1.txt`, chat étiré
jusqu'au bas de l'écran) :

```
verdict : ÉCART — [1. empilé] le chat ne s'arrête pas au-dessus de la saisie
          (bas du chat 1280, haut de la saisie 1168)
```

et avec le bouton d'incrustation déplacé sur le bouton du chat :

```
verdict : ÉCART — [1. empilé] le bouton du chat (552,12-624,84) recouvre le bouton d'incrustation (…)
```

La séquence à la main, quand on veut comprendre plutôt que valider :

```bash
S=127.0.0.1:5555                       # ou l'IP du téléphone
"$ADB" -s $S install -r dist/Twouich_v1.0.9.apk
"$ADB" -s $S shell "am start -a android.intent.action.VIEW -d 's0undtv://stream/ddg'"
sleep 12 ; "$ADB" -s $S shell "dumpsys activity top" > e1.txt      # 1. empilé
"$ADB" -s $S shell "input tap 588 48"
sleep 3  ; "$ADB" -s $S shell "dumpsys activity top" > e2.txt      # 2. replié
"$ADB" -s $S shell "input tap 588 48"
sleep 3  ; "$ADB" -s $S shell "dumpsys activity top" > e3.txt      # 3. déplié
"$ADB" -s $S shell "input keyevent 3" ; sleep 3
"$ADB" -s $S shell "am start -a android.intent.action.VIEW -d 's0undtv://stream/ddg'"
sleep 8  ; "$ADB" -s $S shell "dumpsys activity top" > e4.txt      # 4. reprise
# 5. mémoire du repli : fermer l'application, la rouvrir, l'état doit revenir
"$ADB" -s $S shell "am force-stop com.s0und.s0undtv" ; sleep 2
"$ADB" -s $S shell "am start -a android.intent.action.VIEW -d 's0undtv://stream/ddg'"
sleep 12 ; "$ADB" -s $S shell "dumpsys activity top" > e5.txt      # 5. replié restitué
"$ADB" -s $S shell "input tap 588 48" ; sleep 3
"$ADB" -s $S shell "am force-stop com.s0und.s0undtv" ; sleep 2
"$ADB" -s $S shell "am start -a android.intent.action.VIEW -d 's0undtv://stream/ddg'"
sleep 12 ; "$ADB" -s $S shell "dumpsys activity top" > e6.txt      # 6. affiché restitué
"$ADB" -s $S shell "logcat -d -s Twouich:I" | grep -E "chat restaure"
```

Mesures obtenues sur l'émulateur (720×1280, 240 dpi = 480 dp), le 21/09/2026 :

| Étape | Vidéo | Chat | Saisie | Bouton chat |
|---|---|---|---|---|
| 1. empilé | `[0,0][720,405]` | `0,405-720,1168` **V** | `0,1168-720,1280` **V** | `552,12-624,84` **V** |
| 2. replié | `[0,0][720,1280]` | `0,405-720,1168` **G** | `0,1168-720,1280` **G** | `552,12-624,84` **V** |
| 3. déplié | `[0,0][720,405]` | `0,405-720,1168` **V** | `0,1168-720,1280` **V** | `552,12-624,84` **V** |
| 4. reprise (replié au départ) | `[0,0][720,1280]` | **G** | **G** | `552,12-624,84` **V** |
| 5. persisté replié (fermé puis relancé) | `[0,0][720,1280]` | **G** | **G** | `552,12-624,84` **V** |
| 6. persisté affiché (fermé puis relancé) | `[0,0][720,405]` | `0,405-720,1168` **V** | `0,1168-720,1280` **V** | `552,12-624,84` **V** |

Cinq invariants à vérifier sur chaque ligne : **le bouton ne bouge jamais** (mêmes bornes
dans les quatre états — il doit rester hors du rectangle `636,12-708,84` du bouton
d'incrustation), **la vidéo prend l'écran au repli** (`720,1280`, pas un 16:9 qui laisse un
tiers noir), **la reprise ne ressuscite pas le chat** replié, et **le chat s'arrête au-dessus
de la barre de saisie** : le bas du chat (`1168`) doit être le haut de la saisie, jamais le
bas de l'écran — sinon la barre cache les derniers messages (défaut corrigé le 21/09/2026,
il était ancré au bas du parent et s'étirait sous la saisie), et **la mémoire de l'état** :
l'état (replié ou affiché) survit à la fermeture de l'application, un pid neuf le prouve.

**Piège vérifié à ses dépens** : ne pas borner le chat par la règle 2 (`AU-DESSUS de la
saisie`). La saisie porte déjà `addRule(2, chat)` — elle est au-dessus du chat — donc la
règle inverse ferme le cycle et `RelativeLayout` refuse de mesurer :
`IllegalStateException: Circular dependencies cannot exist in RelativeLayout`, plantage de
`PlayerActivity` à la première passe de disposition. La réserve se fait par une **marge
basse** sur le chat, prise dans le même registre que la hauteur de la saisie (`0x70`), pour
que les deux valeurs ne puissent pas diverger. Le plantage n'est visible ni dans
`uiautomator dump` ni dans les traces du filtre : seule la mesure des bornes (§ 8.8) ou la
ligne `FATAL EXCEPTION` du `logcat` le montrent.

Cinquième vérification, l'incrustation : `input tap 672 48` (bouton PiP) puis
`dumpsys activity activities | grep mode=pinned` — la fenêtre doit être en 16:9
(`mBounds=Rect(403, 1091 - 696, 1256)` sur cet écran, soit 293×165) et `logcat` doit porter
`picture-in-picture : video plein cadre, chat et saisie masques`, puis, au retour,
`picture-in-picture : disposition empilee restauree`.

#### La mémoire de l'état du chat (21/09/2026) — un garde inversé, et un arbre réutilisé

Le repli/affichage du chat survit désormais à la fermeture de l'application. Le contrat :
le couple **fichier `twouich` / clé `chat_hidden`** (écrit par `twouichChatApply`, relu par
`twouichChatRestore`), relu **une fois par instance** — le champ `twouichChatRestored` garde
l'entrée, donc un retour depuis le fond ne relit pas la préférence et ne réécrit rien.

Deux pièges ont été payés pour arriver là :

1. **Le rappel de focus n'est pas un point d'entrée de démarrage fiable.** La relecture y
   avait été accrochée (`onWindowFocusChanged`) — sur BlueStacks/API 33 elle ne s'exécutait
   jamais : la préférence n'était donc relue **nulle part** et le chat replié se rouvrait à
   chaque lancement. La relecture est maintenant posée sur **`onResume`** (journalisé par
   l'app elle-même, et qui précède la première image), le rappel de focus restant un second
   point d'entrée inoffensif. La géométrie empilée vient des `DisplayMetrics`, jamais d'une
   vue mesurée : l'appeler avant la première passe de disposition est sûr.
2. **Le garde de relecture était inversé, et silencieux.** Le corps de `twouichChatRestore`
   commençait par `if-eqz v0, :restore_done` — « si rien n'a encore été relu, sors tout de
   suite » : sur un processus neuf le champ est faux, la méthode sortait à la première
   instruction, **sans journal**. C'est une sonde qui a tranché : une trace inconditionnelle
   placée en tête de la méthode a montré `restauration du chat : entree` à l'écran sans la
   trace d'état qui suit — la sortie était donc le garde, pas l'appel. Corrigé en `if-nez`,
   verrouillé par un contrôle de `patch.py` (polarité + présence de l'appel dans le corps de
   `onResume`), et réparé sur les arbres déjà patchés. **Règle à retenir** : une méthode à
   garde silencieux se dépanne par une sonde qui journalise **avant** le garde — les bornes
   de vues, elles, ne disent pas si le code est passé.

Et un piège d'outillage, qui a coûté le plus de temps : **`patch/build.sh` réutilise
`work/decoded`** (seul un bump de version le fait redésassembler). Un changement de *gabarit*
(une méthode ajoutée à `CHAT_METHODS`, une garde corrigée) ne s'applique donc pas à un arbre
déjà patché : le build repart de l'ancien texte et **livre l'ancien comportement sans un mot**.
Deux builds consécutifs ont ainsi embarqué un lecteur sans sonde avant qu'on pense à
supprimer l'arbre. `patch.py` estampille désormais l'arbre à côté (`work/decoded.twouich-greffes`,
jamais dedans : apktool empaquette les fichiers inconnus dans l'APK) avec l'empreinte des
gabarits de greffe, et **échoue bruyamment** si elle ne correspond plus. La règle reste :
après avoir touché `patch.py`, `rm -rf work/decoded` avant de builder.
### 8.10 Mode téléphone : portrait empilé, paysage côte à côte (21/09)

Deux défauts d'UI ont été vus sur le téléphone (captures du 21/09) : en portrait, une
**barre d'info stream** occupait le bas de l'écran (avatar, pseudo, titre, spectateurs,
qualité) ; en paysage, le lecteur restait dans la disposition TV — vidéo 16:9 **centrée**
avec des bandes noires de chaque côté et le chat en surimpression à gauche.

Ce que `twouichPhoneStackedLayout` fait désormais (téléphone seulement — la garde
`smallestScreenWidthDp < 600` laisse les TV intactes, `layout-sw600dp/` inchangé) :

1. **BottomBar masquée** : la vue `@id/BottomBar` (c'est elle qui porte toute l'info
   stream) passe en `GONE`.
2. **Portrait** (hauteur ≥ largeur) : vidéo 16:9 pleine largeur en haut, chat dessous sur
   toute la largeur, saisie collée en bas.
3. **Paysage** (largeur > hauteur) : vidéo à **gauche** sur toute la hauteur, **sans bande
   noire** (largeur visée = `hauteur × 16/9`, plafond de sûreté à 85 % de la largeur),
   chat à **droite** du haut jusqu'au-dessus de la saisie, saisie en bas à droite.

Bornes relevées (Xiaomi 1220×2712 @520 dpi, `dumpsys activity top`) :

| État | Vidéo | Chat | Saisie | BottomBar |
|---|---|---|---|---|
| portrait | `0,0-1220,686` | `0,686-1220,2600` | `0,2600-1220,2712` | **GONE** |
| paysage (`wm size 2712x1220`) | `0,0-2168,1220` | `2168,0-2712,1108` | `2168,1108-2712,1220` | **GONE** |
| portrait, chat replié | `0,0-1220,2712` | GONE | GONE | **GONE** |

2168/1220 = 1,777 : la vidéo est exactement en 16:9 sur toute la hauteur — aucune bande.

**Deux pièges payés le 21/09**, tous deux invisibles hors appareil :

- **VerifyError par écrasement de registre.** Le masquage du BottomBar stockait la vue
  dans `v2`, qui portait déjà l'**id du chat** (entier) réutilisé plus bas par la
  disposition portrait. La vérification Dalvik a rejeté **toute la classe**
  (`java.lang.VerifyError: [0xF4] register v2 has type Reference: android.view.View but
  expected Integer`) et l'ouverture d'un direct plantait l'application. Règle : dans
  `twouichPhoneStackedLayout`, `v1..v6` portent des **identifiants et des vues** ; n'écrire
  que dans `v0` et `v7..v11`, réaffectés plus loin.
- **Rotation logicielle ignorée.** `settings put system user_rotation 1` et
  `cmd window user-rotation lock 1` ne font **pas** tourner l'affichage sur ce MIUI
  (`dumpsys display` reste à `mCurrentOrientation=0`). Pour mesurer le paysage sans
  retourner l'appareil : `wm size 2712x1220` (puis `wm size reset; wm density reset`),
  ce qui suffit à faire basculer la branche `largeur > hauteur`.


### 8.11 Lecteur téléphone v1.0.12 (159) : quatre mesures, deux échecs datés (21/09)

Mesures faites sur le Xiaomi 1220×2712 (Android 16 / HyperOS V816), **v1.0.12 (159)** installée,
direct ouvert, écran allumé. L'arbre des vues est lu par `uiautomator dump` (§ 8.8), les insets par
`dumpsys window -a`. Référence de lecture avant chaque test : **2 soutirages de playlist en 20 s**
(`Twouich : playlist nettoyee …`) — si cette ligne ne tombe pas, rien ne joue et la mesure est vide.

| Point | Mesure | Verdict |
|---|---|---|
| Barre de saisie au-dessus du clavier | barre `y 2600→2712` ; clavier `InsetSource id=3 type=ime frame=[0,1687][1220,2712]` | **échec** (21/09) — la barre est 913 px **sous** la première touche. **Corrigé en v1.0.23, mesuré au pixel : § 8.26.** |
| Bouton de chat à côté du PiP | un seul `ImageButton` dans la zone vidéo (`twouich_phone_pip`) ; **zéro** vue `twouich_phone_chat` | conforme |
| Page « Application info » | `v1.0.12`, code `159`, branche `Twouich (fork de S0undTV)`, date `2026.09.21` | 4 champs sur 5 — `Build variant: standalone` reste |
| Lecture écran éteint | lecture poursuivie ~10 s, puis `UnknownHostException (no network)` | **échec** |

Bornes de référence du lecteur (portrait, écran allumé) : vidéo `[0,0][1220,686]` (1220/686 = 1,778,
16:9 exact), `SendMessageWindow` `[0,2600][1220,2712]`.

**Clavier — la recette de mesure (deux commandes, rien à interpréter à l'œil)** :

```bash
adb -s $S shell 'dumpsys window -a' | grep -A2 'type=ime'   # InsetSource type=ime frame=[0,1687][1220,2712]
adb -s $S shell 'uiautomator dump /sdcard/u.xml >/dev/null; cat /sdcard/u.xml' | grep SendMessageWindow
```

Le cadre du clavier est dans l'**état des insets** (`InsetSource type=ime`), pas dans la fenêtre
`InputMethod` : celle-ci mesure tout l'écran moins la barre d'état et ne dit pas où commencent les
touches. Comparer les deux lignes suffit à trancher.

**Pourquoi `adjustResize` ne suffit pas.** La fenêtre du lecteur déclare bien `sim={adjust=resize}`
(c'est le correctif posé en 159) mais son cadre ne bouge pas : `frame=[0,0][1220,2712]` clavier ouvert.
Elle demande l'`ime` dans ses insets (`Requested non-default-visibility types: … ime`), c'est-à-dire
qu'elle est en **edge-to-edge** : le gestionnaire de fenêtres ne la redimensionne plus et l'inset doit
être consommé par l'application. Le correctif est donc dans le code (écouteur d'insets décalant le chat
et la saisie de la hauteur du clavier, ou mode non edge-to-edge en téléphone seulement), pas au
manifeste.

**Veille — la chaîne complète, mesurée.** Écran éteint par `input keyevent KEYCODE_POWER`,
`mWakefulness=Dozing` tenu 48 s, `pid` vivant :

```
21:36:05.656 AS.AudioService: AudioHardening background playback would be muted for com.s0und.s0undtv (10267), level: partial
21:36:05.663 InetDiagMessage: Destroyed live tcp sockets for uids={10267} in 18ms
21:36:11.810 ExoPlayerImplInternal: Playback error
21:36:11.810 ExoPlayerImplInternal:   UnknownHostException (no network)
```

L'audio a **continué ~10 s** (statistiques `AudioTrackImpl` à 25 s puis 30 s de lecture, décodeurs
vidéo et audio actifs), puis le système a **détruit les sockets TCP** de l'app passée en arrière-plan
et **annoncé sa mise en sourdine** ; le tampon vidé, le lecteur échoue sur une erreur réseau et se
libère lui-même. Ce n'est pas le garde `onStop` de la 159 qui a lâché : la marque
`ecran eteint : lecture maintenue` n'apparaît pas parce que **rien n'a rien libéré** — l'activité
n'était pas encore arrêtée quand le lecteur est mort.

Ce que la mesure **écarte**, pour ne pas chercher au mauvais endroit :

- le réseau de l'appareil **tient** : Wi-Fi `freebox_carebears` connecté et validé pendant la veille,
  `ping` IP **et** résolution DNS réussis écran éteint (`wifi_sleep_policy=2`) ;
- aucune restriction de données : `dumpsys netpolicy` → `Restrict background: false`, et aucune appop
  visant l'app (`cmd appops get com.s0und.s0undtv`) ;
- la cause est **structurelle** : `dumpsys activity services com.s0und.s0undtv` → *(nothing)*. L'app ne
  lance **aucun service de premier plan** et `dumpsys media_session` ne la connaît pas. Une app qui
  joue sans service de premier plan `mediaPlayback` reste une app d'arrière-plan : Android 14+ (et
  HyperOS plus tôt) lui coupe les sockets et la met en sourdine. Les verrous d'éveil seuls garderaient
  le processeur, pas le statut de l'app.

**Pièges d'ADB rencontrés, à ne pas repayer** :

- `am start -n …/.activities.SettingsActivity` → `SecurityException: not exported` : les écrans de
  réglages ne s'ouvrent qu'**en naviguant dans l'app** (accueil → « Reglages » → la ligne visée).
- Dans le lecteur, le **premier** `KEYCODE_BACK` est consommé par les contrôles à l'écran : il en faut
  deux pour revenir à l'accueil.
- Éteindre l'écran **reverrouille** le téléphone : chaque mesure de veille coûte un déverrouillage
  manuel, et le lecteur doit être **au premier plan** (sinon l'arrière-plan fausse la mesure — un
  premier essai a été invalidé pour cette raison).

### 8.12 Mode TV : la régression du 21/09, et sa réparation mesurée sur la Freebox

**Le défaut.** L'amont ne livre **qu'une configuration** de ses layouts (`res/layout/activity_player.xml`
et `activity_main.xml` — vérifié à l'aapt2 sur `beta_144.apk` : une seule entrée, aucune variante). Un
téléviseur qui ne déclare pas `sw600dp` gonfle donc `layout/`. Or la Freebox Pop déclare exactement :

```
mCurrentConfig={... ldltr sw540dp w960dp h540dp 320dpi lrg long land television -touch ...}
```

1920×1080 en 320 dpi = **540 dp** : `layout-sw600dp/` ne s'applique jamais. Le mode téléphone avait
transformé `layout/` en layout téléphone (vidéo et chat empilés, barre de navigation tactile) en ne
copiant l'original que dans `layout-sw600dp/`, et ses gardes smali ne lisaient que le seuil de dp
(`< 600`), que 540 dp satisfait. Trois conséquences sur la TV : **barre de navigation téléphone** à
l'accueil (ids `twouich_phone_nav_*` relevés par `uiautomator dump`), **panneau latéral Leanback
replié** (`MainFragment`), et **géométrie téléphone** dans le lecteur.

**La réparation.** Une seule source de vérité, `twouichTvInterface()Z` : mode TV **déclaré par le
système** (`uiMode & UI_MODE_TYPE_MASK == UI_MODE_TYPE_TELEVISION`) ou écran large (≥ 600 dp). Les
quatre gardes du lecteur et l'état du panneau Leanback l'appellent, et un invariant refuse une
écriture du smali lecteur qui laisserait un second seuil de dp (toute écriture passe par
`write_player()`). Côté ressources, les layouts TV sont **versionnés** (`patch/res-tv/`, capture de
l'amont) et posés dans `layout-television/` **et** `layout-sw600dp/` : « television » l'emporte sur
`layout/`, et une TV 4K (960 dp) garde la variante sw600dp, de contenu identique.

Mesures après réparation, Freebox en v1.0.14 (**premier build**, SHA `476aeb1a…` — voir § 8.14 : les
 gardes de ce build étaient retournées, d'où deux lignes corrigées depuis) :

| Ce qui était cassé | Mesure après réparation |
|---|---|
| accueil, barre téléphone | **aucun** id `twouich_phone_*` ; `browse_headers_dock`, `main_browse_fragment`, `row_content` présents |
| lecteur | `interface : TV (mode systeme ou ecran large)` dans logcat ; `StyledPlayerView 0,0-1920,1080`, `ChatRecycleView 1470,540-1920,1080` — **la géométrie téléphone paysage** (1632/968) mesurée d'abord avait été prise pour celle de l'amont : c'était l'empilement téléphone appliqué sur la TV par la garde inversée (§ 8.14) |
| panneau Leanback | **restait replié** (`browse_headers_root` en `GONE`) : la quatrième garde était, elle aussi, inversée |

**Deux pièges payés, tous deux mesurés.**

- **Registre du garde** : écrire le résultat dans `v0` écrasait le `Resources` que
  `twouichPhoneStackedLayout` lit plus loin (`getDisplayMetrics`). Le vérificateur d'ART rejette
  alors **toute la classe** — `VerifyError: tried to get class from non-reference register v0
  (type=Boolean)` — et le lecteur plante à l'ouverture. Le résultat s'écrit donc dans `v2`, et un
  contrôle de `test_smali_branches.py` interdit `move-result v0` dans le bloc du garde.
- **Corps d'une méthode déjà injectée** : corriger le gabarit d'une méthode déjà présente dans
  l'arbre de travail ne suffit pas — le test de présence porte sur le **nom**, donc rien n'est
  réécrit, et deux builds de suite donnent le **même SHA** alors que le gabarit a changé. Une
  réparation remplace désormais le corps entier de `twouichTvInterface`, comme les autres
  réparations du dépôt.

**Le piège d'interprétation, celui qui a failli faire conclure à tort** : la géométrie relevée avant
la trace (1632/288/968/112) *ressemble* aux nombres du mode téléphone en paysage (plafond à 85 %,
hauteur de saisie lue sur la vue). Sans la trace `interface : TV`, on concluait que la garde échouait,
alors que les deux arrangements dérivent des mêmes dimensions d'écran. **Une trace explicite vaut
mieux qu'une ressemblance.**

### 8.13 Veille : ce que le service de premier plan règle, et ce qui reste (21/09, soir)

Mesuré sur le Xiaomi 1220×2712 (Android 16 / HyperOS V816), direct ouvert, v1.0.14 :

- **Acquis** — le service `PlayerKeepAlive` est en premier plan `mediaPlayback`
  (`isForeground=true`, `types=0x00000002`), sa notification vit sur le canal `twouich_lecture`, la
  MediaSession est enregistrée (`Media button session is com.s0und.s0undtv/Twouich/74`), et les
  lignes qui avaient tué le flux (`AudioHardening background playback would be muted`,
  `InetDiagMessage: Destroyed live tcp sockets for uids={10267}`) **ne visent plus l'app** : elles
  ne concernent que d'autres uid pendant la veille.
- **Reste** — la lecture meurt quand même ~10 s après l'extinction : `dumpsys power` ne montre
  **aucun verrou** de l'app (`Wake Locks: size=1`, seulement `dream:doze`) et les soutirages de
  playlist s'arrêtent. Le service protège donc l'app des restrictions d'arrière-plan, mais le **CPU
  part en veille** faute de `PARTIAL_WAKE_LOCK` tenu (`twouich:lecture`).

Lecture de contrôle, deux commandes :

```bash
# le verrou est-il tenu ?
adb -s <serie> shell "dumpsys power | sed -n '/Wake Locks/,/Suspend Blockers/p'"
# la lecture continue-t-elle ? (compter avant/apres l'extinction)
adb -s <serie> shell "logcat -c"; adb -s <serie> shell "input keyevent 26"; sleep 120
adb -s <serie> shell "logcat -d | grep -c 'segments pub retires'"
```

### 8.14 Mode TV : trois gardes à polarité inversée, et ce que la mesure a montré (22/09)

Le build `476aeb1a…` (v1.0.14, celui qui était installé sur la Freebox le 22/09 au matin) réparait
deux des trois symptômes — mais **pour une mauvaise raison**, et la mesure de la veille l'a montré.

**Ce que les gardes « mode TV d'abord » faisaient réellement.** Elles testaient

```smali
    iget v1, v0, ...->uiMode:I
    and-int/lit8 v1, v1, 0xf
    const/4 v2, 0x4
    if-ne v1, v2, :cond_twouich_tv_headers     # <- saute quand le type N'EST PAS la television
```

`if-ne` saute quand le type **diffère** de `TELEVISION` — donc vers la branche TV. Sur un
téléviseur, le test ne saute pas : c'est le seuil de dp qui décide, et une Freebox à 540 dp tombait
dans la branche **téléphone**. Sur un téléphone, le test saute vers la branche **TV**. La réponse
était juste sur la Freebox **par accident**, et fausse partout ailleurs. La correction est `if-eq`
(type **égal** à `TELEVISION`) : le seuil de dp saute vers la même destination au-delà de 600 dp, et
le repli est le téléphone.

**Comment on l'a vu, et pas en relisant le code :**

```bash
adb -s <serie> shell "logcat -d | grep Twouich | tail"
#   I/Twouich : veille : service de premier plan actif (mediaPlayback)   <- SUR LE TELEVISEUR
#   I/Twouich : interface : TV (mode systeme ou ecran large)             <- la trace disait TV
```

La trace disait TV (donc `twouichTvInterface` renvoyait bien 1) pendant que le **service réservé au
téléphone** démarrait : deux lecteurs de la même intention se contredisaient. `dumpsys activity
services` donnait le service en premier plan, notification comprise — sur un téléviseur.

**Ce que la même session a corrigé dans les lectures de mesure :** la géométrie relevée d'abord
(`StyledPlayerView 0,0-1632,1080`, chat `1632,0-1920,968`) avait été prise pour celle de l'amont.
C'est en fait la **disposition téléphone paysage** (largeur = hauteur × 16/9, plafonnée à 85 %), donc
l'empilement téléphone appliqué sur la TV. La géométrie de l'amont, elle, est visible dans
`patch/res-tv/activity_player.xml` : `ExoPlayer` en `match_parent` (plein écran) et le chat en
**225 dp** flottant en bas à droite. Une géométrie qui « ressemble » à la nôtre ne prouve pas qui a
écrit la disposition : la trace, elle, dit lequel des deux chemins a tourné — et ici les deux ont
tourné en même temps, ce qui est précisément le défaut.

**Mesures du build corrigé** (`68a72bc4…`, installé par `install -r`, self-test embarqué **28/28**
sur les octets installés) :

| Ce qu'on cherchait | Mesure | Verdict |
|---|---|---|
| trace du mode | `I/Twouich : interface : TV (mode systeme ou ecran large)` | ✅ |
| service de premier plan sur TV | `dumpsys activity services` → *(nothing)*, aucune ligne `veille :` | ✅ la TV est laissée intacte |
| accueil : barre téléphone | aucun id `twouich_phone_*` dans `uiautomator dump` | ✅ |
| accueil : panneau Leanback | `browse_headers_root 0,0-540,1080` **visible**, `browse_headers` (VerticalGridView) `0,0-524,1080`, dock déployé à 640 px après deux GAUCHE ; entrées réelles à l'écran (`Settings`, `About`, `Changelog`, `VOD History`…) | ✅ la colonne est revenue |
| lecteur : géométrie | `StyledPlayerView 0,0-1920,1080` (plein écran, comme l'amont), `ChatRecycleView 1470,540-1920,1080` (= 225 dp, la boîte de chat de l'amont), `ChatRecycleView2` en `G` | ✅ géométrie de l'amont |
| filtre | `playlist nettoyee 14297 -> 14297 octets, segments pub retires : 0` toutes les ~2 s, 0 erreur de lecture | ✅ |

**Ce qui reste non mesuré sur ce build** : le chemin **téléphone** (aucun appareil connecté au
moment de la session — pas d'émulateur, le Xiaomi hors ADB). La logique est vérifiable à la main
(`if-eq` non pris → test de dp → 540 dp < 600 → retour 0, le code téléphone s'exécute), et c'est
justement la branche que la polarité inversée cassait : à rejouer sur le téléphone avant de
considérer l'interface terminée (`patch/test-chat-toggle.sh`, § 8.9).

**Leçon.** Un verrou de test écrit à partir du code qu'on vient d'écrire ne prouve rien : les deux
verrous de `test_smali_branches.py` ajoutés le 21/09 exigeaient `if-ne v2, v3, :twouich_tv_by_mode`
— la forme fautive. Ils sont alignés sur `if-eq` depuis, avec la raison écrite à côté.


### 8.15 La table de vérité de l'updater se relit **dans le livrable**, et se prouve mordante (22/09)

La table de vérité de la mise à jour automatique existe en trois exemplaires :
`patch/tests/test_update_check.py`, le bloc 8 de `SelfTest.smali`, et `UpdateHelper.b()V`. Les deux
premiers avaient dérivé du troisième sans que rien ne le dise — ils étaient **d'accord entre eux**,
donc verts, et le self-test affichait `28/28` sur l'écart. C'est la réextraction du graphe depuis
l'APK **livré** qui a tranché.

**Relire le comparateur dans les octets publiés** (aucune installation) :

```bash
# L'APK qui portait la mesure (v1.0.15) n'existe plus — ni en local, ni sur une
# release. Le ménage du 24/10 a aussi retiré l'arbre décodé de cette vérification :
# on relit les octets publiés courants (même branche b()V) et l'arbre se recrée
# dans work/verify/upd.
curl -sSL -o /tmp/twouich-publie.apk\
  https://github.com/Endymi0n74/Twouich/releases/download/v1.0.24/Twouich_v1.0.24.apk
java -jar tools/apktool-3.0.3.jar d -f -r -o work/verify/upd /tmp/twouich-publie.apk
sed -n '/^\.method b()V/,/^\.end method/p' \
  work/verify/upd/smali_classes2/com/s0und/s0undtv/helpers/a.smali
```

Ce qu'on y lit (et ce que les miroirs ne disaient pas) : la branche Beta charge l'entrée **stable**
(`this.b`) puis rend la main si elle est nulle (`if-eqz v0, :cond_5`), charge l'entrée **beta**
(`this.c`) puis rend la main si elle est nulle (`if-nez v2, :cond_1` + `goto :goto_0`) — **les deux
entrées sont exigées**. `UpdateHelper.e(List)` les remplit ainsi : `ReleaseType: 0` → `b`,
`ReleaseType: 1` → `c`. Le canal ne choisit donc pas *quelle* entrée lire, mais dans quel ordre.

**Conséquence produit à retenir** : `update.json` ne publie qu'une entrée stable, donc une
installation restée en canal **Beta** n'ouvre **aucun** dialogue — pas de message, pas d'erreur, rien
dans logcat. C'est le comportement voulu (nos installations neuves démarrent en Stable depuis le
correctif `b.a = false` de la v1.0.2), mais il faut le savoir avant de conclure qu'une annonce
« ne marche pas ».

**Prouver la mordance des nouvelles vérifications, sans se contenter du vert :**

```bash
# Scripts d'ATELIER (work/ n'est pas versionné — la recette est ce qui compte,
# et elle tient en deux gestes : remettre l'ancienne condition, reconstruire).
python work/mordance_beta.py                 # miroir Python + gardes de l'arbre décodé (4 mutations)
python work/mutate_selftest_beta.py --mutate # remet le pick() de HEAD dans patch/smali
bash patch/build.sh
ADB=/c/Users/<vous>/AppData/Local/ScrcpyGUI/scrcpy-bin/adb.exe \
  bash patch/test-selftest.sh --serial 192.168.1.24:5555
#   attendu sur le mutant  : SELFTEST ECHEC 29/31  (les deux cas de précondition en KO)
python work/mutate_selftest_beta.py --restore
bash patch/build.sh                           # sha identique à avant la mutation
bash patch/test-selftest.sh --serial 192.168.1.24:5555
#   attendu                : SELFTEST 31/31 verifications, flux filtre : 328 octets
ADB=... adb -s 192.168.1.24:5555 shell rm -f /data/local/tmp/twouich-selftest.apk
```

Mesures du 22/09 sur la Freebox Pop (`da219e21…`, sonde `app_process`, rien installé) :

| Contrôle | Mesure | Verdict |
|---|---|---|
| self-test sur les octets du candidat | `SELFTEST 31/31 verifications, flux filtre : 328 octets` | ✅ |
| self-test sur le mutant (ancien `pick()`) | `SELFTEST ECHEC 29/31`, **exactement** `aucune entree beta -> silence` et `aucune entree stable -> silence` en KO | ✅ les nouvelles vérifications mordent |
| retour à la version corrigée | `dist/` retrouve `da219e21…` (rebuild après restauration) | ✅ build reproductible |

**Leçon.** Trois exemplaires d'une même logique qui se citent l'un l'autre forment un **consensus**,
pas une preuve : c'est le fichier livré qui fait autorité. Quand un modèle est dupliqué dans un test
et dans le bytecode, il faut un contrôle qui lit **le bytecode**, et une mutation qui montre que ce
contrôle mord — sinon le vert ne dit que l'accord des miroirs entre eux.

### 8.16 HyperOS : ce que le téléphone refuse, et comment travailler avec (05/10/2026)

Trois refus rencontrés le 05/10 sur le Xiaomi 24095PCADG (HyperOS V816, Android 16). Aucun n'est
contournable depuis `adb` : ils sont payés par un réglage ou par une action humaine.

| Symptôme exact | Cause réelle | Contournement |
|---|---|---|
| `INSTALL_FAILED_USER_RESTRICTED: Install canceled by user`, session marquée en échec en ~26 ms pendant que `com.miui.global.packageinstaller.activity.RiskDialogActivity` est créée puis annulée seule | **« Installation via USB » désactivée** dans les options pour les développeurs | la réactiver sur le téléphone ; en attendant, `adb push` vers `/sdcard/Download/` puis installation manuelle depuis Fichiers. Aucun réglage shell ne débloque : `settings put global adb_install_need_confirm 0` a été essayé sans effet (la clé n'existe pas sur cette build) |
| `INSTALL_FAILED_VERSION_DOWNGRADE` **même avec** `adb install -r -d` (mesuré sur **ce** Xiaomi) ; `--downgrade` est inconnu de `pm install` ; `pm install --user 10` échoue aussi | le `versionCode` est une propriété **globale** du paquet (un utilisateur secondaire ne crée pas de version distincte) ; et le refus du `-d` est une propriété de **la build de l'appareil**, pas une règle d'Android — note sous la table | sur **cet** appareil : désinstaller puis installer l'APK de test — **ça efface les données de l'app** (session Twitch), donc prévenir avant. Ailleurs, essayer **d'abord** `adb install -r -d` : sur les images qui l'autorisent il passe, sans toucher aux données (note ci-dessous, Route A) |
| l'appareil est passé de la 150 à la 164 publiée en ~80 s pendant un test, sans que personne ne l'ait demandé | le parcours d'updater télécharge **et installe** seul après « Install update » | lire `dumpsys package com.s0und.s0undtv \| grep lastUpdateTime` **avant** d'attribuer un crash au build testé — et `pm path` + `pull` pour vérifier les octets réellement installés |

> **Note du 06/10 : le refus du `-d` n'est pas une règle d'Android, c'est une propriété de la build.**
> Sur BlueStacks (API 33, `ro.debuggable=1` / `ro.secure=0`, mesurés), `adb install -r -d`
> **réussit avec un APK de release non debuggable** : rejeu 168 → 167 avec
> `dist/Twouich_v1.0.20.apk` → `Success`, `versionCode=167`, `lastUpdateTime=13:55:19`,
> `firstInstallTime` **inchangé** (2026-10-05 14:13:09) — session Twitch **intacte** à 167
> (`Followed (3)`, `Deconnexion`, pas de `Login to use`), puis remontée 167 → 168 par
> l'updater (14:02:17, `firstInstallTime` toujours inchangé, `base.apk` relu =
> `162e460a…` = asset publié). La Route A du § 8.20 est corrigée en conséquence. Le refus
> mesuré le 05/10 vaut pour ce Xiaomi de production, pas pour l'image BlueStacks.

Deux corollaires de méthode :

- **`dumpsys package` ne montre ni `foregroundServiceType` ni l'historique des versions.** Les
  permissions accordées (`FOREGROUND_SERVICE_DATA_SYNC: granted=true`) prouvent que le manifeste est
  parsé ; seul le **démarrage réel** du service prouve que la plateforme accepte le type. Un
  `adb shell am start-foreground-service` ne sert à rien ici : le service n'est pas exporté
  (`Permission Denial … not exported from uid`), il faut passer par l'UI.
- **L'écran verrouillé bloque tout.** Avec le keyguard actif, `uiautomator dump` renvoie l'arbre du
  systemui, `mCurrentFocus` reste `NotificationShade` et aucun `input tap` n'atteint l'app. Le
  parcours se fait après `KEYCODE_WAKEUP` + `wm dismiss-keyguard` sur un appareil sans verrouillage
  sûr ; sinon, c'est une action humaine.

### 8.17 BlueStacks : valider le téléphone et la branche TV sans le téléphone (05/10/2026)

Le Xiaomi étant débranché, la v1.0.18 a été validée sur **BlueStacks** (`127.0.0.1:5555`,
Android 13 / API 33, x86_64). Ce n'est pas un téléphone : c'est le moyen de faire deux mesures
que la Freebox (injoignable ce jour-là) ne permettait pas.

**Connexion au doigt.** 720×1280 en 240 dpi = 480 dp, donc branche téléphone :

```bash
adb connect 127.0.0.1:5555            # le port de BlueStacks est le 5555
adb -s 127.0.0.1:5555 install -r dist/Twouich_v1.0.18.apk
adb -s 127.0.0.1:5555 shell am start -n com.s0und.s0undtv/.activities.FireTVMainActivity
adb -s 127.0.0.1:5555 shell uiautomator dump /sdcard/ui.xml
adb -s 127.0.0.1:5555 exec-out cat /sdcard/ui.xml > ui.xml   # pull échoue selon les chemins
adb -s 127.0.0.1:5555 shell input tap 436 86
adb -s 127.0.0.1:5555 shell dumpsys activity activities | grep topResumedActivity
```

| Mesure | Valeur lue | Ce qu'elle prouve |
|---|---|---|
| `title_text` | `clickable=true`, `text="Login to use the app"`, `[237,41][636,131]` | le bandeau est bien le bouton (sinon `clickable=false`) |
| `topResumedActivity` après tap | `com.s0und.s0undtv/.activities.LoginActivity` | le tap ouvre le **vrai** OAuth Twitch, pas `AltLoginV2Activity` |
| couleurs de l'écran | `#451093`, `#54239B`, `#18181B` | la page Twitch est rendue ; le thème de l'app serait `#130c1f`/`#7c22e8` |
| logcat | `SELFTEST 31/31`, aucun `FATAL`, aucun `net::ERR` | rien ne casse, le réseau du WebView fonctionne |

Aucune connexion Twitch n'a été tentée : pas de compte dans l'environnement de test.

**Branche TV, sans Freebox.** `wm size 1920x1080` + `wm density 240` donne 1080/1,5 = **720 dp** de
largeur minimale, donc le seuil `≥ 600 dp` de `twouichPhoneHeadersState()` bascule en télévision.
Résultat relu après redémarrage de l'app : `title_text` toujours « Login to use the app » mais
**`clickable=false`**, et **zéro** nœud `twouich_*` dans l'arbre. Le garde exclut donc bien la
télévision, et rien de ce correctif n'y touche.

> **`wm size reset` ne rétablit PAS BlueStacks.** L'override d'origine de cette instance est
> `720x1280` (480 dp, branche téléphone) alors que son écran physique est `1080x1920` en 240 dpi,
> soit 720 dp — **la branche télévision**. Un `wm size reset` fait donc retomber l'émulateur dans la
> configuration TV, et l'app s'y affiche sans aucun en-tête `twouich_*` : on croit à une régression
> alors qu'on a changé la résolution. Rétablir par `wm size 720x1280` + `wm density 240`, puis relire
> `wm size` (la ligne `Override size:` doit être présente).

**Le piège qui coûte une validation.** `patch/build.sh` **réutilise `work/decoded`** quand
`apktool.yml` porte le même `versionName` : une retouche de `patch/patch.py` peut donc être
ignorée en silence — le journal affiche `déjà appliqué : bandeau de connexion cliquable au doigt`
et le build est vert, mais l'APK embarque l'ancienne cible. Après toute modification d'une cible
dans le générateur, `rm -rf work/decoded work/build` **avant** de reconstruire, puis vérifier la
ligne voulue dans `work/decoded/.../MainFragment.smali`.

**Contrôle d'idempotence du générateur** (à refaire après toute retouche de `patch.py`) : copier
l'arbre patché, repasser deux fois `python patch/patch.py --decoded <copie> --release-date <AAA.MM.JJ>`
(la date de la version construite : sans elle la page « Nouveautés » ne s'écrit pas, et le `diff` crie
à tort sur la date de build), puis `diff -rq work/decoded <copie>`
— il ne doit plus rien sortir. C'est ce contrôle qui a révélé, le 05/10, que le garde de veille
(`_patch_screen_off_stop`) insérait **une ligne vide de plus à chaque repassage** devant
`goto :twouich_screen_off_done` : `PlayerActivity.smali` dérivait à chaque build. Sans effet sur le
dex (l'empreinte du livrable est restée `66c5599e…`), mais c'est exactement le mécanisme qui rend
une cible de `patch.py` invisible. Corrigé par normalisation du point d'insertion ; le build
reconstruit donne la **même empreinte**, preuve que la correction est sémantiquement neutre.

### 8.18 Une mise à jour efface-t-elle la session Twitch ? Non — sauf `uninstall` (05/10/2026)

Question posée le 05/10 : « est-ce qu'une connexion déjà faite survit à une réinstallation en `-r` ? »
Réponse **mesurée**, parce que la question inverse (`uninstall` puis `install`) fait perdre la session
et que la recette d'installation affichait justement les deux commandes d'affilée.

**L'indicateur.** Sans racine sur l'émulateur (`adb shell id` → `uid=2000(shell)`), on passe par le
gestionnaire de paquets : `firstInstallTime` ne bouge que sur une **réinstallation**, alors
qu'`lastUpdateTime` avance à chaque mise à jour. Un `dataDir` inchangé confirme qu'il s'agit du même
répertoire de données.

```bash
adb shell dumpsys package com.s0und.s0undtv | grep -E 'firstInstallTime|lastUpdateTime|dataDir'
adb install -r dist/Twouich_v1.0.18.apk      # même que PackageInstaller
adb shell dumpsys package com.s0und.s0undtv | grep -E 'firstInstallTime|lastUpdateTime'
```

| Recette | `firstInstallTime` | Lecture |
|---|---|---|
| `adb install -r` | **inchangé** (07:48:50 → 07:48:50, `lastUpdateTime` 08:26:51 → 08:35:52) | *upgrade* de paquet : `/data/user/0/com.s0und.s0undtv` est conservé, donc **la session survit** |
| `adb uninstall` + `adb install` | **remis à l'heure d'installation** (08:36:20) | paquet recréé : données détruites, **session perdue**, reconnexion Twitch nécessaire |

Le cas négatif est indispensable : sans lui, on ne sait pas si `firstInstallTime` est vraiment
discriminant.

**L'updater de l'app fait la même chose que `-r`.** `AutoUpdateService` dépose un intent de MIME
`application/vnd.android.package-archive` avec `REQUEST_INSTALL_PACKAGES` : c'est le
`PackageInstaller` système qui met l'application à jour sur place — même opération de mise à jour,
donc mêmes données conservées. Le chemin « Install update » observé le 04/10 sur le Xiaomi relève du
même mécanisme.

**Rien dans le build Twouich ne touche la session.** `patch/smali/**` ne contient **aucun**
`getSharedPreferences`, `putString`, `putBoolean` ou `putInt` : le greffon ne peut ni lire ni écrire
le jeton. Dans l'arbre amont, `SharedPreferences$Editor.clear()` n'apparaît nulle part ; `MainApp` se
contient de **lire** `USER_LOGGED_OUT` (jamais de l'écrire) ; le jeton n'est écrit que par
`LoginActivity` / `AltLoginV2Activity` à la connexion, et `D6/E` (la déconnexion) n'est atteint que
par `LogoutDialogActivity`, donc par une action explicite de l'utilisateur.

**Ce qui a été corrigé.** La recette imprimée en fin de `patch/build.sh` enchaînait
`adb uninstall … || true` **puis** `adb install -r` : le `|| true` masquait l'échec sur une app déjà
installée, donc la session était effacée à chaque installation manuelle. Elle distingue maintenant
les deux cas et nomme le coût.

### 8.19 Le lecteur téléphone n'empilait plus : la vidéo couvrait le chat (05/10/2026)

Signalé sur le Xiaomi (capture d'écran, portrait) : « la fenêtre vidéo empiète sur le chat ».
Reproduction et diagnostic sur BlueStacks (API 33), lecteur lancé par
`am start -a android.intent.action.VIEW -d "channel://com.s0und.s0undtv/startstream?channel=xqc" -n com.s0und.s0undtv/.activities.PlayerActivity`
(l'activité est exportée : c'est le seul moyen d'atteindre le lecteur sans session).

**Cause 1 — `twouichTvInterface()` renvoyait toujours « TV ».** Les deux tests (mode système,
puis `smallestScreenWidthDp ≥ 600`) aboutissent à l'étiquette `:twouich_tv_by_mode`, et
l'étiquette était posée **sur la ligne immédiatement suivante** : l'exécution tombait donc dans
la branche TV même pour un téléphone. Mesuré : trace `interface : TV` sur un écran portrait de
480 dp, `ExoPlayer` en `0,0-720,1280` (match_parent) et `ChatRecycleView` **GONE** — la vidéo
couvre l'écran entier, le chat n'existe pas. Le `goto :twouich_phone_interface` manquant est
reposé, sur les arbres neufs comme sur les arbres déjà patchés.

**Cause 2 — la hauteur du chat ignorait la vidéo.** `sub-int v7, v9, v11` (hauteur totale moins
la seule barre de saisie) donnait au chat les 1168 px du bas de l'écran alors qu'il est ancré
**sous** la vidéo : il débordait d'autant. La place se déduit maintenant de la vidéo **après**
son plafond, et le test du tiers regarde cette valeur (il était auparavant toujours vrai).

**Piège de vérification ART.** Faire passer le test de plafond avant d'écrire l'entier fait lever
`VerifyError: args to 'if' (Integer, Reference: android.util.DisplayMetrics) must be integral` —
`v7` porte encore la référence renvoyée par `getDisplayMetrics()`. ART refuse alors **la classe
entière** et le lecteur ne s'ouvre plus. Deux verrous couvrent désormais ce point
(`test_smali_branches` : recalcul après le plafond, entier écrit avant le test), et
`patch/tests/check_phone_geometry.py` rejoue la séquence générée hors appareil.

**Mesures avant/après**, BlueStacks 720×1280 en 240 dpi (480 dp) :

| Vue | Avant | Après |
|---|---|---|
| `ExoPlayer` | `0,0-720,1280` (plein écran, chat dessous) | **`0,0-720,405`** — 16:9 exact, en haut |
| `ChatRecycleView` | `GONE`, `0,0-0,0` | **`0,405-720,1168`** (visible) |
| `SendMessageWindow` | `0,971-720,1055` | **`0,1168-720,1280`** — collé en bas |
| trace | `interface : TV` | `interface : telephone (disposition empilee)` |

405 + 763 + 112 = 1280 : la fenêtre vidéo est rehaussée et ne touche plus le chat.

**Non-régression TV.** En 1920×1080 @ 240 dpi (720 dp) : trace `interface : TV`,
`ExoPlayer` en `0,0-1920,1080` et `SendMessageWindow` GONE — la disposition d'origine est
intacte. BlueStacks a été rendu à sa configuration d'origine (720×1280).

### 8.20 Rejeu du parcours `165-1 → 165` : protocole (05/10/2026)

La v1.0.18 est publiée et sa chaîne vérifiée jusqu'aux octets, mais **le parcours de mise à
jour lui-même n'a jamais été rejoué en 165**. C'est la seule preuve qui reste, et elle ne
suppose pas d'appareil particulier — seulement un **choix d'appareil imposé par la version de
départ**, expliqué ci-dessous.

#### Le piège qui commande le protocole : la 164 est la version *cassée*

La v1.0.17 (164) est précisément l'APK qui tue l'app sur Android 14+ : son `AutoUpdateService`
appelle `startForeground` sans type et se fait tuer par la plateforme. **Une rétrogradation
depuis 165 vers 164 sur un appareil en API ≥ 34 produit donc un appareil qui ne peut pas même
annoncer la 165** — le service meurt dans `onCreate`, avant le dialogue.

Or l'obligation du type est **liée à la version de l'appareil, pas à celle de la cible**
(doc Android : *« Starting with Android 14 (API 34), foreground services require an explicit
`android:foregroundServiceType` »*) — `targetSdk=35` sur un appareil en API 33 n'est pas
concerné. Conséquence : **la route sans construction n'est jouable que sur un appareil en
API ≤ 33**. BlueStacks est exactement ce poste (constaté le 05/10 : API 33, Android 13,
x86_64). Le Xiaomi (API 36) ne peut valider cette route qu'après avoir construit un jetable.

#### Préflight — à jouer avant toute manipulation

```bash
cd /d/Codex/Twouich
bash patch/check-release.sh                      # doit sortir 0 : la chaîne est-elle encore cohérente ?

ADB="/c/Users/endymion/AppData/Local/ScrcpyGUI/scrcpy-bin/adb.exe"; DEV=127.0.0.1:5555
export MSYS_NO_PATHCONV=1                        # obligatoire : sans quoi adb réécrit les chemins

"$ADB" -s "$DEV" shell getprop ro.build.version.sdk          # 33 attendu (sinon -> route B)
"$ADB" -s "$DEV" shell dumpsys package com.s0und.s0undtv \
  | grep -E "versionCode|firstInstallTime"                # état de départ à noter
```

Le binaire 164 est celui **de la release publiée**, pas un build local — le télécharger et
contrôler son empreinte avant de l'installer :

```bash
curl -sL -o /tmp/twouich164.apk \
  https://github.com/Endymi0n74/Twouich/releases/download/v1.0.17/Twouich_v1.0.17.apk
sha256sum /tmp/twouich164.apk
# attendu : 4d340f1a049884582018f15df537da6843576b222ee7202637126752888aa184
```

*Contrôlé le 05/10 : HTTP 200, 11 260 471 o, empreinte conforme — l'asset est toujours
servi, la route A ne demande aucune construction.*

#### Route A — BlueStacks (API 33), sans rien construire

```bash
# 1. Rétrograder EN PLACE : sur cette image (BlueStacks, ro.debuggable=1), l'adb accepte
#    le downgrade — prouvé le 06/10 par le rejeu 168 → 167 → 168 : Success, données et
#    session conservées. Le « l'adb refuse même avec -d, le paquet n'est pas debuggable »
#    écrit le 05/10 était FAUX, généralisé à tort depuis le Xiaomi (§ 8.16).
#    « Ne rien faire » n'est pas une option : la 165 est déjà installée.
"$ADB" -s "$DEV" install -r -d /tmp/twouich164.apk # rétrogradation en place, session conservée
"$ADB" -s "$DEV" shell dumpsys package com.s0und.s0undtv | grep -E "versionCode|firstInstallTime"
# attendu : versionCode=164, firstInstallTime INCHANGÉ
#
# Variante exécutée le 05/10 (§ 8.22) sur la foi de l'ancienne croyance — toujours jouable,
# mais elle efface les données pour rien :
# "$ADB" -s "$DEV" uninstall com.s0und.s0undtv
# "$ADB" -s "$DEV" install /tmp/twouich164.apk     # PAS de timeout : l'install n'en termine pas

# 2. Lancement à froid, logcat capturé AVANT (le service parle dans les premières secondes)
"$ADB" -s "$DEV" logcat -c
"$ADB" -s "$DEV" shell am start -n com.s0und.s0undtv/.activities.MainActivity
"$ADB" -s "$DEV" logcat -d -s S0undTV_AutoUpdateSrv Twouich ActivityManager | tail -60
```

Point de contrôle n° 1, à lire dans la trace :

| Trace lue | Ce qu'elle signifie |
|---|---|
| `S0undTV_AutoUpdateSrv onStartCommand: …/v1.0.18/Twouich_v1.0.18.apk` | **le service passe `startForeground`** — c'est exactement le point qui tuait en 164 sur API 34+, et la preuve que la correction porte ; on peut continuer |
| `MissingForegroundServiceTypeException` | l'appareil est en API ≥ 34 : arrêter, basculer en route B |
| rien du tout | ne pas conclure trop vite : voir « silence » plus bas (canal, session, réseau) |

Point de contrôle n° 2 — **le dialogue doit s'ouvrir seul**, sans qu'on le demande :

```bash
"$ADB" -s "$DEV" shell dumpsys activity activities | grep topResumedActivity
# attendu : com.s0und.s0undtv/.activities.UpdateActivity
# à l'écran : « New update available! » + « Version: v1.0.18 / Version code: 165 »
```

⚠️ **Le champ s'appelle `topResumedActivity` sur cet appareil, pas `mResumedActivity`.** La
commande du § 0.2 (écrite sur Freebox, Android 10) ne renvoie **rien** ici — un `grep` vide
ressemble à tort à « aucune activité au premier plan ». Grepper les deux, ou `topResumedActivity`
seul. Et ne pas lui substituer `dumpsys activity top` : sur cette instance il se termine par
`Failure while dumping the activity: java.io.IOException: Timeout` **et** liste d'autres
applications, ce qui produit un faux verdict.

Point de contrôle n° 3 — **l'installation aboutit** (« Install update », puis le seul geste
humain, le « INSTALLER » du système, qu'Android impose) :

```bash
"$ADB" -s "$DEV" shell dumpsys package com.s0und.s0undtv | grep -E "versionCode|versionName|lastUpdateTime"
# attendu : versionCode=165 versionName=v1.0.18, lastUpdateTime postérieur au test
```

Point de contrôle n° 4 — **ce sont nos octets**, mesurés deux fois : sur l'appareil, puis relus
localement (la forme la plus forte employée sur la Freebox) :

```bash
BASE=$("$ADB" -s "$DEV" shell pm path com.s0und.s0undtv | tr -d '\r' | sed 's/package://')
"$ADB" -s "$DEV" shell sha256sum "$BASE"          # attendu : 2d5a88e3a12d6b97…
"$ADB" -s "$DEV" exec-out cat "$BASE" > /tmp/base165.apk   # PAS « adb pull » : les chemins /d/... echouent
sha256sum /tmp/base165.apk                        # attendu : 2d5a88e3a12d6b97… (identique)
```

Point de contrôle n° 5 — **anti-boucle et santé** :

```bash
"$ADB" -s "$DEV" logcat -c
"$ADB" -s "$DEV" shell am start -n com.s0und.s0undtv/.activities.MainActivity
"$ADB" -s "$DEV" shell dumpsys activity activities | grep topResumedActivity   # MainActivity, PAS UpdateActivity
bash patch/test-selftest.sh --in-app              # attendu : SELFTEST 31/31
"$ADB" -s "$DEV" logcat -d | grep -c FATAL        # attendu : 0
```

Une **seconde** relance doit rester muette : 165 égale l'annonce, donc rien à proposer
(cf. la table de vérité, § 8.15). Un dialogue récurrent = régression de la comparaison.

#### Route B — appareil en API ≥ 34 (Xiaomi) : jetable local

Construire un 164 **depuis l'arbre actuel** (donc porteur du correctif FGS), l'installer, puis
le laisser remonter vers la 165 publiée. Le jetable sert uniquement de point de départ.

```bash
cp dist/Twouich_v1.0.17.apk /tmp/Twouich_v1.0.17.apk.orig   # 1. MISE DE CÔTÉ : le build écrase ce nom
# 2. bump temporaire : VERSION_CODE=164, VERSION_NAME="v1.0.17", APK_NAME="Twouich_v1.0.17.apk"
rm -rf work/decoded work/build work/decoded.twouich-greffes   # 3. le changement de version redessassemble
PATH="/c/Program Files/Zulu/zulu-21/bin:$PATH" bash patch/build.sh
```

**Restaurer impérativement** — sinon `check-release.sh` compare la 165 locale contre un
`dist/` qui contient le jetable, et l'invariant de reproductibilité est perdu :

```bash
git checkout -- patch/build.sh
cp /tmp/Twouich_v1.0.17.apk.orig dist/Twouich_v1.0.17.apk
rm -rf work/decoded work/build work/decoded.twouich-greffes   # le prochain build repart de zéro
bash patch/check-release.sh                                    # doit retrouver 2d5a88e3…
```

#### Quand le dialogue ne vient pas — les trois silences à distinguer

1. **Le canal.** `helpers/a.b()` filtre par canal *avant* la version : sur le canal **Beta**,
   seule une entrée `ReleaseType: 1` est acceptée, et notre `update.json` n'en publie qu'une
   stable → aucun dialogue, aucune erreur. Une installation neuve **depuis la v1.0.2** force
   `b.a = false`, donc Stable par défaut — **à vérifier, pas à supposer**.
2. **Le premier appui avalé.** Sur Freebox, le premier « Install update » est routé vers
   `DeleteStagedFileOnResult` (nettoyage du fichier *staged* précédent) et rend la main sans
   rien installer : l'utilisateur voit « rien ne se passe ». **Re-presser** (~9 s plus tard
   lors des validations Freebox). Un processus `com.google.android.packageinstaller` resté en
   cache depuis la veille avale en revanche **toutes** les tentatives, sans écran ni erreur :
   seul un **reboot** assainit (`ps -A -o PID,STIME,NAME | grep packageinstaller` — l'âge du
   processus face à l'heure de boot).
3. **Le réseau.** `raw.githubusercontent.com` injoignable ⇒ aucun fetch, donc aucune comparaison.
   Vérifier avant de conclure au code : `curl -sI https://raw.githubusercontent.com/…/master/update.json`.

#### Ce que le préflight a déjà validé le 05/10 (rejouer, ne pas refaire)

Contrôlé sur la machine, sans toucher à l'état de l'app :

- `patch/check-release.sh` **exit 0** — la chaîne publication est bien verte, precondition du test ;
- ADB joignable : `127.0.0.1:5555`, **API 33 / Android 13 / x86_64** → la route A s'applique ;
- l'asset **164** se télécharge et son empreinte est conforme (`4d340f1a…`, 11 260 471 o) : la
  route A ne demande **aucune construction** ;
- **la recette d'extraction du point n° 4 est jouée et correcte** : sur l'app actuellement
  installée, `base.apk` ressort à `2d5a88e3a12d6b97…` **calculé sur l'appareil** *et* **relu
  localement** (11 260 648 o dans les deux cas). Au passage, l'APK **installé** sur BlueStacks
  est donc **byte pour byte l'asset publié** — mais installé par `adb`, ce qui ne dit rien de
  l'updater ;
- le filtre `logcat -s S0undTV_AutoUpdateSrv Twouich` répond (tag `Twouich` présent), `FATAL` = 0 ;
- le champ d'activité au premier plan est `topResumedActivity` (voir l'avertissement du point n° 2) ;
- état de départ constaté : **165 installée** (`lastUpdateTime` 09:47:49, `firstInstallTime`
  08:36:20 — donc déjà une installation neuve, sans session) ⇒ une rétrogradation est
  nécessaire. **Corrigé le 06/10** : « l'adb refuse le downgrade même avec `-d` sur un paquet
  non debuggable » était **faux sur cette image** (généralisé à tort depuis le Xiaomi) —
  `adb install -r -d` y réussit avec données conservées : voir la Route A ci-dessus et la
  note du § 8.16.

Autrement dit : les commandes, les empreintes et le choix de l'appareil sont **acquis**. Ce
qui manque est le seul geste qui compte — rétrograder en place (`install -r -d`, corrigé le
06/10 ; `uninstall` + `install` comme joué le 05/10 reste possible, mais perd la session) —
et laisser l'app remonter seule.

> **Geste joué, résultat en § 8.22.** Le protocole ci-dessous s'est révélé faux sur un point :
> `onStartCommand` se lit **après** l'appui sur « Install update », pas au lancement. Deux
> obstacles de plateforme, absents de la procédure d'origine, y sont consignés avec leur
> remède (l'appop `REQUEST_INSTALL_PACKAGES` et l'installeur qui rejoue son propre refus).
>
> **Et l'étape 2 n'est pas fiable telle qu'écrite (§ 8.24).** Ni le tap sur « Install
> update » ni la confirmation système « Voulez-vous mettre à jour cette appli ? » ne sont
> nécessaires à chaque fois : le 05/10, la 164 → 165 a demandé les deux, la 165 → 166
> **s'est enchaînée sans aucune intervention** (14:55:41 dialogue, 14:55:45
> `InstallStaging`, 14:55:47 `lastUpdateTime`). Cela dépend de l'historique de
> l'installeur système pour ce paquet. **Il faut donc lire `topResumedActivity` et
> `lastUpdateTime` plutôt que d'attendre un bouton** : si l'installeur est déjà là,
> valider ; s'il ne vient pas, ce n'est pas un échec de la chaîne.

#### Question ouverte, à trancher par l'observation et non par la mémoire

Faut-il une **session Twitch** pour que le dialogue apparaisse ? Les observations se
contredisent et le protocole ne tranche pas à leur place : le 16/09, une installation fraîche
sans session ne déclenchait **aucun** fetch (`/proc/net/tcp` muet) ; le 05/10 sur le Xiaomi,
une installation fraîche de jetable **sans session** a bien déclenché l'updater
(`S0undTV_AutoUpdateSrv onStartCommand` à 06:44:04). **Noter ce qui se passe** — c'est une
donnée manquante, pas une conviction.

> **Tranché par le rejeu (§ 8.22) : niette, aucune session n'est requise.** Le dialogue est
> apparu tout seul, sans compte, `+108ms` après le lancement.

#### Ce que ce protocole ne prouvera pas

- Rien sur la **connexion Twitch réelle** : le dialogue d'authentification reste à valider avec
  un compte.
- Rien sur la **branche TV** de la mise à jour : la 164 de départ est une version téléphone.
- La **survie de session** reste établie au niveau paquet (§ 8.18), pas par ce protocole — la
  voie exécutée le 05/10 passait par `uninstall`, la session était perdue d'entrée. Depuis la
  correction du 06/10 (§ 8.16 et Route A), la rétrogradation se fait **en place** avec
  `install -r -d` et conserve la session — non jouée ici avec un compte connecté.

### 8.21 Paysage : la branche côte à côte, enfin mesurée (05/10/2026)

La branche paysage de `twouichPhoneStackedLayout` était **active dans le code mais jamais
mesurée** depuis le correctif d'empilement du 05/10 : tout ce qui suit le portrait n'avait été
observé qu'en portrait. Deux points de mesure, sur BlueStacks (Android 13, 240 dpi, `smallestScreenWidthDp`
toujours 480 < 600 → la garde reste bien sur la branche téléphone).

**Méthode** (l'orientation logicielle est ignorée sur cet appareil, cf. § 8.10 : on mesure en
changeant `wm size`, pas en pivotant) :

```bash
ADB="/c/Users/endymion/AppData/Local/ScrcpyGUI/scrcpy-bin/adb.exe"; DEV=127.0.0.1:5555
export MSYS_NO_PATHCONV=1
"$ADB" -s "$DEV" shell wm size 1280x720            # puis relire : « Override size: »
"$ADB" -s "$DEV" shell am force-stop com.s0und.s0undtv
"$ADB" -s "$DEV" shell am start -a android.intent.action.VIEW \
  -d "channel://com.s0und.s0undtv/startstream?channel=xqc" \
  -n com.s0und.s0undtv/.activities.PlayerActivity
"$ADB" -s "$DEV" shell dumpsys activity top > /tmp/land.txt 2>&1
```

`dumpsys activity top` se termine ici par `Failure while dumping the activity:
java.io.IOException: Timeout` — **mais le dump est complet et exploitable** : ne pas conclure à un
échec sur ce message. `uiautomator dump`, lui, ne voit pas `ChatRecycleView` (RecyclerView sans
contenu, faute de session) et ne permet donc pas de mesurer le chat.

**Contrôle en portrait**, avant toute interprétation — la même méthode doit reproduire le § 8.19 :

| Vue | Bornes | Taille |
|---|---|---|
| `ExoPlayer` | `0,0-720,405` | 720×405 (16:9) |
| `ChatRecycleView` | `0,405-720,1168` | 720×763 |
| `SendMessageWindow` | `0,1168-720,1280` | 720×112 |
| `BottomBar` | — | GONE |

405 + 763 + 112 = 1280 : identique au § 8.19. La méthode est donc juste avant d'être appliquée au
paysage.

**Paysage 1280×720 (16:9)** — `interface : telephone (disposition empilee)`, `SELFTEST 31/31`, 0 `FATAL` :

| Vue | Bornes | Taille | Attendu |
|---|---|---|---|
| `ExoPlayer` | `0,0-1088,720` | 1088×720 | 1088×720 |
| `ChatRecycleView` | `1088,0-1280,608` | 192×608 | 192×608 |
| `SendMessageWindow` | `1088,608-1280,720` | 192×112 | 192×112 |
| `BottomBar` | — | GONE | GONE |

**Paysage 1560×720 (19,5:9)** — mêmes traces, 0 `FATAL` :

| Vue | Bornes | Taille |
|---|---|---|
| `ExoPlayer` | `0,0-1280,720` | 1280×720 (**16:9 exact**) |
| `ChatRecycleView` | `1280,0-1560,608` | 280×608 |
| `SendMessageWindow` | `1280,608-1560,720` | 280×112 |

La disposition est donc **exactement celle que le code écrit**, au pixel près, aux deux ratios :
vidéo `min(hauteur × 16/9, 85 % de la largeur)`, chat = le reste en largeur, saisie 112 px en bas à
droite, `BottomBar` masqué.

**Ce que la mesure ajoute — le plafond de 85 % mord plus large que le commentaire ne le dit.**
Le commentaire du code affirme que le garde-fou « ne mord que sur des ratios extrêmes ». Le
seuil réel est `largeur/hauteur < (16/9)/0,85 = 2,092` : en dessous, la vidéo est amputée. Un
**16:9 est donc concerné** (1088×720 = 1,51:1 au lieu de 1,78:1), et avec lui le 16:10, le 4:3
des tablettes, les 3:2 des pliables. Le 19,5:9 et le 20:9 des téléphones actuels passent, ce qui
explique que la mesure du 21/09 (Xiaomi 2712×1220, soit 2,22:1) n'ait jamais vu le phénomène.

**Ce que la mesure ne prouve pas.** Aucun flux ne joue (aucune session Twitch) :
`exo_content_frame` occupe toute la place du cadre, donc le **lettrage** qu'implique un cadre de
1,51:1 contenant une image 16:9 (1088×612, ~54 px de bandes en haut et en bas) est un **calcul**, pas
une observation. Seule la **disposition** est mesurée. Le besoin de session reste entier.

**Restauration** — le piège du § 7 est bien réel ici : `wm size reset` ne rend PAS BlueStacks à son
état d'origine. Rétablir explicitement puis **relire** `Override size:` / `Physical density:` :

```bash
"$ADB" -s "$DEV" shell wm size 720x1280 && "$ADB" -s "$DEV" shell wm density 240
```

Fait ici, et revérifié : portrait à nouveau conforme (720×405 / 720×763 / 720×112), trace
`interface : telephone (disposition empilee)`, `SELFTEST 31/31`, 0 `FATAL`.

### 8.22 Rejeu du parcours `165-1 → 165` : **exécuté** (05/10/2026)

Protocole du § 8.20 joué pour de bon sur BlueStacks (API 33, 720×1280 @240 dp = 480 dp).
**Les 5 points de contrôle passent.** Le parcours n'a pas été joué en 165 parce qu'il ne
l'avait jamais été — il l'est maintenant.

#### Réponse à la question ouverte du § 8.20 : **niette, aucune session n'est requise**

L'appareil n'avait **aucune session** pendant tout le trajet (accueil = « Login to use the
app »). Le dialogue est apparu **automatiquement, tout seul**, 0,5 s après le lancement :

```
14:14:33.712  577 3799 I ActivityTaskManager: START u0 {flg=0x10000000 cmp=com.s0und.s0undtv/.activities.UpdateActivity (has extras)} from uid 10093
14:14:33.822  577  594 I ActivityTaskManager: Displayed com.s0und.s0undtv/.activities.UpdateActivity: +108ms
```

Les observations contradictoires du § 8.20 se lisent alors autrement : le fetch du 16/09
(`/proc/net/tcp` muet) n'a rien à voir avec la session. Ce qui décide est l'**état d'une
annonce déjà en cache** et le moment du tap, pas la présence d'un compte.

#### Correction du protocole : `onStartCommand` se lit **après** l'appui, pas au lancement

Le § 8.20 attendait la ligne de log au lancement. Elle n'y est pas, et ne peut pas y être :
`onStartCommand` logue l'URL **que le service a été démarré avec**, or le service ne démarre
qu'au moment du téléchargement, donc après « Install update ». Vérifié dans
`AutoUpdateService.smali` : `Log.d("S0undTV_AutoUpdateSrv", "onStartCommand: " + <url>)`
juste après `getStringExtra("APK")`. Un lancement muet affiche bien `UpdateActivity`, et
**rien d'autre** — c'est normal, pas un raté.

#### Déroulé et points de contrôle

| # | Contrôle | Attendu | Observé |
|---|----------|---------|---------|
| P | Asset 164 | 11 260 471 o, `4d340f1a…` | 11 260 471 o, `4d340f1a049884582018f15df537da6843576b222ee7202637126752888aa184` |
| P | Version installée | 164 / v1.0.17 | `versionCode=164`, `versionName=v1.0.17`, `firstInstallTime=14:13:09` |
| 1 | Dialogue auto, sans session | `UpdateActivity` | `topResumedActivity=…/.activities.UpdateActivity`, `+108ms` |
| 2 | Tap « Install update » | `onStartCommand: …/v1.0.18/Twouich_v1.0.18.apk` | `14:15:07.863 … onStartCommand: https://github.com/Endymi0n74/Twouich/releases/download/v1.0.18/Twouich_v1.0.18.apk` puis `serviceWork: start` |
| 3 | Pose de la 165 | 165 / v1.0.18, **en place** | `versionCode=165`, `versionName=v1.0.18`, `firstInstallTime=14:13:09` **inchangé**, `lastUpdateTime=14:17:10` |
| 4 | Octet installé | `2d5a88e3…`, 11 260 648 o | `2d5a88e3a12d6b9779d1c3ef214e5cacc010d46d76eafe8eeead88b4f5c8082e` — **sur appareil *et* relu localement**, identique à l'asset publié |
| 5 | Relance muette | `SELFTEST 31/31`, `FATAL=0` | `SELFTEST 31/31 verifications, flux filtre : 328 octets`, exit 0 ; relance : `topResumedActivity=…/.activities.MainActivity`, `START.*UpdateActivity` = **0**, `New update available` = **0**, `FATAL EXCEPTION` = **0** |

Le contrôle 3 est le plus parlant : `firstInstallTime` **n'a pas bougé** alors que
`lastUpdateTime` a avancé de 4 minutes. C'est une **mise à jour en place** — les données de
l'app survivent, et rien n'est réinstallé.

#### Le dialogue, pour qui veut le rejouer

```
bounds=[204,260][696,333]  Changelog
bounds=[204,333][696,406]  Install update      -> (450, 369)
bounds=[204,406][696,479]  Cancel
```
Titre `New update available!`, résumé `Version: v1.0.18` / `Version code: 165`, et la
mention « You can disable the Auto update in Settings -> Updates -> 'Check for updates' ».

#### Deux pièges rencontrés, absents du § 8.20

1. **`REQUEST_INSTALL_PACKAGES` : l'installeur se refuse alors que l'app déclare la permission.**
   `dumpsys package` liste bien `android.permission.REQUEST_INSTALL_PACKAGES`, mais l'appop est
   à `deny; rejectTime=…` et l'installeur affiche « installation d'applis inconnues provenant de
   cette source n'est pas autorisée ». **Déclarer ne suffit pas** : il faut accorder l'appop
   avant le parcours, sinon le protocole s'arrête au point 2.
   ```bash
   "$ADB" shell appops set com.s0und.s0undtv REQUEST_INSTALL_PACKAGES allow
   ```
   **Modification de l'appareil, laissée en l'état** : c'est ce qu'un téléphone réel a après la
   première mise à jour acceptée. À restaurer par `… appops set … deny` pour revenir à l'état
   d'avant-test.
2. **L'installeur se réutilise lui-même** : après un refus, l'appui suivant rouvre le dialogue
   de refus au lieu de la confirmation, avec le **même** `ActivityRecord` (`65a2ebb` t103). Le
   protocole le nommait « installeur stale » ; le remède est de fermer le paquet système avant
   de recommencer, sinon on conclut à tort que l'appop n'a pas été pris en compte :
   ```bash
   "$ADB" shell am force-stop com.android.packageinstaller
   "$ADB" shell am force-stop com.s0und.s0undtv
   ```
   Une fois à froid, la confirmation réelle apparaît : `Voulez-vous mettre à jour cette appli ?`,
   `METTRE À JOUR` en `bounds=[453,695][648,776]` → **(550, 735)**, `ANNULER` en
   `bounds=[323,695][453,776]`.

#### Ce que le rejeu a révélé sur la v1.0.18 publiée : les 4 écrans tactiles n'y sont pas

L'écran d'arrivée après mise à jour ne montre que **5 éléments cliquables** (Accueil, Parcourir,
Reglages, l'icône de recherche, la bannière de connexion) et `twouich_phone_nav_bar` mesure
**87 px ≈ 58 dp** au lieu des 104 dp du gabarit patché : la rangée
`twouich_phone_act_bar` (48 dp) n'est pas dans l'arbre.

Ce n'est pas une régression de la mise à jour. L'asset publié est simplement **en amont** de
ces écrans — vérifié sur l'octet installé lui-même :

- `resources.arsc` : `twouich_phone_nav_bar`, `nav_home`, `nav_search`, `nav_settings`,
  `nav_inactive`, `phone_pip`, `phone_chat_height` — **et pas plus**. Ni `twouich_phone_act_bar`,
  ni `act_about/privacy/changelog/logout`.
- dex : `twouichPhoneHome/Search/Settings/ChatToggle/HeadersState/Id/Login/LoginBind/Pip/
  SendChatMessage/Settings/StackedLayout/View` — **pas** `twouichPhoneAbout`,
  `twouichPhonePrivacy`, `twouichPhoneChangeLog`, `twouichPhoneLogout`.

Les 7 libellés vus avant le rejeu venaient du **build 166 local** installé pour les mesures, pas
de la release. La mise à jour a donc bien déposé l'asset publié, à l'octet près, et l'absence
des 4 écrans est celle de la v1.0.18 elle-même — ils n'arriveront qu'en v1.0.19.

#### Limites de ce rejeu

- Rien sur la **connexion Twitch réelle** : toujours pas de session, donc aucun écran
  authentifié n'a été vu. Le dialogue d'authentification reste à valider avec un compte.
- Rien sur la **branche TV** : la 164 de départ est une version téléphone, sur 480 dp.
- Le parcours a **modifié l'appareil** : appop `REQUEST_INSTALL_PACKAGES` accordé (voir ci-dessus).
- `check-release.sh` restait à **1** tant que la v1.0.19 n'était pas publiée. **Résolu le
  05/10** : release v1.0.19 (166) publiée, `publishedAt` `2026-10-05T12:39:02Z`, asset
  `7edef794…` identique au build local, `update.json` poussé ensuite. La chaîne sort maintenant
  **0** sur ses quatre étages.

### 8.23 Livraison v1.0.19 (166) : la chaîne au vert, et le verrou qui la protège (05/10/2026)

Le rejeu du § 8.22 laissait une question pratique : la release peut-elle être
publiée proprement ? Réponse : oui, et la procédure est désormais écrite. Cette
section est le compte rendu de la livraison, avec les valeurs exactes — elle sert
de référence si la chaîne doit être rejouée.

#### L'ordre, qui n'est pas négociable

```
1. commit + push sur master        (6 commits, pas un bloc)
2. attendre le job « build » VERT  (run 37310819176)
3. tag v1.0.19 sur le commit testé  -> 4144054
4. attendre le job de publication   (run 37310921299) VERT
5. enfin seulement : update.json, avec ReleaseDate = publishedAt EXACT
```

Le tag est posé **après** le vert du build de `master`, jamais avant : on ne
publie pas depuis un état cassé. Et `update.json` passe **après** la release,
jamais avant — l'updater ne lit que ce fichier, et l'annoncer avant que l'asset
existe enverrait les appareils vers un 404 : ils verraient « mise à jour
disponible » et n'installeraient rien. C'est le désordre exact que
`check-release.sh` refuse de laisser passer.

#### Ce qui a été vérifié

| Contrôle | Valeur |
|----------|--------|
| Tag | `v1.0.19` sur `4144054` (léger, comme v1.0.17 et v1.0.18) |
| Runs CI | `37310819176` (build) · `37310921299` (publication) — **tous deux verts** |
| Signature | v1 + v2 + v3 |
| Release | « Twouich v1.0.19 », `publishedAt` **2026-10-05T12:39:02Z** |
| Assets | `Twouich_v1.0.19.apk` (11 260 648 o) + `changelog.html` (2 065 o) |
| Empreinte servie | `7edef794d155a64c1f8065ce01a05d00e3bf379a5b9619366200c09b2ad0e261` = **build local** |
| `update.json` | 166 / v1.0.19 / `Twouich_v1.0.19.apk`, `2026-10-05T12:39:02.000Z` |
| `check-release.sh` | **exit 0** sur les quatre étages |

Cinquième release reproductible de suite (local ↔ CI). La CI vérifie ses propres
octets servis avant de conclure.

#### `check-release.sh` ne mentait plus sur un 404 — ni sur un corps vide

L'étage 4 comparait l'empreinte du livrable à celle de `releases/latest/download/`
**sans lire le code HTTP**. Sur un 404, GitHub renvoie sa page d'erreur : le script
publiait un « SHA-256 servi » qui n'était celui d'aucun APK, pris précisément dans
la situation où l'updater ne téléchargerait rien. Le code est maintenant lu avant
toute empreinte ; hors 200, le script dit « aucun octet servi » et échoue sur le
404 lui-même.

**Le même piège, un cran plus bas, est apparu le jour même.** La chaîne est repassée
rouge après publication sur un **HTTP 200 au corps vide** — une coupure réseau. Le
script calculait alors l'empreinte du vide, `e3b0c442…`, et l'affichait comme une
mesure alors qu'elle ne désigne rien. Trois tentatives de suite repassaient, la
panne était transitoire : c'est bien le signe d'un réseau, pas d'un asset cassé.
Un APK de plusieurs mégaoctets ne peut pas faire zéro octet — l'étage 4 le nomme
maintenant au lieu de le chiffrer.

**Morsure prouvée sur les trois branches.** D'abord, sur la v1.0.18 réellement
publiée, dans un worktree jetable : étages 2, 3 et 4 au vert — le garde **peut**
verdir, il n'est pas rouge par construction — puis un octet changé dans le
livrable, et l'étage 4 tombe en rouge (sortie 1). Ensuite, les deux branches
nouvelles, contre un serveur HTTP local qui servait exactement les cas fautifs :

| Réponse servie | Ce que dit l'étage 4 | Sortie |
|---------------|----------------------|--------|
| 200, corps vide | « HTTP 200 mais corps vide — rien n'a été servi » | 1 |
| 200, contenu faux | « SHA-256 servi = … » (comparaison faite) | 1 |
| 200, contenu juste | « SHA-256 servi = SHA-256 local » | 0 |

Worktree supprimé, `git worktree prune` fait ; serveur local arrêté, copies de morsure
effacées.

#### Les quatre actions tactiles : le verrou qui manquait

Le rejeu du § 8.22 a révélé que la v1.0.18 publiée ne contenait pas les quatre
écrans tactiles. Une fois la v1.0.19 en ligne, deux verdicts `test_apk` ont été
ajoutés, parce que les deux déjà présents ne vérifiaient que le **layout livré** —
les quatre identifiants dans `resources.arsc` et les quatre `android:onClick` dans
l'AXML — plus l'absence de fuite dans les variantes TV.

Or c'est exactement le défaut qu'un audit de layout ne voit pas : un
`android:onClick` qui nomme une méthode absente du dex passe tous ces contrôles.
Le bouton s'affiche, et l'app meurt au moment du tap, sur l'appareil. Deux verdicts
ont donc été ajoutés dans le même geste que « connexion au doigt » — les quatre
méthodes dans le dex livré, les quatre activités déclarées dans le manifeste — et
`_ENTRY` porte désormais le triplet (identifiant, méthode, activité).

**Morsure prouvée par deux mutations de l'APK livré**, faites sur des **copies**,
le livrable restant à `7edef794…` :

| Mutation | Verdict qui tombe | Sortie |
|----------|-------------------|--------|
| `twouichPhoneLogout` neutralisé dans `classes.dex` (UTF-8, octet 2232759) | « les 4 méthodes sont dans le dex livré » | 1 |
| `LogoutDialogActivity` neutralisé dans le manifeste (UTF-16LE, octet 11686) | « les 4 activités sont déclarées » | 1 |

Dans les deux cas, le verdict « les 4 actions sont dans le layout LIVRÉ » est
**resté vert** : la rangée déclarait toujours `twouichPhoneLogout` alors que la
méthode avait disparu. C'est la démonstration que le trou était réel, et non
théorique.

`test_apk` passe de 60 à **62** verdicts. La documentation annonçait 58 — elle était
**déjà fausse de 2** avant ces ajouts, les verdicts des quatre écrans ayant été
écrits sans mettre à jour le compteur. Rectifié dans `AGENTS.md` et `memory.md`.

**Piège d'AXML, seconde fois dans la journée** : le manifeste livré est binaire et son
pool de chaînes est en **UTF-16LE**. Une recherche ASCII conclut à tort que les
quatre activités sont absentes. `holds()` teste les deux encodages, c'est pourquoi
le verdict est juste — mais la leçon vaut d'être notée deux fois.

#### Ce que cette livraison ne prouve pas

- **`test_apk` reste un contrôle de mainteneur** : il exige un APK signé et n'est
  pas câblé dans les jobs de CI. Ces deux verdicts ne tourneront que sur le poste
  du mainteneur tant qu'on ne l'y ajoutera pas.
- **Rien sur la connexion Twitch réelle** : toujours pas de session, donc aucun
  écran authentifié n'a été vu. Le dialogue de connexion reste à valider avec un
  compte.
- **La branche TV de la mise à jour** n'est pas couverte : la 164 de départ est
  une version téléphone, jouée à 480 dp.
- **Rien n'a été rejoué en 165→166** : l'appareil de test est resté en 165.

### 8.24 Session enfin établie : tout ce qui n'avait jamais été observé (05/10/2026)

Le § 8.22 se terminait sur un aveu : **aucun écran authentifié n'avait jamais été vu**. Une
session Twitch a été établie sur l'appareil de référence, et la campagne a suivi. Huit
résultats, dont deux qui ferment une dette de mesure longue.

#### L'appareil s'est mis à jour tout seul — et c'est une correction du protocole

Contre toute attente, le passage **165 → 166 s'est joué sans une seule intervention** :

```
14:55:41  UpdateActivity (dialogue)
14:55:44  S0undTV_AutoUpdateSrv: onStartCommand: …/v1.0.19/Twouich_v1.0.19.apk
14:55:45  packageinstaller/.InstallStart puis /.InstallStaging
14:55:47  lastUpdateTime  →  versionCode=166 / v1.0.19
          firstInstallTime INCHANGÉ (14:13:09)
```

Ni le tap sur « Install update » (que le § 8.20 inscrit à l'étape 2), ni la confirmation
« Voulez-vous mettre à jour cette appli ? » que le § 8.22 a dû faire apparaître et
valider. **Le protocole du § 8.20 est donc trop exigeant sur ce point**, et c'est un
résultat à une observation près : la confirmation n'est pas acquise, elle dépend de
l'historique de l'installeur système pour ce paquet. Nous l'avons rencontrée deux fois
dans la même journée — absente à 14:55, présente à 14:17. Une procédure qui l'attend
bloquerait ; une procédure qui la rend facultative ne peut pas l'oublier. Les deux
versions sont bonnes côté octets : `base.apk` relu sur
l'appareil vaut `7edef794d155a64c1f8065ce01a05d00e3bf379a5b9619366200c09b2ad0e261`,
**identique à l'asset publié** — deuxième rejeu de la chaîne, à l'octet près.

#### Le tutoriel s'interpose après une nouvelle session

Piège de navigation, non documenté : **juste après une connexion, l'app ouvre
`OnboardingActivity`**. Ce tutoriel s'est interposé deux fois et a détourné des taps
destinés à l'accueil et au lecteur — on croyait à tort que l'app ouvrait
`ChangeLogActivity` ou la fiche chaîne. Il se ferme par **retour arrière**, pas par un
bouton (aucun libellé n'y est exposé par `uiautomator`, seulement `page_indicator`).

#### Accueil authentifié : géométrie mesurée (historique du build local du 05/10)

La mesure ci-dessous portait sur le **build 166 local**, installé pour l'essai des raccourcis,
pas sur la release publiée. Ces quatre raccourcis ont ensuite été publiés dans un build local
pour essai ; l'utilisateur a confirmé qu'ils n'avaient pas leur place sur la barre d'accueil.
Le patch source les retire maintenant. Les positions du build historique :

| Élément | Bornes | Taille |
|---------|--------|--------|
| `title_orb` | `[53,47][131,125]` | 78 × 78 px (52 dp) |
| `twouich_phone_act_about` | `[0,1126][180,1198]` | 180 × 72 px (120 × 48 dp) |
| `twouich_phone_act_privacy` | `[180,1126][360,1198]` | 180 × 72 px |
| `twouich_phone_act_changelog` | `[360,1126][540,1198]` | 180 × 72 px |
| `twouich_phone_act_logout` | `[540,1126][720,1198]` | 180 × 72 px |
| `twouich_phone_nav_home` / `search` / `settings` | `[0,1200][720,1280]` | 3 × 240 × 80 px |

Ces quatre raccourcis ne sont pas nécessaires à la navigation et ne doivent plus apparaître ;
seuls les trois onglets bas (Accueil / Parcourir / Réglages) sont conservés dans le shell téléphone.
La version publiée 168 n'est pas modifiée. Le contenu authentifié pendant la mesure était
`Followed (3)`, `Followed Channels (22)`, `502 viewers`, `Niniste`, `Just Chatting`.

#### Historique : les quatre taps ouvraient la bonne activité sur le build local du 05/10

Les taps avaient été vérifiés sur le build local contenant les raccourcis, pas sur la release.
Cette navigation a été retirée du shell car ces quatre boutons étaient superflus ; les écrans
restent accessibles par leurs parcours habituels dans l'application.

#### Le portrait reproduit le § 8.19, avec un vrai flux en marche

Contrôle préalable avant toute mesure paysage, comme l'exige la méthode du § 8.21 :
`ExoPlayer` **0,0-720,405** (16:9 exact), `ChatRecycleView` **0,405-720,1168**, saisie
**0,1168-720,1280**. 405 + 763 + 112 = 1280. Le correctif d'empilement tient donc avec
du contenu réel, pas seulement sur un squelette vide.

#### Le lettrage 16:9 passe enfin du calcul à l'observation

C'est la dette que le § 8.21 assumait explicitement : le lettrage « (~54 px de bandes)
reste un **calcul**, pas une observation ». Avec une session, un flux joue, et
`exo_content_frame` — le cadre réel de l'image — devient mesurable :

| Écran | `ExoPlayer` | `exo_content_frame` (image) | `ChatRecycleView` |
|-------|-------------|------------------------------|-------------------|
| 1280×720 (16:9) | 0,0-1088,720 | **0,54-1088,666** → 54 px en haut, 54 px en bas | 1088,0-1280,608 |
| 1560×720 (19,5:9) | 0,0-1280,720 | **0,0-1280,720** → **aucune bande** | 1280,0-1560,608 |

Les deux dispositions sont celles que le § 8.21 avait mesurées, et le calcul des ~54 px
était **juste**. Trace dans les deux cas :
`interface : telephone (disposition empilee)`. Le seuil `largeur/hauteur < 2,092` se
confirme donc par son effet visible : un 16:9 est bien concerné, un 19,5:9 non.

#### L'appui long sur une carte : mesuré NÉGATIF

L'item d'audit qui restait « une hypothèse, pas un faux positif démontré » est maintenant
**tranché, et dans l'autre sens**. Trois gestes, aucun effet :

| Geste | Activité | Nœuds de menu | Traces `ContextMenu` |
|-------|----------|---------------|---------------------|
| appui long fixe 1200 ms sur une carte | `MainActivity` | 0 | 0 |
| appui long glissé 2 px, 1500 ms | `MainActivity` | 0 | 0 |
| appui long sur la grande carte | `MainActivity` | 0 | 0 |

Et le fait structurel : les champs de carte rapportent **`longClickable: false`**. Le
chemin `K6/d` → `LK6/a` → `K6/d.m` existe dans le dex, mais **l'appui long sur une carte
n'ouvre aucun menu contextuel**. Ce n'est donc pas un faux positif à corriger, c'est un
chemin mort en l'état — à trancher un jour : câbler le gestuel, ou retirer le code.

#### Le chat, enfin avec du vrai contenu

La hauteur de 763 px n'avait été mesurée que sur un flux vide. Rejoué sur un flux
**réellement en marche**, avec les messages qui arrivent :

```
app:id/ExoPlayer         0,0-720,405
app:id/ChatRecyclerView  0,405-720,1168      <- 763 px
app:id/ET_SendMessage    8,25-628,86         <- champ, dans la saisie 1168-1280
```

Neuf lignes de message sont présentes dans le `ChatRecyclerView`, de 720 px de large,
en position relatives au conteneur : `0,268-720,307`, puis `0,307-720,357`,
`0,357-720,407`, `0,407-720,457`… soit des lignes de **50 px**, la première faisant
39 px (son texte est plus court). Elles s'empilent dans les 763 px **sans débordement**.
La correction du § 8.19 tient donc avec du contenu réel : la zone duchat commence exactement sous la vidéo et s'arrête exactement sur la barre de saisie.

Les bornes ci-dessus sont un **instantané** : la liste défile à mesure que les messages
arrivent, et les valeurs absolues des lignes glissent avec elle (on les relit à
`1073740818…`, même espacements). C'est la **structure** — 39 px puis 50 px, 720 px de
large, contenus dans les 763 px — qui est le résultat, pas les valeurs.

Au passage, **troisième confirmation** d'une limite déjà consignée : `uiautomator dump`
ne voit **aucun** message de chat — il ne rapporte que « Envoyer un message ». C'est
`dumpsys activity top` qui les fait apparaître, par les nœuds `app:id/txtMessage`. Toute
mesure du chat doit passer par là.

#### Chat entièrement noir malgré 9 lignes — accepté sur candidat local (05/10)

Le lecteur publie la liste et ses messages dans la hiérarchie, mais la bande peut
rester noire : lire l'arbre n'est pas une preuve qu'Android a dessiné les pixels.
Procédure reproductible : installer le candidat signé, lancer directement un stream,
confirmer `topResumedActivity=PlayerActivity`, capturer l'écran, puis compter les pixels
non noirs dans le rectangle `[0,405)-[720,1168)` ; lire aussi `dumpsys activity top`
pour `ChatRecycleView` et `txtMessage`. Ne pas utiliser la capture prise après
`test-selftest.sh --in-app` sans relancer le lecteur : ce test ramène l'app à l'accueil.

Avant le correctif, le lecteur `niniste` avait neuf nœuds `txtMessage`,
`ChatRecycleView` visible en `[0,405][720,1168]`, mais **549 360 pixels noirs sur
549 360**. La cause repérée dans l'amont est l'alpha du RecyclerView : initialisé à
0, puis le fade `V0()`/son callback de fin le masque. Le candidat téléphone annule
ce fade et force alpha 1/visible dans la disposition empilée ; les branches TV,
PiP et chat replié restent distinctes.

Mesure après installation du candidat : à 12 s, **1 772 pixels non noirs** ; à 47 s,
**20 920 pixels non noirs**. La vue est encore `[0,405][720,1168]`, avec 5 lignes
`txtMessage` au second instant (le flux défile). Cela confirme que les pixels de la
zone sont peints, contrairement au noir uniforme précédent. **Limite** : le comptage
ne prouve pas à lui seul la lisibilité de chaque caractère ; vérifier aussi la capture
à l'écran. Aucun message n'a été envoyé sur Twitch.

Le candidat testé est local, non publié ; l'APK dans `dist/` a ensuite été remis aux
octets publiés (SHA-256 `7edef794d155a64c1f8065ce01a05d00e3bf379a5b9619366200c09b2ad0e261`).

#### Ce que je n'ai pas pu vérifier : les commandes du lecteur

Ni le tap sur l'image ni `DPAD_CENTER` ne font apparaître les contrôles
`exo_play`/`exo_pause`/`exo_ffwd`, qui restent à `0,0-0,0` (GONE) — alors que la trace
confirme la réception du geste (`PlayerActivity: onKeyUp: can do short press:true`).
Les touches `MEDIA_PLAY`/`MEDIA_PAUSE` ne produisent pas davantage de trace lisible.
L'app utilise donc des contrôles qui ne sont pas ceux d'ExoPlayer, ou une couche que
`dumpsys activity top` ne restitue pas. **Non vérifié, donc.** Ce qui est vérifié :
la lecture démarre (`startStream: play()`), le cadre de l'image est correctement posé
(`exo_content_frame` 0,0-720,405) et aucun crash.

#### Fin de campagne

`SELFTEST 31/31` **exit 0**, **0 `FATAL EXCEPTION`** sur toute la session,
`versionCode=166 / v1.0.19`, et surtout **`firstInstallTime` inchangé à 14:13:09** malgré
les trois mises à jour de la journée : la session a survécu, ce qui confirme par la
mesure ce que le § 8.18 établissait au niveau paquet. Orientation restaurée en portrait
(`wm size 720x1280` + `wm density 240`, revérifiés) — `wm size reset` n'ayant pas
suffit.

#### Ce qui reste non couvert

- **L'envoi d'un message de chat** n'a pas été tenté, volontairement : cela publierait
  un message sur Twitch. Le bouton existe, sa voie d'envoi est compilée et verrouillée
  par `test_apk`, mais le geste n'a pas été exercé.
- **L'aperçu audio** au survol d'une carte, et le `MenuBar` de la télécommande, n'ont pas
  été testés.
- Le **tutoriel** n'a été franchi que par retour arrière ; son contenu (captures
  remappées) n'a pas été contrôlé.

### 8.25 Branche edge-to-edge API 35 : première exécution runtime, et sa limite (06/10/2026)

La v1.0.21 a ajouté dans `twouichPhoneWindow` le padding manuel conditionné à
`SDK_INT >= 0x23` — le seul cas où Android 15+ impose l'edge-to-edge malgré
`setDecorFitsSystemWindows(true)`. Jusqu'ici cette branche n'avait jamais été
**exécutée** (limite assumée : « n'a pas été exécutée sur un appareil API 35+ »).
Elle l'est maintenant, sur émulateur ; le contenu réel reste hors champ (ci-dessous).

#### Environnement, monté pour l'occasion

- SDK absent de la machine : installation sur `D:\Android\Sdk` —
  `commandlinetools-win-16111833`, image `system-images/android-35/google_apis/x86_64`,
  AVD `twouich-api35` (Pixel 6), Android 15 (**API 35 REL**), 1080×2400 @420 dpi
  (411 dp → branche téléphone), accélération WHPX. Lancement
  `-no-window -port 5556 -gpu swiftshader_indirect` (5554/5555 sont BlueStacks),
  adb = `emulator-5556` ; adb projet = celui de ScrcpyGUI.
- **Piège Windows** : `sdkmanager` éclate la syntaxe `system-images;android-35;…`
  (le `;` sépare les arguments pour le `.bat`) et refuse « Package system-images not
  found » — il faut le chemin style sdk : `system-images/android-35/google_apis/x86_64`.
  `avdmanager -k` accepte encore les `;`.
- APK release `dist/Twouich_v1.0.21.apk` installé, **SHA-256 revérifié après install**
  (via `pm path` + pull) : `162e460a…0e8b5`, octets publiés.

#### Entrée dans le lecteur sans session

L'accueil est verrouillé (« Login to use the app »), mais le deep link que construit
`RecommendationWorker` ouvre le lecteur directement :

```
am start -a android.intent.action.VIEW -d "channel://com.s0und.s0undtv/startstream/kenbogard"
```

→ `topResumedActivity=PlayerActivity`, logs `interface : telephone (disposition
empilee)`, `chat affiche`, `veille : service de premier plan actif (mediaPlayback)`.

#### La mesure : insets système et bornes de vues se répondent au pixel

| Source | Valeur |
|---|---|
| `dumpsys window` — `InsetsSource type=statusBars` | `frame=[0,0][1080,128]` |
| `dumpsys window` — `type=displayCutout` | `frame=[0,0][1080,128]` |
| `dumpsys window` — `type=navigationBars` | `frame=[0,2337][1080,2400]` |
| `container` (uiautomator) | `[0,0][1080,2400]` — plein écran, decorFits **ignoré** |
| `ExoPlayer` | `[0,128][1080,735]` — top **= 128 = inset haut exact** |
| `SendMessageWindow` | `[0,2169][1080,2337]` — bottom **= 2337 = bord bas exact** |

Le padding appliqué au conteneur vaut donc `(0, 128, 0, 63)` = union
`systemBars | displayCutout` que la branche calcule : **ni cumul** (256 px apparaîtrait
si decorFits avait aussi agi), **ni recouvrement** (0, barres par-dessus la vidéo, si le
`if-lt 0x23` avait sauté). Référence du régime opposé, même jour sur BlueStacks API 33 :
container **inset** `[0,36][720,1280]`, padding nul — les deux régimes se lisent côte à
côte. Santé : `SELFTEST 31/31` **exit 0**, **0 `FATAL EXCEPTION`**.

#### Ce qui n'a PAS été validé : le contenu réel (flux + chat)

Sans session Twitch, l'app ne demande **aucune donnée de flux** : aucune socket ouverte
par le uid de l'app dans `/proc/net/tcp` à l'instant de la mesure, et
`RecyclerView: No adapter attached` (le chat IRC authentifié n'a jamais branché son
adaptateur) ; capture d'écran noire, zéro mouvement sur 4 frames à 3 s d'intervalle.
Le réseau de l'app fonctionne par ailleurs (le `SELFTEST 31/31` au démarrage s'est
exécuté).

La session BlueStacks n'est pas transférable — **quatre voies mesurées, toutes
bloquées** :

- `adb backup` : dialogue de consentement accepté sur l'appareil, fichier final de
  **47 octets** = en-tête `ANDROID BACKUP` seul. Règle Android 12+ : une app qui cible
  API 31+ (Twouich cible 35) est exclue d'`adb backup`, **quel que soit**
  `allowBackup` — les `flags` du paquet montrent pourtant `ALLOW_BACKUP`.
- `run-as` : cassé sur cette image (adbd en uid 2000, `setegid(AID_PACKAGE_INFO)`),
  indépendamment du flag debuggable de l'app.
- `adb root` : annonce « restarting adbd as root » mais `id` reste `uid=2000(shell)`
  sur les **deux** serials (`emulator-5554` et `127.0.0.1:5555`).
- aucun `su` (`/system/{xbin,bin}/su`, `/sbin/su` absents) ; SELinux `Disabled` ne
  compense pas la DAC : `Permission denied` sur `shared_prefs`.

**Conséquence assumée** : la branche d'insets est validée en API 35, le rendu du flux
et du chat en API 35 reste à faire avec une session saisie à la main — `LoginActivity`
(WebView Twitch) prête derrière un miroir `scrcpy -s emulator-5556`. Au moment de cette
mesure, rappeler le piège du § 8.24 : `uiautomator dump` ne voit **jamais** les messages
de chat ; ici de toute façon l'adaptateur n'est jamais monté (mesure faite sur les
bords des vues et sur `/proc/net/tcp`, pas sur l'absence de texte).

#### Recette réutilisable

```bash
# une fois : SDK sur D:\Android\Sdk (cmdline-tools dézipés dans cmdline-tools/latest)
export ANDROID_HOME='D:\Android\Sdk'
$ANDROID_HOME/cmdline-tools/latest/bin/sdkmanager.bat "system-images/android-35/google_apis/x86_64"
$ANDROID_HOME/cmdline-tools/latest/bin/avdmanager.bat create avd -n twouich-api35 \
  -k "system-images;android-35;google_apis;x86_64" -d pixel_6 --force
# lancement détaché (PID à garder), port libre imposé :
emulator.exe -avd twouich-api35 -port 5556 -no-window -no-audio -no-boot-anim \
  -gpu swiftshader_indirect -no-snapshot
# preuves :
adb -s emulator-5556 shell dumpsys window | grep -E "type=(statusBars|navigationBars|displayCutout)"
adb -s emulator-5556 shell uiautomator dump /sdcard/ui.xml   # bornes des vues
adb -s emulator-5556 exec-out screencap -p > f.png           # rendu réel (SwiftShader)
```

### 8.26 Rotation en cours de lecture et clavier : les deux défauts UX téléphone, corrigés et mesurés (06/10/2026)

Capture utilisateur à l'appui (vidéo en haut, chat, barre « Envoyer un message », clavier tout en
bas), deux défauts rapportés sur le Xiaomi `24095PCADG` (1220×2712 @520 dpi, Android 16) :

1. **Au passage portrait → paysage en cours de lecture**, la vidéo se retrouvait au milieu de
   l'écran et le chat « n'importe comment ».
2. **Quand on tape un message**, la barre de saisie devait monter **au-dessus du clavier** — elle
   restait sous les touches (l'échec du § 8.11, 913 px sous la première touche).

**État avant (mesuré, build 169)** :

- Rotation (`wm size 2712x1220`, § 8.10) : vidéo `0,130-2712,816` — hauteur 686 **figée**, le 16:9
  du portrait —, chat `0,816-2712,960` (lambeau de 144 px), saisie `0,960-2712,1168` pleine
  largeur. C'est la **branche portrait appliquée avec des dimensions périmées** :
  `onConfigurationChanged` arrive **avant** la re-mesure, la disposition lit encore l'ancienne
  géométrie.
- Clavier ouvert : IME `frame=[0,1687][1220,2712]`, saisie restée `0,2452-1220,2660` — 913 px sous
  les touches. La fenêtre est **edge-to-edge** (cible 35) : `adjustResize` ne redimensionne plus
  rien, l'inset doit être consommé par l'app (§ 8.11).

**Leçon centrale — les insets IME ne rendent RIEN sur ce Xiaomi.** `getRootWindowInsets()` **et**
`setOnApplyWindowInsetsListener` renvoient 0 clavier ouvert, prouvé par les traces logcat
(`clavier : disposition posee` sans `clavier : saisie remontee`). La seule source fiable de la
hauteur du clavier est **`getWindowVisibleDisplayFrame(Rect)`** : c'est elle qui fait foi, partout
dans cette correction.

**Piège de `RelativeLayout` payé** : sur ce conteneur, l'**ancre** (le `bottomMargin` du chat =
hauteur de la saisie) gagne sur la hauteur fixe — modifier la seule `height` du chat ne le
raccourcit **pas**. Il faut **deux** mouvements coordonnés : ajouter la marge clavier au
`bottomMargin` du chat **et** réduire sa hauteur d'autant (plancher 0).

**Correction livrée (v1.0.23 / 170)** : nouvelle classe `PhoneLayoutWatch`
(`OnGlobalLayoutListener` + `OnApplyWindowInsetsListener`, garde `(lastW, lastH, lastVb)` où
`lastVb` = `Rect.bottom` de la frame visible — sans garde, chaque `setLayoutParams` relance la
disposition et boucle). L'épilogue `:twouich_phone_epilogue` de `twouichPhoneStackedLayout` calcule
la marge clavier par frame visible (`marge = (y de la vue + hauteur parent - paddingBottom) -
visibleFrame.bottom`, appliquée si `> 0`) : saisie `bottomMargin += marge`, chat `bottomMargin +=
marge` **et** `height -= marge`. **La vidéo n'est jamais touchée.** La veille est posée une seule
fois (garde sur champ `twouichLayoutWatch`) et renvoie par `twouichPhoneRelayout()`.

**État après (mesuré au pixel, build v1.0.23 installé par `install -r`)** :

| Situation | Vidéo | Chat | Saisie | Verdict |
|---|---|---|---|---|
| Clavier ouvert (1220×2712) | `0,130-1220,816` | `0,816-1220,1479` | `0,1479-1220,1687` | saisie **collée au clavier** (`1687` = bord haut de l'IME) — conforme à la capture jointe |
| Clavier fermé | `0,130-1220,816` | `0,816-1220,2452` | `0,2452-1220,2660` | empilement portrait d'origine, inchangé |
| Paysage (`wm size 2712x1220`) | `0,130-1845,1168` (1845×1038 = **16:9 exact**) | `1845,130-2712,960` | `1845,960-2712,1168` | côte à côte, vidéo pleine hauteur utile |

**Recette clavier sur ce MIUI** (pièges rencontrés) : `input tap 200 2540` **deux fois** ouvre la
saisie (le premier tap ne fait que révéler les contrôles) ; le tap sur la vidéo **ne ferme pas** le
clavier ; `keyevent 4` (BACK) le ferme ; `keyevent 111` (ESC) ferme le player. Orientation toujours
forcée par `wm size` (§ 8.10), restaurée par `wm size reset` — jamais `wm size reset` sur BlueStacks,
appareil différent (§ 8.21).

**Preuves** : capture `work/captures/10-clavier-saisie-170.png` ; dumps de bornes
`work/tmp/ime-v3.txt`, `work/tmp/land-fixed.txt`, `work/tmp/ime-final2.txt`. Batterie § 5 verte
(`test_smali_branches` **73/73** dont la section 22 rotation/veille/clavier, `test_apk` verrou
« rotation et clavier : veille et épilogue IME compilés », `ALLOW_UPDATE_JSON_LAG=1` car
`update.json` reste en 169/v1.0.22 tant qu'aucune release n'est demandée). Traces logcat
`clavier :` / `veille :` laissées dans le livrable, cohérentes avec la trace
`interface : telephone`.

**Verrou de non-régression (07/10/2026)** : `bash patch/device-ui.sh ime` rejoue la comparaison
à la demande — il lit le cadre du clavier dans `dumpsys window -a` (ligne `type=ime`, la source
du § 8.11), les bornes de la saisie dans l'arbre `uiautomator` (id `SendMessageWindow`, repli
sur l'invite « Envoyer un message »), et sort **1** si l'intersection des deux rectangles n'est
pas vide — un barreau qui **chevauche** le bord du clavier est un défaut même si son haut reste
au-dessus, seul `masque=0` est conforme. Les quatre états sont nommés : sous (sortie 1, avec
l'écart au bord **et** les pixels masqués), dessus (0), clavier fermé (0, « non mesuré »),
clavier ouvert sans saisie (0, « non concluant »). Verrouillé par `test_device_ui.sh`
(**61 → 74 vérifications**, section 8) sur les scénarios `FAKE_IME=sous|dessus|ferme|sans` du
double `fake-adb.py`, qui rejouent les mesures réelles : `sous` = le défaut du § 8.11
(barre `[0,2600][1220,2712]` sous un cadre `[0,1687][1220,2712]` → 913 px, 112 px masqués),
`dessus` = l'état corrigé du § 8.26. **Mordance par mutation** : le seuil `masque > 0` remplacé
par `> 999` fait échouer 4 vérifications dont le verdict lui-même ; restauré, 74/74.

**Validé en direct sur le Xiaomi (07/10/2026)**, deux états, chaque ligne de l'outil confrontée au
dump brut. Clavier ouvert : `frame=[0,1687][1220,2712]` et `saisie [0,1479][1220,1687]` **au pixel
près** les lignes `InsetsSource … type=ime` de `dumpsys window -a` et `SendMessageWindow` de
`uiautomator` — verdict « ✓ au-dessus », 208 px d'écart, 0 masqué, exit 0. Clavier fermé (BACK) :
« clavier fermé — non mesuré », exit 0. **Deux pièges trouvés par ce live, corrigés** :

- **`visibleFrame=` se termine par `frame=`.** Clavier fermé, le brut rapporte `frame=[0,0][0,0]`
  mais **`visibleFrame=[0,2556][1220,2712]` non nul** : lire ce dernier ferait passer un clavier
  fermé pour un clavier ouvert de 156 px. `ime_frame` retire désormais `visibleFrame=…` avant
  d'extraire `frame=`, en plus du garde `visible=false` et du test de hauteur (trois barrières).
- **L'invite « Envoyer un message » vit dans l'attribut `hint`**, le `text` du champ valant `« , »` :
  le repli de `composer_node` (quand l'id est masqué) qui cherchait dans `text` seul ne trouvait
  **jamais** rien sur un vrai appareil — chemin mort que seule la mesure a révélé. Il cherche
  désormais `(text|hint)`. Le scénario `FAKE_IME=invite` le verrouille (id absent, invite en
  `hint`) : `test_device_ui.sh` **74 → 77 vérifications**.

**Étendu au cas paysage (07/10/2026)** : `ime` vérifie désormais trois points — (1) la saisie au-
dessus du clavier ; (2) **sans jamais chevaucher la vidéo** (id `ExoPlayer`, repli
`exo_content_frame` — id et bornes `[0,130][1220,816]` **validés en direct** sur le Xiaomi avant
son débranchement) ; (3) **dans sa colonne en paysage** : `x ≥` bord droit de la vidéo, sans
dépasser la fenêtre (id `container`, `[0,0][1220,2712]` mesuré), dans l'étendue verticale de la
vidéo. L'orientation vient de la **géométrie du `container`** (`largeur > hauteur`, la branche
qu'applique réellement le code) et **pas** du `rotation` de l'arbre — resté à 0 sur un paysage
simulé par `wm size` (§ 8.10). Trois scénarios verrouillés, calés sur les mesures du § 8.26 :
`paysage` (vidéo 1845×1038 à gauche, saisie `[1845,960][2712,1168]` dans sa colonne → conforme),
`paysage-dehors` (**la régression de rotation** : branche portrait, vidéo et saisie pleine
largeur — aucun chevauchement mais colonne quittée, c'est ce verrou qui la voit), `chevauche`
(la vidéo débordant sur la saisie, recouvrement mesuré 1220×48 px). `test_device_ui.sh`
**77 → 88 vérifications** ; **mordance** : chevauchement neutralisé + cadrage paysage désactivé →
7 échecs nommés ; restauré, 88/88. **Limite assumée** : le cas paysage n'a pas pu être rejoué **en
direct** (téléphone débranché pendant la session) — les ids et le portrait sont validés live, la
géométrie paysage provient des mesures d'appareil du § 8.26 ; la relecture live paysage reste à
faire quand l'appareil revient (`wm size 2712x1220`, ouvrir le compositeur, `ime`, puis
`wm size reset`).

**Colonne de chat vérifiée à son tour (07/10/2026)** : le volet 3 de `ime` refuse tout
recouvrement **chat × vidéo** et **chat × saisie** (mêmes intersections que les volets 1 et 2,
helper partagé `rect_overlap`), et impose au chat la **même colonne** qu'à la saisie en paysage.
Identité de la vue lue dans le greffon et les layouts (classe `com.s0und.s0undtv.chat.ChatRecyclerView`,
id `ChatRecycleView` — motif `ChatRecycl` qui couvre l'orthographe sans « r ») — **pas revérifiée
en direct** (téléphone débranché). Scénarios calés sur les mesures du § 8.26 : `paysage`
(chat `[1845,130][2712,960]` → conforme), `paysage-dehors` (chat pleine largeur → colonne
quittée, en plus de celle de la saisie), `chat-video` (145×830 px de recouvrement) et
`chat-saisie` (867×208 px). `test_device_ui.sh` **88 → 99 vérifications** ; **mordance** : `chat_node`
rendu aveugle → 10 échecs nommés ; restauré, 99/99. Le harnais tourne dans la CI à chaque push
et chaque release (branche le 07/10, verdict `88/88` observé dans le log du run `37583376296`).

### 8.27 Appui long et PiP : le geste, ses coordonnées, et la sortie d'incrustation (24/10/2026)

**L'appui long s'injecte avec un `swipe` immobile** — c'est le seul moyen sans instrumenter
l'application :

```bash
ADB="/c/Program Files/BlueStacks_nxt/HD-Adb.exe"; S=emulator-5554
"$ADB" -s $S shell input swipe 57 71 57 71 800     # appui long de 800 ms en (57,71)
```

Un `input tap` ne déclenche PAS un `OnLongClickListener` (durée nulle). En dessous de ~500 ms,
Android ne le voit pas non plus. **800 ms** est passé sur BlueStacks comme sur le téléphone.

**Piège de coordonnées (payé)** : `dumpsys activity top`, dans sa section `View Hierarchy:`, affiche
les positions **relatives au parent** (`mLeft`/`mTop`), pas les coordonnées écran. La pastille de
points y apparaît `12,12-103,58` alors qu'à l'écran elle est à `y=48` (parent `container` décalé de
36 px par la barre d'état) : un appui long à `(57,35)` tombe dans la barre d'état et ne fait rien.
Prendre les bornes dans `uiautomator dump` (coordonnées écran) ou ajouter l'origine du parent.

**Preuve d'un masquage** : `dumpsys activity top | grep twouich_phone_points` donne l'état de la vue
(`V…` visible, `G…` gone) et ses bornes — c'est plus fiable qu'une capture pour dire *pourquoi* une
pastille est absente. Les traces du greffon disent la raison sur passage : `points : pastille
masquee (choix)` ou `(incrustation)`.

**Sortie d'incrustation sur BlueStacks** : les contrôles du PiP (engrenage, croix, agrandir)
n'apparaissent qu'au premier tap dans la fenêtre et disparaissent en ~3 s ; deux taps enchaînés
(`input tap` puis `input tap` sur l'icône « agrandir ») n'ont pas été rejoués avec succès dans cette
session. Ce qui marche à coup sûr : `am force-stop com.s0und.s0undtv` (le PiP meurt avec
l'activité), puis relancer et rouvrir le direct — la préférence d'affichage survit, ce qui prouve
la persistance mais **pas** le retour immédiat à la sortie du PiP.
