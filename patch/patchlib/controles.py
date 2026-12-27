"""Etape controles : verification de l'arbre decode apres toutes les greffes.

Chaque controle vit dans une fonction `check_*` nommee : elle rend le nombre de
verifications qu'elle ajoute et echoue bruyamment (`fail`) a la premiere
regression. `verify()` n'est que l'enchainement ordonne de ces controles et
`_check_registre()` refuse au build un `check_*` oublie.

Version TV seule : plus aucun controle de la couche telephone ; `check_no_phone`
verifie au contraire qu'aucune trace de cette couche n'est revenue.
"""

from __future__ import annotations

import ast
import inspect
import pathlib
import textwrap

from patchlib.constants import *
from patchlib.common import *
from patchlib.identite import app_info_targets, check_brand_assets, scan_dead_red

# Fichiers de l'arbre lus par plusieurs controles.
_PLAYER_SMALI = "smali/com/s0und/s0undtv/activities/PlayerActivity.smali"

# Marqueurs de la couche telephone retiree (v1.0.34) : ni smali, ni layout,
# ni ressource de l'arbre ne doit plus en porter.
_PHONE_MARKERS = ("twouich_phone", "twouich_emote", "twouich_ic_",
                  "twouich_chat_", "twouichPhone")


def _read(decoded: pathlib.Path, rel: str) -> str:
    """Texte UTF-8 d'un fichier de l'arbre decode."""
    return (decoded / rel).read_text(encoding="utf-8")


def _needle_targets(brand: dict[str, str]) -> list[tuple[str | None, str]]:
    """Paires (fichier de l'arbre, ou None pour la fabrique ; texte attendu)."""
    return [
        (None, "AdBlockDataSource"),  # fabrique : chemin variable (voir find_factory)
        ("smali_classes2/com/twouich/adblock/AdBlockDataSource.smali", "PROXY_HOST"),
        ("smali_classes2/com/twouich/adblock/PlaylistSanitizer.smali", "stitched-ad"),
        ("smali_classes2/com/twouich/adblock/SelfTest.smali", "SELFTEST"),
        ("smali_classes2/com/twouich/adblock/SelfTest$Fake.smali", "Lz3/l;"),
        (SELFTEST_PATH, "SelfTest;->run()V"),
        ("smali_classes2/com/s0und/s0undtv/helpers/UpdateHelper.smali", f"raw.githubusercontent.com/{REPO}"),
        ("smali_classes2/com/s0und/s0undtv/helpers/a.smali", f"github.com/{REPO}/releases/download/"),
        ("smali_classes2/com/s0und/s0undtv/helpers/a.smali", "PackageManager;->getPackageInfo"),
        (_PLAYER_SMALI, "AdBlockDataSource;->twouichSetChannel(Ljava/lang/String;)V"),
        (BETA_FLAG_PATH, BETA_FLAG_NEW),
        ("res/values/strings.xml", APP_NAME_NEW),
        ("AndroidManifest.xml", APP_LABEL_NEW),
        ("res/drawable/s0undtv_logo_with_text_2.xml", "@drawable/twouich_splash"),
        ("res/values/colors.xml", f'<color name="ic_launcher_background">{brand["brand"]}</color>'),
        ("res/values/colors.xml", f'<color name="theme_red">{brand["brand"]}</color>'),
        ("res/values/arrays.xml", "<item>TwouichTV</item>"),
        ("assets/S0undTV_about.html", "TwouichTV"),
        ("assets/S0undTV_changelog.html", "TwouichTV"),
        ("assets/twouich_legal.html", "Mentions légales"),
        ("assets/twouich_privacy.html", "Politique de confidentialité"),
        ("assets/S0undTV_about.html", "twouich_legal.html"),
        ("smali/com/s0und/s0undtv/activities/PrivacyPolicyActivity.smali",
         "twouich_privacy.html"),
        ("smali_classes2/P6/e.smali", "return-void"),
        ("smali_classes2/P6/b.smali", "return-void"),
        ("smali_classes2/P6/l.smali", "return-void"),
        # Services de premier plan : types et permissions exigés par Android 14+.
        ("AndroidManifest.xml", "android.permission.FOREGROUND_SERVICE_DATA_SYNC"),
        ("AndroidManifest.xml", "android.permission.FOREGROUND_SERVICE_SPECIAL_USE"),
        ("AndroidManifest.xml", SPECIAL_USE_SUBTYPE),
        ("AndroidManifest.xml", 'android:foregroundServiceType="dataSync"'),
        ("AndroidManifest.xml", 'android:foregroundServiceType="specialUse"'),
    ]


