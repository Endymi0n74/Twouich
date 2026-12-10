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

## Nouveautés v1.0.30 — 10 décembre 2026

- **Une seule liste de tests.** `patch/tests/tests.txt` remplace les copies dispersées dans la CI, le job radar, `test_script_paths.py` et `AGENTS.md`. `run_tests.py --check` refuse un test orphelin et tout workflow qui nommerait un test en direct ; `test_run_tests_check.py` prouve que ce garde échoue puis repasse. La CI joue 14 tests, sans appareil ni signature.
- **La reproductibilité se vérifie en une commande.** `patch/check-reproducible.sh` copie le livrable, reconstruit, compare les octets et relit zipalign + signatures v1/v2/v3 ; un build non signé est refusé. Le build nettoie aussi le `.idsig` laissé par uber-apk-signer.
- **Le self-test n'est plus compté comme une pub.** L'analyseur et le compteur live excluent la fixture `623 -> 328 … 3` par horodatage et PID — le décalage mesuré est de 1 ms. `test_analyzer.sh` couvre les cas (20/20) ; le run de 180 s rend `0 playlist / 0 retrait / 0 erreur` et `❓ AUCUNE playlist nettoyée`. Les deux pièges (self-test, verrou sécurisé) sont documentés dans `TEST-DEVICE.md`.
- **Ménage des scripts.** `patch/device-ui.sh` et `patch/normalize_apk.py` perdent leur code mort ; les tests suivent la liste unique. Aucun changement du lecteur, de l'anti-pub, de l'interface TV ou téléphone.

## Installation

Télécharger [`Twouich_v1.0.30.apk`](https://github.com/Endymi0n74/Twouich/releases/download/v1.0.30/Twouich_v1.0.30.apk) depuis la release publiée.

```bash
adb install -r Twouich_v1.0.30.apk
```



## Projet source et crédits

Twouich est basé sur le projet d'origine [S0undTV](https://github.com/S0und/S0undTV). Merci à ses auteurs et contributeurs pour le travail initial et les bibliothèques utilisées.

Ce dépôt redistribue les binaires patchés, les patchs associés et l'APK amont d'origine qui sert d'entrée de build (`patch/upstream/beta_144.apk`, nécessaire pour qu'un clone reconstruise à l'identique) ; il ne redistribue pas le code source original. Voir [`CREDITS.md`](CREDITS.md) pour les détails.



## Limites

Le filtrage dépend du format actuel des marqueurs publicitaires Twitch. Les VODs sub-only ne sont lues que si un jeton mémorisé côté app reste accepté par `usher` (comportement serveur, observé sur VOD sub-only). Le fallback VaFT ne s'active que si le stripping échoue et reste replié sur le stripping local en cas d'erreur réseau.
