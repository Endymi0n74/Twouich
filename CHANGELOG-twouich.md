# Journal des modifications — Twouich

## v1.0.31 — 11 décembre 2026

> **Publié le 11 décembre 2026** (`versionCode 178`) : dernière version de maintenance. Aucun changement de comportement de l'application ; sûreté de la signature, nettoyage et découpage du code. APK : `Twouich_v1.0.31.apk` (SHA-256 annoncé dans la release).

- **Une mauvaise clé ne peut plus publier.** `patch/build.sh` signe dans `work/build`, contrôle zipalign, les schémas v1+v2+v3 et `CERT_SHA256`, puis seulement ensuite remplace `dist/`. Une autre clé arrête le build (code 1) sans nouveau livrable ; l'APK déjà présent reste intact.
- **Le dossier de travail se nettoie.** `patch/clean-work.sh` simule par défaut et supprime sur `--apply` ; `dist/`, `keys/`, `tools/` et les APK amont sont protégés. Test 73/73.
- **`patch.py` est découpé.** Le CLI fait 127 lignes et appelle `patch/patchlib/` (`greffon`, `identite`, `telephone`, `controles`, `constants`, `common`). Le livrable garde ses octets.
- **`dist/` se vérifie d'un bloc.** `patch/check-dist.sh` relit la signature de chaque APK puis le compare à l'asset de sa release (4/4). Test hors ligne 27/27 ; le garde de signature est couvert par 37/37.

## v1.0.30 — 10 décembre 2026

> **Publié le 10 décembre 2026** (`versionCode 177`) : version de maintenance. Aucun changement de comportement de l'application ; outillage de test, reproductibilité et documentation. APK : `Twouich_v1.0.30.apk` (SHA-256 annoncé dans la release).

- **Une seule liste de tests.** `patch/tests/tests.txt` remplace les copies dispersées dans la CI, le job radar, `test_script_paths.py` et `AGENTS.md`. `run_tests.py --check` refuse un test orphelin et tout workflow qui nommerait un test en direct ; `test_run_tests_check.py` prouve que ce garde échoue puis repasse. La CI joue 14 tests, sans appareil ni signature.
- **La reproductibilité se vérifie en une commande.** `patch/check-reproducible.sh` copie le livrable, reconstruit, compare les octets et relit zipalign + signatures v1/v2/v3 ; un build non signé est refusé. Le build nettoie aussi le `.idsig` laissé par uber-apk-signer.
- **Le self-test n'est plus compté comme une pub.** L'analyseur et le compteur live excluent la fixture `623 -> 328 … 3` par horodatage et PID — le décalage mesuré est de 1 ms. `test_analyzer.sh` couvre les cas (20/20) ; le run de 180 s rend `0 playlist / 0 retrait / 0 erreur` et `❓ AUCUNE playlist nettoyée`. Les deux pièges (self-test, verrou sécurisé) sont documentés dans `TEST-DEVICE.md`.
- **Ménage des scripts.** `patch/device-ui.sh` et `patch/normalize_apk.py` perdent leur code mort ; les tests suivent la liste unique. Aucun changement du lecteur, de l'anti-pub, de l'interface TV ou téléphone.

## v1.0.29 — 9 novembre 2026

> **Publié le 9 novembre 2026** (`versionCode 176`) : correctif du lecteur téléphone. APK publié : 11 323 517 o, SHA-256 `27f13bee1cb1c0457a86201f4c47491e4da9fc392e745c70099eafd76d706936`.

- **Vidéo portrait revenue au 16:9 pleine largeur.** L'essai « au moins la moitié de l'écran » (minimum de 1 356 px avec `resize_mode="zoom"`) agrandissait l'image ~2× et recadrait la moitié des côtés : rendu cassé. Le minimum et le zoom sont retirés ; la vidéo reprend la hauteur calculée depuis la largeur, image entière, sans bandes ni recadrage. Mesure sur le Poco : `ExoPlayer [0,130][1220,816]` = 686 px, chat `[0,842][1220,2452]`, Options `[1057,2478][1213,2634]`.
- **PiP masqué par défaut**, toujours accessible par le bouton Options (`⋮`) ; un second appui le masque à nouveau. Vérifié sur l'appareil : absent du dump par défaut, visible après Options.
- **Lecture maintenue écran éteint et au retour au bureau.** Le garde `onStop()` ne démonte plus les lecteurs quand l'activité ne se termine pas et ne change pas de configuration (`if-eqz` sur `isFinishing` puis `isChangingConfigurations`). Mesures : HOME → journal `lecture maintenue (ecran eteint ou bureau)`, `state=PLAYING`, service `PlayerKeepAlive` au premier plan `mediaPlayback`, aucun `setStreamEndDone` ; écran éteint → `AudioTrack state:started`, playlist filtrée toutes les 2 s.
- **Tests** : `test_smali_branches.py` **90/90**, `check_phone_geometry.py` OK, `test_apk.py` → **livrable conforme**. Mode TV intact.

## v1.0.28 — 25 octobre 2026

> **Publié le 25 octobre 2026** (`versionCode 175`) : tag `v1.0.28`, release avec l'APK et `changelog.html`, `update.json` poussée après la publication. APK publié : 11 323 517 o, SHA-256 `62323f5b43caeca3f91a0677b1f44ab49d94e93bdf3e9bf0b3aeeff0f2e1571f`. Ce correctif porte sur le retour dans le lecteur téléphone ; c'est la version appuyée sans les points.

