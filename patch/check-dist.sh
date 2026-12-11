#!/bin/bash
# ═══════════════════════════════════════════════════════════════════════
# check-dist.sh — chaque APK de dist/ est-il l'asset de sa release ?
# ═══════════════════════════════════════════════════════════════════════
# `dist/` est l'historique local des livrables publiés : chaque APK doit être
# signé (zipalign, v1+v2+v3, certificat Twouich) et identique à l'asset de la
# release de même version. Ce script le prouve par signature et SHA-256, sans
# modifier dist/.
#
#   bash patch/check-dist.sh            # simulation : liste, SHA local, URL
#   bash patch/check-dist.sh --check    # télécharge chaque asset et compare
#
# La signature est vérifiée hors ligne dans les deux modes, avec
# tools/uber-apk-signer.jar. Sans --check, aucun accès réseau : c'est le mode par
# défaut. Avec --check, chaque APK est téléchargé dans work/ (ignoré par git),
# comparé, puis supprimé.
#
# Sortie : 0 si tout concorde (ou en simulation), 1 si un APK diffère, si un
# asset manque, si une signature est invalide ou si le téléchargement échoue,
# 2 sur une option inconnue.
# ═══════════════════════════════════════════════════════════════════════
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT" || { echo "❌ racine illisible : $ROOT" >&2; exit 1; }

REPO="$(git remote get-url origin 2>/dev/null | sed -E 's#(git@github.com:|https://github.com/)##; s#\.git$##')"
REPO="${REPO:-Endymi0n74/Twouich}"
SIGNER="$ROOT/tools/uber-apk-signer.jar"

APK_RE='^Twouich_(v[0-9]+\.[0-9]+\.[0-9]+)\.apk$'
FAIL=0
CHECK=0
TMP=""

ok()   { echo "  ✅ $1"; }
ko()   { echo "  ❌ $1"; FAIL=1; }
info() { echo "     $1"; }

usage() {
    cat <<'EOF'
Usage : bash patch/check-dist.sh [--check]

  (aucun argument)  simulation : liste les APK, leur signature, leur SHA-256
  --check           vérifie la signature puis télécharge chaque asset et
                    compare les SHA-256

Sans --check, aucun téléchargement n'est fait. Avec --check, les fichiers
temporaires vivent dans work/ et sont supprimés à la sortie.
EOF
}

while [ $# -gt 0 ]; do
    case "$1" in
        --check) CHECK=1 ;;
        -h|--help) usage; exit 0 ;;
        *) echo "option inconnue : $1" >&2; usage >&2; exit 2 ;;
    esac
    shift
done

command -v sha256sum >/dev/null 2>&1 || {
    echo "❌ sha256sum introuvable — impossible de comparer les empreintes" >&2
    exit 1
}
command -v java >/dev/null 2>&1 || {
    echo "❌ java introuvable — impossible de vérifier les signatures" >&2
    exit 1
}
[ -f "$SIGNER" ] || {
    echo "❌ $SIGNER introuvable — impossible de vérifier les signatures" >&2
    exit 1
}
CERT_EXPECTED="$(sed -nE 's/^CERT_SHA256="([0-9a-f]{64})"\r*$/\1/p' patch/build.sh | head -1)"
[ -n "$CERT_EXPECTED" ] || {
    echo "❌ CERT_SHA256 illisible dans patch/build.sh" >&2
    exit 1
}

cleanup() {
    if [ -n "${TMP:-}" ] && [ -d "$TMP" ]; then
        rm -rf -- "$TMP"
    fi
}
trap cleanup EXIT

ensure_tmp() {
    if [ -n "$TMP" ] && [ -d "$TMP" ]; then
        return 0
    fi
    mkdir -p work || return 1
    TMP="$(mktemp -d "work/check-dist.XXXXXX")" || {
        TMP=""
        return 1
    }
}

