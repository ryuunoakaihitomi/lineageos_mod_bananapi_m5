#!/bin/bash
# Build the final BPI-M5 DTB for the TF-card image from source.
#
#   scripts/build/build_final_dtb.sh [LINEAGE_ROOT]
#
# Steps:
#   1. make dtbimage/dtboimage
#   2. merge the product dtbo.img into the new dtb.img
#   3. install the result as out/tf-image/dtb_fixed.img
#
# Run after applying the project patches and loading the build environment
# (source build/envsetup.sh; breakfast m5_tab).
# ROOT uses LINEAGE_ROOT if set, otherwise ~/android/lineage.
set -euo pipefail

ROOT=${1:-${LINEAGE_ROOT:-$HOME/android/lineage}}
cd "$ROOT"

OUT=out/target/product/m5_tab
WORK=out/tf-image
DTB=$WORK/dtb_fixed.img

# 1. Build the base DTB via soong_ui (no envsetup make function needed).
build/soong/soong_ui.bash --make-mode dtbimage dtboimage -j"$(nproc)"

# 2. Merge dtbo.img into dtb.img.
rm -f /tmp/dtbo_final.* /tmp/dtb_final.img
python3 system/libufdt/utils/src/mkdtboimg.py dump "$OUT/dtbo.img" \
    -b /tmp/dtbo_final >/dev/null
fdtoverlay -i "$OUT/dtb.img" -o /tmp/dtb_final.img \
    /tmp/dtbo_final.0 /tmp/dtbo_final.1

# 3. Install the final DTB for image packaging.
mkdir -p "$WORK"
cp -f /tmp/dtb_final.img "$DTB"
