"""Etape greffon : copie des classes smali, accroche de la fabrique ExoPlayer,
neutralisation de Firebase, services de premier plan, self-test et updater."""

from __future__ import annotations

import pathlib
import re
import shutil

from patchlib.constants import *
from patchlib.common import *

def install_early_channel_capture(text: str) -> str:
    """Renseigne la chaine avant la premiere playlist (onCreate + x3)."""
    if "secours anti-pub : deeplink" not in text:
        if text.count(ONCREATE_SUPER) != 1:
            fail("PlayerActivity.onCreate : invoke-super ambigu, capture precoce "
                 "impossible")
        text = text.replace(ONCREATE_SUPER, ONCREATE_SUPER + ONCREATE_CHANNEL_CAPTURE, 1)
    if CHANNEL_CAPTURE_CALL_INSN not in text:
        start = text.find(X3_SIGNATURE)
        if start < 0:
            fail("PlayerActivity.x3(int, String, P6.d.o) introuvable : la chaine "
                 "ne peut pas etre connue avant la premiere playlist")
        if text.find(X3_SIGNATURE, start + 1) >= 0:
            fail("PlayerActivity.x3 : signature ambiguë")
        locals_match = re.search(r"(?m)^    \.locals \d+\n", text[start:])
        if locals_match is None:
            fail("PlayerActivity.x3 : directive .locals absente")
        at = start + locals_match.end()
        text = text[:at] + "\n" + CHANNEL_CAPTURE_CALL_INSN + text[at:]
    return text

def install_channel_capture(decoded: pathlib.Path) -> None:
    """Pose la capture de chaine (twouichSetChannel) dans le lecteur TV.

    Le secours anti-pub VaFT (VaftFallback, AdBlockDataSource) lit la chaine
    courante par ce point d'ecriture unique : onCreate (deeplink) et x3
    (zapping). Sans lui, le secours ne s'arme jamais sur TV. Idempotent.
    """
    print("[1c/5] Capture de chaîne du lecteur (secours anti-pub VaFT)")
    player = decoded / "smali/com/s0und/s0undtv/activities/PlayerActivity.smali"
    final = player.read_text(encoding="utf-8").replace("\r\n", "\n")
    original = final
    final = install_early_channel_capture(final)
    if final != original:
        player.write_text(final, encoding="utf-8", newline="\n")
        log("capture posée : PlayerActivity.onCreate + x3 → twouichSetChannel")
    else:
        log("déjà appliqué : capture de chaîne dans le lecteur")