verify_signature() { # verify_signature <apk> <nom>
    local apk="$1" name="$2" out rc cert
    if ! ensure_tmp; then
        ko "$name : dossier temporaire indisponible pour la signature"
        return 1
    fi
    out="$(java -Djava.io.tmpdir="$TMP" -jar "$SIGNER" -y --verbose -a "$apk" 2>&1)"
    rc=$?
    if [ "$rc" -ne 0 ]; then
        ko "$name : le vérificateur de signature échoue"
        printf '%s\n' "$out" | grep -Ei 'does not verify|error|failed' | head -3 | sed 's/^/     /'
        return 1
    fi
    if ! printf '%s\n' "$out" | grep -q 'zipalign verified'; then
        ko "$name : zipalign non vérifié"
        return 1
    fi
    if ! printf '%s\n' "$out" | grep -Fq 'signature verified [v1, v2, v3]'; then
        ko "$name : schémas de signature incomplets (v1, v2, v3 attendus)"
        printf '%s\n' "$out" | grep -F 'signature verified' | head -2 | sed 's/^/     /'
        return 1
    fi
    cert="$(printf '%s\n' "$out" | sed -nE 's/^[[:space:]]*SHA256: ([0-9a-f]{64}).*/\1/p' | head -1)"
    if [ -z "$cert" ]; then
        ko "$name : empreinte du certificat illisible"
        return 1
    fi
    if [ "$cert" != "$CERT_EXPECTED" ]; then
        ko "$name : certificat inattendu ($cert, attendu $CERT_EXPECTED)"
        return 1
    fi
    ok "signature v1+v2+v3 et zipalign vérifiés — certificat Twouich $cert"
    return 0
}

shopt -s nullglob
APKS=(dist/*.apk)
if [ "${#APKS[@]}" -eq 0 ]; then
    echo "❌ aucun APK dans dist/ — rien à vérifier"
    exit 1
fi

if [ "$CHECK" -eq 1 ]; then
    command -v curl >/dev/null 2>&1 || {
        echo "❌ curl introuvable — --check ne peut pas télécharger les assets" >&2
        exit 1
    }
    ensure_tmp || {
        echo "❌ impossible de créer le dossier temporaire sous work/"
        exit 1
    }
    MODE="VÉRIFICATION (signature + téléchargement des assets)"
else
    MODE="SIMULATION (signature locale, aucun téléchargement)"
fi

echo "═══════════════════════════════════════════════"
echo "  Twouich — vérification de dist/"
echo "  Dépôt : $REPO"
echo "  Mode  : $MODE"
echo "═══════════════════════════════════════════════"

TOTAL="${#APKS[@]}"
VALID=0
for APK in "${APKS[@]}"; do
    NAME="$(basename "$APK")"
    if [[ "$NAME" =~ $APK_RE ]]; then
        TAG="${BASH_REMATCH[1]}"
    else
        ko "$NAME : nom inattendu (attendu Twouich_vX.Y.Z.apk)"
        continue
    fi
            VALID=$((VALID + 1))

    echo
    echo "── $NAME → $TAG"
    if ! LOCAL_SHA="$(sha256sum "$APK" | cut -d' ' -f1)"; then
        ko "empreinte locale illisible : $APK"
        continue
    fi
    LOCAL_SIZE="$(stat -c%s "$APK" 2>/dev/null || echo '?')"
    info "local : $LOCAL_SHA ($LOCAL_SIZE octets)"
    verify_signature "$APK" "$NAME"
    URL="https://github.com/$REPO/releases/download/$TAG/$NAME"
    info "asset : $URL"

    if [ "$CHECK" -eq 0 ]; then
        info "simulation : téléchargement non effectué"
        continue
    fi

    DEST="$TMP/$NAME"
    if ! CODE="$(curl -sSL --max-time 300 --retry 3 -o "$DEST" -w '%{http_code}' "$URL" 2>/dev/null)"; then
        ko "téléchargement échoué : $URL"
        continue
    fi
    if [ "$CODE" != "200" ]; then
        ko "HTTP $CODE sur $URL — aucun asset à comparer"
        continue
    fi
    SIZE="$(stat -c%s "$DEST" 2>/dev/null || echo 0)"
    if [ "$SIZE" -le 0 ]; then
        ko "HTTP 200 mais corps vide sur $URL — rien n'a été servi"
        continue
    fi
    REMOTE_SHA="$(sha256sum "$DEST" | cut -d' ' -f1)"
    if [ "$REMOTE_SHA" = "$LOCAL_SHA" ]; then
        ok "SHA-256 identique à l'asset de $TAG"
    else
        ko "SHA-256 différent de l'asset de $TAG"
        info "local  : $LOCAL_SHA"
        info "release: $REMOTE_SHA"
    fi
done

echo
if [ "$CHECK" -eq 0 ]; then
    if [ "$FAIL" -ne 0 ]; then
        echo "❌ SIMULATION : au moins un APK est invalide ou mal nommé."
        exit 1
    fi
    echo "✅ SIMULATION : $VALID/$TOTAL APK valide(s), signatures vérifiées, aucun téléchargement."
    echo "   Relance avec --check pour comparer chaque asset de release."
    exit 0
fi

if [ "$FAIL" -eq 0 ]; then
    echo "✅ $TOTAL/$TOTAL APK signés v1+v2+v3 et identiques à l'asset de leur release."
else
    echo "❌ au moins un APK a une signature invalide ou ne correspond pas à son asset."
fi
exit "$FAIL"
