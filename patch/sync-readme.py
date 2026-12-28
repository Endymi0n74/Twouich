#!/usr/bin/env python3
# ═══════════════════════════════════════════════════════════════════════
# sync-readme.py — les README suivent-ils le CHANGELOG ?
# ═══════════════════════════════════════════════════════════════════════
# Trois dérives se sont déjà produites : une section de version absente du
# README alors que la release était publiée, des liens d'installation
# restés sur l'APK précédent, et — pire — le miroir anglais README.en.md
# resté trois releases de retard sans que rien ne crie (le script ne
# lisait que le README français). Ce script fait tenir le tout sous
# six règles :
#
#   1. le bloc « Télécharger/Download … / adb install -r … » de CHAQUE
#      README (FR et EN) pointe l'APK de la version la PLUS RÉCENTE du
#      CHANGELOG. La forme suit la publication : si cette version est
#      dans update.json (release en ligne), le bloc est un lien vers
#      l'asset du tag ; sinon (version locale, non publiée) le bloc
#      décrit un build local SANS URL de release — l'URL n'apparaît que
#      pour une version réellement publiée ;
#   2. chaque entrée « ## vX.Y.Z » du CHANGELOG a sa section dans le
#      README FR, SAUF si le README n'en contient plus aucune (opt-out :
#      une édition qui retire toutes les sections désactive cette règle —
#      le script ne les réimpose pas) ;
#   3. la section qui décrit la version la plus récente — « ## Nouveautés
#      v… » côté FR, « ## What's new in v… » côté EN — est possédée par
#      le script : régénérée depuis l'entrée CHANGELOG correspondante.
#      Côté français, les puces sont recopiées verbatim ; côté anglais, le
#      script ne traduit pas : la prose est déclarée une fois par release
#      dans WHATS_NEW_EN ci-dessous, et --check refuse un miroir en
#      retard, en dérive, ou sans traduction déclarée.
#   4. CHAQUE README porte UNE SEULE version : la plus récente du
#      CHANGELOG, partout — ligne d'installation (« Télécharger … » /
#      « Download … » si publiée, « Version locale, non publiée … » /
#      « Local, unpublished build … » sinon), commande adb et section
#      « Nouveautés / What's new » portent exactement la même. Toute
#      occurrence résiduelle d'une autre version dans ces positions
#      possédées est un défaut (le miroir EN est resté trois releases en
#      v1.0.20 sans que rien ne crie).
#   5. rien d'autre n'est possédé : les sections historiques (prose,
#      images, reformulations) ne sont jamais réécrites — la v1.0.1 du
#      README contient par exemple une capture que le CHANGELOG n'a pas,
#      et les mentions v1.0.16 des « Fonctionnalités » sont légitimes.
#   6. chaque image locale citée en Markdown `![…](…)` ou en HTML
#      `<img src=…>` dans les deux README existe sur disque (chemin
#      relatif à la racine du dépôt) et README.md et README.en.md
#      citent la même liste d'images locales (même ordre ; images
#      distantes et `data:` ignorées).
#
# Mode `sync` (défaut)  : corrige les blocs de liens, insère les sections
#                         manquantes et régénère la section « Nouveautés »
#                         des deux README.
# Mode `--check`        : ne modifie rien, sort en 1 si un README dévie
#                         (utilisé par la CI).
#
# Publication : `update.json` (racine) fait foi. Après avoir poussé
# `update.json` avec la nouvelle version, RELANCER ce script : le bloc
# d'installation des deux README passe de la phrase « Version locale, non
# publiée » au lien de la release, puis commiter les README (sinon la CI
# échoue sur `--check`). Avant publication, aucune URL de release n'est
# écrite dans les README.
#
# Convention : une puce de CHANGELOG commençant par « version » (ex.
# « version de maintenance… ») est une note de projet, pas une
# fonctionnalité ; elle est quand même recopiée dans la section générée.
#
# Usage :  python patch/sync-readme.py [--check]
# Sortie : 0 si les deux README concordent avec le CHANGELOG, 1 si
#          décalage, bloc d'installation manquant/corrompu (réparable en
#          réinsérant le bloc), ou traduction EN manquante en mode sync
#          (échec bruyant, rien n'est écrit) ; 2 si erreur de lecture
#          (fichiers absents…).
# ═══════════════════════════════════════════════════════════════════════
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
README_PATH = ROOT / "README.md"
README_EN_PATH = ROOT / "README.en.md"
CHANGELOG_PATH = ROOT / "CHANGELOG-twouich.md"
UPDATE_JSON_PATH = ROOT / "update.json"
REPO = "Endymi0n74/TwouichTV"

# Version publiée (présente dans update.json) : lien vers l'asset de la release.
FR_LINK_SENTENCE = (
    "Télécharger [`{apk}`]({url}) depuis la release publiée."
)
EN_LINK_SENTENCE = "Download [`{apk}`]({url}) from the published release."
# Version locale absente de update.json : décrite comme telle, aucune URL de
# release (le lien mènerait à une 404 tant que la release n'existe pas).
FR_LOCAL_SENTENCE = (
    "Version locale, non publiée : `{apk}` n'est pas encore rattachée à une "
    "release (build local depuis le dépôt, voir `CHANGELOG-twouich.md`)."
)
EN_LOCAL_SENTENCE = (
    "Local, unpublished build: `{apk}` is not attached to a release yet "
    "(local build from the repository, see `CHANGELOG-twouich.md`)."
)
# Lignes possédées du bloc d'installation (forme publiée ou forme locale).
FR_LINK_RE = re.compile(r"^(Télécharger |Version locale, non publiée)")
EN_LINK_RE = re.compile(r"^(Download |Local, unpublished build)")

# Sections possessées : la première est le titre FR, la seconde le titre EN.
FR_SECTION_RE = re.compile(r"^## Nouveautés (v[0-9][\w.]*)")
EN_SECTION_RE = re.compile(r"^## What's new in (v[0-9][\w.]*)")

# Images Markdown en ligne : `![titre](cible)` ; la cible peut être entre
# chevrons (`<…>`) ou entre parenthèses, avec ou sans espaces.
IMAGE_RE = re.compile(r"!\[[^\]]*\]\(\s*(?:<([^>]+)>|([^)\s]+))")

# Images HTML : balise `<img …>` (casse indifférente) et son attribut `src`
# (guillemets doubles, simples, ou sans guillemets ; les autres attributs
# sont ignorés ; `data-src` n'est pas pris pour `src`). La balise accepte
# `>` à l'intérieur d'un attribut entre guillemets (ex. `alt="a > b"`).
HTML_IMG_RE = re.compile(
    r"""<img(?=[\s/>])(?:[^>"']|"[^"]*"|'[^']*')*>""", re.IGNORECASE
)
HTML_SRC_RE = re.compile(
    r"""(?<![\w-])src\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'=<>`]+))""", re.IGNORECASE
)