def check_needles(decoded: pathlib.Path, brand: dict[str, str]) -> int:
    """Chaque fichier cite existe et porte le texte attendu (marque, smali, manifeste)."""
    checks = 0
    for rel_or_marker, needle in _needle_targets(brand):
        if rel_or_marker is None:
            path = find_factory(decoded)
        else:
            path = decoded / rel_or_marker
        if not path.is_file() or needle not in path.read_text(encoding="utf-8"):
            fail(f"contrôle échoué : {needle!r} absent de {path.relative_to(decoded)}")
        checks += 1
    return checks


def check_app_info(decoded: pathlib.Path, args) -> int:
    checks = 0
    # Métadonnées « Application info » : la page ne lit pas le manifeste, elle
    # lit des littéraux du smali. Le build doit en porter la version ACTUELLE
    # sur ses six surfaces, et plus aucune trace du build amont. P6/c (lecture
    # du comparateur de mise à jour) doit porter la MÊME identité que
    # MainFragment (écriture), sinon la page « Nouveautés » ne s'ouvre plus
    # après une mise à jour.
    for rel, _old, new, what in app_info_targets(args.version_code, args.version_name,
                                                 args.release_date):
        src = (decoded / rel).read_text(encoding="utf-8")
        if new not in src:
            fail(f"contrôle échoué : {what} absent de {rel} (attendu {new!r})")
        checks += 1
    for rel in APP_INFO_PATHS:
        src = (decoded / rel).read_text(encoding="utf-8")
        for literal in APP_INFO_UPSTREAM_LITERALS:
            if literal in src:
                fail(f"contrôle échoué : {rel} porte encore le build amont ({literal})")
            checks += 1
    return checks


def check_no_phone(decoded: pathlib.Path) -> int:
    """La couche telephone retiree (v1.0.34) n'a laisse aucune trace dans l'arbre."""
    checks = 0
    # 1. Aucun paquet smali `com/twouich/phone` (ChannelSkin, EmotePicker, etc.).
    leftovers = [str(p.relative_to(decoded))
                 for p in sorted(decoded.glob("smali*/com/twouich/phone*"))]
    if leftovers:
        fail("contrôle échoué : classes de la couche telephone presentes : "
             + ", ".join(leftovers))
    checks += 1
    # 2. Nos greffons telephone (service de veille, tap → clic) ont disparu.
    for name in ("PlayerKeepAlive.smali", "TapClick.smali"):
        if (decoded / "smali_classes2" / GRAFT_DIR / name).exists():
            fail(f"contrôle échoué : greffon telephone encore present : {name}")
        checks += 1
    # 3. Le lecteur est celui de l'amont : aucun de nos crochets telephone.
    player = _read(decoded, _PLAYER_SMALI)
    for needle in ("twouichPhone", "twouichChat", "twouichTvInterface",
                   "Lcom/twouich/phone/"):
        if needle in player:
            fail(f"contrôle échoué : PlayerActivity porte encore la greffe telephone "
                 f"({needle})")
        checks += 1
    # 4. Aucune ressource telephone dans res/ (layouts, drawables, couleurs).
    hits: list[str] = []
    for path in sorted((decoded / "res").rglob("*")):
        if not path.is_file() or path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for marker in _PHONE_MARKERS:
            if marker in text:
                hits.append(f"{path.relative_to(decoded).as_posix()}:{marker}")
    if hits:
        fail("contrôle échoué : ressources de la couche telephone presentes : "
             + ", ".join(hits[:6]))
    checks += 1
    # 5. Le manifeste ne declare plus le PiP telephone ni sa permission media.
    manifest = _read(decoded, "AndroidManifest.xml")
    for needle in ("supportsPictureInPicture", "PlayerKeepAlive",
                   "FOREGROUND_SERVICE_MEDIA_PLAYBACK"):
        if needle in manifest:
            fail(f"contrôle échoué : manifeste porteur d'un reliquat telephone "
                 f"({needle})")
        checks += 1
    return checks


