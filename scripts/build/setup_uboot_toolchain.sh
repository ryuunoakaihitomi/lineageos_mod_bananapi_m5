#!/bin/bash
# Prepare a system toolchain for the Amlogic U-Boot 2015 build.
# The build script expects CROSS_COMPILE=aarch64-elf- and also probes
# aarch64-none-elf-gcc; Ubuntu only ships aarch64-linux-gnu-*.
set -eu

if ! command -v aarch64-linux-gnu-gcc >/dev/null 2>&1 || \
    ! command -v arm-none-eabi-gcc >/dev/null 2>&1; then
    sudo DEBIAN_FRONTEND=noninteractive apt-get install -y \
        gcc-aarch64-linux-gnu gcc-arm-none-eabi
fi

mkdir -p "$HOME/toolchain/bin"
for f in /usr/bin/aarch64-linux-gnu-*; do
    b=${f##*/}
    ln -sf "$f" "$HOME/toolchain/bin/aarch64-elf-${b#aarch64-linux-gnu-}"
done
ln -sf /usr/bin/aarch64-linux-gnu-gcc "$HOME/toolchain/bin/aarch64-none-elf-gcc"