- **Le retour dans le lecteur ne masque plus la saisie.** Sur téléphone, un appui sur RETOUR dans le lecteur ne cache plus la barre « Envoyer un message » ; le lecteur reste ouvert, le chat reste visible, et le champ garde son brouillon quand il est focalisé. Un second RETOUR sort du lecteur vers la chaîne d'origine.
- **Derrière ce correctif, deux causes distinctes.** Le garde `onKeyDown` donnait la touche à la branche TV sur téléphone (donc `setVisibility(8)` sur la saisie, consommation de la touche, plus de journal « RETOUR »), et le champ avait un `OnKeyListener` amont qui vidait le brouillon puis appelait `K1(false)` sans garde — plantage `NullPointerException` quand le lecteur n'est pas ouvert. Les deux sont corrigés sur le bytecode livré : la touche revient à `onKeyDown` téléphone (et nulle part ailleurs), et `K1` n'est plus atteint sur RETOUR.
- **Preuves hors appareil** : `test_smali_branches.py` **84/84** verrous (dont les deux sommets `if-eqz v0, :twouich_back_phone` dans `onKeyDown` — inverse du bon sens — et les branches `if-eqz v1, :invoke` / `if-eqz v0, :invoke` dans `twouichPhoneBack` — inverse de la porte dérobée), le sélecteur de méthode de retour `twouichPhoneBack` présent dans le dex livré, et l'invariant « source unique TV » : le patch n'écrit jamais `OnKeyListener` sur `SendMessageWindow` (appui de test : substituer un garde `if-nez` sur la méthode montée fausse le test).
- **Validé sur BlueStacks (v1.0.28, `install -r`)**. Clavier ouvert, champ focalisé : journal `RETOUR : clavier ferme, barre de saisie conservee`, clavier refermé, `topResumedActivity` reste `PlayerActivity`, `SendMessageWindow [0,1184][720,1280]` et champ `[12,1198][558,1265]` inchangés, texte `brouillonRETOUR` conservé, **0 FATAL**. Sans clavier : `RETOUR : rendu a la chaine d'origine (touche non consommee)` et sortie du lecteur vers `MainActivity`. Réouverture de la chaîne : barre de nouveau présente avec son texte d'invite. `ALLOW_UPDATE_JSON_LAG=1 python patch/tests/test_apk.py` → **livrable conforme**.

## v1.0.27 — 25 octobre 2026

> **Non publiée.** Correctif du retour dans le lecteur téléphone — le garde `onKeyDown` seul. Conservé dans `dist/` comme étape intermédiaire du build ; le livrable portant cette correction est la v1.0.28.

## v1.0.26 — 24 octobre 2026

> **Publié le 24 octobre 2026** (`versionCode 173`) : tag `v1.0.26`, release avec l'APK et `changelog.html`, `update.json` poussée après la publication. APK publié : 11 323 517 o, SHA-256 `ae82fbacc1a72331cd03def99ad46e8dcacb6e2b7d3a35f95e8b1705a7705c80`. Le repli `BASELINE_URL` de `patch/build.sh` (dernière release publiée, l'asset amont `beta_144` ayant disparu) est réparé dans la même passe : un clone neuf reconstruit à nouveau, et la CI repasse au vert.

- **Les points de visionnage sont retirés.** Le compteur de la v1.0.25 inventait ses chiffres : une minute de lecture y valait un point, alors que les points de chaîne Twitch ne se gagnent pas ainsi et que l'application n'embarque ni GQL/Helix ni jeton pour les lire. La pastille, le compteur, la cadence et l'appui long disparaissent — greffons `WatchPoints`, `PointsTicker`, `PointsLongPress`, vue de la rangée de saisie et méthodes du lecteur. La rangée de saisie retrouve exactement le champ, la flèche d'envoi et les options du lecteur.
- **Le défaut de la v1.0.25 publiée disparaît avec la fonctionnalité.** L'APK publié sous `v1.0.25` embarquait `PointsTicker.run()` appelant `PlayerActivity.twouichPhonePointsTick()`, méthode **absente du dex** : `NoSuchMethodError` au premier tir, quinze secondes après le début de lecture. `remove_phone_points()` nettoie aussi un arbre de travail réutilisé et échoue bruyamment s'il reste une trace ; deux contrôles verrouillent l'absence (aucune classe de points dans le dex livré, plus aucune vue dans le layout).
- **Le reste de la v1.0.25 est inchangé** : lecteur téléphone (chat sombre, PiP circulaire, saisie en pastille), fiche chaîne, géométrie portrait/paysage, identité visuelle et anti-pub. Le mode TV reste intact.

## v1.0.25 — 24 octobre 2026

> **Publié le 24 octobre 2026** (`versionCode 172`) : tag `v1.0.25`, release avec l'APK et `changelog.html`. APK publié : 11 327 613 o, SHA-256 `23d23872acb51c7127abf2621f61595591d0f4eae0b58dddcbcfcc965c4b5e4c`. Cette version est **remplacée par la v1.0.26**, qui retire les points (voir ci-dessus) ; son asset reste publié parce qu'il sert de référence de reconstruction à `patch/build.sh` (`BASELINE_URL`).

- **Les points de visionnage arrivent sur téléphone** (retirés en v1.0.26) : une minute regardée valait un point, par chaîne, dans une pastille posée sur la rangée de saisie. Le compteur était local et ne lisait aucun point réel de Twitch.

## v1.0.24 — 24 octobre 2026

> **Publié le 24 octobre 2026** (`versionCode 171`) : tag `v1.0.24`, release avec l'APK et `changelog.html`, `update.json` poussée après publication (`ReleaseDate` = `publishedAt`, `2026-10-23T22:47:12Z`). APK publié : 11 327 613 o, SHA-256 `517af65c48e374665b3638b2e860524f0894bfee6388e28c182cba07261571f9` — **identique aux octets servis**, et aux octets relus sur l'appareil après `adb install -r`. `check-release.sh` vert sur les quatre étages. **Limite de la chaîne, nouvelle et durable** : l'amont a **supprimé** son asset `S0undTV/releases/download/beta/beta_144.apk` (404 le 24/10, aucun instantané d'archive) ; la CI ne peut donc plus reconstruire, et ce livrable vient du build local à partir de la copie cachetée dans `work/upstream/`, vérifiée par l'empreinte épinglée de `patch/build.sh`.

