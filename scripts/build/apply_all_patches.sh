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
PATCH_DIR=$(cd "$PATCH_DIR" && pwd)

shopt -s nullglob
candidates=("$PATCH_DIR"/*.patch)
if [ "${#candidates[@]}" -eq 0 ]; then
    echo "ERROR: no *.patch files found in $PATCH_DIR" >&2
    exit 1
fi
mapfile -t PATCHES < <(printf '%s\n' "${candidates[@]}" | LC_ALL=C sort)

cd "$ROOT"

# Offline source archives ship without .repo/ or per-project .git/.
# Recreate the small repo metadata files the build depends on from the pinned
# manifest:
#   - .repo/project.list: read by kernel_kleaf_manifest.py for Kleaf
#   - .repo/manifest.xml and .repo/repo/repo: used by build-manifest_xml.mk
# Files already present from a real `repo init` checkout are left untouched.
find_pinned_manifest() {
    local project_root=$1 manifest="" f
    if [ -n "${MANIFEST_XML:-}" ]; then
        printf '%s\n' "$MANIFEST_XML"
        return 0
    fi
    if [ -n "${SNAPSHOT:-}" ]; then
        printf '%s\n' "$project_root/manifests/m5-pinned-$SNAPSHOT.xml"
        return 0
    fi
    for f in "$project_root"/manifests/m5-pinned-*.xml; do
        if [ -f "$f" ]; then
            manifest=$f
        fi
    done
    if [ -n "$manifest" ]; then
        printf '%s\n' "$manifest"
    fi
}

if [ ! -f "$ROOT/.repo/project.list" ] \
   || [ ! -f "$ROOT/.repo/manifest.xml" ] \
   || [ ! -f "$ROOT/.repo/repo/repo" ]; then
    project_root=${PROJECT_ROOT:-$(cd "$PATCH_DIR/.." && pwd)}
    manifest=$(find_pinned_manifest "$project_root")
    if [ -n "$manifest" ] && [ -f "$manifest" ]; then
        mkdir -p "$ROOT/.repo/repo"
        if [ ! -f "$ROOT/.repo/project.list" ]; then
            python3 - "$manifest" "$ROOT/.repo/project.list" <<'PY'
import sys
import xml.etree.ElementTree as ET

root = ET.parse(sys.argv[1]).getroot()
paths = sorted({
    p.get("path") or p.get("name")
    for p in root.findall("project")
    if p.get("path") or p.get("name")
})
with open(sys.argv[2], "w", encoding="utf-8", newline="\n") as f:
    for path in paths:
        f.write(path + "\n")
PY
        fi
        if [ ! -f "$ROOT/.repo/manifest.xml" ]; then
            cp -f "$manifest" "$ROOT/.repo/manifest.xml"
        fi
        if [ ! -f "$ROOT/.repo/repo/repo" ]; then
            cat > "$ROOT/.repo/repo/repo" <<'PY'
#!/usr/bin/env python3
"""Minimal `repo manifest` stand-in for offline source archives."""
import pathlib
import sys

manifest = pathlib.Path(__file__).resolve().parent.parent / "manifest.xml"
sys.stdout.buffer.write(manifest.read_bytes())
PY
            chmod +x "$ROOT/.repo/repo/repo"
        fi
        echo "prepared .repo metadata from $manifest"
    else
        echo "WARNING: .repo metadata is incomplete and no pinned manifest was found" \
             "under $project_root/manifests (set PROJECT_ROOT and SNAPSHOT)" >&2
    fi
fi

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
