# Boot-test runbook - latest integrated image fc4369ba... (recovery-gated)

**Status:** prepared, NOT executed. This is a high-blast-radius device action: owner-attended,
recovery door armed. The image is already staged on the box at /tmp/sysupgrade-test.bin
(sha verified fc4369ba...), and the standard A/B upgrade path is fail-closed: it writes the
inactive pair and moves the selector only after read-back.

## Artefact

| item | value |
| --- | --- |
| sysupgrade container | fc4369ba22124d0e638f729a304cdf71319200e63daee9821fb9bce4c8e9d557, 7,076,160 B |
| kernel | Linux 6.18.67 (Image Name: Linux-6.18.67, load/entry 0x80608000) |
| driver | kmod-hi5622-wifi 6.18.67-r1 (D374b fix, 125 params, vermagic 6.18.67) |
| integration | /etc/config/hi5622, /etc/modprobe.d/hi5622.conf, /usr/sbin/hi5622-load, /etc/init.d/hi5622, /etc/rc.d/S96hi5622, /etc/hi5622/hostapd-wpa2.conf |

## Preconditions (all must be true)

1. tools/bench-link.sh PASS; tools/recovery-card.sh READY (UDP 69, recovery.bin md5
   bc40580943e8a9865bb8288d3294f687).
2. UART read-only capture running to an absolute path; never transmit on the tty.
3. Pair B (the current working image) is intact - it is the on-flash fallback; the install
   writes the inactive pair A.
4. tools/check-init-shadow.sh PASS; the host A118 pair restored.
5. Owner at the bench with the power/RESET recovery in reach.

## Prescribed path: standard sysupgrade from pair B (inactive pair A)

Verified 2026-12-13: the running system resolves the active pair from the boot-selector
current_pair (b) and the booted rootfs slot (they agree), selects the inactive pair (a), writes
the kernel (mtd write kernela) and the rootfs UBI (ubiformat rootfsa), reads both back, and only
then writes the selector next_pair=a. On any failure the selector still names pair B, which
remains intact. The upgrade tools are present (/sbin/mtd, /usr/sbin/ubiformat, md5sum, head);
sysupgrade -T accepted the container (RC=0).

    sha256sum /tmp/sysupgrade-test.bin    # fc4369ba...
    sysupgrade -n /tmp/sysupgrade-test.bin

-n is deliberate: the bench image starts from a clean config (the overlay is not preserved).
The system writes the inactive pair, moves the selector, and reboots into pair A.

**Trade-off:** the stock pair A on flash is overwritten. The stock/vendor image remains available
as recovery.bin through the TFTP recovery door. Keeping stock pair A (the older stock-telnet path)
requires booting stock first, which the running image cannot do (no fw_setenv); it is not the
practical path from the current state.

## Post-boot verification

1. uname -r -> 6.18.67; ubus call system board -> revision r0-afb0e472, target hisilicon/luofu,
   profile cudy,wr3000-v2; overlay mounts; SSH works.
2. Ethernet/switch: bench link eth2 up, 192.168.1.1 reachable; the first-boot board.d and
   uci-defaults generate /etc/config/network (LAN bridge + WAN).
3. Push the local-only firmware: FIRMWARE.F1b.bin + wifi_block.bin -> /lib/firmware/hi_wifi/
   (never packaged; the new rootfs starts without it).
4. uci set hi5622.ap.enabled=1; uci commit hi5622; /usr/sbin/hi5622-load start; wait for wlan0;
   verify hostapd AP-ENABLED, a real client 4-way/connected, then the data-plane ping both ways.

## Known caveat: the fire wave is pinned to 6.18.60

The round479-d374b wave/rung hardcodes /lib/modules/6.18.60/... . The post-flash 6.18.67 lane
(round480-d374b-6718, module 452bb1d3, deploy 29262615, dp-d374b-6718-driver.sh) is prepared and
fails closed unless the box runs 6.18.67.

## Rollback

* Pair B (the previous working image) is intact on flash. After a successful pair-A boot, the
  selector can be moved back with the same next_pair mechanism or via the bootloader.
* If pair A does not boot: power off + RESET held through the counter + TFTP recovery.bin
  (tools/recovery-card.sh); the stock LAN returns at 192.168.10.1.
* Keep the previous pair-B rootfs UBI and recovery.bin as the two rollback layers.
