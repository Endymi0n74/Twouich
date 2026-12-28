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
preuve finale) · 26/12 (peau téléphone Twitch mobile, `mobile_ui.py`,
v1.0.32 locale, docs et `EVOLUTIONS.md`) · 26/12 soir (sélecteur
'd'émoticônes du chat téléphone, v1.0.32 locale) · 27/12 (émotes natives
Twitch, panneau Récompenses, pause du chat, v1.0.32 locale) · 27/12
(parité chat TV → téléphone, rotation du panneau d'émoticônes, peau du
chat ; v1.0.33 publiée le 27/12) · 27/12 (retrait complet de la version
téléphone, renommage en TwouichTV ; v1.0.34 publiée le 27/12 ; dépôt et
releases renommés en TwouichTV ; v1.0.35 embarque l'URL TwouichTV ; captures
README refaites et mise à jour 181 → 182 par l'app sur la Freebox ;
captures ajoutées aux README ; contrôle des images locales README dans
`test_sync_readme` et dans `--check` de `sync-readme.py`).

## 28 décembre 2026 — images HTML `<img src=…>` dans le contrôle des README

Demande : « Étends le contrôle des images des README aux balises HTML
`<img src=…>` : une image HTML absente du disque ou citée d'un seul côté
doit aussi faire échouer test_sync_readme et sync-readme.py --check. »

