#!/bin/bash
# ═══════════════════════════════════════════════════════════════════════
# test_clean_work.sh — vérifie patch/clean-work.sh
# ═══════════════════════════════════════════════════════════════════════
# Le script supprime des fichiers : un défaut ne se voit qu'après coup. Ce
# test l'exécute sur un faux dépôt jetable, sans jamais toucher au vrai
# work/ ni à dist/, keys/, tools/, patch/upstream/.
#
# Il verrouille cinq propriétés :
#   * l'aide et la collecte sortent de la même liste de cibles ;
#   * sans --apply, rien n'est supprimé et les tailles sont affichées ;
#   * --caches emporte les caches de build et Python, pas les traces ;
#   * --traces emporte les diagnostics, pas les caches ;
#   * dist/, keys/, tools/, patch/upstream/, work/upstream/ et work/published/
#     survivent à --all --apply.
#
# Usage : bash patch/tests/test_clean_work.sh
# ═══════════════════════════════════════════════════════════════════════
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
SCRIPT="$ROOT/patch/clean-work.sh"

# Le faux dépôt vit sous work/ (D:\codex, ignoré par git) : mktemp sans
# gabarit écrirait sous C:\Users\…\Temp, hors de la règle d'installation.
mkdir -p "$ROOT/work"
TMP="$(mktemp -d "$ROOT/work/clean-test.XXXXXX")"
trap 'rm -rf "$TMP"' EXIT
REPO="$TMP/repo"

PASS=0
FAIL=0
OUT=""
RC=0

pass() { printf '  ✅ %s\n' "$1"; PASS=$((PASS + 1)); }
fail() {
    printf '  ❌ %s\n' "$1"
    [ -n "${2:-}" ] && printf '     %s\n' "$2"
    printf '%s\n' "$OUT" | sed 's/^/       /'
    FAIL=$((FAIL + 1))
}

expect_rc() { # expect_rc <libellé> <code>
    if [ "$RC" -eq "$2" ]; then pass "$1"; else fail "$1" "code attendu $2, obtenu $RC"; fi
}
expect_contains() { # expect_contains <libellé> <chaîne>
    if printf '%s' "$OUT" | grep -qF -- "$2"; then pass "$1"; else fail "$1" "attendu : $2"; fi
}
expect_absent() {
    if printf '%s' "$OUT" | grep -qF -- "$2"; then fail "$1" "ne devait pas contenir : $2"; else pass "$1"; fi
}
expect_file() {
    if [ -e "$2" ]; then pass "$1"; else fail "$1" "disparu : $2"; fi
}
expect_no_file() {
    if [ ! -e "$2" ]; then pass "$1"; else fail "$1" "toujours présent : $2"; fi
}

run() { # run <options…>
    OUT="$(bash "$REPO/patch/clean-work.sh" "$@" 2>&1)"
    RC=$?
}

fill() { dd if=/dev/zero of="$1" bs=1024 count=2 2>/dev/null; }

# ── Faux dépôt ──────────────────────────────────────────────────────────
mkdir -p "$REPO/__pycache__" "$REPO/patch/__pycache__" "$REPO/patch/tests/__pycache__" \
         "$REPO/work/build" "$REPO/work/decoded" \
         "$REPO/work/device-test/pods" "$REPO/work/repro-reference" \
         "$REPO/work/inspect" "$REPO/work/captures" \
         "$REPO/work/upstream" "$REPO/work/published" \
         "$REPO/dist" "$REPO/keys" "$REPO/tools" "$REPO/patch/upstream"
cp "$SCRIPT" "$REPO/patch/clean-work.sh"

