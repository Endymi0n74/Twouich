# Twouich — état courant

Ce fichier décrit l'état courant du dépôt. L'historique daté (releases,
mesures, nettoyages) est dans `JOURNAL.md` ; les campagnes sur appareil
dans `DEVICE-JOURNAL.md`. Audit : `AUDIT.md`. Procédures terrain :
`TEST-DEVICE.md`. Règles de travail : `AGENTS.md`.

## Build

- `cd D:/Codex/Twouich && bash patch/build.sh`
- Entrée amont : `patch/upstream/beta_144.apk` (**versionné**, 10 398 408 o,
  SHA-256 `578da49bcab05b1bf0448bbf638f88af71ad7188052cd65c3319093ee5b151b0`).
  Replis : `work/upstream/beta_144.apk`, puis l'asset `beta_144.apk` de la
  release v1.0.25. Même empreinte pour les trois.
- Sortie : `dist/Twouich_v1.0.31.apk` — 11 323 517 o, SHA-256
  `d3fc3e9f29551d2226889e00a5f6889f46797e11c3589fc42f7bfe6f65d4c41b`,
  signé v1+v2+v3, versionCode 178. `v1.0.30` et `v1.0.31` sont locaux et
  ignorés par git ; `v1.0.25`, `v1.0.28` et `v1.0.29` sont suivis.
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

- `v1.0.31` — versionCode 178 — 11 décembre 2026.
- Release : https://github.com/Endymi0n74/Twouich/releases/tag/v1.0.31
- APK publié : `Twouich_v1.0.31.apk`, 11 323 517 o, SHA-256
  `d3fc3e9f…` ; le rebuild local et l'asset servi sont identiques.
- `update.json` décrit v1.0.31 (versionCode 178, `ReleaseDate`
  2026-12-11T15:05:08Z, `hasChangeLog: true`).
- Clôture : `master` poussé, aucune modification en attente ; `work/`
  nettoyé (8 K) ; `check-release.sh` vert le 11/12.
- Tags : `v1.0.31`, `v1.0.30`, `v1.0.29`, `v1.0.28`, `v1.0.26`, `v1.0.25`.
  `v1.0.25` reste volontairement : miroir de l'APK amont du repli.

## Architecture

`patch.py` (127 lignes) ne garde que le CLI et l'ordre des étapes. Le code
est dans `patch/patchlib/` :

| Module | Rôle | Lignes |
|---|---|---:|
| `constants.py` | gabarits smali, noms de fichiers, valeurs figées | 1 645 |
| `common.py` | journal, échec bruyant, remplacement, localisation | 65 |
| `greffon.py` | smali, Firebase, services, self-test, updater | 453 |
| `identite.py` | marque, manifeste, pages, « Application info » | 454 |
| `telephone.py` | lecteur empilé, chat, PiP, cartes, navigation | 2 651 |
| `controles.py` | vérification de l'arbre, bloc extrait de `main()` | 497 |

- Le garde `_stream.reconfigure` est en tête de `patch.py` (lignes 22-25),
  avant tout `print`.
- Les tests lisent les modules (`test_smali_branches`, `test_update_check`,
  `test_vaft`). La preuve d'octets du découpage est dans `JOURNAL.md`
  (« Découpage de `patch.py` » et « État final nettoyé et preuve »).

## Tests locaux

Mesure du 11/12/2026. Ces nombres décrivent l'état courant de la suite.
Les entrées de `CHANGELOG-twouich.md` et les sections datées de
`JOURNAL.md` citent leurs propres mesures de release ; elles ne remplacent
pas ce tableau.

- **Liste unique** : `patch/tests/tests.txt` (23 entrées, 20 fichiers de
  test, 2 workflows sans test direct, 17 scripts bash valides).
- **Garde anti-orphelin** : `--check` refuse un fichier de test absent de
  `tests.txt`, une commande en double, une portée inconnue ou vide, un
  script absent et un test nommé directement dans un workflow. Lecteurs :
  CI, radar, `test_script_paths` (portée `behaviour`) et `AGENTS.md`.
  Limites : le scan ne suit pas une valeur construite ou lue ailleurs
  (variable, backtick, fichier, pipe) ; un heredoc n'est pas examiné.
- **Portées** : `--scope ci` 17/17 ; `--scope local` 2/2 ; `--scope
  dist` 1/1 ; `--scope release` 1/1 ; `--scope radar` 1/1.
- **Compteurs observés** : smali 90/90 ; update 26/26 avec `work/decoded`,
  15/15 sans (section « arbre décodé » sautée) ; Vaft 20/20 ; chemins
  78/78 ; `test_run_tests_check` 33/33 ; `test_clean_work` 73/73 ;
  `test_analyzer` 20/20 ; `test_radar` 10/10 ; géométrie OK ; `test_apk`
  vert sur `dist/`.
- **Sautes prévues** : `test_update_check` sans arbre décodé ;
  `test_normalize_apk` sans `work/build` ; trois entrées `device` (self-test,
  installation, navigation manuelle) que la CI ne joue pas.
- **Autres gardes** : `test_sanitizer`, `test_brand`, `test_normalize_apk`
  (contrôles réels si `work/build`), `test_device_ui` et
  `sync-readme --check` passent ; `check-secrets` : 143 fichiers, 0 secret.
- **APK de `dist/`** : `bash patch/check-dist.sh --check` vérifie la signature
  (zipalign, v1+v2+v3, certificat attendu) puis compare chaque APK à l'asset
  de sa release (5/5 identiques et signés le 11/12).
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
- Téléphone : Android 14, 1080×2340, Pixel-ish (Tiramisu), usage avec
  smartcover.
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
- Cinq APK : v1.0.25, v1.0.28, v1.0.29 (suivis), v1.0.30 et v1.0.31
  (locaux, ignorés).
- Le livrable courant de `build.sh` doit rester présent ; aucun
  intermédiaire ni APK non signé n'y a sa place.
- Aucun retrait sans décision explicite : il couvre une suppression
  d'asset côté GitHub. Table des empreintes : `JOURNAL.md`.

### `work/`

- `work/` est jetable ; rien n'y est suivi (`/work/` ignoré en bloc).
- `patch/clean-work.sh` : simulation par défaut, `--apply` pour supprimer ;
  `--caches`, `--traces`, `--all`. `dist/`, `keys/`, `tools/`,
  `patch/upstream/`, `work/upstream/` et `work/published/` sont protégés.
- État courant : 8 K, `work/upstream/` vide, aucun `__pycache__` ni
  `*.stackdump`.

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

1. **Découper `telephone.py`** (2 651 lignes) en lecteur et coquille
   (chat, PiP, cartes, navigation). Le découpage actuel a déjà isolé
   l'identité, les greffons, le téléphone et les contrôles.
2. **Remplacer les imports `*`** de `patch.py` et des modules par des
   imports explicites : les dépendances deviennent lisibles et une
   collision de noms ne passe plus en silence.
3. **Rapprocher les constantes de leur module** : `constants.py` fait
   1 645 lignes et sert toutes les étapes.
4. **Découper `controles.verify()`** (497 lignes) en contrôles nommés,
   pour les tester par morceaux.
5. **Factoriser les faux `java`** de `test_verify_signature.sh` et
   `test_check_dist.sh` (~70 lignes communes) dans une fixture partagée.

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
  v1.0.31, nettoyages, table `dist/`, découpage et preuve finale.
- Campagnes appareil : `DEVICE-JOURNAL.md`.
- Audit et leçons de mesure : `AUDIT.md`.
- Procédures de test terrain : `TEST-DEVICE.md`.
