"""Etape identite : assets de marque, noms et couleurs, manifeste, pages
embarquees et metadonnees de la page « Application info »."""

from __future__ import annotations

import datetime
import json
import pathlib
import re
import shutil

from patchlib.constants import *
from patchlib.common import *

def replace_in_style(path: pathlib.Path, style: str, old: str, new: str, what: str) -> bool:
    """Remplace un attribut *dans un seul bloc <style name="style">*.

    Le même couple clé/valeur existe dans une dizaine de thèmes : réécrire le
    fichier entier changerait aussi les thèmes que l'utilisateur peut choisir.
    """
    text = path.read_text(encoding="utf-8")
    match = re.search(
        rf'(<style name="{re.escape(style)}"[^>]*>)(.*?)(</style>)', text, re.DOTALL
    )
    if match is None:
        fail(f"style introuvable : {style} dans {path.name}")
    body = match.group(2)
    if new in body and old not in body:
        log(f"déjà appliqué : {what}")
        return False
    if old not in body:
        fail(f"motif introuvable ({what}) dans {path.name} → style {style}")
    path.write_text(text[: match.start(2)] + body.replace(old, new) + text[match.end(2) :],
                    encoding="utf-8")
    log(f"appliqué : {what}")
    return True

def install_branding(decoded: pathlib.Path, here: pathlib.Path, version_name: str,
                     release_date: str) -> dict[str, str]:
    print("[2/5] Identité TwouichTV (écran de démarrage, icônes, bannière, nom)")
    res = here / BRAND_RES
    if not (here / BRAND_JSON).is_file() or not res.is_dir():
        fail(f"assets de marque absents ({here / BRAND_DIR}) — lancer : {BRAND_EMIT}")
    brand = json.loads((here / BRAND_JSON).read_text(encoding="utf-8"))

    # 1. L'arborescence res/ du générateur est recopiée telle quelle : splash,
    #    bannière et icônes de lancement (mêmes noms de fichiers que l'original,
    #    donc aucun renommage de ressource à propager ailleurs).
    copied = 0
    for src in sorted(res.rglob("*")):
        if src.is_file():
            dst = decoded / "res" / src.relative_to(res)
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            copied += 1
    log(f"{copied} assets copiés dans res/ — piste {brand['variant']} « {brand['label']} »")

    # 2. Nom affiché : launcher, réglages, notification.
    strings = decoded / "res" / "values" / "strings.xml"
    replace_once(strings, APP_NAME_OLD, APP_NAME_NEW, "nom de l'application (app_name)")
    replace_once(
        strings,
        "section -> S0undTV. Notifications should be turned ON.",
        "section -> TwouichTV. Notifications should be turned ON.",
        "nom dans le résumé de la notification de test",
    )
    manifest = decoded / "AndroidManifest.xml"
    replace_once(manifest, APP_LABEL_OLD, APP_LABEL_NEW, "libellé de l'application (manifeste)")

    # 3. Plus aucun thème rouge déclaré, et le splash n'emprunte plus le rouge
    #    au thème rouge : la couleur d'accent passe au violet Twitch.
    for old, new in MANIFEST_THEMES:
        replace_once(manifest, old, new, f"manifeste : {old} → {new}")
    replace_in_style(
        decoded / "res" / "values" / "styles.xml",
        SPLASH_THEME,
        "<item name=\"android:colorPrimary\">@color/theme_red</item>",
        "<item name=\"android:colorPrimary\">@color/theme_purple</item>",
        "splash : couleur d'accent rouge → violet Twitch",
    )

    # 4. Palette : l'icône adaptative prenait le rouge de S0und en fond, le thème
    #    « violet » de l'app était le violet Twitch d'avant (#6441a4).
    colors = decoded / "res" / "values" / "colors.xml"
    replace_once(
        colors,
        '<color name="ic_launcher_background">#a30f2c</color>',
        f'<color name="ic_launcher_background">{brand["brand"]}</color>',
        "fond de l'icône adaptative",
    )
    replace_once(colors, '<color name="theme_purple">#6441a4</color>',
                 f'<color name="theme_purple">{brand["brand"]}</color>',
                 "thème violet : teinte Twitch actuelle")
    replace_once(colors, '<color name="theme_purple_bright">#8658db</color>',
                 '<color name="theme_purple_bright">#a970ff</color>',
                 "thème violet : accent clair")

    # 4b. L'accent d'usine est l'index 0 (« Red (default) », prefs_accent_color =
    #     "0") : c'est lui que les installations — neuves comme existantes —
    #     affichent, et c'est le rouge visible sur les cartes focalisées. Plutôt
    #     que de déplacer l'index par défaut (fragile côté smali, et muet pour
    #     les installations existantes qui gardent la valeur sauvegardée), on
    #     recolore la famille theme_red* avec la palette de marque : l'accent
    #     « par défaut » est visuellement Twouich, et le rouge de S0und sort des
    #     couleurs sélectionnables.
    replace_once(
        colors,
        '<color name="theme_red">#a30f2c</color>',
        f'<color name="theme_red">{brand["brand"]}</color>',
        "accent par défaut : theme_red → couleur de marque",
    )
    replace_once(
        colors,
        '<color name="theme_red_bright">#db002c</color>',
        '<color name="theme_red_bright">#a970ff</color>',
        "accent par défaut : theme_red_bright → accent clair",
    )
    replace_once(
        colors,
        '<color name="theme_red_dark">#4d000f</color>',
        f'<color name="theme_red_dark">{brand["brand_dark"]}</color>',
        "accent par défaut : theme_red_dark → fond sombre de marque",
    )
    replace_once(
        colors,
        '<color name="theme_red_main_background">#1f0006</color>',
        '<color name="theme_red_main_background">#130c1f</color>',
        "accent par défaut : theme_red_main_background → fond principal de marque",
    )
    replace_once(
        decoded / "res" / "values" / "arrays.xml",
        "<item>Red (default)</item>",
        "<item>TwouichTV</item>",
        "réglages : libellé de l'accent par défaut",
    )

    # 5. Pages embarquées (À propos / Nouveautés) : fond rouge → fond sombre, et
    #    l'en-tête dit ce qu'est ce build. Fins de ligne canonisées en LF : ces
    #    fichiers sont stockés bruts dans l'APK, et la traduction CRLF (Windows)
    #    / LF (Linux) de Python briserait la reproductibilité inter-plateformes.
    #    Conformité HTML sans impact (CRLF n'est qu'une tolérance d'affichage).
    #    La date affichée est une constante de build (build.sh) — pas today() :
    #    sinon chaque journée de rebuild change les octets du livrable.
    about = decoded / "assets" / "S0undTV_about.html"
    replace_once(about, ABOUT_OLD, ABOUT_NEW, "page À propos : en-tête TwouichTV")
    replace_once(about, "background-color: #a30f2d00;", "background-color: #0e0e10;",
                 "page À propos : fond")
    # L'ancien contact block contenait le Discord et le test beta. Les crédits
    # ci-dessus remplacent cette section : ne laissez pas une page de compatibilité
    # technique devenir une surface de marque ou de support historique.
    about_text = about.read_text(encoding="utf-8")
    about_text = re.sub(r"(?m)^\s*<b>discord:.*?\n", "", about_text)
    about_text = re.sub(r"(?m)^\s*<b>beta:.*?\n", "", about_text)
    # Liens vers les pages légales embarquées (remplacent la ligne « Legal »
    # upstream, qui n'était qu'un disclaimer sans politique de confidentialité).
    LEGAL_BLOCK = (
        "    <a href=\"file:///android_asset/twouich_legal.html\">Mentions légales</a>"
        " &nbsp;·&nbsp; "
        "<a href=\"file:///android_asset/twouich_privacy.html\">"
        "Politique de confidentialité</a>"
    )
    if LEGAL_BLOCK not in about_text:
        about_text = about_text.replace(
            '    <div class="legal">',
            f"{LEGAL_BLOCK}\n    <div class=\"legal\">",
            1,
        )
        if LEGAL_BLOCK not in about_text:
            fail("page À propos : ancre du bloc légal introuvable")
        log("appliqué : page À propos : liens vers les pages légales")
    else:
        log("déjà appliqué : page À propos : liens vers les pages légales")
    about.write_text(about_text.replace("\r\n", "\n"), encoding="utf-8", newline="\n")

    # La « Politique de confidentialité » du menu latéral (MainFragment) ouvre
    # PrivacyPolicyActivity, qui charge une politique upstream en ligne
    # (Google Sites de S0undTV) : hors sujet pour ce fork. On la repointe vers
    # la page locale embarquée — même fenêtre, pas de réseau, contenu Twouich.
    privacy_act = decoded / "smali/com/s0und/s0undtv/activities/PrivacyPolicyActivity.smali"
    replace_once(
        privacy_act,
        'const-string v0, "https://sites.google.com/view/privacy-policy-for-s0undtv/home"',
        'const-string v0, "file:///android_asset/twouich_privacy.html"',
        "PrivacyPolicyActivity : politique Twouich locale au lieu de la page upstream",
    )

    # Injection des pages légales (source = patch/branding/, canonisation LF,
    # cf. plus haut : ces fichiers sont stockés bruts dans l'APK).
    for src_name, dest_rel, what in LEGAL_PAGES:
        src = here / src_name
        if not src.is_file():
            fail(f"source de page légale manquante : {src} — le build refuse d'embarquer une page muette")
        dest = decoded / dest_rel
        dest.write_text(src.read_text(encoding="utf-8").replace("\r\n", "\n"),
                        encoding="utf-8", newline="\n")
        log(f"appliqué : {what} (embarquée)")

    changelog = decoded / "assets" / "S0undTV_changelog.html"
    changelog_new = CHANGELOG_NEW.format(
        version=version_name, date=release_date
    )
    changelog_source = changelog.read_text(encoding="utf-8")
    heading_start = f"<h1>TwouichTV {version_name} ("
    date_start = changelog_source.find(heading_start)
    date_end = changelog_source.find(")</h1>", date_start)
    if date_start >= 0 and date_end >= 0:
        current_heading = changelog_source[date_start + len(heading_start):date_end]
        changelog_updated = (
            changelog_source[:date_start + len(heading_start)]
            + release_date + changelog_source[date_end:]
        )
        if changelog_updated != changelog_source:
            changelog.write_text(changelog_updated, encoding="utf-8", newline="\n")
            log(f"mis à jour : page Nouveautés : date {current_heading} → {release_date}")
        else:
            log("déjà appliqué : page Nouveautés : entrée Twouich")
    elif f"<h1>TwouichTV {version_name}" in changelog_source:
        fail(f"page Nouveautés : date de {version_name} introuvable pour mise à jour")
    else:
        # Un arbre déjà patché par une version ANTÉRIEURE ne contient plus le
        # bloc `beta_144` : c'est exactement le cas du repli `BASELINE_URL`, qui
        # part de notre dernière release publiée — sa page Nouveautés cite SA
        # version (`TwouichTV v1.0.25 (2026.10.24)`). Exiger le bloc d'origine y
        # échouait, donc tout clone neuf (et la CI) tombait ici au premier bump.
        # On réécrit alors le titre de l'entrée TwouichTV existante.
        previous = re.search(
            r"<h1>TwouichTV (v[0-9][^<(]*?) \(([^)]*)\)</h1>", changelog_source
        )
        if previous:
            changelog.write_text(
                changelog_source[:previous.start()]
                + f"<h1>TwouichTV {version_name} ({release_date})</h1>"
                + changelog_source[previous.end():],
                encoding="utf-8", newline="\n",
            )
            log(f"mis à jour : page Nouveautés : {previous.group(1)} → {version_name}")
        else:
            replace_once(
                changelog,
                CHANGELOG_OLD,
                changelog_new,
                "page Nouveautés : entrée TwouichTV",
            )
    replace_once(changelog, "background-color: #a30f2d;", "background-color: #0e0e10;",
                 "page Nouveautés : fond rouge → sombre")
    # Repartir de zéro signifie réellement supprimer l'historique HTML hérité :
    # le changelog ne garde que l'entrée Twouich courante et le lien de crédits
    # vers le projet source.
    changelog_text = changelog.read_text(encoding="utf-8")
    historical = re.search(r"\n\s*<h1>beta_144\b", changelog_text)
    if historical:
        changelog_text = changelog_text[:historical.start()] + "\n</body>\n</html>\n"
    # No inherited support channel or historical invitation survives in the new
    # page; credits point only to the source project above.
    changelog_text = re.sub(r"(?im)^.*(?:discord|discord channel|zmNjK2S).*$\n?", "", changelog_text)
    changelog.write_text(changelog_text.replace("\r\n", "\n"), encoding="utf-8", newline="\n")
    return brand

