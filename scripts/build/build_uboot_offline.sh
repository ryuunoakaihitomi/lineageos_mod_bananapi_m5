#!/bin/bash
# Build Amlogic U-Boot 2015 offline using local FIP backup and system toolchain.
# Usage: scripts/build/build_uboot_offline.sh [LINEAGE_ROOT]
set -euo pipefail

ROOT=${1:-${LINEAGE_ROOT:-$HOME/android/lineage}}
FIP_CACHE=${FIP_CACHE:-$PROJECT_ROOT/.fip-cache}
FIP_REPO=${FIP_REPO:-$FIP_CACHE/deadpool_u-boot}

export PATH="$HOME/toolchain/bin:$PATH"

test -d "$FIP_REPO" || {
    echo "missing local FIP repo: $FIP_REPO" >&2
    echo "extract downloads/fip/deadpool_u-boot-aml-fip-fb9edf8d.tar.gz into $FIP_CACHE first (gives $FIP_REPO)" >&2
    exit 1
}
test -d "$ROOT/hardware/amlogic/u-boot_build" || {
    echo "missing U-Boot build dir under $ROOT" >&2
    exit 1
}

export GIT_CONFIG_COUNT=1
export GIT_CONFIG_KEY_0="url.file://${FIP_REPO}.insteadOf"
export GIT_CONFIG_VALUE_0="https://github.com/Stricted/deadpool_u-boot.git"

cd "$ROOT/hardware/amlogic/u-boot_build"
./collect-m5_binaries-git-refboard.sh sm1 sm1_bananapim5_v1
