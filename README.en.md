# TwouichTV

[![CI](https://github.com/Endymi0n74/TwouichTV/actions/workflows/build.yml/badge.svg)](https://github.com/Endymi0n74/TwouichTV/actions/workflows/build.yml)
[![Latest release](https://img.shields.io/github/v/release/Endymi0n74/TwouichTV)](https://github.com/Endymi0n74/TwouichTV/releases/latest)

[🇫🇷 Français](README.md) · **🇬🇧 English**

Android TV client for Twitch, with local filtering of SSAI ad markers, VOD un-muting and VaFT anti-ad fallback.

TV-only app (Android TV and TV boxes): the phone version was removed in v1.0.34.

> Independent project, not affiliated with Twitch Interactive, Inc.

![TwouichTV splash](images/splash-twouich.jpg)

![TwouichTV home](images/accueil-twouich.jpg)

## Features

- **Local SSAI**: removes `stitched-ad` / `Amazon` / `CUE-OUT` before ExoPlayer playback (`PlaylistSanitizer`, `AdBlockDataSource`)
- **Un-muted VOD** `v1.0.16`: `-unmuted` → `-muted` on `cloudfront` playlists (original audio, from `TwVodNoAdsJCed`)
- **VaFT fallback** `v1.0.16`: if `stitched-ad` survives stripping (new format), attempt clean stream `GQL PlaybackAccessToken embed` → `usher v2` → variant (5s timeout, fallback to stripping) (`VaftFallback`, dormant while `lastCut>0`)
- **Reproducible build**: canonicalized ZIP (timestamp + order), `SELFTEST 31/31`, `check-release.sh` 4/4

## What's new in v1.0.34 — December 27, 2026

- **The phone version is removed.** Deleted: `patch/patchlib/telephone.py` (2,557 lines) and `mobile_ui.py` (1,090 lines), the `com/twouich/phone/` smali package (7 files: shell, cards, chat, emotes, rewards), `PlayerKeepAlive.smali` and `TapClick.smali`, the `patch/res/` and `patch/res-tv/` resources (phone layouts), `PARITE-CHAT.md` and the `test_phone_shell.py` / `check_phone_geometry.py` tests. The pipeline keeps TV only: ad-block graft, reader channel capture (`twouichSetChannel`, onCreate + x3) which arms the VaFT anti-ad fallback, identity, neutralised telemetry, foreground services, self-test, update, version, checks.
- **Foreground services: only the two TV ones remain.** `AutoUpdateService` (dataSync) and `NotificationService` (specialUse); the `FOREGROUND_SERVICE_MEDIA_PLAYBACK` permission, `PlayerKeepAlive` and `supportsPictureInPicture` are gone from the manifest.
- **The app is now called TwouichTV.** Name under the icon (`app_name`), manifest label, notification summary, accent list, About page, What's new page (`TwouichTV v1.0.34 (2026.12.27)`), legal pages and privacy policy; visuals re-emitted by `make_brand.py` with the `TWOUICHTV` wordmark.
- **What does not change.** The `com.s0und.s0undtv` package, the signing certificate, the `Endymi0n74/TwouichTV` repository and the `Twouich_v1.0.34.apk` file name: the update from v1.0.33 installs over it, Twitch session kept.
- **Removal guard rails.** `controles.check_no_phone()` rejects any return of the `com/twouich/phone` package, of `PlayerKeepAlive`/`TapClick`, of the `twouich_phone*` markers in `res/` and of PiP/keep-alive leftovers in the manifest; `test_smali_branches.py` checks the removed modules and smali are absent; `test_apk.py` checks the deliverable's dex, resources, layouts and manifest.
- **Tests**: build **107 checks OK** (31 brand assets + 1 red sweep); `test_smali_branches.py` 32/32; `test_apk.py` 29 OK (`ALLOW_UPDATE_JSON_LAG=1`); `test_brand.py` OK; `sync-readme.py --check` OK; `run_tests.py --check` (23 entries); CI `--scope ci` 17/17; `check-secrets.py` 0 secret. **Checked on Freebox Pop on 27/12**: self-test 31/31 at launch, TV interface and TwouichTV pages, two real streams with no read error (297 playlists, no ad served) — `DEVICE-JOURNAL.md` section 8.32.

## Installation

Download [`Twouich_v1.0.34.apk`](https://github.com/Endymi0n74/TwouichTV/releases/download/v1.0.34/Twouich_v1.0.34.apk) from the published release.

```bash
adb install -r Twouich_v1.0.34.apk
```



## Source project and credits

TwouichTV is based on the original [S0undTV](https://github.com/S0und/S0undTV) project. Thanks to its authors and contributors for the initial work and the libraries used.

This repository redistributes the patched binaries, the associated patches and the original upstream APK used as the build input (`patch/upstream/beta_144.apk`, required for a clone to rebuild byte-identical output); it does not redistribute the original source code. See [`CREDITS.md`](CREDITS.md) for details.



## Limitations

Filtering depends on the current format of Twitch ad markers. Sub-only VODs are only played if a token cached on the app side is still accepted by `usher` (server behaviour, observed on sub-only VODs). The VaFT fallback only kicks in when stripping fails, and falls back to local stripping on network errors.