def check_brand_assets(decoded: pathlib.Path, here: pathlib.Path) -> int:
    """Vérifie que chaque asset émis par le générateur est bien posé dans l'APK,
    octet pour octet. Un APK dont l'écran de démarrage n'a pas été remplacé est le
    pire des cas : il s'installe, démarre, et affiche encore la marque d'avant."""
    res = here / BRAND_RES
    checked = 0
    for src in sorted(res.rglob("*")):
        if not src.is_file():
            continue
        dst = decoded / "res" / src.relative_to(res)
        if not dst.is_file() or dst.stat().st_size != src.stat().st_size:
            fail(f"asset de marque absent ou différent : {dst.relative_to(decoded)}")
        checked += 1
    if checked == 0:
        fail("aucun asset de marque dans l'arbre décodé")
    return checked

def scan_dead_red(decoded: pathlib.Path) -> list[str]:
    """Fichiers d'identité portant encore le rouge de S0und (#a30f2c).

    La palette (`values/colors.xml`, `values/public.xml`) est exclue : la famille
    `theme_red*` y est recolorée par ailleurs (elle porte l'accent par défaut),
    et les identifiants de ressources ne sont pas des chaînes affichées.
    """
    found: list[str] = []
    for root in (decoded / "res", decoded / "assets"):
        for path in sorted(root.rglob("*")):
            if not path.is_file() or path.suffix.lower() not in TEXT_SUFFIXES:
                continue
            rel = path.relative_to(decoded).as_posix()
            if rel.removeprefix("res/") in PALETTE_FILES:
                continue
            if DEAD_RED in path.read_text(encoding="utf-8", errors="ignore").lower():
                found.append(rel)
    return found

