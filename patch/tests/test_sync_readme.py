"""sync-readme.py : bloc d'installation publié ou local, jamais d'URL en l'air.

Teste le générateur `patch/sync-readme.py` sans toucher aux README réels :
  - version absente de update.json → « Version locale, non publiée » (FR) /
    « Local, unpublished build » (EN), aucune URL de release ;
  - version présente dans update.json → lien vers l'asset du tag ;
  - update.json absent ou illisible → traitée comme non publiée ;
  - fix_link_block bascule dans les deux sens (publication, retrait), converge
    et retire une ligne possédée en double ;
  - --check refuse une URL de release pour une version non publiée (FR et EN),
    et refuse la phrase locale quand la version est publiée (FR et EN) ;
  - version_positions lit la version dans les deux formes de ligne ;
  - chaque image locale citée en Markdown `![…](…)` ou en HTML
    `<img src=…>` dans les README existe sur disque et README.md et
    README.en.md citent la même liste (images distantes ignorées ; absente,
    manquante d'un côté ou ordre différent → écart signalé) — le même
    contrôle est porté par --check de patch/sync-readme.py (source de
    vérité des helpers).
  - les README réels restent verts, sans URL de release hors publication, et
    leurs images locales existent avec la même liste en FR et EN.

Aucun numéro de version n'est codé en dur : l'entrée « locale » est la plus
récente du CHANGELOG, l'entrée « publiée » est la première des précédentes
citée dans update.json. Le test survit donc au prochain bump de version.
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import pathlib
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "sync_readme", ROOT / "patch" / "sync-readme.py"
)
sync = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(sync)

problems: list[str] = []


def expect(condition: bool, message: str) -> None:
    print(f"{'OK  ' if condition else 'KO  '} {message}")
    if not condition:
        problems.append(message)


def synthetic_readme(entry: dict) -> tuple[list[str], list[str]]:
    """README FR et EN minimaux, cohérents avec l'état courant simulé."""
    newest = entry["version"]
    fr_link, fr_adb = sync.fr_link_lines(newest)
    en_link, en_adb = sync.en_link_lines(newest)
    fr = ["# Twouich", "", "## Installation", "", fr_link, "", "```bash", fr_adb, "```", ""]
    fr += sync.newest_section_fr(entry)
    en = ["# Twouich", "", "## Installation", "", en_link, "", "```bash", en_adb, "```", ""]
    en += sync.newest_section_en(entry)
    return fr, en


def run_check(fr_lines: list[str], en_lines: list[str], entries: list[dict],
              root: pathlib.Path = ROOT) -> tuple[int, str]:
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        code = sync.check(fr_lines, en_lines, entries, root)
    return code, buffer.getvalue()


entries = sync.parse_changelog(sync.CHANGELOG_PATH.read_text(encoding="utf-8"))
real_published = sync.published_versions()
entry_local = entries[0]
local_version = entry_local["version"]
candidates = [e for e in entries[1:] if e["version"] in real_published]
if not candidates:
    candidates = entries[1:2]
entry_published = candidates[0]
published_version = entry_published["version"]
# La publication est simulée : la traduction EN doit exister pour l'entrée
# publiée choisie (elle existe pour toutes les releases ; filet pour un bump).
sync.WHATS_NEW_EN.setdefault(published_version, ["Synthetic entry for the test."])
expect(local_version != published_version and bool(local_version) and bool(published_version),
       f"entrées de test : {local_version} (plus récente) et {published_version} (publiée)")