# Traduction anglaise de la section « Nouveautés », une entrée par release.
# Le script ne traduit pas : la prose est déclarée ICI une seule fois par
# version (au moment de la release), et le mode --check refuse un miroir
# anglais resté sans traduction — c'est le trou qui a laissé README.en.md
# glisser jusqu'en v1.0.20 pendant que le français avançait.
WHATS_NEW_EN: dict[str, list[str]] = {
    "v1.0.35": [
        "**The app now points to the new repository.** The `REPO` constant "
        "becomes `Endymi0n74/TwouichTV`: update URLs (`UpdateHelper`, "
        "`AutoUpdateService`), About page, What's new page, legal notice and "
        "privacy policy. The v1.0.34 APK still embedded the old "
        "`Endymi0n74/Twouich` URL, redirected by GitHub; it is no longer "
        "embedded.",
        "**Releases and tooling use the TwouichTV name.** The workflow titles "
        "releases `TwouichTV <VersionName>` and checks the served bytes on the "
        "new repository; `check-release.sh` checks the release title "
        "(`TwouichTV vX.Y.Z`); `BASELINE_URL`, `check-release.sh`, "
        "`check-dist.sh`, `sync-readme.py`, the `test_check_dist.sh` fixture "
        "and the build message cite `Endymi0n74/TwouichTV`.",
        "**Documentation.** README (credits, badges, links), `AGENTS.md` "
        "section 8 (release title), `memory.md`, `JOURNAL.md`.",
        "**Repository guard.** `test_apk.py` checks that the embedded pages "
        "(About, What's new, legal notice, privacy policy) and the update URL "
        "cite `Endymi0n74/TwouichTV`, and that no `Endymi0n74/Twouich/` trace "
        "remains in the APK (31 checks instead of 29).",
        "**What does not change.** The `com.s0und.s0undtv` package, the signing "
        "certificate, the `Twouich_v1.0.35.apk` file name and the TV engine: "
        "the update from v1.0.34 installs over it, Twitch session kept.",
        "**Tests**: build **107 checks OK** (31 brand assets + 1 red sweep); "
        "`test_apk.py` 31 OK (`ALLOW_UPDATE_JSON_LAG=1`); `test_brand.py` OK; "
        "`sync-readme.py --check` OK; `run_tests.py --check` (23 entries); CI "
        "`--scope ci` 17/17; `check-secrets.py` 0 secret. **Checked on Freebox "
        "Pop on 27/12**: installed over v1.0.34 (Twitch session kept), "
        "installed bytes = deliverable, self-test 31/31 at launch, About page "
        "and privacy policy link to `TwouichTV` — `DEVICE-JOURNAL.md` section "
        "8.33.",
    ],
    "v1.0.34": [
        "**The phone version is removed.** Deleted: `patch/patchlib/telephone.py` "
        "(2,557 lines) and `mobile_ui.py` (1,090 lines), the `com/twouich/phone/` "
        "smali package (7 files: shell, cards, chat, emotes, rewards), "
        "`PlayerKeepAlive.smali` and `TapClick.smali`, the `patch/res/` and "
        "`patch/res-tv/` resources (phone layouts), `PARITE-CHAT.md` and the "
        "`test_phone_shell.py` / `check_phone_geometry.py` tests. The pipeline "
        "keeps TV only: ad-block graft, reader channel capture (`twouichSetChannel`, onCreate + x3) which arms the VaFT anti-ad fallback, identity, neutralised telemetry, "
        "foreground services, self-test, update, version, checks.",
        "**Foreground services: only the two TV ones remain.** "
        "`AutoUpdateService` (dataSync) and `NotificationService` (specialUse); "
        "the `FOREGROUND_SERVICE_MEDIA_PLAYBACK` permission, `PlayerKeepAlive` "
        "and `supportsPictureInPicture` are gone from the manifest.",
        "**The app is now called TwouichTV.** Name under the icon (`app_name`), "
        "manifest label, notification summary, accent list, About page, What's "
        "new page (`TwouichTV v1.0.34 (2026.12.27)`), legal pages and privacy "
        "policy; visuals re-emitted by `make_brand.py` with the `TWOUICHTV` "
        "wordmark.",
        "**What does not change.** The `com.s0und.s0undtv` package, the signing "
        "certificate, the `Endymi0n74/TwouichTV` repository and the "
        "`Twouich_v1.0.34.apk` file name: the update from v1.0.33 installs over "
        "it, Twitch session kept.",
        "**Removal guard rails.** `controles.check_no_phone()` rejects any "
        "return of the `com/twouich/phone` package, of "
        "`PlayerKeepAlive`/`TapClick`, of the `twouich_phone*` markers in "
        "`res/` and of PiP/keep-alive leftovers in the manifest; "
        "`test_smali_branches.py` checks the removed modules and smali are "
        "absent; `test_apk.py` checks the deliverable's dex, resources, layouts "
        "and manifest.",
        "**Tests**: build **107 checks OK** (31 brand assets + 1 red sweep); "
        "`test_smali_branches.py` 32/32; `test_apk.py` 29 OK "
        "(`ALLOW_UPDATE_JSON_LAG=1`); `test_brand.py` OK; `sync-readme.py "
        "--check` OK; `run_tests.py --check` (23 entries); CI `--scope ci` "
        "17/17; `check-secrets.py` 0 secret. **Checked on Freebox Pop on 27/12**: "
        "self-test 31/31 at launch, TV interface and TwouichTV pages, two real "
        "streams with no read error (297 playlists, no ad served) — "
        "`DEVICE-JOURNAL.md` section 8.32.",
    ],
    "v1.0.33": [
        "**TV-to-phone chat parity, source in hand.** Full inventory of the "
        "decompiled upstream (settings in `res/xml/settings.xml` read by "
        "`PlayerActivity.e3()`, the `A6/*` engine, shortcuts `a1()` / "
        "`arrays.xml`) compared with the phone implementation, listed line "
        "by line in `PARITE-CHAT.md` (linked from `EVOLUTIONS.md` item 10) "
        "with the TV source and the phone source of every option. The "
        "upstream chat engine — coloured usernames (`A6/m.f()`), highlighted "
        "mentions (`A6/m.d()`) and long-press insertion (`PlayerActivity.D2()` "
        "through `A6/b`), mod/partner/sub/prime/turbo badges (`A6/m.d()`, "
        "`A6/h`, `pref_show_prime`), BTTV/FFZ/7TV emotes (`A6/c`, `A6/g`, "
        "`A6/m`), delay (`l2`), word/user/bot filters (`Z0()` -> `LA6/d`, "
        "`A6/h`, `A6/l`, `A6/d`), timestamps (`J0()`), GIFs/subs/prime/gifts "
        "(`O1()`), deleted messages (`F1()` -> `A6/b.O()`), recent messages "
        "(`A6/y`) — is shared and already runs on the phone; upstream slow "
        "mode (`A6/g.m`, regex `slow=(\\d+);`) has no storage or UI, and no "
        "autocomplete exists upstream: nothing was invented.",
        "**The Show/hide chat button works and Show chat on startup is "
        "honoured.** On phone, `PlayerActivity.V0()` goes through the phone "
        "toggle (`twouichPhoneChatToggleState()` -> `twouichChatApply()` / "
        "`twouichChatHidden`, `twouich/chat_hidden` preference); "
        "`twouichChatCollapse()` hides the chat and lets the video fill the "
        "screen while keeping the composer and Options button visible so "
        "the collapse can be undone; `twouichPhoneStackedLayout()` restores "
        "the stack. `pref_show_chat` (`e2`, read by `e3()`) is read by "
        "`twouichChatRestore()`: the chat starts hidden when the TV option "
        "is off, without erasing the remembered choice; the options grid is "
        "attached before collapsing. TV keeps its original `V0()` and "
        "`$H.v()`.",
        "**Phone chat background and opacity match the TV options.** "
        "`twouichPhoneChatTint()` applies `u2` and `K2`/`L2` like TV: "
        "`Black` -> `#FF000000`, `Grey` -> `k.d` drawable, `Default` -> "
        "`L2[0]` colour when opacity (0..100%) differs from 60%, and the "
        "phone skin `twouich_phone_chat_bg` (rounded #18181b corners) for "
        "`Default` + default opacity; it is called by the "
        "`twouichPhoneStackedLayout()` epilogue (rotation, keyboard, resume) "
        "and by the Fond du chat button. Two buttons added to the options "
        "grid, phone only (`twouichPhoneAttachChatControl`, 16th and 17th "
        "children, row 3 columns 2 and 3): Fond du chat (`twouich_chat_bg`, "
        "`ChatOptionClick` mode 0, `twouichPhoneCycleChatBackground()` -> TV "
        "`Q0()` + tint) and Opacite du chat (`twouich_chat_opacity`, mode 1, "
        "`twouichPhoneCycleChatOpacity()` -> TV `R0()` then "
        "`twouichPhoneChatTint()`); vector icons "
        "`twouich_ic_chat_bg.xml` and `twouich_ic_chat_opacity.xml`, source "
        "`ChatOptionClick.smali` (49 lines). The 11 opacity values and "
        "Default/Grey stay in Chat settings.",
        "**Emote panel: rotation no longer loses it.** In landscape, "
        "`twouichPhoneStackedLayout()` laid out the geometry without the "
        "panel, which stayed anchored at the bottom and covered the composer "
        "(measured on the Xiaomi: panel `[0,414][2712,1168]` over composer "
        "`[2041,995][2189,1132]`). `EmotePicker.reapply(Activity)` (new, "
        "`patch/smali/com/twouich/phone/EmotePicker.smali`, 1,990 lines) finds "
        "the panel again from the activity, exits when it is hidden "
        "(visibility != 0) or of unknown height (<= 0), then "
        "`syncWidth(Activity)` (new: composer width through "
        "`ALIGN_PARENT_RIGHT`, rule `0xb`, not `0x13`; then "
        "`adjustLayout`); `openPanel` also goes through `syncWidth`. The "
        "`twouichPhoneStackedLayout()` epilogue (after the keyboard margin) "
        "and `twouichChatCollapse()` call `reapply`: the panel stays open and "
        "sits above the composer in landscape, back in portrait, after a "
        "collapse or Show/hide chat. Verified on screen on the Xiaomi "
        "(portrait, simulated landscape `wm size 2712x1220`, back to portrait, "
        "collapse, Show/hide chat, Show chat on startup). TV is untouched "
        "(picker and calls on phone only).",
        "**Chat skin (Default + 60%): upstream painters no longer override "
        "it, helper polarities fixed.** Seen on screen on the Xiaomi: "
        "`(0,0,0)` background under the video instead of the "
        "`twouich_phone_chat_bg` skin (`#18181b`) while `u2=Default`, "
        "`K2=PERC_60` and the drawable resolves (`0x7f080202`). Causes "
        "measured with temporary logs then instrumentation: "
        "`PlayerActivity.H0()` (called by `L0()` at the end of `onCreate`) "
        "paints `E` with the TV colour `L2[0]` for `Default`; "
        "`PlayerActivity$H.w()` (`Default` branch) and `PlayerActivity$K.h()` "
        "(`:cond_0`) do the same later; and `twouichPhoneChatTint()`, made "
        "public and TV-guarded (`if-ge` on `smallestScreenWidthDp`, `0x258`), "
        "had two inverted tests — `if-nez v0, :tw_phone_tint_done` returned "
        "as soon as `E` existed (trace 'tint E null' on every call) and "
        "`if-nez v1, :tw_phone_tint_default` jumped as soon as `u2` existed "
        "(`Black`/`Grey` branches unreachable). Fixed: `if-eqz` on null `E` "
        "and on null `u2`; `# [Twouich] peau telephone du fond du chat — "
        "debut/fin` hooks at the end of `PlayerActivity$H.w()` (`Default` "
        "branch) and of `PlayerActivity$K.h()` after `setBackgroundColor`, "
        "calling `twouichPhoneChatTint()` (idempotent, `fail()` if the "
        "upstream pattern is missing); both internal calls become "
        "`invoke-virtual`. Then, after the audit report (same day): "
        "`twouichPhoneCycleChatOpacity()` calls `twouichPhoneChatTint()` "
        "again after `R0()` (the opacity cycle used to destroy the skin: back "
        "to 60% in `Default` left the TV veil `L2[0]`), and `write_player` "
        "also hooks `PlayerActivity.R0()` (Opacite du chat button, `a1()` "
        "pswitch_0; a single `return-void`) and `PlayerActivity.H0()` (startup "
        "theme, called by `L0()` at the end of `onCreate`; two `return-void`, "
        "`Default` branch -> `L2[0]` and other branch -> `k.d`) through "
        "`_hook_chat_tint_after_paints()`, with the same "
        "`# [Twouich] peau telephone du fond du chat` markers and inside the "
        "single writer of the player (`fail()` if the upstream pattern is "
        "missing, hooks stripped then re-inserted on every write; the same "
        "day's audit found the strip took only one block while `H0()` carries "
        "two — 2, then 3, then 4 calls on a reused tree — fixed with a loop "
        "removing all blocks and a two-pass behavioural test). The skin is "
        "thus restored after any opacity change (back to 60% in Default -> "
        "skin `#18181b`, not the TV veil) and at the initial theme. The TV "
        "guard is now checked in the compiled tree (`controles.py`: "
        "`invoke-direct ...->twouichTvInterface()Z`, `move-result v2`, "
        "`if-nez v2, :tw_phone_tint_done` as the first instruction of "
        "`twouichPhoneChatTint`, single "
        "`smallestScreenWidthDp` in `twouichTvInterface`, polarities, "
        "`R0()`/`H0()` hooks, calls of both buttons; 3 checks). Checked "
        "statically: build **303 checks OK**, `test_smali_branches.py` 97/97 "
        "then 98/98 "
        "(new check on the Opacity button call and the `R0()`/`H0()` hooks). "
        "**Confirmed on screen on the Xiaomi (QOGQ694DEE5PLBGI) on 27/12 "
        "around 10:27**, build `8ad072eb…` installed (`adb install -r` "
        "Success), `zacknani` live stream (`theburntpeanut` offline, toast "
        "'Selected stream is not online anymore!'): cold start (`am "
        "force-stop` then `s0undtv://stream` deep link) -> chat area "
        "`(24,24,27)` on 3,849 of the 4,880 samples of (0,960,1220,2560) and "
        "100% of (0,1000,1220,2000); Fond du chat button -> Grey "
        "`(79,78,79)`..., Black `(0,0,0)` 100%, Default -> skin `(24,24,27)` "
        "100%; Opacite du chat button -> 10 taps at `(0,0,0)` 100% (TV veil), "
        "11th tap (back to 60% in Default) -> skin `(24,24,27)` 100%; "
        "simulated rotation `wm size 2712x1220` -> right half (chat) mostly "
        "`(24,24,27)`, back with `wm size reset` -> skin `(24,24,27)` 100%; "
        "0 `FATAL EXCEPTION`, embedded self-test 31/31 at launch. The build "
        "is also installed on BlueStacks (`adb install -r` Success, 0 `FATAL "
        "EXCEPTION` at launch). Details: `DEVICE-JOURNAL.md` section 8.31. "
        "**Second cleanup pass (same day, build `20321428…`)**: "
        "`twouichPhoneChatTint()` now starts with the `twouichTvInterface()` "
        "guard — no `getResources()`/`getConfiguration()` read before it, on "
        "TV or on phone (the template carries the one-line directive "
        "`# twouich-garde-tv:tw_phone_tint_done`, replaced by the "
        "`twouichTvInterface()` call + `if-nez v2` by `use_tv_interface_guard()` "
        "in `write_player`; a directive without a label fails, and the build "
        "invariant counts the remaining dp thresholds); the strip/re-insert pattern of the markers now lives "
        "in one place only, `strip_tint_hooks()` (loop over all blocks, "
        "`fail()` if a call remains outside a marker) and `tint_hook()`, "
        "shared by `R0()`/`H0()` and `$H.w()`/`$K.h()`; `controles.py` checks "
        "the guard is the first compiled instruction of the method, "
        "`test_smali_branches.py` is now 98/98 (new check on the directive, the "
        "rewrite — including the refusal of a directive without a label — and "
        "the helpers, two passes R0 1/1, H0 2/2). Single audit: the sentinel "
        "with dead lines was replaced by the one-line directive, `fail()` on a "
        "malformed directive, invariant message giving the dp threshold count; "
        "rebuild on a fresh tree -> identical compiled smali, unchanged SHA. **Checked again "
        "on screen on the Xiaomi on 27/12 around 10:39** with this build "
        "(`adb install -r` Success, self-test 31/31): cold start "
        "(`s0undtv://stream` deep link, `zacknani` live) -> chat area "
        "`(24,24,27)` on 4,270 of the 4,880 samples of (0,960,1220,2560) and "
        "100% of (0,1000,1220,2000); Fond du chat -> Grey `(79,78,79)`..., "
        "Black `(0,0,0)` 100%, Default -> skin `(24,24,27)` 100%; Opacite du "
        "chat -> taps 1 to 10 at `(0,0,0)` 100% (TV veil), 11th tap (back to 60% "
        "in Default) -> skin `(24,24,27)` 100%; 0 `FATAL EXCEPTION`.",
        "**Non-applicable gaps documented, not stubbed.** Default chat "
        "height/width/position (`pref_chat_size2`, `pref_chat_width`, "
        "`pref_chat_position`) and the Modify Chat button (TV overlay D-pad "
        "editor, no effect on the stacked layout), input box vertical "
        "position and open keyboard (`pref_chat_input_box_position`, "
        "`pref_chat_open_keyboard`: fixed bottom composer, keyboard on field "
        "tap), TV side-by-side, swap chat and multiview (TV multi-stream "
        "features): reasons and sources in `PARITE-CHAT.md` and "
        "`EVOLUTIONS.md` item 10. Channel points balance, bonus and streak "
        "remain blocked by the Twitch token refused with HTTP 401 "
        "(`EVOLUTIONS.md` item 9); no fake behaviour.",
        "**TV mode intact and guards kept.** Additions live in "
        "`patch/patchlib/constants.py` (1,601 lines, `CHAT_METHODS`, "
        "`PHONE_CHAT_GATE`, `PHONE_CHAT_FADE_GUARD`) and "
        "`patch/patchlib/telephone.py` (2,557 lines, `twouichPhoneChatTint`, "
        "`tint_hook`, `strip_tint_hooks`, "
        "`_hook_chat_tint_after_paints`, `twouichPhoneAttachChatControl`, "
        "upstream theme hooks and opacity-cycle hooks), with the existing "
        "`twouichTvInterface()` / dp threshold guards and buttons created at "
        "runtime on phone only; TV layouts and resources unchanged. "
        "`controles.py` (863 lines) carries the parity checks, including the "
        "`PlayerActivity$H.w`, `PlayerActivity$K.h`, `R0()` and `H0()` hooks, "
        "and the compiled-tree checks for the TV guard and the "
        "`twouichPhoneChatTint` polarities. Since 27/12/2026 `verify()` (38 "
        "lines) chains 21 named `check_*` controls, served by the helpers "
        "`_read`, `_method_body`, `_stacked_layout` and `_needle_targets`; "
        "`_check_registre()` refuses a `check_*` not called by `verify()` at "
        "build time (evolution 5; same 303 build checks, same APK SHA).",
        "**Phone chat tests**: `test_smali_branches.py` 98/98; "
        "`test_apk.py` 89 OK (`ALLOW_UPDATE_JSON_LAG=1`); build **303 checks "
        "OK**; `test_phone_shell.py` 79 OK; `test_sync_readme.py` 29 OK; "
        "`run_tests.py --check` (25 entries); CI 19/19; `check-secrets.py` "
        "0 secret; 0 `FATAL EXCEPTION` at launch on the BlueStacks emulator "
        "(build `20321428…` installed, `adb install -r` Success). "
        "`ChatOptionClick.smali` 49 lines. Walkthrough measured on the phone "
        "(Xiaomi, Android 16, 1220x2712, 27/12 screen passes: 10:27 on "
        "`8ad072eb…` with panel rotation; 10:39 on `20321428…`: cold start, "
        "Grey/Black/Default cycle, opacity cycle back to 60% in Default; "
        "embedded self-test 31/31 at launch): "
        "`DEVICE-JOURNAL.md` section 8.31.",
    ],
    "v1.0.32": [
        "**The phone shell now follows Twitch mobile.** The phone home screen "
        "uses Twitch's visual language: opaque #0E0E10 background, flat 56 dp "
        "bottom tab bar (#2F2F35 hairline, no rounded corners or elevation), "
        "active tab in light purple #BF94FF, inactive tabs in grey #ADADB8, "
        "labels \"Accueil / Parcourir / Réglages\". The Leanback title goes "
        "from 371 px to 247 px high: only `lb_browse_padding_top` (27 -> 8 dp, "
        "i.e. -124 px = 2 x 19 dp at 520 dpi) accounts for that drop, because "
        "the `Widget.Leanback.TitleView` style uses it for both top and bottom "
        "padding; `lb_browse_title_text_size` goes from 30 to 20 sp and the "
        "search orb starts 16 dp from the left edge (x = 52 px instead of "
        "114). `lb_browse_padding_bottom` (48 -> 12 dp) and the side margins "
        "`lb_browse_padding_start/end` (35/56 -> 16/16 dp) do not change the "
        "title height: `lb_browse_padding_bottom` widens the bottom margin "
        "of the rows container (`Widget.Leanback.Rows`) and "
        "`lb_browse_padding_start/end` tighten the side margins of the home "
        "screen and Search rows and grids (`HorizontalGridView`, "
        "`GridItems`, `Headers`).",
        "**Content no longer sits under the system bars.** Android 15+ enforces "
        "edge-to-edge drawing: `fitsSystemWindows` on the root gives the usable "
        "area back to the content. Measured on the Xiaomi (Android 16, "
        "1220x2712): home [0,130][1220,2458], tab bar [0,2478][1220,2660], "
        "above the status bar (130 px) and the gesture bar (52 px).",
        "**The Search page is usable in portrait.** `SearchActivity` reused "
        "the TV layouts: on a 375 dp-wide phone, the search field (600 dp, "
        "preceded by 56 + 52 + 70 dp) ran off screen from x = 197 dp, the bar "
        "sat under the status bar and the text was cut (\"Énoncez votre "
        "recherch\", 26/12 capture). On phone, the `lb_search_fragment.xml` "
        "root carries `fitsSystemWindows` (content under the status bar, "
        "results above the navigation bar), the `lb_search_bar.xml` orb sits "
        "16 dp from the edge, the field is full width (12 dp after the orb, "
        "16 dp on the right, text at 16 dp) and the first result row sits "
        "below the bar (its header starts 136 dp from the top of the "
        "screen: `lb_search_browse_rows_align_top` at 120 dp from the top "
        "of the frame, itself 40 dp down, anchors the header bottom; the "
        "bar ends at 127 dp; measured on the Xiaomi, 68 dp "
        "put it behind the bar and under the orb) instead of 147 dp. "
        "TV keeps both original layouts in "
        "`layout-television`, `layout-sw600dp` and `layout-sw540dp`, and "
        "147 dp in `values-sw600dp` and `values-sw540dp`; "
        "`test_phone_shell.py` goes to 79 OK.",
        "**The phone skin moves out of `telephone.py`.** New module "
        "`patch/patchlib/mobile_ui.py` (1,090 lines: shell, cards, Search page, "
        "channel screen, player panels, navigation); `telephone.py` keeps the player (stacking, "
        "chat, PiP, keyboard, back) and goes from 2,651 to 1,896 lines. "
        "`constants.py` loses the UI block (1,532 lines); `values-sw600dp` and "
        "`values-sw540dp` restore the original TV margins; "
        "`twouich_phone_nav_bg.xml` (rounded corners, no longer referenced) is "
        "removed, including from an already patched tree.",
        "**README: a local build is described as such.** `patch/sync-readme.py` "
        "reads `update.json`: while the CHANGELOG version is not listed there, "
        "the install block says \"Local, unpublished build\" (EN) / "
        "\"Version locale, non publiée\" (FR) with no release URL; the link "
        "to the tag asset only appears for a genuinely published version. "
        "`test_sync_readme.py` (29 OK) covers both forms, the switches, the "
        "rejection of a release URL for an unpublished version (FR and EN), "
        "and duplicate install lines.",
        "**Tests**: `test_phone_shell.py` (new, fake tree: layout, palette, "
        "margins, Search page, TV restore, idempotence), `test_sync_readme.py` (new), "
        "`test_smali_branches.py` 89/89, `test_apk.py` -> deliverable compliant.",
    ],
    "v1.0.31": [
        "**A wrong key can no longer publish.** `patch/build.sh` signs in "
        "`work/build`, checks zipalign, the v1+v2+v3 schemes and "
        "`CERT_SHA256`, and only then replaces `dist/`. Another key stops the "
        "build (code 1) with no new deliverable; the APK already present stays "
        "intact.",
        "**The work folder can be cleaned.** `patch/clean-work.sh` simulates "
        "by default and deletes on `--apply`; `dist/`, `keys/`, `tools/` and "
        "the upstream APKs are protected. Test 73/73.",
        "**`patch.py` is split.** The CLI is 127 lines and calls "
        "`patch/patchlib/` (`greffon`, `identite`, `telephone`, `controles`, "
        "`constants`, `common`). The deliverable keeps its bytes.",
        "**`dist/` is checked in one go.** `patch/check-dist.sh` re-reads each "
        "APK signature then compares it with the asset of its release (5/5). "
        "The offline test is 27/27; the signature guard is covered by 37/37.",
    ],
    "v1.0.30": [
        "**Maintenance release.** No app behaviour change: test tooling, "
        "reproducibility and documentation. APK: `Twouich_v1.0.30.apk` "
        "(SHA-256 in the release).",
        "**One test list.** `patch/tests/tests.txt` replaces the copies "
        "scattered across CI, the radar job, `test_script_paths.py` and "
        "`AGENTS.md`. `run_tests.py --check` rejects an orphan test and any "
        "workflow that names a test directly; `test_run_tests_check.py` proves "
        "the guard fails then passes. CI runs 14 tests, without a device or "
        "signing.",
        "**Reproducibility in one command.** `patch/check-reproducible.sh` "
        "copies the deliverable, rebuilds it, compares the bytes and checks "
        "zipalign + v1/v2/v3 signatures; an unsigned build is refused. The "
        "build also removes the `.idsig` left by uber-apk-signer.",
        "**The self-test is no longer counted as an ad.** The analyzer and the "
        "live counter exclude the `623 -> 328 … 3` fixture by timestamp and "
        "PID — the measured drift is 1 ms. `test_analyzer.sh` covers the cases "
        "(20/20); the 180 s run gives `0 playlist / 0 removal / 0 error` and "
        "`❓ NO playlist cleaned`. The two traps (self-test, secure lock) are "
        "documented in `TEST-DEVICE.md`.",
        "**Script cleanup.** `patch/device-ui.sh` and `patch/normalize_apk.py` "
        "lose dead code; the tests follow the single list. TV and phone "
        "playback are unchanged.",
    ],
    "v1.0.29": [
        "**The portrait video is back to full-width 16:9.** The “at least "
        "half the screen” attempt (a 1,356 px minimum with "
        "`resize_mode=\"zoom\"`) scaled the image about 2× and cropped half "
        "of the sides: broken rendering. The minimum and the zoom are "
        "removed; the video keeps the height computed from the width, with "
        "the whole image, no bars and no cropping.",
        "**Picture-in-picture is hidden by default**, still reachable from "
        "the Options button (⋮); a second tap hides it again.",
        "**Playback is kept with the screen off and after returning to the "
        "home screen.** The `onStop()` guard no longer tears down the players "
        "when the activity is not finishing and is not changing "
        "configuration (`if-eqz` on `isFinishing`, then "
        "`isChangingConfigurations`). Measured: home screen → `PLAYING`, "
        "foreground `mediaPlayback` service, no `setStreamEndDone`; screen "
        "off → audio track still started.",
        "**Tests**: `test_smali_branches.py` **90/90**, `test_apk.py` "
        "compliant. TV mode unchanged.",
    ],
    "v1.0.28": [
        "**The return key no longer hides the compose bar.** On phones, pressing return inside the player no longer hides the compose bar; the player stays open, the chat stays visible, and the message field keeps its draft when it is focused. A second return exits the player back to the original channel.",
        "**Two separate causes were fixed.** The onKeyDown guard was routing the key to the TV branch on phones (hiding the compose bar, consuming the key, no \"return\" log), and the message field had an upstream OnKeyListener that cleared the draft then called K1(false) with no guard — a NullPointerException when the player was not open. Both are fixed in the delivered bytecode: the key now returns to onKeyDown on phones, and K1 is no longer reached on return.",
        "**Watch points were already removed in v1.0.26.** This release only fixes the return-key defect.",
    ],
    "v1.0.26": [
        "**Watch points are removed.** The v1.0.25 counter invented its "
        "numbers: one minute watched counted as one point, while Twitch "
        "channel points are not earned that way and the app embeds neither "
        "GQL/Helix nor a token to read them. The badge, the counter, its "
        "ticker and the long-press go away, together with the composer row "
        "view and the player methods. The composer row is back to exactly "
        "the message field, the send arrow and the player options.",
        "**The defect shipped in v1.0.25 goes with it.** The APK published as "
        "`v1.0.25` embedded `PointsTicker.run()` calling "
        "`PlayerActivity.twouichPhonePointsTick()`, a method **missing from "
        "the dex**: a `NoSuchMethodError` fifteen seconds into playback. Two "
        "checks now lock the feature out of the delivered dex and layout.",
        "**Everything else in v1.0.25 is unchanged**: phone player (dark "
        "chat, circular PiP, pill composer), channel page, portrait and "
        "landscape geometry, branding and ad filtering. TV mode stays as it "
        "was.",
    ],
    "v1.0.24": [
        "**Watch points arrive on phones.** One minute watched is one point, "
        "per channel, shown in a badge at the top left of the video (`0 pt`, "
        "`12 pts`). Everything stays on the device, in the app's private "
        "preferences: no Twitch session is needed and nothing is sent "
        "anywhere. The counter follows playback (refreshed every 15 s) and "
        "picks up where it left off after an update.",
        "**The player and the channel page adopt Twitch mobile's language.** "
        "Phone only: chat panel on a dark surface with rounded top corners and "
        "8 dp of breathing room under the video, circular picture-in-picture "
        "button, pill-shaped message field, channel page on a dark surface with "
        "a round avatar and pill buttons. Television keeps its original "
        "rendering, checked resource by resource (`layout-sw600dp`, "
        "`layout-sw540dp`, `layout-television`) and on screen at 1920×1080.",
        "**The player's lists lose their square corners.** Quality, volume, "
        "playback speed and VOD chapters go from 2 dp — invisible to the eye — "
        "to 14 dp: the panels opened over the chat finally read as cards. The "
        "radius is applied on phones only; TV gets its original 2 dp back.",
        "**The anti-ad fallback no longer serves the raw playlist.** Seven "
        "conditions were inverted in the fallback: when the main filter failed, "
        "the app handed back the advertising playlist as-is. Measured on a real "
        "pod: 2 578 bytes replaced by 15 674 bytes of clean content, "
        "`ads_out=false`. The channel is now known as soon as the player opens "
        "— deep links included — so the fallback does not have to guess it.",
        "No message was sent and no session was lost during validation "
        "(`adb install -r`).",
    ],
    "v1.0.23": [
        "**Phone-player rotation no longer breaks the layout mid-playback.** "
        "Switching portrait → landscape keeps the video at an exact 16:9 frame "
        "(`1845×1038` in a simulated 2712×1220 screen) and ranks chat and the "
        "compose bar in a column to its right — the landscape branch is replayed "
        "with **re-measured** geometry, instead of the stale configuration "
        "`onConfigurationChanged` still found in place.",
        "**The \"Send a message\" bar rises above the keyboard.** Measured "
        "glued to the IME top edge (`y=1687` with the keyboard open up to 2712) "
        "while the chat shrinks accordingly; keyboard closed, the original "
        "portrait stacking is unchanged. With the window edge-to-edge (target "
        "35), `adjustResize` is not enough — and **IME insets report nothing on "
        "this MIUI**: the keyboard height is read via "
        "`getWindowVisibleDisplayFrame`, the only reliable source measured on "
        "the device. A layout watch (`PhoneLayoutWatch`) replays the geometry "
        "on every visible-frame change, with an anti-loop guard.",
        "No message was sent during validation; no session was lost "
        "(`adb install -r`, `firstInstallTime` preserved). Measurement details "
        "and recipes: `DEVICE-JOURNAL.md` § 8.26.",
    ],
}

