# TwouichTV — état courant

Ce fichier décrit l'état courant du dépôt. L'historique daté (releases,
mesures, nettoyages) est dans `JOURNAL.md` ; les campagnes sur appareil
dans `DEVICE-JOURNAL.md`. Audit : `AUDIT.md`. Procédures terrain :
`TEST-DEVICE.md`. Évolutions proposées : `EVOLUTIONS.md`. Règles de
travail : `AGENTS.md`.

Depuis la v1.0.34 (27/12/2026), l'application s'appelle **TwouichTV** et
n'est plus que la version TV : la couche téléphone (modules `telephone.py`,
`mobile_ui.py`, paquet smali `com/twouich/phone/`, layouts téléphone) est
retirée. Le paquet `com.s0und.s0undtv` et la clé de signature ne changent
pas. Le dépôt GitHub et les releases s'appellent **TwouichTV** depuis le
27/12/2026 (voir Version courante).

## Build

- `cd D:/Codex/Twouich && bash patch/build.sh`
- Entrée amont : `patch/upstream/beta_144.apk` (**versionné**, 10 398 408 o,
  SHA-256 `578da49bcab05b1bf0448bbf638f88af71ad7188052cd65c3319093ee5b151b0`).
  Replis : `work/upstream/beta_144.apk`, puis l'asset `beta_144.apk` de la
  release v1.0.25. Même empreinte pour les trois.
- Sortie : `dist/Twouich_v1.0.35.apk` — 11 235 074 o, SHA-256
  `4570bcfaccfef51391811f932f4651aae519e5770aa14b094704c5846b908ccd`,
  signé v1+v2+v3, versionCode 182. `dist/*.apk` est ignoré par git sauf les
  trois APK suivis `v1.0.25`, `v1.0.28`, `v1.0.29` ; `v1.0.30`, `v1.0.31`,
  `v1.0.33`, `v1.0.34` et `v1.0.35` sont publiés, `v1.0.32` est un
  candidat local non publié. `dist/Twouich_v1.0.31.apk` est l'asset publié
  (`d3fc3e9f…`), restauré le 26/12 après qu'un build intermédiaire local
  l'a écrasé.
- Outils : `tools/apktool-3.0.3.jar`, `tools/uber-apk-signer.jar`
  (téléchargés par `build.sh`, ignorés).
- Clé : `keys/twouich.keystore`, alias `twouich-dev`, mot de passe dans
  `KEY_PASS` (jamais écrit, ignoré).
- Certificat : `CN=Twouich`, empreinte `C6:A1:10:9A:…:FB:13`.
- Garde de signature : `build.sh` signe dans `work/build`, contrôle zipalign,
  v1+v2+v3 et `CERT_SHA256`, puis seulement ensuite remplace `dist/`. Une autre
  clé sort en code 1, supprime l'APK de travail et ne produit aucun nouveau
  livrable ; l'ancien reste intact.

## Version courante

- `v1.0.35` — versionCode 182 — 27 décembre 2026 — **publiée** :
  l'application embarque l'URL `Endymi0n74/TwouichTV` (`REPO`, pages, pages
  légales, CHANGELOG) ; garde-fou `test_apk.py` (31 contrôles) contre
  l'ancienne URL ; outillage et docs au nom TwouichTV. Moteur TV inchangé.
- `dist/Twouich_v1.0.35.apk` : 11 235 074 o, SHA-256 `4570bcfa…908ccd`.
  Build : **107 contrôles OK** (31 assets de marque + 1 balayage du rouge).
- Vérifiée sur Freebox Pop le 27/12 : installée par-dessus la v1.0.34
  (données et session conservées, `firstInstallTime` inchangé), octets
  installés = livrable, self-test 31/31 (sonde puis lancement), page À propos
  et confidentialité au lien `TwouichTV`, aucune trace de l'ancienne URL —
  `DEVICE-JOURNAL.md` § 8.33.
- `v1.0.34` — versionCode 181 — 27 décembre 2026 — **publiée** : retrait
  complet de la version téléphone et renommage de l'application en
  TwouichTV (nom sous l'icône, manifeste, pages, visuels au mot-symbole
  `TWOUICHTV`). Moteur TV inchangé.
