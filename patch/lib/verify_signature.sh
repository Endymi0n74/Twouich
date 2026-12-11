#!/bin/bash
# ═══════════════════════════════════════════════════════════════════════
# verify_signature.sh — signature contrôlée avant publication
# ═══════════════════════════════════════════════════════════════════════
# Module sourcé par patch/build.sh. Il signe l'APK dans work/build, vérifie
# zipalign, v1+v2+v3 et l'empreinte du certificat, puis seulement ensuite
# remplace le livrable de dist/. Une mauvaise clé arrête le build : aucun
# nouveau dist/Twouich_*.apk n'est produit, donc aucune release ne peut partir
# avec un certificat qu'Android refuserait en mise à jour.
#
# Aucune variable globale n'est lue : chaque fonction reçoit ses arguments.
# ═══════════════════════════════════════════════════════════════════════

# verify_signed_apk <apk> <signer.jar> <empreinte attendue> [tmpdir java]
# Sortie : 0 si zipalign, v1+v2+v3 et le certificat concordent ; 1 sinon.
# <tmpdir> garde les fichiers temporaires de Java dans le dépôt (check-dist).
verify_signed_apk() {
    local apk="${1:-}" signer="${2:-}" expected="${3:-}" tmpdir="${4:-}"
    local out cert java_tmp=()
    if [ -z "$apk" ] || [ ! -f "$apk" ]; then
        echo "❌ APK à vérifier introuvable : ${apk:-<vide>}"
        return 1
    fi
    if [ -z "$signer" ] || [ ! -f "$signer" ]; then
        echo "❌ outil de vérification introuvable : ${signer:-<vide>}"
        return 1
    fi
    if [ -z "$expected" ]; then
        echo "❌ CERT_SHA256 vide — impossible de contrôler le certificat"
        return 1
    fi

    [ -n "$tmpdir" ] && java_tmp=("-Djava.io.tmpdir=$tmpdir")
    if ! out="$(java "${java_tmp[@]}" -jar "$signer" -y --verbose -a "$apk" 2>&1)"; then
        echo "❌ le vérificateur de signature échoue pour $apk"
        printf '%s\n' "$out" | tail -5 | sed 's/^/   /'
        return 1
    fi
    if ! printf '%s\n' "$out" | grep -q 'zipalign verified'; then
        echo "❌ zipalign non vérifié pour $apk"
        return 1
    fi
    if ! printf '%s\n' "$out" | grep -Fq 'signature verified [v1, v2, v3]'; then
        echo "❌ schémas de signature incomplets (v1, v2, v3 attendus)"
        printf '%s\n' "$out" | grep -F 'signature verified' | head -2 | sed 's/^/   /'
        return 1
    fi

    cert="$(printf '%s\n' "$out" \
        | sed -nE 's/^[[:space:]]*SHA256: ([0-9a-f]{64}).*/\1/p' \
        | head -1)"
    if [ -z "$cert" ]; then
        echo "❌ empreinte du certificat illisible dans la sortie du vérificateur"
        return 1
    fi
    if [ "$cert" != "$expected" ]; then
        echo "❌ certificat de signature inattendu — Android refuserait la mise à jour"
        echo "   attendu : $expected"
        echo "   obtenu  : $cert"
        return 1
    fi

    echo "✅ zipalign, signature v1+v2+v3 et certificat Twouich vérifiés ($cert)"
    return 0
}

# sign_and_verify_apk <non_signé> <livrable> <staging> <signer.jar> \
#                    <keystore> <alias> <mot de passe> <empreinte attendue>
#
# Signe dans <staging> (build.sh passe work/build), vérifie, puis déplace vers
# le livrable. Sur tout échec, l'APK de travail et son .idsig sont supprimés et
# le livrable déjà présent reste intact.
sign_and_verify_apk() {
    local unsigned="${1:-}" dest="${2:-}" staging="${3:-}" signer="${4:-}"
    local keystore="${5:-}" alias="${6:-}" password="${7:-}" expected="${8:-}"
    local signed out
    if [ -z "$unsigned" ] || [ ! -f "$unsigned" ]; then
        echo "❌ APK non signé introuvable : ${unsigned:-<vide>}"
        return 1
    fi
    if [ -z "$dest" ]; then
        echo "❌ livrable de destination vide"
        return 1
    fi
    if [ -z "$staging" ]; then
        echo "❌ dossier de signature temporaire vide"
        return 1
    fi
    if [ -z "$signer" ] || [ ! -f "$signer" ]; then
        echo "❌ outil de signature introuvable : ${signer:-<vide>}"
        return 1
    fi
    if [ -z "$keystore" ] || [ ! -f "$keystore" ]; then
        echo "❌ keystore introuvable : ${keystore:-<vide>}"
        return 1
    fi
    if [ -z "$alias" ] || [ -z "$password" ]; then
        echo "❌ alias ou mot de passe de signature vide"
        return 1
    fi

    mkdir -p "$staging" "$(dirname "$dest")" || return 1
    signed="$staging/$(basename "$unsigned" .apk)-aligned-signed.apk"
    rm -f -- "$signed" "$signed.idsig"

    if ! out="$(java -jar "$signer" \
            --apks "$unsigned" \
            --ks "$keystore" --ksAlias "$alias" \
            --ksPass "$password" --ksKeyPass "$password" \
            --out "$staging" 2>&1)"; then
        echo "❌ signature en échec — aucun nouveau livrable n'est produit"
        printf '%s\n' "$out" | tail -5 | sed 's/^/   /'
        rm -f -- "$signed" "$signed.idsig"
        return 1
    fi
    if [ ! -f "$signed" ]; then
        echo "❌ APK signé introuvable après signature ($signed)"
        rm -f -- "$signed" "$signed.idsig"
        return 1
    fi
    if ! verify_signed_apk "$signed" "$signer" "$expected"; then
        rm -f -- "$signed" "$signed.idsig"
        return 1
    fi
    if ! mv -f -- "$signed" "$dest"; then
        echo "❌ impossible de renommer $signed en $dest"
        rm -f -- "$signed" "$signed.idsig"
        return 1
    fi

    # uber-apk-signer écrit sa signature détachée à côté du fichier temporaire.
    rm -f -- "$signed.idsig" "$dest.idsig"
    echo "✅ APK signé et vérifié → $dest"
    return 0
}
