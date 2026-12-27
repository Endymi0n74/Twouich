# TwouichTV

[![CI](https://github.com/Endymi0n74/TwouichTV/actions/workflows/build.yml/badge.svg)](https://github.com/Endymi0n74/TwouichTV/actions/workflows/build.yml)
[![Dernière release](https://img.shields.io/github/v/release/Endymi0n74/TwouichTV)](https://github.com/Endymi0n74/TwouichTV/releases/latest)

**🇫🇷 Français** · [🇬🇧 English](README.en.md)

Client Android TV pour Twitch, avec filtrage local des marqueurs publicitaires SSAI, dé-mute VOD et fallback anti-pub VaFT.

Application TV uniquement (Android TV et boîtiers TV) : la version téléphone a été retirée en v1.0.34.

> Projet indépendant, sans affiliation avec Twitch Interactive, Inc.

![Splash TwouichTV](images/splash-twouich.jpg)

![Accueil TwouichTV](images/accueil-twouich.jpg)

![Réglage d'accent TwouichTV](images/reglage-accent-twouich.jpg)

*Réglage d'accent : la liste des accents, « TwouichTV » coché par défaut.*

![Dialogue de mise à jour TwouichTV](images/maj-dialogue.jpg)

*Dialogue de mise à jour : la nouvelle version proposée par l'app.*

![Installeur Android TwouichTV](images/maj-installeur.jpg)

*Installeur Android : la confirmation de mise à jour au nom de TwouichTV.*

## Fonctionnalités

- **SSAI local** : retrait `stitched-ad` / `Amazon` / `CUE-OUT` avant lecture ExoPlayer (`PlaylistSanitizer`, `AdBlockDataSource`)
- **VOD dé-mutée** `v1.0.16` : `-unmuted` → `-muted` sur playlists `cloudfront` (son d'origine, issu de `TwVodNoAdsJCed`)
- **Fallback VaFT** `v1.0.16` : si `stitched-ad` survit au stripping (nouveau format), tentative flux propre `GQL PlaybackAccessToken embed` → `usher v2` → variante (5s timeout, repli stripping) (`VaftFallback`, dormant tant que `lastCut>0`)
- **Build reproductible** : ZIP canonisé (horodatage + ordre), `SELFTEST 31/31`, `check-release.sh` 4/4

## Nouveautés v1.0.35 — 27 décembre 2026

- **L'application cite le nouveau dépôt.** La constante `REPO` passe à `Endymi0n74/TwouichTV` : URL de mise à jour (`UpdateHelper`, `AutoUpdateService`), page À propos, page Nouveautés, mentions légales et politique de confidentialité. L'APK v1.0.34 gardait l'ancienne URL `Endymi0n74/Twouich`, redirigée par GitHub ; elle n'est plus embarquée.
- **Releases et outillage au nom TwouichTV.** Le workflow titre les releases `TwouichTV <VersionName>` et contrôle les octets servis sur le nouveau dépôt ; `check-release.sh` vérifie le titre de la release (`TwouichTV vX.Y.Z`) ; `BASELINE_URL`, `check-release.sh`, `check-dist.sh`, `sync-readme.py`, la fixture `test_check_dist.sh` et le message de build citent `Endymi0n74/TwouichTV`.
- **Documentation.** README (crédits, badges, liens), `AGENTS.md` § 8 (titre de release), `memory.md`, `JOURNAL.md`.
- **Garde-fou du dépôt.** `test_apk.py` vérifie que les pages embarquées (À propos, Nouveautés, mentions légales, confidentialité) et l'URL de mise à jour citent `Endymi0n74/TwouichTV`, et qu'aucune trace de `Endymi0n74/Twouich/` ne subsiste dans l'APK (31 contrôles au lieu de 29).
- **Ce qui ne change pas.** Le paquet `com.s0und.s0undtv`, le certificat de signature, le nom de fichier `Twouich_v1.0.35.apk` et le moteur TV : la mise à jour depuis la v1.0.34 s'installe par-dessus, session Twitch conservée.
- **Tests** : build **107 contrôles OK** (31 assets de marque + 1 balayage du rouge) ; `test_apk.py` 31 ✅ (`ALLOW_UPDATE_JSON_LAG=1`) ; `test_brand.py` ✅ ; `sync-readme.py --check` ✅ ; `run_tests.py --check` (23 entrées) ; CI `--scope ci` 17/17 ; `check-secrets.py` 0 secret. **Vérifiée sur Freebox Pop le 27/12** : installée par-dessus la v1.0.34 (session Twitch conservée), octets installés = livrable, self-test 31/31 au lancement, page À propos et confidentialité au lien `TwouichTV` — `DEVICE-JOURNAL.md` § 8.33.

## Installation

Télécharger [`Twouich_v1.0.35.apk`](https://github.com/Endymi0n74/TwouichTV/releases/download/v1.0.35/Twouich_v1.0.35.apk) depuis la release publiée.

```bash
adb install -r Twouich_v1.0.35.apk
```



## Projet source et crédits

TwouichTV est basé sur le projet d'origine [S0undTV](https://github.com/S0und/S0undTV). Merci à ses auteurs et contributeurs pour le travail initial et les bibliothèques utilisées.

Ce dépôt redistribue les binaires patchés, les patchs associés et l'APK amont d'origine qui sert d'entrée de build (`patch/upstream/beta_144.apk`, nécessaire pour qu'un clone reconstruise à l'identique) ; il ne redistribue pas le code source original. Voir [`CREDITS.md`](CREDITS.md) pour les détails.



## Limites

Le filtrage dépend du format actuel des marqueurs publicitaires Twitch. Les VODs sub-only ne sont lues que si un jeton mémorisé côté app reste accepté par `usher` (comportement serveur, observé sur VOD sub-only). Le fallback VaFT ne s'active que si le stripping échoue et reste replié sur le stripping local en cas d'erreur réseau.
