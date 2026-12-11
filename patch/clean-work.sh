#!/bin/bash
# ═══════════════════════════════════════════════════════════════════════
# clean-work.sh — caches et traces du dossier de travail
# ═══════════════════════════════════════════════════════════════════════
# Une seule liste de cibles (TARGETS, plus bas) alimente l'aide ET la
# collecte : aucune cible ne peut être annoncée sans être traitée, ni
# traitée sans être annoncée.
#
#   bash patch/clean-work.sh --caches         # simulation des caches
#   bash patch/clean-work.sh --traces         # simulation des traces
#   bash patch/clean-work.sh --all            # simulation des deux
#   bash patch/clean-work.sh --all --apply    # suppression réelle
#
# Sans --apply, rien n'est supprimé : chaque cible est affichée avec sa
# taille, puis le total. C'est le mode par défaut.
#
# Ne touche JAMAIS : dist/, keys/, tools/, patch/upstream/. Un garde-fou en
# dur le refuse même si une future cible les visait. work/upstream/ (source
# de secours) et work/published/ (copie de livrable) ne sont pas des cibles.
#
# Sortie : 0 si tout s'est bien passé, 1 si une suppression échoue.
# ═══════════════════════════════════════════════════════════════════════
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# Sans -e : si la racine n'est pas atteignable, les rm -rf relatifs partiraient
# du répertoire de l'appelant. On s'arrête avant tout.
cd "$ROOT" || { echo "❌ racine illisible : $ROOT" >&2; exit 1; }

# ── Liste unique des cibles ─────────────────────────────────────────────
# Format : catégorie|chemin|description
#
# `__pycache__` est un jeton, pas un chemin : il découvre récursivement les
# dossiers __pycache__ et les *.pyc / *.pyo isolés, hors chemins protégés.
# Les autres chemins peuvent être des globs (`work/smoke_*`). Un chemin est
# collecté s'il existe ; la description est affichée par `--help`.
TARGETS=(
    "caches|work/build|Recompilation apktool (patch/build.sh)"
    "caches|work/decoded|Arbre apktool décodé (patch/build.sh)"
    "caches|work/decoded.twouich-greffes|Empreinte des greffes de patch.py"
    "caches|work/inspect|Arbre de décodage manuel (apktool d)"
    "caches|__pycache__|Caches Python : __pycache__, *.pyc, *.pyo"
    "traces|work/device-test|Captures logcat et dumps uiautomator"
    "traces|work/repro-reference|Copie et journal de check-reproducible.sh"
    "traces|work/branding|Aperçus générés par make_brand.py"
    "traces|work/verify|Arbres de vérification manuels"
    "traces|work/tmp|Brouillons temporaires"
    "traces|work/clean-test.*|Faux dépôts laissés par test_clean_work.sh"
    "traces|work/check-dist.*|Temporaires de patch/check-dist.sh"
    "traces|work/captures|Captures d'écran"
    "traces|work/smoke_*|Traces des tests fumée"
    "traces|work/*.log|Journaux à la racine de work/"
    "traces|work/*.png|Captures à la racine de work/"
    "traces|work/*.jpg|Photos à la racine de work/"
)

validate_targets() { # une catégorie inconnue ne doit pas tomber en silence dans `traces`
    local entry cat path desc
    for entry in "${TARGETS[@]}"; do
        IFS='|' read -r cat path desc <<< "$entry"
        case "$cat" in
            caches|traces) ;;
            *) echo "❌ TARGETS : catégorie inconnue « $cat » — $entry" >&2; exit 1 ;;
        esac
        if [ -z "$path" ] || [ -z "$desc" ]; then
            echo "❌ TARGETS : chemin ou description vide — $entry" >&2
            exit 1
        fi
    done
}

validate_targets

list_targets() {
    local entry cat path desc
    for entry in "${TARGETS[@]}"; do
        IFS='|' read -r cat path desc <<< "$entry"
        printf '  [%s] %-30s %s\n' "$cat" "$path" "$desc"
    done
}

