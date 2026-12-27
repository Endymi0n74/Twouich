#!/bin/bash
# ═══════════════════════════════════════════════════════════════════════
# test_check_dist.sh — vérifie les échecs de patch/check-dist.sh hors ligne
# ═══════════════════════════════════════════════════════════════════════
# `check-dist.sh --check` télécharge des assets publics : ses branches
# d'erreur ne peuvent pas être exercées sur le vrai dépôt sans réseau ni
# release. Ce test copie le script dans un faux dépôt jetable et remplace
# `curl` par un faux exécutable placé en tête de PATH.
#
# Il verrouille neuf branches :
#   * un asset identique passe (les faux `curl` et `java` sont bien utilisés) ;
#   * une signature incomplète échoue ;
#   * un vérificateur de signature en échec fait échouer le contrôle ;
#   * un certificat différent de CERT_SHA256 échoue ;
#   * un HTTP 404 échoue et le message le dit ;
#   * un HTTP 200 avec corps vide échoue ;
#   * un HTTP 200 avec un autre contenu échoue sur le SHA-256 ;
#   * un nom d'APK invalide échoue avant tout téléchargement ;
#   * un curl qui échoue sans code HTTP couvre « téléchargement échoué ».
#
# Aucun accès réseau, aucun fichier de dist/ réel n'est lu ou modifié. Le
# faux dépôt vit sous work/ et est supprimé à la sortie.
#
# Usage : bash patch/tests/test_check_dist.sh
# ═══════════════════════════════════════════════════════════════════════
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
SCRIPT="$ROOT/patch/check-dist.sh"
mkdir -p "$ROOT/work"
TMP="$(mktemp -d "$ROOT/work/check-dist.test.XXXXXX")"
trap 'rm -rf -- "$TMP"' EXIT

REPO="$TMP/repo"
BIN="$TMP/bin"
DIST="$REPO/dist"
LOG="$TMP/curl.log"
mkdir -p "$REPO/patch" "$REPO/work" "$REPO/tools" "$DIST" "$BIN"
: > "$REPO/tools/uber-apk-signer.jar"
cp -- "$SCRIPT" "$REPO/patch/check-dist.sh" || {
    echo "❌ impossible de copier $SCRIPT" >&2
    exit 1
}
# Le script source le module de signature commun : il doit vivre dans le faux
# dépôt au même chemin relatif que dans le vrai.
mkdir -p "$REPO/patch/lib"
cp -- "$ROOT/patch/lib/verify_signature.sh" "$REPO/patch/lib/verify_signature.sh" || {
    echo "❌ impossible de copier patch/lib/verify_signature.sh" >&2
    exit 1
}
printf 'CERT_SHA256="c6a1109a473963c8cf7013e2d692d2d79891c5dc1306f5e3ff61d100a4cffb13"\n' \
    > "$REPO/patch/build.sh"
APK="$DIST/Twouich_v9.9.9.apk"
printf 'contenu local de test\n' > "$APK"
: > "$LOG"

# Origine fixe : l'URL attendue ne dépend pas du remote du vrai dépôt.
EXPECTED_URL="https://github.com/Endymi0n74/TwouichTV/releases/download/v9.9.9/Twouich_v9.9.9.apk"
git init -q "$REPO" && git -C "$REPO" remote add origin https://github.com/Endymi0n74/TwouichTV.git || {
    echo "❌ impossible d'initialiser le faux dépôt git" >&2
    exit 1
}

# Faux curl : le script lui passe -o, -w, --max-time, --retry et une URL.
# Il écrit le corps demandé puis imprime le code HTTP, comme `curl -w`.
CURL="$BIN/curl"
cat > "$CURL" <<'EOF'
#!/bin/bash
set -uo pipefail

mode="${FAKE_MODE:-different}"
dest=""
url=""
while [ $# -gt 0 ]; do
    case "$1" in
        -o) dest="${2:-}"; shift 2 ;;
        -w|--max-time|--retry) shift 2 ;;
        -*) shift ;;
        *) url="$1"; shift ;;
    esac
done
[ -n "$url" ] && printf '%s\n' "$url" >> "${FAKE_LOG:?}"
[ -n "$dest" ] || { echo "faux curl : option -o absente" >&2; exit 91; }

