#!/bin/bash
# ═══════════════════════════════════════════════════════════════════════
# test_verify_signature.sh — signature contrôlée avant publication
# ═══════════════════════════════════════════════════════════════════════
# `patch/build.sh` appelle sign_and_verify_apk : signature sous work/build,
# contrôle zipalign + v1+v2+v3 + CERT_SHA256, puis remplacement de dist/.
# Ce test source le module avec un faux `java` : aucun outil réel, aucun APK
# signé, aucun accès au réseau.
#
# Cas couverts :
#   * signature complète et certificat attendu → livrable produit ;
#   * certificat différent → code 1, aucun nouveau livrable, staging supprimé ;
#   * signer en échec → code 1, aucun livrable partiel ;
#   * schémas incomplets, zipalign absent, sortie sans empreinte → refus ;
#   * vérificateur en échec, outil/keystore/APK absent, secret vide → refus ;
#   * build.sh appelle bien la fonction, sans masquer son code de retour.
#
# Usage : bash patch/tests/test_verify_signature.sh
# ═══════════════════════════════════════════════════════════════════════
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
LIB="$ROOT/patch/lib/verify_signature.sh"
BUILD="$ROOT/patch/build.sh"
CERT="c6a1109a473963c8cf7013e2d692d2d79891c5dc1306f5e3ff61d100a4cffb13"
mkdir -p "$ROOT/work"
TMP="$(mktemp -d "$ROOT/work/verify-signature.test.XXXXXX")"
trap 'rm -rf -- "$TMP"' EXIT

BIN="$TMP/bin"
APK="$TMP/fake.apk"
SIGNER="$TMP/uber-apk-signer.jar"
KEYSTORE="$TMP/twouich.keystore"
printf 'apk de test\n' > "$APK"
printf 'keystore de test\n' > "$KEYSTORE"
: > "$SIGNER"
mkdir -p "$BIN"

# Le module n'exécute rien au chargement : il ne définit que les fonctions.
# shellcheck source=../lib/verify_signature.sh
if ! source "$LIB"; then
    echo "❌ impossible de sourcer $LIB" >&2
    exit 1
fi

# Faux Java : signe (--apks) ou vérifie (-a), et reproduit les lignes lues
# par le module. Il refuse les appels dont les arguments essentiels manquent.
JAVA="$BIN/java"
cat > "$JAVA" <<'EOF'
#!/bin/bash
set -uo pipefail
mode="${FAKE_MODE:-valid}"
cert="${FAKE_CERT:-c6a1109a473963c8cf7013e2d692d2d79891c5dc1306f5e3ff61d100a4cffb13}"
seen_y=0
seen_verbose=0
apk=""
out=""
ks=""
alias=""
password=""
signing=0
while [ $# -gt 0 ]; do
    case "$1" in
        -y) seen_y=1; shift ;;
        --verbose) seen_verbose=1; shift ;;
        -a) apk="${2:-}"; shift 2 ;;
        --apks) apk="${2:-}"; signing=1; shift 2 ;;
        --out) out="${2:-}"; shift 2 ;;
        --ks) ks="${2:-}"; shift 2 ;;
        --ksAlias) alias="${2:-}"; shift 2 ;;
        --ksPass|--ksKeyPass) password="${2:-}"; shift 2 ;;
        -jar) shift 2 ;;
        *) shift ;;
    esac
done

if [ "$signing" -eq 1 ]; then
    if [ -z "$apk" ] || [ ! -f "$apk" ] || [ -z "$out" ] \
            || [ ! -f "$ks" ] || [ -z "$alias" ] || [ -z "$password" ]; then
        echo "faux java : arguments de signature inattendus" >&2
        exit 94
    fi
    staged="$out/$(basename "$apk" .apk)-aligned-signed.apk"
    if [ "${FAKE_SIGN_FAIL:-0}" = "1" ]; then
        printf 'apk partiel\n' > "$staged"
        echo "faux java : signature interrompue" >&2
        exit 1
    fi
    cp -- "$apk" "$staged"
    exit 0
fi

