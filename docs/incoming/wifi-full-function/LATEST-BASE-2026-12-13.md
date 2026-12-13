# Latest-OpenWrt base with the clean-room driver - 2026-12-13 (host-only)

**Status:** the image BUILDS from the latest `openwrt/openwrt` main with our clean-room
Linux 6.18.67 kernel and `hi5622_wifi` driver. It has **not** been flashed or booted; the
image is a bench recipe, not an upstream deliverable. No blade/vendor binary is tracked
here; the driver module is a local, gitignored artifact and only its identity is recorded.

## Base

| item | value |
| --- | --- |
| OpenWrt base | `afb0e4724af4128e0ad3c5190e6a028489100308` (`generic: refresh patches`, 2026-12-13) |
| previous base | `27663a017ad8ac6883e11a81015db0c0fc341a9e` (2026-11-17); 886 commits ahead |
| kernel | Linux **6.18.67** (was 6.18.60) |
| toolchain | OpenWrt GCC 15.3.0, arm_cortex-a9 musl |
| tree | separate worktree `/home/shibbityshwab/openwrt-lab-latest` (bench tree untouched) |

## Refresh deltas needed (recorded for the skeleton)

1. `target/linux/hisilicon/` copied unchanged; **all 67 target patches applied plaintext**
   (`make target/linux/prepare` RC=0) - no patch rebase was required for 6.18.67.
2. One new 6.18.67 Kconfig symbol added to `luofu/config-6.18`:
   `CONFIG_ARCH_FORCE_MAX_ORDER=10` (otherwise `syncconfig` fails non-interactively).
3. Three local image tools are not upstream and must be installed as `scripts/` in any
   fresh tree: `pad-dtb.py`, `fip-slice.py`, `luofu-image.py` (from `target-skeleton/tools/`).
4. `CONFIG_DEVMEM=y` kept in `target/linux/generic/config-6.18` exactly as the bench line had it.
5. `include/kernel-defaults.mk` still maps `CONFIG_KERNEL_*`; the bench build appends
   `kernel-symbols.config` (`CONFIG_KERNEL_HOTPLUG_CPU=y`) after `make defconfig`.

## Driver

Source: the D374b queue-key-fix tree (`stockparity/tree-d374b`, canonical A118 + the three
audited L2/L3 lever patches + the fix in `D374B-queue-key-fix.patch`).

| artifact | size | sha256 |
| --- | ---: | --- |
| module (unstripped) | 2,361,112 B | `452bb1d3552b84b0b4ba55bfa86206ef06bc98231011a85724968421786c7351` |
| deploy (`--strip-debug`) | 743,804 B | `2926261523a112eb0f41ddac8106774cf10478cb2f53c211f0304368a2585357` |
| installed in rootfs (OpenWrt strip) | 706,648 B | `cb72c124ad38bb6443647833bbc594f3e17016e0766019e447a40828f756be98` |

vermagic `6.18.67 SMP mod_unload ARMv7 p2v8`, 125 module params, `depends=cfg80211`,
`.symtab`/`.strtab` retained in the installed module (loadable).

## Image

| item | value |
| --- | --- |
| sysupgrade container | 7,076,160 B, sha256 `04aa96afe7c199dee2c4e5b83012f9f983e4f6dfe02e52f1cf9d85044f3c383d` |
| kernel member | 3,393,670 B |
| root UBI member | 3,670,016 B |
| manifest | `kmod-hi5622-cfg80211-6.18.67-r1`, `kmod-hi5622-wifi-6.18.67-r1`, `iw 6.17-r1`, `wifi-scripts 1.0-r7`, `hostapd-mini 2026.12.03~96e58eab-r4` |
| userspace | `/usr/sbin/hostapd`, `/usr/sbin/iw`, `/usr/share/hostap/*.uc` present |

## What is NOT done

* Not flashed, not booted; the image is not a hardware claim.
* Still a bench image: hand-run hostapd config, no `/etc/config/wireless` device profile,
  and the vendor firmware blob remains local-only (never tracked).
