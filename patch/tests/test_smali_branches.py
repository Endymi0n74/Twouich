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

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from patchlib import identite as patch_module  # noqa: E402
SMALI = HERE.parent / "smali" / "com" / "twouich" / "adblock"
PATCHER = HERE.parent / "patch.py"
# Les greffes sont reparties par etape dans patch/patchlib/ : les contrôles
# textuels lisent l'ensemble, dans l'ordre où les constantes et les gabarits
# sont definis, puis l'orchestrateur.
PATCH_SOURCES = [
    HERE.parent / "patchlib" / name
    for name in ("constants.py", "greffon.py", "identite.py", "controles.py",
                 "common.py")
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

    La couche telephone a ete retiree le 27/12/2026 (TwouichTV, TV seule) : le
    seul paquet du greffon est `adblock/` (lecture, self-test, secours anti-pub).
    """
    files = sorted(SMALI.glob("*.smali"))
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

    # --- 11. Version TV seule : la couche telephone a ete retiree le 27/12/2026 --
    # TwouichTV ne porte plus aucun greffon telephone : ni paquet smali
    # `com/twouich/phone`, ni service de veille, ni traducteur tap → clic, ni
    # module Python telephone.py / mobile_ui.py. Un retour silencieux de l'un
    # d'eux serait vu ici avant le build.
    phone_dir = SMALI.parent / "phone"
    check(
        "téléphone retiré : aucun paquet smali com/twouich/phone",
        not phone_dir.exists(),
        f"paquet encore present : {phone_dir}",
    )
    for gone in ("PlayerKeepAlive.smali", "TapClick.smali"):
        check(
            f"téléphone retiré : {gone} absent du greffon",
            not (SMALI / gone).exists(),
        )
    for gone in ("telephone.py", "mobile_ui.py"):
        check(
            f"téléphone retiré : module {gone} absent de patchlib",
            not (HERE.parent / "patchlib" / gone).exists(),
        )
    check(
        "téléphone retiré : patch.py ne charge plus de module telephone",
        "from patchlib.telephone" not in patcher
        and "from patchlib.mobile_ui" not in patcher
        and "patch_smartphone" not in patcher
        and "patch_phone_" not in patcher,
        "une importation ou un appel telephone subsiste dans les sources du patcheur",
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
    # citees dans les commentaires. Les callbacks du framework surcharges par
    # le patch sont tous dans cette liste : le 20/09, l'un d'eux manquait et
    # faisait rejeter la classe entiere par ART. Depuis le retrait de la couche
    # telephone (v1.0.34), aucun override n'est plus injecte : le garde reste
    # pour tout override futur.
    callbacks = ("onWindowFocusChanged(Z)V",)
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
