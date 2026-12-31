#!/usr/bin/env python3
"""Servidor TFTP mínimo de solo lectura (RFC 1350, con blksize de RFC 2348).

Uso: tftp_ro.py DIRECTORIO [puerto] [ip_permitida]
Solo sirve ficheros que estén justo en DIRECTORIO (sin subrutas). Las escrituras se rechazan.
"""
import os
import socket
import struct
import sys
import threading
import time

root = os.path.realpath(sys.argv[1])
port = int(sys.argv[2]) if len(sys.argv) > 2 else 69
allowed = sys.argv[3] if len(sys.argv) > 3 else None


def log(*a):
    print(time.strftime("%T"), *a, flush=True)


def send_file(client, name, opts):
    path = os.path.realpath(os.path.join(root, os.path.basename(name)))
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind(("0.0.0.0", 0))
    s.settimeout(2.0)
    if not path.startswith(root + os.sep) or not os.path.isfile(path):
        s.sendto(struct.pack(">HH", 5, 1) + b"File not found\0", client)
        log("no existe:", name)
        return
    blksize = 512
    if "blksize" in opts:
        blksize = max(8, min(1468, int(opts["blksize"])))
        oack = b"blksize\0" + str(blksize).encode() + b"\0"
        s.sendto(struct.pack(">H", 6) + oack, client)
        try:
            data, _ = s.recvfrom(1500)  # ACK 0
        except socket.timeout:
            pass
    data = open(path, "rb").read()
    total = len(data)
    log(f"enviando {name} ({total} B) a {client[0]} blksize={blksize}")
    block, off = 1, 0
    while True:
        chunk = data[off:off + blksize]
        pkt = struct.pack(">HH", 3, block & 0xFFFF) + chunk
        for attempt in range(10):
            s.sendto(pkt, client)
            try:
                while True:
                    ack, addr = s.recvfrom(1500)
                    if addr != client:
                        continue
                    op, bn = struct.unpack(">HH", ack[:4])
                    if op == 4 and bn == block & 0xFFFF:
                        break
                    if op == 5:
                        log("el cliente abortó:", ack[4:])
                        return
                break
            except socket.timeout:
                continue
        else:
            log("sin ACK, se aborta en el bloque", block)
            return
        off += blksize
        if len(chunk) < blksize:
            break
        block += 1
        if block % 1000 == 0:
            log(f"  {off}/{total}")
    log(f"terminado {name}: {total} B")


def main():
    srv = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    srv.bind(("0.0.0.0", port))
    log(f"TFTP solo lectura en :{port}, raíz {root}")
    while True:
        pkt, client = srv.recvfrom(1500)
        if allowed and client[0] != allowed:
            continue
        op = struct.unpack(">H", pkt[:2])[0]
        if op != 1:
            srv.sendto(struct.pack(">HH", 5, 2) + b"Read only\0", client)
            continue
        parts = pkt[2:].split(b"\0")
        name = parts[0].decode(errors="replace")
        opts = {}
        for i in range(2, len(parts) - 1, 2):
            if parts[i]:
                opts[parts[i].decode().lower()] = parts[i + 1].decode()
        log(f"RRQ {name} desde {client} opts={opts}")
        threading.Thread(target=send_file, args=(client, name, opts), daemon=True).start()


if __name__ == "__main__":
    main()
