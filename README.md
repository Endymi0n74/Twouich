# TwouichTV

[![CI](https://github.com/Endymi0n74/TwouichTV/actions/workflows/build.yml/badge.svg)](https://github.com/Endymi0n74/TwouichTV/actions/workflows/build.yml)
[![Dernière release](https://img.shields.io/github/v/release/Endymi0n74/TwouichTV)](https://github.com/Endymi0n74/TwouichTV/releases/latest)

**🇫🇷 Français** · [🇬🇧 English](README.en.md)

Client Android TV pour Twitch, avec filtrage local des marqueurs publicitaires SSAI, dé-mute VOD et fallback anti-pub VaFT.

Application TV uniquement (Android TV et boîtiers TV) : la version téléphone a été retirée en v1.0.34.

> Projet indépendant, sans affiliation avec Twitch Interactive, Inc.

![Splash TwouichTV](images/splash-twouich.jpg)

![Accueil TwouichTV](images/accueil-twouich.jpg)

## Fonctionnalités

- **SSAI local** : retrait `stitched-ad` / `Amazon` / `CUE-OUT` avant lecture ExoPlayer (`PlaylistSanitizer`, `AdBlockDataSource`)
- **VOD dé-mutée** `v1.0.16` : `-unmuted` → `-muted` sur playlists `cloudfront` (son d'origine, issu de `TwVodNoAdsJCed`)
- **Fallback VaFT** `v1.0.16` : si `stitched-ad` survit au stripping (nouveau format), tentative flux propre `GQL PlaybackAccessToken embed` → `usher v2` → variante (5s timeout, repli stripping) (`VaftFallback`, dormant tant que `lastCut>0`)
- **Build reproductible** : ZIP canonisé (horodatage + ordre), `SELFTEST 31/31`, `check-release.sh` 4/4

## Nouveautés v1.0.34 — 27 décembre 2026

- **La version téléphone est retirée.** Supprimés : `patch/patchlib/telephone.py` (2 557 lignes) et `mobile_ui.py` (1 090 lignes), le paquet smali `com/twouich/phone/` (7 fichiers : coquille, cartes, chat, émotes, récompenses), `PlayerKeepAlive.smali` et `TapClick.smali`, les ressources `patch/res/` et `patch/res-tv/` (layouts téléphone), `PARITE-CHAT.md` et les tests `test_phone_shell.py` / `check_phone_geometry.py`. Le pipeline ne garde que la TV : greffon anti-pub, capture de chaîne du lecteur (`twouichSetChannel`, `onCreate` + `x3`) qui arme le secours VaFT, identité, télémétrie neutralisée, services de premier plan, self-test, mise à jour, version, contrôles.
- **Services de premier plan : il n'en reste que deux, ceux de la TV.** `AutoUpdateService` (dataSync) et `NotificationService` (specialUse) ; la permission `FOREGROUND_SERVICE_MEDIA_PLAYBACK`, `PlayerKeepAlive` et `supportsPictureInPicture` disparaissent du manifeste.
- **L'application s'appelle TwouichTV.** Nom sous l'icône (`app_name`), libellé du manifeste, résumé de la notification, liste des accents, page À propos, page Nouveautés (`TwouichTV v1.0.34 (2026.12.27)`), pages légales et politique de confidentialité ; visuels réémis par `make_brand.py` avec le mot-symbole `TWOUICHTV`.
- **Ce qui ne change pas.** Le paquet `com.s0und.s0undtv`, le certificat de signature, le dépôt `Endymi0n74/TwouichTV` et le nom de fichier `Twouich_v1.0.34.apk` : la mise à jour depuis la v1.0.33 s'installe par-dessus, session Twitch conservée.
- **Garde-fous du retrait.** `controles.check_no_phone()` refuse tout retour du paquet `com/twouich/phone`, de `PlayerKeepAlive`/`TapClick`, des marqueurs `twouich_phone*` dans `res/` et des reliquats PiP/veille dans le manifeste ; `test_smali_branches.py` vérifie l'absence des modules et smali retirés ; `test_apk.py` contrôle le dex, les ressources, les layouts et le manifeste du livrable.
- **Tests** : build **107 contrôles OK** (31 assets de marque + 1 balayage du rouge) ; `test_smali_branches.py` 32/32 ; `test_apk.py` 29 ✅ (`ALLOW_UPDATE_JSON_LAG=1`) ; `test_brand.py` ✅ ; `sync-readme.py --check` ✅ ; `run_tests.py --check` (23 entrées) ; CI `--scope ci` 17/17 ; `check-secrets.py` 0 secret. **Vérifiée sur Freebox Pop le 27/12** : self-test 31/31 au lancement, interface TV et pages TwouichTV, deux lectures réelles sans erreur (297 playlists, aucune pub servie) — `DEVICE-JOURNAL.md` § 8.32.

## Installation

Télécharger [`Twouich_v1.0.34.apk`](https://github.com/Endymi0n74/TwouichTV/releases/download/v1.0.34/Twouich_v1.0.34.apk) depuis la release publiée.

```bash
adb install -r Twouich_v1.0.34.apk
```



## Projet source et crédits

TwouichTV est basé sur le projet d'origine [S0undTV](https://github.com/S0und/S0undTV). Merci à ses auteurs et contributeurs pour le travail initial et les bibliothèques utilisées.

Ce dépôt redistribue les binaires patchés, les patchs associés et l'APK amont d'origine qui sert d'entrée de build (`patch/upstream/beta_144.apk`, nécessaire pour qu'un clone reconstruise à l'identique) ; il ne redistribue pas le code source original. Voir [`CREDITS.md`](CREDITS.md) pour les détails.



## Limites

Le filtrage dépend du format actuel des marqueurs publicitaires Twitch. Les VODs sub-only ne sont lues que si un jeton mémorisé côté app reste accepté par `usher` (comportement serveur, observé sur VOD sub-only). Le fallback VaFT ne s'active que si le stripping échoue et reste replié sur le stripping local en cas d'erreur réseau.
