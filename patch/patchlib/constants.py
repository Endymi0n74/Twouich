"""Constantes de patch.py : gabarits smali, noms de fichiers et valeurs figees.
Extraites de patch.py sans modification ; les etapes les importent en bloc."""

from __future__ import annotations

import pathlib
import re


REPO = "Endymi0n74/TwouichTV"

UPSTREAM = "S0und/S0undTV"

# --- Capture precoce de la chaine (secours anti-pub) --------------------------
#
# PlayerActivity.x3(int, String, P6.d.o) recoit le login de la chaine sur TOUS
# les chemins d'ouverture (deeplink s0undtv://stream/<login>, extras d'intent).
# C'est le seul point ou la chaine est connue AVANT la premiere playlist :
# le pod de preroll arrive sur video-weaver.example/index-dyn.m3u8 avant
# l'ouverture usher, et sans ce renseignement VaftFallback ne pouvait pas
# armer son secours (mesure du 23/10/2026 : 623 o -> 328 o, ~1,7 s d'attente).
X3_SIGNATURE = ".method private x3(ILjava/lang/String;LP6/d$o;)V"

# Instruction smali de capture, sans commentaires : utilisee par
# install_early_channel_capture pour ancrer la capture de chaine dans x3
# independamment du fait que l'arbre smali decode ait des commentaires ou non.
CHANNEL_CAPTURE_CALL_INSN = (
    "    invoke-static {p2}, Lcom/twouich/adblock/AdBlockDataSource;->"
    "twouichSetChannel(Ljava/lang/String;)V\n"
)

# Deeplink s0undtv://stream/<login> : l'URI est lisible dans onCreate, donc
# avant la creation du lecteur et de sa premiere source.
ONCREATE_SUPER = (
    "    invoke-super {p0, p1}, Landroid/app/Activity;->onCreate(Landroid/os/Bundle;)V\n"
)

ONCREATE_CHANNEL_CAPTURE = (
    "\n"
    "    # secours anti-pub : deeplink s0undtv://stream/<login>. Pose AVANT le\n"
    "    # lecteur, donc le pod de preroll (video-weaver.example) trouve la chaine.\n"
    "    invoke-virtual {p0}, Landroid/app/Activity;->getIntent()Landroid/content/Intent;\n"
    "    move-result-object v0\n"
    "    if-eqz v0, :tw_ch_none\n"
    "    invoke-virtual {v0}, Landroid/content/Intent;->getData()Landroid/net/Uri;\n"
    "    move-result-object v0\n"
    "    if-eqz v0, :tw_ch_none\n"
    "    invoke-virtual {v0}, Landroid/net/Uri;->getHost()Ljava/lang/String;\n"
    "    move-result-object v1\n"
    "    const-string v2, \"stream\"\n"
    "    invoke-virtual {v2, v1}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z\n"
    "    move-result v1\n"
    "    if-eqz v1, :tw_ch_none\n"
    "    invoke-virtual {v0}, Landroid/net/Uri;->getLastPathSegment()Ljava/lang/String;\n"
    "    move-result-object v0\n"
    "    invoke-static {v0}, Lcom/twouich/adblock/AdBlockDataSource;->"
    "twouichSetChannel(Ljava/lang/String;)V\n"
    "    :tw_ch_none\n"
)

# --- Service de premier plan : declaration au manifeste -----------------------
UPDATE_SERVICE = "com.s0und.s0undtv.service.AutoUpdateService"

NOTIFICATION_SERVICE = "com.s0und.s0undtv.notification.NotificationService"

WORK_FOREGROUND_SERVICE = "androidx.work.impl.foreground.SystemForegroundService"

SPECIAL_USE_SUBTYPE = "Twitch event notifications, polled continuously while enabled by the user"

FGS_PERMISSIONS = (
    "android.permission.FOREGROUND_SERVICE_DATA_SYNC",
    "android.permission.FOREGROUND_SERVICE_SPECIAL_USE",
)

