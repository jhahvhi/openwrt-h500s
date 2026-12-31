#!/usr/bin/env python3
"""Corta el microcódigo y los initvals de un wl.ko (MIPS big-endian, sin strip) al formato de b43.

Uso: wl_fwcut.py wl.ko dir_salida REV
Genera ucode<REV>_mimo.fw, n0initvals<REV>.fw y n0bsinitvals<REV>.fw (formato b43-fwcutter):
  cabecera: u8 tipo ('u'/'i'), u8 versión (1), 2 bytes de relleno, be32 tamaño
    (bytes en el ucode, número de entradas en los initvals)
  ucode: palabras be32
  initvals: be16 offset_size (offset | 0x8000 si es de 32 bits) + be16 o be32 valor
Formato de los initvals en wl.ko: struct { u16 addr; u16 size; u32 value; }, terminado en addr 0xffff.
"""
import os
import struct
import sys


def parse_elf(data):
    assert data[:4] == b"\x7fELF" and data[4] == 1 and data[5] == 2, "solo ELF32 big-endian"
    e_shoff, = struct.unpack(">I", data[32:36])
    e_shentsize, e_shnum, e_shstrndx = struct.unpack(">HHH", data[46:52])
    secs = []
    for i in range(e_shnum):
        o = e_shoff + i * e_shentsize
        name, typ, flags, addr, off, size, link, info, align, entsize = struct.unpack(">IIIIIIIIII", data[o:o + 40])
        secs.append(dict(name=name, type=typ, off=off, size=size, link=link, entsize=entsize))
    shstr = secs[e_shstrndx]
    for s in secs:
        s["name"] = data[shstr["off"] + s["name"]:].split(b"\0", 1)[0].decode()
    syms = {}
    for s in secs:
        if s["type"] != 2:  # SHT_SYMTAB
            continue
        strtab = secs[s["link"]]
        for j in range(s["size"] // 16):
            o = s["off"] + j * 16
            st_name, st_value, st_size, st_info, st_other, st_shndx = struct.unpack(">IIIBBH", data[o:o + 16])
            n = data[strtab["off"] + st_name:].split(b"\0", 1)[0].decode(errors="replace")
            if n and st_shndx < len(secs):
                syms[n] = (secs[st_shndx], st_value, st_size)
    return syms


def sym_bytes(data, syms, name):
    sec, val, size = syms[name]
    return data[sec["off"] + val:sec["off"] + val + size]


def hdr(kind, size):
    return struct.pack(">BBxxI", ord(kind), 1, size)


def initvals(raw):
    out, n = bytearray(), 0
    for i in range(0, len(raw) - 7, 8):
        addr, size, value = struct.unpack(">HHI", raw[i:i + 8])
        if addr == 0xFFFF:
            break
        if size == 2:
            out += struct.pack(">HH", addr, value & 0xFFFF)
        elif size == 4:
            out += struct.pack(">HI", addr | 0x8000, value)
        else:
            raise ValueError(f"tamaño raro {size} en addr {addr:#x}")
        n += 1
    return hdr("i", n) + out, n


def main():
    ko, out, rev = sys.argv[1], sys.argv[2], sys.argv[3]
    data = open(ko, "rb").read()
    syms = parse_elf(data)
    os.makedirs(out, exist_ok=True)

    usz, = struct.unpack(">I", sym_bytes(data, syms, f"d11ucode{rev}_mimosz"))
    ucode = sym_bytes(data, syms, f"d11ucode{rev}_mimo")[:usz]
    open(os.path.join(out, f"ucode{rev}_mimo.fw"), "wb").write(hdr("u", len(ucode)) + ucode)
    print(f"ucode{rev}_mimo.fw: {len(ucode)} bytes")

    for kind in ("n0initvals", "n0bsinitvals"):
        blob, n = initvals(sym_bytes(data, syms, f"d11{kind}{rev}"))
        open(os.path.join(out, f"{kind}{rev}.fw"), "wb").write(blob)
        print(f"{kind}{rev}.fw: {n} entradas")


if __name__ == "__main__":
    main()
