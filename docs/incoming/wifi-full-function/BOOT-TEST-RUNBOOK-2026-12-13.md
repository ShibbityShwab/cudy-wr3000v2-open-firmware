# Boot-test runbook - latest integrated image `fc4369ba...` (recovery-gated)

**Status:** prepared, NOT executed. This is a high-blast-radius device action: owner-attended,
recovery door armed, and the stock pair-A image kept intact. No agent fires this unattended.

## Artefact

| item | value |
| --- | --- |
| sysupgrade container | `bin/targets/hisilicon/luofu/openwrt-hisilicon-luofu-cudy_wr3000-v2-squashfs-sysupgrade.bin` |
| size / sha256 | 7,076,160 B / `fc4369ba22124d0e638f729a304cdf71319200e63daee9821fb9bce4c8e9d557` |
| kernel | Linux 6.18.67 (`Image Name: Linux-6.18.67`, load/entry 0x80608000) |
| driver | `kmod-hi5622-wifi 6.18.67-r1` (D374b fix, 125 params, vermagic 6.18.67) |
| integration | `/etc/config/hi5622`, `/etc/modprobe.d/hi5622.conf`, `/usr/sbin/hi5622-load`, `/etc/init.d/hi5622`, `/etc/rc.d/S96hi5622`, `/etc/hi5622/hostapd-wpa2.conf` |

## Preconditions (all must be true)

1. `tools/bench-link.sh` PASS; `tools/recovery-card.sh` READY (UDP 69, recovery.bin
   md5 `bc40580943e8a9865bb8288d3294f687`).
2. UART read-only capture running to an absolute path (`tools/uart-capture.sh`); never
   transmit on the tty.
3. The stock **pair A** remains bootable (the fallback); the current pair B is the working
   image. Do not erase pair A.
4. `tools/check-init-shadow.sh` PASS; the host A118 pair restored (no leftovers).
5. Owner at the bench with the power/RESET recovery in reach.

## Pre-check already done (2026-12-13, read-only)

`sysupgrade -T` on the running pair B accepted this container (RC=0; `image check passed`,
structural only). The checker states the A/B install path writes the **inactive** pair; from
pair B that would be pair A (the stock fallback), so the stock-telnet path below is preferred.

## Install path

Use the proven stock-telnet transport from a stock pair-A boot
(`tools/stock-telnet-install.sh`, see `opensource/docs/incoming/wifi-image-integration/DEPLOY.md`):
it writes the inactive pair (kernelb mtd12 + rootfsb mtd14), verifies the written slot hashes,
and hands control back to pair B. The kernel member changes (6.18.67), so this is **not** a
rootfs-only update.

From the running pair B, a direct `mtd`/`ubiformat` write of mtd12/mtd14 is possible but is
not the prescribed path: it writes the live slot without the stock transport's read-back
verification. Use it only with the recovery door armed and the owner present.

## Post-boot verification

1. `uname -r` -> `6.18.67`; `ubus call system board` -> revision `r0-afb0e472`, target
   `hisilicon/luofu`, profile `cudy,wr3000-v2`; overlay mounts; SSH works.
2. Ethernet/switch: bench link `eth2` up, `192.168.1.1` reachable; LAN DHCP on the default
   network once `/etc/config/network` is generated at first boot.
3. Push the local-only firmware: `FIRMWARE.F1b.bin` + `wifi_block.bin` ->
   `/lib/firmware/hi_wifi/` (never packaged).
4. `/usr/sbin/hi5622-load start`; wait for `wlan0`; set `uci set hi5622.ap.enabled=1` first
   if the AP should start (it reads the config).
5. Verify `iw dev`, `iw phy`, hostapd `AP-ENABLED`, a real client 4-way/connected, then the
   data-plane ping both ways.

## Known caveat: the fire wave is pinned to 6.18.60

The round479-d374b wave/rung hardcodes `/lib/modules/6.18.60/hi5622_wifi.ko` and the 6.18.60
module shas. On the 6.18.67 image the packaged `hi5622-load` is the AP path and the client/
ping test is manual; repin a 6.18.67 wave (module `452bb1d3`, deploy `29262615`) before running
the audited fire ladder again.

## Rollback

* Boot pair A (stock) via the boot selector; reinstall the previous pair-B image if needed.
* Physical recovery: power off + RESET held through the counter + TFTP `recovery.bin`
  (`tools/recovery-card.sh`); the stock LAN returns at 192.168.10.1.
* The previous pair-B rootfs UBI and the stock pair A are the two rollback layers.