- **Contrôle étendu** (`patch/sync-readme.py`). `local_images()` lit aussi
  les balises `<img … src=…>` : casse indifférente, `src` entre guillemets
  doubles, simples ou sans guillemets, autres attributs ignorés (`data-src`
  n'est pas confondu avec `src`) ; images Markdown et HTML mêlées restent
  dans l'ordre d'apparition ; URL distantes (`http(s):`, `//`, `data:`)
  ignorées comme avant. `image_problems()` et `check()` (règle 6) héritent
  du contrôle : image HTML absente du disque ou citée d'un seul côté →
  `--check` rouge (code 1). En-tête du module mis à jour.
- **Tests** (`patch/tests/test_sync_readme.py`). Syntaxes HTML (casse,
  guillemets, sans guillemets, `data-src`, `>` dans un attribut antérieur,
  espaces autour du `src`, Markdown dans un attribut sans image fantôme),
  ordre Markdown+HTML, image HTML absente des deux README, citée seulement
  en FR, seulement en EN, et trois cas via `--check` (image HTML absente
  sur les README réels, HTML citée seulement en FR sur les README réels,
  HTML existante citée seulement en FR via un arbre temporaire et le
  paramètre `root`). `run_check()` transmet `root`. 48/48 (36 avant).
- **Audit.** Balise `<img …>` consciente des guillemets (`alt="a > b"`
  avant `src` n'occulte plus l'image), `src` détouré de ses espaces, et
  syntaxe Markdown dans un attribut HTML ignorée (pas d'image fantôme).
- **Résultat.** `test_sync_readme.py` 48/48 ; `sync-readme.py --check` vert
  (v1.0.35, publiée ; les README réels n'ont aucune balise `<img>`) ;
  `check-secrets.py` 0 secret ; `run_tests.py --check` vert (23 entrées).

## 28 décembre 2026 — contrôle des images locales commité (11ff127), audit appliqué (463d521)

Les deux fichiers restés modifiés (contrôle des images locales dans
`--check` de `patch/sync-readme.py`) sont commités et poussés sous
`11ff127` ; la CI run `52233608486` est verte (99/99 vérifications,
`test_sync_readme.py` 34/34).

- **Commit `11ff127`.** `patch/sync-readme.py` expose `IMAGE_RE`,
  `local_images()` et `image_problems()`, appelés par `check()` (règle 6) ;
  `test_sync_readme.py` réutilise ces helpers au lieu de les dupliquer et
  exerce les cas négatifs via `--check` (code 1) : image absente du disque,
  citée seulement en FR, seulement en EN, ordre différent.
- **Audit (`463d521`).** `image_problems()` distingue « même chemins,
  nombre d'occurrences différent » de « même contenu, ordre différent » ;
  `check()` prend un paramètre `root` (défaut `ROOT`) pour tester un arbre
  synthétique ; deux contrôles ajoutés : image absente des DEUX README au
  même chemin (deux absences, pas d'écart de liste) et même chemin deux
  fois en FR, une fois en EN (occurrences).
- **Résultat.** `test_sync_readme.py` 36/36 ; `sync-readme.py --check`
  vert (v1.0.35, publiée) ; `check-secrets.py` 0 secret ; `run_tests.py
  --check` vert (23 entrées) ; CI relancée sur `origin/master`.

## 27 décembre 2026 — contrôle des images locales aussi dans sync-readme.py --check

Reprise de la demande du 27/12 : le contrôle des images locales est porté
par `test_sync_readme.py` ET par `--check` de `patch/sync-readme.py`, pour
que la CI le couvre dans les deux tests.

- **Source unique.** `patch/sync-readme.py` expose `IMAGE_RE`,
  `local_images()` et `image_problems()` ; `check()` (mode `--check`)
  rejette une image locale absente du disque et une liste de images
  différente entre `README.md` et `README.en.md` (même ordre exigé).
  Le test `test_sync_readme.py` réutilise ces helpers au lieu de les
  dupliquer. Le contrôle reste à 34/34.
- **Résultat.** `python patch/sync-readme.py --check` vert sur les README
  réels (5 images, même liste FR/EN) ; `python patch/tests/test_sync_readme.py`
  34/34 ; `check-secrets.py` 0 secret ; `run_tests.py --check` vert.
- **Commit et CI.** Commit `337a813` poussé sur `master` ; CI run
  `52196718462` : 99 vérifications passées, 0 échec.
- **Note.** Les helpers de `patch/sync-readme.py` vérifient aussi les
  README passés à `check()` (tests synthétiques sans image locale : aucune
  régression).

## 27 décembre 2026 — contrôle des images locales des README dans test_sync_readme

Demande : « Ajoute un contrôle dans test_sync_readme qui vérifie que chaque
image locale citée dans les README existe et que FR et EN citent la même
liste, puis relance le test. »

- **Contrôle ajouté** (`patch/tests/test_sync_readme.py`). `local_images()`
  extrait les chemins locaux des images Markdown en ligne `![…](…)` (titre
  `"…"` et chemin `<…>` acceptés, URL `http(s)://`, `//` et `data:`
  ignorées) ; `image_problems()` signale une image locale absente du disque
  (chemin relatif à la racine du dépôt) et une liste différente entre
  `README.md` et `README.en.md` (absente d'un côté ou ordre différent).
  Quatre cas négatifs exercés : fichier absent (`images/absent.jpg`), image
  citée seulement en FR, seulement en EN, même contenu dans un autre ordre ;
  cas positifs : chemins cohérents, images distantes ignorées, syntaxes
  titre et chevrons. Sur les README réels : 5 images locales, présentes et
  dans le même ordre en FR et EN.
- **Résultat.** `test_sync_readme.py` : 34/34 (27 avant) ; `sync-readme.py
  --check` vert ; `check-secrets.py` 0 secret. Travail commité sous `e7b33e3`.

## 27 décembre 2026 — les trois captures refaites ajoutées aux README FR et EN

Demande : « Ajoute les trois captures refaites (réglage d'accent, dialogue
de mise à jour et installeur) aux README FR et EN pour qu'elles
s'affichent, avec une légende courte pour chacune. »

- **README.md et README.en.md.** Les trois captures sont ajoutées à la
  galerie d'en-tête, après le splash et l'accueil, chacune suivie d'une
  légende courte (FR : réglage d'accent avec « TwouichTV » coché par
  défaut, dialogue de mise à jour avec la nouvelle version proposée,
  installeur Android au nom de TwouichTV) et d'un texte alternatif
  descriptif ; images en 1280×720 (`images/reglage-accent-twouich.jpg`,
  `images/maj-dialogue.jpg`, `images/maj-installeur.jpg`).
- **Docs.** `memory.md` et `EVOLUTIONS.md` n° 6 : les README affichent
  les cinq captures. `sync-readme.py --check` vert (les images et légendes
  ne sont pas des sections possédées), `test_sync_readme.py` vert,
  `check-secrets.py` 0 secret. Travail d'abord laissé sur disque
  (AGENTS.md § 2.1), puis commité et poussé sur demande.

## 27 décembre 2026 — captures README sur la Freebox POP, mise à jour 181 → 182 par l'app

Demande : « Refais sur la Freebox Pop la capture du réglage d'accent et
les captures maj-* pour le README, avec le nom TwouichTV. »

- **Réglage d'accent (Freebox Pop, v1.0.35).** Accueil → Settings →
  Settings → General settings → Accent color : liste des accents avec
  « TwouichTV » coché, accueil violet et aperçu du direct à gauche.
  Capture 1920×1080 → 1280×720 : `images/reglage-accent-twouich.jpg`
  (95 522 o, SHA-256 `0eeb0482…`).
- **Parcours de mise à jour rejoué sur la Freebox (181 → 182 par l'app).**
  Rétrogradation volontaire `adb install -r -d dist/Twouich_v1.0.34.apk`
  (`firstInstallTime` inchangé), lancement à froid : `UpdateActivity`
  s'ouvre seule (relevée à 4 s ; « New update available! — Version:
  v1.0.35 / Version code: 182 ») → `images/maj-dialogue.jpg` (65 691 o,
  SHA-256 `52e7e071…`) ; « Install update » → installeur Android « TwouichTV »
  avec son icône → `images/maj-installeur.jpg` (51 105 o, SHA-256
  `6c7ba0c9…`). Validation d'« INSTALLER » (focus vérifié à l'arbre) →
  v1.0.35 installée (`lastUpdateTime` 22:23:50, `firstInstallTime`
  2026-09-16 20:35:14 inchangé), `base.apk` relu = SHA `4570bcfa…` =
  livrable. Relance : `FireTVMainActivity` seule, aucun dialogue après
  16 s, `SELFTEST 31/31`. Détail et pièges de la télécommande :
  `DEVICE-JOURNAL.md` § 8.34.
- **Docs.** `EVOLUTIONS.md` n° 5 (mise à jour 181 → 182 faite) et n° 6
  clos ; `memory.md`, `CREDITS.md`, `TEST-DEVICE.md`, `DEVICE-JOURNAL.md`
  § 8.34. README inchangés : le splash et l'accueil référencés gardent
  leurs captures ; les trois autres restent dans `images/` sans être
  affichées.

## 27 décembre 2026 — v1.0.35 : URL Endymi0n74/TwouichTV dans l'APK (versionCode 182)

Demande : « Publie une v1.0.35 (versionCode 182) pour embarquer l'URL
Endymi0n74/TwouichTV dans l'APK : build, tests, tag, release « TwouichTV
v1.0.35 », update.json après la release, README et check-release.sh. »

- **Version.** `patch/build.sh` : `VERSION_CODE=182`, `VERSION_NAME="v1.0.35"`,
  `APK_NAME="Twouich_v1.0.35.apk"`, date affichée `2026.12.27` inchangée.
  `CHANGELOG-twouich.md` : entrée v1.0.35 (URL du dépôt dans l'application,
  outillage et docs au nom TwouichTV, garde-fou du dépôt) ; miroir
  `WHATS_NEW_EN["v1.0.35"]` ; README régénérés.
- **Livrable.** `dist/Twouich_v1.0.35.apk`, 11 235 074 o, SHA-256
  `4570bcfaccfef51391811f932f4651aae519e5770aa14b094704c5846b908ccd`.
  Build : **107 contrôles OK** (31 assets de marque + 1 balayage du rouge),
  signature v1+v2+v3 et certificat vérifiés ; nouvelle URL dans les pages et
  l'updater ; aucune trace de `Endymi0n74/Twouich/` dans l'arbre décodé.
- **Garde-fou du dépôt.** `test_apk.py` gagne deux contrôles (31 au lieu de
  29) : les quatre pages embarquées (À propos, Nouveautés, mentions légales,
  confidentialité) citent `Endymi0n74/TwouichTV`, et le dex plus ces pages
  portent `raw.githubusercontent.com/Endymi0n74/TwouichTV` et
  `github.com/Endymi0n74/TwouichTV/releases/` sans l'ancienne URL. Contrôle
  négatif sur l'APK amont : 25 lignes d'échec attendues ; sur l'APK v1.0.34,
  les deux gardes 5c échouent (plus le titre de version v1.0.35).
- **Vérification sur Freebox POP (27/12, 21:29–21:31).** Self-test sonde
  31/31 sur le livrable ; installation par-dessus la v1.0.34 (`Success`,
  `versionCode=182 versionName=v1.0.35`, `firstInstallTime` du 16/09
  conservé → session Twitch conservée), `base.apk` de l'appareil identique
  au livrable (SHA `4570bcfa…908ccd`), self-test au lancement 31/31 ; page
  À propos et politique de confidentialité de l'APK installé au lien
  `TwouichTV` ; aucune trace de l'ancienne URL. Fichier de sonde retiré de
  `/data/local/tmp`, launcher Freebox au premier plan. Détail :
  `DEVICE-JOURNAL.md` § 8.33.
- **Tests.** `test_apk.py` 31 ✅ (`ALLOW_UPDATE_JSON_LAG=1`), `test_brand.py`
  ✅, `sync-readme.py --check` ✅, `run_tests.py --check` (23 entrées) ✅,
  `check-secrets.py` 0 secret.
- **Publication (27/12, 20:33–20:35 UTC).** Commit `745dfb4` poussé sur
  `master`, tag `v1.0.35` ; le run tag `52167640590` est vert : build signé
  Linux, release `TwouichTV v1.0.35` créée (titre « TwouichTV v1.0.35 ») avec
  `Twouich_v1.0.35.apk` (11 235 074 o) et `changelog.html` (2 077 o),
  `publishedAt` 2026-12-27T20:35:46Z, octets servis = livrable
  (`4570bcfa…908ccd`), `--scope release` et `--scope dist` (4/4) verts ; run
  master `52167636471` vert. Annonce : `update.json` décrit la v1.0.35
  (versionCode 182, `ReleaseDate` 2026-12-27T20:35:46Z), README FR/EN
  régénérés par `sync-readme.py` (lien de release, Nouveautés), docs
  recalées.
- **Vérification CI (27/12).** Run master `52167636471` (contenu `745dfb4`)
  vert ; run tag `52167640590` vert (build signé Linux, release publiée,
  `--scope release` et `--scope dist` 4/4). Runs du commit d'annonce
  `34d38c9` : master `52168275021` et tag `52168282131` verts — rebuild
  identique, `published_guard` « aucun upload » (assets du 27/12 20:35:48
  intacts), octets servis = livrable. `bash patch/check-release.sh` : 4/4 ✅
  (livrable local, `update.json` sur `origin/master`, assets, drapeau
  « latest », titre `TwouichTV v1.0.35`, octets servis = livrable) ;
  `check-dist.sh --check` en local : 8/9 APK identiques à leurs assets
  (v1.0.25 à v1.0.35) ; seul v1.0.32, jamais publié, répond 404 (attendu).

## 27 décembre 2026 — dépôt et releases renommés en TwouichTV

- **GitHub.** Renommage `Endymi0n74/Twouich` → `Endymi0n74/TwouichTV`
  (`gh repo rename TwouichTV`), remote local mis à jour. Redirections
  vérifiées : `raw.githubusercontent.com/Endymi0n74/Twouich/master/update.json`
  répond 200 (l'app installée en v1.0.34 continue de lire `update.json`),
  l'ancienne URL `releases/download/v1.0.34/Twouich_v1.0.34.apk` répond 301
  vers le nouveau dépôt, l'ancien `releases/latest/download/changelog.html`
  répond 301. Les 7 releases (`v1.0.25` à `v1.0.34`) sont titrées
  « TwouichTV vX.Y.Z » ; assets, tags et `publishedAt` inchangés. Notes de
  release alignées (URL du dépôt, titres).
- **Dépôt.** Cité désormais `Endymi0n74/TwouichTV` : workflow (titre des
  prochaines releases `TwouichTV $VERSION_NAME`, URL de contrôle des octets
  servis), `BASELINE_URL` (`patch/build.sh`), `check-release.sh`,
  `check-dist.sh`, `sync-readme.py`, `REPO` et pages embarquées
  (`constants.py`, pages légale et confidentialité), message de
  `greffon.py`, fixture `test_check_dist.sh`, badges README ; CHANGELOG
  v1.0.34 (« Ce qui ne change pas ») et miroir `WHATS_NEW_EN` alignés,
  README régénérés.
- **Livrable.** L'APK publié v1.0.34 (SHA `37327b3a…`) reste l'asset et
  `dist/Twouich_v1.0.34.apk` ; son URL embarquée est l'ancienne (redirigée).
  Les sources post-renommage ne le reconstruisent plus à l'octet près ; le
  prochain build (v1.0.35) embarquera la nouvelle URL.
- **Vérifications.** Portée CI 17/17 (dont `test_script_paths` et
  `test_check_dist` avec la nouvelle URL), `sync-readme.py --check` vert,
  `check-secrets.py` 0 secret, `test_apk.py` « livrable conforme »,
  `test_brand.py` « identité conforme ». `bash patch/check-dist.sh --check` :
  7/8 APK de `dist/` identiques à leurs assets sur `Endymi0n74/TwouichTV`
  (v1.0.25, 28, 29, 30, 31, 33, 34) ; seul v1.0.32, jamais publié, répond
  404 (comme avant le renommage). Build de contrôle des sources renommées :
  107 contrôles OK, signature et certificat vérifiés, nouvelle URL dans les
  pages et l'updater ; il produit un APK de SHA `d9a513c4…` (non publié,
  l'URL embarquée ayant changé) ; `dist/Twouich_v1.0.34.apk` restauré à
  l'identique (`37327b3a…`). Run CI master `52163342106` vert (build
  « dépôt TwouichTV », 107 contrôles OK, portée ci 17/17).
  `bash patch/check-release.sh` : 4/4 étages verts avec « Dépôt :
  Endymi0n74/TwouichTV ». `check-release.sh` contrôle désormais aussi le
  titre de la release (`TwouichTV <VersionName>`), règle notée dans
  `AGENTS.md` § 8 ; crédits README passés à « TwouichTV est basé… ».

## 27 décembre 2026 — retrait de la version téléphone, renommage en TwouichTV (v1.0.34)

Version `v1.0.34` (`versionCode 181`) : campagne locale puis publiée le
27/12 (voir « Publication » ci-dessous et `memory.md` pour l'état courant).

- **Demande.** « Retirer la version téléphone entièrement et renommer
  l'application en TwouichTV ». Tout est resté sur disque.
- **Retiré.** `patch/patchlib/telephone.py` (2 557 l.) et `mobile_ui.py`
  (1 090 l.) ; `patch/smali/com/twouich/phone/` (7 fichiers : ChannelSkin,
  EmotePicker, ChannelRewards, ChatPauseClick…) ; `PlayerKeepAlive.smali` et
  `TapClick.smali` ; `patch/res/` et `patch/res-tv/` (layouts téléphone) ;
  `PARITE-CHAT.md` ; `test_phone_shell.py` et `check_phone_geometry.py`.
- **Pipeline TV seul.** `patch.py` (112 l.) n'enchaîne plus que : greffon
  anti-pub, identité, télémétrie neutralisée, services de premier plan
  (`AutoUpdateService` dataSync, `NotificationService` specialUse ; la
  permission `FOREGROUND_SERVICE_MEDIA_PLAYBACK` disparaît), self-test,
  updater, version, `controles.verify()`, plus `install_channel_capture`
  (nouvelle étape TV, voir plus bas). `stamp_greffes` supprimé ;
  `build.sh` et `clean-work.sh` gardent le nettoyage hérité de
  `work/decoded.twouich-greffes`.
- **Capture de chaîne restaurée (piège du retrait).** En v1.0.33,
  `install_early_channel_capture()` (greffon.py) n'était appelée que par
  `patch_smartphone_ux()` (telephone.py), alors qu'elle sert sur TV :
  `twouichSetChannel` (onCreate + x3) arme le secours anti-pub VaFT.
  `test_vaft.py` l'a signalé (19/20 après le premier retrait) ; étape
  `install_channel_capture()` ajoutée à greffon.py et appelée par
  patch.py, contrôle ajouté dans `_needle_targets` (106 → 107 contrôles).
  `test_vaft` 20/20. Les autres greffes de `patch_smartphone_ux` étaient
  téléphone seul (gardes TV ou méthode dédiée), vérifié une par une.
- **Modules réécrits.** `constants.py` 1 601 → 307 lignes ; `controles.py`
  863 → 233 lignes (`check_no_phone` refuse paquet `com/twouich/phone*`,
  `PlayerKeepAlive`/`TapClick`, marqueurs `twouich_phone|twouich_emote|`
  `twouich_ic_|twouich_chat_` dans `res/` et reliquats PiP/veille dans le
  manifeste) ; `greffon.py` 453 → 466 ; `identite.py` 454 ; `common.py` 52.
- **Renommage TwouichTV.** `app_name`, libellé du manifeste, résumé de la
  notification, `<item>TwouichTV</item>` des accents, `APP_INFO_BRANCH`
  « TwouichTV master (fork de S0undTV) », pages À propos, Nouveautés
  (`TwouichTV v1.0.34 (2026.12.27)`), légales et confidentialité
  (URL du dépôt `Endymi0n74/Twouich` conservée après correction d'un
  remplacement trop large) ; `make_brand.py` (`WORDMARK = "TWOUICHTV"`),
  assets réémis ; README/docs. Inchangés : paquet `com.s0und.s0undtv`, clé,
  dépôt, nom d'APK `Twouich_v1.0.34.apk`.
- **Livrable.** `dist/Twouich_v1.0.34.apk`, 11 235 074 o, SHA-256
  `37327b3acad5b0a5796677348eaa94a89a24f683fa021f10630331a33dcd4ff4`.
  Build : **107 contrôles OK** (31 assets de marque + 1 balayage du rouge),
  signature v1+v2+v3 et certificat vérifiés.
- **Tests adaptés.** `test_smali_branches.py` (591 l.) garde les contrôles
  TV, perd les sections téléphone et gagne « téléphone retiré » (paquet smali,
  smali, modules, imports) : 32/32. `test_apk.py` réécrit TV seul (29 ✅) :
  identité TwouichTV, layout lecteur comparé à l'amont + mutation d'octets,
  absence de ressource / layout / classe dex / entrée manifeste téléphone,
  FGS dataSync+specialUse, pages, Firebase, signature, version ; contrôle
  négatif sur l'APK amont : 21 échecs attendus. `tests.txt` : 23 entrées,
  20 fichiers, 17 scripts. `sync-readme.py` : `WHATS_NEW_EN["v1.0.34"]`
  (6 puces) ; `test_sync_readme` 29 OK. Docs : CHANGELOG, README FR/EN
  (titres TwouichTV), `AGENTS.md` § 4, `EVOLUTIONS.md` (réécrit TV seul),
  `memory.md`.
- **Passe d'audit.** Un auditeur frais a relu la passe : retrait de
  `find_base_grid()` (common.py, référençait `BASE_GRID_CLASS` supprimé),
  de la branche Firebase morte de `check_needles`, de la variable `checks`
  inutilisée, libellé « Identité TwouichTV » ; docs recalées (chiffres,
  politique `dist/` d'AGENTS.md § 2.3). Rebuild sur arbre neuf après ces
  retraits : même SHA `37327b3a…`, 107 contrôles OK.
- **Vérification sur Freebox POP (27/12, 19:14–19:45).** v1.0.34 installée
  par-dessus la v1.0.31 (données et session Twitch conservées), octets
  installés = livrable (SHA `37327b3a…`), self-test 31/31 en sonde puis au
  lancement, interface TV et pages À propos / Nouveautés / confidentialité
  au nom TwouichTV. Deux captures de 5 min (Niniste, JLTomy) : 297 playlists
  nettoyées, 0 erreur, 0 marqueur inconnu, aucune pub servie (pas de retrait
  réel observé). Piège corrigé au passage : `test-live.sh` tuait son propre
  lanceur quand sa ligne de commande contenait `logcat`. Détail :
  `DEVICE-JOURNAL.md` § 8.32.
- **Publication (27/12, 19:09 UTC).** Commit `ba3196a` poussé sur `master`,
  tag `v1.0.34` ; le run tag `52157541512` est vert : build signé Linux,
  release `Twouich v1.0.34` créée avec `Twouich_v1.0.34.apk` (11 235 074 o)
  et `changelog.html` (2 075 o), octets servis = livrable
  (`37327b3a…dc4ff4`), `--scope release` et `--scope dist` verts. Annonce :
  `update.json` décrit la v1.0.34 (versionCode 181, `ReleaseDate`
  2026-12-27T19:11:31Z), README FR/EN régénérés par `sync-readme.py`
  (lien de release dans Installation, Nouveautés régénérées, captures
  splash et accueil refaites sur la Freebox). Le workflow CI vérifie
  désormais la page Nouveautés au nom `TwouichTV` (`TwouichTV v1.0.34`).
  Runs master `52157539094` puis `52158247687` (après annonce) verts ;
  run tag `52158251848` sur le commit d'annonce (`7c53805`) vert : rebuild
  identique, assets de la release non réécrits (horodatage 19:11 conservé),
  `--scope release` et `--scope dist` verts. `bash patch/check-release.sh`
  (27/12) : 4/4 ✅ — livrable local, `update.json` sur `origin/master`,
  assets et drapeau « latest », octets servis = livrable ; chaîne
  cohérente.
- **Non fait.** Aucune coupure publicitaire réelle observée sur la Freebox ;
  pas de test sur émulateur pour la v1.0.34 ; mise à jour automatique non
  rejouée (la v1.0.34 est publiée : parcours 180 → 181 à observer).

## v1.0.33 — 27 décembre 2026 : parité chat TV → téléphone, peau du chat

Tag `v1.0.33` (`versionCode 180`) ; la v1.0.32 (versionCode 179) n'a jamais
été publiée seule. Release :
https://github.com/Endymi0n74/Twouich/releases/tag/v1.0.33 — publiée le
27 décembre 2026 à 10:45:58 UTC, assets `Twouich_v1.0.33.apk` (11 349 013 o)
et `changelog.html` (2 065 o).

- **Livrable.** `dist/Twouich_v1.0.33.apk`, 11 349 013 o, SHA-256
  `20321428d1ba751e35dec9c85c6a24ae69a7deb5f70391706aeb82aac28ffd4a`.
  Build sur arbre neuf : 303 contrôles OK ; `check-reproducible.sh` :
  « octets identiques » (zipalign, signature v1+v2+v3 et certificat
  vérifiés) ; smali 98/98 ; `test_apk.py` 89 « livrable conforme » ;
  coquille 79 OK ; sync-readme 29 OK ; CI 19/19 ; `check-secrets` 0 secret.
- **Octets servis.** L'asset téléchargé depuis la release est identique
  octet pour octet au livrable local (`20321428…`, 11 349 013 o) ; le
  `changelog.html` servi est identique à
  `work/decoded/assets/S0undTV_changelog.html`.
- **Annonce.** `update.json` décrit v1.0.33 (`APK` `Twouich_v1.0.33.apk`,
  `ReleaseDate` 2026-12-27T10:45:58Z, `ReleaseType` 0, `VersionCode` 180,
  `VersionName` v1.0.33, `hasChangeLog: true`), poussé après la release ;
  README FR/EN pointés sur l'asset de la release (`sync-readme.py --check`
  vert).
- **Incident CI du premier tag.** Le premier commit étiqueté (`00c10d8`)
  portait le lien de release dans les README sans `update.json` à jour :
  `test_script_paths.py` (R4 : `sync-readme.py --check` depuis un répertoire
  étranger) a échoué sur les deux jobs (runs `52096907520` master et
  `52096909789` tag), la CI n'a rien publié. Corrigé par le commit d'annonce ;
  le tag `v1.0.33` a été déplacé sur ce commit pour que l'arbre étiqueté soit
  cohérent (release et assets inchangés).
- **CI de la version publiée.** Run master `52097482990` vert (build non
  signé) ; run tag `52097485565` vert : rebuild signé sur Linux identique
  octet pour octet à l'asset publié (« octets identiques : le rebuild
  n'apporte rien, aucun upload »), `--scope release` 1/1, signature vérifiée,
  `--scope dist` vert. `check-release.sh` : chaîne cohérente (`update.json`
  → tag → asset → octets du livrable).
- **Contenu.** Voir l'entrée du 27/12 ci-dessous (parité chat TV → téléphone,
  rotation du panneau d'émoticônes, peau du chat, `controles.verify()` en 21
  contrôles nommés) ; la release regroupe aussi la peau Twitch mobile, le
  sélecteur d'émoticônes, les récompenses et la pause du chat (v1.0.32).
  Versions TV intactes.

## 27 décembre 2026 — parité chat TV → téléphone, rotation du panneau d'émoticônes, peau du chat (v1.0.33 locale)

Version locale `v1.0.33` (`versionCode 180`, non publiée, non commitée).
Aucune modification TV ; aucun commit, tag ni release. Build final (après la
passe d'audit du même jour) `dist/Twouich_v1.0.33.apk` : 11 349 013 o,
SHA-256 `20321428d1ba751e35dec9c85c6a24ae69a7deb5f70391706aeb82aac28ffd4a`
(builds intermédiaires `01fe2831…` et `8ad072eb…`, remplacés).

- **Parité chat TV → téléphone** : inventaire `PARITE-CHAT.md` ; « Show/hide
  chat » actif et « Show chat on startup » (`pref_show_chat`, `e2`) respecté ;
  boutons « Fond du chat » (`Q0()` + teinte) et « Opacité du chat » (`R0()`)
  dans la grille d'options ; écarts non applicables documentés. Détail :
  `CHANGELOG-twouich.md`.
- **Rotation du panneau d'émoticônes** : `EmotePicker.reapply(Activity)` /
  `syncWidth(Activity)` (règle `0xb`, pas `0x13`), rappelés par l'épilogue de
  `twouichPhoneStackedLayout()` et `twouichChatCollapse()` ; vérifié à
  l'écran sur le Xiaomi (paysage, retour portrait, repli, Show/hide chat,
  Show chat on startup) ; défaut mesuré avant : panneau `[0,414][2712,1168]`
  sur saisie `[2041,995][2189,1132]`.
- **Peau du chat Default + 60 %** : `H0()` (thème `Default` → `L2[0]`),
  `PlayerActivity$H.w()` et `PlayerActivity$K.h()` écrasaient la peau ;
  crochets idempotents dans `$H.w()` / `$K.h()`, `twouichPhoneChatTint()`
  public et gardé TV. Instrumentation : le helper sortait sur `E` non nul
  (`if-nez` au lieu d'`if-eqz`) et sur `u2` non nul ; corrigé (smali 96/96,
  build 300 contrôles). **Vérification à l'écran du démarrage à froid non
  rejouée** : Xiaomi déconnecté d'ADB à 09:17, BlueStacks sans session
  Twitch. Détail : `DEVICE-JOURNAL.md` § 8.31. La peau après le bouton
  « Fond du chat » avait été vue sur le Xiaomi avec un build antérieur au
  refactor du helper (avant la correction des polarités) ; pas revue depuis.
- **Passe d'audit (27/12, ~10:00) — cycle d'opacité et crochets `R0()`/`H0()`** :
  `twouichPhoneCycleChatOpacity()` appelait `R0()` sans rappeler
  `twouichPhoneChatTint()` (revenu à 60 % en Default → voile TV `L2[0]`).
  Corrigé : appel de la teinte après `R0()` ; `_hook_chat_tint_after_paints()`
  dans `write_player` crochète `PlayerActivity.R0()` (1 `return-void`) et
  `PlayerActivity.H0()` (2 `return-void`, `Default` → `L2[0]`, autre → `k.d`),
  mêmes marqueurs que `$H.w()`/`$K.h()`. 3 contrôles de l'arbre compilé dans
  `controles.py` (garde `twouichTvInterface()` + `if-nez v2`, seuil dp unique,
  polarités, crochets, boutons) et 1 contrôle smali sur l'appel/crochets.
  Audit (unique) : le retrait des marqueurs ne prenait qu'un bloc alors que
  `H0()` en porte deux (2, puis 3, puis 4 appels sur un arbre réutilisé) —
  corrigé par une boucle `while` et un test comportemental à deux passes
  (R0 1/1, H0 2/2, 2e passe sans changement) ; message du contrôle précisé
  (nombre trouvé / attendu). Rebuild : SHA inchangé `8ad072eb…` (arbre neuf,
  smali identique), 303 contrôles OK.
- **Deuxième passe de nettoyage (27/12, ~10:37–10:40)** :
  `twouichPhoneChatTint()` commence par la garde `twouichTvInterface()`
  (directive d'une ligne `# twouich-garde-tv:tw_phone_tint_done` réécrite
  par `use_tv_interface_guard()`, `fail()` si l'étiquette manque ; plus de
  `getResources()`/`getConfiguration()` avant elle) ; helpers uniques
  `tint_hook()` / `strip_tint_hooks()` (boucle sur tous les blocs, `fail()`
  hors marqueur) partagés par `R0()`/`H0()` et `$H.w()`/`$K.h()` ;
  `controles.py` exige la garde en première instruction compilée ; smali
  98/98. Audit unique : sentinelle à lignes mortes remplacée par la
  directive d'une ligne, message d'invariant avec le nombre de seuils dp ;
  rebuild sur arbre neuf → smali identique. Build `20321428…`
  (remplace `8ad072eb…`), 303 contrôles OK. **Revérifié à l'écran sur le
  Xiaomi (~10:39)** : démarrage à froid peau `(24,24,27)` sur 4 270/4 880
  échantillons de (0,960,1220,2560), « Fond du chat » Grey `(79,78,79)`… →
  Black `(0,0,0)` 100 % → Default `(24,24,27)` 100 %, « Opacité du chat »
  appuis 1–10 `(0,0,0)` 100 % puis 11e appui (retour 60 % Default) peau
  `(24,24,27)` 100 %, 0 `FATAL EXCEPTION`, self-test 31/31.
- **Découpe de `controles.verify()` (évolution n° 5, 27/12)** : `verify()`
  n'est plus qu'un enchaînement ordonné de 21 contrôles nommés `check_*`
  (+ `stamp_greffes`, `_read`, `_method_body`, `_stacked_layout`,
  `_needle_targets`) ; chaque fonction rend le nombre de vérifications
  qu'elle ajoute et échoue par `fail()` à la première régression ; blocs
    déplacés tels quels (mêmes messages, même ordre). `controles.py` 669 →
  842 lignes, 862 après audit (`_check_registre()` refuse au build un
  `check_*` non appelé par `verify()`, vérifié sur un contrôle orphelin
  factice : le build échouerait), puis **856** après le nettoyage, **863**
  après l'audit de cette passe : 17 docstrings qui répétaient le commentaire
  voisin retirées, 8 blocs d'extraction refaits à la main (10 méthodes :
  `twouichPhoneChatTint`, `twouichTvInterface`, `R0`, `H0`,
  `twouichPhoneCycleChatBackground`, `twouichPhoneCycleChatOpacity`,
  `onResume`, `twouichChatRestore`, `twouichPhoneStackedLayout`,
  `twouichPhoneView`) remplacés par `_method_body()` (7 blocs) /
  `_stacked_layout()` (1 bloc), deux lignes vides entre fonctions ; puis
  `_check_registre()` lit les appels dans l'AST de `verify()` (une mention
  en commentaire ou en docstring ne compte pas ; vérifié sur un contrôle
  orphelin factice) et l'alias mort `manifest_features = manifest_path`
  est retiré. `verify()` : 38 lignes (l. 826–863, dont 6 de docstring, 32
  de code). Builds sur arbre neuf : **303 contrôles OK**, SHA inchangé
  `20321428…` (déplacement pur), smali 98/98, `test_apk.py` 89 « livrable
  conforme ».
- **Vérifications** : smali 98/98 ; `test_apk.py` 89 ✅
  (`ALLOW_UPDATE_JSON_LAG=1`, empreinte `20321428…`) ; build **303 contrôles
  OK** ; coquille 79 OK ; sync-readme 29 OK ; `test_run_tests_check` 33/33 ;
  `test_script_paths` 83/83 ; `test_update_check` 26/26 ; `test_vaft` 20/20 ;
  `run_tests.py --check` (25 entrées) ; CI 19/19 ; `check-secrets` 0 secret ;
  0 `FATAL EXCEPTION` au lancement sur BlueStacks (build `20321428…`
  installé). `telephone.py` 2 557 lignes, `controles.py` 863,
  `EmotePicker.smali` 1 990, `constants.py` 1 601.
- **Vérification à l'écran du build `8ad072eb…` sur le Xiaomi (27/12,
  10:25–10:30)** : téléphone absent d'ADB vers 10:00 (aucun USB `VID_2717`,
  mDNS vide, seul BlueStacks répond), de retour à 10:24 ; `adb install -r`
  Success, `versionName=v1.0.33`, self-test embarqué 31/31 au lancement.
  `theburntpeanut` hors ligne (toast « Selected stream is not online
  anymore! ») → direct de test `zacknani` (627 spectateurs). Démarrage à
  froid (`am force-stop` + deep link `s0undtv://stream`) : zone du chat
  `(24,24,27)` sur 3 849/4 880 échantillons de (0,960,1220,2560). Bouton
  « Fond du chat » : Grey `(79,78,79)`…, Black `(0,0,0)` 100 %, Default →
  peau `(24,24,27)` 100 %. Bouton « Opacité du chat » : appuis 1 à 10 →
  `(0,0,0)` 100 % (voile TV), 11e appui (retour à 60 % en Default) → peau
  `(24,24,27)` 100 %. Rotation `wm size 2712x1220` : chat à droite
  `(24,24,27)` dominant ; retour `wm size reset` → peau `(24,24,27)` 100 %.
  0 `FATAL EXCEPTION`. Détail : `DEVICE-JOURNAL.md` § 8.31.

