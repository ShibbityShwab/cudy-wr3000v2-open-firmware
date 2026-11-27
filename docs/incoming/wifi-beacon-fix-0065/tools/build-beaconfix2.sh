#!/bin/sh
# SPDX-License-Identifier: GPL-2.0
# tools/build-beaconfix2.sh - lane wifi-beacon-fix-0065 reproducible host
# build of the beaconfix module + the wifi-0127-interval-store fix 0002
# (G18 / G19 / G15 self-heal) on top of the committed G15/G16/G17 0001.
#
# HOST-ONLY: no device access, no firmware write, no flash, no network.
#
# Stage 0 (control): re-runs the module build on the pinned beaconfix tree
# (the R5-merged tree + patches/0001-beaconfix-0065-gates.patch) and PROVES
# the starting gate: the beaconfix artifact e23b4fd9 (381,972 B, 68 params,
# 0 warnings) reproduces here.
# Stage 1: copies that pinned tree (NEVER modified in place), applies
# patches/0002-beaconfix-018-g19.patch (G18/G19/G15-self-heal, no new module
# parameter) and sha-pins the patched files.
# Stage 2/3: builds with the app-ie-image3 lane's toolchain/env (KDIR
# openwrt-lab-upstream-target linux-6.18.60, CROSS
# arm-openwrt-linux-muslgnueabi-, OpenWrt strip-kmod.sh NO_RENAME=1) and
# records the artifact pins.  The .ko is LOCAL EVIDENCE ONLY (/tmp).
set -eu
set +u
LANE=$(cd "$(dirname "$0")/.." && pwd)
DOCS=$(cd "$LANE/.." && pwd)
[ -n "${TREE_SRC}" ] || TREE_SRC=/tmp/beaconfix-tree
[ -n "${WORK}" ] || WORK=/tmp/beaconfix2-build
[ -n "${ART}" ] || ART=/tmp/beaconfix2-art
[ -n "${CTRL_WORK}" ] || CTRL_WORK=/tmp/beaconfix2-control-build
[ -n "${CTRL_ART}" ] || CTRL_ART=/tmp/beaconfix2-control-art
set -u

die() { echo "build-beaconfix2: $*" >&2; exit 1; }
sha() { sha256sum "$1" | cut -d' ' -f1; }
expect_sha() { # file expected label
	got=$(sha "$1")
	[ "$got" = "$2" ] || die "$3 drifted: $got != $2"
}

[ -f "$TREE_SRC/hi5622_scan.c" ] || {
	echo "build-beaconfix2: the beaconfix tree $TREE_SRC is absent" >&2
	exit 2; }
[ -f "$LANE/patches/0002-beaconfix-018-g19.patch" ] || \
	die "the 0002 patch is absent"

# ---- source pins: the base tree is the beaconfix (0001-applied) state -----
expect_sha "$TREE_SRC/hi5622_scan.c" 635b11e6f12e65b66a574b60e6be23f99078c47e9c0059af89958f1962d78415 "base beaconfix hi5622_scan.c"
expect_sha "$TREE_SRC/hi5622_vap_start_g0.c" d6a670ce7a64cdcb79d227969b830cc63aa149c5bc82d4b74168c7141abf2163 "base beaconfix hi5622_vap_start_g0.c"
expect_sha "$TREE_SRC/hi5622_vap_start_g0.h" 83961f4f4ba764ecea3479ddc19cda9fe0efdb9187335d852be6d5da2b3a580b "base beaconfix hi5622_vap_start_g0.h"
expect_sha "$LANE/patches/0001-beaconfix-0065-gates.patch" 09f7dc7349059ecbb1cc0655f45c05153a75060a5fcf8ae75511013a61c5fff8 "patches/0001-beaconfix-0065-gates.patch"
expect_sha "$LANE/patches/0002-beaconfix-018-g19.patch" 43a64726ff2c38cea07eed4a8dac622c081d4df6271d190d180b1d4e4628d2b7 "patches/0002-beaconfix-018-g19.patch"

# ---- kernel tree / cross toolchain (the app-ie-image3 lane's env) ---------
KDIR=
STAGING_DIR=
for root in /home/shibbityshwab/openwrt-lab-upstream-target \
	    /home/shibbityshwab/openwrt-lab-selectorfix-img \
	    /home/shibbityshwab/openwrt-lab-verify \
	    /home/shibbityshwab/openwrt-lab-selectorfix-k \
	    /home/shibbityshwab/openwrt-lab; do
	c=$root/build_dir/target-arm_cortex-a9_musl_eabi/linux-hisilicon_luofu/linux-6.18.60
	if [ -d "$c" ] && [ -f "$c/include/generated/autoconf.h" ]; then
		KDIR=$c; STAGING_DIR=$root/staging_dir; break
	fi