usage() {
    cat <<'EOF'
Usage : bash patch/clean-work.sh [--caches] [--traces] [--all] [--apply]

  --caches   caches régénérés (build, arbres décodés, bytecode Python)
  --traces   captures et diagnostics de work/
  --all      les deux catégories
  --apply    supprime réellement ; sans ce drapeau, simulation avec tailles

Cibles (liste unique, utilisée aussi par la collecte) :
EOF
    list_targets
    cat <<'EOF'

Ne touche jamais : dist/, keys/, tools/, patch/upstream/.
work/upstream/ (source de secours) et work/published/ (copie de livrable)
ne sont pas des cibles.
EOF
}

APPLY=0
WANT_CACHES=0
WANT_TRACES=0

while [ $# -gt 0 ]; do
    case "$1" in
        --caches) WANT_CACHES=1 ;;
        --traces) WANT_TRACES=1 ;;
        --all)    WANT_CACHES=1; WANT_TRACES=1 ;;
        --apply)  APPLY=1 ;;
        -h|--help) usage; exit 0 ;;
        *) echo "option inconnue : $1" >&2; usage >&2; exit 2 ;;
    esac
    shift
done

if [ "$WANT_CACHES" -eq 0 ] && [ "$WANT_TRACES" -eq 0 ]; then
    usage >&2
    exit 2
fi

# ── Garde-fous ──────────────────────────────────────────────────────────
# Ces chemins ne sont jamais des cibles, quel que soit l'appel.
PROTECTED=(dist keys tools patch/upstream)
# Conservés même si une future ligne de TARGETS les visait.
KEEP=(work/upstream work/published)

safe_target() { # safe_target <chemin relatif> — faux si protégé, absolu ou hors racine
    local p="$1" prot
    # Tout « .. » est refusé : une cible forgée `work/../dist` passerait sinon
    # le préfixe `work/` et la protection ci-dessous.
    case "$p" in
        ""|"."|".."|/*|*..*) return 1 ;;
    esac
    for prot in "${PROTECTED[@]}" "${KEEP[@]}"; do
        case "$p" in
            "$prot"|"$prot"/*) return 1 ;;
        esac
    done
    [ -e "$ROOT/$p" ]
}

# Seconde barrière : une cible doit rester dans work/, être un cache Python,
# ou être un cache de build. Une liste corrompue ne peut pas emporter autre chose.
allowed_target() {
    case "$1" in
        # `__pycache__` nu : le dossier à la racine du dépôt (find le rend
        # sans préfixe `./`). Sans lui, il était annoncé puis refusé.
        work/*|__pycache__|*/__pycache__|*.pyc|*.pyo) return 0 ;;
    esac
    return 1
}

human() { # human <kilooctets> — taille lisible, arrondie
    awk -v kb="${1:-0}" 'BEGIN {
        if (kb >= 1048576)      printf "%.1f G", kb / 1048576
        else if (kb >= 1024)    printf "%.1f M", kb / 1024
        else                    printf "%d K", kb
    }'
}

size_kb() {
    local kb
    kb="$(du -sk -- "$1" 2>/dev/null | awk '{print $1; exit}')"
    printf '%s' "${kb:-0}"
}

# ── Collecte, depuis TARGETS uniquement ─────────────────────────────────
SELECTED_CACHES=()
SELECTED_TRACES=()

append_target() { # append_target <catégorie> <chemin>
    if [ "$1" = "caches" ]; then
        SELECTED_CACHES+=("$2")
    else
        SELECTED_TRACES+=("$2")
    fi
}

discover_python_caches() { # discover_python_caches <catégorie>
    local category="$1" p
    while IFS= read -r p; do
        [ -n "$p" ] && append_target "$category" "${p#./}"
    done < <(find . \
        -path ./.git -prune -o \
        -path ./dist -prune -o \
        -path ./keys -prune -o \
        -path ./tools -prune -o \
        -path ./work -prune -o \
        -path ./patch/upstream -prune -o \
        -type d -name '__pycache__' -print 2>/dev/null | LC_ALL=C sort)
    while IFS= read -r p; do
        [ -n "$p" ] && append_target "$category" "${p#./}"
    done < <(find . \
        -path ./.git -prune -o \
        -path ./dist -prune -o \
        -path ./keys -prune -o \
        -path ./tools -prune -o \
        -path ./work -prune -o \
        -path ./patch/upstream -prune -o \
        -type f \( -name '*.pyc' -o -name '*.pyo' \) \
        -not -path '*/__pycache__/*' -print 2>/dev/null | LC_ALL=C sort)
}

