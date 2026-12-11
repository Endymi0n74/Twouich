# Twouich

[![CI](https://github.com/Endymi0n74/Twouich/actions/workflows/build.yml/badge.svg)](https://github.com/Endymi0n74/Twouich/actions/workflows/build.yml)
[![Latest release](https://img.shields.io/github/v/release/Endymi0n74/Twouich)](https://github.com/Endymi0n74/Twouich/releases/latest)

[🇫🇷 Français](README.md) · **🇬🇧 English**

Android TV client for Twitch, with local filtering of SSAI ad markers, VOD un-muting and VaFT anti-ad fallback.

> Independent project, not affiliated with Twitch Interactive, Inc.

![Twouich splash](images/splash-twouich.jpg)

![Twouich home](images/accueil-twouich.jpg)

## Features

- **Local SSAI**: removes `stitched-ad` / `Amazon` / `CUE-OUT` before ExoPlayer playback (`PlaylistSanitizer`, `AdBlockDataSource`)
- **Un-muted VOD** `v1.0.16`: `-unmuted` → `-muted` on `cloudfront` playlists (original audio, from `TwVodNoAdsJCed`)
- **VaFT fallback** `v1.0.16`: if `stitched-ad` survives stripping (new format), attempt clean stream `GQL PlaybackAccessToken embed` → `usher v2` → variant (5s timeout, fallback to stripping) (`VaftFallback`, dormant while `lastCut>0`)
- **Reproducible build**: canonicalized ZIP (timestamp + order), `SELFTEST 31/31`, `check-release.sh` 4/4

## What's new in v1.0.31 — December 11, 2026

- **A wrong key can no longer publish.** `patch/build.sh` signs in `work/build`, checks zipalign, the v1+v2+v3 schemes and `CERT_SHA256`, and only then replaces `dist/`. Another key stops the build (code 1) with no new deliverable; the APK already present stays intact.
- **The work folder can be cleaned.** `patch/clean-work.sh` simulates by default and deletes on `--apply`; `dist/`, `keys/`, `tools/` and the upstream APKs are protected. Test 73/73.
- **`patch.py` is split.** The CLI is 127 lines and calls `patch/patchlib/` (`greffon`, `identite`, `telephone`, `controles`, `constants`, `common`). The deliverable keeps its bytes.
- **`dist/` is checked in one go.** `patch/check-dist.sh` re-reads each APK signature then compares it with the asset of its release (4/4). The offline test is 27/27; the signature guard is covered by 37/37.

## Installation

Download [`Twouich_v1.0.31.apk`](https://github.com/Endymi0n74/Twouich/releases/download/v1.0.31/Twouich_v1.0.31.apk) from the published release.

```bash
adb install -r Twouich_v1.0.31.apk
```



## Source project and credits

Twouich is based on the original [S0undTV](https://github.com/S0und/S0undTV) project. Thanks to its authors and contributors for the initial work and the libraries used.

This repository redistributes the patched binaries, the associated patches and the original upstream APK used as the build input (`patch/upstream/beta_144.apk`, required for a clone to rebuild byte-identical output); it does not redistribute the original source code. See [`CREDITS.md`](CREDITS.md) for details.



## Limitations

Filtering depends on the current format of Twitch ad markers. Sub-only VODs are only played if a token cached on the app side is still accepted by `usher` (server behaviour, observed on sub-only VODs). The VaFT fallback only kicks in when stripping fails, and falls back to local stripping on network errors.