if [ "$seen_y" -ne 1 ] || [ "$seen_verbose" -ne 1 ] || [ -z "$apk" ] || [ ! -f "$apk" ]; then
    echo "faux java : arguments inattendus (y=$seen_y, verbose=$seen_verbose, apk=$apk)" >&2
    exit 93
fi

case "$mode" in
    valid)
        printf '\t- zipalign verified\n'
        printf '\t- signature verified [v1, v2, v3]\n'
        printf '\t\tSHA256: %s / SHA384withRSA\n' "$cert"
        ;;
    incomplete)
        printf '\t- zipalign verified\n'
        printf '\t- signature verified [v1]\n'
        ;;
    no-zipalign)
        printf '\t- signature verified [v1, v2, v3]\n'
        printf '\t\tSHA256: %s / SHA384withRSA\n' "$cert"
        ;;
    missing-cert)
        printf '\t- zipalign verified\n'
        printf '\t- signature verified [v1, v2, v3]\n'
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

RESOLVED_JAVA="$(PATH="$BIN:$PATH" command -v java 2>/dev/null || true)"
if [ "$RESOLVED_JAVA" != "$JAVA" ]; then
    echo "❌ le faux java n'est pas prioritaire : $RESOLVED_JAVA" >&2
    exit 1
fi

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

expect_rc() {
    if [ "$RC" -eq "$2" ]; then pass "$1"; else fail "$1" "code attendu $2, obtenu $RC"; fi
}
expect_contains() {
    if printf '%s' "$OUT" | grep -qF -- "$2"; then pass "$1"; else fail "$1" "attendu : $2"; fi
}
expect_file() {
    if [ -f "$2" ]; then pass "$1"; else fail "$1" "fichier absent : $2"; fi
}
expect_no_file() {
    if [ ! -e "$2" ]; then pass "$1"; else fail "$1" "fichier présent : $2"; fi
}

run_verify() { # <mode> <certificat émis> <apk> <signer> <attendu>
    OUT="$(PATH="$BIN:$PATH" FAKE_MODE="$1" FAKE_CERT="$2" \
        verify_signed_apk "$3" "$4" "$5" 2>&1)"
    RC=$?
}

echo "═══ 1. certificat attendu"
run_verify valid "$CERT" "$APK" "$SIGNER" "$CERT"
expect_rc "certificat attendu : code 0" 0
expect_contains "certificat attendu : signature et zipalign vérifiés" "zipalign, signature v1+v2+v3"
expect_contains "certificat attendu : empreinte affichée" "$CERT"

echo ""
echo "═══ 2. mauvaise clé"
run_verify valid 0000000000000000000000000000000000000000000000000000000000000000 \
    "$APK" "$SIGNER" "$CERT"
expect_rc "mauvaise clé : code 1" 1
expect_contains "mauvaise clé : le message le dit" "certificat de signature inattendu"
expect_contains "mauvaise clé : certificat attendu affiché" "attendu : $CERT"
expect_contains "mauvaise clé : certificat obtenu affiché" "obtenu  : 0000000000000000000000000000000000000000000000000000000000000000"

echo ""
echo "═══ 3. schémas incomplets"
run_verify incomplete "$CERT" "$APK" "$SIGNER" "$CERT"
expect_rc "schémas incomplets : code 1" 1
expect_contains "schémas incomplets : le message le dit" "schémas de signature incomplets"

echo ""
echo "═══ 4. zipalign absent"
run_verify no-zipalign "$CERT" "$APK" "$SIGNER" "$CERT"
expect_rc "zipalign absent : code 1" 1
expect_contains "zipalign absent : le message le dit" "zipalign non vérifié"

echo ""
echo "═══ 5. empreinte illisible"
run_verify missing-cert "$CERT" "$APK" "$SIGNER" "$CERT"
expect_rc "empreinte illisible : code 1" 1
expect_contains "empreinte illisible : le message le dit" "empreinte du certificat illisible"

echo ""
echo "═══ 6. vérificateur en échec"
run_verify corrupt "$CERT" "$APK" "$SIGNER" "$CERT"
expect_rc "vérificateur en échec : code 1" 1
expect_contains "vérificateur en échec : le message le dit" "le vérificateur de signature échoue"

