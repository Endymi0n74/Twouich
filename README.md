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

## Nouveautés v1.0.29 — 9 novembre 2026

- **Vidéo portrait revenue au 16:9 pleine largeur.** L'essai « au moins la moitié de l'écran » (minimum de 1 356 px avec `resize_mode="zoom"`) agrandissait l'image ~2× et recadrait la moitié des côtés : rendu cassé. Le minimum et le zoom sont retirés ; la vidéo reprend la hauteur calculée depuis la largeur, image entière, sans bandes ni recadrage. Mesure sur le Poco : `ExoPlayer [0,130][1220,816]` = 686 px, chat `[0,842][1220,2452]`, Options `[1057,2478][1213,2634]`.
- **PiP masqué par défaut**, toujours accessible par le bouton Options (`⋮`) ; un second appui le masque à nouveau. Vérifié sur l'appareil : absent du dump par défaut, visible après Options.
- **Lecture maintenue écran éteint et au retour au bureau.** Le garde `onStop()` ne démonte plus les lecteurs quand l'activité ne se termine pas et ne change pas de configuration (`if-eqz` sur `isFinishing` puis `isChangingConfigurations`). Mesures : HOME → journal `lecture maintenue (ecran eteint ou bureau)`, `state=PLAYING`, service `PlayerKeepAlive` au premier plan `mediaPlayback`, aucun `setStreamEndDone` ; écran éteint → `AudioTrack state:started`, playlist filtrée toutes les 2 s.
- **Tests** : `test_smali_branches.py` **90/90**, `check_phone_geometry.py` OK, `test_apk.py` → **livrable conforme**. Mode TV intact.

## Installation

Télécharger [`Twouich_v1.0.29.apk`](https://github.com/Endymi0n74/Twouich/releases/download/v1.0.29/Twouich_v1.0.29.apk) depuis la release publiée.

```bash
adb install -r Twouich_v1.0.29.apk
```



## Projet source et crédits

Twouich est basé sur le projet d'origine [S0undTV](https://github.com/S0und/S0undTV). Merci à ses auteurs et contributeurs pour le travail initial et les bibliothèques utilisées.

Ce dépôt redistribue les binaires patchés, les patchs associés et l'APK amont d'origine qui sert d'entrée de build (`patch/upstream/beta_144.apk`, nécessaire pour qu'un clone reconstruise à l'identique) ; il ne redistribue pas le code source original. Voir [`CREDITS.md`](CREDITS.md) pour les détails.



## Limites

Le filtrage dépend du format actuel des marqueurs publicitaires Twitch. Les VODs sub-only ne sont lues que si un jeton mémorisé côté app reste accepté par `usher` (comportement serveur, observé sur VOD sub-only). Le fallback VaFT ne s'active que si le stripping échoue et reste replié sur le stripping local en cas d'erreur réseau.
