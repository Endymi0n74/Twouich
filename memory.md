# Twouich — état courant

Ce fichier décrit l'état courant du dépôt. L'historique daté (releases,
mesures, nettoyages) est dans `JOURNAL.md` ; les campagnes sur appareil
dans `DEVICE-JOURNAL.md`. Audit : `AUDIT.md`. Procédures terrain :
`TEST-DEVICE.md`. Évolutions proposées : `EVOLUTIONS.md`. Règles de
travail : `AGENTS.md`.

## Build

- `cd D:/Codex/Twouich && bash patch/build.sh`
- Entrée amont : `patch/upstream/beta_144.apk` (**versionné**, 10 398 408 o,
  SHA-256 `578da49bcab05b1bf0448bbf638f88af71ad7188052cd65c3319093ee5b151b0`).
  Replis : `work/upstream/beta_144.apk`, puis l'asset `beta_144.apk` de la
  release v1.0.25. Même empreinte pour les trois.
- Sortie : `dist/Twouich_v1.0.33.apk` — 11 349 013 o, SHA-256
  `20321428d1ba751e35dec9c85c6a24ae69a7deb5f70391706aeb82aac28ffd4a`,
  signé v1+v2+v3, versionCode 180. `v1.0.30`, `v1.0.31`, `v1.0.32` et
  `v1.0.33` sont ignorés par git (v1.0.30, v1.0.31 et v1.0.33 publiés ;
  v1.0.32 candidat local) ; `v1.0.25`, `v1.0.28` et `v1.0.29` sont suivis.
  `dist/Twouich_v1.0.31.apk` est l'asset publié (`d3fc3e9f…`), restauré le
  26/12 après qu'un build intermédiaire local l'a écrasé.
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