def install_foreground_services(decoded: pathlib.Path) -> None:
    """Déclare les services foreground selon l'usage réellement exécuté."""
    print("[1j/5] Services foreground (dataSync, specialUse)")
    manifest = decoded / "AndroidManifest.xml"
    text = manifest.read_text(encoding="utf-8")
    original = text
    for permission in FGS_PERMISSIONS:
        if f'android:name="{permission}"' not in text:
            anchor = "    <uses-permission "
            if anchor not in text:
                fail("aucune ligne uses-permission dans AndroidManifest.xml")
            text = text.replace(anchor,
                f'    <uses-permission android:name="{permission}"/>' + chr(10) + anchor, 1)
    specs = ((UPDATE_SERVICE, "dataSync", None),
             (NOTIFICATION_SERVICE, "specialUse", SPECIAL_USE_SUBTYPE))
    # L'élément <service> est remplacé EN ENTIER (balise ouvrante, enfants et
    # </service> compris) : ne matcher que la balise ouvrante laissait les
    # enfants d'origine dans le texte → doublons de <property>/</service> à la
    # seconde exécution, manifeste invalide (ParseError, constaté le 04/10).
    # La reconstruction est déterministe : quel que soit l'état d'entrée
    # (auto-fermant, déjà patché, ancien doublon…), la sortie est identique.
    # L'alternative auto-fermante est testée EN PREMIER et reste contrainte
    # par [^>]* : sinon `>.*?</service>` l'emporte sur un tag `/>` et avale
    # les services suivants jusqu'au prochain </service> du manifeste.
    # Les attributs upstream inutiles à la correction (stopWithTask…) sont
    # conservés : on ne touche que exported et foregroundServiceType.
    element_re = re.compile(
        r'<service(?=[\s/>])[^>]*?/>'
        r'|<service(?=[\s/>])[^>]*?>.*?</service>', re.DOTALL)
    for name, fgs_type, subtype in specs:
        matches = [m for m in element_re.finditer(text)
                   if f'android:name="{name}"' in m.group(0).split(">", 1)[0]]
        if len(matches) > 1:
            fail(f"service dupliqué : {name}")
        if matches:
            old = matches[0].group(0)
            start, end = matches[0].span()
        else:
            # Création : le service serait absent du manifeste d'amont. La
            # déclaration est alors posée juste avant </application>.
            old = ""
            close = "</application>"
            if close not in text:
                fail("fin de <application> introuvable dans AndroidManifest.xml")
            start = end = text.index(close)
        opening = (old.split(">", 1)[0] if old
                   else f'        <service android:name="{name}"')
        opening = re.sub(r'\s*/\s*$', "", opening)
        opening = re.sub(r'\s+android:foregroundServiceType="[^"]*"', "", opening)
        opening = re.sub(r'\s+android:exported="[^"]*"', "", opening)
        opening += (f' android:exported="false"'
                    f' android:foregroundServiceType="{fgs_type}"')
        self_closing = not old or old.rstrip().endswith("/>")
        children = ("" if self_closing
                    else old[old.index(">") + 1:old.rfind("</service>")])
        children = re.sub(
            r'<property(?=[\s/>])(?=[^>]*android:name="android.app.PROPERTY_SPECIAL_USE_FGS_SUBTYPE")'
            r'[^>]*?/>|<property(?=[\s/>])(?=[^>]*android:name="android.app.PROPERTY_SPECIAL_USE_FGS_SUBTYPE")'
            r'[^>]*?>.*?</property>', "", children, flags=re.DOTALL)
        children = children.strip()
        if subtype:
            children = (children + chr(10) if children else "") + (
                "<property android:name=" + chr(34)
                + "android.app.PROPERTY_SPECIAL_USE_FGS_SUBTYPE" + chr(34)
                + " android:value=" + chr(34) + subtype + chr(34) + " />")
        if children:
            lines = ["        " + line.strip() + chr(10)
                     for line in children.split(chr(10)) if line.strip()]
            replacement = (opening + ">" + chr(10)
                           + "".join(lines) + "    </service>")
        else:
            replacement = opening + " />"
        if not matches:
            replacement += chr(10)
        text = text[:start] + replacement + text[end:]
    if WORK_FOREGROUND_SERVICE not in text:
        fail("SystemForegroundService WorkManager attendu mais absent du manifeste")
    if text != original:
        manifest.write_text(text, encoding="utf-8")
    result = manifest.read_text(encoding="utf-8")
    for permission in FGS_PERMISSIONS:
        if f'android:name="{permission}"' not in result:
            fail(f"permission foreground absente : {permission}")
    for name, fgs_type in ((UPDATE_SERVICE, "dataSync"),
                           (NOTIFICATION_SERVICE, "specialUse")):
        if not re.search(r'<service\b(?=[^>]*android:name="' + re.escape(name)
                         + r'")(?=[^>]*android:foregroundServiceType="' + fgs_type
                         + r'")[^>]*>', result):
            fail(f"déclaration foreground {name} ({fgs_type}) absente ou incorrecte")
    if ("android.app.PROPERTY_SPECIAL_USE_FGS_SUBTYPE" not in result
            or SPECIAL_USE_SUBTYPE not in result):
        fail("sous-type specialUse NotificationService absent")