GRAFT_DIR = "com/twouich/adblock"

# Méthode remplacée dans z3/u$b (Factory OkHttpDataSource d'ExoPlayer, Lz3/l$a).
# Chaque source de données HLS passe désormais par notre wrapper.
FACTORY_OLD = re.compile(
    r"\.method public bridge synthetic a\(\)Lz3/l;\r?\n.*?\r?\n\.end method",
    re.DOTALL,
)

FACTORY_NEW = """.method public bridge synthetic a()Lz3/l;
    .locals 2

    invoke-virtual {p0}, Lz3/u$b;->b()Lz3/u;

    move-result-object v0

    new-instance v1, Lcom/twouich/adblock/AdBlockDataSource;

    invoke-direct {v1, v0}, Lcom/twouich/adblock/AdBlockDataSource;-><init>(Lz3/l;)V

    return-object v1
.end method"""

# Self-test embarqué : exécuté une fois par démarrage, il rejoue des playlists
# publicitaires Twitch réelles dans le code compilé et publie son verdict sur
# logcat. C'est la seule preuve déterministe que le filtre agit vraiment : les
# quatre bugs qui ont cassé la lecture étaient invisibles pour les tests hors
# appareil et n'apparaissaient qu'à la lecture d'une vraie playlist.
SELFTEST_PATH = "smali/com/s0und/s0undtv/MainApp.smali"

APP_ONCREATE = re.compile(
    r"(?m)^([ \t]*invoke-super \{p0\}, Landroid/app/Application;->onCreate\(\)V\r?\n)"
)

SELFTEST_HOOK = (
    r"\1\n    invoke-static {}, Lcom/twouich/adblock/SelfTest;->run()V\n"
)

# Étape 3 : mise à jour automatique — tout doit pointer vers notre dépôt,
# plus jamais vers celui de S0und (sinon l'app tenterait de s'écraser elle-même).
URL_FILES = [
    "smali_classes2/com/s0und/s0undtv/helpers/UpdateHelper.smali",
    "smali_classes2/com/s0und/s0undtv/helpers/a.smali",
]

DEAD_UPDATE_URL = "https://share.s0und.cloudns.cl/app-release.apk"

# The upstream updater compared releases to a hard-coded 144, so it repeatedly
# offered the already-installed build. Read the installed package version instead.
UPDATE_VERSION_CALL = "    invoke-direct {p0}, Lcom/s0und/s0undtv/helpers/a;->i()I\n\n    move-result v1"

UPDATE_VERSION_METHOD = """.method private i()I
    .locals 3

    :try_start_0
    iget-object v0, p0, Lcom/s0und/s0undtv/helpers/UpdateHelper;->a:Ljava/lang/ref/WeakReference;
    invoke-virtual {v0}, Ljava/lang/ref/Reference;->get()Ljava/lang/Object;
    move-result-object v0
    check-cast v0, Landroid/content/Context;
    invoke-virtual {v0}, Landroid/content/Context;->getPackageManager()Landroid/content/pm/PackageManager;
    move-result-object v1
    invoke-virtual {v0}, Landroid/content/Context;->getPackageName()Ljava/lang/String;
    move-result-object v2
    const/4 v0, 0x0
    invoke-virtual {v1, v2, v0}, Landroid/content/pm/PackageManager;->getPackageInfo(Ljava/lang/String;I)Landroid/content/pm/PackageInfo;
    move-result-object v0
    iget v0, v0, Landroid/content/pm/PackageInfo;->versionCode:I
    return v0
    :try_end_0
    .catch Ljava/lang/Exception; {:try_start_0 .. :try_end_0} :catch_0

    :catch_0
    move-exception v0
    const/4 v0, -0x1
    return v0
.end method

"""

