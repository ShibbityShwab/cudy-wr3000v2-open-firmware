#!/bin/sh
# SPDX-License-Identifier: GPL-2.0
# tools/build-beaconfix3.sh - lane wifi-beacon-fix-0065 reproducible host
# build of the beaconfix module + the intervalstore2 read-address correction
# 0003 (G15c/G19c on firmware-CPU 0x15F328, VAP evidence-only) on top of the
# committed 0001 + 0002 lineage.
#
# HOST-ONLY: no device access, no firmware write, no flash, no network.
#
# Stage 0 (control gate): re-runs the 0002 build path (tools/
# build-beaconfix2.sh - the pinned beaconfix tree + 0002) and PROVES the
# starting gate: the beaconfix2 artifact 99b6677a (385,484 B, 68 params,
# 0 warnings) reproduces here.  A cached, pin-matching artifact re-verifies
# without a rebuild.
# Stage 1: copies that pinned 0002 tree (NEVER modified in place), applies
# patches/0003-beaconfix-015f328-gate.patch (G15c/G19c corrected gates) and
# sha-pins the patched files.
# Stage 2/3: builds with the app-ie-image3 lane's toolchain/env (KDIR
# openwrt-lab-upstream-target linux-6.18.60, CROSS
# arm-openwrt-linux-muslgnueabi-, OpenWrt strip-kmod.sh NO_RENAME=1) and
# records the artifact pins.  The .ko is LOCAL EVIDENCE ONLY (/tmp).
set -eu
LANE=$(cd "$(dirname "$0")/.." && pwd)
set +u
[ -n "${BASE_WORK}" ] || BASE_WORK=/tmp/beaconfix2-build
[ -n "${BASE_ART}" ] || BASE_ART=/tmp/beaconfix2-art
[ -n "${WORK}" ] || WORK=/tmp/beaconfix3-build
[ -n "${ART}" ] || ART=/tmp/beaconfix3-art
[ -n "${CTRL_ART}" ] || CTRL_ART=/tmp/beaconfix3-control-art
set -u

die() { echo "build-beaconfix3: $*" >&2; exit 1; }
sha() { sha256sum "$1" | cut -d' ' -f1; }
expect_sha() { # file expected label
	got=$(sha "$1")
	[ "$got" = "$2" ] || die "$3 drifted: $got != $2"
}

[ -f "$LANE/patches/0003-beaconfix-015f328-gate.patch" ] || \
	die "the 0003 patch is absent"

# ---- source pins: the 0003 base is the beaconfix2 (0002-applied) state ----
expect_sha "$LANE/patches/0001-beaconfix-0065-gates.patch" 09f7dc7349059ecbb1cc0655f45c05153a75060a5fcf8ae75511013a61c5fff8 "patches/0001-beaconfix-0065-gates.patch"
expect_sha "$LANE/patches/0002-beaconfix-018-g19.patch" 43a64726ff2c38cea07eed4a8dac622c081d4df6271d190d180b1d4e4628d2b7 "patches/0002-beaconfix-018-g19.patch"
expect_sha "$LANE/patches/0003-beaconfix-015f328-gate.patch" 4b025a485d7806dbdee8186801501dd844f1f3bfc79613c2402a585b88bda270 "patches/0003-beaconfix-015f328-gate.patch"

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

# ---- 0. control gate: the pinned beaconfix2 artifact (99b6677a) -----------
if [ -f "$CTRL_ART/hi5622_wifi.ko" ] &&
   [ "$(sha "$CTRL_ART/hi5622_wifi.ko")" = 99b6677ac8460b77963e1be0e16c75d662e6e53532ba4f69ef3be2724bf7e00a ]; then
	echo "control gate: cached beaconfix2 control 99b6677a re-verified"
else
	# re-run the 0002 build path (rebuilds the base module from the pinned
	# beaconfix tree + 0002 and asserts its own source pins)
	sh "$LANE/tools/build-beaconfix2.sh" || die "the 0002 base rebuild failed"
	mkdir -p "$CTRL_ART"
	cp "$BASE_ART/hi5622_wifi.ko" "$CTRL_ART/hi5622_wifi.ko"
	cp "$BASE_ART/hi5622_wifi.unstripped.ko" "$CTRL_ART/hi5622_wifi.unstripped.ko" 2>/dev/null || true
	cp "$BASE_ART/.text.bin" "$CTRL_ART/.text.bin" 2>/dev/null || true
	cp "$BASE_ART/build.log" "$CTRL_ART/build.log" 2>/dev/null || true
fi
[ "$(sha "$CTRL_ART/hi5622_wifi.ko")" = 99b6677ac8460b77963e1be0e16c75d662e6e53532ba4f69ef3be2724bf7e00a ] ||
	die "the control gate drifted (the beaconfix2 base is not 99b6677a)"
