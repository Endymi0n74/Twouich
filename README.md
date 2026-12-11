# Twouich

[![CI](https://github.com/Endymi0n74/Twouich/actions/workflows/build.yml/badge.svg)](https://github.com/Endymi0n74/Twouich/actions/workflows/build.yml)
[![Dernière release](https://img.shields.io/github/v/release/Endymi0n74/Twouich)](https://github.com/Endymi0n74/Twouich/releases/latest)

**🇫🇷 Français** · [🇬🇧 English](README.en.md)

Client Android TV pour Twitch, avec filtrage local des marqueurs publicitaires SSAI, dé-mute VOD et fallback anti-pub VaFT.

> Projet indépendant, sans affiliation avec Twitch Interactive, Inc.

![Splash Twouich](images/splash-twouich.jpg)

![Accueil Twouich](images/accueil-twouich.jpg)

## Fonctionnalités

- **SSAI local** : retrait `stitched-ad` / `Amazon` / `CUE-OUT` avant lecture ExoPlayer (`PlaylistSanitizer`, `AdBlockDataSource`)
- **VOD dé-mutée** `v1.0.16` : `-unmuted` → `-muted` sur playlists `cloudfront` (son d'origine, issu de `TwVodNoAdsJCed`)
- **Fallback VaFT** `v1.0.16` : si `stitched-ad` survit au stripping (nouveau format), tentative flux propre `GQL PlaybackAccessToken embed` → `usher v2` → variante (5s timeout, repli stripping) (`VaftFallback`, dormant tant que `lastCut>0`)
- **Build reproductible** : ZIP canonisé (horodatage + ordre), `SELFTEST 31/31`, `check-release.sh` 4/4

## Nouveautés v1.0.31 — 11 décembre 2026

- **Une mauvaise clé ne peut plus publier.** `patch/build.sh` signe dans `work/build`, contrôle zipalign, les schémas v1+v2+v3 et `CERT_SHA256`, puis seulement ensuite remplace `dist/`. Une autre clé arrête le build (code 1) sans nouveau livrable ; l'APK déjà présent reste intact.
- **Le dossier de travail se nettoie.** `patch/clean-work.sh` simule par défaut et supprime sur `--apply` ; `dist/`, `keys/`, `tools/` et les APK amont sont protégés. Test 73/73.
- **`patch.py` est découpé.** Le CLI fait 127 lignes et appelle `patch/patchlib/` (`greffon`, `identite`, `telephone`, `controles`, `constants`, `common`). Le livrable garde ses octets.
- **`dist/` se vérifie d'un bloc.** `patch/check-dist.sh` relit la signature de chaque APK puis le compare à l'asset de sa release (4/4). Test hors ligne 27/27 ; le garde de signature est couvert par 37/37.

## Installation

Télécharger [`Twouich_v1.0.31.apk`](https://github.com/Endymi0n74/Twouich/releases/download/v1.0.31/Twouich_v1.0.31.apk) depuis la release publiée.

```bash
adb install -r Twouich_v1.0.31.apk
```



## Projet source et crédits

Twouich est basé sur le projet d'origine [S0undTV](https://github.com/S0und/S0undTV). Merci à ses auteurs et contributeurs pour le travail initial et les bibliothèques utilisées.

Ce dépôt redistribue les binaires patchés, les patchs associés et l'APK amont d'origine qui sert d'entrée de build (`patch/upstream/beta_144.apk`, nécessaire pour qu'un clone reconstruise à l'identique) ; il ne redistribue pas le code source original. Voir [`CREDITS.md`](CREDITS.md) pour les détails.



## Limites

Le filtrage dépend du format actuel des marqueurs publicitaires Twitch. Les VODs sub-only ne sont lues que si un jeton mémorisé côté app reste accepté par `usher` (comportement serveur, observé sur VOD sub-only). Le fallback VaFT ne s'active que si le stripping échoue et reste replié sur le stripping local en cas d'erreur réseau.