- **Les points de visionnage arrivent sur téléphone.** Une minute regardée vaut un point, par chaîne, et la pastille s'affiche en haut à gauche de la vidéo (`0 pt`, `12 pts`). Tout reste sur l'appareil, dans les préférences privées de l'application : aucune session Twitch n'est nécessaire et rien n'est envoyé nulle part. Le compteur suit la lecture (rafraîchi toutes les 15 s) et reprend là où il s'était arrêté après une mise à jour.
- **Le lecteur et la fiche chaîne prennent les codes de Twitch mobile.** Sur téléphone uniquement : panneau de chat en surface sombre à coins supérieurs arrondis avec 8 dp de respiration sous la vidéo, bouton picture-in-picture circulaire, champ de saisie en pastille, fiche chaîne en surface sombre avec avatar rond et boutons pilule. La télévision garde son rendu d'origine, vérifié ressource par ressource (`layout-sw600dp`, `layout-sw540dp`, `layout-television`) et à l'écran en 1920×1080.
- **Les listes du lecteur perdent leurs coins droits.** Hauteur, qualité, vitesse de lecture et chapitres de VOD passent de 2 dp — invisibles à l'œil — à 14 dp : les panneaux qui s'ouvrent sur le chat se lisent enfin comme des cartes. Le rayon est posé côté téléphone seulement ; la TV retrouve les 2 dp d'origine.
- **Le secours anti-pub ne sert plus la playlist brute.** Sept conditions étaient inversées dans le repli : quand le filtre principal échouait, l'app rendait la playlist publicitaire telle quelle. Mesuré sur un pod réel : 2 578 octets remplacés par 15 674 octets de contenu propre, `ads_out=false`. La chaîne est désormais connue dès l'ouverture du lecteur — deep link compris — pour que le repli n'ait pas à la deviner.
- Aucun message n'a été envoyé et aucune session n'a été perdue pendant la validation (`adb install -r`).

## v1.0.23 — 6 octobre 2026

> **Publié le 6 octobre 2026** (`versionCode 170`) : tag `v1.0.23`, release avec l'APK et `changelog.html`, CI signée verte (run `37537323787`), annonce `update.json` poussée après publication (`ReleaseDate` = `publishedAt`, `2026-10-06T21:56:57Z`). APK publié : 11 265 379 o, SHA-256 `144b440cb162a0603146907a3ac70e0773853c3874af0dff11c228ad4b183309` — **identique aux octets servis et au build local** (septième release reproductible de suite). Vérifié sur le Xiaomi de référence avant publication ; `dist/Twouich_v1.0.22.apk` (`d041dbef…`) inchangé.

- **La rotation pendant la lecture ne disloque plus le lecteur téléphone.** Au passage portrait → paysage, la vidéo garde un 16:9 exact (`1845×1038` dans un écran 2712×1220 simulé) et le chat avec la barre de saisie se rangent en colonne à sa droite — la branche paysage est rejouée avec la géométrie **re-mesurée**, au lieu de la configuration périmée que `onConfigurationChanged` trouvait encore en place.
- **La barre « Envoyer un message » monte au-dessus du clavier.** Mesurée collée au bord haut de l'IME (`y=1687` avec un clavier ouvert jusqu'à 2712), avec le chat qui se raccourcit d'autant ; clavier fermé, l'empilement portrait d'origine est inchangé. La fenêtre étant edge-to-edge (cible 35), `adjustResize` ne suffit pas — et **les insets IME ne rendent rien sur ce MIUI** : la hauteur du clavier est lue par `getWindowVisibleDisplayFrame`, seule source fiable mesurée sur l'appareil. Une veille de disposition (`PhoneLayoutWatch`) rejoue la géométrie à chaque changement de frame visible, avec garde anti-boucle.
- Aucun message n'a été envoyé pendant la validation ; aucune session n'a été perdue (`adb install -r`, `firstInstallTime` préservé). Détail des mesures et recettes : `DEVICE-JOURNAL.md` § 8.26.

## v1.0.22 — 6 octobre 2026

> **Publié le 6 octobre 2026** (`versionCode 169`) : tag `v1.0.22`, release avec l’APK et `changelog.html`, CI signée verte (run `37510883456`), annonce `update.json` poussée après publication (`ReleaseDate` = `publishedAt`, `2026-10-06T18:23:36Z`). APK publié : 11 265 379 o, SHA-256 `d041dbef874bd0b4e94b146d82834750f5fd95c88883d5c37b9beca143b83bab` — **identique aux octets servis, et reproduit par le build local** ; la CI a revérifié `local = servi`. Le build nettoie aussi un descripteur smali invalide (`startActivity(v0)V`) hérité de l’ancienne greffe, qui empêchait `apktool b` sur un arbre réutilisé.

- **La page « Application info » décrit enfin la version Twouich installée.** Version name, version code, branche et date de build sont harmonisés avec le manifeste dans les Réglages, l'écran debug, le lecteur et les deux côtés du comparateur qui ouvre les Nouveautés.
- **La rangée de quatre raccourcis superflus disparaît de l'accueil téléphone.** À propos, Vie privée, Nouveautés et Déconnexion ne sont plus dupliqués au-dessus de la navigation ; Accueil, Parcourir et Réglages restent disponibles.

## v1.0.21 — 6 octobre 2026

> **Publié le 6 octobre 2026** (`versionCode 168`) : tag `v1.0.21`, release avec l’APK et `changelog.html`, annonce `update.json` poussée après publication (`ReleaseDate` = `publishedAt`, `2026-10-06T07:35:35Z`). CI signée verte. APK publié : 11 269 475 o, SHA-256 `162e460a617f6e1e2a4935c43385afe85af7a9b5b4eacd4b8ccbb314c500e8b5` — **identique aux octets servis, et reproduit par le build local** : `check-release.sh` vert sur les quatre étages (livrable → `update.json` → tag → octets servis). La recette canonise `onResume` (restore → keepalive → empilement, une seule fois) et conserve la relecture du rappel de focus, ce qui rend le build idempotent : un second passage ne change plus un octet.

- **Le lecteur téléphone respecte de nouveau les barres système.** La géométrie vidéo/chat/compositeur tient compte de la zone utilisable et de la hauteur réelle du compositeur ; le layout TV reste inchangé. Vérifié sur BlueStacks Android 13. La branche edge-to-edge Android 15+ est ajoutée, mais n’a pas été exécutée sur un appareil API 35+.
- **Les options du lecteur sont accessibles depuis le compositeur.** Le bouton ouvre la grille de commandes upstream existante, sans ajouter de chemins d’action parallèles. Vérification visuelle/arbre faite ; Follow et SendMessage n’ont pas été activés et aucun message n’a été envoyé.

## v1.0.20 — 5 octobre 2026


