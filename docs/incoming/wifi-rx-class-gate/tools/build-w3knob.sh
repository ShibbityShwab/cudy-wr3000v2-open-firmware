#!/bin/sh
# SPDX-License-Identifier: GPL-2.0
# tools/build-w3knob.sh - lane wifi-rx-class-gate reproducible host build of
# the fail-closed W3 window-write knob module: the beaconfix3 lineage
# (R5-merged + 0001/0002/0003) + patches/0004-w3-class-field.patch.
#
# HOST-ONLY: no device access, no firmware write, no flash, no network.
# The knob writes the corrected W3 RMW through the DRIVER's own device-IO
# write path (the BAR0 + endpoint-iATU window mapping - never /dev/mem).
#
# Stage 0 (control gate): re-verifies the beaconfix3 control artifact
# 32b1655c (386,308 B, 68 params, 0 warnings) - the pinned starting gate;
# when the control tree/artifact is absent the beaconfix3 lane script
# rebuilds it (which re-runs its own control gates down the chain).
# Stage 1: copies that pinned tree (NEVER modified in place), applies
# patches/0004-w3-class-field.patch and sha-pins the patched files.
# Stage 2/3: builds with the app-ie-image3 lane's toolchain/env (KDIR
# openwrt-lab-upstream-target linux-6.18.60, CROSS
# arm-openwrt-linux-muslgnueabi-, OpenWrt strip-kmod.sh NO_RENAME=1) and
# records the artifact pins.  The .ko is LOCAL EVIDENCE ONLY (/tmp).
set -eu
LANE=$(cd "$(dirname "$0")/.." && pwd)
DOCS=$(cd "$LANE/.." && pwd)
BFX=$DOCS/wifi-beacon-fix-0065
set +u
[ -n "${WORK}" ] || WORK=/tmp/w3knob-build
[ -n "${ART}" ] || ART=/tmp/w3knob-art
[ -n "${CTRL_TREE}" ] || CTRL_TREE=/tmp/beaconfix3-build
[ -n "${CTRL_ART}" ] || CTRL_ART=/tmp/beaconfix3-art
set -u

die() { echo "build-w3knob: $*" >&2; exit 1; }
sha() { sha256sum "$1" | cut -d' ' -f1; }
expect_sha() { # file expected label
	got=$(sha "$1")
	[ "$got" = "$2" ] || die "$3 drifted: $got != $2"
}

[ -f "$LANE/patches/0004-w3-class-field.patch" ] || die "the 0004 patch is absent"

# ---- source pins ----------------------------------------------------------
expect_sha "$LANE/patches/0004-w3-class-field.patch" 0a9e342506f7b9fe1c9a032145164ff7b65b0f8d49b585fe829ec4945837d96d "patches/0004-w3-class-field.patch"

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

# ---- 0. control gate: the pinned beaconfix3 artifact (32b1655c) -----------
if [ -f "$CTRL_ART/hi5622_wifi.ko" ] &&
   [ "$(sha "$CTRL_ART/hi5622_wifi.ko")" = 32b1655c822642f7edc10a033ce411b639937d3ba99072b3948e295e6486fc06 ]; then
	echo "control gate: cached beaconfix3 control 32b1655c re-verified"
else
	# re-run the beaconfix3 build path (rebuilds its own control gates:
	# the R5-merged e0f3a2df -> beaconfix e23b4fd9 -> beaconfix2 99b6677a)
	sh "$BFX/tools/build-beaconfix3.sh" || die "the beaconfix3 base rebuild failed"
fi
[ "$(sha "$CTRL_ART/hi5622_wifi.ko")" = 32b1655c822642f7edc10a033ce411b639937d3ba99072b3948e295e6486fc06 ] ||
	die "the control gate drifted (the beaconfix3 base is not 32b1655c)"
[ "$(stat -c %s "$CTRL_ART/hi5622_wifi.ko")" = 386308 ] ||
	die "the control gate size drifted"
[ "$(modinfo "$CTRL_ART/hi5622_wifi.ko" | grep -c '^parm:')" = 68 ] ||
	die "the control gate parameter count drifted"
echo "control gate: 32b1655c reproduced (the beaconfix3 starting gate)"

