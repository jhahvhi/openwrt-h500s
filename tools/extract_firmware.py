#!/usr/bin/env python3
"""Extract the Wi-Fi firmware from a dump of the stock Vodafone image of a Sercomm H500-s.

Usage: extract_firmware.py img1.bin OUTDIR

OUTDIR gets the files with the paths they need on the router:
  etc/wlan/u-boot.bin, etc/wlan/topaz-linux.lzma.img      Quantenna module (5 GHz)
  lib/firmware/b43/{ucode22_mimo,n0initvals22,n0bsinitvals22}.fw, bcm6362-sprom.bin   (2.4 GHz)

The firmware is proprietary: use the copy of your own router and do not redistribute it.
"""
import os
import shutil
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))


def filesystems(data):
    """Offsets where each JFFS2 starts: the first root entry (parent inode 1, version 1)."""
    starts, off = [], 0
    while off + 12 <= len(data):
        magic, ntype, totlen = struct.unpack(">HHI", data[off:off + 8])
        if magic != 0x1985 or totlen < 12 or off + totlen > len(data):
            off += 4
            continue
        if ntype == 0xE001 and struct.unpack(">II", data[off + 12:off + 20]) == (1, 1):
            starts.append(off)
        off += (totlen + 3) & ~3
    return starts


def crc8(data):
    """CRC-8 of the Broadcom SPROM (reflected polynomial 0xAB), as in the kernel's bcma/ssb."""
    crc = 0xFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ 0xAB if crc & 1 else crc >> 1
    return crc ^ 0xFF


def run(script, *args):
    subprocess.run([sys.executable, "-I", os.path.join(HERE, script), *map(str, args)],
                   check=True, stdout=subprocess.DEVNULL)


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    img, out = sys.argv[1], sys.argv[2]
    data = open(img, "rb").read()
    starts = filesystems(data)
    if not starts:
        sys.exit("No JFFS2 filesystem found: is this the stock Vodafone image?")
    found = {}
    with tempfile.TemporaryDirectory() as tmp:
        for i, (a, b) in enumerate(zip(starts, starts[1:] + [len(data)])):
            d = os.path.join(tmp, str(i))
            os.mkdir(d)
            run("jffs2_extract.py", img, d, hex(a), hex(b))
            for path in ("lib/modules/wl.ko", "etc/wlan/bcm6362_map.bin",
                         "wlan/u-boot.bin", "wlan/topaz-linux.lzma.img"):
                p = os.path.join(d, path)
                if path not in found and os.path.isfile(p) and not os.path.islink(p):
                    found[path] = p
        missing = {"lib/modules/wl.ko", "etc/wlan/bcm6362_map.bin", "wlan/u-boot.bin",
                   "wlan/topaz-linux.lzma.img"} - set(found)
        if missing:
            sys.exit("Not found in the image: " + ", ".join(sorted(missing)))

        wlan, b43 = os.path.join(out, "etc/wlan"), os.path.join(out, "lib/firmware/b43")
        os.makedirs(wlan, exist_ok=True)
        os.makedirs(b43, exist_ok=True)
        shutil.copyfile(found["wlan/u-boot.bin"], os.path.join(wlan, "u-boot.bin"))
        shutil.copyfile(found["wlan/topaz-linux.lzma.img"], os.path.join(wlan, "topaz-linux.lzma.img"))
        run("wl_fwcut.py", found["lib/modules/wl.ko"], b43, 22)

        # The stock SPROM map has a stale CRC in its last word; b43 checks it.
        sprom = bytearray(open(found["etc/wlan/bcm6362_map.bin"], "rb").read())
        words = b"".join(sprom[i:i + 2][::-1] for i in range(0, 440, 2))
        sprom[438] = crc8(words[:439])
        open(os.path.join(b43, "bcm6362-sprom.bin"), "wb").write(sprom)

    for root, _, files in os.walk(out):
        for f in sorted(files):
            p = os.path.join(root, f)
            print(f"{os.path.getsize(p):>9}  {os.path.relpath(p, out)}")


if __name__ == "__main__":
    main()