echo ""
echo "═══ 7. outil absent"
run_verify valid "$CERT" "$APK" "$TMP/absent.jar" "$CERT"
expect_rc "outil absent : code 1" 1
expect_contains "outil absent : le message le dit" "outil de vérification introuvable"

echo ""
echo "═══ 8. APK absent"
run_verify valid "$CERT" "$TMP/absent.apk" "$SIGNER" "$CERT"
expect_rc "APK absent : code 1" 1
expect_contains "APK absent : le message le dit" "APK à vérifier introuvable"

echo ""
echo "═══ 9. CERT_SHA256 vide"
run_verify valid "$CERT" "$APK" "$SIGNER" ""
expect_rc "CERT_SHA256 vide : code 1" 1
expect_contains "CERT_SHA256 vide : le message le dit" "CERT_SHA256 vide"

echo ""
echo "═══ 10. signature et publication"
OUTDIR="$TMP/out"
STAGING="$TMP/staging"
DEST="$OUTDIR/Twouich_v9.9.9.apk"
STAGED="$STAGING/fake-aligned-signed.apk"
run_sign() { # <mode> <certificat émis> <échec signer 0|1>
    OUT="$(PATH="$BIN:$PATH" FAKE_MODE="$1" FAKE_CERT="$2" \
        FAKE_SIGN_FAIL="$3" \
        sign_and_verify_apk "$APK" "$DEST" "$STAGING" "$SIGNER" "$KEYSTORE" \
        twouich-dev secret "$CERT" 2>&1)"
    RC=$?
}
rm -rf "$OUTDIR" "$STAGING"
run_sign valid "$CERT" 0
expect_rc "signature correcte : code 0" 0
expect_contains "signature correcte : livrable annoncé" "APK signé et vérifié"
expect_file "signature correcte : livrable présent" "$DEST"
expect_no_file "signature correcte : staging supprimé" "$STAGED"
expect_no_file "signature correcte : .idsig absent" "$STAGED.idsig"
BEFORE="$(sha256sum "$DEST" | cut -d' ' -f1)"

echo ""
echo "═══ 11. mauvaise clé : dist/ préservé"
run_sign valid 0000000000000000000000000000000000000000000000000000000000000000 0
expect_rc "mauvaise clé : code 1" 1
expect_contains "mauvaise clé : refus explicite" "certificat de signature inattendu"
expect_file "mauvaise clé : ancien livrable préservé" "$DEST"
if [ "$(sha256sum "$DEST" | cut -d' ' -f1)" = "$BEFORE" ]; then
    pass "mauvaise clé : ancien livrable inchangé"
else
    fail "mauvaise clé : ancien livrable inchangé" "contenu modifié"
fi
expect_no_file "mauvaise clé : staging supprimé" "$STAGED"

echo ""
echo "═══ 12. signer en échec"
rm -f "$DEST"
run_sign valid "$CERT" 1
expect_rc "signer en échec : code 1" 1
expect_contains "signer en échec : le message le dit" "signature en échec"
expect_no_file "signer en échec : aucun livrable partiel" "$DEST"
expect_no_file "signer en échec : staging supprimé" "$STAGED"

echo ""
echo "═══ 13. câblage dans build.sh"
if grep -Fq 'source "$ROOT/patch/lib/verify_signature.sh"' "$BUILD"; then
    pass "build.sh source le module"
else
    fail "build.sh source le module" "ligne source absente"
fi
if grep -Fq 'if ! sign_and_verify_apk "$BUILD_DIR/twouich_unsigned.apk" "dist/$APK_NAME"' "$BUILD" \
        && grep -Fq '"$BUILD_DIR" "$SIGNER" "$KEYSTORE"' "$BUILD"; then
    pass "build.sh signe dans work/build et refuse explicitement un échec"
else
    fail "build.sh signe dans work/build et refuse explicitement un échec" "appel protégé absent"
fi

echo ""
if [ "$FAIL" -eq 0 ]; then
    echo "✅ signature contrôlée avant publication ($PASS/$PASS)"
    exit 0
fi
echo "❌ signature contrôlée : $FAIL échec(s), $PASS réussite(s)"
exit 1
