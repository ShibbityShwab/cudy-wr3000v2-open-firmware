# VERIFY-IMAGE - v2 composed series (30 patches + DTS-0001): full OpenWrt image chain (PASS)

**Lane:** `genimage2` (host-only: no router, no bench link, no UART/TFTP/flash,
no network downloads, no vendor bytes).  Extends the upstream-v4 notebook and
closes the first item of [VERIFY-COMPILE.md](VERIFY-COMPILE.md)'s remaining
list: the v2-form image chain.  Host clock 2026-11-27 (this workstation's Thai
locale prints year 2569 for 2026; the repo-clock date is assigned by the
Lead).  The compile gate for this exact series stays the genfix2 record in
[validation/compile-v2/](validation/compile-v2/): apply 30/30, `W=1` compile
RC=0 with **zero series warnings**, `dt_binding_check` 0 errors, board DTB
12680 B `2a5eb334...`.

## Verdict in one paragraph

The v2-form image chain **PASSES**: a scratch OpenWrt main clone at the
historical build's revision (`27663a0`) whose `target/linux/hisilicon/` is the
target skeleton and whose `patches-6.18/` is exactly the **30 v2 series
patches + DTS-0001** (31/31 byte-identical to `series/v2/` + `dts-series/`,
re-verified inside the clone) was built with `make defconfig` (the luofu seed)
+ `make target/linux/clean` + `make -j16 world`: **DEFCONFIG-RC=0,
CLEAN-RC=0, WORLD-RC=0** (~4 min wall on the warm lab tree).  Products:
`openwrt-hisilicon-luofu-cudy_wr3000-v2-squashfs-sysupgrade.bin` **6,256,959 B,
sha256 `878593b9...`** (byte-reproducible: a second clean+world run produced
the identical sha256); kernel FIP slice **3,357,814 B, `e93b0f1b...`** (uImage
load/ep 0x80608000, gate magic 0xd7b7ab1e at 0x333b50); rootfs UBI
**2,883,584 B, `927c00d4...`** (static `squashfs` vol_id 0 + empty
`rootfs_data` dynamic vol_id 1, autoresize).  `fip-slice.py check` **PASS**,
`luofu-image.py check-container` **PASS**, both container payloads
byte-identical to the build products, the image-built board DTB byte-identical
to the historical image-build record (`1c200daf...`) and the overlay DTBO
byte-identical to the compile-v2 record (`8e4ab83b...`).  The merged kernel
config carries all 11 `CONFIG_LUOFU_*` = y **and `CONFIG_WERROR=y` with no
`-Wno-error` softening**, so RC=0 proves **zero compiler warnings from any
series file** in this build.  The attended boot stays pending by design (the
container carries the `NOT FLASHABLE-UNTIL-INSTALLED` marker).

## Setup (exact commands)

```sh
SRC=~/openwrt-lab-upstream-target   # historical L0 image build clone
V2=~/openwrt-lab-v2image             # v2-form target assembly
SKEL=$REPO/opensource/target-skeleton
DST=~/genimage-v2-target

# 1. btrfs reflink copy of the warm lab tree (15 s; keeps the full staging_dir:
#    OpenWrt GCC 14.4.0 toolchain, host tools, packages, complete dl/ - no network)
cp -a --reflink=auto "$SRC" "$DST"

# 2. install the v2 target stack (no L0 mixing: the whole hisilicon dir is replaced)
cd "$DST"
rm -rf target/linux/hisilicon                      # L0 assembly (untracked)
cp -a "$V2/target/linux/hisilicon" target/linux/hisilicon   # v2 patches + DTS-0001 + dts
cp -a "$SKEL/tools/fip-slice.py" "$SKEL/tools/luofu-image.py" "$SKEL/tools/pad-dtb.py" scripts/
cp -a "$V2/.config.seed" .config.seed              # sha256 f363ab484c...

# 3. stale-path repair (the known tree-copy pitfall, upstream2 image lane):
#    140 text files under staging_dir carried the old tree's absolute path
#    (pkgconfig .pc, libtool .la, ldscripts, *-config scripts, autoconf/
#    automake/libtool wrappers, ...); retarget them to the new tree:
grep -rlI "$SRC" staging_dir > /tmp/stale.list      # 140 files
while IFS= read -r f; do sed -i "s|$SRC|$DST|g" "$f"; done < /tmp/stale.list
# -> 0 remaining occurrences; toolchain smoke test OK (GCC 14.4.0)

# 4. config + build
cp .config.seed .config && make defconfig          # DEFCONFIG-RC=0 (log: validation/image-v2/defconfig.log)
make target/linux/clean                             # CLEAN-RC=0
make -j16 world                                     # WORLD-RC=0, ~4 min (16 cores)
```