[ "$(stat -c %s "$CTRL_ART/hi5622_wifi.ko")" = 385484 ] ||
	die "the control gate size drifted"
[ "$(modinfo "$CTRL_ART/hi5622_wifi.ko" | grep -c '^parm:')" = 68 ] ||
	die "the control gate parameter count drifted"
echo "control gate: 99b6677a reproduced (the beaconfix2 starting gate)"

# ---- 1. clean copy of the pinned 0002 tree + the 0003 patch --------------
rm -rf "$WORK" "$ART"
mkdir -p "$WORK" "$ART"
rsync -a --exclude '*.o' --exclude '*.ko' --exclude '*.mod' \
	--exclude '*.mod.c' --exclude '.*.cmd' --exclude modules.order \
	--exclude Module.symvers --exclude build.log "$BASE_WORK/" "$WORK/" ||
	die "the 0002 tree copy failed (run tools/build-beaconfix2.sh first)"
( cd "$WORK" && patch -p1 -s < "$LANE/patches/0003-beaconfix-015f328-gate.patch" ) ||
	die "the 0003 patch does not apply to the pinned beaconfix2 tree"
# the patched state must equal the lane's pins (byte-exact)
expect_sha "$WORK/hi5622_scan.c" 6500e7b5a21d5b94f76e3b37047fcd5b085e2da06b021172e5663506512e467b "patched hi5622_scan.c"
expect_sha "$WORK/hi5622_vap_start_g0.c" a4165e7aa0be97821ada1bb32949f67a467bc7d587afd4531faf0b42c63bb011 "patched hi5622_vap_start_g0.c"
expect_sha "$WORK/hi5622_vap_start_g0.h" ecb22567a7026a4d87cb9c26d039e27fb4893c5386dde8bd8c579030aa614dd3 "patched hi5622_vap_start_g0.h"
# the 0003-untouched files keep the beaconfix2 pins
expect_sha "$WORK/hi5622_scan_logic.c" d24aca248476d051e021f15700e4def09b49c1cf20b10732cbc5f39569630603 "patched hi5622_scan_logic.c"
expect_sha "$WORK/hi5622_scan_logic.h" ce7789a693ab442b8974959108190ba264e3e6254930d730f3a9932e41a83e76 "patched hi5622_scan_logic.h"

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
# the parameter SET must equal the beaconfix2 control's exactly (no new params)
modinfo -p "$ART/hi5622_wifi.ko" | cut -d: -f1 | sort > "$ART/parms.new"
modinfo -p "$CTRL_ART/hi5622_wifi.ko" | cut -d: -f1 | sort > "$ART/parms.ctrl"
cmp -s "$ART/parms.new" "$ART/parms.ctrl" || die "the parameter set drifted vs the beaconfix2 control"
for p in vap_start_g0 band_start band_start_fallback vap_add_index he_caps beacon_vap_start; do
	modinfo -p "$ART/hi5622_wifi.ko" | grep -q "^$p: " || die "$p parameter missing"
done
${CROSS}objcopy -O binary --only-section=.text "$ART/hi5622_wifi.ko" "$ART/.text.bin"

# ---- 5. summary ----------------------------------------------------------
{
	echo "# build-beaconfix3.sh summary ($(date -u +%Y-%m-%dT%H:%M:%SZ))"
	echo "KDIR=$KDIR"
	echo "CROSS=$CROSS"
	echo "control gate : 99b6677a (the beaconfix2 artifact reproduced)"
	echo "patch        : 0003-beaconfix-015f328-gate.patch (G15c/G19c corrected gates; no new param)"
	echo "installed    : $(sha "$ART/hi5622_wifi.ko")  $size B  $parms params (set == control)"
	echo "  vermagic   : $vm"
	echo "  .text      : $(sha "$ART/.text.bin")  $(stat -c %s "$ART/.text.bin") B"
	echo "unstripped   : $(sha "$ART/hi5622_wifi.unstripped.ko")  $(stat -c %s "$ART/hi5622_wifi.unstripped.ko") B"
	echo "warnings     : $warn   errors: $err"
} | tee "$ART/build-summary.txt"

echo "build-beaconfix3: PASS"
echo "  control gate : 99b6677a reproduced (starting gate)"
echo "  patch        : G15c/G19c corrected gates (0x15F328; VAP evidence-only)"
echo "  installed    : $(sha "$ART/hi5622_wifi.ko")  $size B  $parms params"
echo "  .text        : $(sha "$ART/.text.bin")  $(stat -c %s "$ART/.text.bin") B"