> **Publié le 5 octobre 2026** (versionCode 167) : tag `v1.0.20`, release « Twouich v1.0.20 » avec l'APK et `changelog.html`, annonce `update.json` poussée après la release (`ReleaseDate` = `publishedAt`, `2026-10-05T18:06:17Z`). Livrable 11 265 296 o, SHA-256 `3b31a5c0fc10364ab70af39540f4ceafbb5e71f31323cd538bb7b25fce3b0085` — identique aux octets servis, CI signée verte.

- **Le chat reste visible pendant la lecture sur téléphone.** Le fondu amont ramenait son opacité à zéro, laissant une zone noire malgré les messages présents. Le lecteur téléphone garde désormais le chat opaque et visible ; l'affichage TV conserve son comportement d'origine.

## v1.0.19 — 5 octobre 2026

> **Publié le 5 octobre 2026** (versionCode 166) : tag `v1.0.19` poussé sur `4144054`, job CI « build signé + publication » **vert** (tests, secrets, keystore restauré, signature v1+v2+v3, release « Twouich v1.0.19 » avec l'APK et `changelog.html`, contrôle par la CI de ses propres octets servis), annonce `update.json` poussée **après** la release avec `ReleaseDate` = `publishedAt` exact `2026-10-05T12:39:02Z`. Livrable 11 260 648 o, SHA-256 `7edef794d155a64c1f8065ce01a05d00e3bf379a5b9619366200c09b2ad0e261` — **identique au digest de l'asset publié** (cinquième release reproductible de suite). `check-release.sh` **exit 0 sur les quatre étages**. Cette version corrige aussi une divergence introduite pendant la v1.0.18 : `dist/` contenait alors des octets différents de l'asset publié, ce que `check-release.sh` a correctement refusé.

- **Le parcours de mise à jour a été rejoué pour la première fois, de la 164 à la 165, sur un appareil réel.** La 164 est précisément l'APK cassé sur Android 14+ (service de premier plan sans type, tué dans `onCreate`), donc la route ne se joue qu'en API 33 ou moins. Les cinq points passent : dialogue automatique, `S0undTV_AutoUpdateSrv onStartCommand: …/v1.0.18/Twouich_v1.0.18.apk` après appui, pose de la 165, **octets installés = octets publiés** (`2d5a88e3…`, 11 260 648 o, relus sur l'appareil *et* localement), et relance muette sans boucle. Le contrôle le plus parlant : `firstInstallTime` n'a pas bougé quand `lastUpdateTime` a avancé de quatre minutes — **mise à jour en place, données survivantes**. Trois enseignements, tous consignés : **aucune session n'est requise** (le dialogue est apparu sans compte, 108 ms après le lancement) ; `onStartCommand` se lit **après** l'appui et non au lancement ; et **l'asset v1.0.18 publié ne contenait pas les quatre écrans ci-dessus** — vérifié sur l'octet installé, c'est ce qui rend cette publication nécessaire.
- **Historique (v1.0.19)** : quatre raccourcis tactiles avaient été ajoutés à la barre du bas pour À propos, Vie privée, Nouveautés et Déconnexion. L'utilisateur a confirmé le 06/10 qu'ils n'avaient rien à faire là ; ils sont retirés du shell téléphone dans la recette suivante. Les écrans et leur navigation habituelle restent disponibles ailleurs dans l'application.
- **La branche paysage du lecteur est mesurée pour la première fois** depuis le correctif d'empilement du 05/10. Contrôle préalable en portrait : la méthode reproduit exactement les bornes déjà publiées (720×405 / 720×763 / 720×112, somme 1280). En 1280×720 la vidéo est `0,0-1088,720`, le chat `1088,0-1280,608` et la saisie `1088,608-1280,720` ; en 1560×720 la vidéo fait `0,0-1280,720`, c'est-à-dire **16:9 exact**. La disposition est celle que le code écrit, au pixel près. Au passage, la mesure établit que le seuil réel du plafond de sûreté est `largeur/hauteur < (16/9)/0,85 = 2,092` : un écran **16:9 est concerné** (cadre de 1,51:1), comme le 16:10, le 4:3 des tablettes et les 3:2 des pliables ; le 19,5:9 et le 20:9 passent, ce qui explique que la mesure du 21/09 (2,22:1) n'ait jamais vu le phénomène. TV intacte : **0 nœud `twouich_*`** à 720 dp.
- **Aucun script ne peut plus dépendre du répertoire courant.** Un chemin résolu depuis le mauvais endroit écrivait là où personne n'attend le fichier, sans le moindre message d'erreur : le fichier visé était resté intact pendant qu'un jumeau hors sujet apparaissait à côté, et seul un test l'avait remarqué. `patch/tests/test_script_paths.py` (50 vérifications, branché dans les deux jobs CI) verrouille la propriété — racine morte, littéral de chemin non ancré, et rejeu de dix scripts depuis un répertoire étranger. **Mordance prouvée par quatre mutations.** Un vrai défaut a été corrigé au passage : `device-ui.sh` calculait une racine depuis `BASH_SOURCE` sans jamais s'en servir.
- **Deux détails d'outillage** consignés parce qu'ils ont coûté cher et qu'ils se reproduiront : sous Windows, le `bash` qu'un Python résout est le lanceur WSL (`/mnt/c`), dont l'espace de noms ignore `/d/…` ; Git Bash exporte `PWD` en forme Windows ; et un chemin Windows passé à bash via Python voit ses antislashs mangés par MSYS.
- **Verrous APK historiques (v1.0.19)** : deux verdicts de `test_apk` avaient été ajoutés pour les callbacks de la rangée de quatre raccourcis, ensuite testés sur un build local ; la release v1.0.19 publiée, elle, ne les contenait pas. Le garde actuel vérifie l'inverse : identifiants et callbacks absents du layout/dex livrés, et aucune fuite dans les layouts TV. **Et un garde de la chaîne de publication s'est durci dans la foulée** : `check-release.sh` calculait une empreinte sur un **404** (il calculait alors celle de la page d'erreur de GitHub) et sur un **200 au corps vide** (coupure réseau du 05/10, qui renvoyait `e3b0c442…` — l'empreinte du vide) — dans les deux cas il affichait un « SHA-256 servi » qui ne désignait aucun APK. Il nomme maintenant la panne au lieu de la chiffrer, et ses trois branches sont prouvées. Ces changements portent sur des **scripts et des documents du dépôt**, aucun n'entre dans le livrable : **`Twouich_v1.0.19.apk` n'est pas concerné** et son empreinte reste `7edef794…`.

## v1.0.18 — 4 octobre 2026

> **Publié le 5 octobre 2026** (versionCode 165) : tag `v1.0.18`, release « Twouich v1.0.18 » (APK + `changelog.html`), annonce `update.json` poussée **après** la release avec `ReleaseDate` = `publishedAt` exact. La date de cette entrée reste le **4 octobre** : c'est elle qui est figée dans la page « Nouveautés » embarquée (`VERSION_RELEASE_DATE`), la corriger après coup ferait diverger le SHA du livrable de celui déjà publié.

- **Le crash de mise à jour qui tuait l'app sur Android 14+ est corrigé.** `AutoUpdateService` se plaçait en premier plan sans `android:foregroundServiceType` : depuis Android 14 (cible 35), la plateforme refuse et tue le processus — `android.app.MissingForegroundServiceTypeException: Starting FGS without a type`, **3 entrées `data_app_crash`** dans la DropBox du Xiaomi le 04/10 à 10 h 22 puis 10 h 23. Chaque service porte maintenant son usage réel : `AutoUpdateService` en **dataSync**, `NotificationService` (boucle d'alertes d'environ une minute, activée par l'utilisateur) en **specialUse** avec le sous-type `android.app.PROPERTY_SPECIAL_USE_FGS_SUBTYPE` exigé par la plateforme, `PlayerKeepAlive` restant en mediaPlayback (veille pendant la lecture). Les permissions `FOREGROUND_SERVICE_DATA_SYNC` et `FOREGROUND_SERVICE_SPECIAL_USE` sont déclarées ; le service WorkManager reste **sans type** (audit du dex : aucun Worker n'emploie `ForegroundInfo`/`setForeground`, et les deux ponts synthétiques qui appellent `startForeground` pour ce service sont injoignables), et le générateur refuse désormais tout nouvel appel oublié comme tout Worker foreground non audité.
- **La fenêtre vidéo n'empiète plus sur le chat en portrait.** Le test de mode TV `twouichTvInterface()` avait ses deux tests aboutissant à la même étiquette, étiquette posée sur la ligne suivante : l'exécution tombait donc dans la branche TV **pour tout appareil**, téléphone compris. Mesuré sur BlueStacks en portrait 480 dp : trace `interface : TV`, `ExoPlayer` en `match_parent` sur les 1280 px de l'écran et `ChatRecycleView` GONE. Depuis le 21/09, aucun téléphone n'a donc jamais eu d'empilement — la vidéo couvrait le chat. Le repli explicite vers la branche téléphone est reposé (sur les arbres neufs comme sur ceux déjà patchés), et la hauteur du chat se déduit désormais de la vidéo **après** son plafond au lieu de la hauteur entière moins la barre de saisie — il ancré sous la vidéo, il débordait d'autant. Résultat mesuré : `ExoPlayer` `0,0-720,405` (16:9 exact en haut), chat `0,405-720,1168`, saisie `0,1168-720,1280`, soit 1280 px exactement. **TV intacte** : en 720 dp, trace `interface : TV` et `ExoPlayer` en `0,0-1920,1080`, disposition d'origine.
- **Un `build.sh` quilausait sur un désassemblage neuf.** L'empreinte des greffes accompagne l'arbre ; `rm -rf work/decoded` laissait donc l'ancienne empreinte et le contrôle de `patch.py` refusait l'arbre neuf, pourtant légitime. Elle est maintenant emportée avec lui.
- **La connexion Twitch redevient atteignable au doigt.** Sans session, l'accueil téléphone affiche un bandeau « Login to use the app » purement décoratif : les entrées réelles — « Login (Preferred) », « Login (Web) », « Login with Turbo » — sont des actions d'un menu latéral que la télécommande ouvre et que le doigt n'atteint pas (mesuré le 05/10/2026 sur le Xiaomi 24095PCADG : tap, appui long et touche MENU ouvraient autre chose). Ni chat, ni « Abonnées », ni VOD réservées au compte n'étaient donc accessibles sur téléphone. Le bandeau devient un bouton qui appelle le chemin de connexion **déjà livré par l'amont** (`Login (Web)` → `LoginActivity`, OAuth officiel de Twitch dans un WebView) : aucun flux d'authentification n'est réécrit. Le « Login (Preferred) » de l'amont a été **écarté**, et c'est un choix mesuré : il ouvre `AltLoginV2Activity`, qui interroge un serveur HTTP du réseau local (`http://<ip>:13378/login`) — le port **refuse la connexion** sur le réseau du téléphone (Xiaomi en 192.168.1.22/24, Freebox en .24), donc une URL morte. L'endpoint de l'OAuth, lui, a été vérifié vivant (HTTP 302 de `id.twitch.tv/oauth2/authorize` vers `twitch.tv/login`).
- **Une mise à jour n'efface plus la session** : la recette d'installation imprimée en fin de build enchaînait `adb uninstall … || true` **puis** `adb install -r` — le `|| true` masquant l'échec sur une application déjà installée, chaque installation manuelle détruisait le jeton Twitch. Elle distingue maintenant la mise à jour (`adb install -r` seul, session conservée) de la première installation ou du changement de signature (avec le coût nommé). Mesure du 05/10 : `adb install -r` laisse `firstInstallTime` inchangé et `dataDir` identique, donc `/data/user/0` est conservé ; `uninstall` + `install` recrée le paquet et perd la session. L'updater intégré passe par le même `PackageInstaller`, et rien du greffon Twouich ne touche les préférences de session.
- **Un piège du générateur supprimé au passage** : le contrôle d'idempotence (copier l'arbre patché, repasser `patch.py` deux fois, comparer) a montré que le garde de veille insérait **une ligne vide de plus à chaque build** dans `PlayerActivity.smali`. Sans effet sur le dex — l'empreinte du livrable est restée identique —, mais c'est le mécanisme exact qui rend une cible de `patch.py` invisible quand `build.sh` réutilise `work/decoded`. Corrigé à la source, avec l'empreinte inchangée comme preuve de neutralité.
- **Aucune régression du mode TV**, garantie par construction et **mesurée** : le garde est `twouichPhoneHeadersState() == 3`, la décision déjà employée par le portage (mode déclaré par le système, ou ≥ 600 dp), et il est appliqué dans les **deux** méthodes (pose du listener et action) ; le listener n'est de plus posé que dans la branche qui affiche ce bandeau, donc jamais pour un utilisateur connecté. Mesure sur BlueStacks en 1920×1080 / 240 dpi (720 dp de largeur minimale) : le même bandeau est `clickable=false` et l'écran ne contient **aucun** nœud `twouich_*` — les en-têtes téléphone ne sont pas posés et le titre reste inerte.
- **Le chat du téléphone a un bouton « Envoyer ».** Jusque-là, le message ne pouvait partir qu'au clavier. Le compositeur téléphone gagne un bouton icône de 48 dp, branché sur **exactement** la même voie d'envoi que la touche ENTER (callback asynchrone `Ly6/i0`, donc les mêmes gardes d'authentification et followers-only) plutôt que sur une implémentation parallèle qui divergerait à la première évolution d'amont ; le réglage de taille de police existant est conservé.
- **Preuves hors appareil** : `test_apk` gagne des verrous sur le type dataSync de l'updater, le type specialUse **et** son sous-type, les permissions, le layout téléphone, la méthode d'envoi dans le dex — et sur la connexion au doigt (les deux méthodes et le listener présents dans le dex livré, activité de connexion déclarée) — avec des drapeaux **mesurés** sur l'AXML compilé (dataSync `1<<0`, mediaPlayback `1<<1` en témoin de calibrage, specialUse `1<<30`), jamais devinés. `test_smali_branches` **52/52** (dont l'invariant « source unique TV » : la méthode d'envoi passe désormais par `write_player` au lieu d'écrire le smali du lecteur en direct, les 5 verrous de la connexion au doigt, et les 3 du plafond vidéo — dont « `v7` reçoit un entier **avant** le test », sans quoi ART refuse la classe entière : `VerifyError: args to 'if' (Integer, Reference: android.util.DisplayMetrics) must be integral`), `test_sanitizer`, `test_update_check` 26/26, `test_brand`, `test_normalize_apk`, `test_radar` 10/10, `test_check_secrets`, `test_analyzer.sh`, `test_device_ui.sh` et `check-secrets` verts. Build reproductible : l'empreinte du livrable est **inchangée** après le refactoring du générateur.
- **Validé sur l'appareil (Xiaomi 24095PCADG, Android 16 / API 36)** : un candidat au versionCode volontairement inférieur (150, construit depuis le même arbre patché) a été installé pour rejouer le scénario ; la mise à jour proposée a donné `S0undTV_AutoUpdateSrv onStartCommand: …/v1.0.17/Twouich_v1.0.17.apk`, soit un `startForeground` **réussi** là où la version publiée mourait dans `onCreate`. L'updater installant ensuite v1.0.17 — non corrigée —, le redémarrage de celle-ci reproduit le crash attendu : démonstration en négatif du diagnostic. Le 165 final est ensuite installé : `SELFTEST 31/31`, aucun `FATAL EXCEPTION`, aucune boucle de mise à jour (annonce 164 < installée 165) et les trois permissions de type accordées par la plateforme.
- **Connexion au doigt, validé sur BlueStacks** (Android 13 / API 33, 720×1280 en 240 dpi, soit 480 dp — l'appareil de référence étant débranché) : `title_text` porte « Login to use the app » avec `clickable=true` en `[237,41][636,131]`, le tap ouvre `com.s0und.s0undtv/.activities.LoginActivity` (`topResumedActivity`) — **pas** `AltLoginV2Activity` —, le WebView rend la page (les couleurs relevées sont celles de Twitch, pas le thème de l'app `#130c1f`/`#7c22e8`), et le logcat ne contient ni `FATAL` ni erreur réseau. Aucune connexion Twitch n'a été tentée : il n'y a pas de compte à engager dans l'environnement de test.
- **Chaîne de publication vérifiée jusqu'aux octets.** Tag `v1.0.18` poussé sur `2207593` → job CI « build signé + publication » **vert** (tests, secrets, keystore restauré depuis les secrets chiffrés, signature v1+v2+v3, release créée avec l'APK et `changelog.html`, contrôle par la CI de ses propres octets servis). Livrable `dist/Twouich_v1.0.18.apk`, 11 260 648 o, SHA-256 `2d5a88e3a12d6b9779d1c3ef214e5cacc010d46d76eafe8eeead88b4f5c8082e` — **identique au digest de l'asset publié** (reproductibilité local↔CI tenue, comme v1.0.14/15/17). `check-release.sh` **exit 0 sur les quatre étages** : livrable conforme, `update.json` publié en 165/v1.0.18, release `latest` + assets en 200, **octets servis = livrable**. Reste à faire sur appareil : le parcours `165-1 → 165` (dialogue → téléchargement → `PackageInstaller`), la Freebox POP n'ayant pas été rebranchée.