fill "$REPO/work/build/twouich_unsigned.apk"
fill "$REPO/work/decoded/classes.dex"
echo "empreinte" > "$REPO/work/decoded.twouich-greffes"
echo "cache" > "$REPO/__pycache__/root.cpython-311.pyc"
echo "cache" > "$REPO/patch/__pycache__/decoded.cpython-311.pyc"
echo "cache" > "$REPO/patch/tests/__pycache__/x.pyc"
echo "cache" > "$REPO/loose.pyc"
fill "$REPO/work/device-test/logcat-live-11-12.txt"
echo "<xml/>" > "$REPO/work/device-test/ui-live.xml"
fill "$REPO/work/device-test/pods/pod-1314.txt"
fill "$REPO/work/repro-reference/signer.log"
fill "$REPO/work/inspect/tree.txt"
fill "$REPO/work/captures/shot.png"
mkdir -p "$REPO/work/clean-test.ABC/repo"
echo "reste" > "$REPO/work/clean-test.ABC/repo/leftover.txt"
echo "garde" > "$REPO/work/upstream/beta_144.apk"
echo "garde" > "$REPO/work/published/Twouich_v1.0.30.apk"
echo "garde" > "$REPO/dist/Twouich_v1.0.30.apk"
echo "garde" > "$REPO/keys/twouich.keystore"
echo "garde" > "$REPO/tools/apktool-3.0.3.jar"
echo "garde" > "$REPO/patch/upstream/beta_144.apk"

echo "═══ 1. simulation par défaut"
run
expect_rc "aucune option : usage, code 2" 2
expect_contains "aucune option : usage affiché" "Usage : bash patch/clean-work.sh"

run --help
expect_rc "--help : code 0" 0
expect_contains "--help : annonce la liste unique" "Cibles (liste unique"
expect_contains "--help : annonce work/decoded" "work/decoded"
expect_contains "--help : annonce work/device-test" "work/device-test"
expect_contains "--help : annonce les caches Python" "Caches Python"

OUT="$(bash "$REPO/patch/clean-work.sh" --dry-run 2>&1)"; RC=$?
expect_rc "--dry-run supprimé : code 2" 2
expect_contains "--dry-run supprimé : option inconnue" "option inconnue : --dry-run"

run --caches
expect_rc "--caches simule : code 0" 0
expect_contains "--caches : dit qu'il simule" "SIMULATION"
expect_contains "--caches : liste work/build" "work/build"
expect_contains "--caches : liste work/decoded" "work/decoded"
expect_contains "--caches : liste l'empreinte des greffes" "work/decoded.twouich-greffes"
expect_contains "--caches : liste un __pycache__" "patch/__pycache__"
expect_contains "--caches : liste le __pycache__ racine" "  __pycache__"
expect_contains "--caches : liste un .pyc isolé" "loose.pyc"
expect_absent "--caches : ne traite pas les traces" "── Traces ──"
if printf '%s' "$OUT" | grep -qE '[0-9]+(\.[0-9]+)? [KMG]'; then
    pass "--caches : affiche des tailles"
else
    fail "--caches : affiche des tailles" "aucune taille K/M/G dans la sortie"
fi
expect_file "--caches simulé : work/build intact" "$REPO/work/build/twouich_unsigned.apk"
expect_file "--caches simulé : __pycache__ intact" "$REPO/patch/__pycache__/decoded.cpython-311.pyc"

run --traces
expect_rc "--traces simule : code 0" 0
expect_contains "--traces : liste device-test" "work/device-test"
expect_contains "--traces : liste repro-reference" "work/repro-reference"
expect_file "--traces simulé : capture intacte" "$REPO/work/device-test/logcat-live-11-12.txt"

run --all
expect_contains "--all : les deux sections" "── Caches ──"
expect_contains "--all : les deux sections" "── Traces ──"
expect_contains "--all : liste work/inspect" "work/inspect"
expect_contains "--all : liste work/captures" "work/captures"
expect_contains "--all : liste un faux dépôt de test" "work/clean-test.ABC"
expect_absent "--all : ne liste jamais dist/" "dist/"
expect_absent "--all : ne liste jamais keys/" "keys/"
expect_absent "--all : ne liste jamais tools/" "tools/"
expect_absent "--all : ne liste jamais patch/upstream" "patch/upstream"
if printf '%s' "$OUT" | grep -qE 'Total : 0 K'; then
    fail "--all : total non nul" "le faux dépôt contient des fichiers"
else
    pass "--all : total non nul"
fi

