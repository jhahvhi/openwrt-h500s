#!/usr/bin/env python3
"""Extractor mínimo de JFFS2 big-endian (volcado NAND sin OOB). Solo usa la biblioteca estándar.

Uso: jffs2_extract.py imagen.bin dir_salida [offset_inicio] [offset_fin]
Soporta las compresiones none, zero, zlib, rtime y lzma (la de OpenWrt/Broadcom).
"""
import lzma
import os
import struct
import sys
import zlib
from collections import defaultdict

MAGIC = 0x1985
DIRENT, INODE = 0xE001, 0xE002


def rtime_decompress(src, dlen):
    out = bytearray()
    positions = [0] * 256
    i = 0
    while len(out) < dlen and i + 1 < len(src):
        value = src[i]; i += 1
        out.append(value)
        repeat = src[i]; i += 1
        backoffs = positions[value]
        positions[value] = len(out)
        for _ in range(repeat):
            out.append(out[backoffs]); backoffs += 1
    return bytes(out[:dlen])


def lzma_decompress(src, dlen):
    # Parámetros del LZMA de JFFS2 en OpenWrt: lc=0 lp=0 pb=0, diccionario de 8 KiB (0x2000)
    for props in ({"lc": 0, "lp": 0, "pb": 0, "dict_size": 0x2000},
                  {"lc": 3, "lp": 0, "pb": 2, "dict_size": 0x100000}):
        try:
            d = lzma.LZMADecompressor(lzma.FORMAT_RAW, filters=[dict(id=lzma.FILTER_LZMA1, **props)])
            out = d.decompress(src, max_length=dlen)
            if len(out) == dlen:
                return out
        except lzma.LZMAError:
            pass
    # Variante de Broadcom: cabecera .lzma de 13 bytes
    try:
        return lzma.decompress(src, format=lzma.FORMAT_ALONE)[:dlen]
    except lzma.LZMAError:
        return None


def main():
    img, out = sys.argv[1], sys.argv[2]
    data = open(img, "rb").read()
    start = int(sys.argv[3], 0) if len(sys.argv) > 3 else 0
    end = int(sys.argv[4], 0) if len(sys.argv) > 4 else len(data)

    dirents = {}  # (pino, name) -> (version, ino, type)
    inodes = defaultdict(list)  # ino -> [(version, mode, isize, offset, dsize, compr, payload)]
    comprs = defaultdict(int)
    off = start
    while off + 12 <= end:
        magic, ntype, totlen = struct.unpack(">HHI", data[off:off + 8])
        if magic != MAGIC or totlen < 12 or off + totlen > end:
            off += 4
            continue
        node = data[off:off + totlen]
        if ntype == DIRENT:
            pino, ver, ino, mctime, nsize, typ = struct.unpack(">IIIIBB", node[12:30])
            name = node[40:40 + nsize].decode(errors="replace")
            k = (pino, name)
            if k not in dirents or dirents[k][0] < ver:
                dirents[k] = (ver, ino, typ)
        elif ntype == INODE:
            (ino, ver, mode, uid, gid, isize, at, mt, ct, foff, csize, dsize,
             compr, ucompr, flags) = struct.unpack(">IIIHHIIIIIIIBBH", node[12:60])
            inodes[ino].append((ver, mode, isize, foff, dsize, compr, node[68:68 + csize]))
            comprs[compr] += 1
        off += (totlen + 3) & ~3

    print("compresiones:", dict(comprs), "dirents:", len(dirents), "inodos:", len(inodes))

    children = defaultdict(list)
    for (pino, name), (ver, ino, typ) in dirents.items():
        if ino:  # ino 0 = borrado
            children[pino].append((name, ino))

    def build(ino):
        nodes = sorted(inodes.get(ino, []), key=lambda n: n[0])
        if not nodes:
            return None, b""
        mode, isize = nodes[-1][1], nodes[-1][2]
        buf = bytearray(isize)
        bad = 0
        for ver, _, _, foff, dsize, compr, payload in nodes:
            if compr == 0:
                chunk = payload[:dsize]
            elif compr == 1:
                chunk = b"\0" * dsize
            elif compr == 6:
                try:
                    chunk = zlib.decompress(payload)
                except zlib.error:
                    chunk = None
            elif compr == 2:
                chunk = rtime_decompress(payload, dsize)
            elif compr == 8:
                chunk = lzma_decompress(payload, dsize)
            else:
                chunk = None
            if chunk is None:
                bad += 1
                continue
            buf[foff:foff + len(chunk)] = chunk[:max(0, isize - foff)]
        if bad:
            print(f"  aviso: ino {ino}: {bad} nodos sin descomprimir", file=sys.stderr)
        return mode, bytes(buf[:isize])

    def walk(pino, path):
        for name, ino in children.get(pino, []):
            p = os.path.join(path, name)
            mode, content = build(ino)
            if mode is None:
                continue
            kind = mode & 0o170000
            if kind == 0o040000:
                os.makedirs(p, exist_ok=True)
                walk(ino, p)
            elif kind == 0o120000:
                try:
                    os.symlink(content.decode(errors="replace"), p)
                except OSError:
                    pass
            elif kind == 0o100000:
                with open(p, "wb") as f:
                    f.write(content)
                os.chmod(p, 0o644)

    os.makedirs(out, exist_ok=True)
    walk(1, out)


if __name__ == "__main__":
    main()