def verify_foreground_service_inventory(decoded: pathlib.Path) -> None:
    """Refuse l'oubli d'un nouveau appel startForeground dans le dex."""
    found: set[str] = set()
    for root in (decoded / "smali", decoded / "smali_classes2"):
        if not root.exists():
            continue
        for path in root.rglob("*.smali"):
            source = path.read_text(encoding="utf-8", errors="ignore")
            if "Landroid/app/Service;->startForeground(" in source:
                found.add(path.relative_to(decoded).as_posix())
    expected = {
        "smali_classes2/com/s0und/s0undtv/service/AutoUpdateService.smali",
        "smali_classes2/com/s0und/s0undtv/notification/NotificationService.smali",
        # Le composant WorkManager compte aussi ses deux ponts synthétiques
        # ($a/$b), qui appellent la variante 3 arguments de startForeground
        # pour le compte du même service. Chemins vérifiés dans l'arbre neuf
        # (04/10) : WorkManager vit dans smali.
        "smali/androidx/work/impl/foreground/SystemForegroundService.smali",
        "smali/androidx/work/impl/foreground/SystemForegroundService$a.smali",
        "smali/androidx/work/impl/foreground/SystemForegroundService$b.smali",
    }
    if found != expected:
        fail("inventaire startForeground inattendu : "
             + f"absents={sorted(expected - found)}, nouveaux={sorted(found - expected)}")
    # La bibliothèque WorkManager est présente, mais aucun Worker n'emploie
    # ForegroundInfo/setForeground : son service générique reste sans type.
    for root in (decoded / "smali", decoded / "smali_classes2"):
        if not root.exists():
            continue
        for path in root.rglob("*.smali"):
            source = path.read_text(encoding="utf-8", errors="ignore")
            if ("Landroidx/work/ForegroundInfo;" in source
                    or "Landroidx/work/ListenableWorker;->setForeground" in source
                    or "Landroidx/work/ListenableWorker;->setForegroundAsync" in source):
                fail(f"Worker foreground actif non audité : {path.relative_to(decoded)}")

def install_graft(decoded: pathlib.Path, here: pathlib.Path) -> None:
    print("[1/5] Greffon anti-pub (AdBlockDataSource + PlaylistSanitizer + self-test)")
    src = here / "smali" / GRAFT_DIR
    dst = decoded / "smali_classes2" / GRAFT_DIR
    if not src.is_dir():
        fail(f"greffon absent : {src}")
    dst.mkdir(parents=True, exist_ok=True)
    for f in sorted(src.glob("*.smali")):
        shutil.copy2(f, dst / f.name)
        log(f"copié : {f.name}")

    factory = find_factory(decoded)
    text = factory.read_text(encoding="utf-8")
    if "AdBlockDataSource" in text:
        log("injection déjà présente dans z3/u$b.a()")
        return
    new_text, count = FACTORY_OLD.subn(FACTORY_NEW, text)
    if count != 1:
        fail(f"méthode z3/u$b.a() attendue 1 fois, trouvée {count} fois")
    factory.write_text(new_text, encoding="utf-8")
    log("injecté : z3/u$b.a() renvoie AdBlockDataSource")

