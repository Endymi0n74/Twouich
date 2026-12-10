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

## What's new in v1.0.30 — December 10, 2026

- **Maintenance release.** No app behaviour change: test tooling, reproducibility and documentation. APK: `Twouich_v1.0.30.apk` (SHA-256 in the release).
- **One test list.** `patch/tests/tests.txt` replaces the copies scattered across CI, the radar job, `test_script_paths.py` and `AGENTS.md`. `run_tests.py --check` rejects an orphan test and any workflow that names a test directly; `test_run_tests_check.py` proves the guard fails then passes. CI runs 14 tests, without a device or signing.
- **Reproducibility in one command.** `patch/check-reproducible.sh` copies the deliverable, rebuilds it, compares the bytes and checks zipalign + v1/v2/v3 signatures; an unsigned build is refused. The build also removes the `.idsig` left by uber-apk-signer.
- **The self-test is no longer counted as an ad.** The analyzer and the live counter exclude the `623 -> 328 … 3` fixture by timestamp and PID — the measured drift is 1 ms. `test_analyzer.sh` covers the cases (20/20); the 180 s run gives `0 playlist / 0 removal / 0 error` and `❓ NO playlist cleaned`. The two traps (self-test, secure lock) are documented in `TEST-DEVICE.md`.
- **Script cleanup.** `patch/device-ui.sh` and `patch/normalize_apk.py` lose dead code; the tests follow the single list. TV and phone playback are unchanged.

## Installation

Download [`Twouich_v1.0.30.apk`](https://github.com/Endymi0n74/Twouich/releases/download/v1.0.30/Twouich_v1.0.30.apk) from the published release.

```bash
adb install -r Twouich_v1.0.30.apk
```



## Source project and credits

Twouich is based on the original [S0undTV](https://github.com/S0und/S0undTV) project. Thanks to its authors and contributors for the initial work and the libraries used.

This repository redistributes the patched binaries, the associated patches and the original upstream APK used as the build input (`patch/upstream/beta_144.apk`, required for a clone to rebuild byte-identical output); it does not redistribute the original source code. See [`CREDITS.md`](CREDITS.md) for details.



## Limitations

Filtering depends on the current format of Twitch ad markers. Sub-only VODs are only played if a token cached on the app side is still accepted by `usher` (server behaviour, observed on sub-only VODs). The VaFT fallback only kicks in when stripping fails, and falls back to local stripping on network errors.
