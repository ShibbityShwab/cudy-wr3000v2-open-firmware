#!/bin/sh
# SPDX-License-Identifier: GPL-2.0
# tools/build-doublemac.sh - reproducible host build of the wifi-double-setmac
# module ("doublemac" = the D1 tree + this lane's host-message BOTH-branch
# route: the key-0x0000 set_mac posted twice with a host firmware-RAM write of
# the create-mode byte u8[mctx+0x3E9] = 2 between them).  HOST-ONLY: no
# device, no network, no flash.
#
#   base tree : /home/shibbityshwab/admitpatch/build/tree-vapwait
#               (the D1 module's build tree: the combined tree + the two D1
#               patches; sha-pinned below and its artifact is re-derived
#               byte-exactly as the 0cbc9e57 baseline BEFORE the delta)
#   delta     : patches/0001-set-mac-twice.patch - additions only, 3 files
#               (hi5622_scan.c: the param + the twice step; transport.c: the
#               gated firmware-RAM write helper; hi5622_driver.h: its
#               declaration)
#   build env : the OpenWrt 6.18.60 kernel tree + gcc-14.4.0 musl-eabi cross
#               (the first lab root that has BOTH the kernel autoconf.h and the
#               cross gcc is used; the lab roots are shared with other lanes
#               and have been observed to disappear/reappear while an OpenWrt
#               build runs)
#   outputs   : /home/shibbityshwab/doublemac/artifacts/ (never /tmp)
#
# Nothing here touches the router or the firmware.
set -eu
set +u
LANE=$(cd "$(dirname "$0")/.." && pwd)
BASE=${BASE:-/home/shibbityshwab/admitpatch/build/tree-vapwait}
BV=${BV:-/home/shibbityshwab/doublemac}
WORK=${WORK:-$BV/build/tree-doublemac}
ART=${ART:-$BV/artifacts}
LOG=${LOG:-$BV/evidence}
PATCH=$LANE/patches/0001-set-mac-twice.patch
set -u

die() { echo "build-doublemac: $*" >&2; exit 1; }
sha() { sha256sum "$1" | cut -d' ' -f1; }

[ -f "$BASE/hi5622_scan.c" ] || die "the D1 base tree is absent: $BASE"
[ -f "$PATCH" ] || die "the lane patch is absent: $PATCH"

# ---- base tree pins (the D1 module's build tree) -------------------------
[ "$(sha "$BASE/hi5622_scan.c")" = e8f8c53bdc1abfee20e263f1a52184158d38ce6fa9e79e716c27dc37cdb38db2 ] || \
	die "base hi5622_scan.c drifted"
[ "$(sha "$BASE/transport.c")" = 59fd21b15f855b457724cd26926d446c508396d5405dc498f58750b824b638be ] || \
	die "base transport.c drifted"
[ "$(sha "$BASE/hi5622_driver.h")" = bcc5b3e54bc3fad6e19d7e81aefbf6ee84ca0455f1933260b80fbfba17f82619 ] || \
	die "base hi5622_driver.h drifted"
[ "$(sha "$BASE/vapstart_frames.c")" = 11aa3950ee49aa9b893faaea76932719b47247cf31fe21d3cfcd7469e6cd2664 ] || \
	die "base vapstart_frames.c drifted"
[ "$(sha "$BASE/Kbuild")" = 6f3c36b4952941ed69c363a2959c41f42d8c486f47275bde66362588e1a8f1e6 ] || \
	die "base Kbuild drifted"
[ "$(sha "$PATCH")" = e33067ba74c0bb62b5b8ca6b6bb419f0ca83123decf643daa024f544ffcedf39 ] || \
	die "the lane patch drifted"
# the D1 artifact itself must still be the pinned rollback/baseline
[ -f "$ART/hi5622_wifi.baseline.ko" ] || die "the D1 baseline artifact is absent"
[ "$(sha "$ART/hi5622_wifi.baseline.ko")" = 0cbc9e5702fc2c703f7073aba4a410a54ea3673507720142f1fb3ebbfead52d3 ] || \
	die "the D1 baseline artifact pin drifted"

# ---- kernel tree / cross toolchain (the shared lab env) ------------------
KDIR=
STAGING_DIR=
for root in /home/shibbityshwab/openwrt-lab-upstream-target \
	    /home/shibbityshwab/openwrt-lab-selectorfix-img \
	    /home/shibbityshwab/openwrt-lab-verify \
	    /home/shibbityshwab/openwrt-lab-selectorfix-k \
	    /home/shibbityshwab/openwrt-lab; do
	c=$root/build_dir/target-arm_cortex-a9_musl_eabi/linux-hisilicon_luofu/linux-6.18.60
	g=$root/staging_dir/toolchain-arm_cortex-a9_gcc-14.4.0_musl_eabi/bin/arm-openwrt-linux-muslgnueabi-gcc
	if [ -d "$c" ] && [ -f "$c/include/generated/autoconf.h" ] && [ -x "$g" ]; then
		KDIR=$c; STAGING_DIR=$root/staging_dir; break
	fi
done
[ -d "${KDIR:-}" ] || die "no 6.18.60 kernel tree with a matching cross toolchain was found"
export STAGING_DIR
CROSS=$STAGING_DIR/toolchain-arm_cortex-a9_gcc-14.4.0_musl_eabi/bin/arm-openwrt-linux-muslgnueabi-
[ -x "${CROSS}gcc" ] || die "the OpenWrt cross gcc is missing"
export CROSS
STRIP=$(dirname "$STAGING_DIR")/scripts/strip-kmod.sh
[ -f "$STRIP" ] || die "OpenWrt strip-kmod.sh not found at $STRIP"
echo "env: KDIR=$KDIR"