with tempfile.TemporaryDirectory() as tmp:
    update_json = pathlib.Path(tmp) / "update.json"
    sync.UPDATE_JSON_PATH = update_json

    def set_published(versions: list[str]) -> None:
        update_json.write_text(
            json.dumps([{"VersionName": v} for v in versions], ensure_ascii=False),
            encoding="utf-8",
        )

    # ── 1. Version la plus récente absente de update.json : build local ──────
    set_published([published_version])
    expect(not sync.is_published(local_version),
           f"{local_version} absente de update.json → non publiée")
    expect(sync.is_published(published_version),
           f"{published_version} présente dans update.json → publiée")

    fr_link, fr_adb = sync.fr_link_lines(local_version)
    en_link, en_adb = sync.en_link_lines(local_version)
    expect("releases/download" not in fr_link and "http" not in fr_link
           and fr_link.startswith("Version locale, non publiée")
           and f"Twouich_{local_version}.apk" in fr_link,
           "FR non publiée : phrase « Version locale, non publiée », aucune URL")
    expect(en_link.startswith("Local, unpublished build")
           and "releases/download" not in en_link and "http" not in en_link
           and f"Twouich_{local_version}.apk" in en_link,
           "EN non publiée : phrase « Local, unpublished build », aucune URL")
    expect(fr_adb == f"adb install -r Twouich_{local_version}.apk"
           and en_adb == fr_adb,
           "commande adb install -r identique dans les deux langues")

    fr_lines, en_lines = synthetic_readme(entry_local)
    code, output = run_check(fr_lines, en_lines, [entry_local])
    expect(code == 0, "README locaux cohérents : --check vert")

    # ── 2. Version publiée : lien vers l'asset du tag ────────────────────────
    pub_fr, pub_adb = sync.fr_link_lines(published_version)
    pub_en, _ = sync.en_link_lines(published_version)
    url = f"https://github.com/{sync.REPO}/releases/download/{published_version}/Twouich_{published_version}.apk"
    expect(f"Télécharger [`Twouich_{published_version}.apk`]({url}) depuis la release publiée." == pub_fr,
           "FR publiée : lien exact vers l'asset de la release")
    expect(f"Download [`Twouich_{published_version}.apk`]({url}) from the published release." == pub_en,
           "EN publiée : lien exact vers l'asset de la release")
    expect(pub_adb == f"adb install -r Twouich_{published_version}.apk",
           "commande adb de la version publiée")
    fr_pub_lines, en_pub_lines = synthetic_readme(entry_published)
    code, output = run_check(fr_pub_lines, en_pub_lines, [entry_published])
    expect(code == 0, "README publiés cohérents : --check vert")

    # ── 3. --check refuse une URL de release pour une version non publiée ────
    set_published([published_version])
    local_url = (f"https://github.com/{sync.REPO}/releases/download/{local_version}/"
                 f"Twouich_{local_version}.apk")
    leaked_fr = list(fr_lines)
    leaked_fr[4] = (f"Télécharger [`Twouich_{local_version}.apk`]({local_url}) "
                    "depuis la release publiée.")
    code, output = run_check(leaked_fr, en_lines, [entry_local])
    expect(code == 1 and f"URL de release pour {local_version}" in output
           and "README.md" in output,
           f"ligne publiée FR alors que {local_version} n'est pas dans update.json → --check rouge")
    leaked_en = list(en_lines)
    leaked_en[4] = (f"Download [`Twouich_{local_version}.apk`]({local_url}) "
                    "from the published release.")
    code, output = run_check(fr_lines, leaked_en, [entry_local])
    expect(code == 1 and f"URL de release pour {local_version}" in output
           and "README.en.md" in output,
           f"ligne publiée EN alors que {local_version} n'est pas dans update.json → --check rouge")
    leaked_body = fr_lines + [f"Voir {local_url} pour l'APK."]
    code, output = run_check(leaked_body, en_lines, [entry_local])
    expect(code == 1 and f"URL de release pour {local_version}" in output,
           "URL de release cachée dans le corps du README → --check rouge")

    # ── 4. --check refuse la phrase locale pour une version publiée ──────────
    local_fr = list(fr_pub_lines)
    local_fr[4] = sync.FR_LOCAL_SENTENCE.format(apk=f"Twouich_{published_version}.apk")
    code, output = run_check(local_fr, en_pub_lines, [entry_published])
    expect(code == 1 and "bloc d'installation" in output,
           "phrase locale FR alors que la version est publiée → --check rouge")
    local_en = list(en_pub_lines)
    local_en[4] = sync.EN_LOCAL_SENTENCE.format(apk=f"Twouich_{published_version}.apk")
    code, output = run_check(fr_pub_lines, local_en, [entry_published])
    expect(code == 1 and "bloc d'installation" in output,
           "phrase locale EN alors que la version est publiée → --check rouge")

    # ── 5. update.json absent ou illisible : tout est local ──────────────────
    update_json.unlink()
    expect(sync.published_versions() == set()
           and "releases/download" not in sync.fr_link_lines(published_version)[0],
           "update.json absent → aucune version publiée, pas d'URL")
    update_json.write_text("{ pas du json", encoding="utf-8")
    expect(sync.published_versions() == set()
           and "releases/download" not in sync.en_link_lines(local_version)[0],
           "update.json illisible → aucune version publiée, pas d'URL")

    # ── 6. fix_link_block bascule dans les deux sens, sans doublon ───────────
    local_line = sync.FR_LOCAL_SENTENCE.format(apk=f"Twouich_{local_version}.apk")
    published_line = (f"Télécharger [`Twouich_{local_version}.apk`]({local_url}) "
                      "depuis la release publiée.")
    set_published([published_version])
    lines = sync.fix_link_block(list(fr_lines), local_version, sync.FR_LINK_RE,
                                sync.fr_link_lines, "README.md")
    expect(lines[4] == local_line,
           "fix_link_block garde la forme locale tant que la version n'est pas publiée")
    set_published([local_version])
    lines = sync.fix_link_block(lines, local_version, sync.FR_LINK_RE,
                                sync.fr_link_lines, "README.md")
    expect(lines[4] == published_line,
           "fix_link_block passe à la forme publiée quand update.json cite la version")
    again = sync.fix_link_block(list(lines), local_version, sync.FR_LINK_RE,
                                sync.fr_link_lines, "README.md")
    expect(again == lines, "fix_link_block est idempotent")
    set_published([published_version])
    lines = sync.fix_link_block(lines, local_version, sync.FR_LINK_RE,
                                sync.fr_link_lines, "README.md")
    expect(lines[4] == local_line
           and lines[7] == f"adb install -r Twouich_{local_version}.apk",
           "fix_link_block revient à la forme locale si la version n'est plus publiée")

    # Deux lignes possédées (ancienne ligne publiée + ligne locale) : la
    # première est mise à la forme attendue, le doublon disparaît, --check vert.
    duplicated = list(fr_lines)
    duplicated.insert(4, published_line)
    fixed = sync.fix_link_block(duplicated, local_version, sync.FR_LINK_RE,
                                sync.fr_link_lines, "README.md")
    owned = [l for l in fixed if sync.FR_LINK_RE.match(l)]
    expect(owned == [local_line]
           and f"adb install -r Twouich_{local_version}.apk" in fixed,
           "ligne possédée en double : fix_link_block garde une seule ligne, à la forme attendue")
    code, output = run_check(fixed, en_lines, [entry_local])
    expect(code == 0, "README réparé d'une ligne en double : --check vert")

    # ── 7. version_positions lit la version dans les deux formes ─────────────
    for label, link_line in (("publiée", published_line), ("locale", local_line)):
        probe = [link_line, f"adb install -r Twouich_{local_version}.apk",
                 f"## Nouveautés {local_version}"]
        versions = [v for _, v in sync.version_positions(probe)]
        expect(versions == [local_version, local_version, local_version],
               f"version_positions lit la version sur la ligne {label} et la commande adb")

    # ── 8. Images locales : présentes sur disque, même liste FR et EN ────────
    img_fr = ["![Splash](images/splash-twouich.jpg)", "![Accueil](images/accueil-twouich.jpg)"]
    img_en = ["![Splash](images/splash-twouich.jpg)", "![Home](images/accueil-twouich.jpg)"]
    expect(sync.image_problems(img_fr, img_en, ROOT) == [],
           "images locales présentes et mêmes chemins FR/EN : aucun écart")
    expect(sync.image_problems(
               ["![CI](https://example.org/badge.svg)", "![Badge](//example.org/b.svg)"],
               [], ROOT) == [],
           "les images distantes (URL) ne comptent pas comme images locales")
    expect(sync.local_images(["![Accueil](images/accueil-twouich.jpg \"titre\")",
                         "![Chemin](<images/foo bar.jpg>)"])
           == ["images/accueil-twouich.jpg", "images/foo bar.jpg"],
           "images Markdown en ligne : titre entre guillemets et chemin entre chevrons reconnus")
    both_missing = sync.image_problems(
        ["![Absent](images/absent.jpg)"], ["![Absent](images/absent.jpg)"], ROOT)
    expect(len(both_missing) == 2
           and all("absente du disque" in p for p in both_missing)
           and not any("ne citent pas la même liste" in p for p in both_missing),
           "image absente des deux README au même chemin → deux absences, pas d'écart de liste")
    expect(any("nombre d'occurrences différent" in p
               for p in sync.image_problems(
                   ["![A](images/splash-twouich.jpg)", "![A](images/splash-twouich.jpg)"],
                   ["![A](images/splash-twouich.jpg)"], ROOT)),
           "même chemin deux fois en FR, une fois en EN → nombre d'occurrences signalé")
    expect(sync.local_images([
               '<img src="images/splash-twouich.jpg" alt="Splash">',
               "<IMG SRC='images/accueil-twouich.jpg'>",
               "<img alt=x src=images/maj-dialogue.jpg>",
               '<img src="https://example.org/badge.svg">',
               "<img src='//example.org/b.svg'>",
           ]) == ["images/splash-twouich.jpg", "images/accueil-twouich.jpg",
                  "images/maj-dialogue.jpg"],
           "images HTML <img src=…> : guillemets doubles/simples/sans, casse et attributs reconnus ; URL ignorées")
    expect(sync.local_images(
               ['<img data-src="images/foo.jpg" src="images/splash-twouich.jpg">'])
           == ["images/splash-twouich.jpg"],
           "attribut data-src ignoré : seul src compte")
    expect(sync.local_images(['<img alt="a > b" src="images/splash-twouich.jpg">'])
           == ["images/splash-twouich.jpg"],
           "balise HTML avec « > » dans un attribut antérieur : src toujours lu")
    expect(sync.local_images(['<img src=" images/splash-twouich.jpg ">'])
           == ["images/splash-twouich.jpg"],
           "src entre guillemets avec espaces autour : chemin normalisé")
    expect(sync.local_images(
               ['<img alt="![x](images/fantome.jpg)" src="images/splash-twouich.jpg">'])
           == ["images/splash-twouich.jpg"],
           "syntaxe Markdown dans un attribut HTML : pas d'image fantôme")
    expect(sync.local_images([
               '![A](images/splash-twouich.jpg) <img src="images/accueil-twouich.jpg"> '
               '![B](images/maj-dialogue.jpg)'])
           == ["images/splash-twouich.jpg", "images/accueil-twouich.jpg",
               "images/maj-dialogue.jpg"],
           "images Markdown et HTML mêlées : ordre d'apparition conservé")
    html_missing = sync.image_problems(
        ['<img src="images/absent.jpg">'], ['<img src="images/absent.jpg">'], ROOT)
    expect(len(html_missing) == 2
           and all("absente du disque" in p and "images/absent.jpg" in p
                   for p in html_missing),
           "image HTML absente du disque → écart signalé dans chaque README")
    expect(any("FR seulement" in p and "images/maj-dialogue.jpg" in p
               for p in sync.image_problems(
                   ['<img src="images/maj-dialogue.jpg">'], [], ROOT)),
           "image HTML citée seulement en FR → listes différentes signalées")
    expect(any("EN seulement" in p and "images/maj-installeur.jpg" in p
               for p in sync.image_problems(
                   [], ['<img src="images/maj-installeur.jpg">'], ROOT)),
           "image HTML citée seulement en EN → listes différentes signalées")
    html_root = pathlib.Path(tmp) / "html-root"
    (html_root / "images").mkdir(parents=True)
    (html_root / "images" / "capture-html.jpg").write_bytes(b"jpg")
    html_syn_fr, html_syn_en = synthetic_readme(entry_local)
    code, output = run_check(html_syn_fr + ['<img src="images/capture-html.jpg">'],
                             html_syn_en, [entry_local], html_root)
    expect(code == 1 and "FR seulement" in output
           and "images/capture-html.jpg" in output,
           "image HTML existante citée seulement en FR → --check rouge (code 1)")

    # ── 9. README réels : --check reste vert, aucune URL hors publication ────
    sync.UPDATE_JSON_PATH = ROOT / "update.json"
    newest_real = entries[0]["version"]
    fr_real = sync.README_PATH.read_text(encoding="utf-8").replace("\r\n", "\n").split("\n")
    en_real = sync.README_EN_PATH.read_text(encoding="utf-8").replace("\r\n", "\n").split("\n")
    code, output = run_check(fr_real, en_real, entries)
    expect(code == 0, "README FR et EN du dépôt alignés sur le CHANGELOG (--check vert)")
    # Cas négatifs via --check (code 1) sur les README réels.
    fr_absent = [l.replace("images/splash-twouich.jpg", "images/absent.jpg")
                 for l in fr_real]
    code, output = run_check(fr_absent, en_real, entries)
    expect(code == 1 and "absente du disque" in output
           and "images/absent.jpg" in output,
           "image locale absente du disque → --check rouge (code 1)")
    en_drop = [l for l in en_real if "images/maj-installeur.jpg" not in l]
    code, output = run_check(fr_real, en_drop, entries)
    expect(code == 1 and "ne citent pas la même liste" in output
           and "images/maj-installeur.jpg" in output,
           "image citée seulement en FR → --check rouge (code 1)")
    fr_drop = [l for l in fr_real if "images/maj-installeur.jpg" not in l]
    code, output = run_check(fr_drop, en_real, entries)
    expect(code == 1 and "EN seulement" in output
           and "images/maj-installeur.jpg" in output,
           "image citée seulement en EN → --check rouge (code 1)")
    i_reg = next(i for i, l in enumerate(en_real)
                    if "images/reglage-accent-twouich.jpg" in l)
    i_maj = next(i for i, l in enumerate(en_real) if "images/maj-dialogue.jpg" in l)
    en_order = list(en_real)
    en_order[i_reg], en_order[i_maj] = en_order[i_maj], en_order[i_reg]
    code, output = run_check(fr_real, en_order, entries)
    expect(code == 1 and "ordre différent" in output,
           "même image dans un autre ordre → --check rouge (code 1)")
    fr_html_absent = fr_real + ['<img src="images/absent.jpg" alt="Absent">']
    en_html_absent = en_real + ['<img src="images/absent.jpg" alt="Absent">']
    code, output = run_check(fr_html_absent, en_html_absent, entries)
    expect(code == 1 and "absente du disque" in output
           and "images/absent.jpg" in output,
           "image HTML absente du disque → --check rouge (code 1)")
    fr_html_only = fr_real + ['<img src="images/html-seule.jpg">']
    code, output = run_check(fr_html_only, en_real, entries)
    expect(code == 1 and "FR seulement" in output
           and "images/html-seule.jpg" in output,
           "image HTML citée seulement en FR → --check rouge (code 1)")
    if not sync.is_published(newest_real):
        real_url = (f"https://github.com/{sync.REPO}/releases/download/{newest_real}/"
                    f"Twouich_{newest_real}.apk")
        expect(real_url not in "\n".join(fr_real + en_real),
               f"README réels : aucune URL de release pour {newest_real} non publiée")

print(f"{len(problems)} problème(s)" if problems
      else "OK — sync-readme : publication, mode local et images des README conformes")
sys.exit(1 if problems else 0)
