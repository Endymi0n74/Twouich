# TwouichTV

[![CI](https://github.com/Endymi0n74/TwouichTV/actions/workflows/build.yml/badge.svg)](https://github.com/Endymi0n74/TwouichTV/actions/workflows/build.yml)
[![Latest release](https://img.shields.io/github/v/release/Endymi0n74/TwouichTV)](https://github.com/Endymi0n74/TwouichTV/releases/latest)

[🇫🇷 Français](README.md) · **🇬🇧 English**

Android TV client for Twitch, with local filtering of SSAI ad markers, VOD un-muting and VaFT anti-ad fallback.

TV-only app (Android TV and TV boxes): the phone version was removed in v1.0.34.

> Independent project, not affiliated with Twitch Interactive, Inc.

![TwouichTV splash](images/splash-twouich.jpg)

![TwouichTV home](images/accueil-twouich.jpg)

![TwouichTV accent color setting](images/reglage-accent-twouich.jpg)

*Accent color setting: the accent list, with "TwouichTV" checked by default.*

![TwouichTV update dialog](images/maj-dialogue.jpg)

*Update dialog: the new version offered by the app.*

![TwouichTV Android installer](images/maj-installeur.jpg)

*Android installer: the update confirmation under the TwouichTV name.*

## Features

- **Local SSAI**: removes `stitched-ad` / `Amazon` / `CUE-OUT` before ExoPlayer playback (`PlaylistSanitizer`, `AdBlockDataSource`)
- **Un-muted VOD** `v1.0.16`: `-unmuted` → `-muted` on `cloudfront` playlists (original audio, from `TwVodNoAdsJCed`)
- **VaFT fallback** `v1.0.16`: if `stitched-ad` survives stripping (new format), attempt clean stream `GQL PlaybackAccessToken embed` → `usher v2` → variant (5s timeout, fallback to stripping) (`VaftFallback`, dormant while `lastCut>0`)
- **Reproducible build**: canonicalized ZIP (timestamp + order), `SELFTEST 31/31`, `check-release.sh` 4/4

## What's new in v1.0.35 — December 27, 2026

- **The app now points to the new repository.** The `REPO` constant becomes `Endymi0n74/TwouichTV`: update URLs (`UpdateHelper`, `AutoUpdateService`), About page, What's new page, legal notice and privacy policy. The v1.0.34 APK still embedded the old `Endymi0n74/Twouich` URL, redirected by GitHub; it is no longer embedded.
- **Releases and tooling use the TwouichTV name.** The workflow titles releases `TwouichTV <VersionName>` and checks the served bytes on the new repository; `check-release.sh` checks the release title (`TwouichTV vX.Y.Z`); `BASELINE_URL`, `check-release.sh`, `check-dist.sh`, `sync-readme.py`, the `test_check_dist.sh` fixture and the build message cite `Endymi0n74/TwouichTV`.
- **Documentation.** README (credits, badges, links), `AGENTS.md` section 8 (release title), `memory.md`, `JOURNAL.md`.
- **Repository guard.** `test_apk.py` checks that the embedded pages (About, What's new, legal notice, privacy policy) and the update URL cite `Endymi0n74/TwouichTV`, and that no `Endymi0n74/Twouich/` trace remains in the APK (31 checks instead of 29).
- **What does not change.** The `com.s0und.s0undtv` package, the signing certificate, the `Twouich_v1.0.35.apk` file name and the TV engine: the update from v1.0.34 installs over it, Twitch session kept.
- **Tests**: build **107 checks OK** (31 brand assets + 1 red sweep); `test_apk.py` 31 OK (`ALLOW_UPDATE_JSON_LAG=1`); `test_brand.py` OK; `sync-readme.py --check` OK; `run_tests.py --check` (23 entries); CI `--scope ci` 17/17; `check-secrets.py` 0 secret. **Checked on Freebox Pop on 27/12**: installed over v1.0.34 (Twitch session kept), installed bytes = deliverable, self-test 31/31 at launch, About page and privacy policy link to `TwouichTV` — `DEVICE-JOURNAL.md` section 8.33.

## Installation

Download [`Twouich_v1.0.35.apk`](https://github.com/Endymi0n74/TwouichTV/releases/download/v1.0.35/Twouich_v1.0.35.apk) from the published release.

```bash
adb install -r Twouich_v1.0.35.apk
```



## Source project and credits

TwouichTV is based on the original [S0undTV](https://github.com/S0und/S0undTV) project. Thanks to its authors and contributors for the initial work and the libraries used.

This repository redistributes the patched binaries, the associated patches and the original upstream APK used as the build input (`patch/upstream/beta_144.apk`, required for a clone to rebuild byte-identical output); it does not redistribute the original source code. See [`CREDITS.md`](CREDITS.md) for details.



## Limitations

Filtering depends on the current format of Twitch ad markers. Sub-only VODs are only played if a token cached on the app side is still accepted by `usher` (server behaviour, observed on sub-only VODs). The VaFT fallback only kicks in when stripping fails, and falls back to local stripping on network errors.