echo ""
echo "═══ 2. --traces --apply"
run --traces --apply
expect_rc "traces supprimées : code 0" 0
expect_no_file "traces : work/device-test supprimé" "$REPO/work/device-test"
expect_no_file "traces : work/repro-reference supprimé" "$REPO/work/repro-reference"
expect_no_file "traces : work/captures supprimé" "$REPO/work/captures"
expect_no_file "traces : faux dépôt de test supprimé" "$REPO/work/clean-test.ABC"
expect_file "traces : cache work/build conservé" "$REPO/work/build/twouich_unsigned.apk"
expect_file "traces : cache Python conservé" "$REPO/patch/__pycache__/decoded.cpython-311.pyc"
expect_file "traces : cache work/inspect conservé" "$REPO/work/inspect/tree.txt"
expect_file "traces : work/published conservé" "$REPO/work/published/Twouich_v1.0.30.apk"
expect_file "traces : dist conservé" "$REPO/dist/Twouich_v1.0.30.apk"
expect_file "traces : keys conservé" "$REPO/keys/twouich.keystore"
expect_file "traces : tools conservé" "$REPO/tools/apktool-3.0.3.jar"
expect_file "traces : patch/upstream conservé" "$REPO/patch/upstream/beta_144.apk"
expect_file "traces : work/upstream conservé" "$REPO/work/upstream/beta_144.apk"

echo ""
echo "═══ 3. --caches --apply"
# Une trace neuve : elle doit survivre aux caches. Sans elle, le test ne
# pourrait pas voir --caches emporter une trace (section 2 les a déjà ôtées).
mkdir -p "$REPO/work/device-test"
echo "trace" > "$REPO/work/device-test/late.txt"
run --caches --apply
expect_rc "caches supprimés : code 0" 0
expect_no_file "caches : work/build supprimé" "$REPO/work/build"
expect_no_file "caches : work/decoded supprimé" "$REPO/work/decoded"
expect_no_file "caches : empreinte supprimée" "$REPO/work/decoded.twouich-greffes"
expect_no_file "caches : work/inspect supprimé" "$REPO/work/inspect"
expect_no_file "caches : __pycache__ supprimé" "$REPO/patch/__pycache__"
expect_no_file "caches : __pycache__ racine supprimé" "$REPO/__pycache__"
expect_no_file "caches : .pyc isolé supprimé" "$REPO/loose.pyc"
expect_file "caches : trace neuve conservée" "$REPO/work/device-test/late.txt"
expect_file "caches : work/published conservé" "$REPO/work/published/Twouich_v1.0.30.apk"
expect_file "caches : dist conservé" "$REPO/dist/Twouich_v1.0.30.apk"
expect_file "caches : keys conservé" "$REPO/keys/twouich.keystore"
expect_file "caches : tools conservé" "$REPO/tools/apktool-3.0.3.jar"
expect_file "caches : patch/upstream conservé" "$REPO/patch/upstream/beta_144.apk"
expect_file "caches : work/upstream conservé" "$REPO/work/upstream/beta_144.apk"

echo ""
echo "═══ 4. --traces --apply (reste de la section 3)"
run --traces --apply
expect_rc "traces restantes supprimées : code 0" 0
expect_no_file "traces : late.txt supprimé" "$REPO/work/device-test/late.txt"

echo ""
echo "═══ 5. idempotence et garde-fous"
run --all
expect_rc "après nettoyage : code 0" 0
expect_contains "après nettoyage : plus rien à faire" "(rien à nettoyer)"
expect_contains "après nettoyage : total nul" "Total : 0 K — 0 élément(s)"

run --apply --all
expect_rc "second --apply : code 0" 0
expect_contains "second --apply : rien supprimé" "0 élément(s) supprimé(s)"

OUT="$(bash "$SCRIPT" --bogus 2>&1)"; RC=$?
expect_rc "option inconnue : code 2" 2
expect_contains "option inconnue : nommée" "option inconnue : --bogus"

echo
if [ "$FAIL" -eq 0 ]; then
    printf '✅ clean-work.sh conforme (%d/%d)\n' "$PASS" "$PASS"
    exit 0
fi
printf '❌ %d échec(s) sur %d\n' "$FAIL" "$((PASS + FAIL))"
exit 1