# Étape 3b : le socle upstream est un build beta — le flag gravé
# Lcom/s0und/s0undtv/b;->a:Z = true fait écrire pref_update_channel = "1"
# (Beta) au premier lancement de TOUTE installation neuve (MainApp.p()).
# Or, sur le canal Beta, l'updater n'accepte que des entrées ReleaseType: 1 :
# une update.json ne publiant qu'une entrée stable n'y produit AUCUN dialogue,
# sans erreur nulle part. Forcer le flag à false rend le canal stable par
# défaut : g() lit "0" quand la préférence est absente, ce qui est exactement
# ce que nous publions.
BETA_FLAG_PATH = "smali/com/s0und/s0undtv/b.smali"

BETA_FLAG_OLD = ".field public static final a:Z = true"

BETA_FLAG_NEW = ".field public static final a:Z = false"

# ── Étape 4b : métadonnées « Application info » ──────────────────────────────
# La page « Application info » (Réglages) — plus l'écran debug et le bandeau du
# lecteur — ne lisent PAS le manifeste : ce sont des littéraux en dur laissés
# par l'amont dans le smali (beta_144 / 144 / STV-64-custom-proxy-servers /
# la date du 28/12/2025 gravée dans Lcom/s0und/s0undtv/b;->b). bump_version()
# ne touche que le manifeste et apktool.yml : sans la réécriture ci-dessous,
# CHAQUE release réaffiche le build amont — mesuré le 06/10 sur la v1.0.21
# installée, sur le Xiaomi (Android 16) comme sur BlueStacks.
#
# Un correctif manuel avait bien été posé le 21/09 sur l'arbre (v1.0.12), mais
# jamais codifié : build.sh redésassemble dès que versionName change, il était
# donc perdu au bump suivant — deux bulletins de CHANGELOG non reproductibles.
#
# Les MÊMES littéraux servent aussi à la détection « mise à jour → page
# Nouveautés » : MainFragment.C4() les ÉCRIT dans les prefs, P6/c.b() les
# COMPARE. Les deux côtés sont réécrits ensemble, sinon la comparaison croise
# deux identités et la page « Nouveautés » ne s'ouvre plus après une mise à jour.
APP_INFO_BRANCH = "TwouichTV master (fork de S0undTV)"

APP_INFO_SETTINGS = "smali_classes2/com/s0und/s0undtv/fragments/SettingsFragment$a.smali"

APP_INFO_MAIN = "smali_classes2/com/s0und/s0undtv/fragments/MainFragment.smali"

APP_INFO_READ = "smali_classes2/P6/c.smali"  # P6/c.b() : la lecture du comparateur

APP_INFO_DEBUG = "smali/com/s0und/s0undtv/activities/DebugActivity.smali"

APP_INFO_PLAYER = "smali/com/s0und/s0undtv/activities/PlayerActivity.smali"

APP_INFO_BUILD = "smali/com/s0und/s0undtv/b.smali"  # flag beta + date de build

APP_INFO_PATHS = (
    APP_INFO_SETTINGS,
    APP_INFO_MAIN,
    APP_INFO_READ,
    APP_INFO_DEBUG,
    APP_INFO_PLAYER,
    APP_INFO_BUILD,
)

# Représentations en dur du build amont : leur présence dans l'un de ces
# fichiers après le patch est une rupture (le build mentirait sur son identité).
APP_INFO_UPSTREAM_LITERALS = (
    "beta_144",
    "STV-64-custom-proxy-servers (729e0f04)",
    "0x19b65dac213L",  # 2025-12-28 17:46:34 GMT+01:00
)

# ── Étape 2 : identité visuelle ───────────────────────────────────────────
# L'arbre `patch/branding/assets/res/` est produit par make_brand.py et recopié
# tel quel : une seule source de vérité pour l'écran de démarrage, les icônes et
# la bannière. Tout le reste (nom affiché, thème, palette) est réécrit ici.
BRAND_DIR = "branding/assets"

BRAND_RES = "branding/assets/res"

BRAND_JSON = "branding/assets/brand.json"

PATCH_DIR = pathlib.Path(__file__).resolve().parent
BRAND_EMIT = f"python {PATCH_DIR.name}/branding/make_brand.py emit"