def neutralize_firebase(decoded: pathlib.Path) -> None:
    """Désactive les composants Firebase hérités avant tout démarrage Android.

    Les bibliothèques peuvent rester dans le dex (elles font partie du binaire
    upstream), mais aucun provider/service/receiver Firebase ou Measurement ne
    doit être déclaré et aucun identifiant du projet S0und ne doit rester dans
    les ressources. Sans point d'entrée manifeste ni configuration, ces
    bibliothèques sont inertes et ne peuvent pas ouvrir de connexion réseau.
    """
    print("[1b/5] Télémétrie Firebase/Measurement désactivée")
    manifest = decoded / "AndroidManifest.xml"
    text = manifest.read_text(encoding="utf-8")
    text = re.sub(r"(?ms)^        <receiver[^>]*AppMeasurementReceiver[^>]*/>\r?\n", "", text)
    text = re.sub(r"(?ms)^        <service[^>]*AppMeasurement(?:Service|JobService)[^>]*/>\r?\n", "", text)
    text = re.sub(r"(?ms)^        <service[^>]*ComponentDiscoveryService[^>]*>.*?</service>\r?\n", "", text)
    text = re.sub(r"(?ms)^        <provider[^>]*FirebaseInitProvider[^>]*/>\r?\n", "", text)
    manifest.write_text(text, encoding="utf-8")

    strings = decoded / "res" / "values" / "strings.xml"
    text = strings.read_text(encoding="utf-8")
    removed = []
    dropping = False
    for line in text.splitlines():
        if '<string name="' in line and any(
            key in line for key in (
                'google_app_id', 'google_api_key', 'google_crash_reporting_api_key',
                'firebase_database_url', 'com.google.firebase.crashlytics.'
            )
        ):
            dropping = not line.rstrip().endswith('</string>')
            removed.append('')
            continue
        if dropping:
            if '</string>' in line:
                dropping = False
            removed.append('')
            continue
        removed.append(line)
    text = "\n".join(line for line in removed if line != "") + "\n"
    text, _ = re.subn(
        r"(?ms)^    <string name=\"(?:google_app_id|google_crash_reporting_api_key|firebase_database_url|com\\.google\\.firebase\\.crashlytics\\.[^\"]+)\">.*?</string>\\n?",
        "",
        text,
    )
    strings.write_text(text, encoding="utf-8")

    for rel in ("res/raw/firebase_common_keep.xml", "res/raw/firebase_crashlytics_keep.xml"):
        path = decoded / rel
        if path.exists():
            path.unlink()
    public = decoded / "res/values/public.xml"
    if public.is_file():
        text = public.read_text(encoding="utf-8")
        text = "\n".join(line for line in text.splitlines()
                         if not any(name in line for name in (
                             'name="firebase_common_keep"',
                             'name="firebase_crashlytics_keep"',
                             'name="com.google.firebase.crashlytics.mapping_file_id"',
                             'name="com.google.firebase.crashlytics.version_control_info"',
                             'name="firebase_database_url"',
                             'name="google_api_key"',
                             'name="google_app_id"',
                             'name="google_crash_reporting_api_key"',
                         ))) + "\n"
        public.write_text(text, encoding="utf-8")

def disable_remote_config_calls(decoded: pathlib.Path) -> None:
    """Neutralise les appels applicatifs à Firebase Remote Config.

    Le provider manifeste retiré empêche l'initialisation automatique, mais le
    code upstream appelait encore RemoteConfig au démarrage et dans le lecteur.
    Ces appels doivent devenir des no-op : sinon l'app peut planter en cherchant
    un Default FirebaseApp, et aucun trafic ne serait réellement garanti.
    """
    targets = [
        (decoded / "smali/com/s0und/s0undtv/MainApp.smali", "q", "V"),
        (decoded / "smali/com/s0und/s0undtv/activities/PlayerActivity.smali", "J3", "V"),
    ]
    replacement = ".method private {name}()V\n    .locals 0\n    return-void\n.end method"
    for path, name, ret in targets:
        if not path.is_file():
            fail(f"cible Remote Config absente : {path}")
        text = path.read_text(encoding="utf-8")
        # Le test d'idempotence porte sur le CORPS déjà remplacé, pas sur le motif :
        # le motif (méthode … .end method) matche encore après remplacement, donc
        # re.subn renvoyait toujours 1 et l'arbre déjà patché était réécrit à chaque
        # passage — avec les fins de ligne de la plateforme (CRLF sous Windows), ce
        # qui faisait diverger les smali entre le premier et le second passage
        # (constaté le 21/09 en vérifiant l'idempotence du patch).
        noop = replacement.format(name=name)
        if noop in text:
            log(f"déjà appliqué : {path.name}.{name}() sans Remote Config")
            continue
        pattern = rf"(?ms)^\.method private {re.escape(name)}\(\){ret}.*?^\.end method"
        new, count = re.subn(pattern, noop, text, count=1)
        if count == 0:
            fail(f"méthode Remote Config introuvable : {path.name}.{name}()")
        path.write_text(new, encoding="utf-8", newline="\n")
        log(f"désactivé : {path.name}.{name}() (Remote Config)")