* The D374b queue-key fix is not yet exercised on a PASS-FULL boot (bench stuck in the
  low-emission class on 2026-12-13; see the parent `STATUS.md`).

## Regeneration

    L=/home/shibbityshwab/openwrt-lab-latest
    git -C $L fetch origin && git -C $L checkout afb0e472   # detached
    cp -a <bench-tree>/target/linux/hisilicon $L/target/linux/
    cp target-skeleton/tools/{pad-dtb,fip-slice,luofu-image}.py $L/scripts/
    # add CONFIG_ARCH_FORCE_MAX_ORDER=10 to luofu/config-6.18
    make defconfig && make -j$(nproc) world

## Device Wi-Fi integration added (image sha `fc4369ba...`)

The second build of the same tree adds the device Wi-Fi policy to the target base-files
(both the lab tree and `target-skeleton/`):

| path | purpose |
| --- | --- |
| `/etc/config/hi5622` | policy: `main.autoload=0` bench default, `ap.enabled=0`, firmware paths |
| `/etc/modprobe.d/hi5622.conf` | the proven 2026-12-13 bench module option line (125 params) |
| `/usr/sbin/hi5622-load` | checked loader: firmware present -> `modprobe` -> wait for `wlan0` -> optional hostapd |
| `/etc/init.d/hi5622` + `/etc/rc.d/S96hi5622` | boot loader honouring `main.autoload` (no-op at 0) |
| `/etc/hi5622/hostapd-wpa2.conf` | WPA2 AP fixture (test SSID/PSK, channel 6, HT20) |

New container: **7,076,160 B sha256 `fc4369ba22124d0e638f729a304cdf71319200e63daee9821fb9bce4c8e9d557`**
(supersedes the pre-integration `04aa96af...`). Extracted rootfs verified: all six paths present,
`S96hi5622 -> ../init.d/hi5622`, module vermagic `6.18.67`, 125 params.

Bench use after flashing: push the local-only firmware (`FIRMWARE.F1b.bin`, `wifi_block.bin`) to
`/lib/firmware/hi_wifi/`, then either

    /usr/sbin/hi5622-load start        # load + AP if hi5622.ap.enabled=1

or, for a production-style boot,

    uci set hi5622.main.autoload=1; uci set hi5622.ap.enabled=1; uci commit hi5622

Bench policy keeps `autoload=0` so the fire lane still sees `module=0` on a fresh boot.

## Post-flash 6.18.67 data-plane lane (prepared, not fired)

* `build/linux-kbuild/waves/round480-d374b-6718` - round479 copy with `/lib/modules/6.18.67`
  paths, module `452bb1d3`/2,361,112 and deploy `29262615`/743,804 pins, A33 allowlist entry.
* `build/audit/a118fix99/stage-fire-restore-d374b-6718.sh` + `stage-baseline-d374b-6718.sh`.
* `build/audit/a118fix99/dp-d374b-6718-driver.sh` - fails closed unless the box runs 6.18.67.
* Caveat: the image rootfs carries the OpenWrt-stripped module (`706,648 B`, sha `cb72c124`);
  the fire scp replaces it with the deploy (`743,804 B`, sha `29262615`) before the ladder, which
  is what the wave pins expect. The packaged module is loadable (`.symtab` retained).

## Verification (2026-12-13, host + read-only device)

* **Byte-reproducible:** `make package/base-files/clean && make -j$(nproc) world` produced the
  identical container sha256 `fc4369ba...` (7,076,160 B).
* **Device sysupgrade check:** `sysupgrade -T` on the running pair B accepted the container
  (RC=0, `hisilicon/luofu: image check passed (structural only; the A/B install path writes the
  inactive pair, never the active one)`). This is not a flash; the stock-telnet path (stock pair A
  -> kernelb/rootfsb) remains the prescribed install because it keeps pair A stock. A standard
  sysupgrade from pair B would write the inactive pair A, overwriting the stock fallback.



