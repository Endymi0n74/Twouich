#!/bin/bash
# ═══════════════════════════════════════════════════════════════════════
# check-reproducible.sh — prouve que le rebuild local redonne le livrable.
# ═══════════════════════════════════════════════════════════════════════
# Usage :  bash patch/check-reproducible.sh [référence.apk]
#
# Un seul appel. La référence est copiée AVANT tout build — patch/build.sh
# remplace dist/<APK> seulement après signature vérifiée, donc comparer après
# coup comparerait le fichier à lui-même. Puis : rebuild signé, comparaison
# octet pour octet, et relecture de « zipalign verified » et
# « signature verified [v1, v2, v3] » dans la sortie d'uber-apk-signer.
#
# SKIP_SIGNING est ignoré : sans signature, build.sh laisse dist/ intact et la
# comparaison ne prouverait rien (faux vert mesuré le 10/12).
#
# La référence par défaut est dist/<APK_NAME>, lue dans patch/build.sh (source
# unique du nom). Un argument choisit une autre référence : c'est le test
# négatif (une copie avec un octet altéré doit sortir en code 1).
#
# Ne laisse rien derrière : la copie de travail vit sous work/ (ignoré par git)
# et part dans le trap, avec tout *.idsig. Si le build s'interrompt avant
# d'écrire dist/, la référence par défaut est remise en place ; une référence
# passée en argument, elle, n'est jamais recopiée dans dist/ — le livrable suivi
# se récupère par `git checkout -- dist/<APK>`.
set -euo pipefail
unset SKIP_SIGNING

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

APK_NAME="$(sed -n 's/^APK_NAME=//p' patch/build.sh | head -1 | tr -d '"')"
[ -n "$APK_NAME" ] || { echo "❌ APK_NAME introuvable dans patch/build.sh"; exit 1; }
DIST="dist/$APK_NAME"
REFERENCE="${1:-$DIST}"
CUSTOM_REFERENCE=0
[ "$REFERENCE" = "$DIST" ] || CUSTOM_REFERENCE=1
WORK="work/repro-reference"
REF="$WORK/$APK_NAME"

hash_of() { sha256sum "$1" | cut -d' ' -f1; }

restore_if_build_failed() {
    if [ -f "$DIST" ]; then
        return 0
    fi
    if [ "$CUSTOM_REFERENCE" -eq 1 ]; then
        echo "↩️  aucun APK produit ; la référence passée en argument n'est pas recopiée dans dist/"
        echo "   livrable suivi : git checkout -- $DIST"
        return 0
    fi
    cp -p "$REF" "$DIST"
    echo "↩️  aucun APK produit : la référence est remise dans $DIST"
    return 0
}

cleanup() {
    local rc=$?
    restore_if_build_failed
    rm -rf "$WORK"
    rm -f "dist/twouich_unsigned-aligned-signed.apk" "dist/"*.idsig
    exit "$rc"
}
trap cleanup EXIT

[ -f "$REFERENCE" ] || { echo "❌ référence absente : $REFERENCE"; exit 1; }

rm -rf "$WORK"
mkdir -p "$WORK"
touch "$WORK/start.marker"
cp -p "$REFERENCE" "$REF"
REF_SHA="$(hash_of "$REF")"
echo "🔖 référence : $REF_SHA ($(wc -c < "$REF" | tr -d ' ') octets)"

echo "🔨 rebuild signé…"
bash patch/build.sh

if [ ! -f "$DIST" ]; then
    echo "❌ le build n'a produit aucun $DIST"
    exit 1
fi
if [ ! "$DIST" -nt "$WORK/start.marker" ]; then
    echo "❌ $DIST n'a pas été réécrit par le build — signature sautée ?"
    exit 1
fi
NEW_SHA="$(hash_of "$DIST")"

if ! cmp -s "$REF" "$DIST"; then
    echo
    echo "❌ rebuild DIFFÉRENT de la référence — le livrable n'est pas reproductible"
    echo "   référence : $REF_SHA"
    echo "   rebuild   : $NEW_SHA"
    echo "   $DIST garde le rebuild ; livrable suivi : git checkout -- $DIST"
    exit 1
fi
echo "✅ octets identiques : $NEW_SHA"

echo "🔎 zipalign + signature…"
LOG="$WORK/signer.log"
if ! java -jar tools/uber-apk-signer.jar -y --verbose -a "$DIST" > "$LOG" 2>&1; then
    echo "❌ vérification de signature en échec :"
    tail -20 "$LOG"
    exit 1
fi
if ! grep -q "zipalign verified" "$LOG"; then
    echo "❌ zipalign non vérifié :"
    tail -20 "$LOG"
    exit 1
fi
if ! grep -q 'signature verified \[v1, v2, v3\]' "$LOG"; then
    echo "❌ schémas de signature incomplets (v1, v2 et v3 attendus) :"
    tail -20 "$LOG"
    exit 1
fi

echo
echo "✅ reproductible : zipalign + signature v1, v2, v3, octets identiques à la référence."
