#!/bin/bash
# Create a clean source tree backup archive from an online `repo sync` checkout.
#
# Usage:
#   scripts/pack/make_source_archive.sh [SOURCE_ROOT] [OUTPUT]
#
# Defaults:
#   SOURCE_ROOT = $LINEAGE_ROOT (or ~/android/lineage)
#   SNAPSHOT    = $SNAPSHOT (or current UTC date)
#   OUTPUT      = $PROJECT_ROOT/lineage-24.0-source-$SNAPSHOT.tar.xz
#
# Archive layout:
#   lineage-24.0-source-$SNAPSHOT/   clean source tree (no .repo/.git or
#                                    root out/, logs/, scripts/, vm/)
#   PATCH-BASE-COMMITS.txt           synced project revisions
#
# Run after `repo sync` and before applying patches or building.
set -euo pipefail

SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
PROJECT_ROOT=$(cd "$SCRIPT_DIR/../.." && pwd)

SOURCE_ROOT=${1:-${LINEAGE_ROOT:-$HOME/android/lineage}}
SNAPSHOT=${SNAPSHOT:-$(date -u +%Y%m%d)}
OUTPUT=${2:-$PROJECT_ROOT/lineage-24.0-source-$SNAPSHOT.tar.xz}
TOP_DIR=lineage-24.0-source-$SNAPSHOT

[ -d "$SOURCE_ROOT" ] || { echo "missing source tree: $SOURCE_ROOT" >&2; exit 1; }
SOURCE_ROOT=$(cd "$SOURCE_ROOT" && pwd)
SOURCE_NAME=$(basename "$SOURCE_ROOT")

TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT

(cd "$SOURCE_ROOT" && repo manifest -r -o "$TMP/manifest.xml")
MANIFEST_COMMIT=$(git -C "$SOURCE_ROOT/.repo/manifests" rev-parse HEAD)
SYNC_TIME=$(date -u +%Y-%m-%dT%H:%M:%SZ)

python3 "$SCRIPT_DIR/make_base_commits.py" \
    "$TMP/manifest.xml" "$TMP/PATCH-BASE-COMMITS.txt" \
    --manifest-commit "$MANIFEST_COMMIT" \
    --sync-time "$SYNC_TIME"

tar -cf - \
    --sort=name --numeric-owner \
    --anchored \
    --exclude='*/.git' \
    --exclude='*/.repo' \
    --exclude="$SOURCE_NAME/out" \
    --exclude="$SOURCE_NAME/scripts" \
    --exclude="$SOURCE_NAME/logs" \
    --exclude="$SOURCE_NAME/vm" \
    --exclude="$SOURCE_NAME/=" \
    --transform="s,^$SOURCE_NAME,$TOP_DIR," \
    -C "$TMP" PATCH-BASE-COMMITS.txt \
    -C "$(dirname "$SOURCE_ROOT")" "$SOURCE_NAME" |
    xz -9e -T0 --memlimit-compress=70G -c > "$OUTPUT"

echo "wrote $OUTPUT"