collect_category() { # collect_category <catégorie>
    local category="$1" entry cat path desc p
    for entry in "${TARGETS[@]}"; do
        IFS='|' read -r cat path desc <<< "$entry"
        [ "$cat" = "$category" ] || continue
        if [ "$path" = "__pycache__" ]; then
            discover_python_caches "$category"
            continue
        fi
        for p in $path; do
            [ -e "$p" ] && append_target "$category" "$p"
        done
    done
}

# ── Rapport (tailles) ───────────────────────────────────────────────────
TOTAL_KB=0
TOTAL_ITEMS=0

report() { # report <titre> <cibles…>
    local title="$1"; shift
    local p kb n=0 subtotal=0
    printf '\n── %s ──\n' "$title"
    for p in "$@"; do
        [ -e "$p" ] || continue
        kb="$(size_kb "$p")"
        subtotal=$((subtotal + kb))
        n=$((n + 1))
        printf '  %10s  %s\n' "$(human "$kb")" "$p"
    done
    if [ "$n" -eq 0 ]; then
        printf '  (rien à nettoyer)\n'
    else
        printf '  %10s  total (%d élément(s))\n' "$(human "$subtotal")" "$n"
    fi
    TOTAL_KB=$((TOTAL_KB + subtotal))
    TOTAL_ITEMS=$((TOTAL_ITEMS + n))
}

# ── Suppression ─────────────────────────────────────────────────────────
REMOVED=0

remove_targets() { # remove_targets <cibles…>
    local p
    for p in "$@"; do
        [ -e "$p" ] || continue
        if ! safe_target "$p" || ! allowed_target "$p"; then
            printf '  ⛔ refusé (chemin protégé ou hors périmètre) : %s\n' "$p"
            RC=1
            continue
        fi
        if rm -rf -- "$p" 2>/dev/null && [ ! -e "$p" ]; then
            REMOVED=$((REMOVED + 1))
        else
            printf '  ❌ échec de suppression : %s\n' "$p"
            RC=1
        fi
    done
}

# ── Exécution ───────────────────────────────────────────────────────────
RC=0
if [ "$WANT_CACHES" -eq 1 ]; then
    collect_category caches
fi
if [ "$WANT_TRACES" -eq 1 ]; then
    collect_category traces
fi

echo "═══════════════════════════════════════════════"
echo "  Twouich — nettoyage du dossier de travail"
echo "═══════════════════════════════════════════════"
if [ "$APPLY" -eq 1 ]; then
    echo "Mode : SUPPRESSION (--apply)"
else
    echo "Mode : SIMULATION (aucune suppression)"
fi

if [ "$WANT_CACHES" -eq 1 ]; then
    report "Caches" ${SELECTED_CACHES[@]+"${SELECTED_CACHES[@]}"}
fi
if [ "$WANT_TRACES" -eq 1 ]; then
    report "Traces" ${SELECTED_TRACES[@]+"${SELECTED_TRACES[@]}"}
fi

echo ""
printf 'Total : %s — %d élément(s)\n' "$(human "$TOTAL_KB")" "$TOTAL_ITEMS"

if [ "$APPLY" -eq 0 ]; then
    echo "Simulation : rien n'a été supprimé. Relance avec --apply pour supprimer."
    exit 0
fi

echo ""
echo "Suppression…"
if [ "$WANT_CACHES" -eq 1 ]; then
    remove_targets ${SELECTED_CACHES[@]+"${SELECTED_CACHES[@]}"}
fi
if [ "$WANT_TRACES" -eq 1 ]; then
    remove_targets ${SELECTED_TRACES[@]+"${SELECTED_TRACES[@]}"}
fi

echo ""
if [ "$RC" -eq 0 ]; then
    printf '✅ %d élément(s) supprimé(s) — %s libérés.\n' "$REMOVED" "$(human "$TOTAL_KB")"
else
    printf '❌ %d élément(s) supprimé(s) ; au moins une suppression a échoué.\n' "$REMOVED"
fi
exit "$RC"
