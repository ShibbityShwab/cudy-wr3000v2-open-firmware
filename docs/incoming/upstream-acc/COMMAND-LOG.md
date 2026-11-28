# upstream-acc - command log (host clock 2026-11-28, +07:00)

Every command below was executed in this lane.  Exit codes are the measured
`RC` (`PIPESTATUS[0]` where a pipeline was used).  Scratch paths are under
`/home/shibbityshwab/upstreamacc/` (write scope); the generated series was
produced in a sandbox copy of `series-6.18` so the tracked tree was not
written.  `PYTHONDONTWRITEBYTECODE=1` was exported for all python runs.

## 0. Prerequisites (EXTERNAL-PREREQ check)

```sh
sha256sum ~/openwrt-lab/dl/linux-6.18.60.tar.xz
# 3c2f44ef6acc021a7ad444d9a2e6ec1ef488ff09368793d0004a6080f69d621e  (= expected)
sed -n 's/^VERSION = //p;...' ~/luofu-reval-20261122/pristine/Makefile
# 6.18.60
~/openwrt-lab-upstream-target/staging_dir/toolchain-arm_cortex-a9_gcc-14.4.0_musl_eabi/bin/arm-openwrt-linux-muslgnueabi-gcc --version
# arm-openwrt-linux-muslgnueabi-gcc (OpenWrt GCC 14.4.0 toolchain-c0e63334e4) 14.4.0
# dtschema venv present: build/linux-kbuild/waves/2026-11-18-pcie/dtschema-venv
nproc   # 16
```

## 1. Sandbox assembly (write scope only)

```sh
W=~/upstreamacc/work/opensource
mkdir -p $W/upstream
ln -s <repo>/opensource/target-skeleton        $W/target-skeleton
ln -s <repo>/opensource/upstream/compose        $W/upstream/compose
cp -a <repo>/opensource/upstream/series-6.18    $W/upstream/series-6.18
```

`gen-series.py` resolves `REPO_ROOT/opensource/target-skeleton`; `compose.py`
resolves `SERIES_DIR.parent/compose` - both satisfied by the symlinks, so the
tracked inputs are read-only.

## 2. Mechanical gates

```sh
cd <repo>/opensource/upstream/series-6.18
python3 tools/gen-series.py --check
#   v1 series up to date (26 patches)
#   v2 composed series up to date (30 patches)                    RC=0
python3 tools/compose.py --check
#   0012/0019/0020/0024/0025/0026/0027/0028/0029/0030  MATCH (10/10) RC=0
python3 tools/compose.py --selftest
#   compose engine selftest: PASS (parse/select/merge/drops)       RC=0
sha256sum -c validation/sha256sums.txt
#   133 entries: OK_COUNT=133 FAILED_COUNT=0                      RC=0
```

Regeneration (sandbox copy; compare against tracked):

```sh
cd ~/upstreamacc/work/opensource/upstream/series-6.18
python3 tools/gen-series.py        # wrote 26 patches (-v1 default), RC=0
python3 tools/gen-series.py --v2   # wrote 30 patches + doc,         RC=0
diff -r <repo>/series    ./series      # empty -> byte-identical (26)
diff -r <repo>/series/v2 ./series/v2   # empty -> byte-identical (30)
```

## 3. Pristine-tree validation (v2, then v1 control)

```sh
<repo>/opensource/upstream/series-6.18/tools/run-validation.sh \
  --series <sandbox>/series/v2 --use-tree ~/luofu-reval-20261122/pristine \
  ~/upstreamacc/val-v2
# patch(1): 30/30 patches applied, RC=0
# patch(1): hunks with offset=16 fuzz=0
# git am: 30/30 patches applied, RC=0
# tree equivalence: identical
# checkpatch (default): errors=49 warnings=73
# FAIL: checkpatch reported errors (default)
# => RC=1                                                          (56 s)

<repo>/opensource/upstream/series-6.18/tools/run-validation.sh \
  --series <repo>/opensource/upstream/series-6.18/series \
  --use-tree ~/luofu-reval-20261122/pristine ~/upstreamacc/val-v1-control
# 26/26 apply, 0 fuzz, git am 26/26, identical, errors=49/73 -> RC=1 (137 s)
```

## 4. Compile gate

