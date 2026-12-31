# OpenWrt on the Sercomm H500-s (Vodafone): both Wi-Fi radios working

Patches, packages and tools to use **both** radios of the Sercomm H500-s (BCM63167) with OpenWrt 25.12:

- **5 GHz** (Quantenna QT3740BC, 802.11ac 4x4): configured from LuCI.
- **2.4 GHz** (radio inside the SoC, N-PHY rev 8 / radio 2057 rev 12): 802.11n on both chains, with a patched [b43-next](https://github.com/aleferri/b43-next).

*[Resumen en español más abajo.](#resumen-en-español)*

## Status

Everything here was tested on **one router, an H500-s `vfes`, with OpenWrt 25.12.6** (kernel 6.12.112). The `lowi` variant shares the device tree but has not been tested.

| | Phone (Huawei P30 Pro) close to the router |
|---|---|
| 5 GHz, through NAT | ~310 Mbit/s down, ~240-280 up |
| 2.4 GHz, HT20 | ~55-70 Mbit/s down, ~60-70 up |
| WireGuard on the router | ~30 Mbit/s (CPU limit) |

Known problems:

- The 2.4 GHz microcode sometimes hangs during heavy uploads ("PSM microcode watchdog fired"). The driver resets it in about 0.4 s and clients stay connected.
- 2.4 GHz is limited to HT20; HT40 has not been tried.
- The 5 GHz module is a separate computer that boots over TFTP from the router, so it comes up one or two minutes after power-on.

## No firmware included

Both radios need proprietary firmware from Broadcom and Quantenna, which cannot be redistributed. You extract it from the Vodafone firmware of your own router (see step 2). Please do not open pull requests with firmware files.

## What is in here

| Path | What it is |
|---|---|
| `openwrt/0001-bmips-h500-s-dts-wifi.patch` | Device tree: `rgmii-txid` on the Quantenna port (the stock `rgmii-id` gave ~2 % FCS errors) and the node for the 2.4 GHz radio |
| `kernel/build-kernel.sh` | Repacks the official 25.12.6 kernel with that device tree and the relocate loader |
| `packages/b43-next-h500s` | 2.4 GHz driver: b43-next at commit 2a16d65 plus patches |
| `packages/quantenna-h500s` | 5 GHz service (`/etc/config/quantenna`), and network tuning for this SoC |
| `packages/luci-app-quantenna` | LuCI page: Network → 5 GHz Wi-Fi |
| `packages/call_qcsapi` | Quantenna control client, from [danitool/openwrt-pkgs](https://github.com/danitool/openwrt-pkgs) |
| `tools/extract_firmware.py` | Gets the firmware out of a dump of the Vodafone image |
| `tools/tftp_ro.py` | Small read-only TFTP server, for recovery from CFE |

## Before you start

**The official images from 25.12.0 to 25.12.6 do not boot on this router**: the decompressed kernel overwrites the boot loader. It was fixed in OpenWrt by [#27338](https://github.com/openwrt/openwrt/pull/27338) (12 December 2026), and **25.12.7 is the first release that includes the fix**. Even so, the official images still lack the device tree changes below, so without them the 2.4 GHz radio is not detected and the 5 GHz link loses packets. Everything in this repository was made and tested for 25.12.6 and has not been tried on 25.12.7.

Writing the wrong kernel leaves the router unbootable. Have a 3.3 V serial adapter at hand before flashing (see [Recovery](#recovery)), and make a copy of the `mtd` partitions first.

## Installation

### 1. Dump the Vodafone firmware

The router has two firmware slots, and installing OpenWrt normally leaves Vodafone's in the other one, as the partition `img1`. Check its number with `cat /proc/mtd`, then from your PC:

```sh
ssh root@192.168.1.1 'cat /dev/mtd10' > img1.bin
```

If both slots already hold OpenWrt, you need a dump from before that.

### 2. Extract the firmware and copy it to the router

```sh
python3 tools/extract_firmware.py img1.bin out
tar c -C out etc lib | ssh root@192.168.1.1 'tar x -C /'
```

`out` should contain `u-boot.bin` and `topaz-linux.lzma.img` (5 GHz), and `ucode22_mimo.fw`, `n0initvals22.fw`, `n0bsinitvals22.fw` and `bcm6362-sprom.bin` (2.4 GHz).

### 3. Build the packages

With the [OpenWrt 25.12.6 SDK](https://downloads.openwrt.org/releases/25.12.6/targets/bmips/bcm63268/), add this repository as a feed:

```sh
echo "src-git h500s https://github.com/jhahvhi/openwrt-h500s.git" >> feeds.conf.default
./scripts/feeds update -a
./scripts/feeds install -a
cat > .config <<CFG
# CONFIG_ALL is not set
# CONFIG_ALL_KMODS is not set
# CONFIG_ALL_NONSHARED is not set
CONFIG_PACKAGE_kmod-b43-next-h500s=m
CONFIG_PACKAGE_quantenna-h500s=m
CONFIG_PACKAGE_luci-app-quantenna=m
CFG
make defconfig
make package/b43-next-h500s/compile package/quantenna-h500s/compile package/luci-app-quantenna/compile
```

Without that `.config` the SDK rebuilds every OpenWrt package. Even with it, the first build is slow, because the SDK also builds the Wi-Fi stack the driver depends on.

Copy the resulting `.apk` files to the router and install them with `apk add --allow-untrusted ./*.apk`. You also need `wpad-basic-mbedtls`, `iw` and `iwinfo` from the official repositories.

### 4. Install the kernel with the new device tree

Without it the 2.4 GHz radio is not detected and the 5 GHz link loses packets. This script is for 25.12.6, with its [SDK and Image Builder](https://downloads.openwrt.org/releases/25.12.6/targets/bmips/bcm63268/):

```sh
SDK=/path/to/sdk IB=/path/to/imagebuilder kernel/build-kernel.sh out-kernel vfes
scp -O out-kernel/kernel.bin root@192.168.1.1:/tmp/
ssh root@192.168.1.1 'mtd write /tmp/kernel.bin kernel && reboot'
```

The kernel must be the same version as the installed system. If you build OpenWrt from source instead, apply `openwrt/0001-bmips-h500-s-dts-wifi.patch` to the tree; that route has not been tested.

### 5. Configure

- 5 GHz: LuCI → Network → 5 GHz Wi-Fi. Set your own name and password before using it.
- 2.4 GHz: LuCI → Network → Wireless, as any other radio. Keep the width at 20 MHz.
- Software flow offloading (Network → Firewall) makes a clear difference in NAT speed.

Avoid `1.1.1.1` as DNS server: the router uses 1.1.1.0/30 to talk to the Quantenna module. `1.0.0.1` works.

## What was wrong, and how it was fixed

**2.4 GHz, second transmit chain.** The driver calibrated TX IQ/LO before that chain's transmitter was in use, so it measured noise and distorted the signal. Patch 0014 repeats the calibration 15-30 s after start-up.

**2.4 GHz, slow downloads.** The power amplifier predistortion (PAPD) was enabled but never calibrated on this radio, and 64-QAM did not get through. Patch 0020 calibrates it: downloads went from ~15 to ~65 Mbit/s.

**2.4 GHz, CPU load on uploads.** Frames were copied from uncached memory, which took a whole core. Patch 0021 adds `rx_uncached=0`, which avoids the copy.

**5 GHz, NAT speed.** All the network work ran on one core. `packet-steering.sh` leaves reception on CPU0 and processing on CPU1, and GRO is disabled on `wan` and `wifi`: from ~175/193 to ~314/278 Mbit/s.

Patches 0001-0004, 0014, 0020 and 0021 are the ones that matter. The rest (0005-0013, 0015-0019 and 0022) are diagnostics.

## Recovery

Serial console: 115200 8N1, 3.3 V, on the connector next to the large electrolytic capacitor. The other one belongs to the Quantenna module.

1. Press a key at power-on to stop at the `CFE>` prompt.
2. Set the board and host addresses with `c`.
3. On the PC, put `h500s.elf` (from `build-kernel.sh`) in an empty directory and serve it: `sudo python3 tools/tftp_ro.py DIR 69`
4. In CFE, run `r <PC address>:h500s.elf`. It boots using the system already in flash.
5. Write a good kernel with `mtd write kernel.bin kernel`.

## Resumen en español

Parches, paquetes y herramientas para usar las **dos** radios del router Sercomm H500-s de Vodafone con OpenWrt 25.12: la de 5 GHz (Quantenna), configurable desde LuCI, y la de 2,4 GHz integrada, con b43-next modificado. Probado en un solo router, variante `vfes`, con OpenWrt 25.12.6.

- **No se incluye firmware.** Es de Broadcom y Quantenna y no se puede redistribuir. `tools/extract_firmware.py` lo saca de la copia del firmware de Vodafone de tu propio router.
- **Las imágenes oficiales de la 25.12.0 a la 25.12.6 no arrancan** en este router. El arreglo llegó en la 25.12.7, pero sus imágenes oficiales siguen sin los cambios del device tree: sin ellos, la radio de 2,4 GHz no se detecta y el enlace con la de 5 GHz pierde paquetes. Todo lo de este repositorio está hecho y probado para la 25.12.6, no para la 25.12.7.
- **Ten a mano un adaptador serie de 3,3 V** antes de grabar nada, por si hay que recuperar el router.

Los pasos están arriba, en [Installation](#installation).

## Credits and licence

- [aleferri/b43-next](https://github.com/aleferri/b43-next), the driver that makes the 2.4 GHz radio possible.
- [danitool](https://github.com/danitool/openwrt-pkgs), for the H500-s groundwork and `call_qcsapi`.
- [danielhuici](https://github.com/openwrt/openwrt/pull/27338), for the boot fix in OpenWrt.

GPL-2.0, except `luci-app-quantenna` (Apache-2.0) and the files that state their own licence. Comes with no warranty: flashing can leave your router unbootable.

Generated with Claude Code