def set_manifest_version(decoded: pathlib.Path, code: int, name: str) -> None:
    """apktool 3 sort versionCode/versionName du manifest vers apktool.yml et ne
    les réinjecte pas au build : on les réécrit donc explicitement dans le manifest,
    sinon l'APK produit n'a plus aucune version (installation refusée)."""
    manifest = decoded / "AndroidManifest.xml"
    text = manifest.read_text(encoding="utf-8")
    attrs = f'android:versionCode="{code}" android:versionName="{name}"'
    if attrs in text:
        log("déjà appliqué (manifest)")
        return
    # manifeste déjà porteur d'attributs de version : on les remplace
    new = re.sub(
        r'(\s)android:versionCode="[^"]*"',
        rf'\g<1>android:versionCode="{code}"',
        text,
        count=1,
    )
    new = re.sub(
        r'(\s)android:versionName="[^"]*"',
        rf'\g<1>android:versionName="{name}"',
        new,
        count=1,
    )
    if "android:versionCode" not in new:
        m = re.search(r'(package="[^"]*")', new)
        if not m:
            fail("élément <manifest package=…> introuvable")
        new = new[: m.end()] + " " + attrs + new[m.end() :]
    manifest.write_text(new, encoding="utf-8")
    log(f"manifest : versionCode={code} versionName={name}")