```sh
C=~/upstreamacc/compile
cp -a --reflink=auto ~/luofu-reval-20261122/pristine $C/kernel
cd $C/kernel
for f in <sandbox>/series/v2/*.patch; do patch -p1 -i "$f"; done   # 30/30 RC=0
cp ~/genimage-v2-target/build_dir/target-arm_cortex-a9_musl_eabi/linux-hisilicon_luofu/linux-6.18.60/.config .
# config sha256 2b33f66fcc6411f681ffac166c6bfa889652d64c3a132fd35fb61877cfc3117d
TC=~/openwrt-lab-upstream-target/staging_dir/toolchain-arm_cortex-a9_gcc-14.4.0_musl_eabi/bin
PATH=$TC:$PATH ARCH=arm CROSS_COMPILE=arm-openwrt-linux-muslgnueabi- make -C kernel olddefconfig   # RC=0
PATH=$TC:$PATH ARCH=arm CROSS_COMPILE=arm-openwrt-linux-muslgnueabi- \
  make -C kernel -j16 W=1 KCFLAGS="-Wno-error=format-overflow \
  -Wno-error=format-truncation -Wno-error=suggest-attribute=format" zImage
# Kernel: arch/arm/boot/zImage is ready ; MAKE_RC=0 (130 s)
# zImage 3,293,408 B ; 14 luofu objects ; 0 series warnings ; 9 pristine-core warnings
```

## 5. DT acceptance

```sh
VENV=<repo>/build/linux-kbuild/waves/2026-11-18-pcie/dtschema-venv
PATH=$VENV/bin:$TC:$PATH ARCH=arm CROSS_COMPILE=arm-openwrt-linux-muslgnueabi- \
  make -C kernel -j16 dt_binding_check DT_SCHEMA_FILES="hisilicon,luofu-"
# DT_BINDING_CHECK_RC=0 (69 s), 13 example DTBs, 0 schema errors
cd kernel && patch -p1 -i <repo>/.../dts-series/0001-arm-dts-hisilicon-luofu-r116-loader-handoff.patch  # RC=0
cpp -nostdinc -I include -I arch/arm/boot/dts -undef -D__DTS__ -x assembler-with-cpp \
  -o ../dts-pre.dts arch/arm/boot/dts/hisilicon/luofu-r116.dts        # RC=0, stderr 0 B
scripts/dtc/dtc -I dts -O dtb -o ../luofu-r116.dtb ../dts-pre.dts                   # RC=0, 0 B
scripts/dtc/dtc -I dts -O dtb -o ../luofu-r116.strict.dtb ../dts-pre.dts           # RC=0, 0 B
scripts/dtc/dtc -I dts -O dtb -o ../luofu-r116.w1.dtb <4 -Wno flags> ../dts-pre.dts # RC=0, 0 B
# DTB 12680 B sha 2a5eb334a6f551005e641a297bcc71e52ef74b7038ed5d7288b253b1de0fc89a (= record)
make -C kernel -j16 W=1 dtbs   # RC=0
# overlay: cpp + dtc -@ -> 230 B 8e4ab83b... (= record)
```

## 6. Image chain

```sh
SRC=~/openwrt-lab-upstream-target; V2=~/openwrt-lab-v2image
DST=~/upstreamacc/image-tree
cp -a --reflink=auto "$SRC" "$DST"                                  # 20 s
cd "$DST"; rm -rf target/linux/hisilicon
cp -a "$V2/target/linux/hisilicon" target/linux/hisilicon
cp -a <repo>/opensource/target-skeleton/tools/{fip-slice,luofu-image,pad-dtb}.py scripts/
cp -a "$V2/.config.seed" .config.seed
grep -rlI "$SRC" staging_dir | ... sed s|$SRC|$DST|g
# 140 stale files -> 0 remaining
cp .config.seed .config && make defconfig            # DEFCONFIG_RC=0 (.config 9e71d009...)
make target/linux/clean                              # CLEAN_RC=0
make -j16 world                                      # WORLD_RC=0 (424 s)
python3 scripts/fip-slice.py check --max-size 8650752 \
  build_dir/.../cudy_wr3000-v2-kernel.bin            # RC=0 PASS
python3 scripts/luofu-image.py check-container --board cudy_wr3000-v2 \
  --target hisilicon/luofu bin/targets/.../*-sysupgrade.bin   # RC=0 PASS
```

Result: image 6,256,959 B; rootfs/DTB/DTBO byte-identical to the record;
kernel slice +184 B (ours `d6dbb442...` vs record `e93b0f1b...`), sysupgrade
`a4002f5a...` vs record `878593b9...`; forensic diff shows the only kernel
differences are the GNU build-id copies and DWARF build-path strings
(`System.map` byte-identical).

## 7. Not run

* One attended boot of the v4 active-DTS change (device/UART/recovery work,
  Lead-owned; out of scope for this host-only lane).
* Compile Run A (verbatim config - expected RC=2 on only the 4 pre-existing
  pristine-core format-family files); the documented PASS configuration
  (Run C) was run and passed.
* `check-release-line.sh` / L1 re-validation (not part of the v2 acceptance
  set re-run requested here; no L0/L1 change was made).
