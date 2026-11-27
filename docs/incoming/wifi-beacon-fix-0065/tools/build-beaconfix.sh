#!/bin/sh
# SPDX-License-Identifier: GPL-2.0
# tools/build-beaconfix.sh - lane wifi-beacon-fix-0065 reproducible host
# build of the R5-merged module + the G15/G16/G17 gates and the single-post
# 0x0065 rule.
#
# HOST-ONLY: no device access, no firmware write, no flash, no network.
#
# Stage 0 (control): re-runs the fireprep lane's build-r5merged.sh on the
# pinned IMAGE #3 merged tree and PROVES the starting gate: the R5-merged
# artifact e0f3a2df (376,556 B, 68 params, 0 warnings) reproduces here.
# Stage 1: copies the pinned R5-merged tree (NEVER modified in place),
# applies patches/0001-beaconfix-0065-gates.patch (G15/G16/G17 + the
# single-post rule; no new module parameter) and sha-pins the patched files.
# Stage 2/3: builds with the app-ie-image3 lane's toolchain/env (KDIR
# openwrt-lab-upstream-target linux-6.18.60, CROSS
# arm-openwrt-linux-muslgnueabi-, OpenWrt strip-kmod.sh NO_RENAME=1) and
# records the artifact pins.  The .ko is LOCAL EVIDENCE ONLY (/tmp).
set -eu
set +u
LANE=$(cd "$(dirname "$0")/.." && pwd)
DOCS=$(cd "$LANE/.." && pwd)
FP=$DOCS/wifi-fire-prep
[ -n "${TREE_SRC}" ] || TREE_SRC=/tmp/fireprep-r5merged
[ -n "${WORK}" ] || WORK=/tmp/beaconfix-build
[ -n "${ART}" ] || ART=/tmp/beaconfix-art
[ -n "${CTRL_WORK}" ] || CTRL_WORK=/tmp/beaconfix-control-build
[ -n "${CTRL_ART}" ] || CTRL_ART=/tmp/beaconfix-control-art
set -u

die() { echo "build-beaconfix: $*" >&2; exit 1; }
sha() { sha256sum "$1" | cut -d' ' -f1; }
expect_sha() { # file expected label
	got=$(sha "$1")
	[ "$got" = "$2" ] || die "$3 drifted: $got != $2"
}

[ -f "$TREE_SRC/hi5622_scan.c" ] || {
	echo "build-beaconfix: the R5-merged tree $TREE_SRC is absent" >&2
	exit 2; }
[ -f "$LANE/patches/0001-beaconfix-0065-gates.patch" ] || \
	die "the beaconfix patch is absent"

# ---- source pins: the R5-merged tree is the fireprep ported state ---------
expect_sha "$TREE_SRC/hi5622_scan.c" 86d6c57ecc98d80906af1eeee1e5d6641c21a7ed5c1b2b53c70b85236b5b9373 "base R5-merged hi5622_scan.c"
expect_sha "$TREE_SRC/hi5622_vap_start_g0.c" 346b5441af3aef8b02f968733e54009039c542ee4175ce08a386f99a347bb52e "base R5-merged hi5622_vap_start_g0.c"
expect_sha "$TREE_SRC/hi5622_vap_start_g0.h" 81533d9ce2e1c984486d6ad8e44a4a09dc33ba97830a94861651f805dee70330 "base R5-merged hi5622_vap_start_g0.h"
expect_sha "$LANE/patches/0001-beaconfix-0065-gates.patch" 09f7dc7349059ecbb1cc0655f45c05153a75060a5fcf8ae75511013a61c5fff8 "patches/0001-beaconfix-0065-gates.patch"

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

# ---- 0. control build: the pinned R5-merged artifact (the starting gate) --
if [ -f "$CTRL_ART/hi5622_wifi.ko" ] &&
   [ "$(sha "$CTRL_ART/hi5622_wifi.ko")" = e0f3a2dfce96bd9974bf0f4f962eec9196adf8730dba435fba3b1e686c7a450a ]; then
	echo "base control: cached R5-merged control e0f3a2df re-verified"
