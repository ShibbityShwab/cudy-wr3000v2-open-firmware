#!/bin/sh
# SPDX-License-Identifier: GPL-2.0
# tools/build-combined.sh - reproducible host build of the COMBINED association
# module: the F1-closed base + this lane's mgmt-TX/RX delta + the sibling
# wifi-rx-payload2 lane's g1 id13 delivered-frame parse (rx_parse).
#
# HOST-ONLY: no device, no network, no flash.  Products land under
# /home/shibbityshwab/mgmtcarrier/ (never /tmp).
#
# Composition (apply order; each delta is sha-pinned, the two lane deltas are
# file-disjoint - verified below and by the clean apply):
#   base      : /home/shibbityshwab/firepack/_basetrees/beaconfix3-build
#   delta 0/1 : ../wifi-vapmac-fire/patches/0000-beaconvar-series-snapshot.patch
#               ../wifi-vapmac-fire/patches/0001-vapmacfire.patch
#               (base + these two rebuilds the F1-closed e63ebb62...444124)
#   delta 2   : patches/0001-mgmt-carrier-association.patch        (this lane)
#   delta 3   : ../wifi-rx-payload2/patches/0002-rx-parse.patch    (sibling)
#
# Output: artifacts/hi5622_wifi.combined.ko (+ .unstripped.ko)
# The single-lane artifact (artifacts/hi5622_wifi.ko, 411,568 B / cba8b73c...)
# is produced by tools/build-mgmtcarrier.sh and is NOT overwritten here.
set -eu
set +u
LANE=$(cd "$(dirname "$0")/.." && pwd)
BASE=${BASE:-/home/shibbityshwab/firepack/_basetrees/beaconfix3-build}
BV=${BV:-/home/shibbityshwab/mgmtcarrier}
SIB=${SIB:-$LANE/../wifi-vapmac-fire}
RXL=${RXL:-$LANE/../wifi-rx-payload2}
WORK=${WORK:-$BV/build/tree-combined}
ART=${ART:-$BV/artifacts}
EVID=${EVID:-$BV/evidence}
set -u

die() { echo "build-combined: $*" >&2; exit 1; }
sha() { sha256sum "$1" | cut -d' ' -f1; }
pin() { # pin <label> <file> <want>
	got=$(sha "$2")
	[ "$got" = "$3" ] || die "$1 drifted: $got != $3"
}

[ -f "$BASE/hi5622_scan.c" ] || die "the firepack beaconfix3 base tree is absent: $BASE"
[ -f "$SIB/patches/0000-beaconvar-series-snapshot.patch" ] || die "delta 0 absent"
[ -f "$SIB/patches/0001-vapmacfire.patch" ] || die "delta 1 absent"
[ -f "$LANE/patches/0001-mgmt-carrier-association.patch" ] || die "this lane's patch absent"
[ -f "$RXL/patches/0002-rx-parse.patch" ] || die "the sibling rx-parse patch absent"

# ---- kernel tree / cross toolchain (the firepack REBUILD.md env) ----------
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
mkdir -p "$BV/build" "$ART" "$EVID"
echo "env: KDIR=$KDIR"

# ---- 1. pinned inputs -----------------------------------------------------
pin "delta 0"  "$SIB/patches/0000-beaconvar-series-snapshot.patch" \
	f1fbf86f1afa1bc5a25830cdf9aac6d585edd7d3ee2f95b74259f9b85d3ba613
pin "delta 1"  "$SIB/patches/0001-vapmacfire.patch" \
	983434ede550ba937b5b2821128920a016489b2bd0a1450d1248ef06504e6f57
pin "delta 2 (mgmt-carrier)" "$LANE/patches/0001-mgmt-carrier-association.patch" \
	1a7d4a4d15bc408c1346f770dbc4ec5cbb04493b422559a3a8f0152b8b7011cb
pin "delta 3 (rx-parse)" "$RXL/patches/0002-rx-parse.patch" \
	84d0b48bf82fd7e13f924adcb022e3bb464bd014c315d8fcc03d98e50b0a887d

# ---- 2. clean base + the four deltas (each apply is checked) -------------
rm -rf "$WORK"
mkdir -p "$WORK"
rsync -a --exclude '*.o' --exclude '*.ko' --exclude '*.mod' \
	--exclude '*.mod.c' --exclude '.*.cmd' --exclude modules.order \
	--exclude Module.symvers --exclude build.log "$BASE/" "$WORK/"
pin "base hi5622_scan.c" "$BASE/hi5622_scan.c" \
	6500e7b5a21d5b94f76e3b37047fcd5b085e2da06b021172e5663506512e467b
pin "base hi5622_mgmt_logic.c" "$BASE/hi5622_mgmt_logic.c" \
	bc30bea172be1384ccc8838da69c9f74d57a9e1ec6adecf14f2909219d9e3d2a
( cd "$WORK" && patch -p1 -s < "$SIB/patches/0000-beaconvar-series-snapshot.patch" ) || \
	die "delta 0 did not apply"
( cd "$WORK" && patch -p1 -s < "$SIB/patches/0001-vapmacfire.patch" ) || \
	die "delta 1 did not apply"
# the two lane deltas are file-disjoint; apply this lane's first, then the
# sibling's (the Lead's order).  A conflict here is a hard failure.
( cd "$WORK" && patch -p1 -s < "$LANE/patches/0001-mgmt-carrier-association.patch" ) || \
	die "delta 2 (mgmt-carrier) did not apply - CONFLICT"
( cd "$WORK" && patch -p1 -s < "$RXL/patches/0002-rx-parse.patch" ) || \
	die "delta 3 (rx-parse) did not apply - CONFLICT"