done
[ -d "${KDIR:-}" ] || die "the 6.18.60 kernel tree was not found"
export STAGING_DIR
CROSS=$STAGING_DIR/toolchain-arm_cortex-a9_gcc-14.4.0_musl_eabi/bin/arm-openwrt-linux-muslgnueabi-
[ -x "${CROSS}gcc" ] || die "the OpenWrt cross gcc is missing"
export CROSS

# ---- 0. control build: the pinned beaconfix artifact (the starting gate) --
if [ -f "$CTRL_ART/hi5622_wifi.ko" ] &&
   [ "$(sha "$CTRL_ART/hi5622_wifi.ko")" = e23b4fd98cd8112b057a0abbb78b36aa46a8f2e119127fde33788c3510993e47 ]; then
	echo "base control: cached beaconfix control e23b4fd9 re-verified"
else
	rm -rf "$CTRL_WORK" "$CTRL_ART"
	mkdir -p "$CTRL_WORK" "$CTRL_ART"
	rsync -a --exclude '*.o' --exclude '*.ko' --exclude '*.mod' \
		--exclude '*.mod.c' --exclude '.*.cmd' --exclude modules.order \
		--exclude Module.symvers --exclude build.log "$TREE_SRC/" "$CTRL_WORK/"
	make -j4 ARCH=arm CROSS_COMPILE="${CROSS}" -C "$KDIR" M="$CTRL_WORK" modules \
		> "$CTRL_ART/build.log" 2>&1 || { tail -40 "$CTRL_ART/build.log" >&2; die "the control build failed (see $CTRL_ART/build.log)"; }
	ctrl_warn=$(grep -c 'warning:' "$CTRL_ART/build.log" || true)
	ctrl_err=$(grep -c 'error:' "$CTRL_ART/build.log" || true)
	[ "$ctrl_err" = 0 ] || die "the control build reported errors"
	[ "$ctrl_warn" = 0 ] || die "the control build reported $ctrl_warn warning(s)"
	cp "$CTRL_WORK/hi5622_wifi.ko" "$CTRL_ART/hi5622_wifi.unstripped.ko"
	cp "$CTRL_WORK/hi5622_wifi.ko" "$CTRL_ART/hi5622_wifi.ko"
	NO_RENAME=1 sh "$(dirname "$STAGING_DIR")/scripts/strip-kmod.sh" "$CTRL_ART/hi5622_wifi.ko"
	[ "$(sha "$CTRL_ART/hi5622_wifi.ko")" = e23b4fd98cd8112b057a0abbb78b36aa46a8f2e119127fde33788c3510993e47 ] ||
		die "the control build drifted (toolchain/tree changed)"
	[ "$(stat -c %s "$CTRL_ART/hi5622_wifi.ko")" = 381972 ] ||
		die "the control size drifted"
	[ "$(modinfo "$CTRL_ART/hi5622_wifi.ko" | grep -c '^parm:')" = 68 ] ||
		die "the control parameter count drifted"
	echo "base control: e23b4fd9 reproduced (the beaconfix starting gate)"
fi

# ---- 1. clean copy of the pinned beaconfix tree + the 0002 patch ----------
rm -rf "$WORK" "$ART"
mkdir -p "$WORK" "$ART"
rsync -a --exclude '*.o' --exclude '*.ko' --exclude '*.mod' \
	--exclude '*.mod.c' --exclude '.*.cmd' --exclude modules.order \
	--exclude Module.symvers --exclude build.log "$TREE_SRC/" "$WORK/"
( cd "$WORK" && patch -p1 -s < "$LANE/patches/0002-beaconfix-018-g19.patch" ) ||
	die "the 0002 patch does not apply to the pinned beaconfix tree"
