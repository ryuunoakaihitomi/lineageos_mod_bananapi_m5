#!/bin/bash
# Package the final TF-card image after the Android image targets are built:
#   out/target/product/m5_tab/{boot.img,recovery.img,super.img}
# Inputs prepared earlier:
#   out/tf-image/dtb_fixed.img                          (build_final_dtb.sh)
#   hardware/amlogic/u-boot_build/uboot-bins/u-boot.bin (build_uboot_offline.sh)
# Output:
#   out/tf-image/lineage-24.0-m5_tab-tf.img.xz
#   out/tf-image/SHA256SUMS
# Raw intermediate images are deleted when packaging succeeds.
# ROOT uses LINEAGE_ROOT if set, otherwise ~/android/lineage.
set -euo pipefail
SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
ROOT=${LINEAGE_ROOT:-$HOME/android/lineage}
cd "$ROOT"

OUT=out/target/product/m5_tab
WORK=out/tf-image
FINAL=$WORK/lineage-24.0-m5_tab-tf.img.xz
FULL=$WORK/lineage-24.0-m5_tab-tf-14G.img
SLIM=$WORK/lineage-24.0-m5_tab-tf.img
SUPER=$WORK/super.raw
SUPER_SLIM=$WORK/super-slim.raw
DTB=$WORK/dtb_fixed.img
UBOOT=hardware/amlogic/u-boot_build/uboot-bins/u-boot.bin
HOSTBIN=out/host/linux-x86/bin
MNT=$WORK/mnt1
mkdir -p "$WORK"

for f in "$OUT/boot.img" "$OUT/recovery.img" "$OUT/super.img" "$DTB" "$UBOOT"; do
    test -s "$f" || { echo "missing input: $f" >&2; exit 1; }
done

# 1. Sparse super.img -> raw super.raw
"$HOSTBIN/simg2img" "$OUT/super.img" "$SUPER"

# 2. Build the full 14 GiB raw image (temporary intermediate)
rm -f "$FULL"
truncate -s 14G "$FULL"
cat > "$WORK/mbr.sfdisk" <<'EOF'
label: dos
unit: sectors

1 : start=8192, size=1048576, type=0c
2 : start=1056768, size=204800, type=83
3 : start=1261568, size=8388608, type=83
4 : start=9650176, size=19709952, type=5
5 : start=9652224, size=19707904, type=83
EOF
sfdisk --force "$FULL" < "$WORK/mbr.sfdisk"
dd if="$UBOOT" of="$FULL" bs=512 seek=1 conv=notrunc

LOOP=$(sudo losetup -Pf --show "$FULL")
trap 'sudo umount "$MNT" || true; sudo losetup -d "$LOOP" || true' EXIT
sudo udevadm settle || true
sleep 1
sudo mkfs.vfat -F 32 -n boot "${LOOP}p1"
sudo mkfs.ext4 -F -O ^metadata_csum -L metadata "${LOOP}p2"
sudo mkfs.ext4 -F -O ^metadata_csum -L userdata "${LOOP}p5"
sudo dd if="$SUPER" of="${LOOP}p3" bs=4M conv=fsync

mkdir -p "$MNT"
sudo mount "${LOOP}p1" "$MNT"
sudo cp "$OUT/boot.img" "$OUT/recovery.img" "$MNT/"
sudo cp "$DTB" "$MNT/dtb.img"
printf '1' | sudo tee "$MNT/boot_ok"
sync
sudo umount "$MNT"
sudo losetup -d "$LOOP"
trap - EXIT

# 3. Build the slim image: MBR/p1/p2 + compact super, stopping before p5
read -r P3_START _ < <(python3 "$SCRIPT_DIR/slim_image.py" layout "$FULL")
python3 "$SCRIPT_DIR/make_slim_super.py" "$SUPER" "$SUPER_SLIM"
SUPER_SLIM_SECTORS=$(( $(stat -c %s "$SUPER_SLIM") / 512 ))
KEEP_SECTORS=$((P3_START + SUPER_SLIM_SECTORS))
KEEP_BYTES=$((KEEP_SECTORS * 512))

rm -f "$SLIM"
dd if="$FULL" of="$SLIM" bs=1M count=$((P3_START / 2048))
dd if="$SUPER_SLIM" of="$SLIM" bs=1M seek=$((P3_START / 2048)) conv=notrunc
truncate -s "$KEEP_BYTES" "$SLIM"
python3 "$SCRIPT_DIR/slim_image.py" mark-fresh "$SLIM"

# 4. Compress the deliverable and write its checksum (basename only, so
#    `cd out/tf-image && sha256sum -c SHA256SUMS` works)
rm -f "$FINAL" "$WORK/SHA256SUMS"
xz -9e -T0 -c "$SLIM" > "$FINAL"
(cd "$WORK" && sha256sum "${FINAL##*/}" > SHA256SUMS)

# 5. Remove raw intermediates; keep only the final xz and SHA256SUMS
rm -f "$FULL" "$SLIM" "$SUPER" "$SUPER_SLIM" "$DTB" \
      "$WORK/mbr.sfdisk" "$WORK/SHA256SUMS.slim" "$WORK/SHA256SUMS.full"
rm -rf "$MNT"
ls -lh "$FINAL" "$WORK/SHA256SUMS"
cat "$WORK/SHA256SUMS"