def disable_crashlytics_facade(decoded: pathlib.Path) -> None:
    """Rend muet le facade applicatif upstream qui envoyait les erreurs à Crashlytics.

    Retirer seulement le provider ne suffit pas : le code de l'application appelait
    encore P6/e, dont chaque méthode demandait le singleton Firebase et provoquait
    une exception quand l'initialisation était désactivée. Les signatures restent
    intactes pour ne pas modifier les appelants, mais les cinq opérations deviennent
    des no-op locaux.
    """
    path = decoded / "smali_classes2/P6/e.smali"
    if not path.is_file():
        fail(f"facade Crashlytics absent : {path}")
    text = path.read_text(encoding="utf-8")
    pattern = re.compile(r"(?ms)^(\.method public static [a-e]\([^\n]*\)V\r?\n).*?^\.end method")
    def noop(match: re.Match[str]) -> str:
        return match.group(1) + "    .locals 0\n    return-void\n.end method"
    new, count = pattern.subn(noop, text)
    if count != 5:
        fail(f"facade Crashlytics P6/e : 5 méthodes attendues, trouvées {count}")
    if new != text:
        path.write_text(new, encoding="utf-8")
        log("désactivé : P6/e (facade Crashlytics applicative, 5 no-op)")
    else:
        log("déjà appliqué : P6/e (facade Crashlytics muette)")

    # Analytics applicatif : même principe, les signatures restent disponibles
    # mais les événements ne sortent plus de l'application.
    for rel, method_re, label in (
        ("smali_classes2/P6/b.smali", r"public static a", "P6/b.a()"),
        ("smali_classes2/P6/l.smali", r"private static i", "P6/l.i()"),
    ):
        target = decoded / rel
        source = target.read_text(encoding="utf-8")
        method = re.compile(rf"(?ms)^(\.method [^\r\n]*{method_re}[^\r\n]*\r?\n).*?^\.end method")
        rewritten, found = method.subn(
            lambda m: m.group(1) + "    .locals 0\n    return-void\n.end method",
            source,
            count=1,
        )
        if found != 1:
            if "    .locals 0\n    return-void\n.end method" in source:
                log(f"déjà appliqué : {label} (no-op)")
                continue
            fail(f"méthode Analytics introuvable : {rel}")
        target.write_text(rewritten, encoding="utf-8")
        log(f"désactivé : {label} (Analytics no-op)")

def install_selftest(decoded: pathlib.Path) -> None:
    """Branche le self-test sur le démarrage de l'application (une fois par
    processus). Le point d'ancrage est MainApp.onCreate : il existe dans toutes
    les betas, s'exécute avant toute activité et n'exige aucun écran dédié."""
    path = decoded / SELFTEST_PATH
    if not path.is_file():
        fail(f"classe Application introuvable : {SELFTEST_PATH}")
    text = path.read_text(encoding="utf-8")
    if "Lcom/twouich/adblock/SelfTest;" in text:
        log("injection déjà présente dans MainApp.onCreate()")
        return
    new_text, count = APP_ONCREATE.subn(SELFTEST_HOOK, text)
    if count != 1:
        fail(
            "méthode MainApp.onCreate() attendue 1 fois, "
            f"trouvée {count} fois — la cible a changé, adapter patch.py"
        )
    path.write_text(new_text, encoding="utf-8")
    log("injecté : MainApp.onCreate() exécute SelfTest.run()")

def patch_update_version_comparison(decoded: pathlib.Path) -> None:
    path = decoded / "smali_classes2/com/s0und/s0undtv/helpers/a.smali"
    text = path.read_text(encoding="utf-8")
    old = "    const/16 v1, 0x90"
    if UPDATE_VERSION_CALL in text:
        log("déjà appliqué : comparaison avec la version installée")
        return
    if old not in text:
        fail("comparaison de version figée introuvable dans helpers/a.smali")
    text = text.replace(old, UPDATE_VERSION_CALL, 1)
    marker = ".method b()V\n"
    if marker not in text:
        fail("point d'insertion de la méthode de version introuvable")
    text = text.replace(marker, UPDATE_VERSION_METHOD + marker, 1)
    path.write_text(text, encoding="utf-8")
    log("corrigé : l'updater compare désormais la version installée")