## v1.0.17 — 2 octobre 2026

- **Correctif de fuite midroll — la zone pub ne se ferme plus sur `#EXT-X-DISCONTINUITY`.** Dans un pod réel, ce tag arrive **dans le même bloc que les marqueurs, avant les segments** : l'ancienne fermeture ne protégeait que le bloc de balises, les segments ne restant protégés que par le titre « Amazon » du `#EXTINF`. Un second créatif sans ce titre partait alors au lecteur (fuite observée le 01/10/2026 en direct : compteur figé à 8 pendant 48 s, sortie +10 103 octets au-dessus de la baseline, ≈ 24 segments livrés). La zone se ferme désormais sur `#EXT-X-TWITCH-LIVE-SEQUENCE` **ou** la DATERANGE `X-TV-TWITCH-STREAM-SOURCE="live"` (doublon volontaire), un quartile en ligne la réarme par sécurité, et le `#EXT-X-DISCONTINUITY` reste émis pour le saut de timeline du lecteur.
- **Preuves** : `test_sanitizer` **69 assertions** (fixtures réelles `MIDROLL_DOUBLE_CREATIF_2026_10_01`, `QUARTILE_SEUL_2026_10_01`, `FIN_DE_POD_SANS_LIVE_SEQ_2026_10_01`), `test_smali_branches` **44 verrous**, **165 dumps réels** du 01/10 rejoués (0 fuite, 0 contenu mangé), mordance par **4 mutations**, et validation sur Freebox POP : 18 pods observés après installation, compteur 3 → 22 continu sur tout le pod, sortie jamais au-dessus de la baseline, aucune pub visible.

