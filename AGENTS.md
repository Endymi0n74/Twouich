# AGENTS.md — TwouichTV

Instructions pour tout agent (IA ou humain) qui travaille dans ce dépôt.
État courant : `memory.md`. Historique daté : `JOURNAL.md`. Audit : `AUDIT.md`. Procédures terrain : `TEST-DEVICE.md`. Campagnes appareil datées : `DEVICE-JOURNAL.md`. Évolutions proposées : `EVOLUTIONS.md`.

## Canary
- Commence chaque réponse par « Stephane, ». Sans exception, y compris pour les réponses courtes et les résumés d'outils.
- Si le contexte te semble dégradé ou la session très longue, dis-le en tête de réponse et propose une nouvelle session.
- Avant une nouvelle session, écris `HANDOFF.md` : objectif, fait, reste à faire, fichiers clés, questions ouvertes. Lis-le en premier dans la session suivante.

## 1. Portée
- Tu travailles uniquement dans `D:\Codex\Twouich`.
- Ne touche pas aux projets voisins (`TwVodNoAdsJCed`, `TwitchDroid`). Leurs conventions ne s'appliquent pas ici.
- Ce dépôt est un fork Android TV de S0undTV avec un greffon anti-pub : TwouichTV, TV seule depuis la v1.0.34 (la couche téléphone est retirée). Ce n'est ni un projet JavaScript ni un userscript.

## 2. Règles d'or
1. **Aucun commit, push, release ou tag** sans demande explicite. Le travail reste sur disque.
2. **`patch/` est la source de vérité.** `work/` est jetable et régénéré par `patch/build.sh`. Ne jamais l'éditer à la main.
3. **Ne jamais versionner** `keys/`, `tools/`, `work/` (voir `.gitignore`). `dist/` est l'historique local des livrables publiés : chaque APK publié qui s'y trouve doit être identique à un asset de release (SHA-256 vérifié) ; les candidats locaux non publiés (v1.0.32, v1.0.35) y restent tant qu'aucune release ne les remplace ; les trois APK déjà suivis (v1.0.25, v1.0.28, v1.0.29) restent dans git, tout nouvel APK est ignoré et reste local. La clé `keys/twouich.keystore` est irremplaçable : sans elle, aucune mise à jour ne s'installe par-dessus la version déployée.
4. **Ne jamais changer** : le nom de paquet `com.s0und.s0undtv`, la clé de signature, ni baisser le `versionCode`. Ces changements cassent les mises à jour ou sont refusés par Android et l'updater.
5. Les valeurs figées (SHA-256 upstream, `versionCode`, `versionName`, nom du livrable) vivent dans `patch/build.sh`. Ne les duplique nulle part, sauf dans `update.json` si le schéma l'exige.

## 3. Smali
Le greffon est écrit à la main dans `patch/smali/com/twouich/adblock/`. Une erreur y est silencieuse : le build passe, l'APK s'installe, et la lecture casse.