# the patched state must equal the lane's pins (byte-exact)
expect_sha "$WORK/hi5622_scan.c" 2aacb6f33c4d919db1f0bb41968c066810d1983428ccdced7ca21428b5ae2bf1 "patched hi5622_scan.c"
expect_sha "$WORK/hi5622_scan_logic.c" d24aca248476d051e021f15700e4def09b49c1cf20b10732cbc5f39569630603 "patched hi5622_scan_logic.c"
expect_sha "$WORK/hi5622_scan_logic.h" ce7789a693ab442b8974959108190ba264e3e6254930d730f3a9932e41a83e76 "patched hi5622_scan_logic.h"
expect_sha "$WORK/hi5622_vap_start_g0.c" 92b3efd5600dab7fb5e57a2dc31feacb8b0c52c5fdc9a9da8455bbb3feb0df01 "patched hi5622_vap_start_g0.c"
expect_sha "$WORK/hi5622_vap_start_g0.h" 0339e7342342e28a7a3753d9d20bf982e6866b2c185580d3de317d254fd12dc6 "patched hi5622_vap_start_g0.h"

# ---- 2. build ------------------------------------------------------------
make -j4 ARCH=arm CROSS_COMPILE="${CROSS}" -C "$KDIR" M="$WORK" modules \
	> "$ART/build.log" 2>&1 || { tail -40 "$ART/build.log" >&2; die "the module build failed (see $ART/build.log)"; }
warn=$(grep -c 'warning:' "$ART/build.log" || true)
err=$(grep -c 'error:' "$ART/build.log" || true)
[ "$err" = 0 ] || die "the module build reported errors"
[ "$warn" = 0 ] || die "the module build reported $warn warning(s)"

# ---- 3. installed form (OpenWrt strip-kmod.sh, NO_RENAME=1) -----------
STRIP=$(dirname "$STAGING_DIR")/scripts/strip-kmod.sh
[ -f "$STRIP" ] || die "OpenWrt strip-kmod.sh not found at $STRIP"
cp "$WORK/hi5622_wifi.ko" "$ART/hi5622_wifi.unstripped.ko"
cp "$WORK/hi5622_wifi.ko" "$ART/hi5622_wifi.ko"
NO_RENAME=1 sh "$STRIP" "$ART/hi5622_wifi.ko" || die "strip-kmod.sh failed"

# ---- 4. artefact identity (the pins the fire recipe checks) -------------
size=$(stat -c %s "$ART/hi5622_wifi.ko")
parms=$(modinfo "$ART/hi5622_wifi.ko" | grep -c '^parm:')
vm=$(modinfo -F vermagic "$ART/hi5622_wifi.ko")
[ "$parms" = 68 ] || die "parameter count drifted: $parms != 68 (the fix adds no parameter)"
# the parameter SET must equal the beaconfix control's exactly (no new params)
modinfo -p "$ART/hi5622_wifi.ko" | cut -d: -f1 | sort > "$ART/parms.new"
modinfo -p "$CTRL_ART/hi5622_wifi.ko" | cut -d: -f1 | sort > "$ART/parms.ctrl"
cmp -s "$ART/parms.new" "$ART/parms.ctrl" || die "the parameter set drifted vs the beaconfix control"
for p in vap_start_g0 band_start band_start_fallback vap_add_index he_caps beacon_vap_start; do
	modinfo -p "$ART/hi5622_wifi.ko" | grep -q "^$p: " || die "$p parameter missing"
done
${CROSS}objcopy -O binary --only-section=.text "$ART/hi5622_wifi.ko" "$ART/.text.bin"

# ---- 5. summary ----------------------------------------------------------
{
	echo "# build-beaconfix2.sh summary ($(date -u +%Y-%m-%dT%H:%M:%SZ))"
	echo "KDIR=$KDIR"
	echo "CROSS=$CROSS"
	echo "base control : e23b4fd9 (the beaconfix artifact reproduced)"
	echo "patch        : 0002-beaconfix-018-g19.patch (G18/G19/G15-self-heal; no new param)"
	echo "installed    : $(sha "$ART/hi5622_wifi.ko")  $size B  $parms params (set == control)"
	echo "  vermagic   : $vm"
	echo "  .text      : $(sha "$ART/.text.bin")  $(stat -c %s "$ART/.text.bin") B"
	echo "unstripped   : $(sha "$ART/hi5622_wifi.unstripped.ko")  $(stat -c %s "$ART/hi5622_wifi.unstripped.ko") B"
	echo "warnings     : $warn   errors: $err"
} | tee "$ART/build-summary.txt"

echo "build-beaconfix2: PASS"
echo "  control   : e23b4fd9 reproduced (starting gate)"
echo "  patch     : G18/G19 gates + the G15 self-heal"
echo "  installed : $(sha "$ART/hi5622_wifi.ko")  $size B  $parms params"
echo "  .text     : $(sha "$ART/.text.bin")  $(stat -c %s "$ART/.text.bin") B"
