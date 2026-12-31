#!/bin/bash
# Repack the official 25.12.6 kernel for the Sercomm H500-s: patched device tree + relocate loader.
# The CFE RAM runs at 0x80A00000, so the kernel must not be decompressed straight to 0x80010000.
#
# Usage: SDK=/path/openwrt-sdk-... IB=/path/openwrt-imagebuilder-... build-kernel.sh OUTDIR [vfes|lowi]
# Needs the SDK with the "base" feed installed (./scripts/feeds update base), patch, perl and python3.
# Output: kernel.bin (JFFS2, for the mtd partition "kernel") and h500s.elf (to boot over TFTP from CFE).
set -euo pipefail
: "${SDK:?set SDK}" "${IB:?set IB}"
OUT=$1; VARIANT=${2:-vfes}
HERE=$(cd "$(dirname "$0")" && pwd)
K=$(echo "$IB"/build_dir/target-mips_mips32_musl/linux-bmips_bcm63268)
L=$(echo "$SDK"/build_dir/target-mips_mips32_musl/linux-bmips_bcm63268/linux-6.*)
H=$IB/staging_dir/host/bin
TREE=$SDK/feeds/base_root
export PATH=$(echo "$SDK"/staging_dir/toolchain-*/bin):$PATH STAGING_DIR=$SDK/staging_dir
mkdir -p "$OUT"; T=$(mktemp -d); trap 'rm -rf "$T"' EXIT

mkdir -p "$T/tree/target/linux/bmips"
cp -r "$TREE/target/linux/bmips/dts" "$T/tree/target/linux/bmips/"
patch -s -d "$T/tree" -p1 < "$HERE/../openwrt/0001-bmips-h500-s-dts-wifi.patch"
D=$T/tree/target/linux/bmips/dts
gcc -E -nostdinc -undef -D__DTS__ -x assembler-with-cpp -I"$D" -I"$L/include" \
  -I"$TREE/target/linux/bmips/files/include" "$D/bcm63167-sercomm-h500-s-$VARIANT.dts" > "$T/board.pp"
"$L/scripts/dtc/dtc" -q -I dts -O dtb -o "$T/board.dtb" "$T/board.pp"
cat "$K/vmlinux" "$T/board.dtb" > "$T/k.bin"

# relocate: runs at 0x81000000 and copies the kernel to 0x80010000
cp -r "$IB/target/linux/generic/image/relocate" "$T/relocate"
make -s -C "$T/relocate" CACHELINE_SIZE=16 CROSS_COMPILE=mips-openwrt-linux-musl- KERNEL_ADDR=0x80010000 LZMA_TEXT_START=0x81000000 >/dev/null
( dd if="$T/relocate/loader.bin" bs=32 conv=sync 2>/dev/null
  perl -e '@s = stat($ARGV[0]); print pack("N", $s[7])' "$T/k.bin"; cat "$T/k.bin" ) > "$T/kr.bin"
"$H/lzma" e "$T/kr.bin" -lc1 -lp2 -pb2 "$T/kr.lzma" >/dev/null 2>&1
python3 "$IB/scripts/cfe-bin-header.py" --input-file "$T/kr.lzma" --output-file "$T/vmlinux.lz" --load-addr 0x81000000 --entry-addr 0x81000000 >/dev/null
mkdir "$T/j"; touch "$T/j/1-openwrt" "$T/j/2-openwrt"; cp "$T/vmlinux.lz" "$T/j/vmlinux.lz"
touch -d "@${SOURCE_DATE_EPOCH:-1792273538}" "$T"/j/*
"$H/mkfs.jffs2" --big-endian --pad --no-cleanmarkers --eraseblock=128KiB --root="$T/j" --output="$OUT/kernel.bin" --compression-mode=none

# ELF for TFTP: lzma-loader at 0x81000000
"$H/lzma" e "$T/k.bin" -lc1 -lp2 -pb2 "$T/k.lzma" >/dev/null 2>&1
cp -r "$IB/target/linux/bmips/image/lzma-loader/src" "$T/ll"
make -s -C "$T/ll" CROSS_COMPILE=mips-openwrt-linux-musl- LZMA_TEXT_START=0x82000000 LOADER_ADDR=0x81000000 \
  KERNEL_ADDR=0x80010000 LOADER_DATA="$T/k.lzma" UART_BASE=0xb0000180 clean all >/dev/null
cp "$T/ll/loader.elf" "$OUT/h500s.elf"
sha256sum "$OUT/kernel.bin" "$OUT/h500s.elf"
