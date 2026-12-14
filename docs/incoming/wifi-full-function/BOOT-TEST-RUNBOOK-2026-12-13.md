# Boot-test runbook - fixed 6.18.67 images (recovery-gated)

**Status:** the first boot of fc4369ba FAILED (early-memory hang). Two FIXED images are built with
the validated CONFIG_ARCH_FORCE_MAX_ORDER=11 and the per-pair kernel cmdline. The box is still hung
on the failed pair A and needs a physical power-cycle before any install.

## Images (both 7,076,160 B, kmod-hi5622-wifi 6.18.67-r1, same Wi-Fi policy)

| image | sha256 | cmdline | use |
| --- | --- | --- | --- |
| pair-A fixed | 2f4fd25ad6873d8eb53a2aeeef85b0208938cdb0e50371efbc0ac88976432a19 | ubi.mtd=rootfsa | standard A/B sysupgrade from pair B (writes pair A) |
| pair-B fixed | bdf88806f127bf1b4ad87ec0fe2286de834f22bb73a51a0d6b4c10788ad73c58 | ubi.mtd=rootfsb | stock-telnet path (writes pair B) |

Why two: the kernel bakes CONFIG_CMDLINE with CMDLINE_FORCE=y, so the image must match the slot it
is written to. The failed first test used the pair-B image on pair A.

## Step 0 - recover the box (owner, physical)

1. Power-cycle (unplug ~10 s). A read-only UART capture is armed. If the old pair B (6.18.60)
   boots, continue to Step 1 via the standard A/B path.
2. If the failed pair A repeats: power off, hold RESET through the counter, power on; the loader
   requests recovery.bin from 192.168.1.88 and the stock LAN returns at 192.168.10.1. Then use the
   stock-telnet path with the pair-B fixed image.
3. UART is read-only: never type into it.

## Step 1 - standard A/B path (preferred if pair B boots)

    scp build/audit/a118fix99/images/pair-A-6.18.67-fixed-2f4fd25a.bin root@192.168.1.1:/tmp/
    sha256sum /tmp/pair-A-6.18.67-fixed-2f4fd25a.bin   # 2f4fd25a...
    sysupgrade -n /tmp/pair-A-6.18.67-fixed-2f4fd25a.bin

The fail-closed platform path writes the inactive pair A, reads it back, moves the selector, and
reboots. The pair-A cmdline mounts rootfsa. Pair B (working) stays intact.

## Step 2 - stock-telnet path (if the box was recovered to stock)

Use tools/stock-telnet-install.sh with the pair-B fixed image; it writes kernelb/rootfsb and keeps
stock pair A. The pair-B cmdline matches rootfsb.

## Post-boot verification

1. uname -r = 6.18.67; ubus call system board = r0-afb0e472 / hisilicon/luofu / cudy,wr3000-v2.
   The kernel must get past early memory init (the failed image did not).
2. Ethernet/switch: 192.168.1.1 reachable; overlay; SSH.
3. Push the local-only firmware to /lib/firmware/hi_wifi/, then hi5622-load start (and
   uci set hi5622.ap.enabled=1 if the AP should start); verify hostapd AP-ENABLED, WPA2 client,
   data ping.
4. Then the 6.18.67 data-plane lane (round480-d374b-6718, dp-d374b-6718-driver.sh).

## Recovery

* Pair B (previous working image) is intact on flash; after a successful pair-A boot the selector
  can be moved back.
* If pair A does not boot: RESET+TFTP recovery.bin (tools/recovery-card.sh); stock LAN 192.168.10.1.