def bump_version(decoded: pathlib.Path, code: int, name: str) -> None:
    print(f"[4/5] Version → {name} (versionCode {code})")
    set_manifest_version(decoded, code, name)
    yml = decoded / "apktool.yml"
    text = yml.read_text(encoding="utf-8")
    if f"versionCode: {code}" in text and f"versionName: {name}" in text:
        log("déjà appliqué")
        return
    new = re.sub(r"(?m)^(\s*versionCode: )[^\r\n]*", rf"\g<1>{code}", text, count=1)
    new = re.sub(r"(?m)^(\s*versionName: )[^\r\n]*", rf"\g<1>{name}", new, count=1)
    if new == text:
        fail("versionInfo introuvable dans apktool.yml")
    yml.write_text(new, encoding="utf-8")
    log(f"versionCode={code} versionName={name}")

def build_time_epoch_ms(release_date: str) -> int:
    """Horodatage « Build time » gravé dans Lcom/s0und/s0undtv/b;->b.

    Affiché par la page « Application info » ET par l'écran debug (Date.toString),
    donc identique des deux côtés. Dérivé de la date de release — constante de
    build (VERSION_RELEASE_DATE de build.sh), jamais today() : l'affichage ne
    doit pas dépendre du jour où l'on recompile, au même titre que les octets.
    """
    try:
        day = datetime.datetime.strptime(release_date, "%Y.%m.%d")
    except ValueError:
        fail(f"--release-date illisible ({release_date!r}) : format attendu AAAA.MM.JJ")
    return int(day.replace(hour=12, tzinfo=datetime.timezone.utc).timestamp()) * 1000

