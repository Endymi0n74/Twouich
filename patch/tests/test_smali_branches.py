#!/usr/bin/env python3
"""
test_smali_branches.py — garde-fou sur les branchements de notre smali.

Pourquoi ce test existe
-----------------------
Le 2026-09-15, la lecture etait cassee sur appareil pour deux raisons qui ne
pouvaient PAS etre vues par test_sanitizer.py (qui teste un miroir Python) :

  1. `if-nez` avait ete ecrit la ou il fallait `if-eqz` (et inversement) dans
     PlaylistSanitizer.a : les vraies playlists repartaient intactes, pubs
     comprises.  2. `if-gez` / `if-gtz` avaient ete lus comme " < 0 " / " > 0 " alors que
     le bytecode Dalvik definit :
         if-ltz -> v <  0        if-gez -> v >= 0
         if-gtz -> v >  0        if-lez -> v <= 0
     Resultat : la boucle de lecture s'arretait des le premier octet recu et la
     playlist arrivee vide cassait le lecteur.

  3. Le 2026-09-15 au soir, le self-test embarque (SelfTest.smali, execute sur
     l'appareil) a montre un troisieme cas du meme genre, dans le COMPTEUR :
     le test `startsWith("#")` du chemin "ligne jetee" etait branche a l'envers,
     donc la trace logcat comptait les balises (#EXTINF, #EXT-X-DATERANGE) et
     ignorait les URI. Le nettoyage, lui, etait correct -- seule la preuve
     annoncee etait fausse (4 segments annonces pour 3). Ni le miroir Python ni
     ce fichier ne pouvaient le voir : il fallait executer le vrai bytecode.

Ce test verrouille ces deux points. Il ne remplace pas le test sur appareil
(patch/test-device.sh), il l'empeche de rejouer les memes degats.
"""

import importlib.util
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
SMALI = HERE.parent / "smali" / "com" / "twouich" / "adblock"
PATCHER = HERE.parent / "patch.py"
# Les greffes sont reparties par etape dans patch/patchlib/ : les contrôles
# textuels lisent l'ensemble, dans l'ordre où les constantes et les gabarits
# sont definis, puis l'orchestrateur.
PATCH_SOURCES = [
    HERE.parent / "patchlib" / name
    for name in ("constants.py", "greffon.py", "identite.py", "telephone.py",
                 "mobile_ui.py", "controles.py", "common.py")
] + [PATCHER]
PATCHER_TEXT = "\n".join(
    p.read_text(encoding="utf-8") for p in PATCH_SOURCES if p.is_file()
)

# Opcodes ambigus : leur nom se lit naturellement a l'envers de la semantique
# Dalvik. On impose l'emploi des formes non ambigues (eqz/nez/ltz/lez).
AMBIGUOUS = ("if-gez", "if-gtz")

checks = []


def load(name):
    path = SMALI / name
    if not path.is_file():
        raise SystemExit(f"smali introuvable : {path}")
    return path.read_text(encoding="utf-8")


def all_smali():
    """Tout le greffon : un nouveau fichier smali est surveille sans rien changer ici.

    Les deux paquets du greffon comptent : `adblock/` (lecture, self-test) et
    `phone/` (pastille de points, veille, disposition). Oublier `phone/` ici
    laissait ses fichiers hors des regles d'opcodes ambigus et d'ecriture dans
    un registre de parametre — precisement les deux fautes muettes de septembre.
    """
    files = sorted(SMALI.glob("*.smali")) + sorted(SMALI.parent.joinpath("phone").glob("*.smali"))
    if not files:
        raise SystemExit(f"aucun smali dans {SMALI}")
    return {f.name: f.read_text(encoding="utf-8") for f in files}


def skipped_creation(smali_name, smali_text):
    """Branchements qui sautent la CREATION du champ statique qu'ils testent.

    Motif fautif, mesure sur le telephone le 21/09 (PlayerKeepAlive.twouichWake
    et twouichSession) :

        sget-object v0, L...;->cache:...
        if-eqz v0, :cache_done      # saute quand le champ est NUL
        ... new-instance / sput-object v0, L...;->cache:...
      :cache_done                   # <- arrive ici avec v0 TOUJOURS nul

    « if-eqz » saute exactement dans le cas ou la creation est necessaire : le
    champ reste nul, et isHeld() ou tout autre appel sur l'objet rendu tombe sur
    un objet nul. Le pendant « if-nez » est correct : il saute quand le champ est
    deja rempli.
    """
    lines = smali_text.splitlines()
    out = []
    label_at = {}
    for n, line in enumerate(lines):
        s = line.strip()
        if s.startswith(":") and " " not in s and len(s) > 1:
            label_at.setdefault(s[1:], n)
    for n, line in enumerate(lines):
        s = line.strip()
        if not s.startswith("sget-object "):
            continue
        parts = s.replace(",", " ").split()
        register, field = parts[1], parts[2]
        for m in range(n + 1, len(lines)):
            nxt = lines[m].strip()
            if not nxt or nxt.startswith("#"):
                continue
            if not nxt.startswith("if-eqz %s," % register):
                break
            label = nxt.split(",")[-1].strip().lstrip(":")
            end = label_at.get(label)
            if end is None:
                break
            if end <= m:
                break
            for k in range(m + 1, end):
                body = lines[k].strip()
                if body.startswith("sput-object %s," % register) and field in body:
                    out.append(
                        "%s:%d %s saute la creation de %s"
                        % (smali_name, m + 1, nxt.split(",")[0].strip(), field)
                    )
                    break
            break
    return out


def check(label, condition, detail=""):
    checks.append((label, bool(condition), detail))


def branch_lines(text):
    """Retourne [(numero, ligne)] pour toutes les instructions de branchement."""
    out = []
    for n, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        for op in ("if-eq", "if-ne", "if-lt", "if-ge", "if-gt", "if-le"):
            if stripped.startswith(op):
                out.append((n, stripped))
                break
    return out


# --- Registres : aucune ecriture dans un registre de parametre -----------------
# Le 21/09/2026, PlayerKeepAlive.stop(Context) declarait `.locals 2` alors que son
# corps ecrivait dans v2 — qui, avec deux registres locaux, EST p0 (le Context).
# Le `const-class v2` a donc remplace le Context par un Class, et le verificateur
# d'ART a rejete TOUTE la classe au demarrage du lecteur :
#   VerifyError: [0xB] 'this' argument 'Reference: java.lang.Class' not instance
#   of 'Reference: android.content.Context'
# Le build, le patch et les autres tests passaient : seule la mesure sur appareil
# l'a vu. La regle est donc posee ici, hors appareil : avec `.locals N`, les
# registres v0..v(N-1) sont locaux et vN, v(N+1)… sont p0, p1… Ecrire dans l'un
# d'eux casse le contrat de type que le verificateur verifie.
# Instructions qui IMPOSENT un type a la valeur ecrite (constante, nouvel objet,
# champ lu, exception). Une reutilisation du parametre par move-result-object
# (PlaylistSanitizer.a le fait pour renvoyer sa chaine transformee) est licite :
# elle ne change pas le type. C'est une constante ou un objet neuf dans un
# registre de parametre qui casse le contrat verifie par ART.
TYPE_IMPOSING = (
    "const/4", "const/16", "const", "const/high16",
    "const-wide", "const-wide/16", "const-wide/32", "const-wide/high16",
    "const-string", "const-string/jumbo", "const-class",
    "new-instance", "new-array", "move-exception",
    "instance-of", "array-length",
    "sget", "sget-object", "sget-boolean", "sget-byte", "sget-char", "sget-short",
    "sget-wide",
    "iget", "iget-object", "iget-boolean", "iget-byte", "iget-char", "iget-short",
    "iget-wide",
)


def _param_width(signature: str) -> int:
    """Nombre de registres de parametre d'une methode (this compris)."""
    params = signature.split("(", 1)[1].split(")", 1)[0] if "(" in signature else ""
    count = 0 if " static " in signature else 1
    i = 0
    while i < len(params):
        ch = params[i]
        if ch == "[":
            i += 1
            continue
        if ch == "L":
            i = params.index(";", i) + 1
            count += 1
            continue
        count += 2 if ch in "JD" else 1
        i += 1
    return count


def param_writes(name: str, text: str) -> list[str]:
    """Ecritures dans un registre de parametre : « fichier:methode v2 (= p0) »."""
    body_re = re.compile("(?ms)^[.]method ([^\n]*)\n(.*?)^[.]end method")
    locals_re = re.compile("^[ 	]*[.](locals|registers) ([0-9]+)", re.M)
    register_re = re.compile("([vp])([0-9]+)")
    out = []
    for block in body_re.finditer(text):
        signature, body = block.group(1), block.group(2)
        locals_line = locals_re.search(body)
        if locals_line is None:
            continue
        declared, count = locals_line.group(1), int(locals_line.group(2))
        if declared == "locals":
            first_param = count
        else:
            first_param = count - _param_width(signature)
        method_name = signature.split("(")[0].split()[-1]
        for raw in body.splitlines():
            line = raw.split("#", 1)[0].strip()
            if not line or line.startswith(".") or line.startswith(":"):
                continue
            words = line.split()
            if words[0] not in TYPE_IMPOSING or len(words) < 2:
                continue
            match = register_re.fullmatch(words[1].rstrip(","))
            if match is None:
                continue
            index = int(match.group(2))
            if match.group(1) == "p":
                index += first_param
            if index >= first_param:
                alias = "p%d" % (index - first_param)
                out.append(f"{name}:{method_name} ecrit dans {words[1].rstrip(chr(44))} (= {alias})")
    return out