## v1.0.16 — 22 septembre 2026

- **Intégration TwVodNoAdsJCed : VOD dé-mutée et fallback anti-pub VaFT.** Les playlists VOD `cloudfront` contenant `-unmuted` sont réécrites en `-muted` avant lecture (`PlaylistSanitizer`, 5 lignes, miroir `test_sanitizer.py` + 4 asserts) — les VODs mutées retrouvent leur son d'origine lorsque Twitch le conserve sous `-muted`. Le fallback VaFT (`VaftFallback`, `AdBlockDataSource`) capture le `channel` sur `usher.ttvnw.net/channel/hls` et, si `stitched-ad` survit au stripping (nouveau format), tente un flux propre via `GQL PlaybackAccessToken embed` (`kimne78kx3ncx6brgo4mv6wki5h1ko`) -> `usher v2` -> première variante `m3u8` (5 s timeout, `try/catch` -> repli stripping local, `ENABLED=true` dormant tant que `lastCut>0`). `test_smali_branches 40/40`, `test_apk 48/48`, `SELFTEST 31/31` verts sur `Freebox POP`.
- **Aucune régression** : `AdBlockDataSource.read()` `.locals 7`, `PlaylistSanitizer` hors machine à états, `VaftFallback` no-op quand `ENABLED=false` ou `lastChannel` vide.