case "$mode" in
    match)      cp -- "${FAKE_SOURCE:?}" "$dest"; code=200 ;;
    empty)      : > "$dest"; code=200 ;;
    different)  printf 'un autre contenu\n' > "$dest"; code=200 ;;
    missing)    : > "$dest"; code=404 ;;
    network)    echo "faux curl : connexion interrompue" >&2; exit 7 ;;
    unexpected) echo "faux curl : appel inattendu" >&2; exit 99 ;;
    *)          echo "faux curl : mode inconnu : $mode" >&2; exit 92 ;;
esac
printf '%s' "$code"
EOF
chmod +x "$CURL"

# Faux Java : imite les lignes lues par check-dist.sh pour la signature. Le
# vérificateur réel n'est pas lancé, donc aucun certificat ni APK n'est requis.
JAVA="$BIN/java"
cat > "$JAVA" <<'EOF'
#!/bin/bash
mode="${FAKE_SIGN_MODE:-valid}"
cert="${FAKE_SIGN_CERT:-c6a1109a473963c8cf7013e2d692d2d79891c5dc1306f5e3ff61d100a4cffb13}"
seen_y=0
seen_verbose=0
apk=""
while [ $# -gt 0 ]; do
    case "$1" in
        -y) seen_y=1; shift ;;
        --verbose) seen_verbose=1; shift ;;
        -a) apk="${2:-}"; shift 2 ;;
        -jar) shift 2 ;;
        -Djava.io.tmpdir=*) shift ;;
        *) shift ;;
    esac
done
if [ "$seen_y" -ne 1 ] || [ "$seen_verbose" -ne 1 ] || [ -z "$apk" ] || [ ! -f "$apk" ]; then
    echo "faux java : arguments inattendus (y=$seen_y, verbose=$seen_verbose, apk=$apk)" >&2
    exit 93
fi
case "$mode" in
    valid)
        printf '\t- zipalign verified\n'
        printf '\t- signature verified [v1, v2, v3]\n'
        printf '\t\tSubject: CN=Twouich, OU=Twouich, O=Twouich, L=Paris, C=FR\n'
        printf '\t\tSHA256: %s / SHA384withRSA\n' "$cert"
        ;;
    incomplete)
        printf '\t- zipalign verified\n'
        printf '\t- signature verified [v1]\n'
        ;;
    corrupt)
        printf '\t- zipalign verified\n'
        printf '\t- signature does not verify\n' >&2
        exit 1
        ;;
    *)
        echo "faux java : mode inconnu : $mode" >&2
        exit 92
        ;;
esac
EOF
chmod +x "$JAVA"

# Garde-fous : sans cette priorité, un vrai curl pourrait joindre le réseau
# et un vrai Java vérifierait l'APK factice.
RESOLVED="$(PATH="$BIN:$PATH" command -v curl 2>/dev/null || true)"
RESOLVED_JAVA="$(PATH="$BIN:$PATH" command -v java 2>/dev/null || true)"
if [ "$RESOLVED" != "$CURL" ]; then
    echo "❌ le faux curl n'est pas prioritaire : $RESOLVED" >&2
    exit 1
fi
if [ "$RESOLVED_JAVA" != "$JAVA" ]; then
    echo "❌ le faux java n'est pas prioritaire : $RESOLVED_JAVA" >&2
    exit 1
fi

PASS=0
FAIL=0
OUT=""
RC=0
CALLS=0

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
expect_absent() { # expect_absent <libellé> <chaîne>
    if printf '%s' "$OUT" | grep -qF -- "$2"; then
        fail "$1" "ne devait pas contenir : $2"
    else
        pass "$1"
    fi
}
expect_download() { # expect_download <libellé> — un seul appel, à l'URL exacte
    local seen
    seen="$(cat "$LOG")"
    if [ "$CALLS" -eq 1 ] && [ "$seen" = "$EXPECTED_URL" ]; then
        pass "$1 : un appel vers l'URL attendue"
    else
        fail "$1 : un appel vers l'URL attendue" "appels=$CALLS, vu=$seen"
    fi
}

