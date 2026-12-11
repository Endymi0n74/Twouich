# Twouich — journal daté

Historique daté déplacé de `memory.md` le 11/12/2026. `memory.md` ne garde
que l'état courant : build, version, architecture, tests, politiques et
risques. Ce fichier garde les mesures, les releases et les leçons datées.
Les campagnes complètes sur appareil (procédures, journaux) restent dans
`DEVICE-JOURNAL.md` ; ce journal garde les synthèses datées qui étaient
dans `memory.md`. Les sections sont reprises telles quelles ; les
corrections de renvoi et notes d'édition sont regroupées en fin de fichier.

Compteurs : `memory.md` porte les compteurs courants (« Tests locaux »).
Les chiffres cités ci-dessous sont des mesures datées, conservées comme
traces ; ils ne remplacent pas l'état courant.

Repères : 24/10 (repli baseline, v1.0.25, v1.0.26) · 25/10 (RETOUR,
v1.0.28) · 09/11 (lecteur, PiP, v1.0.29) · 10/12 (nettoyage, tests,
reproductibilité) · 11/12 (v1.0.30 et v1.0.31, caches, `dist/`, découpage,
preuve finale).

## v1.0.31 — 11 décembre 2026 : dernière release de maintenance

Tag `v1.0.31` sur `bf062f4` (`versionCode 178`). Aucun changement de
comportement de l'application.

- **Garde de signature.** `patch/build.sh` signe dans `work/build`, contrôle
  zipalign, v1+v2+v3 et `CERT_SHA256`, puis seulement ensuite remplace
  `dist/`. Une autre clé sort en code 1, ne produit aucun livrable et laisse
  l'ancien intact (`patch/lib/verify_signature.sh`, `test_verify_signature`
  37/37).
- **Découpage de `patch.py`.** Le CLI fait 127 lignes et appelle
  `patch/patchlib/` (`greffon`, `identite`, `telephone`, `controles`,
  `constants`, `common`). Le livrable garde ses octets.
- **Nettoyage et contrôle.** `patch/clean-work.sh` (simulation par défaut,
  test 73/73) et `patch/check-dist.sh` (signature + asset de chaque APK,
  test 27/27).
- **Mesures.** `--check` 23 entrées / 20 fichiers / 17 scripts ; `--scope ci`
  17/17 ; smali 90/90 ; chemins 78/78 ; secrets 143 fichiers, 0 secret ;
  `sync-readme --check` vert.
- **Livrable.** `Twouich_v1.0.31.apk`, 11 323 517 o, SHA-256
  `d3fc3e9f29551d2226889e00a5f6889f46797e11c3589fc42f7bfe6f65d4c41b`.
  La CI signée a reconstruit les mêmes octets sur Linux (run `48809476867`),
  puis a publié l'APK et `changelog.html` et contrôlé les octets servis.
  `check-dist.sh --check` rend 5/5.
- **Ordre tenu.** `update.json` est poussé après la release, avec
  `ReleaseDate` 2026-12-11T15:05:08Z ; `check-release.sh` passe.
- **Garde unifié.** `patch/lib/verify_signature.sh` est la seule
  implémentation : `build.sh`, `check-dist.sh` et `check-reproducible.sh`
  la sourcent. Rebuild réel : mêmes octets `d3fc…`, certificat vérifié.

## Repli baseline (clone neuf / CI) — réparé le 24/10 au soir

Première version du repli (soirée du 24/10) : `BASELINE_URL` téléchargeait l'APK de **notre** release v1.0.25 et le patchait.
Ce chemin échouait dès le premier bump, car un arbre issu de notre propre release n'est pas un arbre amont. Cinq corrections
dans `patch.py`, toutes des détections « déjà appliqué » (aucune ne change le livrable produit depuis `beta_144`) :