## 27 décembre 2026 — chat téléphone : émotes natives, récompenses, pause (v1.0.32 locale)

Version locale `v1.0.32` (`versionCode 179`, non publiée, non commitée).
Aucune modification TV ; aucun commit, tag ni release. Build final
`dist/Twouich_v1.0.32.apk` : 11 344 750 o, SHA-256
`5736f256b242849b68187b32a82946c1313ed84165f0234b0fbf80629a2b1696`.

- **Émotes natives Twitch** : hook `EmotePicker.recordNative` avant
  `LA6/n;->j()Z` dans `A6/m.c` (type TWITCH seulement, code lu dans le
  message, URL `LA6/n.e()`), registre persisté dans `twouich_emotes` clés
  `native`/`native_channel`, fusion sans écraser BTTV/FFZ/7TV. Vérifié à
  l'écran : `LUL` dans « Toutes », appui → `LUL ` inséré dans
  `ET_SendMessage`, puis `LUL` en tête de « Souvent utilisées ».
- **Récompenses** : bouton « Récompenses » (nouveau `ChannelRewards.smali`,
  1 584 lignes) → GQL `ChannelPointsContext` avec le jeton `User/TOKEN`
  relu par `P6/c.c`, puis repli anonyme si Twitch refuse (HTTP 401).
  Mesuré sur le Xiaomi (chaîne TheBurntPeanut en direct) :
  `recompenses : token=oui http=401 reponse=null` puis
  `recompenses : repli anonyme http=200 ok=oui` ; le panneau affiche
  « Récompenses de TheBurntPeanut » et les récompenses réelles
  (Sound Alert: Applause 500 points · Désactivée, etc.), avec le message
  « Connectez-vous à Twitch (Réglages)... » à la place du solde. Aucun faux
  solde. Blocage documenté dans `EVOLUTIONS.md` n° 9.