else
	WORK="$CTRL_WORK" ART="$CTRL_ART" BASECHK=/tmp/fireprep-edca-basecheck \
		sh "$FP/tools/build-r5merged.sh" || die "the fireprep control build failed"
	[ "$(sha "$CTRL_ART/hi5622_wifi.ko")" = e0f3a2dfce96bd9974bf0f4f962eec9196adf8730dba435fba3b1e686c7a450a ] ||
		die "the control build drifted (toolchain/tree changed)"
	echo "base control: e0f3a2df reproduced (the R5-merged starting gate)"
fi

# ---- 1. clean copy of the pinned R5-merged tree + the beaconfix patch -----
rm -rf "$WORK" "$ART"
mkdir -p "$WORK" "$ART"
rsync -a --exclude '*.o' --exclude '*.ko' --exclude '*.mod' \
	--exclude '*.mod.c' --exclude '.*.cmd' --exclude modules.order \
	--exclude Module.symvers --exclude build.log "$TREE_SRC/" "$WORK/"
( cd "$WORK" && patch -p1 -s < "$LANE/patches/0001-beaconfix-0065-gates.patch" ) ||
	die "the beaconfix patch does not apply to the pinned R5-merged tree"
# the patched state must equal the lane's pins (byte-exact)
expect_sha "$WORK/hi5622_scan.c" 635b11e6f12e65b66a574b60e6be23f99078c47e9c0059af89958f1962d78415 "patched hi5622_scan.c"
expect_sha "$WORK/hi5622_vap_start_g0.c" d6a670ce7a64cdcb79d227969b830cc63aa149c5bc82d4b74168c7141abf2163 "patched hi5622_vap_start_g0.c"
expect_sha "$WORK/hi5622_vap_start_g0.h" 83961f4f4ba764ecea3479ddc19cda9fe0efdb9187335d852be6d5da2b3a580b "patched hi5622_vap_start_g0.h"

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
# the parameter SET must equal the control module's exactly (no new params)
modinfo -p "$ART/hi5622_wifi.ko" | cut -d: -f1 | sort > "$ART/parms.new"
modinfo -p "$CTRL_ART/hi5622_wifi.ko" | cut -d: -f1 | sort > "$ART/parms.ctrl"
cmp -s "$ART/parms.new" "$ART/parms.ctrl" || die "the parameter set drifted vs the R5-merged control"
for p in vap_start_g0 band_start band_start_fallback vap_add_index he_caps beacon_vap_start; do
	modinfo -p "$ART/hi5622_wifi.ko" | grep -q "^$p: " || die "$p parameter missing"
done
${CROSS}objcopy -O binary --only-section=.text "$ART/hi5622_wifi.ko" "$ART/.text.bin"

# ---- 5. summary ----------------------------------------------------------
{
	echo "# build-beaconfix.sh summary ($(date -u +%Y-%m-%dT%H:%M:%SZ))"
	echo "KDIR=$KDIR"
	echo "CROSS=$CROSS"
	echo "base control : e0f3a2df (the fireprep R5-merged artifact reproduced)"
	echo "patch        : 0001-beaconfix-0065-gates.patch (G15/G16/G17 + single-post; no new param)"
	echo "installed    : $(sha "$ART/hi5622_wifi.ko")  $size B  $parms params (set == control)"
	echo "  vermagic   : $vm"
	echo "  .text      : $(sha "$ART/.text.bin")  $(stat -c %s "$ART/.text.bin") B"
	echo "unstripped   : $(sha "$ART/hi5622_wifi.unstripped.ko")  $(stat -c %s "$ART/hi5622_wifi.unstripped.ko") B"
	echo "warnings     : $warn   errors: $err"
} | tee "$ART/build-summary.txt"

echo "build-beaconfix: PASS"
echo "  control   : e0f3a2df reproduced (starting gate)"
echo "  patch     : G15/G16/G17 gates + the single-post 0x0065 rule"
echo "  installed : $(sha "$ART/hi5622_wifi.ko")  $size B  $parms params"
echo "  .text     : $(sha "$ART/.text.bin")  $(stat -c %s "$ART/.text.bin") B"
