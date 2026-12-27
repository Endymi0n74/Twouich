# Procédure de test anti-pub sur un appareil réel

Objectif : prouver, avec les traces de l'appareil lui-même, que les plages publicitaires sont
retirées **pendant** une coupure réelle — et pas seulement que l'app « a l'air de marcher ».

## État courant — 27/12/2026

| Point | Valeur |
|---|---|
| Version validée sur appareil | **`v1.0.34`** (versionCode 181), mesure du **27/12/2026** (Freebox Player POP, Android 10) — publiée le 27/12/2026 |
| Verdict self-test | **`SELFTEST 31/31 verifications, flux filtre : 328 octets`** — sonde `app_process` sur le dex du livrable, puis au lancement de l'app installée |
| Octets installés | SHA-256 `37327b3a…dc4ff4` = `dist/Twouich_v1.0.34.apk` (relevé sur l'appareil et après `pull`) |
| Version publiée | **`v1.0.34`** (versionCode 181, 27/12/2026) — `update.json` la décrit (release « latest ») |

La v1.0.34 est la version TV seule renommée TwouichTV : interface TV intacte (rails « Followed (2) »
et « Followed Channels (19) », session Twitch conservée), pages À propos, Nouveautés
(`TwouichTV v1.0.34 (2026.12.27)`) et confidentialité (`Politique de confidentialité — TwouichTV`)
au nom TwouichTV. Lecture réelle : deux captures de 5 min (Niniste 147 playlists, JLTomy 150
playlists), `chaine captee` tracée pour chacune, 0 erreur de lecture, 0 marqueur inconnu, **aucune
pub servie pendant la capture** (pas de retrait réel observé) ; le retrait est prouvé par le
self-test 31/31 sur les octets du livrable. Mise à jour automatique non rejouée : la v1.0.34 est la dernière annoncée (181 = version
installée, aucun dialogue attendu). Détail : `DEVICE-JOURNAL.md` § 8.32.

## Par objectif — la commande et sa section

| Objectif | Commande | Section |
|---|---|---|
| Prouver le filtre sur l'appareil, sans attendre un direct | `bash patch/test-selftest.sh` | § 0.1 |
| Contrôler une release publiée : tag, assets, octets servis | `bash patch/check-release.sh` | § 0.2 |
| Installer l'APK et capturer un direct | `bash patch/test-device.sh` | § 2, § 5 |
| Observer un direct longtemps, sans terminal occupé (navigation à la main) | `bash patch/test-live.sh --duration 600` | § 2 |
| Rendre le verdict d'une capture | `bash patch/analyze_device_log.sh <capture>` | § 5 |
| Piloter l'interface : focus, D-pad, bouton | `bash patch/device-ui.sh nav "<texte>" && bash patch/device-ui.sh press` | § 8.0 → § 8.7 |
| Voir les vues que `uiautomator` cache (`GONE`) | `adb -s <serial> shell "dumpsys activity top"` | § 8.8 |
| Diagnostiquer un échec | — | § 6 |

Six scripts font tout le travail :

| Script | Rôle |
|---|---|
| `patch/test-selftest.sh` | **verdict déterministe** : rejoue des playlists publicitaires Dans le code compilé, sur l'appareil, sans attendre une coupure (§ 0.1) |
| `patch/test-device.sh` | trouve `adb`, choisit l'appareil, installe l'APK, lance la capture `logcat` filtrée, puis analyse |
| `patch/test-live.sh` | **observation longue en direct** : enchaîne les étapes mécaniques de la recette du § 2 (capture détachée surveillée + verdict) ; la navigation et l'observation restent à la main |
| `patch/device-ui.sh` | **pilotage de l'interface** : mesure le canal d'entrée (tactile ou touches), lit le focus, navigue au D-pad et active un bouton (§ 8) |
| `patch/analyze_device_log.sh` | verdict d'une capture existante (utilisable seul) |
| `patch/check-release.sh` | la release publiée correspond-elle au livrable et à `update.json` (§ 0.2) |

**Ce fichier est le guide d'exécution** : ce qu'on lance, et comment lire le verdict. Le parcours
de mise à jour (§ 0.2) reste ici avec ses preuves : il se rejoue. Les campagnes datées qui ne
servent pas à exécuter un test — § 0, § 0.3, § 8.9 → § 8.27 — sont dans
[`DEVICE-JOURNAL.md`](DEVICE-JOURNAL.md).

Les numéros de section sont les mêmes dans les deux fichiers : un renvoi « § 8.17 » désigne la
même section, où qu'elle vive.

| Section | Où |
|---|---|
| § 0.1, § 0.2 | ici — self-test embarqué, mise à jour automatique |
| § 1 → § 7 | ici — brancher, lancer, lire le verdict, dépanner |
| § 8.0 → § 8.8 | ici — méthode de pilotage de l'interface |
| § 0, § 0.3 | journal — état de validation, observation smartphone |
| § 8.9 → § 8.27 | journal — recettes et campagnes datées |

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

Le script : installe le livrable de `dist/` désigné par `APK_NAME` dans `patch/build.sh`, vérifie
que la version installée est bien `VERSION_NAME` (et **avertit si ce n'est pas notre build**), vide
le tampon `logcat`, puis capture avec le filtre :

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
| `test-live.sh` s'arrête sur « N client(s) logcat résiduel(s) — arrêt » sans capture | le nettoyage des clients logcat tuait le lanceur lui-même quand sa ligne de commande contenait `logcat` (ex. `mv` ou redirection vers `logcat-live.out`) | corrigé le 27/12 : les lignes de commande `*test-live*` sont exclues du nettoyage (PowerShell et Unix) ; sinon lancer le script sans `logcat` dans la ligne de commande |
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

---

**La suite du § 8 est dans le journal.** La recette d'acceptation du chat repliable (§ 8.9) et
les campagnes datées (§ 8.10 → § 8.27) vivent dans
[`DEVICE-JOURNAL.md`](DEVICE-JOURNAL.md), avec leurs numéros d'origine. Ce guide s'arrête à la
méthode (§ 8.0 → § 8.8) : elle ne change pas d'une campagne à l'autre.