- **Pause du chat** : bouton « Pause du chat » (`ChatPauseClick.smali`)
  ajouté à l'exécution à la `ButtonGrid` téléphone (15e enfant, 3e rangée ;
  hauteur de la grille portée de 2 à 3 rangées), appelle `PlayerActivity.x1()`.
  Vérifié à l'écran : « Chat is paused » (rouge) et chat figé, puis
  « Chat is resumed » et chat relancé.
- **Défauts smali corrigés en mise au point** : `.locals 1` avec v1
  (`VerifyError` sur `closeIfOpen`), `Landroid/app/Window` au lieu de
  `Landroid/view/Window` (`NoSuchMethodError`), `LinearLayout$MarginLayoutParams`
  inexistant (`ClassNotFoundException`), branches `if-eqz`/`if-nez` et
  comparaisons inversées dans les nouveaux greffons, `optString` Android qui
  rend « null » pour un prompt JSON nul, grille d'options à 3 rangées
  rognée par une hauteur de 2 rangées.
- **Vérifications** : `test_smali_branches.py` 93/93 ; `test_apk.py` 88 ✅
  (`ALLOW_UPDATE_JSON_LAG=1`) ; build 288 contrôles OK ; `test_phone_shell.py`
  79 OK ; `run_tests.py --check` vert ; portée CI 19/19 ; self-test embarqué
  31/31 ; 0 `FATAL EXCEPTION` sur le parcours (détail `DEVICE-JOURNAL.md`
  § 8.30).