run_check() { # run_check <mode du faux curl>
    : > "$LOG"
    OUT="$(FAKE_MODE="$1" FAKE_SIGN_MODE="${FAKE_SIGN_MODE:-valid}" \
        FAKE_SIGN_CERT="${FAKE_SIGN_CERT:-c6a1109a473963c8cf7013e2d692d2d79891c5dc1306f5e3ff61d100a4cffb13}" \
        FAKE_SOURCE="$APK" FAKE_LOG="$LOG" \
        PATH="$BIN:$PATH" bash "$REPO/patch/check-dist.sh" --check 2>&1)"
    RC=$?
    CALLS="$(wc -l < "$LOG" | tr -d '[:space:]')"
}

echo "═══ 1. asset identique"
run_check match
expect_rc "asset identique : code 0" 0
expect_contains "asset identique : SHA-256 concordant" "APK signés v1+v2+v3 et identiques à l'asset de leur release"
expect_download "asset identique"

echo ""
echo "═══ 2. signature incomplète"
FAKE_SIGN_MODE=incomplete run_check match
expect_rc "signature incomplète : code 1" 1
expect_contains "signature incomplète : le message le dit" "schémas de signature incomplets"

echo ""
echo "═══ 3. vérificateur en échec"
FAKE_SIGN_MODE=corrupt run_check match
expect_rc "signature corrompue : code 1" 1
expect_contains "signature corrompue : le message le dit" "le vérificateur de signature échoue"

echo ""
echo "═══ 4. HTTP 404"
run_check missing
expect_rc "404 : code 1" 1
expect_contains "404 : le message nomme le code" "HTTP 404 sur"
expect_download "404"

echo ""
echo "═══ 5. corps vide"
run_check empty
expect_rc "corps vide : code 1" 1
expect_contains "corps vide : le message le dit" "HTTP 200 mais corps vide"
expect_download "corps vide"

echo ""
echo "═══ 6. SHA-256 différent"
run_check different
expect_rc "SHA différent : code 1" 1
expect_contains "SHA différent : le message le dit" "SHA-256 différent"
expect_download "SHA différent"

echo ""
echo "═══ 7. nom d'APK invalide"
mv -- "$APK" "$APK.valide"
printf 'contenu au nom invalide\n' > "$DIST/Twouich_v9.9.9-copy.apk"
run_check unexpected
expect_rc "nom invalide : code 1" 1
expect_contains "nom invalide : le message le dit" "nom inattendu (attendu Twouich_vX.Y.Z.apk)"
if [ "$CALLS" -eq 0 ]; then
    pass "nom invalide : aucun téléchargement"
else
    fail "nom invalide : aucun téléchargement" "appels : $CALLS"
fi
mv -- "$APK.valide" "$APK"
rm -f -- "$DIST/Twouich_v9.9.9-copy.apk"

echo ""
echo "═══ 8. téléchargement échoué sans code HTTP"
run_check network
expect_rc "échec sans code : code 1" 1
expect_contains "échec sans code : le message le dit" "téléchargement échoué"
expect_absent "échec sans code : aucune comparaison SHA-256" "SHA-256"
expect_absent "échec sans code : aucun faux corps vide" "corps vide"
expect_download "échec sans code"

echo ""
echo "═══ 9. certificat différent"
FAKE_SIGN_CERT=0000000000000000000000000000000000000000000000000000000000000000 run_check match
expect_rc "certificat différent : code 1" 1
expect_contains "certificat différent : le message le dit" "certificat de signature inattendu"

echo ""
LEFT="$(find "$REPO/work" -mindepth 1 -maxdepth 1 -type d -name 'check-dist.*' 2>/dev/null | wc -l | tr -d '[:space:]')"
if [ "$LEFT" -eq 0 ]; then
    pass "les temporaires de check-dist.sh sont supprimés"
else
    fail "les temporaires de check-dist.sh sont supprimés" "$LEFT dossier(s) restant(s)"
fi

echo
if [ "$FAIL" -eq 0 ]; then
    printf '✅ check-dist.sh hors ligne conforme (%d/%d)\n' "$PASS" "$PASS"
    exit 0
fi
printf '❌ %d échec(s) sur %d\n' "$FAIL" "$((PASS + FAIL))"
exit 1