### Branchements contre zéro (Dalvik)
| Opcode | Sens réel |
|---|---|
| `if-eqz` | `v == 0` |
| `if-nez` | `v != 0` |
| `if-ltz` | `v < 0` |
| `if-gez` | `v >= 0` (se lit souvent à l'envers) |
| `if-gtz` | `v > 0` (0 ne branche pas) |
| `if-lez` | `v <= 0` |

Les formes à deux registres (`if-le v4, v3`, `if-ge v2, v3`) sont littérales.

- **Interdit** : `if-gez` et `if-gtz`. Utilise `if-ltz` ou `if-lez`, avec un commentaire quand l'intention n'est pas évidente.
- Sur un test de forme (ex. `startsWith("#")`), `if-eqz` branche quand le résultat est faux et `if-nez` quand il est vrai. Vérifie le sens à chaque fois.
- Après toute édition smali : `python patch/tests/test_smali_branches.py`. Il balaie tout `patch/smali/**/*.smali`.
- Un garde-fou n'est valide que s'il a déjà échoué. Réintroduis la faute sur une copie dans `/tmp` avant de le déclarer bon.
- Toute logique de nettoyage doit rester testable dans le code compilé : étends `SelfTest.smali`, ne te contente pas du miroir Python.
- Journaux parcimonieux : une ligne par playlist nettoyée, jamais une par segment.

## 4. Construire
```bash
bash patch/build.sh   # APK upstream → apktool d → patch.py → apktool b → zipalign → signature v1+v2+v3
```
- Outils requis dans `tools/` : `apktool-3.0.3.jar`, `uber-apk-signer.jar`.
- **Certificat** : `build.sh` signe dans `work/build`, vérifie zipalign, v1+v2+v3 et `CERT_SHA256`, puis seulement ensuite remplace `dist/`. Une clé différente arrête le build (code 1) sans nouveau livrable ; l'ancien reste intact.
- Le détail des étapes vit dans `patch/patchlib/` : `greffon.py` (smali, Firebase, services de premier plan, self-test, updater), `identite.py` (marque, manifeste, pages, « Application info »), `controles.py` (contrôles de l'arbre, dont `check_no_phone`), constantes et utilitaires partagés dans `constants.py` et `common.py`. `patch.py` ne garde que le CLI et l'ordre des étapes : un ajout va dans l'étape concernée, pas dans `patch.py`. La version est TV seule : ne jamais réintroduire de greffon téléphone (paquet `com/twouich/phone`, layouts téléphone, `PlayerKeepAlive`, `TapClick`), les contrôles le refusent.
- `patch.py` (via `patchlib/greffon.py`) pose deux points d'accroche (`z3/u$b.a()` et `MainApp.onCreate()`). Si l'un disparaît dans une beta, le script s'arrête : c'est voulu.
- Les étapes de `patch/patchlib/` **échouent bruyamment** si un motif upstream a changé. Ne jamais assouplir le motif pour faire taire l'erreur : c'est le signal qu'une nouvelle beta demande d'adapter le patch.
- **Identité visuelle** : ne jamais retoucher un visuel dans `work/decoded/res/`. Modifie `patch/branding/make_brand.py`, réémets les assets (`python patch/branding/make_brand.py emit`), et laisse `patchlib/identite.py` les recopier. Les six captures du tutoriel ne se recadrent ni ne s'éditent (`patch/branding/tutorial/`).
- **Secrets** : les identifiants de signature sont lus depuis `keys/keystore.properties` (ignoré par git) ou `KEY_PASS`. Le build s'arrête s'il ne les trouve pas. Le dépôt est public : un mot de passe de clé qui circule permet de signer une fausse mise à jour.
- Garde-fou secrets : `python patch/check-secrets.py`. Il tourne aussi en pre-commit (`bash patch/install-hooks.sh`). Ne contourne qu'avec `--no-verify` assumé. Une valeur qui ressemble à un secret mais n'en est pas se déclare sur place (`secret-scan: ok <raison>`). Un test qui a besoin d'une telle valeur l'assemble à l'exécution.
- La chaîne est idempotente.
- Piège connu : apktool 3 ne réinjecte pas `versionCode`/`versionName`. `patchlib/identite.py` les réécrit explicitement. Ne retire pas ce patch.

## 5. Vérifier avant de dire « c'est bon »
La liste des tests vit dans **`patch/tests/tests.txt`** : une seule source, lue par la CI
et le job radar (`run_tests.py --check`, puis `--scope ci`/`radar`), par
`test_script_paths.py` (portée `behaviour`) et par ce document, qui y renvoie. Ne recopie
pas la liste ici : ajoute une ligne au fichier. `--check` refuse un test orphelin, un script
`patch/**/*.sh` dont la syntaxe bash est invalide, et tout workflow qui nommerait
un test en direct.

```bash
python patch/tests/run_tests.py --check        # tout fichier de test est bien dans la liste
python patch/tests/run_tests.py --scope ci     # ce que la CI joue : sans appareil, sans signature
python patch/tests/run_tests.py --scope local  # poste mainteneur : identité visuelle, APK de dist/
python patch/tests/run_tests.py --scope dist   # après publication d'un tag : assets de release (réseau)
python patch/tests/run_tests.py --scope device # appareil branché (adb) — jamais en CI
```

`local` suppose `bash patch/build.sh` déjà lancé : `test_apk.py` lit `dist/`. La portée
`dist` vérifie la signature des APK de `dist/` (zipalign, v1+v2+v3, certificat attendu)
puis leurs octets contre les assets de release : elle demande le réseau et tourne en CI
après la publication. Sans `--check`, `check-dist.sh` reste une simulation hors ligne
qui vérifie déjà les signatures. Lance au moins la portée qui couvre ce que tu as touché, et `device` dès que le
code compilé change.

Sur appareil, les critères ne changent pas : `SELFTEST n/n` du self-test embarqué, `0 erreur
de lecture` sur un flux qui tourne (« l'app se lance » ne le prouve pas), et une capture de
l'écran de démarrage après toute retouche de l'identité visuelle. Toute nouvelle vérification ajoutée au self-test doit passer sur l'appareil avant d'être déclarée bonne.

Procédure adb, navigation et observation longue : voir `TEST-DEVICE.md`.

### Règles adb (chacune a déjà coûté une heure)
- Un seul binaire `adb`. Exporte `ADB=…` et tiens-t'y. BlueStacks et scrcpy se tuent mutuellement.
- Aucun `timeout` autour de `adb install` : il fige `adbd`.
- Git Bash réécrit les chemins : `MSYS_NO_PATHCONV=1` et `MSYS2_ARG_CONV_EXCL='*'`.
- `logcat -v time` change le format : grep sur `Twouich`, pas sur `Twouich : `.
- Pas de mode arrière-plan : une capture = une seule commande synchrone.
- L'app de test ne cohabite pas avec la S0undTV officielle (signatures différentes).

## 6. Documentation à tenir à jour
| Fichier | Quand |
|---|---|
| `CHANGELOG-twouich.md` | tout changement visible par l'utilisateur |
| `AUDIT.md` | nouvelle obsolescence, risque ou règle de nettoyage |
| `TEST-DEVICE.md` | nouveau pas de procédure ou piège de terrain |
| `DEVICE-JOURNAL.md` | résultat d'une campagne datée : mesure, verdict, ou échec |
| `memory.md` | état courant : build, architecture, tests, politiques, risques |
| `JOURNAL.md` | historique daté : releases, mesures, nettoyages, preuves |
| `README.md` | commandes, proxy, nouvelle beta |
| `EVOLUTIONS.md` | évolution globale proposée : bénéfice, risque TV, ampleur (rien d'implémenté) |

Les documents sont en français.

## 7. Définition de « terminé »
- [ ] `bash patch/build.sh` passe jusqu'à `zipalign, signature v1+v2+v3 et certificat Twouich vérifiés`
- [ ] les tests pertinents du § 5 passent, dont `check-secrets.py`
- [ ] `sync-readme.py --check` passe
- [ ] self-test sur appareil passe si le code compilé a changé
- [ ] si le chemin de lecture est touché : lecture réelle vérifiée
- [ ] `CHANGELOG-twouich.md`, `memory.md` (état courant) et `JOURNAL.md` (historique daté) sont à jour
- [ ] rien n'est commité, poussé ni taggé sans demande explicite

## 8. Release (sur demande uniquement)
1. Incrémenter `VERSION_CODE` et `VERSION_NAME` dans `patch/build.sh`, ajouter l'entrée en tête de `CHANGELOG-twouich.md`, puis lancer `python patch/sync-readme.py`.
2. Reconstruire. `update.json` doit décrire exactement le livrable : `APK`, `ReleaseDate`, `ReleaseType`, `VersionCode`, `VersionName`, `hasChangeLog`.
3. **Le tag Git doit être identique au `VersionName`.** L'updater s'appuie dessus. Le titre de la release est `TwouichTV <VersionName>` (ex. `TwouichTV v1.0.34`).
4. Joindre à la release l'APK de `dist/` **et** `changelog.html` (copie de `work/decoded/assets/S0undTV_changelog.html`). Sans ce fichier, la page « Nouveautés » est vide.
5. Annoncer le SHA-256 de l'APK. La reproductibilité se prouve par `bash patch/check-reproducible.sh` : il copie la référence avant le build, reconstruit, compare octet pour octet, puis relit zipalign et les schémas de signature v1/v2/v3.
6. Vérifier avec `bash patch/check-release.sh`. Il contrôle `update.json`, le tag, le titre de la release (`TwouichTV <VersionName>`), les assets et les octets servis. Il doit échouer (code 1) sur une version inexistante.
7. Rappeler à l'utilisateur de sauvegarder `keys/twouich.keystore` hors du dossier.
8. **Quand `update.json` est poussé** (la nouvelle version y figure) : relancer `python patch/sync-readme.py` — le bloc d'installation des deux README passe de « Version locale, non publiée » au lien de la release — puis commiter les README et vérifier `python patch/sync-readme.py --check` (vert). Sans cela, la CI échoue sur ce contrôle.

### Valider le parcours de mise à jour
L'updater ne tourne jamais tant qu'il n'y a rien de plus récent. Une seule release ne prouve donc pas le chemin de mise à jour. Pour le prouver :
1. publier N et installer cet APK sur un appareil ;
2. publier N+1 ;
3. pousser `update.json` **après** la release N+1, jamais avant : l'URL de l'asset est construite avec le `VersionName` publié ;
4. vérifier l'écran de mise à jour via `dumpsys activity activities | grep mResumedActivity` ;
5. après « Install update », contrôler le SHA-256 du `base.apk` installé (`adb shell pm path` puis `adb pull`) contre `dist/`. C'est la seule preuve que notre fichier est bien arrivé sur l'appareil.

**Piège du canal** : en canal Beta, seule une entrée `ReleaseType: 1` est acceptée. Une `update.json` qui ne publie qu'une entrée stable ne produit aucun dialogue, sans erreur visible. Si l'app ne dit rien, vérifie d'abord le canal (Réglages → General settings → « Update channel »).

---

**Note de nettoyage :** les procédures détaillées (validation de la mise à jour, recette adb, observation longue) vivent dans `TEST-DEVICE.md` (le mode d'emploi) et `DEVICE-JOURNAL.md` (les campagnes datées). Ce fichier ne garde que les règles et les pièges qui doivent être lus avant toute action.


## Règle immuable — installation et emplacements (priorité maximale)

<!-- regle-immuable-installation -->

Cette règle prime sur tout le reste de ce fichier et sur les habitudes par défaut des outils.

- **Toute installation va dans `D:\codex`** : paquets, dépendances, modèles, binaires, outils, SDK,
  environnements virtuels, caches de téléchargement, builds. Créer si besoin un sous-dossier dédié
  (`D:\codex\<projet>` ou `D:\codex\tools\<outil>`).
- **Aucun fichier créé, modifié, téléchargé, déplacé ou supprimé sous `C:\` sans accord explicite** de
  l'utilisateur. En cas de besoin : s'arrêter, expliquer pourquoi, proposer un emplacement sous
  `D:\codex`, attendre la réponse.
- Rediriger les défauts des outils vers `D:\codex` (`PIP_TARGET`, `NPM_CONFIG_PREFIX`, `HF_HOME`,
  `CARGO_HOME`, `GOPATH`, `TMP`/`TEMP`, caches divers) au lieu de `~`, `%LOCALAPPDATA%`, `%APPDATA%`,
  `%USERPROFILE%` ou `/tmp`.
- **Lecture seule sous `C:\`** : autorisée sans accord (lire, lister, inspecter).
- Seule exception pré-approuvée : le dossier temporaire d'OpenCode
  `C:\Users\endymion\AppData\Local\Temp\opencode` (déjà validé par l'utilisateur).
- Déplacer une installation existante de `C:\` vers `D:\codex` compte comme une modification sous
  `C:\` : demander avant.