def force_stable_channel(decoded: pathlib.Path) -> None:
    """Étape 3b — Toute installation neuve démarre en canal Beta.

    Cause racine (mesurée sur appareil le 16/09) : le socle upstream est un
    build beta, flag gravé `b.a = true`, et MainApp.p() en déduit
    pref_update_channel = "1" au premier lancement. Or le canal Beta ne voit
    que des entrées ReleaseType: 1 — notre publication stable y est muette.
    Remettre le flag à false supprime l'impasse pour les nouveaux utilisateurs
    (les installations existantes gardent leur préférence, c'est voulu).
    """
    path = decoded / BETA_FLAG_PATH
    if not path.is_file():
        fail(f"fichier attendu absent : {BETA_FLAG_PATH}")
    text = path.read_text(encoding="utf-8")
    if BETA_FLAG_NEW in text:
        log("déjà appliqué : flag beta désactivé (canal stable par défaut)")
        return
    # `= false` est la valeur par défaut d'un booléen en Dalvik : apktool ne
    # l'écrit pas quand il redécode un dex déjà patché. Le champ nu (`a:Z`, sans
    # valeur) vaut donc déjà false — c'est l'état d'un arbre reparti de notre
    # dernière release (repli `BASELINE_URL`), et le refuser bloquait tout clone
    # neuf. On l'écrit explicitement : la forme canonique est celle que les
    # contrôles de fin de chaîne exigent.
    bare = re.search(r"(?m)^\.field public static final a:Z\s*$", text)
    if bare:
        path.write_text(
            text[:bare.start()] + BETA_FLAG_NEW + text[bare.end():],
            encoding="utf-8",
        )
        log("appliqué : flag beta désactivé (forme nue du dex redécodé)")
        return
    if BETA_FLAG_OLD not in text:
        fail(f"champ beta introuvable dans {BETA_FLAG_PATH} (attendu : {BETA_FLAG_OLD!r})")
    path.write_text(text.replace(BETA_FLAG_OLD, BETA_FLAG_NEW, 1), encoding="utf-8")
    log("corrigé : le flag beta gravé est désactivé (canal stable par défaut)")

def repoint_updater(decoded: pathlib.Path, apk_name: str) -> None:
    print("[3/5] Mise à jour automatique → dépôt TwouichTV")
    for rel in URL_FILES:
        path = decoded / rel
        if not path.is_file():
            fail(f"fichier attendu absent : {rel}")
        # Couvre github.com/<repo> ET raw.githubusercontent.com/<repo>
        replace_once(
            path,
            UPSTREAM,
            REPO,
            f"{path.name} : URLs de release",
        )

    patch_update_version_comparison(decoded)
    force_stable_channel(decoded)

    service = decoded / "smali_classes2/com/s0und/s0undtv/service/AutoUpdateService.smali"
    if service.is_file():
        desired = f"https://github.com/{REPO}/releases/latest/download/{apk_name}"
        text = service.read_text(encoding="utf-8")
        # Trois états possibles pour cette URL : celle d'amont (cloudns, morte),
        # celle d'une release de CE dépôt qui n'est pas la version construite —
        # c'est le cas du repli `BASELINE_URL`, qui part de la dernière release et
        # cite donc son nom d'APK —, et l'URL cible. Sans le cas intermédiaire,
        # tout clone neuf échouait ici au premier bump.
        published = re.search(
            r"https://github\.com/[^\"\s]+/releases/latest/download/[^\"\s]+\.apk", text
        )
        if desired in text:
            log("déjà appliqué : AutoUpdateService : endpoint cloudns mort")
        elif published:
            service.write_text(
                text[:published.start()] + desired + text[published.end():],
                encoding="utf-8",
            )
            log(f"mis à jour : AutoUpdateService : {published.group(0).rsplit('/', 1)[-1]} → {apk_name}")
        else:
            replace_once(
                service,
                DEAD_UPDATE_URL,
                desired,
                "AutoUpdateService : endpoint cloudns mort",
            )
