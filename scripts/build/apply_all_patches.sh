#!/bin/bash
# Apply every source patch in PATCH_DIR/*.patch (sorted by filename) to the
# LineageOS source tree.
#
#   scripts/build/apply_all_patches.sh [LINEAGE_ROOT]
#
# PATCH_DIR must point to the project's patches/ directory. All patches are
# source-tree-relative and applied from the Lineage root with patch -p1
# --fuzz=0. Re-running skips already-applied patches and applies the rest.
set -euo pipefail

ROOT=${1:-${LINEAGE_ROOT:-$HOME/android/lineage}}
: "${PATCH_DIR:?PATCH_DIR is not set; export PATCH_DIR to the project patches directory}"

test -d "$ROOT" || { echo "missing source tree: $ROOT" >&2; exit 1; }
test -d "$PATCH_DIR" || { echo "missing patch dir: $PATCH_DIR" >&2; exit 1; }

shopt -s nullglob
candidates=("$PATCH_DIR"/*.patch)
if [ "${#candidates[@]}" -eq 0 ]; then
    echo "ERROR: no *.patch files found in $PATCH_DIR" >&2
    exit 1
fi
mapfile -t PATCHES < <(printf '%s\n' "${candidates[@]}" | LC_ALL=C sort)

cd "$ROOT"

applied=0
for (( idx=${#PATCHES[@]}-1; idx >= 0; idx-- )); do
    if patch -p1 -R --batch --force --fuzz=0 --dry-run < "${PATCHES[$idx]}" >/dev/null 2>&1; then
        applied=$((idx + 1))
        break
    fi
done

if [ "$applied" -eq "${#PATCHES[@]}" ]; then
    echo "already applied: all ${#PATCHES[@]} patches present"
    exit 0
fi

for (( idx=applied; idx < ${#PATCHES[@]}; idx++ )); do
    patch_file=${PATCHES[$idx]}
    echo "applying ${patch_file##*/}"
    if ! patch -p1 --batch --forward --fuzz=0 --dry-run < "$patch_file" >/dev/null 2>&1; then
        echo "ERROR: ${patch_file##*/} does not apply cleanly; earlier patches remain applied" >&2
        exit 1
    fi
    patch -p1 --batch --forward --fuzz=0 --no-backup-if-mismatch < "$patch_file"
done

remaining=$(( ${#PATCHES[@]} - applied ))
if [ "$applied" -eq 0 ]; then
    echo "applied $remaining patches from $PATCH_DIR"
else
    echo "applied $remaining new patches ($applied already present) from $PATCH_DIR"
fi