- Dépôt GitHub : `Endymi0n74/TwouichTV` depuis le 27/12/2026
  (ex-`Endymi0n74/Twouich` ; redirections GitHub vérifiées : `update.json`
  brut en 200, ancien téléchargement d'asset en 301). Les 8 releases
  (v1.0.25 à v1.0.35) sont titrées « TwouichTV vX.Y.Z » ; le renommage des
  7 premières a laissé assets, tags et `publishedAt` inchangés. Workflow,
  scripts, tests, README, pages embarquées et constante `REPO` citent
  `Endymi0n74/TwouichTV`.
- Renommage et builds : la v1.0.35 publiée (`4570bcfa…`) embarque
  `Endymi0n74/TwouichTV` (`REPO`, pages, pages légales, CHANGELOG).
  `dist/Twouich_v1.0.34.apk` reste l'asset publié (`37327b3a…`) avec
  l'ancienne URL embarquée (redirigée par GitHub) ; ne pas reconstruire la
  v1.0.34 par-dessus `dist/` (cela écraserait l'asset local).
- `dist/Twouich_v1.0.34.apk` : 11 235 074 o, SHA-256 `37327b3a…dc4ff4`.
  Build : **107 contrôles OK** (31 assets de marque + 1 balayage du rouge).
- Release publiée la plus récente : `v1.0.35` (versionCode 182, 27 décembre
  2026) — https://github.com/Endymi0n74/TwouichTV/releases/tag/v1.0.35 ;
  `update.json` la décrit (versionCode 182, `ReleaseDate`
  2026-12-27T20:35:46Z, `hasChangeLog: true`) ; l'asset servi et le livrable
  local sont identiques (SHA-256 `4570bcfa…`, 11 235 074 o), avec
  `changelog.html` (2 077 o). La v1.0.34 (181) reste publiée.
- `update.json` et les README (FR et EN) décrivent **v1.0.35** : bloc
  d'installation vers l'asset de la release, section Nouveautés régénérée.
  Captures `images/` toutes refaites sur la Freebox Pop : splash et accueil
  en v1.0.34 (mot-symbole `TWOUICHTV`, accueil violet) ; réglage d'accent
  (`reglage-accent-twouich.jpg`, liste « Accent color » avec « TwouichTV »
  coché) en v1.0.35 ; parcours de mise à jour (`maj-dialogue.jpg`, v1.0.35
  code 182 ; `maj-installeur.jpg`, « TwouichTV ») capturé lors de la mise à
  jour v1.0.34 → v1.0.35 par l'app. Les README FR et EN affichent les cinq
  captures, les trois dernières avec une légende courte.
- Tags : `v1.0.35`, `v1.0.34`, `v1.0.33`, `v1.0.31`, `v1.0.30`, `v1.0.29`,
  `v1.0.28`, `v1.0.26`, `v1.0.25`. `v1.0.25` reste volontairement : miroir
  de l'APK amont du repli.
- Appareils : la v1.0.35 est vérifiée sur la Freebox Player POP (Android 10)
  le 27/12 (installée par-dessus la v1.0.34, self-test 31/31, octets
  installés = livrable, URL `TwouichTV` dans l'APK installé —
  `DEVICE-JOURNAL.md` § 8.33 ; puis mise à jour 181 → 182 par l'app
  elle-même depuis la v1.0.34, `firstInstallTime` inchangé, `base.apk` =
  livrable, self-test 31/31 au relancement — § 8.34). La v1.0.34 reste la
  référence de la campagne complète : installée par-dessus la v1.0.31
  (données et session Twitch conservées), octets installés = livrable (SHA
  `37327b3a…`), self-test 31/31 (sonde puis lancement), interface TV et
  pages TwouichTV, deux captures de 5 min (147 + 150 playlists, 0 erreur,
  0 marqueur inconnu, aucune pub servie). Aucune coupure pub réelle
  observée ; mise à jour automatique rejouée le 27/12 (181 → 182 par l'app,
  § 8.34) ; pas de test sur émulateur pour la v1.0.34. Détail :
  `DEVICE-JOURNAL.md` § 8.32.

## Architecture

`patch.py` (112 lignes) ne garde que le CLI et l'ordre des étapes, TV seule :
greffon anti-pub (`install_graft`), identité (`install_branding`), télémétrie
neutralisée (`neutralize_firebase`, `disable_remote_config_calls`,
`disable_crashlytics_facade`), capture de chaîne du lecteur
(`install_channel_capture` : `twouichSetChannel` en `onCreate` + `x3`, arme le
secours VaFT), services de premier plan
(`install_foreground_services`, `verify_foreground_service_inventory`),
self-test (`install_selftest`), mise à jour (`repoint_updater`), version
(`bump_version`, `patch_app_info`), contrôles (`controles.verify`). Le code
est dans `patch/patchlib/` :

| Module | Rôle | Lignes |
|---|---|---:|
| `constants.py` | gabarits smali, noms de fichiers, valeurs figées (TV seule) | 307 |
| `common.py` | journal, échec bruyant, remplacement, localisation | 52 |
| `greffon.py` | smali, capture de chaîne, Firebase, services de premier plan, self-test, updater | 466 |
| `identite.py` | marque, manifeste, pages, « Application info » | 454 |
| `controles.py` | vérification de l'arbre : `verify()` enchaîne `check_needles`, `check_app_info`, `check_no_phone`, `check_manifest_fgs`, `check_brand`, `check_dead_red`, `_check_registre()` | 233 |

Greffon smali (`patch/smali/com/twouich/adblock/`, 6 fichiers, 3 167 lignes) :
`AdBlockDataSource.smali` (493), `PlaylistSanitizer.smali` (460),
`SelfTest.smali` (1 181), `SelfTest$Fake.smali` (118),
`SentinelProbe.smali` (336), `VaftFallback.smali` (579). Aucun autre paquet
smali : `com/twouich/phone/`, `PlayerKeepAlive.smali` et `TapClick.smali`
sont supprimés ; `check_no_phone` et les tests refusent leur retour.

- La TV garde ses layouts d'origine (`layout-television`, `layout-sw540dp`,
  `layout-sw600dp`) et ses dimens (`values-sw600dp`, `values-sw540dp`) ;
  `test_apk.py` compare le layout lecteur à la capture de l'amont.
- Le garde `_stream.reconfigure` est en tête de `patch.py` (lignes 22-25),
  avant tout `print`.
- Les tests lisent les modules (`test_smali_branches`, `test_update_check`,
  `test_vaft`). La preuve d'octets du découpage est dans `JOURNAL.md`
  (« Découpage de `patch.py` » et « État final nettoyé et preuve »).

## Tests locaux

Mesure du 27/12/2026. Ces nombres décrivent l'état courant de la suite.
Les entrées de `CHANGELOG-twouich.md` et les sections datées de
`JOURNAL.md` citent leurs propres mesures de release ; elles ne remplacent
pas ce tableau.

- **Liste unique** : `patch/tests/tests.txt` (23 entrées, 20 fichiers de
  test, 2 workflows sans test direct, 17 scripts bash valides).
- **Garde anti-orphelin** : `--check` refuse un fichier de test absent de
  `tests.txt`, une commande en double, une portée inconnue ou vide, un
  script absent et un test nommé directement dans un workflow. Lecteurs :
  CI, radar, `test_script_paths` (portée `behaviour`) et `AGENTS.md`.
- **Portées** : `--scope ci` 17/17 ; `--scope local` 2/2 (`test_apk` sans
  drapeau : `update.json` décrit v1.0.35) ; `--scope dist` 1/1 en CI
  (`dist/` n'y contient que les APK suivis et le build : v1.0.25, v1.0.28,
  v1.0.29, v1.0.35, identiques à leurs assets). En local,
  `bash patch/check-dist.sh --check` compare aussi v1.0.30, v1.0.31, v1.0.33
  et v1.0.34 (conformes) et échoue sur v1.0.32, jamais publiée (404 attendu) ;
  `--scope release` 1/1 ; `--scope radar` 1/1.
- **Compteurs observés** (27/12, v1.0.35, URL TwouichTV dans l'APK ; le
  reste mesure la suite inchangée) : smali 32/32 ; sync-readme 48/48 (dont le
  contrôle des images locales des README, Markdown et HTML `<img src=…>`,
  aussi porté par --check de patch/sync-readme.py) ; update
  26/26 avec `work/decoded` (15/15 sans arbre) ; Vaft 20/20 ; chemins 77/77 ;
  `test_run_tests_check` 33/33 ; `test_clean_work` 73/73 ; `test_analyzer`
  20/20 ; `test_radar` 10/10 ; `test_brand` OK ; `test_apk` 34 ✅ sans
  drapeau (31 avec `ALLOW_UPDATE_JSON_LAG=1`) sur `dist/Twouich_v1.0.35.apk`
  (contrôle négatif sur l'APK amont : 25 lignes d'échec attendues ; sur
  l'APK v1.0.34, les deux gardes 5c échouent) ; build **107 contrôles OK** ;
  CI 17/17 ; `check-secrets` 0 secret.
- **Sautes prévues** : `test_update_check` sans arbre décodé ;
  `test_normalize_apk` sans `work/build` ; trois entrées `device` (self-test,
  installation, navigation manuelle) que la CI ne joue pas.
- **APK de `dist/`** : simulation hors ligne `bash patch/check-dist.sh` :
  9 signatures valides le 27/12 (v1.0.25 à v1.0.35, dont v1.0.32) ;
  `--check` compare chaque APK à l'asset de sa release : v1.0.34 et v1.0.35
  sont identiques à leurs assets ; v1.0.32, non publiée, n'a pas d'asset.
- **Test hors ligne de `check-dist.sh`** : `test_check_dist.sh` (27/27)
  remplace `curl` et `java` par des faux exécutables ; couvre l'asset identique,
  la signature incomplète, le vérificateur en échec, le certificat différent,
  le 404, le corps vide, l'échec sans code HTTP, le SHA-256 différent et le nom
  d'APK invalide, sans réseau ni accès au vrai `dist/`.
- **Test du certificat au build** : `test_verify_signature.sh` (37/37) source
  `patch/lib/verify_signature.sh` avec un faux `java` ; couvre le bon certificat,
  la mauvaise clé, les schémas incomplets, zipalign absent, une empreinte
  illisible, un vérificateur en échec, l'outil, le keystore ou l'APK absent,
  `CERT_SHA256` vide, le signer en échec, et prouve qu'une mauvaise clé ne
  remplace pas le livrable de `dist/`.
- **Commandes** :
  - `python patch/tests/run_tests.py --check`
  - `python patch/tests/run_tests.py --scope ci`
  - `python patch/tests/run_tests.py --scope local`
  - `python patch/tests/run_tests.py --scope dist`
  - `bash patch/check-dist.sh --check`
  - `bash patch/tests/test_verify_signature.sh`
  - `python patch/tests/test_apk.py`
  - `python patch/sync-readme.py --check`
  - `python patch/check-secrets.py`

## Appareils de test

- TV : Android TV 11, 1920×1080, `RM-17325`.
- Freebox Player POP (TV du foyer) : Android 10 (API 29), 1920×1080 à
  320 dpi, `192.168.1.24:5555` (débogage ADB à autoriser à la télécommande) ;
  D-pad seulement, panneau Réglages en rangée horizontale. Dernière passe :
  v1.0.35 le 27/12 (détail : `DEVICE-JOURNAL.md` § 8.33).
- Émulateur : BlueStacks `127.0.0.1:5555`, 720×1280, 240 dpi, 480 dp,
  Android 13, sans session Twitch.
- Téléphone (Xiaomi 24095PCADG) : les mesures datées le concernant restent
  dans `DEVICE-JOURNAL.md` (historique de la version téléphone retirée le
  27/12/2026).
- Campagnes datées : `JOURNAL.md` (« Devices (deux devices Android TV
  attachés) ») et `DEVICE-JOURNAL.md`.

## Reproductibilité signée

- `bash patch/check-reproducible.sh` : copie la référence, rebuild signé,
  compare octet pour octet, puis relit `zipalign verified` et
  `signature verified [v1, v2, v3]`. Code 1 si les octets diffèrent.
- `SKIP_SIGNING` est ignoré par ce script ; la comparaison n'a de sens
  qu'avec une signature.
- À lancer avant chaque tag. Preuves datées : `JOURNAL.md`.

## Politiques

### `dist/`

- `dist/` est l'historique local des livrables publiés, pas un dossier de
  sortie. Il ne contient que des APK identiques à un asset de release, plus
  le candidat local explicitement assumé (v1.0.32).
- Neuf APK : v1.0.25, v1.0.28, v1.0.29 (suivis par git), v1.0.30, v1.0.31,
  v1.0.33, v1.0.34 et v1.0.35 (publiés, ignorés par git), v1.0.32 (candidat
  local non publié, ignoré par git).
- Le livrable courant de `build.sh` doit rester présent ; aucun
  intermédiaire ni APK non signé n'y a sa place.
- Aucun retrait sans décision explicite : il couvre une suppression
  d'asset côté GitHub. Table des empreintes : `JOURNAL.md`.

### `work/`

- `work/` est jetable ; rien n'y est suivi (`/work/` ignoré en bloc).
- `patch/clean-work.sh` : simulation par défaut, `--apply` pour supprimer ;
  `--caches`, `--traces`, `--all`. `dist/`, `keys/`, `tools/`,
  `patch/upstream/`, `work/upstream/` et `work/published/` sont protégés.
- État courant (27/12, après le build `4570bcfa…`) : `work/` ne contient que
  `work/upstream/` (vide) ; aucun `__pycache__` ni `*.stackdump`.

## Risques et gardes

- **`published_guard`** : avant tout upload, la CI télécharge l'APK déjà
  publié et compare. Identique → aucun upload ; différent → échec sans
  upload ; absent → upload normal. Une lecture de release en échec ne
  déclenche jamais de `--clobber`.
- **`update.json`** décrit la release en ligne, pas un build local non
  publié. Pour vérifier un livrable non publié :
  `ALLOW_UPDATE_JSON_LAG=1 python patch/tests/test_apk.py`.
- **Test APK** : l'APK amont est versionné (`patch/upstream/`), donc le
  contrôle des layouts TV s'exécute toujours. Sur un APK non signé, seul
  le contrôle « signature v1 présente » échoue, comme attendu.
- **Clé et outils** ne sont pas versionnés : un clone neuf doit les
  fournir ; l'APK amont, lui, est dans le dépôt.
- **Retrait téléphone** : `check_no_phone()` (arbre), `test_smali_branches`
  (modules et smali absents) et `test_apk` (dex, ressources, layouts,
  manifeste) refusent tout retour de la couche téléphone ou de
  `FOREGROUND_SERVICE_MEDIA_PLAYBACK`.

## Évolutions proposées, non faites

Liste détaillée (bénéfice, risque TV, ampleur) : `EVOLUTIONS.md`. Rien
n'y est implémenté : fin des imports `*`, constantes smali rapprochées de
leur module, garde-fou des chiffres de la doc, fausse fixture `java`,
validation sur appareil de la version TV seule (v1.0.34 et v1.0.35 faites
sur la Freebox Pop le 27/12, mise à jour 181 → 182 par l'app comprise ;
restent nom sous l'icône, émulateur, coupure pub réelle), en-tête d'archive
pour `DEVICE-JOURNAL.md` (mesures de la version téléphone retirée). Les
captures `images/` sont toutes refaites (splash, accueil, réglage d'accent,
`maj-*`).

## Ressources

- Dépôt amont : S0undTV (code source non redistribué ; seuls les binaires
  sont patchés).
- APK amont : `patch/upstream/beta_144.apk` (versionné,
  SHA-256 `578da49b…`), avec un miroir sur la release v1.0.25. L'asset
  amont d'origine n'existe plus.
- CI principale : `.github/workflows/build.yml` — job `build` non signé,
  job `release` signé et publication contrôlée.
- CI secondaire : `.github/workflows/radar.yml` — radar-ads planifié.

## Renvois

- Historique daté : `JOURNAL.md` — repli baseline, releases v1.0.25 à
  v1.0.35, peau téléphone et v1.0.32 locale, retrait téléphone et
  TwouichTV (v1.0.34), nettoyages, table `dist/`, découpage et preuve
  finale.
- Campagnes appareil : `DEVICE-JOURNAL.md`.
- Audit et leçons de mesure : `AUDIT.md`.
- Évolutions proposées, non faites : `EVOLUTIONS.md`.
- Procédures de test terrain : `TEST-DEVICE.md`.
