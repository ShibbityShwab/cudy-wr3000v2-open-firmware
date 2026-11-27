#!/bin/sh
# SPDX-License-Identifier: GPL-2.0
# tools/build-combined-admit.sh - reproducible host build of the MERGED
# association module: the F1-closed base + the beaconvar2g determinism series
# (already inside the firepack base via 0000-beaconvar-series-snapshot.patch) +
# this lane's mgmt-TX/RX delta + the sibling wifi-rx-payload2 rx_parse delta +
# the sibling wifi-fw-admit lane's D1 delta (vap_add_body6 / vap_wait_valid).
#
# HOST-ONLY: no device, no network, no flash.  Products land under
# /home/shibbityshwab/mgmtcarrier/ (never /tmp).
#
# Composition (apply order; every delta is sha-pinned):
#   base      : /home/shibbityshwab/firepack/_basetrees/beaconfix3-build
#   delta 0/1 : ../wifi-vapmac-fire/patches/0000-beaconvar-series-snapshot.patch
#               ../wifi-vapmac-fire/patches/0001-vapmacfire.patch
#               (base + these two rebuilds the F1-closed e63ebb62...444124;
#                the snapshot ALSO carries the beaconvar2g 2.4 GHz determinism
#                series - verified: the wifi-beacon-variance
#                0001-beaconvar-2g.patch reverse-applies cleanly to the tree)
#   delta 2   : patches/0001-mgmt-carrier-association.patch        (this lane)
#   delta 3   : ../wifi-rx-payload2/patches/0002-rx-parse.patch    (sibling)
#   delta 4   : patches/0003-d1-vapwait-delta.patch                (wifi-fw-admit
#               lane's D1: vap_add_body6 + vap_wait_valid, 2 files)
#
# Output: artifacts/hi5622_wifi.combined-admit.ko (+ .unstripped.ko)
# Reproduces the wifi-fw-admit lane's D1 artifact byte-exactly:
#   418,488 B sha256 0cbc9e57...ead52d3, 79 params.
set -eu
set +u
LANE=$(cd "$(dirname "$0")/.." && pwd)
BASE=${BASE:-/home/shibbityshwab/firepack/_basetrees/beaconfix3-build}
BV=${BV:-/home/shibbityshwab/mgmtcarrier}
SIB=${SIB:-$LANE/../wifi-vapmac-fire}
RXL=${RXL:-$LANE/../wifi-rx-payload2}
WORK=${WORK:-$BV/build/tree-combined-admit}
ART=${ART:-$BV/artifacts}
EVID=${EVID:-$BV/evidence}
set -u

die() { echo "build-combined-admit: $*" >&2; exit 1; }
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
[ -f "$LANE/patches/0003-d1-vapwait-delta.patch" ] || die "the D1 delta patch absent"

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
pin "delta 4 (D1 vapwait)" "$LANE/patches/0003-d1-vapwait-delta.patch" \
	3096452edae4d06afe0eb2e6762eda0a3ca396ba27d287029a65702cef0088da

# ---- 2. clean base + the five deltas (each apply is checked) -------------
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
( cd "$WORK" && patch -p1 -s < "$LANE/patches/0001-mgmt-carrier-association.patch" ) || \
	die "delta 2 did not apply"
( cd "$WORK" && patch -p1 -s < "$RXL/patches/0002-rx-parse.patch" ) || \
	die "delta 3 did not apply"
( cd "$WORK" && patch -p1 -s < "$LANE/patches/0003-d1-vapwait-delta.patch" ) || \
	die "delta 4 (D1) did not apply"

# ---- 3. post-patch tree pins (15 combined + the 2 D1 files) --------------
pin "tree h2d_frames.h" "$WORK/h2d_frames.h" \
	643a556a1a9afeea00607f28f870663479925d08afaf62bf2d6ff801a12b63fa
pin "tree hi5622_cfg80211.c" "$WORK/hi5622_cfg80211.c" \
	65a87ead0befabccc144fe8cd3a398e8f5692446612fe281d34bb9d5871bdbc7
pin "tree hi5622_cfg80211_ops.c" "$WORK/hi5622_cfg80211_ops.c" \
	04a284f2c2e3a65cf627894bd2e4393eeaf443bbd0992c07e94d0678428e2645
pin "tree hi5622_frames_api.h" "$WORK/hi5622_frames_api.h" \
	41ae9e9fe81e4e11eea75cdaec77eff974b255a9c28f8e45f26293d170e4626f
pin "tree hi5622_mgmt.c" "$WORK/hi5622_mgmt.c" \
	81e9332667c96a92bd9a8273983e9b366b93607b5ad3b4553daf12f3ec84ed35
pin "tree hi5622_mgmt.h" "$WORK/hi5622_mgmt.h" \
	e720b7598d5db53997af64058dcb41f231300b8b6e0f9cc8a0518b412f97ee06