def app_info_targets(code: int, name: str,
                     release_date: str) -> list[tuple[str, str, str, str]]:
    """Les (fichier, motif amont, remplacement, libellé) du correctif.

    Chaque motif est unique dans son fichier (vérifié : un `beta_144` par
    fichier, `const/16 v2, 0x90` distinct du `const/16 v1, 0x90` sans rapport
    de la ligne 1058 de SettingsFragment) : replace_once échoue bruyamment si
    l'amont change, c'est voulu.
    """
    build_time = f"0x{build_time_epoch_ms(release_date):x}"
    version_hex = f"0x{code:x}"
    return [
        # Page « Application info » (Réglages) : nom, code, branche.
        (APP_INFO_SETTINGS, 'const-string v2, "beta_144"',
         f'const-string v2, "{name}"', "Application info : version name"),
        (APP_INFO_SETTINGS, "const/16 v2, 0x90",
         f"const/16 v2, {version_hex}", f"Application info : version code ({code})"),
        (APP_INFO_SETTINGS, f'const-string v2, "STV-64-custom-proxy-servers (729e0f04)"',
         f'const-string v2, "{APP_INFO_BRANCH}"', "Application info : branche"),
        # Date de build (partagée : Réglages + écran debug).
        (APP_INFO_BUILD, "const-wide v1, 0x19b65dac213L",
         f"const-wide v1, {build_time}L", f"Build time → {release_date}"),
        # Écran debug.
        (APP_INFO_DEBUG, 'const-string v1, "Version name: beta_144"',
         f'const-string v1, "Version name: {name}"', "écran debug : version name"),
        (APP_INFO_DEBUG, 'const-string v1, "Version code: 144"',
         f'const-string v1, "Version code: {code}"', f"écran debug : version code ({code})"),
        (APP_INFO_DEBUG, 'const-string v1, "Build branch: STV-64-custom-proxy-servers (729e0f04)"',
         f'const-string v1, "Build branch: {APP_INFO_BRANCH}"', "écran debug : branche"),
        # Bandeau du lecteur.
        (APP_INFO_PLAYER, 'const-string p1, "App version: beta_144 | 144"',
         f'const-string p1, "App version: {name} | {code}"', "lecteur : bandeau de version"),
        # Détection « mise à jour → page Nouveautés » : l'ÉCRITURE (C4) puis la
        # LECTURE (P6/c.b) de la même identité — les deux, ou aucune.
        (APP_INFO_MAIN, 'const-string v2, "beta_144"',
         f'const-string v2, "{name}"', "prefs : identité écrite après mise à jour"),
        (APP_INFO_MAIN, "const/16 v2, 0x90",
         f"const/16 v2, {version_hex}", f"prefs : code écrit après mise à jour ({code})"),
        (APP_INFO_READ, 'const-string v1, "beta_144"',
         f'const-string v1, "{name}"', "détection de mise à jour : identité comparée"),
        (APP_INFO_READ, "const/16 v0, 0x90",
         f"const/16 v0, {version_hex}", f"détection de mise à jour : code comparé ({code})"),
    ]