The clone's `.config` after defconfig is sha256 `9e71d009...`: the luofu
target (`TARGET_hisilicon`/`luofu`/`DEVICE_cudy_wr3000-v2` = y),
`ROOTFS_SQUASHFS=y`, `ROOTFS_UBIFS=y`, `KERNEL_DEVMEM=y` (the bench config the
historical image build also carried; the tree's pre-existing
`M target/linux/generic/config-6.18` DEVMEM line is unchanged by this lane).

## What the build ran (and the apply proof)

- **Patch apply:** OpenWrt main `PatchDir/Default` → `scripts/patch-kernel.sh`,
  one patch at a time; a failed apply exits non-zero and aborts the build, so
  WORLD-RC=0 implies **31/31 clean applies**.  Content pins in the built
  kernel tree: `drivers/thermal/luofu_tvsensor.c` with the corrected probe-tail
  enable block (line 397 `luofu_sensor = sensor;`), `arch/arm/mach-hisilicon/`
  `luofu.c` + `platsmp.c`, and `arch/arm/boot/dts/hisilicon/luofu-r116.dts`
  **byte-identical to the DTS-0001 payload** extracted from the patch (sha256
  `00dccd53...`, the 703-line filtered form, no W23 leak).
  Evidence: [validation/image-v2/patch-apply-evidence.txt](validation/image-v2/patch-apply-evidence.txt).