# ---- 1. clean copy of the pinned beaconfix3 tree + the 0004 patch ---------
[ -f "$CTRL_TREE/transport.c" ] || die "the beaconfix3 tree $CTRL_TREE is absent"
# the 0004 base is the beaconfix3 (0003-applied) state
expect_sha "$CTRL_TREE/transport.c" 59fd21b15f855b457724cd26926d446c508396d5405dc498f58750b824b638be "base transport.c"
expect_sha "$CTRL_TREE/hi5622_driver.h" bcc5b3e54bc3fad6e19d7e81aefbf6ee84ca0455f1933260b80fbfba17f82619 "base hi5622_driver.h"
expect_sha "$CTRL_TREE/hi5622_contract.h" c075c018c12ed469eeea013311feb3c5081b1c3ae88385628d346f70e3daac99 "base hi5622_contract.h"
rm -rf "$WORK" "$ART"
mkdir -p "$WORK" "$ART"
rsync -a --exclude '*.o' --exclude '*.ko' --exclude '*.mod' \
	--exclude '*.mod.c' --exclude '.*.cmd' --exclude modules.order \
	--exclude Module.symvers --exclude build.log --exclude Kbuild.orig \
	"$CTRL_TREE/" "$WORK/" ||
	die "the beaconfix3 tree copy failed"
( cd "$WORK" && patch -p1 -s < "$LANE/patches/0004-w3-class-field.patch" ) ||
	die "the 0004 patch does not apply to the pinned beaconfix3 tree"
# the patched state must equal the lane's pins (byte-exact)
expect_sha "$WORK/transport.c" 29b84e7f34aac53e66eabfe1eafd7589714561d1554df585dea3b38ff057d844 "patched transport.c"
expect_sha "$WORK/hi5622_driver.h" a5643e075721a27f96fb4789e8e18a946aafec7a5bd7ef32af1938ba5ef3b380 "patched hi5622_driver.h"
expect_sha "$WORK/hi5622_contract.h" fa121b70fbcc86026b409d756e3744fde69353ed5a12740a15836a9676a043c9 "patched hi5622_contract.h"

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
[ "$parms" = 68 ] || die "parameter count drifted: $parms != 68 (the knob adds no parameter)"
modinfo -p "$ART/hi5622_wifi.ko" | cut -d: -f1 | sort > "$ART/parms.new"
modinfo -p "$CTRL_ART/hi5622_wifi.ko" | cut -d: -f1 | sort > "$ART/parms.ctrl"
cmp -s "$ART/parms.new" "$ART/parms.ctrl" || die "the parameter set drifted vs the beaconfix3 control"
${CROSS}objcopy -O binary --only-section=.text "$ART/hi5622_wifi.ko" "$ART/.text.bin"
for s in "W3-CLASS-FIELD: before=" \
	 "W3-CLASS-FIELD: REFUSED - input '%.8s' is not the single token 1" \
	 "W3-CLASS-FIELD: REFUSED - the endpoint iATU windows are not" \
	 "W3-CLASS-FIELD: REFUSED - the knob already fired once" \
	 "W3-CLASS-FIELD: REFUSED - the device-IO read view" \
	 "W3-CLASS-FIELD: REFUSED - CA 0x%08x is not host-visible" \
	 "w3_class_field"; do
	strings -a "$ART/hi5622_wifi.ko" | grep -qF "$s" || die "witness string missing: $s"
done

# ---- 5. host tests (623 existing + the knob model) ------------------------
WORK="$WORK" ART="$ART" OUT="$ART/host-tests.txt" \
	sh "$LANE/tools/run-w3knob-host-tests.sh" || die "the host suite failed"

# ---- 6. summary ----------------------------------------------------------
{
	echo "# build-w3knob.sh summary ($(date -u +%Y-%m-%dT%H:%M:%SZ))"
	echo "KDIR=$KDIR"
	echo "CROSS=$CROSS"
	echo "control gate : 32b1655c (the beaconfix3 artifact reproduced)"
	echo "patch        : 0004-w3-class-field.patch (the fail-closed W3 knob; no new param)"
	echo "installed    : $(sha "$ART/hi5622_wifi.ko")  $size B  $parms params (set == control)"
	echo "  vermagic   : $vm"
	echo "  .text      : $(sha "$ART/.text.bin")  $(stat -c %s "$ART/.text.bin") B"
	echo "unstripped   : $(sha "$ART/hi5622_wifi.unstripped.ko")  $(stat -c %s "$ART/hi5622_wifi.unstripped.ko") B"
	echo "warnings     : $warn   errors: $err"
} | tee "$ART/build-summary.txt"

echo "build-w3knob: PASS"
echo "  control gate : 32b1655c reproduced (starting gate)"
echo "  patch        : the fail-closed W3 window-write knob (0x400002CC RMW via the driver's own BAR0/iATU)"
echo "  installed    : $(sha "$ART/hi5622_wifi.ko")  $size B  $parms params"
echo "  .text        : $(sha "$ART/.text.bin")  $(stat -c %s "$ART/.text.bin") B"