def main():
    source = load("AdBlockDataSource.smali")
    sanitizer = load("PlaylistSanitizer.smali")
    selftest = load("SelfTest.smali")
    vaft = load("VaftFallback.smali")

    # --- 0. Secours « flux propre » : il voit la playlist BRUTE, et n'accepte
    #        que secours propre ------------------------------------------------
    # 23/10/2026 : l'ancien VaFT recevait la playlist deja nettoyee (donc sans
    # `stitched-ad`) : jamais declenche. Et sa verification finale etait
    # inversee (il n'acceptait que les flux... publicitaires). Pendant ce temps
    # un pod laissait ExoPlayer sans segment : gel + roue pendant 60 s.
    check(
        "read() : le secours voit la playlist brute (VaftFallback AVANT PlaylistSanitizer)",
        source.index("VaftFallback;->a") < source.index("PlaylistSanitizer;->a"),
        "le secours appele apres le nettoyage ne voit plus aucun marqueur pub : "
        "il ne se declenche jamais (constate le 23/10/2026).",
    )
    check(
        "secours : seul un flux de secours PROPRE est servi (if-eqz v2, :use_clean)",
        "if-eqz v2, :use_clean" in vaft,
        "attendu : c(secours) == 0 (aucune pub) -> on le sert. `if-nez` "
        "brancherait quand le secours PORTE une pub : c'est l'inversion "
        "mesuree sur l'appareil le 23/10/2026.",
    )
    check(
        "secours : l'ancienne inversion n'est pas revenue (pas de if-nez v2, :use_clean)",
        "if-nez v2, :use_clean" not in vaft,
    )
    check(
        "secours : les quatre familles de marqueurs sont reconnues",
        all(m in vaft for m in ('"stitched-ad"', '"X-TV-TWITCH-AD-QUARTILE"',
                                '"#EXT-X-CUE-OUT"', '"Amazon"')),
    )
    check(
        "secours : une VOD n'est jamais remplacee par un direct (#EXT-X-ENDLIST)",
        '"#EXT-X-ENDLIST"' in vaft,
        "un EXTINF « Amazon » dans une VOD ne doit pas faire ouvrir le direct "
        "de la derniere chaine regardee.",
    )

    # --- 1. Aucun opcode ambigu, dans TOUT le greffon ---------------------------
    offenders = []
    for name, text in all_smali().items():
        for n, line in branch_lines(text):
            if any(line.startswith(op) for op in AMBIGUOUS):
                offenders.append(f"  {name}:{n}: {line}")
    check(
        "greffon entier : pas d'opcode ambigu (if-gez/if-gtz)",
        not offenders,
        "\n".join(offenders) + "\n    utiliser if-ltz (v < 0) ou if-lez (v <= 0)",
    )

    # --- 2. Remplissage du cache : uniquement quand c == null -------------------
    check(
        "read() : :fill atteint seulement si le cache est nul (if-eqz)",
        "if-eqz v0, :fill" in source,
        "attendu : 'if-eqz v0, :fill' (= si c == null). "
        "'if-nez' enverrait le premier appel sur array-length(null).",
    )

    # --- 3. Boucle de lecture : arret sur fin de flux (v < 0) -------------------
    check(
        "boucle de lecture : arret sur -1 (if-ltz)",
        "if-ltz v3, :drained" in source,
        "attendu : 'if-ltz v3, :drained' (= si octets lus < 0). "
        "'if-gez' testait '>= 0' et sortait de la boucle avant d'ecrire.",
    )

    # --- 4. Fin de cache : -1 quand il ne reste rien ----------------------------
    check(
        "serve : fin de flux quand il ne reste rien (if-lez)",
        "if-lez v3, :eof" in source,
        "attendu : 'if-lez v3, :eof' (= si restant <= 0). "
        "'if-gtz' testait '> 0' et renvoyait 0 au lecteur "
        "(« Underlying input stream returned zero bytes »).",
    )

    # --- 5. Garde de PlaylistSanitizer : nettoyer SEULEMENT une playlist --------
    check(
        "PlaylistSanitizer : nettoyage reserve aux corps contenant #EXTM3U (if-nez)",
        "if-nez v1, :is_playlist" in sanitizer,
        "attendu : 'if-nez v1, :is_playlist' (= si contains(#EXTM3U)). "
        "'if-eqz' faisait l'inverse : playlists renvoyees intactes, "
        "corps non-playlist nettoyes pour rien.",
    )

    # --- 6. Compteur : seules les URI comptent (une par segment) ---------------
    check(
        "compteur pub : les balises ne sont pas comptees (if-nez)",
        "if-nez v5, :drop_nocount" in sanitizer,
        "attendu : 'if-nez v5, :drop_nocount' (= la ligne commence par #). "
        "'if-eqz' comptait les balises et ignorait les URI : la trace logcat "
        "annoncait 4 segments pub la ou il y en avait 3.",
    )

    # --- 6b. Fermeture de la zone pub : le DISCONTINUITY du pod ne suffit plus ---
    # Fuite du 01/10/2026 : dans un pod réel, le #EXT-X-DISCONTINUITY arrive
    # dans le même bloc que les marqueurs, AVANT les segments. L'armer
    # (stitched-ad) puis le désarmer ici ne protégeait que le bloc de balises :
    # un second créatif dont le titre #EXTINF ne contient pas « Amazon » partait
    # tel quel vers le lecteur (compteur figé à 8, +968 oct/2 s pendant 48 s).
    def seg(start: str, end: str) -> str:
        i = sanitizer.find(start)
        j = sanitizer.find(end, i + len(start)) if i != -1 else -1
        return sanitizer[i:j] if i != -1 and j != -1 else ""

    disc = seg('const-string v5, "#EXT-X-DISCONTINUITY"', "\n    :after_discontinuity\n")
    check(
        "PlaylistSanitizer : le DISCONTINUITY conserve le tag sans fermer la zone",
        disc != ""
        and "goto :emit" in disc
        and "const/4 v7, 0x0" not in disc,
        "le bloc DISCONTINUITY ne doit PAS contenir 'const/4 v7, 0x0' "
        "(désarmement) : la zone doit tenir jusqu'aux marqueurs de fin de pod "
        "(LIVE-SEQ ou source live) — sinon fuite du 01/10/2026 rejouée.",
    )

    lseq = seg('const-string v5, "#EXT-X-TWITCH-LIVE-SEQUENCE"',
               "\n    :after_live_sequence\n")
    check(
        "PlaylistSanitizer : LIVE-SEQ ferme toujours la zone",
        lseq != "" and "const/4 v7, 0x0" in lseq,
        "le bloc LIVE-SEQ doit contenir 'const/4 v7, 0x0' (fermeture de zone)",
    )

    quart = seg('const-string v5, "X-TV-TWITCH-AD-QUARTILE"',
                "\n    :after_daterange\n")
    check(
        "PlaylistSanitizer : un quartile en ligne réarme la zone",
        quart != "" and "const/4 v7, 0x1" in quart
        and 'if-eqz v5, :check_quartile' in sanitizer,
        "le bloc :check_quartile doit réarmer v7 (filet de sécurité si la "
        "fenêtre démarre hors du bloc stitched-ad)",
    )

    srclive = seg("\n    :after_live_sequence\n", "\n    :not_in_ad\n")
    check(
        "PlaylistSanitizer : la source live ferme aussi la zone (doublon)",
        srclive != ""
        and 'X-TV-TWITCH-STREAM-SOURCE=\\"live\\"' in srclive
        and "const/4 v7, 0x0" in srclive,
        "le bloc :after_live_sequence -> :not_in_ad doit contenir l'aiguille "
        "X-TV-TWITCH-STREAM-SOURCE=\"live\" et remettre v7 à 0 — doublon de "
        "LIVE-SEQ contre la disparition de l'un des deux marqueurs.",
    )

    # --- 7. Le self-test doit continuer d'exercer le VRAI chemin de lecture -----
    # Un self-test qui n'appelle plus AdBlockDataSource ne prouverait plus rien :
    # c'est cette traversee (c() puis read()) qui reproduisait la lecture cassee.
    check(
        "SelfTest : ouvre et lit via AdBlockDataSource",
        "AdBlockDataSource;->c(Lz3/p;)J" in selftest
        and "AdBlockDataSource;->read([BII)I" in selftest,
        "le self-test doit appeler c() puis read() sur AdBlockDataSource",
    )
    check(
        "SelfTest : source factice declarée (Lz3/l)",
        ".implements Lz3/l;" in load("SelfTest$Fake.smali"),
        "SelfTest$Fake.smali doit implementer l'interface DataSource de l'app",
    )

    # --- 8. L'updater doit lire la version installée, pas un plancher figé -----
    patcher = PATCHER_TEXT
    check(
        "Updater : comparaison avec PackageManager",
        "PackageManager;->getPackageInfo" in patcher
        and "UPDATE_VERSION_CALL" in patcher
        and "UPDATE_VERSION_METHOD" in patcher,
        "le patch doit remplacer le plancher upstream par la version installée",
    )

    # --- 9. Le canal de mise à jour doit démarrer STABLE (flag beta désactivé) --
    # Le socle upstream est un build beta : b.a = true fait écrire
    # pref_update_channel = "1" au premier lancement de toute installation
    # neuve, et le canal Beta ne voit que des entrées ReleaseType: 1 — notre
    # publication stable y est muette, sans aucune erreur.
    check(
        "Canal : le patch force le flag beta à false (canal stable par défaut)",
        "BETA_FLAG_OLD" in patcher
        and "BETA_FLAG_NEW" in patcher
        and "force_stable_channel" in patcher
        and ".field public static final a:Z = false" in patcher,
        "le patch doit replacer b.a = true par b.a = false (voir BETA_FLAG_*)",
    )

    # --- 10. Le nettoyage doit bien etre atteignable (pas de return avant) -------
    body_ok = sanitizer.find(":body_ok")
    is_playlist = sanitizer.find(":is_playlist")
    check(
        "PlaylistSanitizer : le chemin de nettoyage existe",
        body_ok != -1 and is_playlist != -1 and is_playlist > body_ok,
        "labels :body_ok / :is_playlist introuvables ou dans le desordre",
    )

    # --- 11. Tap → clic Leanback : un appui suffit, mais jamais deux ouvertures --
    # Sur appareil (19/09), le premier appui sur une carte ne faisait que deplacer
    # la selection : la rangee relachait la cible pendant la transition de focus.
    # Le traducteur doit cliquer le tap franc, et RIEN faire quand la carte etait
    # deja selectionnee au moment de l'appui — sinon le clic natif s'y ajoute.
    tap = load("TapClick.smali")
    flat = "\n".join(line for line in tap.splitlines() if line.strip())
    check(
        "TapClick : le tap franc est traduit en clic",
        "    sget-boolean v1, Lcom/twouich/adblock/TapClick;->moved:Z\n"
        "    if-nez v1, :up_moved" in flat
        and "    invoke-virtual {v1}, Landroid/view/View;->performClick()Z" in flat,
        "attendu : 'if-nez v1, :up_moved' (= refuser des que moved est vrai). "
        "'if-eqz' refusait au contraire TOUS les taps francs : le premier appui "
        "n'ouvrait toujours rien.",
    )
    check(
        "TapClick : notre clic est le seul (relachement consomme)",
        "    if-eqz v1, :up_nothing\n"
        "    # Trace logcat" in flat
        and "    invoke-virtual {v1}, Landroid/view/View;->performClick()Z\n"
        "    const/4 v0, 0x1\n"
        "    return v0" in flat
        and "leanbackHandles" not in flat,
        "attendu : aucune exception basee sur l'etat de la carte (le focus ni la "
        "selection ne predisent le clic natif — mesure du 19/09), et un `return 1` "
        "apres performClick pour que la grille ne voie jamais le relachement.",
    )
    check(
        "TapClick : le geste est annule avant le clic",
        0 < flat.find("cancelGesture") < flat.rfind("performClick()Z"),
        "la carte resterait « appuyee » si le relachement n'etait pas annule",
    )
    check(
        "TapClick : seuil de glissement lu depuis ViewConfiguration",
        "getScaledTouchSlop()I" in flat,
        "un seuil en dur se tromperait selon la densite de l'ecran",
    )
    check(
        "TapClick : la television est hors de portee (600 dp)",
        "const/16 v1, 0x258" in flat
        and "smallestScreenWidthDp:I" in flat
        and "if-ge v0, v1, :tv" in flat,
        "attendu : clic tactile seulement si smallestScreenWidthDp < 600",
    )
    # Le 19/09, la descente dans l'arbre etait court-circuitee : `if-nez` sur le
    # resultat d'`instance-of` sautait au test « cette vue est cliquable » des que
    # la vue ETAIT un ViewGroup. La grille (cliquable) etait donc renvoyee comme
    # cible, et le tap ne faisait rien. Meme erreur pour `isClickable`.
    check(
        "TapClick : la descente dans les enfants n'est pas court-circuitee",
        "    instance-of v1, p0, Landroid/view/ViewGroup;\n"
        "    if-eqz v1, :clickable" in flat
        and "    invoke-virtual {p0}, Landroid/view/View;->isClickable()Z\n"
        "    move-result v1\n"
        "    if-eqz v1, :null" in flat,
        "attendu : 'if-eqz v1, :clickable' (instance-of vrai -> descendre) et "
        "'if-eqz v1, :null' (non cliquable -> rien). Avec 'if-nez', la grille se "
        "declarait elle-meme cible et le tap restait sans effet.",
    )
    check(
        "TapClick : la cible est cherchee recursivement sous le doigt",
        flat.count("clickableAt(Landroid/view/View;FF)Landroid/view/View;") >= 3
        and "getChildCount()I" in flat
        and "isClickable()Z" in flat,
        "il faut la plus profonde vue cliquable, sinon le tap sur la vignette "
        "n'atteint pas la carte",
    )

    # --- 12. Le branchement doit rester en tete de dispatchTouchEvent -----------
    check(
        "BaseGridView : tap traduit avant la logique d'origine de la grille",
        "TAP_HOOK_CALL" in patcher
        and "TAP_HOOK_LABEL" in patcher
        and "BASE_GRID_CLASS" in patcher
        and "find_base_grid" in patcher
        and "dispatchTouchEvent(Landroid/view/MotionEvent;)Z" in patcher
        and ".locals 3" in patcher,
        "le hook doit lire l'en-tete .locals 1 de la methode et passer a .locals 3",
    )

    # --- 13. Un override de callback doit rester public ------------------------
    # Le 2026-09-20, l'override d'onWindowFocusChanged injecte dans PlayerActivity
    # etait declare `.method protected`. Activity implemente Window.Callback, dont
    # onWindowFocusChanged(boolean) est public : le lieur ART rejette alors la
    # CLASSE ENTIERE ("implementing interface method ... is not public"). Sur
    # BlueStacks/API 25, PlayerActivity devenait introuvable et ouvrir un direct
    # plantait l'application -- alors que la meme APK se lancait sur l'appareil
    # de reference. Un test d'octets ne peut pas voir les drapeaux d'acces : il
    # faut les declarer ici, a la source.
    # On ne cherche que la DECLARATION (suivie de son corps), pas les mentions
    # citees dans les regles de reparation de patch.py, qui doivent pouvoir
    # nommer la forme fautive pour la corriger. Les callbacks du framework
    # surcharges par le patch sont tous dans cette liste : le 20/09, l'un d'eux
    # manquait et faisait rejeter la classe entiere par ART.
    callbacks = ("onWindowFocusChanged(Z)V",
                 "onPictureInPictureModeChanged(ZLandroid/content/res/Configuration;)V",
                 "onConfigurationChanged(Landroid/content/res/Configuration;)V")
    injected = dict(all_smali())
    injected["patch.py (smali embarque)"] = patcher
    found = {sig: {} for sig in callbacks}
    for sig in callbacks:
        decl = re.compile(rf"\.method\s+(public|protected|private)\s+{re.escape(sig)}\s*\n\s*\.locals")
        for name, text in injected.items():
            for m in decl.finditer(text):
                found[sig].setdefault(name, []).append(m.group(1))
    weak = [f"  {sig} : {name} = {', '.join(vis)}"
            for sig, by_file in found.items() for name, vis in by_file.items()
            if any(v != "public" for v in vis)]
    check(
        "greffon entier : aucun override de callback declare protected (ART rejette la classe)",
        not weak,
        "\n".join(weak) + "\n    Window.Callback declare ces callbacks publics : un override plus "
        "faible fait echouer le chargement de la classe (PlayerActivity introuvable, "
        "crash a l'ouverture d'un direct)",
    )
    # --- 14. Polarite des tests de place du lecteur telephonique ---------------
    # Meme famille de faute que §6 : les deux tests de place ont ete ecrits a
    # l'envers une fois (la video qui tenait etait plafonnee, et l'empilement se
    # faisait quand il n'y avait pas la place). Ils se relisent ici en une ligne
    # chacun, ce qui est la seule facon de les verrouiller avant l'appareil.
    for expected, detail in (
        ("    if-lt v10, v7, :twouich_phone_video_fits",
         "attendu : 'if-lt' pour SAUTER le plafond quand la video 16:9 tient "
         "deja dans la hauteur (v10 < v7). Avec 'if-ge', la video tient mais "
         "est plafonnee quand meme, et le chat tombe a zero."),
        ("    if-ge v7, v3, :twouich_phone_room",
         "attendu : 'if-ge' pour empiler quand il reste au moins un tiers de la "
         "hauteur pour le chat. Avec 'if-lt', l'empilement se fait en paysage, "
         "la ou il n'y a justement pas la place."),
    ):
        check(
            f"PlayerActivity : polarite du test de place ({expected.split(':')[-1]})",
            expected in patcher,
            detail,
        )

    # Rendu d'origine : la video reste en 16:9 pleine largeur. Le minimum de
    # moitie d'ecran du 07/11 imposait un zoom ~2x qui recadrait la moitie des
    # cotes (mesure du 08/11) : il ne doit pas revenir dans la geometrie livree.
    geo_half_start = patcher.index("\nPHONE_GEO_CLAMPED_TAIL = ") + 1
    geo_half = patcher[geo_half_start:
                       patcher.index("PHONE_GEO_TAIL = ", geo_half_start)]
    check("PlayerActivity : la video portrait reste en 16:9 sans zoom",
          "PHONE_GEO_NO_HALF_CLAMPED_TAIL" in geo_half
          and ":twouich_phone_video_half" not in geo_half,
          "le minimum de moitie d'ecran agrandissait l'image ~2x et rognait "
          "la moitie des cotes : rendu casse (mesure du 08/11).")
    # Les formes de travail des 07-08/11 doivent etre migrees : sinon un rebuild
    # d'arbre garde le minimum, le zoom et le rendu casse.
    check("PlayerActivity : les formes intermediaires du minimum sont migrees",
          "PHONE_GEO_HALF_TAIL, PHONE_GEO_TAIL" in patcher
          and "PHONE_GEO_HALF_CLAMPED_TAIL, PHONE_GEO_TAIL" in patcher
          and "PHONE_GEO_HALF_USABLE_TAIL, PHONE_GEO_TAIL" in patcher
          and "PHONE_GEO_HALF_USABLE_CLAMPED_TAIL, PHONE_GEO_TAIL" in patcher
          and "PHONE_GEO_HALF_LT_TAIL, PHONE_GEO_TAIL" in patcher
          and "PHONE_GEO_HALF_LT_CLAMPED_TAIL, PHONE_GEO_TAIL" in patcher,
          "sans ces migrations, un arbre deja patche garde le zoom et le "
          "recadrage lateral (mesure du 08/11).")
    # Le chat deja patche rend `rewritten == source` : sans ecriture dediee, la
    # sortie du zoom reste en memoire et le fichier garde `resize_mode=zoom`
    # (mesure du 09/11 : log « mode fit » puis fichier inchange).
    check("PlayerActivity : la sortie du zoom est ecrite dans le layout",
          "zoom_removed = False" in patcher and "elif zoom_removed:" in patcher,
          "sans cette ecriture, le log annonce le retour au fit mais le "
          "layout garde le zoom et le recadrage.")

    check(
        "PlayerActivity : les trois callbacks surcharges sont declares public",
        all(found[sig].get("patch.py (smali embarque)") == ["public"] for sig in callbacks)
        and "twouichPhoneStackedLayout" in patcher,
        "l'application du lecteur empile se fait au retour du focus, la disposition "
        "est reappliquee au redimensionnement, et l'entree en incrustation doit "
        "rester traitee : les trois overrides doivent rester public",
    )

    # --- 15. Incrustation : la disposition telephonique ne doit plus repasser --
    # L'acceptation PiP du 20/09 sur le telephone a montre la barre « Envoyer un
    # message » tracee sur le bas de la FENETRE D'INCRUSTATION : l'entree en PiP
    # fait perdre le focus et changer la configuration, et chacun de ces rappels
    # reappliquait l'empilement APRES le masquage pose par le rappel PiP.
    # Seul le bloc INJECTE fait foi : les controles de patch.py doivent nommer la
    # forme fautive pour la corriger, et se denonceraient eux-memes (meme piege
    # que pour la visibilite des callbacks, §13).
    def constant(name):
        parts = patcher.split(f"{name} = (", 1)
        return parts[1].split("\n)\n", 1)[0] if len(parts) > 1 else ""

    guard = constant("PHONE_PIP_GUARD")
    state_write = constant("PHONE_PIP_STATE_WRITE")
    check(
        "PlayerActivity : la disposition empilee est refusee pendant l'incrustation",
        ".field private twouichPipActive:Z" in patcher
        and "iget-boolean v11, p0, Lcom/s0und/s0undtv/activities/"
            "PlayerActivity;->twouichPipActive:Z" in guard
        and "    if-eqz v11, :twouich_phone_layout_ok" in guard
        and "''' + PHONE_PIP_GUARD + r'''" in patcher,
        "attendu : sortir de twouichPhoneStackedLayout quand le champ "
        "twouichPipActive est vrai, sinon le chat et la saisie reviennent "
        "par-dessus la video en incrustation.",
    )
    check(
        "PlayerActivity : le garde d'incrustation n'est pas inverse",
        guard and "if-nez" not in guard,
        "'if-nez' reappliquerait l'empilement exactement pendant l'incrustation "
        "(meme famille de faute que §6 et §11).",
    )
    check(
        "PlayerActivity : l'etat d'incrustation est ecrit en tete du rappel PiP",
        "iput-boolean p1, p0, Lcom/s0und/s0undtv/activities/"
        "PlayerActivity;->twouichPipActive:Z" in state_write
        and "''' + PHONE_PIP_STATE_WRITE + r'''" in patcher,
        "l'ecriture de l'etat doit etre branchee juste apres l'appel au parent, "
        "avant tout retour : sinon le garde refuserait la disposition au moment "
        "meme ou il faut la remettre (sortie d'incrustation).",
    )

    # Le 20/09, twouichPhoneView sautait vers son retour nul des que
    # l'identifiant ETAIT trouve : la vue n'etait jamais rendue, le rappel PiP
    # sortait aussitot sur ses trois tests de nullite, et rien n'etait masque
    # (chat et saisie visibles par-dessus la video, mesures sur le telephone).
    # Seul le bloc injecte fait foi, le controle de patch.py devant nommer la
    # forme fautive pour la reparer.
    helper_block_start = patcher.index("pip_methods = r'''")
    view_start = patcher.index('.method private twouichPhoneView(Ljava/lang/String;)Landroid/view/View;', helper_block_start)
    view_block = patcher[view_start:patcher.index(".end method", view_start)]
    check("PlayerActivity : twouichPhoneView rend bien la vue trouvee",
          "    if-eqz v0, :no_phone_view" in view_block
          and "if-nez v0, :no_phone_view" not in view_block,

        "attendu : 'if-eqz v0, :no_phone_view' (= retour nul seulement quand "
        "l'identifiant vaut 0). Avec 'if-nez', la vue etait nulle des que "
        "l'identifiant existait : le rappel PiP ne masquait ni le chat ni la "
        "saisie.",
    )



    # --- 16. Registres : ecrire dans un parametre, jamais ----------------------
    # Le 21/09, le build et tous les tests hors appareil passaient pendant que le
    # lecteur plantait : PlayerKeepAlive.stop() avait `.locals 2` et ecrivait dans
    # v2, c'est-a-dire dans p0 (le Context). Seul le verificateur d'ART l'a vu.
    offenders = []
    for smali_name, smali_text in all_smali().items():
        offenders += param_writes(smali_name, smali_text)
    check(
        "greffon entier : aucune ecriture dans un registre de parametre",
        not offenders,
        "; ".join(offenders[:4]) + " -- un .locals trop court fait de vN l'alias de "
        "pN : la classe est rejetee et l'application plante au premier onResume",
    )

    # --- 17. Polarite des branchements sur les champs mis en cache ---------------
    # Le 21/09, deux fautes de polarite ont survecu au build ET a tous les tests
    # hors appareil : le verrou de veille sautait sa creation (NullPointerException
    # sur isHeld, lecteur plante a l'ouverture) et la session media n'etait jamais
    # creee (methode qui renvoyait nul, sans erreur visible).
    offenders = []
    for smali_name, smali_text in all_smali().items():
        offenders += skipped_creation(smali_name, smali_text)
    check(
        "greffon entier : aucun branchement ne saute la creation du champ teste",
        not offenders,
        "; ".join(offenders[:4]) + " -- « if-eqz » saute quand le champ est nul : "
        "la creation est evitee exactement quand elle est necessaire (voir §6).",
    )
    keepalive = all_smali().get("PlayerKeepAlive.smali", "")
    check(
        "PlayerKeepAlive : le verrou et la session sont crees quand le champ est nul",
        "if-nez v0, :twouich_wake_ready" in keepalive
        and "if-nez v0, :twouich_sess_done" in keepalive,
        "« if-eqz » a ces deux endroits laisse le verrou nul (NullPointerException "
        "sur isHeld) et rend une session nulle.",
    )
    check(
        "PlayerKeepAlive : le canal de notification est cree a partir de l'API 26",
        "if-ge v0, v1, :twouich_chan_go" in keepalive
        and "if-lt v0, v1, :twouich_chan_go" not in keepalive,
        "« if-lt » saute la creation du canal des l'API 26 : plus aucune "
        "notification de lecture, et un startForeground sans canal.",
    )

    # --- 18. Interface TV : une seule source de verite -------------------------
    # Le 21/09, la TV a ete cassee par un seuil de dp : un televiseur 1080p en
    # 320 dpi declare 540 dp, donc la disposition telephone s'appliquait a un vrai
    # televiseur — et l'amont ne livre qu'une seule configuration de layout
    # lecteur, donc c'est bien `layout/` que la TV gonfle.
    check("lecteur : toute ecriture passe par la source unique TV",
          patcher.count("player_smali.write_text(") == 1
          and "def write_player(final: str) -> None:" in patcher,
          "une ecriture hors de write_player laisserait un seuil de dp decider de "
          "l'interface : c'est exactement la regression TV du 21/09.")
    # `if-eq` et non `if-ne` : mesure du 22/09 sur la Freebox — avec `if-ne`,
    # tout appareil NON television sautait vers la branche TV (un telephone
    # passait pour une TV) et la Freebox n'etait TV que par accident, par le
    # seul seuil de dp : le service de premier plan se lancait sur le televiseur.
    check("lecteur : twouichTvInterface lit le mode TV du systeme",
          "uiMode:I" in patcher
          and "and-int/lit8 v2, v2, 0xf" in patcher
          and "if-eq v2, v3, :twouich_tv_by_mode" in patcher
          and "if-ge v2, v3, :twouich_tv_by_mode" in patcher,
          "sans le mode TV, un televiseur 540 dp retombe dans la branche telephone.")
    # Repli explicite (05/10) : les deux tests ci-dessus aboutissent a la meme
    # etiquette, et l'etiquette etait collee JUSTE APRES le second `if-ge`.
    # L'execution tombait donc dans la branche TV pour tout appareil — la
    # methode renvoyait toujours vrai. Mesure : BlueStacks en portrait 720x1280
    # (480 dp) => trace « interface : TV », video en match_parent sur tout
    # l'ecran et chat GONE, c'est-a-dire la video par-dessus le chat.
    tv_method = patcher[patcher.index("TV_INTERFACE_METHOD = "):patcher.index("def use_tv_interface_guard")]
    goto_row = '"    goto :twouich_phone_interface",'
    label_row = '"    :twouich_tv_by_mode",'
    check("lecteur : twouichTvInterface retombe sur le telephone",
          goto_row in tv_method and label_row in tv_method
          and tv_method.index(goto_row) < tv_method.index(label_row)
          and 'goto :twouich_phone_interface\\n    :twouich_tv_by_mode' in patcher,
          "sans `goto` avant l'etiquette TV, tout telephone est declare "
          "televiseur : plus d'empilement, la video couvre le chat.")
    # Hauteur du chat en portrait : elle doit se déduire de la vidéo APRÈS son
    # plafond, sinon le chat (ancré sous la vidéo ET en bas) déborde de la
    # hauteur de la vidéo. La forme du 20/09 faisait `sub-int v7, v9, v11`.
    geo_start = patcher.index("\nPHONE_GEO_NO_HALF_CLAMPED_TAIL = ") + 1
    geo_tail = patcher[geo_start:patcher.index("\nPHONE_GEO_NO_HALF_TAIL = ", geo_start)]
    after_clamp = geo_tail[geo_tail.index(":twouich_phone_video_fits"):]
    before_test = geo_tail[:min([geo_tail.index(k) for k in
                                  ("if-ge v10, v7", "if-lt v10, v7") if k in geo_tail])]
    check("lecteur : la place du chat se calcule apres le plafond de la video",
          "sub-int v7, v9, v10" in after_clamp
          and "sub-int/2addr v7, v11" in after_clamp
          and "sub-int v7, v9, v11" in geo_tail,
          "avec `sub-int v7, v9, v11`, le chat prend la hauteur entiere moins la "
          "barre de saisie : il deborde sous l'ecran sous la video.")
    # ART rejette la CLASSE entiere si le test de plafond lit v7 alors que le
    # verificateur y voit encore la reference DisplayMetrics : un entier doit
    # etre ecrit dans v7 AVANT le test. Mesure le 05/10 : VerifyError a
    # l'ouverture du lecteur, classe entiere refusee.
    check("lecteur : v7 recoit un entier avant le test de plafond",
          "sub-int v7, v9, v11" in before_test,
          "sans ecriture entiere avant le test, ART leve `VerifyError: args to "
          "'if' (Integer, Reference: DisplayMetrics) must be integral`.")
    # Meme inversion que ci-dessus : `if-eq` saute vers le panneau deploye quand
    # le mode EST la television, le seuil de dp saute vers le meme endroit au-dela
    # de 600 dp, et le repli est le telephone.
    check("panneau Leanback : etat TV lu dans le mode systeme",
          "if-eq v1, v2, :cond_twouich_tv_headers" in patcher
          and "if-ge v1, v2, :cond_twouich_tv_headers" in patcher,
          "l'etat du panneau etait calcule sur les seuls dp : la TV perdait sa "
          "colonne de navigation (HEADERS_HIDDEN).")
    # RETOUR dans le lecteur (mesure BlueStacks du 24/10) : le garde telephone de
    # onKeyDown etait branche a l'envers. Sur telephone la touche prenait la
    # branche TV -- `setVisibility(8)` sur la barre de saisie -- et la barre ne
    # revenait jamais ; le retour de twouichPhoneBack etait lu de meme.
    back_new_start = patcher.index("PHONE_BACK_TV_NEW = ")
    back_new = patcher[back_new_start:patcher.index("PHONE_BACK_CHAIN = ",
                                                    back_new_start)]
    phone_new_start = patcher.index("PHONE_BACK_PHONE = ")
    phone_new = patcher[phone_new_start:patcher.index("PHONE_BACK_METHOD = ",
                                                      phone_new_start)]
    check("lecteur : RETOUR prend la branche telephone sur un telephone",
          "if-eqz v0, :twouich_back_phone" in back_new
          and "if-nez v0, :twouich_back_phone" not in back_new,
          "avec `if-nez`, un telephone (0) tombait dans la branche TV : RETOUR "
          "masquait la barre de saisie et la touche etait consommee.")
    # Le champ porte un OnKeyListener de l'amont : RETOUR y appelait K1, qui lit
    # `w2().e()` sans garde -> NPE (chat non connecte), mesure le 25/10.
    key_start = patcher.index("PHONE_KEY_TV_NEW = ")
    key_new = patcher[key_start:patcher.index("PHONE_KEY_PHONE = ", key_start)]
    key_phone = patcher[patcher.index("PHONE_KEY_PHONE = "):]
    key_phone = key_phone[:key_phone.index(")]")]
    check("lecteur : RETOUR sur le champ focalise rend la main sur telephone",
          "if-eqz v1, :twouich_key_phone" in key_new
          and ":twouich_key_phone" in key_phone
          and "const/4 p2, 0x0" in key_phone,
          "sans ce garde, RETOUR dans le champ vide le brouillon et appelle K1, "
          "qui lève `NullPointerException: A6.g.q() on a null object reference`.")
    check("lecteur : RETOUR non consomme rend la main a la chaine d'origine",
          "if-eqz v0, :cond_1" in phone_new
          and "if-nez v0, :cond_1" not in phone_new,
          "avec `if-nez`, `twouichPhoneBack`=faux (0) sortait par `return v3` : "
          "l'appui etait avale quand rien n'avait ete fait.")
    spec = importlib.util.spec_from_file_location("twouich_patch", PATCHER)
    patch_module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(patch_module)

    # La rangée A propos/Vie privée/Nouveautés/Déconnexion ajoutée en octobre
    # n'était pas voulue : elle dupliquait des entrées d'autres écrans, prenait
    # 48dp et repoussait encore l'accueil. La navigation doit rester uniquement
    # Accueil / Parcourir / Réglages, dans une barre de 56dp. Le garde retire aussi
    # les anciennes méthodes injectées dans un arbre réutilisé.
    _QUICK_ACTIONS = ("About", "Privacy", "ChangeLog", "Logout")
    # Le layout vit dans mobile_ui.py (`patch_phone_shell`), les callbacks dans
    # `patch_smartphone_navigation` : deux modules, même coquille.
    shell_start = patcher.index('PHONE_SHELL_LAYOUT = """')
    layout_start = shell_start + len('PHONE_SHELL_LAYOUT = """')
    layout_end = patcher.index('"""', layout_start)
    phone_layout = patcher[shell_start:layout_end]
    nav_start = patcher.index("def patch_smartphone_navigation(")
    methods_start = patcher.index('    methods = """', nav_start)
    methods_end = patcher.index('"""', methods_start + len('    methods = """'))
    phone_methods = patcher[methods_start:methods_end]
    check("navigation smartphone : aucune rangée de raccourcis surnuméraires",
          "twouich_phone_act_bar" not in phone_layout
          and all(f"twouich_phone_act_{i}" not in phone_layout
                  for i in ("about", "privacy", "changelog", "logout"))
          and all(f"twouichPhone{n}" not in phone_methods for n in _QUICK_ACTIONS)
          and 'android:layout_height="56dp"' in phone_layout
          and 'android:layout_marginBottom="62dp"' in phone_layout
          and "Activity;->startActivity(Landroid/content/Intent;)V" in phone_methods
          and "Activity;->startActivity(v0)V" not in phone_methods
          # Le layout entier est reposé : aucune découpe de l'ancienne rangée
          # ne doit subsister, seuls les callbacks obsolètes sont retirés.
          and "remove_phone_quick_action_layout" not in patcher
          and "remove_phone_quick_action_methods(source)" in patcher,
          "le shell téléphone ne doit contenir que les trois onglets bas et réserver 56dp.")
    sample_methods = "\n".join(
        f".method public twouichPhone{name}(Landroid/view/View;)V\n    .locals 0\n    return-void\n.end method\n"
        for name in _QUICK_ACTIONS
    )
    cleaned_methods = patch_module.remove_phone_quick_action_methods(sample_methods)
    check("navigation smartphone : callbacks obsolètes supprimés et idempotents",
          all(f"twouichPhone{name}" not in cleaned_methods for name in _QUICK_ACTIONS)
          and patch_module.remove_phone_quick_action_methods(cleaned_methods) == cleaned_methods,
          "les anciens callbacks ne doivent plus accompagner les onglets du shell.")
    check("navigation smartphone : build ajoute uniquement les trois callbacks utiles",
          all(f"twouichPhone{name}" not in patcher for name in _QUICK_ACTIONS)
          and all(f"twouichPhone{name}" in patcher for name in ("Home", "Search", "Settings")),
          "aucun callback À propos/Vie privée/Nouveautés/Déconnexion ne doit être généré.")
    # Connexion au doigt : le bandeau d'en-tete devient le bouton. Mesure du
    # 05/10/2026 sur le Xiaomi (Android 16) : tap, appui long et touche MENU
    # ouvraient autre chose, le titre n'etait pas cliquable, et les entrees
    # « Login (Preferred)/(Web)/with Turbo » restaient dans un menu que le doigt
    # n'atteint pas — le telephone etait impossible a connecter.
    # LOGIN_METHODS vit dans constants.py ; le bloc se lit DANS ce module
    # (les gabarits de cartes ont migre dans mobile_ui.py, et un slice sur le
    # texte concatene avalerait telephone.py et ses propres constantes).
    constants_text = (HERE.parent / "patchlib" / "constants.py").read_text(encoding="utf-8")
    login_block = constants_text[constants_text.index("LOGIN_METHODS = ("):]
    title_block = patcher[patcher.index("LOGIN_TITLE_MARKER = "):patcher.index("LOGIN_METHODS = (")]
    LOGIN_MARKER_OK = (
        "LOGIN_TITLE_MARKER = \"    sget p1, Lcom/s0und/s0undtv/n;->k:I\\n\"" in patcher
        and "->twouichPhoneLoginBind()V" in title_block
        and "text.find(\"    return-void\\n\", title)" in patcher
    )
    check("connexion : le bandeau d'en-tete est pose dans la branche de connexion",
          LOGIN_MARKER_OK and "patch_phone_login(decoded, here)" in patcher,
          "sans appel insere avant le retour de la branche qui affiche « Login "
          "to use the app », le bandeau reste inerte : aucun gestionnaire n'est pose.")
    check("connexion : le mode TV sort avant toute vue",
          "->twouichPhoneHeadersState()I" in login_block
          and login_block.count("const/4 v1, 0x3") == 2
          and "if-ne v0, v1, :twouich_login_bind_done" in login_block
          and "if-ne v0, v1, :twouich_login_done" in login_block
          and login_block.count("->twouichPhoneHeadersState()I") == 2,
          "sans le garde 3 = telephone (mode systeme + seuil 600 dp, celui du "
          "panneau lateral), une TV verrait son titre cable. Les DEUX methodes "
          "doivent etre gardees : le listener peut etre rappele apres un "
          "changement de configuration.")
    # `s4()` (« Login (Preferred) » -> AltLoginV2Activity) ouvre l'URL
    # `http://<ip>:13378/login` d'un serveur du reseau local : port refuse le
    # 05/10/2026 sur le reseau du telephone (Xiaomi en 192.168.1.22/24, Freebox
    # en .24), donc URL morte. `v4()` (« Login (Web) » -> LoginActivity) est
    # l'OAuth officiel de Twitch, verifie vivant le meme jour (302 de
    # id.twitch.tv/oauth2/authorize vers twitch.tv/login).
    check("connexion : le chemin de connexion de l'amont est reutilise, pas reecrit",
          "Lcom/s0und/s0undtv/fragments/MainFragment;->v4()V" in login_block
          and "->s4()V" not in login_block
          and "LoginActivity;" not in login_block
          and "AltLogin" not in login_block,
          "un flux d'authentification reecrit divergerait de l'amont ; v4() est "
          "le chemin « Login (Web) » deja livre, seul a parler a Twitch sans "
          "serveur tiers. Revenir a s4() rouvrirait une URL locale morte.")
    # `findViewById` est une methode de `View`, pas de `Context` : l'appeler sur
    # le contexte du fragment leve `NoSuchMethodError` des l'ouverture de
    # l'accueil (crash mesure sur le Xiaomi le 05/10/2026, pile entiere :
    # twouichPhoneLoginBind <- c5 <- j4). L'en-tete Leanback etant dans la
    # fenetre de l'activite, le passage par getDecorView() n'est pas un detail.
    check("connexion : findViewById est appele sur une vue, jamais sur un contexte",
          "invoke-virtual {v2, v1}, Landroid/view/View;\"\n    \"->findViewById(" in login_block
          and "Landroid/app/Activity;->getWindow()Landroid/view/Window;" in login_block
          and "Landroid/view/Window;->getDecorView()Landroid/view/View;" in login_block
          and "instance-of v3, v2, Landroid/app/Activity;" in login_block
          and login_block.count("findViewById(") == 1,
          "sur un Context la methode n'existe pas : NoSuchMethodError au demarrage. "
          "Sans test de type sur l'activite, un contexte inattendu lverait de meme.")
    listener = (HERE.parent / "smali" / "com" / "twouich" / "phone" / "PhoneLoginOnClick.smali")
    listener_text = listener.read_text(encoding="utf-8") if listener.is_file() else ""
    check("connexion : le listener ne decide rien, il delegue",
          ".implements Landroid/view/View$OnClickListener;" in listener_text
          and "->twouichPhoneLogin(Landroid/view/View;)V" in listener_text
          and "getIdentifier" not in listener_text
          and "smallestScreenWidthDp" not in listener_text,
          "le choix du mode appartient au fragment : un listener qui le decide "
          "lui-meme divergerait du garde unique.")
    # Borne au bloc du garde : « move-result v0 » est legitime ailleurs.
    tv_rows = patcher[patcher.index('TV_INTERFACE_ROWS = ('):patcher.index('TV_INTERFACE_METHOD =')]
    check("lecteur : le garde TV n'ecrit pas dans le registre du Resources",
          "    move-result v2" in tv_rows and "    move-result v0" not in tv_rows,
          "un move-result v0 ecrase le Resources que twouichPhoneStackedLayout lit "
          "plus loin : le verificateur d'ART rejette la classe entiere (VerifyError "
          "mesure sur le telephone le 21/09, lecteur plante a l'ouverture).")
    tv_source = HERE.parent / "res-tv" / "activity_player.xml"
    tv_text = tv_source.read_text(encoding="utf-8") if tv_source.is_file() else ""
    check("layout TV versionne, et vierge de toute greffe",
          bool(tv_text) and "twouich" not in tv_text
          and "@id/ChatRecycleView" in tv_text,
          "patch/res-tv/activity_player.xml doit etre la capture de l'amont : "
          "c'est la seule source du layout TV, jamais le layout telephone.")
    # --- 19. Veille : garde sur TOUT le demontage d'onStop() --------------------
    # Mesure du 21/09 sur le telephone, service de premier plan `mediaPlayback`
    # actif : le demontage d'onStop() est large — `w2()`/`R1()` (instance
    # principale) puis `x2()`/`R1()` (multiview) puis `o3()` — et c'est lui qui
    # coupe le decodeur (`disconnectFromSurface`) et l'AudioTrack
    # (`setStreamEndDone`) a la seconde de l'extinction. Proteger le seul `o3()`
    # ne suffisait donc pas, et la premiere version branchait a l'envers
    # (`if-eqz` sur `:twouich_screen_off_stop`) : elle liberait quand l'ecran
    # etait ETEINT.
    anchor_src = patcher[patcher.index("PHONE_SCREEN_OFF_ANCHOR = "):
                         patcher.index("PHONE_SCREEN_OFF_O3 = ")]
    veille_fn = patcher[patcher.index("def _patch_screen_off_stop("):
                        patcher.index("def use_tv_interface_guard(")]
    check("veille : le garde enveloppe tout le demontage, pas le seul o3()",
          "->w2()LG6/i;" in anchor_src
          and "body[:anchor]" in veille_fn
          and "body[anchor:super_call]" in veille_fn,
          "un garde pose devant o3() seul laisse w2/R1 et x2/R1 demonter les "
          "lecteurs : la lecture s'arrete des que l'ecran s'eteint (mesure du "
          "21/09), service de premier plan ou non.")
    # Borne au bloc du garde : la forme precedente, gardee pour la reparation
    # des arbres deja patches, porte encore l'etiquette `..._stop`.
    guard_src = patcher[patcher.index("PHONE_SCREEN_OFF_GUARD = "):
                        patcher.index("PHONE_SCREEN_OFF_KEPT = ")]
    check("veille : ecran eteint ou retour au bureau => demontage saute",
          "isFinishing()Z" in guard_src
          and "isChangingConfigurations()Z" in guard_src
          # `if-eqz` branche quand le booleen est FAUX : isFinishing()==false
          # doit aller verifier la configuration, et isChangingConfigurations()
          # ==false doit aller garder la lecture. Un `if-nez` inverse tout :
          # HOME demontait les lecteurs (mesure du 07/11).
          and "    if-eqz v1, :twouich_screen_off_not_finishing" in guard_src
          and "    if-eqz v1, :twouich_screen_off_kept" in guard_src
          and "if-nez v1, :twouich_screen_off" not in guard_src
          and "    goto :twouich_screen_off_stop" in guard_src
          and "    :twouich_screen_off_stop" in guard_src
          and "isInteractive" not in guard_src,
          "le garde doit sauter le demontage quand l'activite ne se termine pas "
          "et ne change pas de configuration : HOME et l'ecran eteint laissent "
          "le direct vivant, RETOUR/fin le libere.")
    check("veille : l'ancien garde limite a isInteractive() est retire",
          "PHONE_SCREEN_OFF_PREVIOUS_GUARD = " in patcher
          and "PHONE_SCREEN_OFF_PREVIOUS_GUARD" in veille_fn
          and "PHONE_SCREEN_OFF_PREVIOUS_KEPT" in veille_fn,
          "sans cette reparation, un arbre deja patche garde l'ancien garde : "
          "la lecture s'arrete encore au retour au bureau.")
    check("veille : la forme inversee des arbres deja patches est retiree",
          "PHONE_SCREEN_OFF_LEGACY = " in patcher
          and "if PHONE_SCREEN_OFF_LEGACY in body:" in veille_fn,
          "sans cette reparation, un arbre deja patche garde l'ancien garde : "
          "deux gardes cohabitent et le build ne change jamais de SHA.")
    check("veille : le garde inverse du 07/11 est retire avant repose",
          "PHONE_SCREEN_OFF_INVERTED_GUARD = " in patcher
          and "PHONE_SCREEN_OFF_INVERTED_GUARD" in veille_fn,
          "un arbre de travail du 07/11 porte l'ancien garde `if-nez` : sans "
          "retrait, les deux gardes cohabitent (labels en double).")
    check("veille : invoke-super reste appele hors du garde",
          "PHONE_SCREEN_OFF_SUPER" in veille_fn
          and "body[:anchor]" in veille_fn,
          "sauter invoke-super casserait le cycle de vie de l'Activity.")

    # --- 20. Barres systeme, commandes telephone et geometrie avec insets ------
    window_method = patcher[patcher.index("PHONE_WINDOW_CALL_ANCHOR = "):
                            patcher.index("# Le lecteur amont fait deux choses")]
    window_impl = patcher[patcher.index(".method private twouichPhoneWindow()V"):
                          patcher.index(".method private twouichPhoneStackedLayout()V")]
    layout_impl = patcher[patcher.index(".method private twouichPhoneStackedLayout()V"):
                          patcher.index(".method public onWindowFocusChanged(Z)V")]
    check("barres systeme : I2 garde le corps amont TV",
          "if-nez v0, :twouich_i2_tv" in window_method
          and "->twouichPhoneWindow()V" in window_method
          and "PHONE_WINDOW_CALL not in final" in patcher
          and "final.replace(PHONE_WINDOW_CALL_ANCHOR" in patcher,
          "le lecteur TV doit conserver I2() et le téléphone doit appeler la restauration des barres")
    check("barres systeme : fullscreen et flags immersifs sont neutralises en telephone",
          "Window;->clearFlags(I)V" in window_impl
          and "View;->setSystemUiVisibility(I)V" in window_impl
          and "Window;->setDecorFitsSystemWindows(Z)V" in window_impl
          and "WindowInsets;->getInsets(I)Landroid/graphics/Insets;" in window_impl
          and "SDK_INT" in window_impl and "const/16 v2, 0x1e" in window_impl
          and "const/16 v2, 0x23" in window_impl
          and "if-lt v0, v2, :phone_window_done" in window_impl
          and "invoke-virtual {v3, v5, v6, v0, v2}, Landroid/view/View;->setPadding(IIII)V" in window_impl,
          "padding manuel uniquement sur Android 15+ (edge-to-edge impose, car decorFitsSystemWindows ne suffit pas)")
    check("grille des contrôles : méthodes extraites même si PiP existe déjà",
          "player_methods + pip_methods" in patcher
          and "twouichPhoneWindow()V" in patcher,
          "un lecteur déjà doté de PiP doit tout de même recevoir les helpers ajoutés")
    # Le décompte ne porte que sur la partie MESURE : l'épilogue clavier/veille
    # (§22) a lui-même un check-cast légitime (le parent de la saisie).
    metrics_impl = layout_impl.split("    :twouich_phone_epilogue\n", 1)[0]
    check("conteneur système : la mesure garde les registres de dimensions entiers",
          metrics_impl.count("check-cast v0, Landroid/view/View;") == 1
          and "invoke-virtual {v0}, Landroid/view/View;->getHeight()I" in metrics_impl
          and "invoke-virtual {v0}, Landroid/view/View;->getPaddingTop()I" in metrics_impl
          and "move-result-object v0\n    instance-of v3, v0, Landroid/view/View;" in metrics_impl
          and "move-result-object v1\n    instance-of v2, v0, Landroid/view/View;" not in layout_impl,
          "le parent doit rester dans v0, sans ecraser les identifiants entiers v1/v2")
    check("conteneur système : les insets sont déduits des dimensions mesurées",
          "getPaddingTop()I" in layout_impl
          and "getPaddingBottom()I" in layout_impl
          and "getPaddingLeft()I" in layout_impl
          and "getPaddingRight()I" in layout_impl,
          "les largeurs/hauteurs calculées doivent rester des entiers après getPadding")

    phone_composer = (HERE.parent / "res" / "layout"
                      / "include_send_chat_message_window_phone.xml").read_text(encoding="utf-8")
    helpers_start = patcher.index("pip_methods = r'''")
    controls_start = patcher.index(".method private twouichPhoneControlsAttach()V", helpers_start)
    controls_end = patcher.index(".end method", controls_start)
    controls_block = patcher[controls_start:controls_end]
    toggle_start = patcher.index(".method public twouichPhoneToggleControls(Landroid/view/View;)V",
                                 helpers_start)
    check("commandes lecteur : bouton d'options ouvre la grille upstream existante",
          'android:onClick="twouichPhoneToggleControls"' in phone_composer
          and ".method public twouichPhoneToggleControls(Landroid/view/View;)V" in patcher
          and ".method private twouichPhoneControlsAttach()V" in patcher
          and "ButtonGrid" in controls_block
          and 'const/4 v4, -0x2' in controls_block
          and 'getLayoutParams()Landroid/view/ViewGroup$LayoutParams;' in controls_block
          and 'LayoutParams;->height:I' in controls_block
          and 'const/4 v4, 0x2' in controls_block
          and 'const/4 v4, 0x3' not in controls_block
          and "getLayoutParams()Landroid/view/ViewGroup$LayoutParams;" in controls_block
          and "LayoutParams;->height:I" in controls_block
          and 'addRule(II)V' in controls_block
          and "setLayoutParams(Landroid/view/ViewGroup$LayoutParams;)V" not in controls_block
          and "ButtonGrid" in patcher[toggle_start:patcher.index(".end method", toggle_start)],
          "la grille upstream conserve sa taille resolue et se place au-dessus du compositeur (ABOVE=2)")
    toggle_block = patcher[toggle_start:patcher.index(".end method", toggle_start)]
    check("commandes lecteur : le bouton PiP suit la grille d'options",
          "twouich_phone_pip" in toggle_block
          and toggle_block.count("setVisibility(I)V") >= 2,
          "le bouton d'incrustation est masque par defaut dans le layout ; sans "
          "ce second setVisibility, le bouton Options n'y donnerait jamais acces.")
    geo = patcher[patcher.index("PHONE_GEO_COMPOSER_HEIGHT = "):
                  patcher.index("# --- Incrustation (picture-in-picture)")]
    check("géométrie : hauteur de saisie dynamique et repli densité",
          "View;->getHeight()I" in geo and "DisplayMetrics;->density:F" in geo
          and "0x42800000" in geo,
          "la disposition doit réserver la hauteur réelle du compositeur, pas un 112px fixe")

    # --- 20bis. onResume : la séquence téléphone est canonique et idempotente ---
    # La release CI v1.0.21 a livré un onResume avec des appels empilés (deux
    # twouichPhoneStackedLayout, deux startIfPhone) : passages successifs du
    # patch sur un arbre réutilisé. On exécute le normaliseur RÉEL sur un
    # extrait volontairement dupliqué et on verrouille trois choses : la forme
    # canonique (restore → keepalive → empilement, une seule fois chacun), la
    # conservation des appels upstream (getWindow), et l'idempotence au second
    # passage (un second build ne doit plus rien changer).
    on_resume = """.method protected onResume()V
    .locals 4
    invoke-static {v0}, Landroid/util/Log;->d(Ljava/lang/String;Ljava/lang/String;)I
    invoke-super {p0}, Landroid/app/Activity;->onResume()V
    invoke-direct {p0}, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichChatRestore()V
    invoke-static {p0}, Lcom/twouich/adblock/PlayerKeepAlive;->startIfPhone(Landroid/app/Activity;)V
    invoke-direct {p0}, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichPhoneStackedLayout()V
    invoke-direct {p0}, Lcom/s0und/s0undtv/activities/PlayerActivity;->twouichPhoneStackedLayout()V
    invoke-static {p0}, Lcom/twouich/adblock/PlayerKeepAlive;->startIfPhone(Landroid/app/Activity;)V
    invoke-virtual {p0}, Landroid/app/Activity;->getWindow()Landroid/view/Window;
    return-void
.end method
"""
    canonical, first_changed = patch_module._normalize_phone_on_resume(on_resume)
    second_pass, second_changed = patch_module._normalize_phone_on_resume(canonical)
    resume_method = canonical[canonical.index(".method protected onResume()V"):]
    restore_call = "->twouichChatRestore()V"
    keepalive_call = "->startIfPhone(Landroid/app/Activity;)V"
    stacked_call = "->twouichPhoneStackedLayout()V"
    positions = [resume_method.index(call) for call in
                 (restore_call, keepalive_call, stacked_call)]
    check("onResume : appels canoniques et normalisation idempotente",
          first_changed and not second_changed and canonical == second_pass
          and all(resume_method.count(call) == 1 for call in
                  (restore_call, keepalive_call, stacked_call))
          and positions == sorted(positions)
          and "invoke-virtual {p0}, Landroid/app/Activity;->getWindow()" in resume_method,
          "restore → keepalive → empilement une seule fois chaque, dans cet ordre, "
          "sans perdre les appels upstream, et un second passage est un no-op "
          "(sinon chaque build ajouterait des octets : écart local/CI du 06/10)")

    # --- 21. « Application info » : les métadonnées de build sont codifiées ---
    # Mesure du 06/10 sur la v1.0.21 installée (téléphone Xiaomi Android 16 ET
    # BlueStacks) : la page « Application info » affichait beta_144 / 144 /
    # STV-64-custom-proxy-servers / 28-12-2025 — le build amont, pas le nôtre.
    # Le correctif avait bien été posé le 21/09 sur l'arbre, mais jamais codifié :
    # build.sh redésassemble dès que versionName change, il repartait donc à chaque
    # bump (d'où deux bulletins de CHANGELOG non reproductibles). Six surfaces
    # portent ces littéraux, y compris les DEUX côtés du comparateur « mise à
    # jour » (MainFragment les écrit dans les prefs, P6/c les relit) : les réécrire
    # d'un seul côté fermerait la page « Nouveautés » après une mise à jour.
    info_targets = patch_module.app_info_targets(169, "v1.0.22", "2026.10.06")
    info_rels = [rel for rel, _old, _new, _what in info_targets]
    info_news = [new for _rel, _old, new, _what in info_targets]
    info_branch = [new for _rel, _old, new, _w in info_targets
                   if "fork de S0undTV" in new]
    check("application info : les six surfaces sont reecrites, sans literal amont",
          "patch_app_info(decoded, args.version_code, args.version_name, "
          "args.release_date," in patcher
          # L'identité de l'arbre AVANT le bump est passée à l'appel : c'est
          # elle qui permet de reconnaître les littéraux déjà greffés par une
          # release précédente (repli `BASELINE_URL`).
          and "(previous_name, previous_code))" in patcher
          and set(info_rels) == set(patch_module.APP_INFO_PATHS)
          and len(info_targets) == 12
          and not any(lit in new
                      for new in info_news
                      for lit in patch_module.APP_INFO_UPSTREAM_LITERALS)
          and len(info_branch) == 2
          and all(patch_module.APP_INFO_BRANCH in new for new in info_branch),
          "sans cette cible, chaque release réaffiche le build amont (beta_144 / "
          "144 / STV-64-…) : c'est le correctif manuel du 21/09, jamais codifié "
          "et reparti à chaque bump de version.")
    # Les deux côtés du comparateur doivent porter la MÊME identité : deux
    # valeurs différentes et la page « Nouveautés » ne s'ouvre plus après une
    # mise à jour (MainFragment écrit la version, P6/c la compare).
    main_new = " ".join(new for rel, _o, new, _w in info_targets
                        if rel == patch_module.APP_INFO_MAIN)
    read_new = " ".join(new for rel, _o, new, _w in info_targets
                        if rel == patch_module.APP_INFO_READ)
    check("application info : ecriture et lecture de la version restent identiques",
          '"v1.0.22"' in main_new and "0xa9" in main_new
          and '"v1.0.22"' in read_new and "0xa9" in read_new,
          "169 s'écrit 0xa9 des deux côtés : deux identités différentes et la "
          "détection « mise à jour » comparerait beta_144 à v1.0.22.")
    # La date de build vient de la date de release (constante de build), jamais
    # de today() : deux dates donnent deux epoch différents, et l'epoch amont
    # (2025-12-28 17:46:34 GMT+01:00) n'est plus dans aucune cible.
    time_new = [new for rel, _o, new, _w in info_targets
                if rel == patch_module.APP_INFO_BUILD]
    check("application info : la date de build suit la date de release",
          len(time_new) == 1
          and time_new[0]
          == f"const-wide v1, 0x{patch_module.build_time_epoch_ms('2026.10.06'):x}L"
          and time_new[0]
          != f"const-wide v1, 0x{patch_module.build_time_epoch_ms('2026.10.07'):x}L",
          "un today() dans la date affichée changerait l'affichage d'un rebuild "
          "à l'autre (build non reproductible).")

    # --- 22. Rotation en cours de lecture, clavier sous la saisie --------------
    # Mesures du 06/10 sur le Xiaomi (Android 16, cible 35 edge-to-edge), deux
    # defauts dates, tous deux hors des chemins mesures avant :
    # (a) portrait -> paysage EN LECTURE : onConfigurationChanged arrive avant la
    #     re-mesure de l'arbre, la branche portrait s'appliquait avec la largeur
    #     perimee — video pleine largeur de 686 px (image lettree au MILIEU de
    #     l'ecran), chat en lambeau de 144 px, saisie pleine largeur en bas ;
    # (b) clavier ouvert : saisie 0,2452-1220,2660 pour un IME
    #     frame=[0,1687][1220,2712] — la barre entierement SOUS les touches.
    epilogue = layout_impl.split("    :twouich_phone_epilogue\n", 1)[1].split(
        ":return_phone_layout", 1)[0]
    check("rotation : la disposition est reapplee quand la boite change",
          ".method public twouichPhoneRelayout()V" in layout_impl
          and "invoke-direct {p0}, Lcom/s0und/s0undtv/activities/"
              "PlayerActivity;->twouichPhoneStackedLayout()V" in layout_impl
          and "goto :twouich_phone_epilogue" in layout_impl
          and layout_impl.count("goto :twouich_phone_epilogue") == 1
          and constant("PHONE_GEO_ROOM_BLOCK").count("goto :return_phone_layout") == 1,
          "attendu : la branche paysage rejoint l'epilogue (veille posee, "
          "clavier gere) tandis que le refus d'empilement reste seul a sauter "
          "vers :return_phone_layout — sans la passerelle publique "
          "twouichPhoneRelayout, la veille ne peut pas rappeler la disposition.")
    watch_path = (HERE.parent / "smali" / "com" / "twouich" / "phone"
                  / "PhoneLayoutWatch.smali")
    watch_src = watch_path.read_text(encoding="utf-8") if watch_path.is_file() else ""
    check("rotation : la veille compare largeur, hauteur utile et clavier",
          ".implements Landroid/view/ViewTreeObserver$OnGlobalLayoutListener;" in watch_src
          and ".implements Landroid/view/View$OnApplyWindowInsetsListener;" in watch_src
          and "addOnGlobalLayoutListener" in watch_src
          and "setOnApplyWindowInsetsListener" in watch_src
          and "if-ne v3, v1, :watch_changed" in watch_src
          and "if-ne v3, v2, :watch_changed" in watch_src
          and "if-ne v3, v5, :watch_changed" in watch_src
          and "getWindowVisibleDisplayFrame" in watch_src
          and "goto :watch_done" in watch_src
          and "twouichPhoneRelayout" in watch_src
          and "shutil.copy2(watch_source, watch)" in patcher,
          "attendu : deux declencheurs — OnGlobalLayoutListener (boite de mise "
          "en page, une fois la mesure faite) et OnApplyWindowInsetsListener "
          "(clavier, inset pris dans le rappel) — et une garde sur largeur, "
          "hauteur utile et clavier : sans garde, chaque setLayoutParams "
          "relancerait la disposition en boucle.")
    check("rotation : la veille est posee une seule fois (garde de champ)",
          ".field private twouichLayoutWatch:Lcom/twouich/phone/PhoneLayoutWatch;" in patcher
          and "if-nez v0, :twouich_phone_watch_ready" in epilogue
          and "new-instance v0, Lcom/twouich/phone/PhoneLayoutWatch;" in epilogue,
          "le rappel de disposition passe par l'epilogue a chaque application : "
          "sans le champ de garde, chaque passage ajouterait un ecouteur.")
    check("clavier : la saisie remonte de la zone visible (marge basse)",
          "getWindowVisibleDisplayFrame(Landroid/graphics/Rect;)V" in epilogue
          and "Landroid/view/ViewGroup$MarginLayoutParams;->bottomMargin:I" in epilogue
          and "check-cast v0, Landroid/view/ViewGroup$MarginLayoutParams;" in epilogue
          and "invoke-virtual {v6, v0}" in epilogue,
          "attendu : bottomMargin = ecart au bas de la zone VISIBLE sur la "
          "saisie (v6) — les insets IME ne rendaient rien sur le Xiaomi du "
          "06/10 (getRootWindowInsets ET le rappel d'insets a 0, clavier ouvert) "
          "et la barre restait sous les touches (IME frame=[0,1687][1220,2712]).")
    check("clavier : la marge IME deduit le padding bas du conteneur",
          "invoke-virtual {v3}, Landroid/view/View;->getPaddingBottom()I" in epilogue
          and "getLocationOnScreen([I)V" in epilogue
          and "sub-int/2addr v7, v8" in epilogue
          and "if-lez v7, :twouich_phone_ime_ready" in epilogue,
          "le conteneur est deja decale sous la barre de navigation : sans la "
          "deduction, la saisie flotterait de cette hauteur au-dessus du clavier.")
    check("clavier : le chat reste entre la video et la saisie",
          "add-int/2addr v3, v11" in epilogue
          and "iget v3, v0, Landroid/view/ViewGroup$LayoutParams;->height:I" in epilogue
          and "sub-int/2addr v3, v11" in epilogue
          and "if-ltz v3, :twouich_phone_ime_chat_ready" in epilogue
          and "invoke-virtual {v5, v0}" in epilogue
          and "invoke-virtual {v4, v0}" not in epilogue,
          "attendu : la marge basse du chat (deja egale a la hauteur de la "
          "saisie) recoit la marge du clavier, et sa hauteur raccourcit "
          "d'autant — les deux concordent : l'ancre gagne sur le Xiaomi du "
          "06/10 (la hauteur seule ne raccourcissait pas le chat), plancher a "
          "zero contre les hauteurs negatives lues match/wrap, et la video (v4) "
          "n'est jamais retouchee a l'ouverture du clavier.")

    # --- 23. Pastille de points : retirée le 24/10 ------------------------------
    # Le compteur n'a jamais été les points de chaîne de Twitch (aucune API,
    # aucune session dans l'app) : il affichait un nombre inventé. La
    # fonctionnalité est partie entière — greffons, méthodes du lecteur, vue,
    # préférence. Ce contrôle verrouille l'absence : un reste de greffe laisserait
    # des méthodes qui lisent un champ supprimé (VerifyError) ou une vue que plus
    # rien ne met à jour.
    phone_dir = HERE.parent / "smali" / "com" / "twouich" / "phone"
    check("points : plus aucun greffon de pastille dans le dépôt",
          not (phone_dir / "WatchPoints.smali").is_file()
          and not (phone_dir / "PointsTicker.smali").is_file()
          and not (phone_dir / "PointsLongPress.smali").is_file(),
          "les trois classes greffées (comptage, cadence, appui long) doivent "
          "avoir disparu avec la fonctionnalité.")
    # Le nettoyage cite forcement les noms qu'il retire : on ne regarde que la
    # partie du patcher qui GREFFE.
    graft_source = patcher.split("def remove_phone_points", 1)[0]
    check("points : le patcher ne greffe plus rien",
          "WatchPoints" not in graft_source
          and "PointsTicker" not in graft_source
          and "PointsLongPress" not in graft_source
          and "twouich_phone_points" not in graft_source
          and "twouichPhonePoints" not in graft_source,
          "un motif restant dans patch.py regrefferait la pastille sur l'arbre "
          "suivant, alors que plus rien ne met a jour son affichage.")
    row_layout = (HERE.parent / "res" / "layout"
                  / "include_send_chat_message_window_phone.xml")
    row_text = row_layout.read_text(encoding="utf-8") if row_layout.is_file() else ""
    check("points : la rangée de saisie n'a plus de pastille",
          "twouich_phone_points" not in row_text
          and "twouich_chat_send" in row_text,
          "la rangée garde le champ de saisie, la flèche d'envoi et les options "
          "du lecteur — plus la pastille de points.")

    # --- 24. Sélecteur d'émoticônes (téléphone seul) ---------------------------
    # Le panneau et le bouton n'existent que côté téléphone : la rangée de
    # saisie téléphone les porte, les layouts TV (référence res-tv/) restent
    # sans aucune trace de la greffe.
    picker = (phone_dir / "EmotePicker.smali")
    picker_text = picker.read_text(encoding="utf-8") if picker.is_file() else ""
    panel_layout = HERE.parent / "res" / "layout" / "twouich_emote_panel.xml"
    panel_text = panel_layout.read_text(encoding="utf-8") if panel_layout.is_file() else ""
    tv_ref = HERE.parent / "res-tv" / "activity_player.xml"
    tv_ref_text = tv_ref.read_text(encoding="utf-8") if tv_ref.is_file() else ""
    check("émotes : le sélecteur téléphone vit dans phone/",
          picker.is_file()
          and ".implements Landroid/view/View$OnClickListener;" in picker_text
          and "twouichPhoneEmotes" in picker_text
          and "twouichPhoneToggleEmotes" in picker_text,
          "EmotePicker.smali doit porter le bouton, la grille et la lecture des "
          "cartes d'émoticônes du chat.")
    check("émotes : la rangée de saisie porte le bouton Émoticônes",
          "twouich_chat_emote" in row_text
          and "twouichPhoneToggleEmotes" in row_text
          and "twouich_chat_send" in row_text,
          "le bouton d'émoticônes doit voisiner le champ, Envoyer et les options.")
    check("émotes : panneau « Souvent utilisées » / « Toutes » dans son layout",
          panel_layout.is_file()
          and "twouich_emote_grid" in panel_text
          and "Souvent utilisées" in panel_text
          and "Toutes" in panel_text
          and "Clavier" in panel_text,
          "le layout du panneau doit porter ses onglets, son bouton Clavier et sa grille.")
    check("émotes : aucune trace dans le layout lecteur TV de référence",
          "twouich_emote" not in tv_ref_text
          and "twouichPhoneToggleEmotes" not in tv_ref_text,
          "la TV ne doit jamais recevoir le panneau ni le bouton d'émoticônes.")
    # Rotation panneau ouvert (27/12/2026) : twouichPhoneStackedLayout repose la
    # géométrie sans le panneau, qui restait ancré en bas et recouvrait la saisie
    # (mesuré sur le Xiaomi : panneau [0,414][2712,1168] sur saisie
    # [2041,995][2189,1132]). L'épilogue et le repli du chat rappellent donc
    # reapply : le panneau visible reprend la largeur de la saisie et lui laisse
    # sa hauteur.
    reapply_at = picker_text.find(".method public static reapply(Landroid/app/Activity;)V")
    reapply_body = (picker_text[reapply_at:picker_text.find(".end method", reapply_at)]
                    if reapply_at >= 0 else "")
    collapse_at = patcher.find(".method private twouichChatCollapse()V")
    collapse_body = (patcher[collapse_at:patcher.find(".method private twouichChatApply(Z)V",
                                                     collapse_at)]
                     if collapse_at >= 0 else "")
    check("émotes : reapply repositionne le panneau visible après la disposition",
          reapply_at >= 0
          and ".method private static syncWidth(Landroid/app/Activity;)V" in picker_text
          and "removeRule(I)V" in picker_text
          and "const/16 v3, 0xb" in picker_text
          and "const/16 v3, 0x13" not in picker_text
          and "if-eq v2, v4, :tw_em_sw_setlp" in picker_text
          and "EmotePicker;->syncWidth(Landroid/app/Activity;)V" in reapply_body
          and "EmotePicker;->adjustLayout(I)V" in reapply_body
          and "if-eqz v0, :tw_em_re_out" in reapply_body
          and "if-nez v1, :tw_em_re_out" in reapply_body
          and "if-lez v1, :tw_em_re_out" in reapply_body,
          "reapply doit retrouver le panneau depuis l'activité, sortir s'il est "
          "masqué (visibilité != 0) ou de hauteur inconnue (<= 0), puis aligner "
          "sa largeur sur la saisie et appeler adjustLayout.")
    check("émotes : la disposition réappliquée et le chat replié rappellent reapply",
          "invoke-static {p0}, Lcom/twouich/phone/EmotePicker;"
          "->reapply(Landroid/app/Activity;)V" in epilogue
          and epilogue.index(":twouich_phone_ime_ready")
          < epilogue.index("EmotePicker;->reapply(Landroid/app/Activity;)V")
          and "invoke-static {p0}, Lcom/twouich/phone/EmotePicker;"
          "->reapply(Landroid/app/Activity;)V" in collapse_body
          and collapse_body.index(":chat_collapse_make_lp")
          < collapse_body.index("EmotePicker;->reapply(Landroid/app/Activity;)V"),
          "twouichPhoneStackedLayout repose la géométrie sans le panneau : sans "
          "l'appel dans son épilogue (après la marge clavier), puis dans le repli "
          "du chat, le panneau recouvrirait la saisie.")

    # Fond du chat, Default + opacité 60 % (27/12/2026) : les peintres amont
    # PlayerActivity$H.w() (couleur du chat) et PlayerActivity$K.h() (bascule de
    # chat) reposent la couleur TV L2[0] après twouichPhoneChatTint ; mesuré sur
    # le Xiaomi, la zone sous la vidéo restait exactement (0,0,0) au démarrage.
    # Le helper devient public et gardé TV (< 600 dp : sortie immédiate), et les
    # deux peintres l'appellent après leur peinture.
    # Gabarit du helper (telephone.py, avant controles.py dans patcher) : les
    # polarités se lisent sur lui seul, pas sur le texte fusionné — controles.py
    # cite les formes interdites dans ses contrôles de l'arbre compilé.
    tint_tpl_head = patcher.find(".method public twouichPhoneChatTint()V")
    tint_tpl = (patcher[tint_tpl_head:patcher.find(".end method", tint_tpl_head)]
                if tint_tpl_head >= 0 else "")
    check("fond du chat : la peau téléphone survit aux peintres amont (H.w, K.h)",
          ".method public twouichPhoneChatTint()V" in patcher
          and ".method private twouichPhoneChatTint()V" not in patcher
          and "# twouich-garde-tv:tw_phone_tint_done" in tint_tpl
          and "if-ge v1, v2, :tw_phone_tint_done" not in tint_tpl
          # Polarisations vérifiées le 27/12 : E absent -> sortie (if-eqz sur
          # E nul, un if-nez sautait sur E non nul et ne peignait jamais) ;
          # u2 absent -> chemin par défaut (if-eqz, sinon Black/Grey morts).
          and "if-eqz v0, :tw_phone_tint_done" in tint_tpl
          and "if-nez v0, :tw_phone_tint_done" not in tint_tpl
          and "if-eqz v1, :tw_phone_tint_default" in tint_tpl
          and "if-nez v1, :tw_phone_tint_default" not in tint_tpl
          and "PlayerActivity$H.smali" in patcher
          and "PlayerActivity$K.smali" in patcher
          and "PlayerActivity$H;->B:Lcom/s0und/s0undtv/activities/PlayerActivity;" in patcher
          and "PlayerActivity$K;->d:Lcom/s0und/s0undtv/activities/PlayerActivity;" in patcher
          and "peau telephone du fond du chat" in patcher
          and patcher.count("PlayerActivity;->twouichPhoneChatTint()V") >= 4,
          "twouichPhoneChatTint doit être public et gardé TV (sortie si >= 600 dp) ; "
          "PlayerActivity$H.w() et PlayerActivity$K.h() doivent l'appeler après "
          "leur setBackgroundColor(L2[0]) sur E.")
    # Cycle d'opacité et thème de démarrage (27/12/2026) : R0() (bouton
    # « Opacité du chat », a1() pswitch_0) et H0() (L0() en fin de onCreate)
    # repeignaient E avec L2[0] — revenir à 60 % en Default laissait le voile TV
    # noir au lieu de la peau (24,24,27). Le bouton rappelle la teinte après
    # R0(), et write_player pose un crochet idempotent avant chaque return-void
    # de R0()/H0() dans le texte réellement écrit (arbre compilé).
    opacity_head = patcher.find(".method public twouichPhoneCycleChatOpacity()V")
    opacity_body = (patcher[opacity_head:patcher.find(".end method", opacity_head)]
                    if opacity_head >= 0 else "")
    hook_fn = (patcher[patcher.index("TINT_HOOK_BEGIN = "):
                       patcher.index("def _patch_playback_calls(")]
               if "TINT_HOOK_BEGIN = " in patcher else "")
    # Comportement réel du crochet (et non des littéraux de source) : deux
    # passes sur un lecteur jouet — R0() un return-void, H0() deux — donnent
    # 1 et 2 appels, et la 2e passe ne change rien (idempotence ; l'audit du
    # 27/12 a mesuré 2, puis 3, puis 4 appels avant la boucle de retrait).
    sample = (".method private R0()V\n    .locals 1\n    return-void\n.end method\n"
              ".method private H0()V\n    .locals 1\n    if-eqz v0, :cond_x\n"
              "    return-void\n    :cond_x\n    return-void\n.end method\n")
    hook_ok = False
    if "TINT_HOOK_BEGIN = " in patcher and "def _hook_chat_tint_after_paints(" in hook_fn:
        hook_ns = {"fail": lambda msg: (_ for _ in ()).throw(AssertionError(msg))}
        try:
            exec(hook_fn, hook_ns)
            hook = hook_ns["_hook_chat_tint_after_paints"]
            once, n1 = hook(sample)
            twice, n2 = hook(once)
            r0_once = once[once.index(".method private R0()V"):once.index(".method private H0()V")]
            h0_once = once[once.index(".method private H0()V"):]
            hook_ok = (n1 == 2 and n2 == 0 and once == twice
                       and r0_once.count("->twouichPhoneChatTint()V") == 1
                       and h0_once.count("->twouichPhoneChatTint()V") == 2
                       and once.count(hook_ns["TINT_HOOK_BEGIN"]) == 3
                       and once.count("    return-void\n") == 3)
        except Exception:
            hook_ok = False
    check("fond du chat : le cycle d'opacité et le thème de démarrage passent par la teinte",
          ".method public twouichPhoneCycleChatOpacity()V" in patcher
          and "->R0()V" in opacity_body
          and "->twouichPhoneChatTint()V" in opacity_body
          and opacity_body.index("->R0()V") < opacity_body.index("->twouichPhoneChatTint()V")
          and hook_ok
          and "_hook_chat_tint_after_paints(final)" in patcher,
          "sans l'appel dans twouichPhoneCycleChatOpacity et les crochets R0() "
          "(un return-void) / H0() (deux return-void) idempotents, le cycle "
          "d'opacité jusqu'à 60 % en Default et le thème de démarrage reposent "
          "le voile TV L2[0].")
    # 2e passe du 27/12/2026 : un seul retrait/repose des marqueurs
    # (strip_tint_hooks + tint_hook) pour R0()/H0() ET $H.w()/$K.h(), et la
    # garde TV en PREMIER test de twouichPhoneChatTint : la sentinelle
    # `# twouich-garde-tv:<label>` est réécrite en twouichTvInterface()
    # sans lecture de configuration avant elle (ni sur TV ni sur téléphone).
    pux_head = patcher.find("def patch_smartphone_ux(")
    pux = (patcher[pux_head:patcher.find("def patch_smartphone_headers(", pux_head)]
           if pux_head >= 0 else "")
    tint_prefix = (tint_tpl[:tint_tpl.index("# twouich-garde-tv")]
                   if "# twouich-garde-tv" in tint_tpl else "")
    shared_ok = False
    if "def strip_tint_hooks(" in hook_fn and "def tint_hook(" in hook_fn:
        try:
            strip_hooks = hook_ns["strip_tint_hooks"]
            make_hook = hook_ns["tint_hook"]
            call = ("    invoke-virtual {p0}, Lcom/s0und/s0undtv/activities/PlayerActivity;"
                    "->twouichPhoneChatTint()V\n")
            block = make_hook(call)
            shared_ok = (strip_hooks(block + block + "corps\n", "T") == "corps\n"
                         and block.startswith(hook_ns["TINT_HOOK_BEGIN"])
                         and block.endswith(hook_ns["TINT_HOOK_FINISH"])
                         and block.count("twouichPhoneChatTint()V") == 1)
        except Exception:
            shared_ok = False
    guard_rewrite_ok = False
    bad_directive_refused = False
    if hasattr(patch_module, "use_tv_interface_guard"):
        try:
            patch_module.use_tv_interface_guard("    # twouich-garde-tv\n")
        except BaseException:
            bad_directive_refused = True
    if tint_tpl and hasattr(patch_module, "use_tv_interface_guard"):
        try:
            rewritten, rewrites = patch_module.use_tv_interface_guard(tint_tpl)
            code_rows = [line for line in rewritten.splitlines()
                         if line.strip() and not line.strip().startswith("#")]
            guard_rewrite_ok = (
                rewrites == 1
                and bad_directive_refused
                and "# twouich-garde-tv" not in rewritten
                and code_rows[:5] == [
                    ".method public twouichPhoneChatTint()V",
                    "    .locals 6",
                    "    invoke-direct {p0}, Lcom/s0und/s0undtv/activities/PlayerActivity;"
                    "->twouichTvInterface()Z",
                    "    move-result v2",
                    "    if-nez v2, :tw_phone_tint_done",
                ]
                and "smallestScreenWidthDp" not in "\n".join(code_rows)
                and patch_module.use_tv_interface_guard(rewritten)[1] == 0)
        except Exception:
            guard_rewrite_ok = False
    check("fond du chat : la garde TV ouvre twouichPhoneChatTint, crochets sur un seul helper",
          "# twouich-garde-tv:tw_phone_tint_done" in tint_tpl
          and "const/16 v2, 0x258" not in tint_tpl
          and bool(tint_prefix)
          and "getResources" not in tint_prefix and "getConfiguration" not in tint_prefix
          and guard_rewrite_ok
          and patcher.count("def strip_tint_hooks(") == 1
          and patcher.count("def tint_hook(") == 1
          and patcher.count("TINT_HOOK_BEGIN in ") == 1
          and pux.count("strip_tint_hooks(") >= 2 and pux.count("tint_hook(") >= 2
          and "tint_begin" not in patcher and "tint_finish" not in patcher
          and shared_ok,
          "la garde twouichTvInterface() doit être la première instruction de "
          "twouichPhoneChatTint (aucun getResources/getConfiguration avant elle) ; "
          "le retrait/repose des marqueurs doit vivre dans strip_tint_hooks()/"
          "tint_hook() seuls, partagés par R0()/H0() et $H.w()/$K.h().")

    # --- rapport ----------------------------------------------------------------
    width = max(len(label) for label, _, _ in checks)
    failed = 0
    for label, ok, detail in checks:
        print(f"[{'OK ' if ok else 'KO '}] {label.ljust(width)}")
        if not ok:
            failed += 1
            if detail:
                print(f"        -> {detail}")

    print(f"\n{len(checks) - failed}/{len(checks)} verifications passees")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