echo "all four deltas applied cleanly (0 conflicts; the lane deltas touch disjoint files)"

# ---- 3. combined-tree source pins (both lanes' own patched-file pins) ----
pins="
643a556a1a9afeea00607f28f870663479925d08afaf62bf2d6ff801a12b63fa h2d_frames.h
65a87ead0befabccc144fe8cd3a398e8f5692446612fe281d34bb9d5871bdbc7 hi5622_cfg80211.c
04a284f2c2e3a65cf627894bd2e4393eeaf443bbd0992c07e94d0678428e2645 hi5622_cfg80211_ops.c
41ae9e9fe81e4e11eea75cdaec77eff974b255a9c28f8e45f26293d170e4626f hi5622_frames_api.h
81e9332667c96a92bd9a8273983e9b366b93607b5ad3b4553daf12f3ec84ed35 hi5622_mgmt.c
e720b7598d5db53997af64058dcb41f231300b8b6e0f9cc8a0518b412f97ee06 hi5622_mgmt.h
409f307ddf4d16d3fd9e65d20ee3d2d839c2c152fed407c0362534d5e96a06bc hi5622_mgmt_logic.c
86c70d96e830b27eeb3a875e7a23b587719c62140028465b6c96998ac748b418 hi5622_mgmt_logic.h
9a207e76fb2dc523ceccb0b15206b255b9a75a38d502433a1f2b92811f45367e hi5622_vapscan_provider.c
3df68b47d557ea6d6cfe9a4dc5ae805c3ce8e50be71a5f1cb2c1ac3965c92089 hcc.c
6f3c36b4952941ed69c363a2959c41f42d8c486f47275bde66362588e1a8f1e6 Kbuild
7a8aa9b6489c9a076c4f09c77e42aa489030b338de34acef61bab3a48c294df4 hi5622_rx_parse.c
3ae1b235a5350419d0265ae9947c18ee1dd87a31615b4068cd61637622fa2aa9 hi5622_rx_parse.h
a1030d61bf072f8c50a3df0df247400416f527e6c83e3b4bd807648156312f41 hi5622_rx_parse_logic.c
940d6c79135d253e36d6a93a830693d41887cf186174bbdf94ecf66ab5ae1988 hi5622_rx_parse_logic.h
"
set +u
echo "$pins" | while read -r want file; do
	[ -n "$want" ] || continue
	got=$(sha "$WORK/$file")
	[ "$got" = "$want" ] || die "combined-tree $file drifted: $got != $want"
done
# the sibling's four new files must be byte-identical to its own src copies
for f in hi5622_rx_parse.c hi5622_rx_parse.h hi5622_rx_parse_logic.c hi5622_rx_parse_logic.h; do
	[ "$(sha "$WORK/$f")" = "$(sha "$RXL/src/$f")" ] || \
		die "combined-tree $f differs from wifi-rx-payload2/src/$f"
done
set -u
echo "combined-tree pins OK (14 files; the 4 rx-parse files == wifi-rx-payload2/src)"

# ---- 4. build ------------------------------------------------------------
make -j8 ARCH=arm CROSS_COMPILE="${CROSS}" -C "$KDIR" M="$WORK" modules \
	> "$EVID/combined-build.log" 2>&1 || { tail -40 "$EVID/combined-build.log" >&2; die "the combined build failed"; }
warn=$(grep -c 'warning:' "$EVID/combined-build.log" || true)
err=$(grep -c 'error:' "$EVID/combined-build.log" || true)
[ "$err" = 0 ] || die "the build reported errors"
[ "$warn" = 0 ] || die "the build reported $warn warning(s)"
echo "build: 0 warnings, 0 errors"

# ---- 5. installed form (OpenWrt strip-kmod.sh, NO_RENAME=1) --------------
STRIP=$(dirname "$STAGING_DIR")/scripts/strip-kmod.sh
[ -f "$STRIP" ] || die "OpenWrt strip-kmod.sh not found at $STRIP"
cp "$WORK/hi5622_wifi.ko" "$ART/hi5622_wifi.combined.unstripped.ko"
cp "$WORK/hi5622_wifi.ko" "$ART/hi5622_wifi.combined.ko"
NO_RENAME=1 sh "$STRIP" "$ART/hi5622_wifi.combined.ko" || die "strip-kmod.sh failed"

# ---- 6. combined artifact identity ---------------------------------------
size=$(stat -c %s "$ART/hi5622_wifi.combined.ko")
parms=$(modinfo "$ART/hi5622_wifi.combined.ko" | grep -c '^parm:')
vm=$(modinfo -F vermagic "$ART/hi5622_wifi.combined.ko")
[ "$parms" = 77 ] || die "parameter count drifted: $parms != 77 (75 F1-closed + mgmt_filter + rx_parse)"
[ "$size" = 415996 ] || die "size drifted: $size != 415996"
[ "$vm" = "6.18.60 SMP mod_unload ARMv7 p2v8 " ] || die "vermagic drifted: $vm"
[ "$(sha "$ART/hi5622_wifi.combined.ko")" = \
  2d7287df256c1d2bae93aeab7c1ef572b8fa003a2a135e562a880fc1894a2fd3 ] || \
	die "whole-file sha drifted (source pins are exact; this gate is the final environment identity)"
echo "combined artifact: $ART/hi5622_wifi.combined.ko"
echo "  size    : $size"
echo "  sha256  : $(sha "$ART/hi5622_wifi.combined.ko")"
echo "  params  : $parms"
echo "  vermagic: $vm"
echo "composition: F1-closed e63ebb62 (base+deltas 0/1) + mgmt-carrier 1a7d4a4d + rx-parse 84d0b48b"