- `v1.0.33` — versionCode 180 — 27 décembre 2026 — publiée : tag `v1.0.33`
  (release https://github.com/Endymi0n74/Twouich/releases/tag/v1.0.33).
- `dist/Twouich_v1.0.33.apk` : 11 349 013 o, SHA-256 `20321428…` (parité
  chat TV → téléphone, rotation du panneau d'émoticônes, peau du chat
  Default + 60 % : crochets `PlayerActivity$H.w` / `$K.h` / `R0()` / `H0()`
  posés par `tint_hook()` / `strip_tint_hooks()` (seuls helpers),
  `twouichPhoneChatTint()` ouvre la méthode par la garde `twouichTvInterface()`
  sans lecture de configuration avant elle (directive d'une ligne
  `# twouich-garde-tv:<label>` réécrite par `use_tv_interface_guard()`, `fail()`
  si l'étiquette manque), polarités du helper corrigées,
  teinte rappelée par le bouton « Opacité du chat » après `R0()`, garde TV,
  première instruction et crochets contrôlés dans l'arbre compilé ;
  contrôle `test_apk.py` 89 ✅, sans forçage : `update.json` décrit v1.0.33).
- README FR/EN : bloc d'installation pointé sur l'asset de la release
  v1.0.33 ; `patch/sync-readme.py` lit `update.json` pour choisir entre lien
  de release et phrase locale (`test_sync_readme.py` 29 OK).
- Release publiée la plus récente : `v1.0.33` (versionCode 180, 27 décembre
  2026) — https://github.com/Endymi0n74/Twouich/releases/tag/v1.0.33 ;
  `update.json` la décrit (versionCode 180, `ReleaseDate`
  2026-12-27T10:45:58Z, `hasChangeLog: true`) ; l'asset servi et le livrable
  local sont identiques (SHA-256 `20321428…`, 11 349 013 o, vérifié après
  publication).
- Installé : sur l'émulateur BlueStacks (`127.0.0.1:5555`) build `20321428…`
  (`adb install -r` Success, 0 `FATAL EXCEPTION` au lancement, sans session
  Twitch). Sur le Xiaomi (`QOGQ694DEE5PLBGI`) : build `20321428…` installé
  le 27/12 à 10:38 (`adb install -r` Success) et **vérifié à l'écran vers
  10:39** (direct `zacknani`, 704 spectateurs) : démarrage à froid → peau
  `(24,24,27)` sur 4 270/4 880 échantillons de (0,960,1220,2560) ; « Fond du
  chat » Grey `(79,78,79)`… → Black `(0,0,0)` 100 % → Default peau
  `(24,24,27)` 100 % ; « Opacité du chat » appuis 1–10 → `(0,0,0)` 100 %
  (voile TV) puis 11e appui (retour 60 % Default) → peau `(24,24,27)` 100 % ;
  0 `FATAL EXCEPTION`, self-test embarqué 31/31 au lancement. La passe de
  10:27 sur le build précédent `8ad072eb…` avait aussi vérifié la rotation
  (`wm size 2712x1220` puis reset). Détail : `DEVICE-JOURNAL.md` § 8.31.
  Préférences téléphone : `prefs_chat_background` Default, opacité 60 %,
  « Show chat on startup » actif.
- Tags : `v1.0.33`, `v1.0.31`, `v1.0.30`, `v1.0.29`, `v1.0.28`, `v1.0.26`,
  `v1.0.25`.
  `v1.0.25` reste volontairement : miroir de l'APK amont du repli.

## Architecture

`patch.py` (130 lignes) ne garde que le CLI et l'ordre des étapes. Le code
est dans `patch/patchlib/` :

| Module | Rôle | Lignes |
|---|---|---:|
| `constants.py` | gabarits smali, noms de fichiers, valeurs figées | 1 601 |
| `common.py` | journal, échec bruyant, remplacement, localisation | 65 |
| `greffon.py` | smali, Firebase, services, self-test, updater | 453 |
| `identite.py` | marque, manifeste, pages, « Application info » | 454 |
| `telephone.py` | lecteur téléphone : empilement, chat (panneau, sélecteur d'émoticônes, récompenses, pause, fond/opacité, helpers `tint_hook()`/`strip_tint_hooks()`, crochets du thème amont et `R0()`/`H0()`), PiP, clavier, retour | 2 557 |
| `mobile_ui.py` | peau téléphone : coquille, cartes, page Recherche, écran de chaîne, panneaux, navigation | 1 090 |
| `controles.py` | vérification de l'arbre : `verify()` (38 l.) enchaîne 21 contrôles nommés `check_*` + `stamp_greffes`, outils `_read`, `_method_body`, `_stacked_layout`, `_needle_targets`, garde `_check_registre()` (dont contrôles de l'arbre compilé : garde TV en tête, polarités et crochets du chat) | 863 |

La peau téléphone (tout ce qui n'est pas le lecteur) vit dans `mobile_ui.py` ;
la TV garde ses layouts d'origine (`layout-television`, `layout-sw540dp`,
`layout-sw600dp`) et ses dimens (`values-sw600dp`, `values-sw540dp`).
Le chat téléphone vit dans `patch/smali/com/twouich/phone/` :
`EmotePicker.smali` (1 990 lignes : panneau, grille BTTV/FFZ/7TV + registre
natif Twitch persisté dans `twouich_emotes`, `reapply`/`syncWidth` pour la
rotation), `ChannelRewards.smali`
(1 584 lignes : GQL `ChannelPointsContext` + `BatchGetWatchStreaks`, jeton
`User/TOKEN` puis repli anonyme, aucun faux solde), `ChatPauseClick.smali`
(35 lignes : pause du chat via `x1()`), avec
`res/layout/twouich_emote_panel.xml`, `res/layout/include_send_chat_message_window_phone.xml`
et les drawables `twouich_ic_emote`, `twouich_ic_points`,
`twouich_ic_pause_chat` ; aucune variante TV ne les porte. Le formateur amont
`A6/m.c` appelle `EmotePicker.recordNative` (sans effet sur TV : pas de
contexte).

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

- **Liste unique** : `patch/tests/tests.txt` (25 entrées, 22 fichiers de
  test, 2 workflows sans test direct, 17 scripts bash valides).
- **Garde anti-orphelin** : `--check` refuse un fichier de test absent de
  `tests.txt`, une commande en double, une portée inconnue ou vide, un
  script absent et un test nommé directement dans un workflow. Lecteurs :
  CI, radar, `test_script_paths` (portée `behaviour`) et `AGENTS.md`.
  Limites : le scan ne suit pas une valeur construite ou lue ailleurs
  (variable, backtick, fichier, pipe) ; un heredoc n'est pas examiné.
- **Portées** : `--scope ci` 19/19 ; `--scope local` 2/2 (dont `test_apk`
  avec `ALLOW_UPDATE_JSON_LAG=1` tant que v1.0.33 n'est pas publiée) ;
  `--scope dist` 1/1 après publication seulement (`check-dist.sh --check`
  échouerait sur v1.0.33, pas encore d'asset : voir Politiques) ;
  `--scope release` 1/1 ; `--scope radar` 1/1.
- **Compteurs observés** (27/12, v1.0.33, parité chat + rotation + peau du
  chat + passe d'audit + 2e passe de nettoyage) : smali 98/98 ; coquille téléphone 79 OK ; lecture
  sync-readme 29 OK ; update 26/26 avec `work/decoded` (15/15 sans arbre) ;
  Vaft 20/20 ; chemins 83/83 ; `test_run_tests_check` 33/33 ; `test_clean_work`
  73/73 ; `test_analyzer` 20/20 ; `test_radar` 10/10 ; géométrie OK ;
  `test_apk` 89 ✅ sur `dist/` (dont le repositionnement du panneau
  d'émoticônes et les crochets du thème lus dans l'APK compilé) ; build
  **303 contrôles OK** (2e passe : SHA `20321428…`, la garde TV est contrôlée
  en première instruction compilée de `twouichPhoneChatTint`) ; CI 19/19 ;
  `check-secrets` 158 fichiers, 0 secret. Self-test embarqué sur appareil :
  31/31 observé au lancement sur le Xiaomi le 27/12 (v1.0.33).
- **Sautes prévues** : `test_update_check` sans arbre décodé ;
  `test_normalize_apk` sans `work/build` ; trois entrées `device` (self-test,
  installation, navigation manuelle) que la CI ne joue pas.
- **Autres gardes** : `test_sanitizer`, `test_brand`, `test_normalize_apk`
  (contrôles réels si `work/build`), `test_device_ui` et
  `sync-readme --check` passent ; `check-secrets` : 158 fichiers, 0 secret.
- **APK de `dist/`** : simulation hors ligne `bash patch/check-dist.sh` :
  6/6 signatures valides le 26/12 ; le 11/12, les 5 APK publiés étaient
  identiques à l'asset de leur release. `--check` compare chaque APK à
  l'asset de sa release : v1.0.33, pas encore publiée, n'a pas d'asset et
  échouerait tant qu'elle n'est pas publiée.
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
- Téléphone : Xiaomi 24095PCADG, Android 16, 1220×2712, 375 dp, densité
  3,25 (`QOGQ694DEE5PLBGI`, ADB sans fil/USB) ; absent d'ADB le 27/12 à
  09:17 et vers 10:00, de retour à 10:24 (vérifié à l'écran à 10:27 puis
  à 10:39 sur le build `20321428…`).
- Émulateur : BlueStacks `127.0.0.1:5555`, 720×1280, 240 dpi, 480 dp,
  Android 13, sans session Twitch.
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
  sortie. Il ne contient que des APK identiques à un asset de release.
- Sept APK : v1.0.25, v1.0.28, v1.0.29 (suivis par git), v1.0.30, v1.0.31
  et v1.0.33 (publiés, ignorés par git), v1.0.32 (candidat local non publié,
  ignoré par git).
- Le livrable courant de `build.sh` doit rester présent ; aucun
  intermédiaire ni APK non signé n'y a sa place.
- Aucun retrait sans décision explicite : il couvre une suppression
  d'asset côté GitHub. Table des empreintes : `JOURNAL.md`.

### `work/`

- `work/` est jetable ; rien n'y est suivi (`/work/` ignoré en bloc).
- `patch/clean-work.sh` : simulation par défaut, `--apply` pour supprimer ;
  `--caches`, `--traces`, `--all`. `dist/`, `keys/`, `tools/`,
  `patch/upstream/`, `work/upstream/` et `work/published/` sont protégés.
- État courant (27/12, après le build `20321428…`) : `work/` ne contient que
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

## Évolutions proposées, non faites

Liste détaillée (bénéfice, risque TV, ampleur) : `EVOLUTIONS.md`. Rien
n'y est implémenté : insets sur Recherche/Réglages/chaîne/lecteur,
découpage de `mobile_ui.py`, fin des imports `*`, constantes par module,
découpage de `controles.verify()`, garde-fou des chiffres de la doc,
fausse fixture `java`, validation visuelle sur appareil déverrouillé,
**points de chaîne, récompenses et série de visionnage** (n° 9 : liste
publique des récompenses, pause du chat et émotes natives faites le
27/12/2026 ; solde, bonus et série bloqués tant que le jeton `User/TOKEN`
est refusé HTTP 401 par GQL et qu'aucune session Twitch valide n'est
rétablie dans les Réglages).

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
  v1.0.33, peau téléphone et v1.0.32 locale, nettoyages, table `dist/`,
  découpage et preuve finale.
- Campagnes appareil : `DEVICE-JOURNAL.md`.
- Audit et leçons de mesure : `AUDIT.md`.
- Évolutions proposées, non faites : `EVOLUTIONS.md`.
- Procédures de test terrain : `TEST-DEVICE.md`.