## v1.0.15 — 22 septembre 2026

- **La table de vérité de la mise à jour automatique dit enfin ce que fait l'application.** Le
  canal Beta exige **les deux entrées** du fichier d'annonce (`ReleaseType: 0` **et** `1`) : une
  annonce qui n'en publie qu'une — c'est notre cas, nous ne publions qu'une entrée stable — ne
  réveille donc pas une installation restée en Beta. Les deux miroirs de cette logique (le test
  hors appareil et le self-test embarqué) annonçaient au contraire un dialogue dans ce cas :
  corrigés sur le bytecode réellement livré, et **deux vérifications nouvelles** verrouillent la
  précondition, dans le test comme dans le code compilé.
- **Le self-test embarqué passe à 31 vérifications** (18 du filtre anti-pub + 13 de la table de
  vérité de l'updater) : c'est lui qui empêchera la même dérive de revenir.

## v1.0.14 — 22 septembre 2026

- **Le mode TV est réparé** : l'interface TV se décidait sur le seuil de 600 dp — or la Freebox Pop
  (1920×1080 en 320 dpi) déclare 540 dp et recevait donc la disposition téléphone (barre de
  navigation tactile à l'accueil, panneau Leanback replié, géométrie empilée dans le lecteur). La
  décision passe par le **mode déclaré par le système** (`uiMode`), et les layouts d'origine sont
  posés dans `layout-television/` (+ `layout-sw600dp/`, `layout-sw540dp/`) depuis la capture
  versionnée `patch/res-tv/` : une TV ne peut plus recevoir un layout téléphone, quel que soit son
  nombre de dp. Mesuré sur la Freebox : plus aucun id `twouich_phone_*` à l'accueil, **panneau
  latéral de nouveau déployé** (`browse_headers 0,0-540,1080`), lecteur dans la géométrie de
  l'amont (vidéo plein écran, chat 225 dp en bas à droite).
- **Trois gardes lisaient la polarité à l'envers** (`if-ne` au lieu de `if-eq` sur `uiMode`) : le
  téléviseur était traité en TV *par accident*, par le seul seuil de dp, et tout appareil non-TV
  sautait vers la branche TV. Conséquence mesurée : le **service de premier plan démarrait sur le
  téléviseur** (notification comprise), et un téléphone aurait reçu la disposition TV. Corrigé et
  rejoué sur la Freebox (aucun service, trace `interface : TV`), verrous de test alignés.
- **La lecture en veille** : le service de premier plan `mediaPlayback` crée son canal de
  notification dès l'API 26 et ses branchements sont corrigés (deux polarités inversées qui
  faisaient planter le service au démarrage). Il est **réservé au téléphone** (`startIfPhone`), et
  le démontage d'`onStop()` est sauté écran éteint. Le CPU reste à régler pour la veille — détail en
  `DEVICE-JOURNAL.md` § 8.13.
## v1.0.13 — 21 septembre 2026

- **La lecture survit vraiment à l'écran éteint** : un service de premier plan `mediaPlayback` (avec sa description de lecture) garde l'application du bon côté du système quand l'écran s'éteint. Mesure du 21/09 sur le téléphone : sans lui, le système **détruisait les sockets TCP** de l'app passée en arrière-plan et HyperOS annonçait sa mise en sourdine — le flux mourait au bout de 10 s sur `UnknownHostException`. Démarrage avec le lecteur, arrêt avec lui, et **téléphone seulement** : le mode TV ne change pas.
- **La page « Application info » ne montre plus de build obsolète** : la variante `standalone` de l'amont disparaît.

## v1.0.12 — 21 septembre 2026

- **La barre « Envoyer un message » se place au-dessus du clavier** : la fenêtre se réduit quand le clavier s'ouvre, au lieu de laisser la barre au bas de l'écran, cachée derrière les touches.
- **Les lecteurs ne sont plus libérés à l'extinction de l'écran** : le passage en veille ne libère plus ExoPlayer (garde sur `onStop`). Insuffisant à lui seul — mesuré le 21/09 —, voir la v1.0.13.
- **La page « Informations sur l'application » dit la vérité** : elle affichait encore les métadonnées de compilation du projet d'origine (« beta_144 », code 144, branche STV-64, date de build de décembre 2025) ; elle montre la version livrée et la date de publication.
- **Le bouton de repli du chat est retiré** : depuis que le chat vit sous la vidéo, il ne changeait plus la taille de l'image ; le chat reste toujours visible.

## v1.0.11 — 21 septembre 2026

- **En paysage, le direct occupe tout le bord gauche jusqu'en bas** : la vidéo est calée en 16:9 plein écran (plus aucune bande noire) et le chat tient une colonne à droite, avec la saisie sous lui — au lieu de l'image centrée avec le chat en surimpression.
- **La barre d'informations du direct disparaît sur téléphone** : avatar, pseudo, titre, spectateurs et qualité ne prennent plus le bas de l'écran en double du chat ; en portrait la vidéo garde la pleine largeur et le chat la hauteur restante.
- **Rien ne change sur TV** : les deux corrections sont réservées aux écrans de moins de 600 dp, la disposition télévision et son panneau restent tels quels.

## v1.0.10 — 21 septembre 2026

- **Le chat du lecteur garde l'état choisi sur téléphone** : replié ou affiché, le choix survit à la fermeture de l'application et est relu au démarrage du lecteur — un chat replié ne se rouvre plus tout seul au lancement suivant (le choix vit dans les préférences de l'app, une seule relecture par instance).
- **Les derniers messages du chat ne passent plus sous la barre de saisie** : le chat s'arrête désormais au-dessus de la saisie, qui reste collée au bas de l'écran (112 px de messages étaient cachés en permanence) ; les dispositions empilée, repliée et en incrustation restent inchangées.
- **La recette d'acceptation du chat par téléphone devient un script** (`patch/test-chat-toggle.sh`) : six états vérifiés dans l'arbre des vues réellement appliqué, sortie 1 au premier écart, rejouable hors appareil sur des arbres capturés.

## v1.0.9 — 19 septembre 2026

- **La « Politique de confidentialité » du menu affiche désormais la politique Twouich embarquée** (elle chargeait encore la page en ligne du projet d'origine) ; la page « Mentions légales » embarquée est accessible depuis « À propos ».

## v1.0.8 — 19 septembre 2026

- **Mentions légales et politique de confidentialité embarquées** : deux nouvelles pages accessibles depuis « À propos », écrites sur ce que l'application fait réellement — aucune donnée collectée, aucun serveur propre, et la vérité documentée sur l'héritage d'origine (composants Firebase toujours configurés, permission micro déclarée mais jamais accédée).

## v1.0.7 — 19 septembre 2026

- Le self-test embarqué passe à **28 vérifications** : la table de vérité de la mise à jour automatique est désormais rejouée dans le bytecode réel à chaque démarrage (annonce en retard → silence, pas de boucle d'update, sécurité sur version illisible) — le miroir machine de la logique vérifiée hors réseau.

## v1.0.6 — 19 septembre 2026

- Build reproductible inter-plateformes : l'ordre des entrées ZIP est canonisé (tri par nom) — le SHA-256 du livrable est désormais identique quel que soit l'OS de build (Windows ou Linux) ; le hash publié identifie le fichier livré **et** la recette.
- Surveillance continue du format publicitaire : un radar quotidien en CI rejoue le nettoyage sur des playlists Twitch réelles et ouvre une issue si un marqueur n'était pas reconnu — le pendant serveur de la sentinelle embarquée depuis la v1.0.5.
- Outillage de test enrichi : observation live automatisée (`test-live.sh`), verdicts d'analyse affinés (contenu traversé sans pod ≠ cas suspect).

## v1.0.5 — 18 septembre 2026

- Sentinelle intégrée au filtre : toute balise publicitaire non reconnue est consignée en logcat (`marqueur pub inconnu`), pour détecter automatiquement un futur changement de format côté Twitch.
- Build reproductible au sens strict : horodatage ZIP normalisé, date de la page « Nouveautés » figée, fins de ligne canonisées — deux builds du même arbre produisent des octets identiques.

## v1.0.4 — 16 septembre 2026

- Version de maintenance, publiée pour valider la chaîne de publication automatique (tag poussé → build signé par la CI) ; aucun changement fonctionnel par rapport à la v1.0.3.

## v1.0.3 — 16 septembre 2026

- Version de maintenance, publiée pour valider le parcours de mise à jour automatique (aucun changement fonctionnel par rapport à la v1.0.2).

## v1.0.2 — 16 septembre 2026

- Les nouvelles installations démarrent désormais sur le canal de mise à jour **Stable** (le socle d'origine était un build beta et forçait le canal Beta au premier lancement, ce qui rendait la mise à jour automatique muette tant qu'aucune entrée beta n'était publiée).

## v1.0.1 — 16 septembre 2026

- Accent par défaut recoloré aux couleurs Twouich : plus de rouge d'origine dans l'interface (cartes focalisées, bouton de recherche, commutateurs).
- Dans les réglages, l'accent par défaut s'appelle désormais « Twouich ».
- Corrections de documentation et gardes-fous supplémentaires sur le livrable.

## v1.0.0 — 15 septembre 2026

Première release publique de [Twouich](https://github.com/Endymi0n74/Twouich), un client Android TV pour Twitch.

### Nouveautés

- Filtrage des marqueurs publicitaires SSAI dans les playlists HLS avant leur lecture.
- Nouvelle identité Twouich : écran de démarrage, icônes, bannière TV et interface violette.
- Captures du tutoriel adaptées à la nouvelle palette.
- Mise à jour automatique depuis les releases Twouich, sans proposition répétée lorsque la version installée est déjà la plus récente.
- Self-test embarqué du filtre et chaîne de build vérifiable.

### Projet d'origine et crédits

Twouich est basé sur le projet d'origine [S0undTV](https://github.com/S0und/S0undTV). Merci à ses auteurs et à ses contributeurs pour le travail initial et les bibliothèques utilisées.

Ce dépôt redistribue uniquement des binaires patchés et les patchs associés ; il ne redistribue pas le code source original.

### Limites

- Le filtrage dépend du format actuel des marqueurs publicitaires Twitch et peut nécessiter une adaptation si ce format change.
- L'application n'est pas affiliée à Twitch Interactive, Inc.
- Aucun contenu payant ni abonnement n'est contourné.