- **Kernel config:** the regenerated merged config (sha256 `2b33f66f...`)
  carries all 11 `CONFIG_LUOFU_*` = y, `CONFIG_CMDLINE_EXTEND=y` with the bench
  tokens (CMDLINE_FORCE is not set), and `CONFIG_WERROR=y` (via the seed's
  `CONFIG_KERNEL_WERROR=y` → OpenWrt's `awk` `CONFIG_KERNEL_*` strip).  No
  `-Wno-error` flag exists anywhere in the kernel build options and
  `CONFIG_KERNEL_CFLAGS` is empty: the -Werror gate is unsoftened.
  Evidence: [validation/image-v2/kernel-config.txt](validation/image-v2/kernel-config.txt).
- **Image stages** (`target/linux/hisilicon/image/luofu.mk`, all fail-closed,
  run during `target/linux install`): `kernel-bin | luofu-check-textofs`
  (asserts built `_text` physical offset == derived 0x00608000) |
  `luofu-pad-dtb | append-dtb | uImage none` (load/ep = derived 0x80608000) |
  `luofu-fip-slice` (make-trailer from OUR base DTB + OUR loader-match
  overlay, `--expect-board-id 3 --expect-vendor-id hsan --match-family luofu
  --overlay-apply require`, slot budget 8,650,752 B) | `luofu-fip-manifest`;
  then `luofu-rootfs-ubi` (static `squashfs` + empty autoresize `rootfs_data`,
  budget 24,313,856 B) | `luofu-sysupgrade-container` | `append-metadata`.

## Results

| product | size | sha256 |
| --- | --- | --- |
| sysupgrade image (`bin/targets/hisilicon/luofu/openwrt-hisilicon-luofu-cudy_wr3000-v2-squashfs-sysupgrade.bin`) | 6,256,959 B | `878593b93d128d756f3ac22055e51c3d70c1ddd4efebc768421a049b9428bf52` |
| kernel FIP slice (`.../linux-hisilicon_luofu/cudy_wr3000-v2-kernel.bin`) | 3,357,814 B | `e93b0f1bb56acd1376227ab8939fc86f5f8a68061188aa14bbf649b3920c768c` |
| rootfs UBI (`.../cudy_wr3000-v2-rootfs.ubi`) | 2,883,584 B | `927c00d4d5c9b6b5b217e02398c10a888c7fd3d5d594f5cff08ba654cdf0ee15` |
| fip-manifest | 945 B | `711117745d854e4e902960b0840512541f2e5bbde8d494149c6afb7a826efe57` |
| image-built board DTB (`image-luofu-r116.dtb`) | 12,848 B | `1c200daf8046cb154e5e6dfa990cd827348ab960da9fce13596ebfa0bb4e04b8` |
| image-built overlay DTBO | 230 B | `8e4ab83b575dc14d9f3131dc01d1cbdccc63b38f8f8c4fa774da0d1f200b23b6` |

Post-build validation (independent read-back of the built bytes):

- `fip-slice.py check --max-size 8650752` → **PASS**: uImage magic ok, name
  `Linux-6.18.60`, ih_size 0x3308e0, load/ep 0x80608000/0x80608000, header +
  data CRCs ok, trailer 13,142 B (base DTB 12,848 B + 64 B descriptor + 1x
  230 B overlay), gate magic 0xd7b7ab1e at 0x333b50, within budget
  ([fip-slice-check.log](validation/image-v2/fip-slice-check.log)).
- `luofu-image.py check-container --board cudy_wr3000-v2 --target
  hisilicon/luofu` → **PASS**: CONTROL `BOARD=cudy_wr3000-v2
  TARGET=hisilicon/luofu VERSION=r0-27663a0`; slice 3,357,814 B; rootfs UBI
  with `squashfs` static (used_ebs 20) + `rootfs_data` dynamic empty
  autoresize (reserved_pebs 9); both slot budgets; the
  `NOT FLASHABLE-UNTIL-INSTALLED` marker present
  ([container-check.log](validation/image-v2/container-check.log)).
- Container payloads extracted from the sysupgrade tar are **byte-identical**
  to the kernel slice and rootfs UBI build products
  ([container-payload.txt](validation/image-v2/container-payload.txt)).
- **DTB crosscheck:** the image-built DTB is byte-identical to the upstream2
  historical image-build record (12,848 B, `1c200daf...`), the overlay DTBO is
  byte-identical to the compile-v2 record (230 B, `8e4ab83b...`), and the DTS
  source the recipe compiled is the v4 single source (715 lines, sha256
  `6774221e...`); the compile-v2 kernel-dtc DTB record (`2a5eb334...`) is the
  same content through the kernel tree's dtc
  ([dtb-crosscheck.txt](validation/image-v2/dtb-crosscheck.txt)).
- **Determinism:** a second `make target/linux/clean && make -j16 world`
  (CLEAN2-RC=0, WORLD2-RC=0) produced the **identical image sha256**
  `878593b9...` ([world2.log](validation/image-v2/world2.log)).

## Warnings attributable to the v2 patches: NONE

The world log carries no compiler lines (V=s off), but the kernel compiled
with `CONFIG_WERROR=y` and no `-Wno-error` softening in the build options, so
any **emitted** compiler warning in any file - including every series file -
would have failed the build.  WORLD-RC=0 therefore proves zero emitted warnings
in this build configuration.  **Mode caveat (added 2026-12-09, a119):** this is
a `W=0` build, while the genfix2 compile record is `W=1`; the latter needed the
three format families demoted for four pristine core files (the v2 form itself
is warning-free at `W=1`).  The two records are consistent - see
[VERIFY-COMPILE.md](VERIFY-COMPILE.md) "Format-Werror reconciliation" and
`../../upstream/series-6.18/04-validation.md` section 34.  The `W=1`-level attribution remains the genfix2 record
([validation/compile-v2/warnings-itemized.txt](validation/compile-v2/warnings-itemized.txt):
zero series warnings; the pristine-core format-family noise there is
pre-existing and unchanged by this lane).

## Remaining list (honest)

1. **The one attended boot** of the v4 active-DTS change (recovery armed) -
   unchanged and pending by design; this exact image is marked
   `NOT FLASHABLE-UNTIL-INSTALLED` and must not be treated as releaseable.
2. **Pristine-clone rebuild** (packaging step): this lane reuses the lab
   tree's warm staging with the recorded stale-path repair - the same caveat
   the upstream2 image lane recorded; not an acceptance blocker.
3. Note for the reviewer: the image recipe compiles the 715-line target dts
   (with the bench tvsensor block) while the kernel-tree DTS is the filtered
   703-line DTS-0001 submission form - the same relation VERIFY-COMPILE.md
   records for the DTB records; no action needed for this gate.

## Evidence map

| claim | file |
| --- | --- |
| RCs + stage list | [validation/image-v2/world.log](validation/image-v2/world.log), [clean.log](validation/image-v2/clean.log), [defconfig.log](validation/image-v2/defconfig.log), [world2.log](validation/image-v2/world2.log) |
| product hashes/sizes | [validation/image-v2/artifacts.sha256](validation/image-v2/artifacts.sha256), [artifacts-sizes.txt](validation/image-v2/artifacts-sizes.txt) |
| fip slice structure | [validation/image-v2/fip-slice-check.log](validation/image-v2/fip-slice-check.log), [fip-manifest.txt](validation/image-v2/fip-manifest.txt) |
| container structure | [validation/image-v2/container-check.log](validation/image-v2/container-check.log), [container-listing.txt](validation/image-v2/container-listing.txt), [container-metadata/](validation/image-v2/container-metadata/) |
| payload identity | [validation/image-v2/container-payload.sha256](validation/image-v2/container-payload.sha256), [container-payload.txt](validation/image-v2/container-payload.txt) |
| kernel config + WERROR | [validation/image-v2/kernel-config.txt](validation/image-v2/kernel-config.txt) |
| 31/31 apply + DTS-0001 payload | [validation/image-v2/patch-apply-evidence.txt](validation/image-v2/patch-apply-evidence.txt) |
| DTB/DTBO crosschecks | [validation/image-v2/dtb-crosscheck.txt](validation/image-v2/dtb-crosscheck.txt) |

Nothing was committed or pushed; no device was touched; no vendor bytes or
secrets were handled; no network was used.  The scratch tree stays at
`~/genimage-v2-target/` (10 GB reflink + ~2 GB new build
data) and regenerates with the setup commands above.