## 26 décembre 2026 — sélecteur d'émoticônes du chat téléphone (v1.0.32 locale)

Version locale `v1.0.32` (`versionCode 179`, non publiée, non commitée).
Aucune modification TV ; aucun commit, tag ni release.

- **Demande** : deux captures de Twitch mobile (barre de tchat avec bouton
  émoticônes, panneau « Souvent utilisées » en grille de 5 colonnes, puis
  panneau « Récompenses de Antistar » et « Votre série de visionnages : 2 »).
  Faisable sans API Twitch : le sélecteur d'émoticônes. Le reste (points de
  chaîne, récompenses, série) est impossible en l'état — l'amont n'a ni
  session Twitch pour GQL ni requête points/Helix — et proposé dans
  `EVOLUTIONS.md` n° 9.
- **Greffon** (`patch/smali/com/twouich/phone/EmotePicker.smali`, 1 351
  lignes ; `patch/res/layout/twouich_emote_panel.xml` ;
  `patch/res/drawable/twouich_ic_emote.xml`) : bouton « Émoticônes » dans
  `include_send_chat_message_window_phone.xml` (entre le champ et Envoyer,
  `onClick=twouichPhoneToggleEmotes`), panneau inclus dans le seul
  `res/layout/activity_player.xml` téléphone. Ouvert, le panneau occupe le
  bas de l'écran à la place du clavier ; `adjustLayout` remonte la saisie
  (marge basse) et raccourcit le chat d'autant, comme le fait le clavier
  dans `twouichPhoneStackedLayout` ; la veille `PhoneLayoutWatch` ne réagit
  pas (même signature de boîte).