1. page Nouveautés : réécriture du titre `Twouich vX (date)` existant quand le bloc `beta_144` n'est plus là ;
2. cartes du lecteur : le couple rayon+clip est reconnu quel que soit l'ordre des attributs (aapt2 réordonne) ;
3. flag beta : le champ nu `.field … a:Z` (valeur par défaut false, apktool n'écrit pas `= false` au redécodage) est accepté puis canonisé ;
4. `AutoUpdateService` : l'URL `releases/latest/download/<autre>.apk` d'une release précédente est remplacée, pas seulement l'URL amont morte ;
5. `Application info` / écran debug / bandeau / prefs : les littéraux déjà greffés (nom et code de la release précédente, lus dans `apktool.yml` **avant** le bump) sont reconnus.

Plus trois contrôles de fin de chaîne rendus structurels (ils exigeaient des noms d'étiquettes que le compilateur renomme au
redécodage : `:restore_done` → `:cond_1`, `:restore_pip_layout`, `:twouich_tap_unhandled`), et un vrai piège : le `<dimen
name="twouich_phone_chat_height">` était détecté par la ligne littérale (`280dp`) alors qu'un arbre redécodé écrit `280.0dp` —
la seconde définition rendait `aapt2` muet sur un `duplicate value`, donc build impossible depuis le repli.

Deux autres défauts de la même famille, trouvés par le run CI de la release : la pastille de points restait dans
`activity_player.xml` (la vue y était écrite `@id` et non `@+id`, donc non reconnue) et son identifiant survivait dans
`ids.xml`/`public.xml` — le contrôle « pastille retirée du livrable » la retrouvait. `remove_phone_points()` nettoie
désormais les trois. Et `test_apk` ne peut plus échouer sur l'absence de l'APK amont (il **dit** qu'il saute, avec `⏭️`) :
ce contrôle comparait le layout TV à une capture de l'APK amont, disparu depuis le 24/10.

### Source du repli : l'amont archivé (24/10, fin de soirée)

Rebâtir depuis notre propre release ne redonnait **pas** les octets du livrable : `classes2.dex` identique, `classes.dex` à
128 octets d'écart (ordre des attributs/étiquettes revisité par le redécodage). D'où le run de tag qui remplaçait l'APK publié,
et donc le garde `published_guard`. La source du repli est maintenant l'APK **amont d'origine** (`beta_144.apk`, SHA-256
`578da49b…`), archivé comme asset de la release v1.0.25 :

- `BASELINE_URL` = `…/releases/download/v1.0.25/beta_144.apk`, `BASELINE_APK` = `work/upstream/baseline_beta_144.apk`,
  `BASELINE_SHA256` = `578da49b…` (épinglé, identique à `UPSTREAM_SHA256`) ;
- vérifié à la main avant de pousser : amont local masqué + arbre décodé supprimé → `bash patch/build.sh` télécharge
  l'archive, recompile et sort `ae82fbac…` à l'octet près ;
- **prouvé en CI** (run `40132794711`, tag `v1.0.26` sur `3ceb9e2`, Ubuntu, clone neuf) : le build signé sort
  `ae82fbac…05c80`, 11 323 517 octets, identique à `dist/` et à l'asset publié ;
- conséquence : le garde répond « octets identiques », la publication est **sautée** et le run est vert — les mêmes octets
  circulent du build local à la CI et à la release.

### L'entrée de build ne peut plus se perdre (24/10, nuit)

L'APK amont ne vivait que sur un asset de release : une suppression accidentelle de l'asset (ou un nettoyage de releases)
rendait tout clone incapable de reconstruire. Il est désormais **versionné** : `patch/upstream/beta_144.apk`
(10 398 408 o, `578da49b…`), et `build.sh` le prend en premier — l'asset de la release v1.0.25 reste comme miroir, plus le
`work/upstream/` du mainteneur. Un clone construit donc **sans réseau ni release**. Procédure d'un clone propre, éprouvée :

1. `git clone` (le dépôt apporte `patch/upstream/beta_144.apk`, `dist/`, les patchs — ni `work/`, ni `tools/`, ni `keys/`) ;
2. copier `keys/` (jamais versionné) et télécharger `tools/apktool-3.0.3.jar` + `tools/uber-apk-signer.jar` avec leurs
   empreintes épinglées (c'est ce que fait la CI dans son étape « Outils provisionnés ») ;
3. `bash patch/build.sh` → **`ae82fbac…05c80`**, 11 323 517 o, identique au livrable publié.

Mesuré sur un clone fait depuis le dépôt (`work/clone-test`, jeté après) : journal `✅ APK amont versionné (SHA-256) —
chaîne d'origine, aucune dépendance réseau`, `EXIT=0`, empreinte égale à `dist/`. CI verte sur `67e0d35` (`40134088742`).

Mesure : décodage de l'asset v1.0.25 → `patch.py` **exit 0** (233 contrôles) → `apktool b` **exit 0** (11 112 086 o non signé),
puis `bash patch/build.sh` sur un clone sans amont (`SKIP_SIGNING=1`) : **exit 0**, hash non signé `07273a51…`,
identique à deux exécutions.
`classes2.dex` est **identique** au build `beta_144` ; `classes.dex` diffère de 128 octets (ordre des attributs/étiquettes revisité
par le redécodage) : les deux chemins ne produisent donc **pas** les mêmes octets. C'est pourquoi la release publie le build
`beta_144` (chaîne d'origine, testée sur appareil) et non celui de la CI.

## Fonctionnalités livrées en v1.0.25

- points de chaîne : **fonctionnalité retirée le 24/10**. Le compteur local (une minute = un point)
  n'a jamais été les points de chaîne de Twitch — l'app n'a ni GQL/Helix ni jeton, donc le nombre
  était inventé. Greffons (`WatchPoints`, `PointsTicker`, `PointsLongPress`), vue de la rangée
  de saisie, méthode du lecteur, champ `twouichPointsBound` et appui long : tout est parti.
  `remove_phone_points()` nettoie un arbre de travail réutilisé, et deux contrôles
  (`test_smali_branches`, `test_apk`) verrouillent l'absence de greffe.
- UI téléphone : panneau de chat (surface sombre, coins supérieurs arrondis, 8 dp sous la vidéo), bouton PiP circulaire, champ de saisie en pastille, fiche chaîne (surface sombre, avatar rond, boutons pilule)
- TV intact : vérifié ressource par ressource (`layout-sw600dp`, `layout-sw540dp`, `layout-television`) et à l'écran 1920×1080
- listes du lecteur : coins à 14 dp côté téléphone, 2 dp côté TV
- anti-pub : `PlaylistSanitizer` + `AdBlockDataSource`, fallback VaFT corrigé (ne sert plus la playlist brute)
- pause / reliquat : plus de sujet — la cadence qui portait `setPlaying`/`carry` est supprimée avec la pastille
- PiP : le rappel ne touche plus à la pastille ; il masque le chat et la saisie puis restaure l'empilement
- capture de chaîne : `twouichSetChannel` dans `onCreate` (deeplink) et dans `x3()` — inchangé, sert au secours anti-pub
- défaut trouvé le 24/10 (soir) sur la release publiée : `PointsTicker.run()` appelait une méthode absente du dex (`NoSuchMethodError` au premier tir). Il disparaît avec la fonctionnalité ; `test_apk` vérifie désormais qu'aucune classe de points n'est livrée

## Vérification v1.0.26 sur BlueStacks (24/10, après publication)

- `adb install -r dist/Twouich_v1.0.26.apk` → `Success` ; `firstInstallTime` inchangé (2026-10-05 14:13:09), session conservée.
- **Octets installés = livrable** : `adb pull` de `base.apk` → SHA-256 `ae82fbacc1a72331cd03def99ad46e8dcacb6e2b7d3a35f95e8b1705a7705c80`, identique à `dist/`.
- Lancement à froid (`force-stop` + `am start MainActivity`) : `SELFTEST 31/31 verifications, flux filtre : 328 octets`,
  **0 FATAL / 0 ANR**, `topResumedActivity` = `MainActivity` puis `SettingsActivity`.
- Page « Application info » à l'écran : **Version name `v1.0.26`**, **Version code `173`**, Build type RELEASE, branche
  « Twouich master (fork de S0undTV) », Build time `24/10/2026 14:00` (date de release figée, 12:00 UTC).

## Parcours de mise à jour 1.0.25 → 1.0.26 rejoué (BlueStacks, 24/10)

- Rétrogradation volontaire : `adb install -r -d dist/Twouich_v1.0.25.apk` (`23d23872…`, l'asset de la release v1.0.25)
  → `versionCode 172`, `firstInstallTime` toujours `2026-10-05 14:13:09`.
- Lancement froid : **UpdateActivity s'ouvre seule 10 s après** `MainActivity` (« New update available! », Version v1.0.26,
  code 173) — aucune navigation, aucun compte nécessaire.
- Appui « Install update » → `D/S0undTV_AutoUpdateSrv: onStartCommand:
  https://github.com/Endymi0n74/Twouich/releases/download/v1.0.26/Twouich_v1.0.26.apk`, puis
  `START … dat=content://com.s0und.s0undtv.provider/... typ=application/vnd.android.package-archive
  cmp=com.android.packageinstaller/.InstallStart` (uid 10093) et `PackageInstallerActivity` au premier plan.
- Appui « METTRE À JOUR » → `versionCode 173`, `lastUpdateTime 22:04:31`, **`firstInstallTime` inchangé** : mise à jour en
  place, session conservée.
- **Octets installés = octets servis** : `base.apk` relu (`adb pull`) → `ae82fbac…05c80` = asset téléchargé par curl =
  `dist/Twouich_v1.0.26.apk`.
- Relance après mise à jour : `MainActivity` (aucune `UpdateActivity`), `SELFTEST` vert, 0 FATAL/ANR — l'annonce ne boucle pas.

## Devices (deux devices Android TV attachés)

- TV : Android TV 11, 1920×1080, `RM-17325` (reste intact à chaque session de test téléphone)
- Cell : Android 14, 1080×2340, Pixel-ish (Tiramisu), 사용되며 smartcover 실험

## Ce qui a été publié et vérifié (24/10)

- v1.0.26 : release créée avec l'APK (11 323 517 o, `ae82fbac…`) et `changelog.html` ; `update.json` poussée après publication
(`ReleaseDate` = `publishedAt`, `2026-10-24T19:17:56Z`) ; `check-release.sh` vert sur les quatre étages, **octets servis
revérifiés après le run de tag** ; CI verte : `40126044259` (master, non signée) et `40126046782` (tag, signée + publication)
- v1.0.25 : release créée, APK + changelog uploadés, SHA-256 local = SHA-256 servi (vérifié par curl). L'asset a été remplacé depuis (rebuild sans points), puis **complété le 24/10 au soir avec `beta_144.apk`** (l'APK amont d'origine, 10 398 408 o, `578da49b…`) : c'est la source du repli de `build.sh` pour les clones neufs et la CI
- v1.0.24 : supprimée (tag distant `v1.0.24` supprimé, release supprimée)
- anciennes releases v1.0.19–v1.0.23 : toutes supprimées (n'existaient pas sur GitHub à la date du nettoyage)
- tous les anciens runs CI échoués supprimés (14 runs, IDs 40035469810 à 40100358457)
- .gitignore créé : ignore keys/, tools/, __pycache__/, work/build/, work/decoded/, work/captures/, work/*.log, work/*.png, fichiers .pyc, fichiers OS
- build.sh corrigé : BASELINE_SHA256 passe de 517af65c... (faux) à 23d23872... (bon) — cette erreur était la cause racine des échecs CI

## Ce qu'il reste à faire / surveiller

- **La CI n'écrase plus l'asset publié** (garde `published_guard`, 24/10 au soir). Constaté sur la v1.0.26 : le run de tag
(`40126046782`, vert) avait publié son propre build (`f0e6aecd…`, même taille, `classes2.dex` identique, `classes.dex` à
128 octets d'écart) à la place du build `beta_144` testé sur appareil (`ae82fbac…`). Désormais, avant tout upload, le workflow
télécharge l'APK déjà présent sur la release et le compare :
  - identique → `upload=false`, rien n'est téléversé (run vert, résumé dans le job summary) ;
  - différent → **échec du job sans aucun upload**, avec les deux empreintes dans le résumé et la commande
    `gh release delete-asset <tag> <apk>` à lancer volontairement pour publier un rebuild ;
  - aucun asset → upload normal (première publication).
  Éprouvé hors CI avec un faux `gh` sur cinq cas : asset identique → `upload=false` ; release sans APK → `upload=true` ;
  aucune release → `upload=true` ; assets illisibles (502) → échec sans upload ; octets différents → échec sans upload.
  Le garde refuse aussi de publier quand la release existe mais que sa lecture échoue : jamais de repli silencieux
  sur `--clobber`. Le job signé reste donc vert sur une première publication et sur un rebuild identique, rouge sinon.
- **Prouvé en CI le 24/10 au soir**, deux fois :
  - run `40131704996` (tag `v1.0.26` sur `20ea27e`) — le garde **refuse** : `❌ l'APK publié (ae82fbac…) diffère du rebuild CI
    (f0e6aecd…)`, « Publier » et « Vérifier les octets servis » sautées, release intacte (`updatedAt` `19:40:39Z`, taille
    inchangée, octets servis retéléchargés = `ae82fbac…` = `dist/`).
  - run `40132794711` (tag `v1.0.26` sur `3ceb9e2`, source du repli = amont archivé) — le garde **laisse passer** :
    `✅ octets identiques : le rebuild n'apporte rien, aucun upload`, publication sautée, `✅ octets servis = livrable`.
  Le run vert est le régime normal ; le rouge reste la preuve que le garde mord si les octets divergent. `check-release.sh`
  vert sur les quatre étages dans les deux cas.
- Le contrôle « layout TV confronté à la capture de l'amont » est **sauté** (`⏭️`) sur un clone sans APK amont : il dit qu'il
ne juge pas, les autres gardes TV restent actifs. Sur la machine du mainteneur (amont présent) il mord toujours.

## Smoke test du lecteur en conditions réelles (BlueStacks, v1.0.26, 24/10 au soir)

- Ouverture depuis l'accueil (chaîne Recalbox, en direct) : `PlayerActivity` au premier plan en ~15 s, sans HOME ni relance.
  Journal : `chaine pre-capture : recalbox`, `chaine captee : recalbox`, `chat affiche`, `chat restaure affiche`.
- Lecture continue 22:24:08 → 22:33 (≈9 min) : `playlist nettoyee` toutes les ~2 s, **206 playlists** filtrées, aucun
  `E Twouich`, aucun FATAL, aucun ANR ; `dumpsys media_session` = `state=3` (PLAYING) à chaque contrôle ; les images vidéo
  diffèrent d'une capture à l'autre (le direct avance).
- Chat : messages, follows et réponses de l'utilisateur (`endymi0n`) défilent sans interruption, y compris pendant la saisie.
- Saisie : tap sur la pastille → `InputMethodManager showSoftInput view=… app:id/ET_SendMessage`, `inputType=1` ; texte visible
  à l'écran avec curseur. **Rien n'a été envoyé** (pas de message publié dans le chat d'autrui) ; champ vidé ensuite.
- Anti-pub : le sanitizer tourne sur **chaque** rafraîchissement de playlist (206 fois), **0 segment pub retiré** — aucun pod
  SSAI servi pendant la fenêtre : c'est le branchement qui est prouvé, pas le retrait d'un pod.
- **Défaut trouvé (RETOUR masque `SendMessageWindow`), corrigé en v1.0.28** — voir ci-dessous.

Captures et journaux : non conservés (`work/` est jetable) ; les mesures ci-dessus en sont la trace.

## RETOUR dans le lecteur : deux causes distinctes (corrigées en v1.0.28, 25/10)

- **Cause 1 — garde inversé dans `onKeyDown`.** Le patch `PHONE_BACK_TV_NEW` sautait vers la branche téléphone
  avec `if-nez` ; un téléphone rend **0** de `twouichTvInterface()`, donc le téléphone tombait dans la branche **TV**
  (`setVisibility(8)` sur la barre) et la touche était consommée : barre masquée, aucun journal « RETOUR », second appui
  qui sort du lecteur. Le retour de `twouichPhoneBack` était lu de la même façon inversée (`if-nez v0, :cond_1` :
  un appui **non** consommé sortait par `return v3`). Corrigé en `if-eqz` aux deux endroits, avec deux contrôles dans
  `test_smali_branches.py`.
- **Cause 2 — plantage quand le champ a le focus.** Le champ porte un `OnKeyListener` de l'amont : sur RETOUR en
  `ACTION_DOWN` il vidait le brouillon puis appelait `K1(false)`, qui lit `w2().e()` **sans garde** →
  `FATAL EXCEPTION: java.lang.NullPointerException: Attempt to invoke virtual method 'boolean A6.g.q()' on a null object
  reference`, pile `K1` ← `p0` ← `y6/m.onKey` ← `View.dispatchKeyEvent` (mesuré sur BlueStacks, clavier ouvert).
  `_patch_chat_key_listener` rend la touche à `onKeyDown` sur téléphone (TV inchangée) : plus de `K1`, brouillon conservé.
- **Comportement final, mesuré sur l'appareil (v1.0.28 / 174 → 175, `install -r`)** :
  - clavier ouvert, champ focalisé → `RETOUR : clavier ferme, barre de saisie conservee`, `mInputShown=false`,
    `topResumedActivity` reste `PlayerActivity`, dump : `SendMessageWindow` `[0,1184][720,1280]` et champ
    `[12,1198][558,1265]` inchangés, texte `brouillonRETOUR` **conservé** (l'amont le vidait), 0 FATAL.
  - sans clavier → `RETOUR : rendu a la chaine d'origine (touche non consommee)`, retour à `MainActivity` (sortie
    standard, la chaîne d'origine décide) ; plus d'état « joueur ouvert sans barre ».
  - réouverture de la chaîne : barre de nouveau présente avec son texte d'invite, même géométrie.
- Captures (non conservées, `work/` est jetable) : `B1_avant.png` (clavier ouvert, brouillon) et `B2_apres.png`
  (après RETOUR, barre et brouillon intacts), journal `log.txt`. Versions locales 1.0.27 (174, garde seul) et 1.0.28
  (175, les deux correctifs) ; la 1.0.27 est restée locale, la 1.0.28 a été publiée (tag `v1.0.28`, voir
  `CHANGELOG-twouich.md`).
- **Vérification d'un livrable non publié** : `ALLOW_UPDATE_JSON_LAG=1 python patch/tests/test_apk.py` (sans la tolérance,
  le test échoue à dessein — `update.json` doit continuer de décrire la release en ligne, la 1.0.26, pour l'updater des
  utilisateurs ; on ne l'avance qu'au moment de la publication).

## Lecteur téléphone : rendu, PiP et veille (publié en v1.0.29, 09/11)

- **La moitié d'écran était une fausse bonne idée.** Le minimum de 1 356 px en portrait supposait
  `resize_mode="zoom"` ; l'image 16:9 (686 px de haut à pleine largeur) était donc agrandie ~2× et recadrée de moitié
  sur les côtés. Mesuré puis **rejeté** : rendu cassé. La vidéo reste au 16:9 calculé depuis la largeur, en mode `fit`
  d'origine : `ExoPlayer [0,130][1220,816]` = 686 px, image entière, sans bandes ni recadrage.
- **Piège de géométrie : minimum ≠ maximum.** `if-ge v10, v3` saute le relèvement quand la vidéo atteint déjà la
  moitié ; `if-lt` saute exactement le cas à corriger. Deux formes de travail (moitié de zone utile, puis polarité
  inversée) restent dans `patch.py` uniquement comme sources de migration vers la forme livrée.
- **Piège d'écriture du layout.** Quand le chat est déjà au bon format, `rewritten == source` : la suppression du zoom
  calculée en mémoire n'était jamais écrite (log « mode fit » puis fichier inchangé, mesuré le 09/11). Drapeau
  `zoom_removed` + écriture dédiée ; un contrôle verrouille le cas.
- **Veille : `if-eqz` sur un booléen Dalvik branche quand il est FAUX.** Le garde `onStop()` doit démarrer par
  `if-eqz v1, :twouich_screen_off_not_finishing` (isFinishing()==false → vérifier la configuration), puis
  `if-eqz v1, :twouich_screen_off_kept` (pas de recréation → garder la lecture). Avec `if-nez`, HOME démontait.
  `invoke-super onStop()` reste toujours appelé.
- **Preuves appareil (Poco, Android 16)** : HOME → `lecture maintenue (ecran eteint ou bureau)`, `state=PLAYING`,
  service `mediaPlayback` au premier plan, aucun `setStreamEndDone` ; écran éteint → `AudioTrack state:started` et
  playlist filtrée toutes les 2 s. Sur HOME, `disconnectFromSurface` est la perte de surface vidéo, pas l'arrêt.
- **PiP** : `android:visibility="gone"` à l'insertion (et réparation des arbres déjà patchés), réaffiché/masqué avec
  `ButtonGrid` par `twouichPhoneToggleControls`. Deux PiP restent hors du layout TV.
- **Livrables** : `dist/Twouich_v1.0.29.apk` (SHA-256 `27f13bee…`, versionCode 176) publié avec `changelog.html` ;
  l'ancien APK reste `dist/Twouich_v1.0.28.apk` (SHA-256 `62323f5b…`, versionCode 175). Tests de la release :
  voir `CHANGELOG-twouich.md` (v1.0.29). `update.json` avancé après la publication.

## Nettoyage du 10/12 : code mort, dossier de travail, garde orphelin

- **Garde orphelin** : `patch/tests/test_vaft.py` existait mais n'était joué ni par la CI ni par un
  script quelconque. Il est maintenant dans la liste unique `patch/tests/tests.txt` (voir plus bas).
  Un garde qui ne s'exécute jamais ne garde rien.
- **Valeurs figées dupliquées** : `patch.py` portait encore `DEFAULT_APK_NAME = "Twouich_v1.0.21.apk"`,
  plus `--version-name v1.0.21` et `--version-code 168` en défaut. Un appel manuel sans argument
  produisait un APK dont l'updater visait un asset inexistant. Ces défauts sont partis : `build.sh`
  passe les valeurs, et sans elles on lit **l'arbre lui-même** (`apktool.yml`, nom d'APK dérivé).
  La reprise sur une copie patchée (`DEVICE-JOURNAL.md` §8.17) marche donc encore ; sa commande y est
  corrigée, elle omettait `--release-date`, déjà obligatoire avant ce nettoyage.
- **Constantes mortes** retirées : `CHAT_HINT` et `CHAT_HINT_LEGACY` (le texte vit dans
  `patch/res/layout/include_send_chat_message_window_phone.xml`).
- **Dossier de travail** : `work/inspect/` (arbre de décodage manuel du 06/11, regénérable par
  `apktool d`), `work/published/` (copie de `dist/Twouich_v1.0.28.apk`, SHA-256 identique vérifié),
  les `__pycache__/` et `dist/*.idsig` sont retirés. `work/` ne garde que les caches régénérés par le build de
  vérification du 10/12 (`decoded/`, `build/`, `upstream/`) : désassemblage et recompilation coûtent plusieurs
  minutes ; rien n'y est suivi par git.
- **`.gitignore`** : `/work/` ignoré en bloc — rien n'y a jamais été suivi, et `git status` passait
  d'un parcours de plusieurs centaines de Mo à 0,05 s.
- **Aides mortes retirées** : `screen_has()` (`patch/device-ui.sh`) et `fail()`
  (`patch/tests/test_device_ui.sh`) n'étaient appelées nulle part ; supprimées.
- **Code mort, 2e passe** : `LFH_SIG` (`patch/normalize_apk.py`), `STAMP`
  (`patch/tests/test_normalize_apk.py`) et `import re` (`patch/tests/test_sanitizer.py`) n'ont
  aucune référence hors de leur définition (mesure AST et `git grep`) ; retirés. Le reste est
  référencé : fixtures par les tests, `fake-adb.py` par `test_device_ui.sh`, `beta_144.apk` par
  `build.sh` et `test_apk.py`, `check-release.sh` et `analyze_device_log.sh` par les procédures.
  Gardés volontairement : `dist/` (quatre APK publiés, historique local), `images/maj-*.jpg`
  (aucun lien dans le dépôt ; gardées par prudence pour des notes de release hors dépôt, à retirer si
  personne ne les réclame), `keys/` et `tools/` (ignorés).
- **Les trois formes d'appel sont exécutées, pas supposées** : `build.sh` (cinq arguments) → APK non
  signé `6b6d7092…` ; `python patch/patch.py --decoded work/decoded --release-date 2026.11.09`
  (valeurs lues dans `apktool.yml`) → exit 0 ; procédure de `DEVICE-JOURNAL.md` §8.17 sur une copie de
  l'arbre, deux passes → `diff -rq` vide. `check_phone_geometry.py` ne simule plus un `sys.argv` :
  `main()` n'y est jamais appelé, ces valeurs étaient mortes.
- **`AGENTS.md` était en `skip-worktree` le 10/12** ; le drapeau n'est plus posé : sa modification
  (une ligne, `test_vaft.py`) est sur disque et `git status` la montre.
- **Vérifications** : suite complète rejouée ; les compteurs courants vivent dans `memory.md` (« Tests locaux »).
  `SKIP_SIGNING=1 bash patch/build.sh` exit 0, APK non signé `6b6d7092…` et 2 241 entrées canonisées
  (même empreinte qu'avant la passe). Les deux entrées `device` qui demandent une installation ou une
  navigation manuelle restent non jouées (voir « Tests locaux »). Rien n'est commité.

## Liste unique des tests (10/12)

- **Une seule source** : `patch/tests/tests.txt`. Chaque ligne porte ses portées (`ci`, `behaviour`,
  `local`, `release`, `device`, `radar`) et la commande, jouée depuis la racine. Quatre lecteurs : la CI
  build (`--check` puis `--scope ci`, un seul step par job), le job radar (`--check` puis `--scope
  radar`), `test_script_paths.py` (portée `behaviour`, rejouée hors du dépôt) et
  `AGENTS.md` §5, qui renvoie au fichier sans recopier la liste. Le job release vérifie le livrable par
  `--scope release` : plus aucun workflow ne nomme un test en direct.
- **Garde anti-orphelin** : `run_tests.py --check` traite **tout fichier de `patch/tests/`**
  comme un test (sauf le lanceur et `fixtures/`), et tout `patch/test*.sh` — pas seulement les
  noms `test_` / `check_`. Il refuse une commande en double, une portée inconnue ou vide, un
  script absent, et, pour les commandes littérales, un test nommé en direct dans un `run:`
  de **n'importe quel** workflow : tout `.github/workflows/`, `.yml` ou `.yaml`,
  sous-dossiers compris. Seules les valeurs `run:` sont lues :
  les métadonnées (`name:`, `env:`, `paths:`) passent.
  Les continuations `\` sont rejointes (un `\` final impair, hors single quotes),
  donc `patch/te\` + `st_apk.py` est vu comme `patch/test_apk.py`. Un antislash pair ne joint pas.
  Chaque ligne est découpée sur `;`, `&&`, `&`, `|` et les parenthèses, guillemets et commentaire
  respectés ; seules les commandes qui commencent par une affectation, un mot réservé, un
  interpréteur, un lanceur ou un chemin exécutable sont examinées :
  `echo "test_apk"`, `ls patch/tests`, `echo test_apk; python -m pip` et
  `python -m pip --version  # test_apk.py` passent. Quatre règles :
  un nom de test sans extension (`test_apk`, `check-secrets`), avec ou sans `.py`, chemin,
  guillemets ou `-m` ; tout `patch/test…` autre que `run_tests.py` (dossier et glob compris) ;
  un motif à métacaractère qui correspond à un script de la liste
  (`patch/check-*.py`) ; les lanceurs (`pytest`, `unittest`, `tox`, `nox`). Il tourne en CI et au
  job radar avant leur portée. Sonde du 10/12, hors suite : 33/33 formes d'exécution refusées,
  11/11 formes inoffensives acceptées. État de la suite et nombre de workflows : `memory.md` (« Tests locaux »).
  Limites assumées : le scan textuel ne suit pas une valeur construite ou lue ailleurs
  (variable d'une ligne précédente, nom reconstruit par variables, backticks, fichier, pipe) ;
  le contenu d'un heredoc n'est pas examiné.
- **Refus de la liste couverts (11/12)** : `test_run_tests_check.py` prouve `--check` = 1 sur un
  fichier orphelin, une commande en double, une portée inconnue, une portée vide (`radar` retirée)
  et un script absent (`.py` et `.sh`). Chaque scénario part d'un monde de fixtures complet et
  n'introduit qu'un défaut : le KO doit afficher `1 défaut(s)`. **33/33** (19 avant cette passe).
- **Preuve de morsure** : `test_run_tests_check.py` (portée `ci,behaviour`) monte un
  répertoire de workflows jetable hors du dépôt, puis le supprime. Un `run:` en bloc nommant
  `test_apk.py` et un `run:` en ligne nommant `test_script_paths.py` font sortir le CLI `--check`
  avec le code 1 ; le KO donne le fichier, la ligne et le nom du test, et un seul défaut. Un
  workflow qui passe par `run_tests.py` sort 0, même quand un `name:` de step et un `env:` nomment
  un test — seules les valeurs `run:` sont lues — et le vert revient dès que le fautif est retiré.
  Il exige aussi que le dépôt réel passe `--check`, que le scan couvre tous les workflows, et que son
  propre chemin figure dans `tests.txt` portée `ci` : sans cette ligne, `--check` voit un orphelin
  et ce test échoue.
- **Effet** : `test_brand.py` et `test_apk.py` restent hors CI ordinaire (portées `local` : polices
  Windows et APK signé ; `release` : après le build signé) ; `test_radar.py`, `test_normalize_apk.py`
  et `test_analyzer.sh` entrent dans la portée `ci`, où ils ne tournaient pas.

## Reproductibilité signée, exécutable (10/12)

- **Commande** : `bash patch/check-reproducible.sh`. Un seul appel : copie de la référence **avant**
  le build (`patch/build.sh` efface `dist/`), rebuild signé, comparaison octet pour octet, puis
  relecture de `zipalign verified` et `signature verified [v1, v2, v3]`. Code 1 et message clair si
  les octets diffèrent. `SKIP_SIGNING` est ignoré : sans signature, `build.sh` laisse `dist/` intact et
  la comparaison ne prouverait rien (faux vert mesuré). La copie de travail et tout `*.idsig` partent
  dans un `trap` ; si le build s'interrompt avant d'écrire `dist/`, la référence par défaut y est
  remise, jamais une référence passée en argument.
- **Test négatif** : `bash patch/check-reproducible.sh <copie-altérée>` sort en code 1
  (« rebuild DIFFÉRENT de la référence »). Éprouvé le 10/12 sur une copie du livrable avec un octet
  changé, pas supposé.
- **Mesure** : builds signés identiques au témoin et à l'asset servi par la release v1.0.29
  (`cmp` = 0), y compris après `rm -rf work/decoded work/build` (chaîne à neuf). SHA-256 et taille
  sont en tête de `memory.md` : pas de troisième copie dans ce journal. Certificat `CN=Twouich`, alias
  `twouich-dev`, empreinte `C6:A1:10:9A:…:FB:13`.
- **Avant chaque tag.**

## Évolutions proposées, non faites (10/12)

1. **Journal de session formaté** : `memory.md` dépasse 300 lignes et référence des traces disparues
   (`work/device-test/`, `work/smoke_*`). Déplacer l'historique daté dans `JOURNAL.md` garderait
   `memory.md` comme état courant, ce qu'il prétend être.

## Release v1.0.30 (10-11/12/2026)

- Version de maintenance : aucun changement de comportement de l'application.
- CI : run tag [48677782716](https://github.com/Endymi0n74/Twouich/actions/runs/48677782716) vert — build signé, tests `ci` + `release`, publication de l'APK et de `changelog.html`, octets servis vérifiés.
- APK publié : 11 323 517 octets, SHA-256 `ecfccb9d8418b5f58bcd9b9905b8a2caa5ddf3e792f8d19a47b4a164fea2981d` ; le rebuild local et l'asset servi sont identiques.
- `update.json` annoncé après la publication (`ReleaseDate` exacte `2026-12-11T00:03:11Z`).
- `check-release.sh` : **4/4 vert** après le push de l'annonce — `update.json` → tag → assets → octets servis ; SHA local = servi (`ecfccb…`).

## Nettoyage — caches et traces (11/12/2026)

- **`patch/clean-work.sh`** : `--caches`, `--traces`, `--all`, `--apply`. Une seule table `TARGETS` (catégorie|chemin|description) alimente l'aide ET la collecte : aucune cible ne peut être annoncée sans être traitée, ni l'inverse. L'alias `--dry-run` a été retiré ; **simulation par défaut**, chaque cible est affichée avec sa taille et le total, rien n'est supprimé sans `--apply`.
- **Garde-fous en dur** : `dist/`, `keys/`, `tools/` et `patch/upstream/` ne sont jamais des cibles, même si une future liste les visait ; tout `..` est refusé et une cible doit rester dans `work/` ou être un cache Python. `work/upstream/` et `work/published/` ne sont pas des cibles.
- **Nettoyage réel (11/12)** : `--all --apply` → 7 éléments, 154,9 M annoncés. `du -sk work` passe de 158 220 K à 8 K, soit **158 212 K libérés (154,5 Mio)**. `work/` ne garde que `work/upstream/` (vide) ; `work/published/` était déjà absent avant et le reste ; empreintes SHA-256 de `dist/`, `keys/`, `tools/`, `patch/upstream/` et `work/upstream/` identiques avant/après. Un second passage relève 0 élément.
- **Test** : `patch/tests/test_clean_work.sh` (portée `ci,behaviour`) : **73/73**. Faux dépôt sous `work/` ; vérifie l'aide issue de `TARGETS`, le refus de `--dry-run`, des tailles non nulles, les sentinelles croisées (les caches survivent à `--traces`, une trace survit à `--caches`), le `__pycache__` racine, les six chemins préservés et l'idempotence.
- **Checks après nettoyage** : `run_tests.py --check` 0 ; `--scope ci` 15/15, dont `test_script_paths.py` 61/61 (rejeu hors dépôt) ; `--scope local` 2/2.

## Politique de `dist/` — historique local (11/12/2026)

- **Décision : `dist/` est l'historique local des livrables Twouich publiés**, pas un simple dossier de sortie. Il ne contient que des APK identiques à un asset de release.
- **Vérifié avant tout retrait (11/12/2026)** : les octets servis par les quatre releases ont été téléchargés et comparés (`gh release download` puis `sha256sum`), pas seulement les métadonnées. **4/4 identiques** :

| APK | Octets | SHA-256 | Release | Git |
|---|---:|---|---|---|
| `Twouich_v1.0.25.apk` | 11 327 613 | `23d23872acb51c7127abf2621f61595591d0f4eae0b58dddcbcfcc965c4b5e4c` | v1.0.25 | suivi |
| `Twouich_v1.0.28.apk` | 11 323 517 | `62323f5b43caeca3f91a0677b1f44ab49d94e93bdf3e9bf0b3aeeff0f2e1571f` | v1.0.28 | suivi |
| `Twouich_v1.0.29.apk` | 11 323 517 | `27f13bee1cb1c0457a86201f4c47491e4da9fc392e745c70099eafd76d706936` | v1.0.29 | suivi |
| `Twouich_v1.0.30.apk` | 11 323 517 | `ecfccb9d8418b5f58bcd9b9905b8a2caa5ddf3e792f8d19a47b4a164fea2981d` | v1.0.30 | ignoré (local) |

- **Signatures revérifiées (11/12/2026)** : les quatre APK passent `zipalign verified` et `signature verified [v1, v2, v3]`, avec le même certificat `c6a1109a473963c8cf7013e2d692d2d79891c5dc1306f5e3ff61d100a4cffb13`. Aucun APK historique n'est dégradé. `check-dist.sh` contrôle désormais la signature hors ligne dans les deux modes, puis compare le SHA-256 des assets publiés.
- **Précisions absentes d'`AGENTS.md` §2.3** : le livrable courant de `patch/build.sh` doit être présent ; aucun intermédiaire ni APK non signé ; un APK sans release ne se supprime pas sans décision explicite.
- **Aucun retrait** : historique conservé (45,3 Mo, dont 34,0 Mo suivis par git). Il couvre une suppression d'asset côté GitHub — précédent : `beta_144.apk` amont supprimé le 24/10 ; `build.sh` ne remplace que le livrable courant.

## Découpage de `patch.py` (11/12/2026)

- **Architecture** : `patch.py` (127 lignes) ne garde que le CLI et l'ordre des étapes. Le code vit dans `patch/patchlib/` :

| Module | Rôle | Lignes |
|---|---|---:|
| `constants.py` | gabarits smali, noms de fichiers, valeurs figées | 1 645 |
| `common.py` | journal, échec bruyant, remplacement, localisation | 65 |
| `greffon.py` | smali, Firebase, services, self-test, updater | 453 |
| `identite.py` | marque, manifeste, pages, « Application info » | 454 |
| `telephone.py` | lecteur empilé, chat, PiP, cartes, navigation | 2 651 |
| `controles.py` | vérification de l'arbre, bloc extrait de `main()` | 496 |

- **Preuve d'octets** : build non signé de référence avant découpage = `d9e850e342b41f2e130fc7f0eace37661fd8534c3d3f10a21a146aa2b78a1796`, 11 112 229 o. Après découpage, décodage neuf + build non signé = **même SHA**, `cmp` identique. Un second passage de `patch.py` sur l'arbre déjà patché, suivi d'un rebuild, redonne encore ce SHA.
- **Comparaison APK** : `dist/Twouich_v1.0.30.apk` (signé) contre le build non signé → 2 241 entrées communes, **0 différence de contenu**, aucune entrée en plus ou en moins hors signature ; seules les trois entrées `META-INF` de signature v1 manquent (attendu).
- **Tests** : `test_smali_branches` **90/90**, `test_update_check` **26/26**, `test_vaft` **20/20**, `check_phone_geometry.py` OK, `test_script_paths` **68/68**, `run_tests.py --scope ci` **15/15**, `--scope local` **2/2**. `test_apk.py` est vert sur `dist/` ; sur l'APK non signé renommé, seul le contrôle « signature v1 présente » échoue, ce qui est attendu.
- **Tests adaptés** : `test_smali_branches`, `test_update_check` et `test_vaft` lisent désormais `patch/patchlib/*.py` (les gabarits et constantes ne sont plus dans `patch.py`) ; les vérifications sont inchangées. `BRAND_EMIT` est ancré sur `__file__` dans `constants.py` pour satisfaire la règle R3 de `test_script_paths`.

## État final nettoyé et preuve (11/12/2026)

- **Reproduction** : deux décodages neufs indépendants (`work/decoded` et `work/build` supprimés entre les deux) + `SKIP_SIGNING=1 bash patch/build.sh` → `d9e850e342b41f2e130fc7f0eace37661fd8534c3d3f10a21a146aa2b78a1796` (11 112 229 o) aux deux passages, `cmp` sans différence.
- **Comparaison ZIP** : `dist/Twouich_v1.0.30.apk` contre le build non signé → 2 241 entrées communes, **0 différence de contenu**, aucune entrée en plus ou en moins hors signature ; seules les trois entrées `META-INF` de signature v1 manquent (attendu).
- **Test APK** : `test_apk.py` lit l'APK amont versionné `patch/upstream/beta_144.apk` au lieu de `work/upstream/` (vide après nettoyage) ; le contrôle des layouts TV s'exécute et passe, il n'est plus sauté.
- **Tests sur l'état avec arbre décodé** : smali **90/90**, update **26/26**, vaft **20/20**, géométrie OK, chemins **68/68**, local **2/2**, ci **15/15**, `test_apk` vert.
- **Tests sur l'état final nettoyé** (`work/` = 8 K, `work/upstream/` vide, aucun `__pycache__`) : `--check` 0, smali **90/90**, update **15/15** (la section « arbre décodé » est sautée faute d'arbre, comme documenté), vaft **20/20**, géométrie OK, chemins **68/68**, `test_apk` vert, local **2/2**, ci **15/15**.

## Certificat vérifié au moment de signer (11/12/2026)

- **Garde ajoutée** : `patch/build.sh` signe via
  `patch/lib/verify_signature.sh` dans `work/build`. Le module vérifie zipalign,
  v1+v2+v3 et compare l'empreinte du certificat à `CERT_SHA256`. Le remplacement
  de `dist/Twouich_*.apk` n'a lieu qu'après ce contrôle.
- **Mauvaise clé** : code 1, suppression de l'APK de travail, message
  `certificat de signature inattendu` avec les deux empreintes. Aucun nouveau
  livrable n'est produit et l'ancien `dist/` reste intact, donc la CI de tag
  s'arrête avant publication.
- **Preuve réelle** sur `dist/Twouich_v1.0.30.apk` : empreinte attendue → code
  0 ; `CERT_SHA256` forcé à zéro → code 1. Le vrai `uber-apk-signer` est utilisé.
- **Test** : `test_verify_signature.sh` **37/37** avec faux `java` ; couvre le
  bon certificat, la mauvaise clé, les schémas incomplets, zipalign absent,
  l'empreinte illisible, le vérificateur en échec, l'outil, le keystore ou
  l'APK absent, `CERT_SHA256` vide et le signer en échec. Il exécute la
  signature et prouve que le livrable n'est remplacé qu'après le contrôle.
  Liste unique : 23 entrées, 20 fichiers, 17 scripts ; chemins **78/78** ;
  `test_run_tests_check` **33/33**.
- Aucun commit, aucune publication.

## Notes d'édition (11/12/2026)

Notes ajoutées lors du déplacement, sans modifier les sections datées :

- `test_apk.py` lit désormais l'APK amont versionné
  `patch/upstream/beta_144.apk` : le contrôle des layouts TV s'exécute
  toujours (section « Ce qu'il reste à faire / surveiller »).
- Le journal de session proposé le 10/12 est réalisé : `JOURNAL.md` existe,
  `memory.md` ne garde que l'état courant (section « Évolutions proposées,
  non faites (10/12) »).
- La table de découpage indique 496 lignes pour `controles.py`, taille au
  moment du découpage ; le commentaire de renvoi ajouté depuis porte le
  fichier à 497 lignes (état courant dans `memory.md`).
- Deux renvois de compteurs ont été précisés vers `memory.md`, et le renvoi
  « en tête de ce fichier » a été corrigé en « en tête de `memory.md` ».