pin "tree hi5622_mgmt_logic.c" "$WORK/hi5622_mgmt_logic.c" \
	409f307ddf4d16d3fd9e65d20ee3d2d839c2c152fed407c0362534d5e96a06bc
pin "tree hi5622_mgmt_logic.h" "$WORK/hi5622_mgmt_logic.h" \
	86c70d96e830b27eeb3a875e7a23b587719c62140028465b6c96998ac748b418
pin "tree hi5622_vapscan_provider.c" "$WORK/hi5622_vapscan_provider.c" \
	9a207e76fb2dc523ceccb0b15206b255b9a75a38d502433a1f2b92811f45367e
pin "tree hcc.c" "$WORK/hcc.c" \
	3df68b47d557ea6d6cfe9a4dc5ae805c3ce8e50be71a5f1cb2c1ac3965c92089
pin "tree Kbuild" "$WORK/Kbuild" \
	6f3c36b4952941ed69c363a2959c41f42d8c486f47275bde66362588e1a8f1e6
pin "tree hi5622_rx_parse.c" "$WORK/hi5622_rx_parse.c" \
	7a8aa9b6489c9a076c4f09c77e42aa489030b338de34acef61bab3a48c294df4
pin "tree hi5622_rx_parse.h" "$WORK/hi5622_rx_parse.h" \
	3ae1b235a5350419d0265ae9947c18ee1dd87a31615b4068cd61637622fa2aa9
pin "tree hi5622_rx_parse_logic.c" "$WORK/hi5622_rx_parse_logic.c" \
	a1030d61bf072f8c50a3df0df247400416f527e6c83e3b4bd807648156312f41
pin "tree hi5622_rx_parse_logic.h" "$WORK/hi5622_rx_parse_logic.h" \
	940d6c79135d253e36d6a93a830693d41887cf186174bbdf94ecf66ab5ae1988
pin "tree hi5622_scan.c (D1)" "$WORK/hi5622_scan.c" \
	e8f8c53bdc1abfee20e263f1a52184158d38ce6fa9e79e716c27dc37cdb38db2
pin "tree vapstart_frames.c (D1)" "$WORK/vapstart_frames.c" \
	11aa3950ee49aa9b893faaea76932719b47247cf31fe21d3cfcd7469e6cd2664

# ---- 4. build -------------------------------------------------------------
echo "build: make modules (job 8)"
if ! make -j8 ARCH=arm CROSS_COMPILE="$CROSS" -C "$KDIR" M="$WORK" modules \
	> "$EVID/combined-admit-build.log" 2>&1; then
	grep -E 'error:|Error ' "$EVID/combined-admit-build.log" | tail -20
	die "the kernel build failed (see $EVID/combined-admit-build.log)"
fi
warn=$(grep -c 'warning:' "$EVID/combined-admit-build.log" || true)
err=$(grep -c 'error:' "$EVID/combined-admit-build.log" || true)
[ "$warn" = 0 ] || die "build warnings: $warn"
[ "$err" = 0 ] || die "build errors: $err"
echo "build: 0 warnings, 0 errors"

# ---- 5. strip + assert the artifact identity -----------------------------
[ -f "$WORK/hi5622_wifi.ko" ] || die "no built module"
cp "$WORK/hi5622_wifi.ko" "$ART/hi5622_wifi.combined-admit.ko"
cp "$WORK/hi5622_wifi.ko" "$ART/hi5622_wifi.combined-admit.unstripped.ko"
STRIP=$(dirname "$STAGING_DIR")/scripts/strip-kmod.sh
NO_RENAME=1 sh "$STRIP" "$ART/hi5622_wifi.combined-admit.ko" || die "strip failed"
size=$(stat -c %s "$ART/hi5622_wifi.combined-admit.ko")
[ "$size" = 418488 ] || die "size drifted: $size != 418488"
sha1=$(sha "$ART/hi5622_wifi.combined-admit.ko")
[ "$sha1" = 0cbc9e5702fc2c703f7073aba4a410a54ea3673507720142f1fb3ebbfead52d3 ] || \
	die "artifact sha drifted: $sha1"
parms=$(modinfo "$ART/hi5622_wifi.combined-admit.ko" | grep -c '^parm:')
[ "$parms" = 79 ] || die "parameter count drifted: $parms != 79 (77 + vap_add_body6 + vap_wait_valid)"
cat <<EOF
combined-admit artifact: $ART/hi5622_wifi.combined-admit.ko
  size    : $size
  sha256  : $sha1
  params  : $parms
  vermagic: $(modinfo -F vermagic "$ART/hi5622_wifi.combined-admit.ko")
composition: F1-closed e63ebb62 (base+deltas 0/1, beaconvar2g snapshot inside)
             + mgmt-carrier 1a7d4a4d + rx-parse 84d0b48b + D1 3096452e
EOF