# Date de l'entrée CHANGELOG (« 6 octobre 2026 ») → « October 6, 2026 ».
MONTHS_EN = {
    "janvier": "January", "février": "February", "fevrier": "February",
    "mars": "March", "avril": "April", "mai": "May", "juin": "June",
    "juillet": "July", "août": "August", "aout": "August",
    "septembre": "September", "octobre": "October",
    "novembre": "November", "décembre": "December", "decembre": "December",
}


def read_text(path: Path) -> tuple[str, str]:
    """Retourne (texte normalisé \n, EOL d'origine) en préservant les CRLF."""
    if not path.exists():
        print(f"❌ fichier introuvable : {path}", file=sys.stderr)
        raise SystemExit(2)
    raw = path.read_text(encoding="utf-8")
    eol = "\r\n" if "\r\n" in raw else "\n"
    return raw.replace("\r\n", "\n"), eol


def write_text(path: Path, text: str, eol: str) -> None:
    if eol == "\r\n":
        text = text.replace("\n", "\r\n")
    path.write_text(text, encoding="utf-8", newline="")


def parse_changelog(text: str) -> list[dict]:
    """Entrées de premier niveau « ## vX.Y.Z — date » avec leurs puces.

    Les sous-sections « ### » et leurs puces sont ignorées : elles
    n'apparaissent que dans les notes de release majeures, rédigées à la
    main dans le README. Chaque entrée porte en plus :
      - « date » : le texte après le tiret long du titre (« 6 octobre 2026 ») ;
      - « raw_bullets » : les puces verbatim (repli markdown recollé),
        telles quelles — c'est ce que recopie la section « Nouveautés ».
    """
    entries: list[dict] = []
    current: dict | None = None
    for line in text.split("\n"):
        m = re.match(r"^## (v[0-9][\w.]*)\s*[—–-]+\s*(.*)$", line)
        if m:
            current = {
                "version": m.group(1),
                "date": m.group(2).strip(),
                "bullets": [],
                "raw_bullets": [],
            }
            entries.append(current)
        elif current is None:
            continue
        elif line.startswith("- "):
            bullet = line[2:].strip()
            current["raw_bullets"].append(bullet)
            bullet = re.sub(r"\.$", "", bullet)  # phrase CHANGELOG → puce
            current["bullets"].append(bullet)
        elif (
            current["raw_bullets"]
            and line.strip()
            and not line.startswith((">", "#"))
        ):
            # Ligne de continuation d'une puce (repli markdown) : recollée.
            cont = line.strip()
            current["raw_bullets"][-1] += " " + cont
            current["bullets"][-1] += " " + cont
    if not entries:
        raise SystemExit(
            f"❌ aucune entrée « ## vX.Y.Z » trouvée dans {CHANGELOG_PATH.name}"
        )
    return entries