def patch_app_info(decoded: pathlib.Path, code: int, name: str,
                   release_date: str, previous: tuple[str, int] = ("", 0)) -> None:
    """Réécrit les métadonnées de build gravées en dur dans le smali.

    Les motifs d'amont (`beta_144`, `0x90`) n'existent plus dans un arbre déjà
    livré : le repli `BASELINE_URL` repart de notre dernière release, où ces
    littéraux portent SA version. On accepte donc aussi la forme « greffée par
    la release précédente », dont l'identité est lue dans `apktool.yml` avant le
    bump — et on refuse toujours un motif absent, c'est le signal d'un amont qui
    a changé.
    """
    previous_name, previous_code = previous
    for rel, old, new, what in app_info_targets(code, name, release_date):
        if rel == APP_INFO_BUILD:
            continue  # date de build : gérée ci-dessous
        path = decoded / rel
        text = path.read_text(encoding="utf-8")
        if new in text:
            log(f"déjà appliqué : {what}")
            continue
        # Le littéral d'amont apparaît nu (`"beta_144"`) comme à l'intérieur
        # d'une phrase (`"Version name: beta_144"`, `"… | 144"`) : on propage
        # donc le remplacement dans toute la chaîne, nom puis code.
        candidates = [old]
        if previous_name and previous_name != "beta_144":
            candidates += [c.replace("beta_144", previous_name) for c in candidates]
        if previous_code and previous_code != 144:
            candidates += [
                c.replace(" 0x90", f" 0x{previous_code:x}")
                 .replace(' 144"', f' {previous_code}"')
                for c in candidates
            ]
        for candidate in candidates:
            if text.count(candidate) == 1:
                path.write_text(text.replace(candidate, new, 1), encoding="utf-8")
                log(f"appliqué : {what}")
                break
        else:
            fail(f"motif introuvable ({what}) dans {path} — la cible a changé, adapter patch.py")
    # La date de build n'est pas gravée en clair : c'est un epoch. On la
    # reconstruit donc à partir de la seule constante lisible dans <clinit>, ce
    # qui rend le correctif tolérant à un VERSION_RELEASE_DATE changé sans bump
    # de version (l'arbre réutilisé garde l'ancienne date, et le motif amont
    # n'y est plus — replace_once échouerait à juste titre mais sans être
    # exact : le problème serait la date, pas « la cible a changé »).
    build_file = decoded / APP_INFO_BUILD
    text = build_file.read_text(encoding="utf-8")
    want = f"const-wide v1, 0x{build_time_epoch_ms(release_date):x}L"
    found = re.search(r"const-wide v1, 0x[0-9a-f]+L", text)
    if not found:
        fail(f"constante de date de build introuvable dans {APP_INFO_BUILD}")
    if found.group(0) == want:
        log(f"déjà appliqué : Build time → {release_date}")
        return
    build_file.write_text(text.replace(found.group(0), want, 1), encoding="utf-8")
    log(f"appliqué : Build time {found.group(0)} → {want}")