# ---- 1. clean copy of the pinned D1 base tree ----------------------------
rm -rf "$WORK"
mkdir -p "$WORK" "$ART" "$LOG"
rsync -a --exclude '*.o' --exclude '*.ko' --exclude '*.mod' \
	--exclude '*.mod.c' --exclude '.*.cmd' --exclude modules.order \
	--exclude Module.symvers --exclude build.log \
	--exclude MANIFEST.sha256 --exclude '.t1' --exclude '.t2' \
	"$BASE/" "$WORK/"

# ---- 2. baseline identity of the copied tree (BEFORE the delta) ----------
make -j8 ARCH=arm CROSS_COMPILE="${CROSS}" -C "$KDIR" M="$WORK" modules \
	> "$LOG/00-baseline-build.log" 2>&1 || { tail -40 "$LOG/00-baseline-build.log" >&2; die "the baseline build failed"; }
[ "$(grep -c 'warning:' "$LOG/00-baseline-build.log" || true)" = 0 ] || die "the baseline build warned"
[ "$(grep -c 'error:' "$LOG/00-baseline-build.log" || true)" = 0 ] || die "the baseline build errored"
cp "$WORK/hi5622_wifi.ko" "$ART/hi5622_wifi.baseline.repro.unstripped.ko"
cp "$WORK/hi5622_wifi.ko" "$ART/hi5622_wifi.baseline.repro.ko"
NO_RENAME=1 sh "$STRIP" "$ART/hi5622_wifi.baseline.repro.ko" || die "strip-kmod.sh failed (baseline)"
[ "$(sha "$ART/hi5622_wifi.baseline.repro.ko")" = 0cbc9e5702fc2c703f7073aba4a410a54ea3673507720142f1fb3ebbfead52d3 ] || \
	die "the copied tree does not reproduce the D1 artifact 0cbc9e57 (wrong base tree or env)"
[ "$(stat -c %s "$ART/hi5622_wifi.baseline.repro.ko")" = 418488 ] || die "baseline size drifted"
echo "baseline: 0cbc9e57 (418488 B) reproduced from the copied D1 tree"

# ---- 3. apply the delta and verify the patched-file pins -----------------
( cd "$WORK" && patch -p1 -s -i "$PATCH" ) || die "the lane patch did not apply to the D1 base tree"
[ "$(sha "$WORK/hi5622_scan.c")" = d299371bf4c343bde37d5aa0b28f7f860244ff9137966cd0e45d59cfb9492915 ] || \
	die "patched hi5622_scan.c drifted"
[ "$(sha "$WORK/transport.c")" = d578137c2e30482c9b5bd8c5fcdf146e057176d9604e9069dfc5eab72f8abf70 ] || \
	die "patched transport.c drifted"
[ "$(sha "$WORK/hi5622_driver.h")" = f9fde7ee488f29bdf645d98359fef665cff2749d179041d6ba788e7728773ac2 ] || \
	die "patched hi5622_driver.h drifted"

# ---- 4. build ------------------------------------------------------------
make -j8 ARCH=arm CROSS_COMPILE="${CROSS}" -C "$KDIR" M="$WORK" modules \
	> "$LOG/01-set-mac-twice-build.log" 2>&1 || { tail -40 "$LOG/01-set-mac-twice-build.log" >&2; die "the module build failed"; }
[ "$(grep -c 'warning:' "$LOG/01-set-mac-twice-build.log" || true)" = 0 ] || die "the build warned"
[ "$(grep -c 'error:' "$LOG/01-set-mac-twice-build.log" || true)" = 0 ] || die "the build errored"
echo "build: 0 warnings, 0 errors"

# ---- 5. installed form (OpenWrt strip-kmod.sh, NO_RENAME=1) --------------
cp "$WORK/hi5622_wifi.ko" "$ART/hi5622_wifi.doublemac.unstripped.ko"
cp "$WORK/hi5622_wifi.ko" "$ART/hi5622_wifi.doublemac.ko"
NO_RENAME=1 sh "$STRIP" "$ART/hi5622_wifi.doublemac.ko" || die "strip-kmod.sh failed"

# ---- 6. artifact identity (the pins the fire recipe checks) --------------
size=$(stat -c %s "$ART/hi5622_wifi.doublemac.ko")
parms=$(modinfo "$ART/hi5622_wifi.doublemac.ko" | grep -c '^parm:')
vm=$(modinfo -F vermagic "$ART/hi5622_wifi.doublemac.ko")
[ "$parms" = 80 ] || die "parameter count drifted: $parms != 80 (the D1 79 + set_mac_twice)"
[ "$size" = 423896 ] || die "size drifted: $size != 423896"
[ "$vm" = "6.18.60 SMP mod_unload ARMv7 p2v8 " ] || die "vermagic drifted: $vm"
[ "$(sha "$ART/hi5622_wifi.doublemac.ko")" = f2d277e93537830fbe8e2e4e502f9e73b1b12ad6f3bc9c3d9fa7b071e120326b ] || \
	die "whole-file sha drifted (the source pins above are exact; this gate is the final environment identity)"
echo "artifact: $ART/hi5622_wifi.doublemac.ko"
echo "  size    : $size"
echo "  sha256  : $(sha "$ART/hi5622_wifi.doublemac.ko")"
echo "  params  : $parms"
echo "  vermagic: $vm"