# Le rouge de S0und : il ne doit plus subsister sur aucune surface d'identité
# (écran de démarrage, bannière, icônes, pages embarquées). Seule la palette des
# thèmes garde sa teinte rouge — c'est un choix d'utilisateur, pas la marque.
DEAD_RED = "a30f2c"

PALETTE_FILES = {"values/colors.xml", "values/public.xml"}

TEXT_SUFFIXES = {".xml", ".html", ".htm", ".js", ".css", ".json", ".txt"}

APP_NAME_OLD = '<string name="app_name">S0undTV</string>'

APP_NAME_NEW = '<string name="app_name">TwouichTV</string>'

APP_LABEL_OLD = 'android:label="Sound TV"'

APP_LABEL_NEW = 'android:label="TwouichTV"'

# Les activités déclarent un thème rouge dans le manifeste ; le thème retenu à
# l'exécution est choisi par la préférence (sombre par défaut). On aligne la
# déclaration sur le violet Twitch : plus aucun aplat rouge au lancement.
MANIFEST_THEMES = [
    ("@style/AppTheme_Red", "@style/AppTheme_Purple"),
    ("@style/LeanbackPreferencesRed", "@style/LeanbackPreferencesPurple"),
]

SPLASH_THEME = "SplashScreenThemeVector"

# Pages légales TwouichTV : sources de vérité sous patch/branding/, injectées dans
# assets/ à l'étape 5 (mention légale + politique de confidentialité). La source
# fait foi : si le fichier source manque, le build échoue (pas de page muette).
LEGAL_PAGES = [
    ("branding/twouich_legal.html", "assets/twouich_legal.html",
     "TwouichTV — mentions légales"),
    ("branding/twouich_privacy.html", "assets/twouich_privacy.html",
     "TwouichTV — politique de confidentialité"),
]

ABOUT_OLD = """<body>
    <h1>Contact</h1>"""

ABOUT_NEW = """<body>
    <h1>TwouichTV</h1>
    <p class="spacing">
    <b>client: </b>an Android TV client for Twitch<br>
    <b>sources: </b><a href="https://github.com/Endymi0n74/TwouichTV">TwouichTV project</a><br>
    <b>based on: </b><a href="https://github.com/S0und/S0undTV">the original project</a><br>
    <b>credits: </b>thanks to the original authors and contributors. This build redistributes only patched binaries and the patches themselves.<br>
    </p>

    <hr>
    <h1>Contact</h1>"""

CHANGELOG_OLD = """    <hr>
    <h1>beta_144 (2025.12.28)</h1>"""

# Le titre porte la version réellement construite (passée par build.sh) : la page
# « Nouveautés » de l'app cite donc la release d'où vient le build, pas celle d'avant.
CHANGELOG_NEW = """    <hr>
    <h1>TwouichTV {version} ({date})</h1>
    <p class="spacing"><a href="https://github.com/Endymi0n74/TwouichTV">TwouichTV</a> — un client Android TV pour Twitch.</p>

    <h3>Ce qui change</h3>
    <ul>
        <li>Blocage des publicités SSAI dans les playlists Twitch avant lecture.</li>
        <li>Nouvelle identité TwouichTV : splash, icônes, bannière TV, thème violet et interface revue.</li>
        <li>Accent par défaut recoloré aux couleurs TwouichTV : plus de rouge d'origine dans l'interface.</li>
        <li>Mise à jour automatique depuis les releases TwouichTV.</li>
    </ul>

    <h3>Source et remerciements</h3>
    <ul>
        <li>Projet d'origine : <a href="https://github.com/S0und/S0undTV">S0undTV</a>.</li>
        <li>Merci à ses auteurs et contributeurs pour le travail initial.</li>
        <li>Ce projet redistribue uniquement des binaires patchés et les patchs associés.</li>
    </ul>

    <hr>

    <h1>beta_144 (2025.12.28)</h1>"""