- **Source des émoticônes** : cartes déjà chargées par le chat via
  `A6/c.twouichEmotes()` (copie de `o` + `g` dans un nouveau HashMap),
  `A6/g.twouichEmotes()` (délègue à `l0`), `PlayerActivity.twouichPhoneEmotes()`
  (via `w2().e()`). Les émotes natives Twitch (tags IRC) ne sont pas dans
  ces cartes et restent hors grille.
- **Pièges smali corrigés avant livraison** (mesurés à l'écran, pas par le
  build) : `if-eqz` saute si la valeur EST zéro et `if-nez` si elle ne
  l'est PAS — la première version du greffon avait tous les tests nuls
  inversés (le panneau ne s'ouvrait pas ; un garde inversé a même produit
  un NPE au 1er appui), même faute dans le lecteur `A6/g` (`if-nez` sur
  `l0`), dans `loadRecent` (`isEmpty`) et dans `closePanel`
  (`getVisibility`) ; le listener unique était sauté (`if-nez` au lieu
  d'`if-eqz`). Corrigés, rejoués sur le téléphone. Leçon : relire chaque
  `if-*z` avec la table du fichier, un test statique ne voit pas une
  polarité inversée.
- **Géométrie** : un premier ancrage `layout_above="@id/SendMessageWindow"`
  + `alignParentBottom` collait le panneau au bas de l'écran par-dessus la
  saisie et le chat (constaté sur capture). Retenu : panneau ancré en bas
  (`alignParentBottom`), saisie remontée de la hauteur du panneau
  (232 dp = 754 px ici), chat raccourci d'autant ; largeur du panneau
  alignée sur `SendMessageWindow` en paysage (règle `ALIGN_PARENT_END`).
- **Contrôles et tests** : 13 entrées de plus dans `controles.py`
  (272 contrôles OK), 4 contrôles dans `test_apk.py` (88 ✅ : bouton,
  panneau et identifiants compilés, panneau inclus dans le seul layout
  lecteur téléphone, greffon et lecteurs dans le dex), 4 verrous dans
  `test_smali_branches.py` (93/93 : greffon, rangée, panneau, aucune trace
  TV). `telephone.py` 2 033 lignes, `controles.py` 544 lignes.
- **Build** : `dist/Twouich_v1.0.32.apk` 11 336 394 o, SHA-256
  `e038eb8e6046137e0fecd274c7965fbef2b544c37e66881481beae89787f52f0`
  (remplace `8090546a…`), signé v1+v2+v3, 272 contrôles OK.
- **Mesure appareil** : téléphone Xiaomi (Android 16, 1220×2712) déverrouillé ;
  détail et bornes dans `DEVICE-JOURNAL.md` § 8.29. 0 `FATAL EXCEPTION`.
- Aucun commit, aucune publication.

## 26 décembre 2026 — peau téléphone Twitch mobile, module `mobile_ui.py` (v1.0.32 locale)

Version locale `v1.0.32` (`versionCode 179`, non publiée, non commitée).
Aucun changement TV ; aucun commit, tag ni release.

- **Constat sur le téléphone** (Xiaomi 24095PCADG, Android 16, 1220×2712,
  520 dpi, écran verrouillé par verrou sécurisé : mesures par
  `dumpsys activity top`, aucune capture possible). Avant : accueil
  `[0,0][1220,2510]` sous la barre d'état (130 px), orbe de recherche
  `[114,101][283,270]`, titre Leanback haut de 371 px, barre d'onglets
  `[0,2530][1220,2712]` sous la zone de gestes (52 px, `navigationBars`
  `[0,2660][1220,2712]`). Cause : cible 35, Android 15+ impose le tracé bord
  à bord ; `FLAG_FULLSCREEN` hérité de la TV est ignoré.
- **Coquille** (`patch_phone_shell`, `mobile_ui.py`) : racine
  `twouich_phone_root` avec `fitsSystemWindows="true"` et fond `#0E0E10` ;
  barre basse plate de 56 dp, hairline `#2F2F35`, sans coins ni élévation ;
  onglet actif `#BF94FF`, inactifs `#ADADB8` ; libellés « Accueil /
  Parcourir / Réglages ». `twouich_phone_nav_bg.xml` retiré (plus référencé).
- **Marges** : `lb_browse_padding_top` 8 dp (le style
  `Widget.Leanback.TitleView` la lit en haut ET en bas : seule
  responsable de 371 → 247 px), `lb_browse_padding_bottom` 12 dp et
  `lb_browse_padding_start/end` 16/16 dp (rangées et grilles de
  l'accueil et de la Recherche), `lb_browse_title_text_size` 20 sp côté
  téléphone ; valeurs d'amont restaurées dans `values-sw600dp` et
  `values-sw540dp` (helper `install_phone_dimens`, partagé avec l'écran
  de chaîne).
- **Mesure après (`v1.0.32`, `adb install -r` sans perte de session,
  `firstInstallTime` 2026-10-24 inchangé)** : racine `[0,0][1220,2712]`,
  accueil `[0,130][1220,2458]`, titre `[0,0][1220,247]`, orbe
  `[52,39][221,208]` (16 dp du bord gauche, x = 52 px ; 169 px de large),
  barre d'onglets `[0,2478][1220,2660]`. `fitsSystemWindows` suit les insets
  en direct : écran éteint, `navigationBars` invisible → marge basse 0 ;
  écran rallumé → 52 px. `SELFTEST 31/31`, aucun `FATAL EXCEPTION`.
  Le rendu n'a pas été vu à l'écran (verrou sécurisé) : à confirmer par
  l'utilisateur après déverrouillage.
- **Refactor** : peau téléphone extraite dans `patch/patchlib/mobile_ui.py`
  (12 fonctions + bloc UI de `constants.py`), `mobile_ui.py` 983 lignes,
  `telephone.py` 2 651 → 1 896 lignes (lecteur seul), `constants.py`
  1 645 → 1 532 lignes ; `patch.py`
  importe `mobile_ui` et appelle `patch_phone_shell` avant
  `patch_smartphone_navigation` ; `controles.py` importe `mobile_ui`.
- **Livrable écrasé puis restauré** : le build local intermédiaire en v1.0.31
  avait remplacé `dist/Twouich_v1.0.31.apk` (publié, `d3fc3e9f…`) ; l'asset
  de la release a été retéléchargé et remis dans `dist/` (SHA vérifié).
- **Passe d'audit** : branche morte `remove_phone_quick_action_layout`
  retirée (le layout entier est reposé), paramètre `here` de
  `patch_smartphone_navigation` supprimé, `import shutil` inutile retiré,
  `install_phone_assets` retire aussi `twouich_phone_nav_bg.xml` d'un arbre
  réutilisé, chiffres des docs recomptés ; rebuild après retouches → même
  SHA `ff081bb9…` (reproductible).
- **Passe documentation (26/12, sans changement d'APK)** : `sync-readme.py`
  lit `update.json` et décrit v1.0.32 comme version locale non publiée
  (bloc d'installation sans URL de release ; le lien de release n'apparaît
  que si la version figure dans `update.json`) ; `test_sync_readme.py`
  (29 OK) couvre les deux formes, les bascules, le refus d'une URL pour
  une version non publiée (FR et EN) et les lignes en double ; CHANGELOG corrigé sur la hauteur du titre
  (seule `lb_browse_padding_top` en haut et en bas : 371 → 247 px ;
  `lb_browse_padding_bottom` et `lb_browse_padding_start/end` décalent
  rangées et grilles de l'accueil et de la Recherche) ; chiffres recomptés ;
  `EVOLUTIONS.md` créé (8 évolutions proposées : bénéfice, risque TV,
  ampleur, rien d'implémenté). Aucune source de build touchée :
  `dist/Twouich_v1.0.32.apk` garde son SHA `ff081bb9…`, pas de rebuild.
 - **Corrections post-audit (26/12)** : `test_sync_readme.py` rendu
   indépendant des numéros de version (29 OK, EN couvert) ;
   `fix_link_block` converge sur une ligne possédée en double et
   `--check` garde la même ligne ; en-tête de `sync-readme.py` à cinq
   règles + rappel de relance après poussée d'`update.json` ; étape 8
   ajoutée dans AGENTS.md §8 (« Quand `update.json` est poussé :
   relancer `python patch/sync-readme.py`, commiter les README ») ;
   puce CHANGELOG v1.0.32 resserrée (cause exacte : `Widget.Leanback.Rows`,
   `HorizontalGridView`, `GridItems`, `Headers`) ; `patch_phone_surfaces`
   rangé dans `phone_panels.py` dans `EVOLUTIONS.md` ; réserve
   `--scope dist` ajoutée dans `memory.md`.
- **Passe page Recherche (26/12, mesurée sur le téléphone déverrouillé)** : capture
  du 26/12 (19:56) — page « Parcourir » (`SearchActivity`) inutilisable en
  portrait : `lb_search_fragment.xml` et `lb_search_bar.xml` sont des
  gabarits TV (champ 600 dp précédé de 56 + 52 + 70 dp = 778 dp ; sur
  375 dp de large, le champ sortait de l'écran à partir de x = 197 dp, la
  barre passait sous la barre d'état et le texte était coupé « Énoncez
  votre recherch »). `patch_phone_search()` dans `mobile_ui.py` (1 090
  lignes ; `patch.py` 130) : racine `fitsSystemWindows`, orbe à 16 dp,
  champ pleine largeur (12 dp après l'orbe, 16 dp à droite, texte 16 dp) ;
  première rangée sous la barre (`lb_search_browse_rows_align_top` à
  120 dp du haut du cadre, cadre à 40 dp de l'écran : bas de l'en-tête à
  160 dp, haut à 136 dp de l'écran, 8 dp sous la barre qui finit à
  127 dp ; 68 dp, essayé
  d'abord, plaçait « Streams » et les cartes derrière la barre et sous
  l'orbe — mesuré à l'écran le 26/12 ; TV restaurée à 147 dp dans
  `values-sw600dp` et `values-sw540dp`) ;
  originaux dans `patch/res-tv/lb_search_fragment.xml` et
  `patch/res-tv/lb_search_bar.xml`, reposés dans `layout-television`,
  `layout-sw600dp` et `layout-sw540dp` ; idempotent (arbre réparé).
  Mesures du 26/12 sur le téléphone déverrouillé (Android 16, 1220×2712,
  520 dpi, portrait forcé par `wm set-ignore-orientation-request true`
  et rotation verrouillée 0, réglages rendus ensuite) : `lb_results_frame`
  [0,130][1220,2660] (`fitsSystemWindows` : 130 px de barre d'état en
  haut, 52 px de gestes en bas), barre [0,218][1220,414], orbe
  [52,231][221,400], champ [260,225][1168,407], texte [312,280][1168,351]
  (indice « Énoncez votre recherche » puis « Rechercher » entiers).
  Échec du premier réglage : à 68 dp, l'en-tête « Streams »
  [0,272][1220,351] et les cartes [24,392] passaient derrière la barre
  (qui finit à 414) et sous l'orbe — `lb_search_browse_rows_align_top`
  ancre le bas de l'en-tête à `cadre + dimen` (130 + 221 = 351). Corrigé
  à 120 dp (390 px) : « Streams » [0,441][1220,520], soit 8 dp sous la
  barre ; « Channels » [0,1173], « Games » [0,1777] ; mêmes bornes en
  paysage (largeur 2582, marge droite 130 px). Saisie « minecraft » au
  clavier (`mInputShown=true`) : rangées Streams (2), Channels (4), Games (5),
  dump 106 nœuds, 0 `FATAL EXCEPTION` ; Retour → accueil (`FireTVMainActivity`),
  second Retour → lanceur ; l'appui sur l'orbe bascule l'écoute (orbe rouge)
  et l'arrête. Builds : `4b102cd9…` (68 dp) puis `dist/Twouich_v1.0.32.apk`
  11 328 043 o, SHA-256 `8090546a…` (259 contrôles OK, 84 ✅ `test_apk`),
  installé par `adb install -r` (21:16, session conservée) ; rejeu à 21:38
  sur le rebuild identique (commentaires seuls : SHA inchangé) ; campagne
  dans `DEVICE-JOURNAL.md` § 8.28.
  Audit unique du 26/12 appliqué : repère écran/cadre corrigé
  (`mobile_ui.py`, CHANGELOG, EN, README), assertion littérale 120/147 dp
  dans `test_phone_shell.py` (79 OK), § 8.28 étayé par le rejeu, ligne 8
  d'`EVOLUTIONS.md` reformulée, `work_clean.log` supprimé.
- **Page Recherche : contrôles dans le livrable, `patch_phone_search()` dédoublonné
  (26/12, audit)** : `controles.py` gagne 5 entrées sur l'arbre décodé
  (`lb_search_fragment.xml` `fitsSystemWindows="true"` ; `lb_search_bar.xml`
  champ `match_parent` suivi de sa hauteur d'origine ; `values/dimens.xml`
  ancre 120 dp ; `values-sw600dp` et `values-sw540dp` 147 dp) → 259 contrôles
  OK. `test_apk.py` gagne 4 contrôles sur l'APK compilé, lus dans
  `resources.arsc` (`arsc_dimen_dp` : `smallestScreenWidthDp` de
  `ResTable_type`, dimension complexe décodée) et dans les AXML
  `lb_search_bar.xml` / `lb_search_fragment.xml` : champ `match_parent` sur
  `id/lb_search_bar_items` (plus de 600 dp TV), ancre téléphone 120 dp, ancre
  TV 147 dp (sw540dp, sw600dp), racine `fitsSystemWindows` → 84 ✅. Preuves
  de morsure : sur `work/decoded`, chaque entrée perturbée (barre TV 600 dp,
  ancre 68 dp, sw600dp 140 dp, sw540dp 140 dp, racine sans
  `fitsSystemWindows`) fait échouer `verify()` avec le message nommé, puis
  restaurée → 259 OK ; sur des copies jetables de l'APK livré, un mutant par
  contrôle (barre 600 dp dans l'AXML, ancre 68 dp, sw600dp 140 dp,
  `fitsSystemWindows=false`) fait échouer le contrôle visé (`test_apk.py
  --apk`, code 1) ; l'APK réel reste 84 ✅. Refactor : helper `_set_attr()`
  (20 lignes : `(ancien, nouveau[, marque])`, sauté si la marque est déjà
  dans la balise, `fail` sinon) ; `patch_phone_search()` passe de 108 à
  71 lignes, `PHONE_SEARCH_FRAGMENT` / `PHONE_SEARCH_BAR` deviennent des
  locales, les re-vérifications finales redondantes disparaissent. Sortie
  identique : rebuild 259 contrôles OK, `dist/Twouich_v1.0.32.apk`
  11 328 043 o, SHA-256 `8090546a…` inchangé ; les 5 fichiers de ressources
  décodés (2 layouts + 3 dimens) sont identiques octet pour octet à la
  référence (`sha256sum -c`). `mobile_ui.py` 1 090 lignes, `controles.py`
  528, `test_apk.py` 1 359. CHANGELOG corrigé ensuite (1 113 → 1 090
  lignes pour `mobile_ui.py`), miroir EN de `sync-readme.py` à jour et
  README régénérés ; rebuild après cette correction : SHA `8090546a…`
  toujours identique (la page Nouveautés embarquée est le gabarit fixe
  `CHANGELOG_NEW` d'`identite.py`, pas `CHANGELOG-twouich.md`) et
  comparaison des 2 249 entrées de l'APK : aucune différence.
  `test_apk.py` documente les 4 contrôles dans son en-tête. Contrôles :
  `test_phone_shell.py` 79 OK, `test_apk.py` 84 ✅, `test_sync_readme.py`
  29 OK, `sync-readme --check` OK, `run_tests.py --check` OK,
  `check-secrets` 158 fichiers/0 secret, `check-dist.sh` simulation 6/6 ;
  `run_tests.py --scope ci` 19/19 (un passage intermédiaire a vu
  `test_device_ui.sh` échouer en section IME avec le double `fake-adb` ;
  relancé isolé : 99/99, puis portée ci complète : 19/19). Réinstallé
  par `adb install -r` (21:59:19, session et `firstInstallTime`
  conservés) ; le téléphone s'est reverrouillé à 22:00, puis
  déverrouillé par l'utilisateur : rejeu à l'écran le 26/12 vers 22:26
  sur ce build (même SHA) — cadre [0,130][1220,2660], barre
  [0,218][1220,414], en-têtes « Streams » [0,441][1220,520],
  « Channels » [0,1173][1220,1252], « Games » [0,1777][1220,1856],
  saisie « minecraft » (clavier ouvert, 11 titres, 0 `FATAL EXCEPTION`),
  Retour → accueil → lanceur (§ 8.28).
- **Tests** : `test_phone_shell.py` (arbre factice : layout, palette, marges,
  page Recherche, restauration TV, idempotence, réparation d'une surcouche TV) 79 OK,
  `test_sync_readme.py` 29 OK, ajoutés à `tests.txt` (25 entrées,
  22 fichiers) ; `test_apk.py` 84 ✅ ; `test_smali_branches.py` 89/89 ;
  chemins 83/83 ; Vaft 20/20 ; update 15/15 sans arbre décodé ; portée ci
  19/19 ; portée local 2/2 (`ALLOW_UPDATE_JSON_LAG=1`) ; `test_brand` OK ;
  `sync-readme --check` OK ; `check-secrets` 158 fichiers, 0 secret ;
  `check-dist.sh` simulation 6/6 signatures valides.
  `dist/Twouich_v1.0.32.apk` : 11 328 043 o, SHA-256 `8090546a…` (rebuild
  page Recherche, rangées à 120 dp).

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