def check_manifest_fgs(decoded: pathlib.Path) -> int:
    """Services de premier plan : leurs declarations sont uniques et typées."""
    checks = 0
    manifest = _read(decoded, "AndroidManifest.xml")
    for name in (UPDATE_SERVICE, NOTIFICATION_SERVICE):
        occurrences = manifest.count(f'android:name="{name}"')
        if occurrences != 1:
            fail(f"contrôle échoué : service {name} declare {occurrences} fois "
                 "dans le manifeste (attendu 1)")
        checks += 1
    if WORK_FOREGROUND_SERVICE not in manifest:
        fail("contrôle échoué : SystemForegroundService WorkManager absent du manifeste")
    checks += 1
    return checks


def check_brand(decoded: pathlib.Path, here: pathlib.Path) -> int:
    """Assets de marque copies dans l'arbre (identite visuelle) ; rend leur nombre."""
    return check_brand_assets(decoded, here)


def check_dead_red(decoded: pathlib.Path) -> int:
    """Aucun visuel de l'arbre ne porte plus le rouge S0und (1 verification)."""
    checks = 0
    logos = scan_dead_red(decoded)
    if logos:
        fail("le rouge de S0und subsiste sur : " + ", ".join(logos))
    checks += 1
    return checks


def _check_registre() -> None:
    """Chaque controle `check_*` de ce module est appele par verify() (0 verification).

    Sans ce garde-fou, un controle ajoute mais oublie dans verify() ferait
    baisser le compte du build sans autre bruit qu'un nombre plus petit. Les
    appels sont lus dans l'AST de verify() : une mention en commentaire ou en
    docstring ne compte pas.
    """
    arbre = ast.parse(textwrap.dedent(inspect.getsource(verify)))
    appeles = {
        n.func.id for n in ast.walk(arbre)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
    }
    orphelins = sorted(
        nom for nom, obj in globals().items()
        if nom.startswith("check_") and inspect.isfunction(obj)
        and getattr(obj, "__module__", "") == __name__
        and nom not in appeles
    )
    if orphelins:
        fail("contrôle échoué : controle(s) defini(s) dans controles.py mais pas "
             "appele(s) par verify() : " + ", ".join(orphelins))


def verify(decoded: pathlib.Path, here: pathlib.Path,
           brand: dict[str, str], args) -> int:
    """Rejoue tous les controles de l'arbre et rend le nombre de verifications.

    Enchaine les controles nommes `check_*` ci-dessus : chacun rend le nombre
    de verifications qu'il ajoute et echoue (`fail`) a la premiere regression.
    """
    print("[3/3] Contrôles")
    _check_registre()
    checks = 0
    checks += check_needles(decoded, brand)
    checks += check_app_info(decoded, args)
    checks += check_no_phone(decoded)
    checks += check_manifest_fgs(decoded)
    assets = check_brand(decoded, here)
    checks += assets
    checks += check_dead_red(decoded)
    log(f"{checks} contrôles OK ({assets} assets de marque + 1 balayage du rouge)")
    return checks