def normalize(s: str) -> str:
    """Clé de comparaison insensible à la ponctuation finale et à la casse."""
    return re.sub(r"\s+", " ", s.strip().rstrip(".;:").lower())


def is_note_projet(bullet: str) -> bool:
    return bool(re.match(r"^version[\s:]", normalize(bullet)))


def published_versions() -> set[str]:
    """Versions réellement publiées d'après update.json (racine du dépôt).

    update.json décrit la release en ligne : c'est lui qui dit si la version
    la plus récente du CHANGELOG est téléchargeable. Absent, illisible ou
    sans VersionName → aucune version publiée : le README décrit alors la
    version comme locale, jamais comme un lien de release.
    """
    try:
        data = json.loads(UPDATE_JSON_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return set()
    if isinstance(data, dict):
        data = [data]
    if not isinstance(data, list):
        return set()
    return {
        str(entry["VersionName"])
        for entry in data
        if isinstance(entry, dict) and entry.get("VersionName")
    }


def is_published(version: str) -> bool:
    """La version est-elle dans update.json (donc publiée) ?"""
    return version in published_versions()


def link_block(version: str, sentence: str, local_sentence: str) -> tuple[str, str]:
    """Bloc d'installation : lien de release si publiée, sinon build local.

    La commande « adb install -r » est la même dans les deux cas (l'APK est
    dans dist/ en local, téléchargé depuis la release une fois publié).
    """
    apk = f"Twouich_{version}.apk"
    if is_published(version):
        url = f"https://github.com/{REPO}/releases/download/{version}/{apk}"
        return (sentence.format(apk=apk, url=url), f"adb install -r {apk}")
    return (local_sentence.format(apk=apk), f"adb install -r {apk}")


def fr_link_lines(version: str) -> tuple[str, str]:
    return link_block(version, FR_LINK_SENTENCE, FR_LOCAL_SENTENCE)


def en_link_lines(version: str) -> tuple[str, str]:
    return link_block(version, EN_LINK_SENTENCE, EN_LOCAL_SENTENCE)


def en_date(date_fr: str) -> str:
    """« 6 octobre 2026 » → « October 6, 2026 » (tolère « 1er »)."""
    parts = date_fr.replace("1er ", "1 ").split()
    if len(parts) == 3:
        day, month, year = parts
        return f"{MONTHS_EN.get(month.lower(), month)} {day}, {year}"
    return date_fr


def newest_section_fr(entry: dict) -> list[str]:
    """Section « Nouveautés » attendue : titre + puces CHANGELOG verbatim."""
    heading = f"## Nouveautés {entry['version']}"
    if entry["date"]:
        heading += f" — {entry['date']}"
    return [heading, ""] + [f"- {b}" for b in entry["raw_bullets"]] + [""]


def whats_new_en(entry: dict) -> list[str] | None:
    return WHATS_NEW_EN.get(entry["version"])


def newest_section_en(entry: dict) -> list[str] | None:
    """Section « What's new » attendue ; None si la traduction manque."""
    bullets = whats_new_en(entry)
    if bullets is None:
        return None
    heading = f"## What's new in {entry['version']}"
    if entry["date"]:
        heading += f" — {en_date(entry['date'])}"
    return [heading, ""] + [f"- {b}" for b in bullets] + [""]


def section_block(entry: dict, last_of_all: bool) -> list[str]:
    """Lignes d'une section README historique pour une entrée CHANGELOG.

    Ponctuation du README : « ; » entre les puces, « . » pour la dernière
    puce de la dernière section — sauf les notes de projet, qui gardent le
    point final du CHANGELOG.
    """
    lines = [f"## {entry['version']}", ""]
    n = len(entry["bullets"])
    for i, bullet in enumerate(entry["bullets"]):
        if is_note_projet(bullet):
            lines.append(f"- {bullet}.")
        elif last_of_all and i == n - 1:
            lines.append(f"- {bullet}.")
        else:
            lines.append(f"- {bullet} ;")
    lines.append("")
    return lines


def readme_versions(text: str) -> list[str]:
    return re.findall(r"^## (v[0-9][\w.]*)", text, flags=re.M)


def fix_link_block(
    lines: list[str], version: str, owned_re: re.Pattern,
    link_lines, filename: str,
) -> list[str]:
    """Pointe le bloc d'installation d'un README vers la version donnée.

    La ligne possédée est celle du bloc publié (« Télécharger … depuis la
    release publiée » / « Download … from the published release ») ou, tant
    que la version n'est pas dans update.json, celle du build local
    (« Version locale, non publiée … » / « Local, unpublished build … »).
    La PREMIÈRE ligne possédée est remplacée par la forme attendue (c'est
    celle que lit `--check`) ; une ligne possédée en double est retirée
    pour que `--check` redevienne vert en une passe. La clôture adb est
    recréée si elle manque. Sans aucune ligne possédée, le bloc est perdu :
    échec bruyant.
    """
    expected_link, expected_adb = link_lines(version)
    adb_re = re.compile(r"^adb install -r Twouich_")
    owned = [i for i, line in enumerate(lines) if owned_re.match(line)]
    adb_idx = next(
        (i for i, line in enumerate(lines) if adb_re.match(line)), None
    )
    if not owned:
        raise SystemExit(
            f"❌ bloc d'installation introuvable dans {filename} (aucune ligne "
            f"« Télécharger … » / « Download … » ni « Version locale … » / "
            f"« Local, unpublished build … » sous « ## Installation »).\n"
            "   Réinsérer le bloc, puis relancer."
        )
    link_idx = owned[0]
    lines[link_idx] = expected_link
    for extra in reversed(owned[1:]):
        del lines[extra]
        if adb_idx is not None and extra < adb_idx:
            adb_idx -= 1
    if adb_idx is None:
        lines[link_idx + 1 : link_idx + 1] = [
            "", "```bash", expected_adb, "```",
        ]
    else:
        lines[adb_idx] = expected_adb
    return lines


def insert_missing_sections(
    lines: list[str], entries: list[dict]
) -> tuple[list[str], list[str]]:
    """Insère les sections manquantes au-dessus de la première existante."""
    present = set(readme_versions("\n".join(lines)))
    if not present:
        # Opt-out : une édition qui retire toutes les sections désactive la
        # règle — le script ne les réimpose pas.
        return lines, []
    missing = [e for e in entries if e["version"] not in present]
    if not missing:
        return lines, []

    first_section_idx = None
    for i, line in enumerate(lines):
        if re.match(r"^## v[0-9]", line):
            first_section_idx = i
            break
    if first_section_idx is None:
        for i, line in enumerate(lines):
            if line.startswith("## Installation"):
                first_section_idx = i
                break
    if first_section_idx is None:
        raise SystemExit(
            "❌ ni section de version ni « ## Installation » dans README.md : "
            "impossible de savoir où insérer les sections."
        )

    block: list[str] = []
    for e in missing:
        block.extend(section_block(e, last_of_all=False))
    block.append(f"Les notes des versions précédentes sont conservées ci-dessous.")
    block.append("")

    merged = lines[:first_section_idx] + block + lines[first_section_idx:]
    merged = re.sub(r"\n{3,}", "\n\n", "\n".join(merged)).split("\n")
    return merged, [e["version"] for e in missing]


def section_span(
    lines: list[str], heading_re: re.Pattern
) -> tuple[int | None, int | None]:
    """(début, fin) de la section possessée ; fin = prochaine ligne « ## »."""
    start = next(
        (i for i, l in enumerate(lines) if heading_re.match(l)), None
    )
    if start is None:
        return None, None
    end = next(
        (
            i for i in range(start + 1, len(lines))
            if lines[i].startswith("## ")
        ),
        len(lines),
    )
    return start, end


def trimmed(lines: list[str]) -> list[str]:
    """Copie sans les lignes vides de fin (les vides internes comptent)."""
    out = list(lines)
    while out and not out[-1].strip():
        out.pop()
    return out


def upsert_newest_section(
    lines: list[str], heading_re: re.Pattern, expected: list[str],
    label: str,
) -> tuple[list[str], bool]:
    """Régénère la section possessée (heading + corps) ; la crée si absente.

    Une section présente mais d'une version antérieure est remplacée sur
    place — le README ne raconte qu'une version : la plus récente.
    """
    start, end = section_span(lines, heading_re)
    if start is not None:
        if trimmed(lines[start:end]) == trimmed(expected):
            return lines, False
        lines[start:end] = expected
        return lines, True
    # Absente : insérer au-dessus de « ## Installation ».
    inst = next(
        (i for i, l in enumerate(lines) if l.startswith("## Installation")),
        None,
    )
    if inst is None:
        raise SystemExit(
            f"❌ ni section « {label} » ni « ## Installation » dans le "
            "README : insertion impossible."
        )
    block = list(expected)
    if inst > 0 and lines[inst - 1].strip():
        block.insert(0, "")
    lines[inst:inst] = block
    return lines, True


def version_positions(lines: list[str]) -> list[tuple[int, str]]:
    """Occurrences de version dans les positions possédées d'un README.

    Trois positions : la ligne d'installation (« Télécharger/Download … »
    pour une version publiée, « Version locale, non publiée … » /
    « Local, unpublished build … » sinon ; version dans le nom d'APK, et
    dans l'URL quand il y en a une), la clôture « adb install -r » (nom
    d'APK) et le titre « Nouveautés / What's new ». Renvoie (index,
    version) — les versions citées dans la prose des « Fonctionnalités »
    ou des sections historiques ne sont PAS des positions possédées.
    """
    out: list[tuple[int, str]] = []
    for i, line in enumerate(lines):
        if FR_LINK_RE.match(line) or EN_LINK_RE.match(line):
            m = re.search(r"Twouich_(v[0-9][\w.]*)\.apk", line)
            if m:
                out.append((i, m.group(1)))
            else:
                out.append((i, ""))  # ligne de lien sans APK : défectueuse
        elif re.match(r"^adb install -r ", line):
            m = re.search(r"Twouich_(v[0-9][\w.]*)\.apk", line)
            if m:
                out.append((i, m.group(1)))
            else:
                out.append((i, ""))
        else:
            m = FR_SECTION_RE.match(line) or EN_SECTION_RE.match(line)
            if m:
                out.append((i, m.group(1)))
    return out


def local_images(lines: list[str]) -> list[str]:
    """Chemins locaux des images Markdown `![…](…)` et HTML `<img src=…>`,
    dans l'ordre d'apparition (URL distantes ignorées)."""
    text = "\n".join(lines)
    found: list[tuple[int, str]] = []
    tags = list(HTML_IMG_RE.finditer(text))
    tag_spans = [(tag.start(), tag.end()) for tag in tags]
    for match in IMAGE_RE.finditer(text):
        # Une syntaxe Markdown dans un attribut HTML n'est pas une image.
        if any(s <= match.start() < e for s, e in tag_spans):
            continue
        found.append((match.start(), match.group(1) or match.group(2)))
    for tag in tags:
        src = HTML_SRC_RE.search(tag.group(0))
        if not src:
            continue
        target = next(g for g in src.groups() if g is not None).strip()
        if target:
            found.append((tag.start(), target))
    images: list[str] = []
    for _, target in sorted(found, key=lambda item: item[0]):
        is_remote = target.startswith("//") or bool(
            re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", target)
        )
        if is_remote:
            continue
        images.append(target)
    return images


def image_problems(fr_lines: list[str], en_lines: list[str], root: Path) -> list[str]:
    """Écarts d'images : fichier local absent, ou listes FR et EN différentes."""
    fr, en = local_images(fr_lines), local_images(en_lines)
    out: list[str] = []
    for name, images in (("README.md", fr), ("README.en.md", en)):
        for target in images:
            if not (root / target).is_file():
                out.append(f"{name} : image locale absente du disque : {target}")
    if fr != en:
        only_fr = [t for t in fr if t not in en]
        only_en = [t for t in en if t not in fr]
        if only_fr or only_en:
            detail = (
                f"FR seulement : {only_fr or 'aucune'}"
                f" ; EN seulement : {only_en or 'aucune'}"
            )
        elif sorted(fr) != sorted(en):
            detail = "même chemins, nombre d'occurrences différent"
        else:
            detail = "même contenu, ordre différent"
        out.append(
            f"README.md et README.en.md ne citent pas la même liste"
            f" d'images locales ({detail})"
        )
    return out


def check(
    fr_lines: list[str], en_lines: list[str], entries: list[dict],
    root: Path = ROOT,
) -> int:
    """Mode --check : constate les écarts sur les DEUX README, ne touche à rien."""
    newest = entries[0]["version"]
    problems: list[str] = []

    # Règle 1 : blocs d'installation FR et EN (lien de release si la version
    # est dans update.json, phrase de build local sinon).
    fr_link, fr_adb = fr_link_lines(newest)
    actual_link = next((l for l in fr_lines if FR_LINK_RE.match(l)), None)
    if actual_link is None:
        problems.append(
            "README.md : bloc d'installation introuvable (ligne « Télécharger … » "
            "ou « Version locale, non publiée … »)"
        )
    elif actual_link != fr_link:
        problems.append(
            f"README.md : bloc d'installation « {actual_link[:70]}… » au lieu de "
            f"« {fr_link[:70]}… »"
        )
    actual_adb = next(
        (l for l in fr_lines if re.match(r"^adb install -r Twouich_", l)), None
    )
    if actual_adb is None:
        problems.append("README.md : commande « adb install -r » introuvable")
    elif actual_adb != fr_adb:
        problems.append(f"README.md : « {actual_adb} » au lieu de « {fr_adb} »")

    en_link, en_adb = en_link_lines(newest)
    actual_link_en = next((l for l in en_lines if EN_LINK_RE.match(l)), None)
    if actual_link_en is None:
        problems.append(
            "README.en.md : bloc d'installation introuvable (ligne « Download … » "
            "ou « Local, unpublished build … »)"
        )
    elif actual_link_en != en_link:
        problems.append(
            f"README.en.md : bloc d'installation « {actual_link_en[:70]}… » au lieu de "
            f"« {en_link[:70]}… »"
        )
    # Règle 1 bis : hors publication, aucune URL de release pour la version
    # la plus récente ne doit subsister dans l'un des deux README.
    if not is_published(newest):
        for name, lines_ in (("README.md", fr_lines), ("README.en.md", en_lines)):
            leaked = [l.strip() for l in lines_
                      if f"releases/download/{newest}/" in l]
            if leaked:
                problems.append(
                    f"{name} : URL de release pour {newest} alors que update.json "
                    f"ne la publie pas ({sorted(published_versions()) or 'aucune version publiée'})"
                )
    actual_adb_en = next(
        (l for l in en_lines if re.match(r"^adb install -r Twouich_", l)), None
    )
    if actual_adb_en is None:
        problems.append("README.en.md : commande « adb install -r » introuvable")
    elif actual_adb_en != en_adb:
        problems.append(f"README.en.md : « {actual_adb_en} » au lieu de « {en_adb} »")

    # Règle 2 : sections de version historiques (opt-out inchangé).
    present = set(readme_versions("\n".join(fr_lines)))
    absent = [e["version"] for e in entries if e["version"] not in present]
    if absent and present:
        problems.append(
            "sections de version absentes du README : " + ", ".join(absent)
        )

    # Règle 3 : section « Nouveautés » courante, FR puis EN.
    s, e = section_span(fr_lines, FR_SECTION_RE)
    if s is None:
        problems.append(f"README.md : section « Nouveautés » absente (attendue pour {newest})")
    else:
        carried = FR_SECTION_RE.match(fr_lines[s]).group(1)
        if carried != newest:
            problems.append(
                f"README.md : « Nouveautés » porte {carried} au lieu de {newest}"
            )
        elif trimmed(fr_lines[s:e]) != trimmed(newest_section_fr(entries[0])):
            problems.append(
                "README.md : le corps de « Nouveautés » ne correspond pas à "
                "l'entrée CHANGELOG"
            )

    en_expected = newest_section_en(entries[0])
    if en_expected is None:
        problems.append(
            f"README.en.md : traduction EN absente pour {newest} "
            f'(ajouter WHATS_NEW_EN["{newest}"] dans patch/sync-readme.py)'
        )
    else:
        s, e = section_span(en_lines, EN_SECTION_RE)
        if s is None:
            problems.append(
                f"README.en.md : section « What's new » absente (attendue pour {newest})"
            )
        else:
            carried = EN_SECTION_RE.match(en_lines[s]).group(1)
            if carried != newest:
                problems.append(
                    f"README.en.md : « What's new » porte {carried} au lieu de {newest}"
                )
            elif trimmed(en_lines[s:e]) != trimmed(en_expected):
                problems.append(
                    "README.en.md : le corps de « What's new » ne correspond pas "
                    "à la traduction déclarée"
                )

    # Règle 4 : UNE SEULE version par README — toute occurrence d'une
    # autre version dans une position possédée est un défaut.
    for name, lines_ in (("README.md", fr_lines), ("README.en.md", en_lines)):
        for _, v in version_positions(lines_):
            if v != newest:
                problems.append(
                    f"{name} : version « {v or 'illisible'} » dans une position "
                    f"possédée au lieu de {newest} (une seule version par README)"
                )

    # Règle 6 : chaque image locale citée dans les README existe sur
    # disque et README.md et README.en.md citent la même liste d'images.
    problems.extend(image_problems(fr_lines, en_lines, root))

    if problems:
        print("❌ README désynchronisé du CHANGELOG :")
        for p in problems:
            print(f"   - {p}")
        print("   → lancer : python patch/sync-readme.py")
        return 1

    etat = "publiée" if is_published(newest) else "locale, non publiée"
    print(f"✔ README (FR et EN) alignés sur le CHANGELOG ({newest}, {etat})")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Synchronise les README FR et EN (liens d'installation, "
        "sections de version et section « Nouveautés ») avec "
        "CHANGELOG-twouich.md."
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="vérifier sans modifier (utilisé en CI) ; sort en 1 si décalage",
    )
    args = parser.parse_args()

    # Console Windows en cp1252 : les symboles ✔/❌ exigent de l'UTF-8.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")

    fr_readme, fr_eol = read_text(README_PATH)
    en_readme, en_eol = read_text(README_EN_PATH)
    changelog, _ = read_text(CHANGELOG_PATH)
    entries = parse_changelog(changelog)

    if args.check:
        return check(fr_readme.split("\n"), en_readme.split("\n"), entries)

    newest = entries[0]["version"]
    fr_lines = fr_readme.split("\n")
    en_lines = en_readme.split("\n")

    # La traduction EN doit exister AVANT toute écriture : on échoue bruyant
    # plutôt que de poser du français dans le miroir anglais.
    if whats_new_en(entries[0]) is None:
        raise SystemExit(
            f"❌ traduction EN manquante pour {newest} : ajouter "
            f'WHATS_NEW_EN["{newest}"] dans patch/sync-readme.py, puis relancer.'
        )
    expected_fr = newest_section_fr(entries[0])
    expected_en = newest_section_en(entries[0])

    fr_lines = fix_link_block(
        fr_lines, newest, FR_LINK_RE, fr_link_lines, "README.md"
    )
    en_lines = fix_link_block(
        en_lines, newest, EN_LINK_RE, en_link_lines, "README.en.md"
    )
    fr_lines, inserted = insert_missing_sections(fr_lines, entries)
    fr_lines, fr_changed = upsert_newest_section(
        fr_lines, FR_SECTION_RE, expected_fr, "Nouveautés"
    )
    en_lines, en_changed = upsert_newest_section(
        en_lines, EN_SECTION_RE, expected_en, "What's new"
    )

    fr_result = "\n".join(fr_lines)
    en_result = "\n".join(en_lines)
    if fr_result != fr_readme:
        write_text(README_PATH, fr_result, fr_eol)
    if en_result != en_readme:
        write_text(README_EN_PATH, en_result, en_eol)

    etat = ("release publiée" if is_published(newest)
            else "build local, non publié")
    if inserted:
        print(
            f"✔ sections insérées : {', '.join(inserted)} ; "
            f"liens pointés vers {newest} ({etat})"
        )
    else:
        print(f"✔ liens pointés vers {newest} ({etat}, aucune section manquante)")
    if fr_changed and en_changed:
        print("✔ sections « Nouveautés » régénérées (FR et EN)")
    elif fr_changed:
        print("✔ section « Nouveautés » régénérée (FR)")
    elif en_changed:
        print("✔ section « What's new » régénérée (EN)")
    else:
        print("✔ sections « Nouveautés » déjà à jour (FR et EN)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
